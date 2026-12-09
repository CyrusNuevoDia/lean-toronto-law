#!/usr/bin/env python3
"""Present a source-pinned review and separate queues of extracted candidates."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pdf_source(url, page, locus, **extra):
    return {"url": f"{url}#page={page}", "locus": locus, **extra}


class Snapshot:
    def __init__(self, root=ROOT):
        self.root = root
        self.catalogue = load(root / "data/catalogue.json")
        self.index_audit = load(root / "results/audit.json")
        provisions = root / "data/provisions"
        self.provisions = load(provisions / "sources.json")
        self.chapters = {r["id"]: r for r in self.provisions["chapters"]}
        self.references = rows(provisions / "references.jsonl")
        self.sections = rows(provisions / "sections.jsonl")
        self.companion = load(root / "data/companion.json")
        self.zoning = {r["leaf"]: r for r in self.companion["zoningPages"]}
        self.spots = {r["id"]: r for r in load(root / "data/spot-checks.json")["checks"]}
        self.controls = load(root / "data/audit-pdf-controls.json")["documents"]

    def chapter_source(self, chapter, page, locus):
        row = self.chapters[chapter]
        return pdf_source(row["url"], page, locus, sha256=row["capture"]["sha256"],
                          printed_editions=row["printed_footer_dates"])

    def zoning_source(self, leaf, anchor):
        row = self.zoning[leaf]
        return {"url": f"{row['url']}#{anchor}", "sha256": row["sha256"]}

    def control(self, identifier):
        row = self.controls[identifier]
        return pdf_source(row["url"], row["page"], f"{identifier}, {row['locus']}",
                          sha256=row["sha256"])

    def spot(self, key):
        row = self.spots[key]
        return pdf_source(row["url"], row["pdf_page"], row["observation"], sha256=row["sha256"])

    def queues(self, area, category):
        if area == "municipal":
            result = {
                "unresolved": "unresolved_in_captured_chapter",
                "ambiguous": "ambiguous_locator",
            }[category]
            return [
                {**row, "source": self.chapter_source(row["chapter"], row["page"], row["source_id"])}
                for row in self.references if row["region"] == "body_candidate" and row["result"] == result
            ]
        result = {
            "unresolved": "not_indexed_in_capture",
            "ambiguous": "ambiguous_named_anchor",
        }[category]
        return [
            {"source": self.zoning_source(leaf, anchor), "source_anchor": anchor,
             "printed_target": target, "result": verdict}
            for leaf, anchor, target, verdict in self.companion["regulationReferenceCandidates"]
            if verdict == result
        ]

    def findings(self):
        clause_page = {(row["id"], row["page"]) for row in self.sections
                       if row["evidence"] in {"outline_and_text", "text_body_candidate"}}
        index = {v: {r["id"]: r for r in self.catalogue[v]["chapters"]} for v in ("clerk", "public")}
        clerk, public = index["clerk"], index["public"]
        old, dotted = "40.10.2040(1)", "40.10.20.40(1)"
        exception, cr = "ZBL_NewProvision_Chapter900_11.htm", "ZBL_NewProvision_Chapter40_10.htm"
        anchor = "900.11.10(347)"
        require([exception, anchor, old, "not_indexed_in_capture"] in
                self.companion["regulationReferenceCandidates"] and
                all(old not in page["anchors"] for page in self.zoning.values()) and
                dotted in self.zoning[cr]["anchors"] and
                all(self.controls[key]["citation"] == old for key in
                    ("333-2021(LPAT)", "zoning-consolidation-part-3")),
                "TO-001: zoning citation evidence changed; review the finding")
        require({("349-4", 7), ("349-5", 9)} <= clause_page and
                all(self.controls[i]["citation"] == "349-4B" for i in ("803-2013", "1065-2022")),
                "TO-002: Animals source evidence changed; review the finding")
        require(any((r["source_id"], r["page"], r["target"]) == ("27-18.4", 89, "591-10H")
                    for r in self.queues("municipal", "unresolved")) and
                not any(r["id"] == "591-10H" for r in self.sections) and ("591-3.2", 10) in clause_page,
                "TO-003: council procedure citation evidence changed; review the finding")
        require(clerk[832]["reserved"] and not public[832]["reserved"] and
                clerk[832]["url"] == public[832]["url"] == self.spots["reserved-chapter"]["url"] and
                self.chapters[832]["capture"]["sha256"] == self.spots["reserved-chapter"]["sha256"],
                "TO-004: Chapter 832 evidence changed; review the finding")
        require(clerk[219]["url"] == self.spots["clerk-only-chapter-link"]["url"] and
                public[219]["url"] is None and
                self.chapters[219]["capture"]["sha256"] == self.spots["clerk-only-chapter-link"]["sha256"],
                "TO-005: Chapter 219 evidence changed; review the finding")
        require(all(index[v][611]["url"] is None and
                    any(a["url"] == self.spots["chapter-611-enactment"]["url"]
                        for a in index[v][611]["amendments"]) for v in ("clerk", "public")) and
                self.chapters[611]["status"] == "unlinked",
                "TO-006: Chapter 611 evidence changed; review the finding")
        catalogues = [{"url": self.catalogue[v]["url"], "sha256": self.catalogue[v]["sha256"]}
                      for v in ("clerk", "public")]
        finding_rows = [
            ("TO-001", "source_discrepancy", "open", "Zoning exception cites an unindexed number",
             {"printed": old, "comparator_not_substitution": dotted},
             [self.zoning_source(exception, anchor), self.control("333-2021(LPAT)"),
              self.control("zoning-consolidation-part-3"), self.zoning_source(cr, dotted)]),
            ("TO-002", "reference_candidate", "open", "Rescue-group clause cites a different exemption",
             {"printed": "349-4B", "comparator_not_substitution": "349-5B"},
             [self.chapter_source(349, 10, "349-5C"), self.chapter_source(349, 7, "349-4B"),
              self.chapter_source(349, 9, "349-5B"), self.control("803-2013"), self.control("1065-2022")]),
            ("TO-003", "reference_candidate", "open", "Council delegation cites an unindexed noise section",
             {"printed": "591-10H", "positive_control_not_substitution": "591-3.2"},
             [self.chapter_source(27, 89, "27-18.4A(3)"), self.chapter_source(591, 10, "591-3.2")]),
            ("TO-004", "source_discrepancy", "closed_explained", "Chapter 832 has a stale public index label",
             {"clerk_label": clerk[832]["title"], "public_label": public[832]["title"]},
             [*catalogues, self.spot("reserved-chapter"), self.spot("chapter-832-repeal")]),
            ("TO-005", "source_discrepancy", "open", "Chapter 219 links to a PDF in only one index",
             {"clerk_pdf": clerk[219]["url"], "public_pdf": None},
             [*catalogues, self.spot("clerk-only-chapter-link")]),
            ("TO-006", "coverage_gap", "open", "Chapter 611 lacks a consolidated PDF link in both indexes",
             {"clerk_pdf": None, "public_pdf": None},
             [*catalogues, self.spot("chapter-611-enactment")]),
        ]
        return [{"id": key, "kind": kind, "status": status, "title": title, **observed, "sources": sources}
                for key, kind, status, title, observed, sources in finding_rows]

    def report(self):
        zoning = self.companion["coverage"]["zoning"]
        body = Counter(r["result"] for r in self.references if r["region"] == "body_candidate")
        coverage = self.provisions["summary"]
        zoning_counts = Counter(r[3] for r in self.companion["regulationReferenceCandidates"])
        require(zoning_counts == zoning["heuristicRegulationReferences"], "Zoning reference totals disagree")
        require(len(self.references) == coverage["reference_occurrences"], "Municipal reference totals disagree")
        return {
            "schema": 1,
            "scope": "Pinned publication audit: not a finding of invalid law or an official correction.",
            "captured_at": {"indexes": self.catalogue["captured_at"], "zoning": self.companion["observedAt"],
                            "municipal": max(r["capture"]["capture_utc"] for r in self.chapters.values()
                                             if r["status"] == "parsed")},
            "counts": {
                "catalogue_chapters": len(self.chapters),
                "differing_catalogue_rows": len(self.index_audit["clerk_vs_public"]["different"]),
                "parsed_chapter_pdfs": coverage["chapter_pdfs_parsed"],
                "physical_pages": coverage["pages"],
                "marked_municipal_references": len(self.references),
                "municipal_body_candidates": sum(body.values()),
                "municipal_body_by_result": dict(body),
                "zoning_pages": len(self.zoning),
                "zoning_explicit_links_by_result": zoning["explicitAnchorLinks"],
                "zoning_heuristic_candidates": sum(zoning_counts.values()),
                "zoning_heuristic_by_result": dict(zoning_counts),
            },
            "findings": self.findings(),
        }

    def replay_pdfs(self, raw):
        for key, finding in self.controls.items():
            path = raw / finding["file"]
            got = path.read_bytes()
            require(len(got) == finding["bytes"] and hashlib.sha256(got).hexdigest() == finding["sha256"],
                    f"{key}: PDF bytes differ from the reviewed capture")
            page = str(finding["page"])
            layout = subprocess.run(
                ["pdftotext", "-f", page, "-l", page, "-layout", str(path), "-"],
                check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            ).stdout.decode("utf-8")
            citation = re.escape(finding["citation"])
            require(re.search(rf"(?<![\w.]){citation}(?!\w)", layout), f"{key}: printed citation not found")


def encoded(obj):
    return json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("report", help="print the reviewed findings and denominators as JSON")
    commands.add_parser("check", help="compare the regenerated report with the pinned baseline")
    queue = commands.add_parser("queue", help="print extraction candidates, not defects")
    queue.add_argument("area", choices=("municipal", "zoning"))
    queue.add_argument("--category", choices=("unresolved", "ambiguous"), default="unresolved")
    replay = commands.add_parser("replay-pdfs", help="verify exact PDF bytes and printed identifiers")
    replay.add_argument("--raw", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        snapshot = Snapshot()
        if args.command == "queue":
            candidates = snapshot.queues(args.area, args.category)
            print(encoded({"category": args.category, "area": args.area, "count": len(candidates),
                           "scope": "Extracted candidates only; no finding of invalid law.",
                           "candidates": candidates}), end="")
        elif args.command == "replay-pdfs":
            snapshot.replay_pdfs(args.raw)
            print(f"Verified the exact bytes and printed page identifiers for {len(snapshot.controls)} source PDFs.")
        else:
            report = encoded(snapshot.report())
            if args.command == "check":
                require(report == (ROOT / "results/findings.json").read_text(encoding="utf-8"),
                        "Reviewed baseline changed; inspect the proposed report before updating results/findings.json")
                print("Reviewed findings match the frozen snapshot.")
            else:
                print(report, end="")
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print(f"Toronto audit: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
