#!/usr/bin/env python3
"""Compile verified chapter PDFs locally or query the released Lean text."""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import provisions

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / ".source-cache" / "compiled-law"
START_ROLE = {"sectionHeading", "divisionHeading", "clause", "unresolvedHeading"}
CITATION = re.compile(r"\bby[- ]law\s+(?:no\.?\s*)?(\d+)-(\d{4})\b", re.I)
LABEL = re.compile(r"^([ \t]*)([A-Z]\.\s+|\(([0-9]+|[a-z]+)\)\s+)")
DIVISION = re.compile(r"^\s*(?:ARTICLE|APPENDIX|SCHEDULE)\s+[0-9A-Z]+(?:\.\d+)*\s*$")
FOOTNOTE = re.compile(r"^\s*\d{1,3}(?:\s+(?:Editor|NOTE)\b|\s*$)", re.I)
GUTTER = re.compile(r"^\s*(?:TORONTO MUNICIPAL CODE|CHAPTER [\d,]+(?:[., ]+[A-Z0-9, .&\-’']+)?)\s*$")


@dataclass(frozen=True)
class Anchor:
    key: str
    outlines: tuple[tuple[str, ...], ...]
    evidence: tuple[str, ...]
    page: int
    line: int


@dataclass
class Block:
    first_line: int
    role: str
    provision: Anchor | None
    clause_path: tuple[str, ...]
    lines: list[str]

    def mentions(self):
        return sorted({(int(m[1]), int(m[2])) for line in self.lines
                       for m in CITATION.finditer(provisions.normalize(line))})


def text_lean(value: str) -> str:
    """Lean string syntax, not JSON escape syntax. Preserve the original bytes."""
    safe = {"\n": r"\n", "\t": r"\t", "\r": r"\r", '"': r'\"', "\\": r"\\"}
    def encode(c):
        if c in safe:
            return safe[c]
        if ord(c) < 32 or ord(c) == 127:
            return "\\x" + format(ord(c), "02x")
        return c
    return '"' + "".join(map(encode, value)) + '"'


def arr(strings) -> str:
    return "#[" + ", ".join(strings) + "]"


def render_anchor(a: Anchor | None) -> str:
    if a is None:
        return "none"
    return ("some ⟨" + ", ".join((text_lean(a.key), arr(arr(map(text_lean, path)) for path in a.outlines),
                                   arr(map(text_lean, a.evidence)), str(a.page), str(a.line))) + "⟩")


def render_block(b: Block) -> str:
    return ("⟨" + ", ".join((str(b.first_line), "." + b.role, render_anchor(b.provision),
                             arr(map(text_lean, b.clause_path)), arr(map(text_lean, b.lines)),
                             arr(f"⟨{num}, {year}⟩" for num, year in b.mentions()))) + "⟩")


def extract_layout(pdf: Path, chapter: dict) -> list[list[str]]:
    process = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), "-"],
                             capture_output=True, check=True)
    layout = process.stdout.decode("utf-8", errors="strict")
    if not layout.endswith("\f"):
        raise ValueError(f"chapter {chapter['id']}: expected a final Poppler physical-page delimiter")
    pages = [p.split("\n") for p in layout.split("\f")[:-1]]
    if len(pages) != chapter["pages"]:
        raise ValueError(f"chapter {chapter['id']}: physical page count changed")
    return pages


def classify(chapter: dict, pages: list[list[str]], locations: list[dict]) -> list[list[Block]]:
    number = chapter["id"]
    boundary = tuple(chapter.get("contents_boundary") or (1, 1))
    lookup: dict[tuple[int, int], list[dict]] = defaultdict(list)
    for row in locations:
        if row["line"] is not None and row["evidence"] not in {"contents_only", "outline_only"}:
            lookup[(row["page"], row["line"])].append(row)

    attached = None
    stack: list[tuple[int, str, str]] = []
    disclaimer_or_note = False
    output = []
    for p, lines in enumerate(pages, 1):
        blocks: list[Block] = []
        for n, line in enumerate(lines, 1):
            text = provisions.normalize(line)
            current = lookup.get((p, n), ())
            keys = {row["id"] for row in current}
            candidate = provisions.heading_text(text)
            if not text.strip():
                role = "blank"
                disclaimer_or_note = False
            elif (n <= 5 and GUTTER.fullmatch(text)) or provisions.FOOTER.fullmatch(text):
                role = "pageFurniture"
            elif (p, n) < boundary:
                role = "frontMatter"
            elif candidate and int(candidate[1]) == number and keys == {provisions.value(candidate)}:
                # Two bookmarks can point to the *same* visible heading with
                # different outline paths. Preserve both, without guessing a
                # canonical path. Different section IDs remain unresolved.
                attached = Anchor(provisions.value(candidate),
                                  tuple(sorted({tuple(x["context"]) for x in current})),
                                  tuple(sorted({x["evidence"] for x in current})), p, n)
                stack.clear()
                disclaimer_or_note = False
                role = "sectionHeading"
            elif current or (candidate and int(candidate[1]) == number) or provisions.RESERVED_SPAN.match(text):
                attached = None
                stack.clear()
                disclaimer_or_note = False
                role = "unresolvedHeading"
            elif DIVISION.fullmatch(text):
                attached = None
                stack.clear()
                disclaimer_or_note = False
                role = "divisionHeading"
            elif provisions.EDITORIAL.match(text) or (
                FOOTNOTE.match(text) and n + 1 <= len(lines)
                and ("editor" in text.lower() or bool(re.match(r"^\s*Editor[’']s", lines[n])))
            ):
                role = "editorial"
                disclaimer_or_note = not text.rstrip().endswith("]")
            elif (marker := LABEL.match(text)) and attached:
                role = "clause"
                disclaimer_or_note = False
                mark = (marker.group(2).strip())
                indent = len(marker.group(1).expandtabs(8))
                kind = "upper" if mark.endswith(".") else "number" if marker.group(3).isdigit() else "lower"
                ranks = {"upper": 0, "number": 1, "lower": 2}
                # Layout varies across chapters. A new label at the same or
                # lower indentation closes the previous sibling. Do not invent
                # a parent for unindented or otherwise unrecognized symbols.
                while stack and (stack[-1][0] >= indent or ranks[stack[-1][2]] >= ranks[kind]):
                    stack.pop()
                stack.append((indent, mark, kind))
            elif disclaimer_or_note:
                role = "editorial"
                disclaimer_or_note = not text.rstrip().endswith("]")
            else:
                role = "continuation" if attached else "unassigned"

            owner = attached if role in {"sectionHeading", "clause", "continuation", "editorial"} else None
            path = tuple(x[1] for x in stack) if role in {"clause", "continuation"} and attached else ()
            if blocks and role not in START_ROLE and (role, owner, path) == (
                blocks[-1].role, blocks[-1].provision, blocks[-1].clause_path
            ):
                blocks[-1].lines.append(line)
            else:
                blocks.append(Block(n, role, owner, path, [line]))
        output.append(blocks)
    return output


def render_source(chapter: dict, pages: list[tuple[int, list[Block]]]) -> str:
    src = chapter["capture"]
    source_term = ", ".join((str(chapter["id"]), text_lean(src["url"]), text_lean(src["sha256"]),
                             str(chapter["pages"]), text_lean(src["capture_utc"]),
                             arr(map(text_lean, chapter["printed_footer_dates"]))))
    page_terms = [f"  ⟨{number}, #[\n    " + ",\n    ".join(map(render_block, blocks)) + "\n  ]⟩"
                  for number, blocks in pages]
    chunk = "import TorontoLaw.CompiledLaw\n\nopen TorontoLaw.CompiledLaw\n\n"
    chunk += f"namespace TorontoCompiled.C{chapter['id']}.P{pages[0][0]}\n\n"
    chunk += f"def captured : Shard := ⟨⟨{source_term}⟩, #[\n" + ",\n".join(page_terms) + "\n]⟩\n\n"
    chunk += "#eval captured.writeLayout\n\n"
    chunk += f"end TorontoCompiled.C{chapter['id']}.P{pages[0][0]}\n"
    return chunk


def prepare(args):
    raw = args.raw.resolve(strict=True)
    if not raw.is_dir() or ROOT in raw.parents or raw == ROOT:
        raise ValueError("--raw must be a directory of captured PDFs outside this checkout")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", args.name) or args.name in {".", ".."}:
        raise ValueError("--name must be a short basename, without path components")
    out = OUTPUT / args.name
    if out.resolve() != out:
        raise ValueError("refusing an output reached through a symbolic link")
    ignored = subprocess.run(["git", "check-ignore", "-q", "--no-index", str(out.relative_to(ROOT))], cwd=ROOT)
    if ignored.returncode != 0:
        raise ValueError("refusing to write full-text artifacts outside the Git-ignored capture area")
    if subprocess.check_output(["git", "ls-files", "--", str(out.relative_to(ROOT))], cwd=ROOT):
        raise ValueError("refusing to reuse a path Git already tracks")
    if out.exists():
        raise ValueError("the output already exists; use a fresh --name")
    return raw, out


def compile_one(data):
    raw, out, chapter, locations, shard_size = data
    code = chapter["id"]
    path = provisions.source_file(raw, f"c{code}", chapter["capture"])
    if path is None:
        raise ValueError(f"chapter {code}: expected a captured PDF")
    pages = extract_layout(path, chapter)
    blocks = classify(chapter, pages, locations)
    role_lines: Counter = Counter()
    heading_keys = set()
    chapter_dir = out / f"C{code}"
    chapter_dir.mkdir()
    replays = []
    for start in range(0, len(pages), shard_size):
        end = min(len(pages), start + shard_size)
        lean = chapter_dir / f"P{start + 1}.lean"
        lean.write_text(render_source(chapter, [(i+1, blocks[i]) for i in range(start, end)]), encoding="utf-8")
        expected_bytes = ("\f".join("\n".join(lines) for lines in pages[start:end]) + "\f").encode("utf-8")
        run = subprocess.run(["lake", "env", "lean", "--threads=1", "--root=" + str(out),
                              "-o", str(lean.with_suffix(".olean")), str(lean)],
                             cwd=ROOT, capture_output=True, timeout=120)
        if run.returncode:
            # Lean error messages can quote complete source expressions. Do not
            # write arbitrary text from failed full-text compiles to shared logs.
            diagnostics = sorted(set(re.findall(rb":\d+:\d+: (?:error|warning):", run.stdout + run.stderr)))
            raise ValueError(f"chapter {code}, pages {start + 1}-{end}: Lean rejected the module ({len(diagnostics)} diagnostic classes)")
        if run.stdout != expected_bytes + b"\n":  # Lean adds one #eval message terminator.
            raise ValueError(f"chapter {code}, pages {start + 1}-{end}: Lean's output does not match Poppler's layout")
        replays.append({"file": str(lean.relative_to(out)), "firstPage": start+1, "lastPage": end,
                        "moduleSHA256": provisions.sha(lean.read_bytes()),
                        "layoutSHA256": provisions.sha(expected_bytes)})
    for page in blocks:
        for block in page:
            role_lines[block.role] += len(block.lines)
            if block.role == "sectionHeading" and block.provision:
                heading_keys.add(block.provision.key)
    return {"chapter":code, "pdfSHA256":chapter["capture"]["sha256"], "physicalPages":len(pages),
            "sectionIDs":len(heading_keys), "roles": dict(role_lines), "shards": replays}


def inspect(name: str, section: str, show_body: bool, published: bool = False) -> None:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", name) or name in {".", ".."}:
        raise ValueError("--name must be a short basename, without path components")
    if not re.fullmatch(r"[1-9][0-9]{0,3}-[A-Z]?[0-9]+(?:\.[0-9]+)*[A-Z]?", section):
        raise ValueError("--inspect takes a canonical chapter-section ID, for example 349-5")
    out = ROOT / "TorontoCompiled" if published else OUTPUT / name
    if out.resolve() != out:
        raise ValueError("refusing an output reached through a symbolic link")
    manifest = json.loads((out / "manifest.json").read_text())
    chapter_id = int(section.partition("-")[0])
    chapter = next((x for x in manifest["chapters"] if x["chapter"] == chapter_id), None)
    if chapter is None:
        raise ValueError(f"chapter {chapter_id} is not in this compiled snapshot")
    names = []
    for shard in chapter["shards"]:
        first = shard["firstPage"]
        rel = f"C{chapter_id}/P{first}.lean"
        if not isinstance(first, int) or first < 1 or shard["file"] != rel:
            raise ValueError("unexpected Lean module in the local manifest")
        if provisions.sha((out / rel).read_bytes()) != shard["publishedModuleSHA256" if published else "moduleSHA256"]:
            raise ValueError(f"chapter {chapter_id}, beginning at page {first}: generated source changed")
        names.append(f"C{chapter_id}.P{first}")
    program = "\n".join("import " + ("TorontoCompiled." if published else "") + module for module in names) + """
open TorontoLaw.CompiledLaw

def main : IO Unit := do
  let shards : Array Shard := """ + arr("TorontoCompiled." + module + ".captured" for module in names) + """
  let hits := shards.flatMap fun shard => shard.query """ + text_lean(section) + """
  if hits.isEmpty then
    throw (IO.userError "no compiled heading occurrence for that ID")
  for (page, block) in hits do
    IO.println s!"page {page}:{block.firstLine} {reprStr block.role} path {reprStr block.clausePath} ({block.lines.size} lines)"
""" + ("""    for line in block.lines do IO.println line
""" if show_body else "")
    with tempfile.TemporaryDirectory(prefix="toronto-compiled-query-") as tmp:
        scratch = Path(tmp) / "Inspect.lean"
        scratch.write_text(program)
        if published:
            subprocess.run(["lake", "build", *("+TorontoCompiled." + name for name in names)],
                           cwd=ROOT, check=True, stdout=sys.stderr)
            subprocess.run(["lake", "env", "lean", "--run", str(scratch)], cwd=ROOT, check=True)
            return
        # Lake sets the library search path first; add only this ignored local
        # shard root for these explicit imports.
        command = 'export LEAN_PATH="$1${LEAN_PATH:+:$LEAN_PATH}"; exec lean --run "$2"'
        subprocess.run(["lake", "env", "sh", "-c", command, "query", str(out), str(scratch)],
                       cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--raw", type=Path, help="external directory containing pinned c<chapter>.pdf inputs")
    mode.add_argument("--inspect", metavar="SECTION", help="query a compiled section through Lean")
    parser.add_argument("--text", action="store_true", help="print the selected text with --inspect")
    parser.add_argument("--published", action="store_true", help="query the checked-in corpus with --inspect")
    parser.add_argument("--name", default="pinned", help="fresh output basename under .source-cache/compiled-law")
    parser.add_argument("--chapter", type=int, action="append", help="limit to selected captured chapter(s); repeat as needed")
    parser.add_argument("--jobs", type=int, default=4, choices=range(1,9), metavar="1..8")
    parser.add_argument("--pages-per-shard", type=int, default=12, choices=range(1,25), metavar="1..24")
    args = parser.parse_args()

    if args.inspect:
        inspect(args.name, args.inspect, args.text, args.published)
        return
    if args.text or args.published:
        parser.error("--text and --published require --inspect")
    raw, out = prepare(args)
    snapshot = json.loads((ROOT / "data/provisions/sources.json").read_text())
    needed_version = snapshot.get("parser_tools", {}).get("pdftotext")
    installed_version = subprocess.run(["pdftotext", "-v"], capture_output=True, text=True, check=True)
    actual = (installed_version.stderr or installed_version.stdout).splitlines()[0]
    if needed_version != actual:
        raise ValueError(f"Poppler version mismatch: expected {needed_version!r}; found {actual!r}")
    chapters = [ch for ch in snapshot["chapters"] if ch["capture"]["status"] == "captured"]
    chosen = set(args.chapter or [ch["id"] for ch in chapters])
    if unknown := chosen - {ch["id"] for ch in chapters}:
        raise ValueError(f"chapters not pinned as captured: {sorted(unknown)}")
    chapters = [ch for ch in chapters if ch["id"] in chosen]
    raw_locations = defaultdict(list)
    for row in provisions.readrows(ROOT / "data/provisions/sections.jsonl"):
        if row["chapter"] in chosen:
            raw_locations[row["chapter"]].append(row)

    subprocess.run(["lake", "build", "+TorontoLaw.CompiledLaw"], cwd=ROOT, check=True,
                   stdout=sys.stderr)
    out.mkdir(parents=True, mode=0o700)
    try:
        with ThreadPoolExecutor(max_workers=args.jobs) as workers:
            reports = list(workers.map(compile_one, [(raw, out, ch, raw_locations[ch["id"]], args.pages_per_shard)
                                                     for ch in chapters]))
        totals: Counter = Counter()
        for row in reports:
            totals.update(row["roles"])
        result = {"source": "pinned consolidated chapter PDFs", "pdfs": len(reports),
                  "physicalPages": sum(x["physicalPages"] for x in reports),
                  "sectionIDs": sum(x["sectionIDs"] for x in reports),
                  "shards": sum(len(x["shards"]) for x in reports),
                  "roles": dict(totals), "chapters": reports}
        (out / "manifest.json").write_bytes(provisions.jbytes(result))
        print(f"Verified {result['pdfs']} PDF(s), {result['physicalPages']} physical pages, "
              f"{result['sectionIDs']} section candidates, {result['shards']} Lean shards. "
              "Lean round-trip matches Poppler layout.")
    except Exception:
        # Preserve incomplete outputs for debugging locally; no manifest means
        # they are not a verified compilation. Never overwrite another run.
        print("Partial output retained in the ignored directory; no success manifest was created.", file=sys.stderr)
        raise


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as err:
        print(f"compile-law: {err}", file=sys.stderr)
        sys.exit(1)
