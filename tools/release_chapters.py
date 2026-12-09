#!/usr/bin/env python3
"""Stage or verify the maintainer-authorized public Toronto chapter text."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

import provisions

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = "TorontoCompiled"
HEADER = (
    "-- Generated from the cited City of Toronto chapter capture.\n"
    "-- Unofficial transcription. See NOTICE.md for attribution and reuse.\n"
)
EVAL = b"#eval captured.writeLayout\n\n"


def require(test, message):
    if not test:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def inventory(root, manifest):
    pinned = {r["id"]: r for r in read(root / "data/provisions/sources.json")["chapters"]
              if r["capture"]["status"] == "captured"}
    require([r["chapter"] for r in manifest["chapters"]] == sorted(pinned),
            "the release must include exactly the captured chapter set")
    paths, roles = [], Counter()
    for chapter in manifest["chapters"]:
        code = chapter["chapter"]
        source = pinned[code]
        require(chapter["pdfSHA256"] == source["capture"]["sha256"] and
                chapter["physicalPages"] == source["pages"], f"chapter {code}: source pin differs")
        page = 1
        for shard in chapter["shards"]:
            path = f"C{code}/P{page}.lean"
            require(shard["file"] == path and shard["firstPage"] == page and
                    page <= shard["lastPage"] <= source["pages"], f"chapter {code}: invalid shard range")
            paths.append((path, shard))
            page = shard["lastPage"] + 1
        require(page == source["pages"] + 1, f"chapter {code}: incomplete page coverage")
        roles.update(chapter["roles"])
    require(manifest["roles"] == dict(roles) and manifest["pdfs"] == len(pinned) and
            manifest["physicalPages"] == sum(r["pages"] for r in pinned.values()) and
            manifest["sectionIDs"] == sum(r["sectionIDs"] for r in manifest["chapters"]) and
            manifest["shards"] == len(paths), "chapter totals disagree with the shards")
    return paths


def published_module(source):
    require(source.count(EVAL) == 1, "expected one standalone compiler replay directive")
    return HEADER.encode() + source.replace(EVAL, b"", 1)


def umbrella(paths):
    modules = [f"{PUBLIC}." + path[:-5].replace("/", ".") for path, _ in paths]
    return (HEADER + "".join(f"import {m}\n" for m in modules) +
            "\nnamespace TorontoCompiled\n\n/-- Every verified shard, in chapter and page order. -/\n"
            "def shards : Array TorontoLaw.CompiledLaw.Shard := #[\n" +
            ",\n".join(f"  {m}.captured" for m in modules) +
            "\n]\n\nend TorontoCompiled\n").encode()


def output_from_cache(root, cache):
    original = read(cache / "manifest.json")
    paths = inventory(root, original)
    files = {}
    for path, shard in paths:
        src = cache / path
        require(src.resolve() == src and src.is_file(), f"missing or linked cache file: {path}")
        source = src.read_bytes()
        require(provisions.sha(source) == shard["moduleSHA256"], f"cache module digest differs: {path}")
        new = published_module(source)
        shard["publishedModuleSHA256"] = provisions.sha(new)
        files[f"{PUBLIC}/{path}"] = new
    entry = umbrella(paths)
    original["release"] = {"schema": 1, "entryPoint": PUBLIC, "entryPointSHA256": provisions.sha(entry),
                           "scope": "Maintainer-authorized chapter text; not an official consolidation."}
    files[f"{PUBLIC}.lean"] = entry
    files[f"{PUBLIC}/manifest.json"] = provisions.jbytes(original)
    return files


def check(root):
    folder = root / PUBLIC
    manifest = read(folder / "manifest.json")
    require(manifest["release"]["schema"] == 1 and manifest["release"]["entryPoint"] == PUBLIC,
            "unknown public release format")
    paths = inventory(root, manifest)
    root_source = (root / f"{PUBLIC}.lean").read_bytes()
    require(root_source == umbrella(paths) and
            provisions.sha(root_source) == manifest["release"]["entryPointSHA256"],
            "entry point differs from the pinned module inventory")
    present = {str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file() or p.is_symlink()}
    require(present == {path for path, _ in paths} | {"manifest.json"},
            "unexpected material or missing source in the public tree")
    for path, shard in paths:
        file = folder / path
        require(file.resolve() == file and file.is_file(), f"missing or linked public source: {path}")
        source = file.read_bytes()
        require(source.startswith(HEADER.encode()) and EVAL not in source and
                provisions.sha(source) == shard["publishedModuleSHA256"], f"public source changed: {path}")
        # Prove the public wrapper never alters a provision. Remove only the header
        # and reinsert the private verification directive at the boundary.
        local = source.removeprefix(HEADER.encode())
        ns_end = local.rfind(b"\nend TorontoCompiled.")
        require(ns_end >= 0 and provisions.sha(local[:ns_end + 1] + EVAL + local[ns_end + 1:])
                == shard["moduleSHA256"], f"public text differs from the verified local module: {path}")
    return manifest, paths


def verify_layout(root, paths):
    subprocess.run(["lake", "build", PUBLIC], cwd=root, stdout=sys.stderr, check=True)
    result = subprocess.run(["lake", "env", "lean", "--run", "tests/RenderPublishedChapters.lean"],
                            cwd=root, capture_output=True)
    require(result.returncode == 0, "Lean failed to render the public terms")
    pages = result.stdout.split(b"\x0c")
    require(pages[-1] == b"", "missing final physical-page delimiter")
    cursor = 0
    for path, shard in paths:
        size = shard["lastPage"] - shard["firstPage"] + 1
        layout = b"\x0c".join(pages[cursor:cursor + size]) + b"\x0c"
        require(provisions.sha(layout) == shard["layoutSHA256"], f"public layout changed: {path}")
        cursor += size
    require(cursor == len(pages) - 1, "unexpected physical page count in Lean output")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="verify the complete public file inventory and source digests")
    commands.add_parser("verify", help="also build all public modules and replay every layout digest")
    for mode in ("stage", "compare"):
        command = commands.add_parser(mode)
        command.add_argument("--from-cache", required=True, type=Path,
                             help="complete verified, Git-ignored compiler output")
    args = parser.parse_args(argv)
    if args.command in {"stage", "compare"}:
        files = output_from_cache(ROOT, args.from_cache.resolve(strict=True))
        if args.command == "stage":
            require(not (ROOT / PUBLIC).exists() and not (ROOT / f"{PUBLIC}.lean").exists(),
                    "refusing to overwrite a release; use a separate staging checkout")
            for filename, contents in files.items():
                path = ROOT / filename
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(contents)
        else:
            for filename, contents in files.items():
                require((ROOT / filename).read_bytes() == contents, f"rebuild differs: {filename}")
    manifest, paths = check(ROOT)
    if args.command == "verify":
        verify_layout(ROOT, paths)
    print(f"Verified public chapter release: {manifest['pdfs']} chapter PDFs, "
          f"{manifest['physicalPages']} physical pages, {manifest['shards']} Lean shards.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print(f"chapter release: {exc}", file=sys.stderr)
        raise SystemExit(1)
