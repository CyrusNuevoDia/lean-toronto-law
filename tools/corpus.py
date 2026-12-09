#!/usr/bin/env python3
"""Extract Toronto's official index views; verify and compile an offline snapshot."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timezone
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
import unicodedata
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "data" / "catalogue.json"
RULES = ROOT / "data" / "rule-anchors.json"
SPOTCHECKS = ROOT / "data" / "spot-checks.json"
CLERK = "https://www.toronto.ca/legdocs/bylaws/lawmcode.htm"
PUBLIC = "https://www.toronto.ca/city-government/by-laws-municipal-code/municipal-code/"
BOUNDS = "https://www.toronto.ca/legdocs/bylaws/lawlists.htm"
SOURCES = {"clerk": CLERK, "public": PUBLIC, "bylaw_search": BOUNDS}
CHAPTER_PATH = re.compile(r"/legdocs/municode/(?:1184_|toronto-code-)([0-9]+)\.pdf")
BYLAW_PATH = re.compile(r"/legdocs/bylaws/([0-9]{4})/law([0-9]+)\.pdf")
BYLAW_ID = re.compile(r"([1-9][0-9]*)-([0-9]{4})")
SCHEDULE_DATE = re.compile(r"(?:updated up to|amendments up to) ([A-Za-z]+ [0-9]{1,2}, [0-9]{4})", re.I)
MAX_BYTES = 2_000_000


class CorpusError(ValueError):
    pass


def require(test, message):
    if not test:
        raise CorpusError(message)


def normalize(value):
    return " ".join(unicodedata.normalize("NFC", value).split())


def decode(data):
    # The Clerk legacy page uses Windows-1252 punctuation. The current site is UTF-8.
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252")


def city_link(value, origin):
    p = urlsplit(urljoin(origin, value))
    require(p.hostname == "www.toronto.ca" and p.scheme in {"http", "https"}
            and not p.username and not p.password and p.port is None,
            f"unexpected city document URL: {value}")
    require(not p.query and not p.fragment, f"unexpected document URL suffix: {value}")
    return urlunsplit(("https", p.hostname, p.path, "", ""))


class ChaptersHTML(HTMLParser):
    """Read cells/anchors from the three explicit chapter tables, not page navigation."""

    def __init__(self, view):
        super().__init__(convert_charrefs=True)
        self.view = view
        self.tables = {1: [], 2: [], 3: []}
        self.part = None
        self.table_depth = 0
        self.table_count = Counter()
        self.implicit_rows = 0
        self.row = None
        self.cell = None
        self.href = None
        self.label = []

    def finish_cell(self):
        if self.cell is not None:
            require(self.href is None, "unclosed table link")
            self.row.append(self.cell)
            self.cell = None

    def finish_row(self):
        if self.row is not None:
            self.finish_cell()
            if self.row:
                self.tables[self.part].append(self.row)
            self.row = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if not self.table_depth:
            if self.view == "clerk" and tag == "h2":
                self.part = {"I": 1, "II": 2, "III": 3}.get(attrs.get("id"), self.part)
            elif self.view == "public" and tag == "div":
                m = re.match(r"accordion-part-([123])-", attrs.get("id", ""))
                if m:
                    self.part = int(m.group(1))
            if tag == "table" and self.part is not None:
                if ("bylawDefault" if self.view == "clerk" else "cot-table") in attrs.get("class", "").split():
                    self.table_depth = 1
                    self.table_count[self.part] += 1
            return
        if tag == "table":
            self.table_depth += 1
        if self.table_depth != 1:
            return
        if tag == "tr":
            self.finish_row()
            self.row = []
        if tag in {"td", "th"}:
            if self.row is None:
                # HTML table parsing implies a row when <td> appears without <tr>.
                self.row = []
                self.implicit_rows += 1
            self.finish_cell()
            self.cell = {"tag": tag, "text": [], "links": []}
        if self.cell is not None and tag == "a" and "href" in attrs:
            require(self.href is None, "nested chapter-table link")
            self.href, self.label = attrs["href"], []
        if self.cell is not None and tag in {"br", "p", "i"}:
            self.cell["text"].append(" ")

    def handle_data(self, data):
        if self.table_depth == 1 and self.cell is not None:
            self.cell["text"].append(data)
            if self.href is not None:
                self.label.append(data)

    def handle_endtag(self, tag):
        if not self.table_depth:
            return
        if self.table_depth == 1:
            if tag == "a" and self.href is not None:
                self.cell["links"].append((self.href, normalize("".join(self.label))))
                self.href, self.label = None, []
            if tag in {"td", "th"}:
                self.finish_cell()
            if tag == "tr":
                self.finish_row()
            if tag == "table":
                self.finish_row()
        if tag == "table":
            self.table_depth -= 1


def parse_chapters(raw, view):
    source = SOURCES[view]
    html = decode(raw)
    parser = ChaptersHTML(view)
    parser.feed(html)
    parser.close()
    require(parser.table_depth == 0 and parser.table_count == {1: 1, 2: 1, 3: 1},
            f"{view}: expected exactly one table for each of three parts")
    chapters, decorative = [], 0
    for part, rows in parser.tables.items():
        require(rows and all(c["tag"] == "th" for c in rows[0]) and len(rows[0]) == 3,
                f"{view}: unexpected headers in part {part}")
        headers = [normalize("".join(c["text"])) for c in rows[0]]
        require(headers == ["Chapter", "Chapter Title", "Recent Amendments"],
                f"{view}: changed chapter index columns: {headers}")
        require(len(rows) >= 2, f"{view}: empty chapter table part {part}")
        for row in rows[1:]:
            require(len(row) == 3 and len(row[0]["links"]) <= 1 and all(c["tag"] == "td" for c in row),
                    f"{view}: malformed chapter row in part {part}: {row[0]}")
            label = normalize("".join(row[0]["text"]))
            links = row[0]["links"]
            m = re.fullmatch(r"Chapter ([0-9]+)", label)
            require(m, f"{view}: invalid chapter label {label!r}")
            chapter = int(m.group(1))
            url = city_link(links[0][0], source) if links else None
            title = normalize("".join(row[1]["text"]))
            note_date = None
            if "Note:" in title:
                title, note_text = (s.strip() for s in title.split("Note:", 1))
                m = SCHEDULE_DATE.search(note_text)
                require(chapter == 950 and m,
                        f"{view}: unknown chapter note in {chapter}; review source manually")
                note_date = datetime.strptime(m.group(1), "%B %d, %Y").date().isoformat()
            amendments = []
            for href, label in row[2]["links"]:
                # Some WordPress rows contain link anchors that display only
                # punctuation or nothing. Preserve their count, not a fake edge.
                visible = label.strip(" ,.;")
                if not visible:
                    decorative += 1
                    continue
                bylaw_link = city_link(href, source)
                # Source data can disagree; represent both, never infer the correct one.
                require(BYLAW_ID.fullmatch(visible),
                        f"{view}: unexpected visible amendment label {visible!r} in {chapter}")
                amendments.append({"id": visible, "url": bylaw_link})
            cell_text = normalize("".join(row[2]["text"]))
            without_number_labels = BYLAW_ID.pattern.replace("([1-9][0-9]*)", "[1-9][0-9]*").replace("([0-9]{4})", "[0-9]{4}")
            residue = re.sub(without_number_labels, "", cell_text).strip(" ,.;")
            require(not residue, f"{view}: unparsed amendment cell text in {chapter}: {residue!r}")
            visible_ids = re.findall(without_number_labels, cell_text)
            require(visible_ids == [a["id"] for a in amendments],
                    f"{view}: unlinked or multiply linked visible amendment in {chapter}: {visible_ids}")
            chapters.append({"id": chapter, "part": part, "title": title, "url": url,
                             "reserved": title.casefold() == "reserved",
                             "schedule_amendments_through": note_date, "amendments": amendments})
    # An intentionally independent index anchor pass guards the table selection.
    # Excludes former-city sidebar labels, because those do not start “Chapter”.
    direct_ids = [int(i) for i in re.findall(r">\s*Chapter\s+([0-9]+)\s*</(?:a|td)>", html, re.I)]
    require(direct_ids == [c["id"] for c in chapters],
            f"{view}: simple chapter-anchor inventory differs from the table extraction")
    return {"url": source, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
            "discarded_decorative_anchors": decorative,
            "implicit_rows": parser.implicit_rows, "chapters": chapters}


def parse_bounds(raw):
    html = decode(raw)
    pairs = re.findall(r"yearMaxMap\['([0-9]{4})'\]\s*=\s*([0-9]+)\s*;", html)
    bounds = [{"year": int(year), "max": int(maximum)} for year, maximum in reversed(pairs)]
    require(bounds and [b["year"] for b in bounds] == list(range(1998, bounds[-1]["year"] + 1)),
            "by-law form year bounds missing, duplicated, or unexpectedly ordered")
    return {"url": BOUNDS, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw), "years": bounds}


def capture(sources, as_of=None):
    return {"schema_version": 1,
            "captured_at": as_of or datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "clerk": parse_chapters(sources["clerk"], "clerk"),
            "public": parse_chapters(sources["public"], "public"),
            "bylaw_search": parse_bounds(sources["bylaw_search"])}


def validate(snapshot, rules):
    require(snapshot["schema_version"] == 1, "unsupported snapshot schema")
    as_of = datetime.fromisoformat(snapshot["captured_at"])
    require(as_of.utcoffset() is not None, "capture date must be time-zone aware")
    for view, url in SOURCES.items():
        meta = snapshot[view]
        require(meta["url"] == url and re.fullmatch(r"[0-9a-f]{64}", meta["sha256"])
                and type(meta["bytes"]) is int and meta["bytes"] > 0,
                f"invalid provenance for {view}")
    for view in ("clerk", "public"):
        src = snapshot[view]
        chapters = src["chapters"]
        numbers = [c["id"] for c in chapters]
        require(len(numbers) == len(set(numbers)), f"duplicate chapter ID in {view}")
        require(all(type(n) is int and n > 0 for n in numbers)
                and sorted(set(c["part"] for c in chapters)) == [1, 2, 3],
                f"invalid chapter IDs or part coverage: {view}")
        require([c["part"] for c in chapters] == sorted(c["part"] for c in chapters),
                f"unsorted parts in {view}")
        for c in chapters:
            if c["url"] is not None:
                m = CHAPTER_PATH.fullmatch(urlsplit(c["url"]).path)
                require(city_link(c["url"], CLERK) == c["url"] and m and int(m.group(1)) == c["id"],
                        f"chapter {c['id']} title/link key mismatch in {view}")
            require(c["title"] and c["reserved"] == (c["title"].casefold() == "reserved"),
                    f"incorrect reserve classification in {view} chapter {c['id']}")
            if c["schedule_amendments_through"]:
                require(c["id"] == 950, "unexpected chapter schedule annotation")
                date.fromisoformat(c["schedule_amendments_through"])
            ids = [a["id"] for a in c["amendments"]]
            require(len(ids) == len(set(ids)), f"duplicate amendment reference {view}:{c['id']}")
            for a in c["amendments"]:
                require(BYLAW_ID.fullmatch(a["id"]) and city_link(a["url"], CLERK) == a["url"]
                        and BYLAW_PATH.fullmatch(urlsplit(a["url"]).path),
                        f"invalid amendment reference {view}:{c['id']}")
    years = snapshot["bylaw_search"]["years"]
    require(years and [b["year"] for b in years] == list(range(1998, years[-1]["year"] + 1)),
            "missing or duplicate by-law search years")
    require(all(type(b["max"]) is int and b["max"] > 0 for b in years),
            "by-law search form bounds must be positive integers")
    index = {c["id"]: c for c in snapshot["clerk"]["chapters"]}
    ids = [r["id"] for r in rules]
    require(len(ids) == len(set(ids)) and ids, "duplicate or missing modeled rules")
    for r in rules:
        require(bool(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", r["id"])), "bad rule ID")
        c = index.get(r["chapter"])
        require(c is not None and not c["reserved"], f"unresolved rule chapter: {r['id']} -> {r['chapter']}")
        require(c["url"] is not None and r["url"] == c["url"],
                f"rule PDF mismatches catalogue source: {r['id']}")
        require(r["sections"] and all(s.startswith(f"{r['chapter']}-") for s in r["sections"]),
                f"unresolved in-chapter rule locator: {r['id']}")
        require(r["pdf_page"] >= 1 and re.fullmatch(r"[0-9a-f]{64}", r["pdf_sha256"]),
                f"invalid PDF verification metadata: {r['id']}")
        require(date.fromisoformat(r["edition_date"]) <= as_of.date(), f"future rule PDF edition: {r['id']}")
    return as_of.year


def view_diff(before, after):
    l = {c["id"]: c for c in before}
    r = {c["id"]: c for c in after}
    return {"only_left": sorted(l.keys() - r.keys()),
            "only_right": sorted(r.keys() - l.keys()),
            "different": [{"id": i, "fields": [k for k in l[i] if l[i][k] != r[i][k]]}
                          for i in sorted(l.keys() & r.keys()) if l[i] != r[i]]}


def audit(snapshot, rules):
    capture_year = validate(snapshot, rules)
    bounds = {b["year"]: b["max"] for b in snapshot["bylaw_search"]["years"]}
    counts, flagged = {}, []
    for view in ("clerk", "public"):
        chapters = snapshot[view]["chapters"]
        counts[view] = {"chapters": len(chapters), "reserved": sum(c["reserved"] for c in chapters),
                        "parts": {str(part): sum(c["part"] == part for c in chapters) for part in (1, 2, 3)},
                        "amendment_edges": sum(len(c["amendments"]) for c in chapters),
                        "distinct_amendment_ids": len({a["id"] for c in chapters for a in c["amendments"]}),
                        "decorative_anchors": snapshot[view]["discarded_decorative_anchors"],
                        "implicit_rows": snapshot[view]["implicit_rows"],
                        "unlinked_chapters": [c["id"] for c in chapters if c["url"] is None]}
        for c in chapters:
            for a in c["amendments"]:
                number, year = map(int, BYLAW_ID.fullmatch(a["id"]).groups())
                link_year, link_number = map(int, BYLAW_PATH.fullmatch(urlsplit(a["url"]).path).groups())
                flags = []
                if (year, number) != (link_year, link_number):
                    flags.append("label_url_mismatch")
                if year > capture_year:
                    flags.append("label_year_after_capture")
                if year not in bounds:
                    flags.append("year_not_in_search_form")
                elif number > bounds[year]:
                    flags.append("number_above_search_form_bound")
                if flags:
                    flagged.append({"view": view, "chapter": c["id"], **a, "flags": flags})
    return {"captured_at": snapshot["captured_at"], "counts": counts,
            "bylaw_search_years": len(bounds), "modeled_rules": len(rules),
            "clerk_vs_public": view_diff(snapshot["clerk"]["chapters"], snapshot["public"]["chapters"]),
            "flagged_amendment_links": flagged,
            "interpretation": "Index inconsistencies, not a decision about in-force law or URL availability."}


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def ls(value):
    # JSON quoting is also valid Lean for this corpus' printable UTF-8 strings.
    require(all(ord(c) >= 32 for c in value), "unexpected control in Lean string")
    return json.dumps(value, ensure_ascii=False)


def lean_list(items):
    return "[\n" + ",\n".join("  " + i for i in items) + "\n]"


def lean_catalogue(snapshot, rules):
    def chapter(c):
        amends = ", ".join(f'⟨{ls(a["id"])}, {ls(a["url"])}⟩' for a in c["amendments"])
        note = ("some " + ls(c["schedule_amendments_through"])) if c["schedule_amendments_through"] else "none"
        url = ("some " + ls(c["url"])) if c["url"] else "none"
        return f'⟨{c["id"]}, .part{c["part"]}, {ls(c["title"])}, {url}, {str(c["reserved"]).lower()}, {note}, [{amends}]⟩'

    def anchor(r):
        return (f'⟨{ls(r["id"])}, {r["chapter"]}, {ls(r["title"])}, {ls(r["url"])}, '
                f'[{", ".join(map(ls, r["sections"]))}], {r["pdf_page"]}, {ls(r["edition_date"])}, {ls(r["pdf_sha256"])}⟩')

    date_year = datetime.fromisoformat(snapshot["captured_at"]).year
    bounds = lean_list(f"⟨{b['year']}, {b['max']}⟩" for b in snapshot["bylaw_search"]["years"])
    return ("-- Generated by tools/corpus.py; edit the snapshots, not this file.\n"
            "import TorontoLaw.Source\n\nnamespace TorontoLaw\n\n"
            f'def captureTime : String := {ls(snapshot["captured_at"])}\n'
            f"def captureYear : Nat := {date_year}\n\n"
            f'def clerkIndex : List Chapter := {lean_list(map(chapter, snapshot["clerk"]["chapters"]))}\n\n'
            f'def publicIndex : List Chapter := {lean_list(map(chapter, snapshot["public"]["chapters"]))}\n\n'
            f'def bylawSearchBounds : List BylawBound := {bounds}\n\n'
            f'def ruleAnchors : List RuleAnchor := {lean_list(map(anchor, rules))}\n\n'
            "end TorontoLaw\n").encode()


def fetch(url):
    req = Request(url, headers={"User-Agent": "lean-toronto-law source reproducibility audit/0.1"})
    with urlopen(req, timeout=25) as response:
        p = urlsplit(response.geturl())
        require(p.scheme == "https" and p.hostname == "www.toronto.ca",
                f"unexpected response URL: {response.geturl()}")
        body = response.read(MAX_BYTES + 1)
    require(len(body) <= MAX_BYTES, f"snapshot larger than {MAX_BYTES} bytes")
    return body


def read_json(path):
    return json.loads(path.read_bytes())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    subs = p.add_subparsers(dest="cmd", required=True)
    c = subs.add_parser("capture", help="extract and validate new factual index snapshots")
    c.add_argument("--clerk", type=Path)
    c.add_argument("--public", type=Path)
    c.add_argument("--bylaw-search", type=Path)
    c.add_argument("--as-of", help="record an externally supplied, timezone-aware capture timestamp")
    c.add_argument("--out", type=Path, required=True)
    for name in ("generate", "check", "audit", "drift", "check-pdfs"):
        s = subs.add_parser(name)
        s.add_argument("--snapshot", type=Path, default=SNAPSHOT)
        s.add_argument("--rules", type=Path, default=RULES)
        if name == "drift":
            s.add_argument("--against", type=Path, help="read another normalized catalogue rather than fetching live")
            s.add_argument("--fail-on-drift", action="store_true")
    args = p.parse_args()
    rules = read_json(RULES if args.cmd == "capture" else args.rules)
    if args.cmd == "capture":
        inputs = {view: (getattr(args, view).read_bytes() if getattr(args, view) else fetch(url))
                  for view, url in SOURCES.items()}
        snapshot = capture(inputs, args.as_of)
        validate(snapshot, rules)
        args.out.write_bytes(json_bytes(snapshot))
        return 0
    snapshot = read_json(args.snapshot)
    report = audit(snapshot, rules)
    if args.cmd == "check-pdfs":
        expected = [{**r, "sha256": r["pdf_sha256"]} for r in rules] + read_json(SPOTCHECKS)["checks"]
        observed = []
        for r in expected:
            url = city_link(r["url"], CLERK)
            path = urlsplit(url).path
            require(CHAPTER_PATH.fullmatch(path) or BYLAW_PATH.fullmatch(path),
                    f"unexpected PDF locator for {r['id']}")
            body = fetch(url)
            require(body.startswith(b"%PDF-"), f"non-PDF response for {r['id']}")
            digest = hashlib.sha256(body).hexdigest()
            observed.append({"id": r["id"], "url": url, "match": digest == r["sha256"],
                             "expected_sha256": r["sha256"], "observed_sha256": digest})
        sys.stdout.buffer.write(json_bytes(observed))
        return 0 if all(r["match"] for r in observed) else 1
    if args.cmd == "drift":
        other = read_json(args.against) if args.against else capture({k: fetch(v) for k, v in SOURCES.items()})
        validate(other, rules)
        differences = {k: view_diff(snapshot[k]["chapters"], other[k]["chapters"]) for k in ("clerk", "public")}
        differences["search_form_changed"] = snapshot["bylaw_search"]["years"] != other["bylaw_search"]["years"]
        sys.stdout.buffer.write(json_bytes(differences))
        changed = differences["search_form_changed"] or any(any(differences[k].values()) for k in ("clerk", "public"))
        return 1 if changed and args.fail_on_drift else 0
    if args.cmd == "audit":
        sys.stdout.buffer.write(json_bytes(report))
        return 0
    outputs = {ROOT / "TorontoLaw" / "Generated.lean": lean_catalogue(snapshot, rules),
               ROOT / "results" / "audit.json": json_bytes(report)}
    for file, body in outputs.items():
        if args.cmd == "generate":
            file.write_bytes(body)
        else:
            require(file.is_file() and file.read_bytes() == body,
                    f"generated file drift: {file.relative_to(ROOT)} (run generate)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (CorpusError, OSError, KeyError, ValueError, TypeError) as e:
        print(f"corpus: {e}", file=sys.stderr)
        sys.exit(2)
