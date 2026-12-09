"""Offline parser, validation, and source reconciliation regressions."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("corpus", ROOT / "tools/corpus.py")
corpus = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(corpus)
S = json.loads((ROOT / "data/catalogue.json").read_bytes())
R = json.loads((ROOT / "data/rule-anchors.json").read_bytes())


class SnapshotTests(unittest.TestCase):
    def test_chapter_inventory_matches_but_content_can_differ(self):
        a = corpus.audit(S, R)
        for view in ("clerk", "public"):
            self.assertEqual(a["counts"][view]["parts"], {"1": 41, "2": 79, "3": 9})
        delta = a["clerk_vs_public"]
        self.assertEqual(delta["only_left"], [])
        self.assertEqual(delta["only_right"], [])
        self.assertIn({"id": 219, "fields": ["url"]}, delta["different"])
        self.assertIn({"id": 832, "fields": ["reserved", "title"]}, delta["different"])

    def test_unlinked_chapters_are_preserved(self):
        a = corpus.audit(S, R)
        self.assertEqual(a["counts"]["clerk"]["unlinked_chapters"], [611])
        self.assertEqual(a["counts"]["public"]["unlinked_chapters"], [219, 611])

    def test_all_three_parts_and_source_order(self):
        x = S["clerk"]["chapters"]
        self.assertEqual((x[0]["id"], x[-1]["id"]), (1, 950))
        unlinked = next(c for c in x if c["id"] == 611)
        self.assertEqual(unlinked["amendments"][0]["id"], "1513-2025")

    def test_missing_bound_is_not_false_availability(self):
        a = corpus.audit(S, R)
        self.assertEqual(a["bylaw_search_years"], 29)
        flags = next(f for f in a["flagged_amendment_links"] if f["id"] == "39-2027")
        self.assertEqual(flags["flags"], ["label_year_after_capture", "year_not_in_search_form"])
        y = next(x for x in S["bylaw_search"]["years"] if x["year"] == 2026)
        self.assertEqual(y["max"], 1299)

    def test_duplicate_chapter_fails_instead_of_silently_deduping(self):
        s = deepcopy(S)
        s["clerk"]["chapters"].insert(1, s["clerk"]["chapters"][0])
        with self.assertRaisesRegex(corpus.CorpusError, "duplicate chapter ID"):
            corpus.audit(s, R)

    def test_duplicate_amendment_fails_instead_of_silently_deduping(self):
        s = deepcopy(S)
        c = next(c for c in s["public"]["chapters"] if c["amendments"])
        c["amendments"] += c["amendments"][:1]
        with self.assertRaisesRegex(corpus.CorpusError, "duplicate amendment reference"):
            corpus.audit(s, R)

    def test_rule_missing_target_fail_closed(self):
        rs = deepcopy(R)
        rs[0]["chapter"] = 99999
        with self.assertRaisesRegex(corpus.CorpusError, "unresolved rule chapter"):
            corpus.audit(S, rs)

    def test_rule_mismatched_source_url_fails(self):
        rs = deepcopy(R)
        rs[0]["url"] = next(r["url"] for r in rs if r["chapter"] != rs[0]["chapter"])
        with self.assertRaisesRegex(corpus.CorpusError, "rule PDF mismatches catalogue source"):
            corpus.audit(S, rs)

    def test_link_mismatch_reported_not_fabricated(self):
        s = deepcopy(S)
        c = next(c for c in s["clerk"]["chapters"] if c["amendments"])
        a = c["amendments"][0]
        a["url"] = "https://www.toronto.ca/legdocs/bylaws/2025/law0001.pdf"
        flags = corpus.audit(s, R)["flagged_amendment_links"]
        self.assertTrue(any(f["id"] == a["id"] and "label_url_mismatch" in f["flags"] for f in flags))

    def test_cli_rejects_corrupt_snapshot_nonzero(self):
        s = deepcopy(S)
        s["clerk"]["chapters"].insert(1, s["clerk"]["chapters"][0])
        with tempfile.TemporaryDirectory() as d:
            q = Path(d) / "bad.json"
            q.write_bytes(corpus.json_bytes(s))
            r = subprocess.run([sys.executable, str(corpus.__file__), "check", "--snapshot", str(q)],
                               text=True, capture_output=True)
            self.assertEqual(r.returncode, 2)
            self.assertIn("duplicate chapter ID", r.stderr)


def table(part, row):
    roman = {1: "I", 2: "II", 3: "III"}[part]
    return (f'<h2 id="{roman}">Part {part}</h2><table class="bylawDefault">'
            '<tr><th>Chapter</th><th>Chapter Title</th><th>Recent Amendments</th></tr>'
            + row + '</table>')


class ParserTests(unittest.TestCase):
    def test_implicit_row_unlinked_chapter_and_decorative_anchors(self):
        doc = (table(1, '<td><a href="/legdocs/municode/1184_001.pdf">Chapter 1</a></td>'
                        '<td>General Provisions</td><td></td></tr>')
               + table(2, '<tr><td>Chapter 611</td><td>Pest Management on Private Property</td>'
                          '<td><a href="/legdocs/bylaws/2025/law1513.pdf">1513-2025</a>'
                          '<a href="/legdocs/bylaws/2025/law1513.pdf">, </a></td></tr>')
               + table(3, '<tr><td><a href="/legdocs/municode/1184_950.pdf">Chapter 950</a></td>'
                          '<td>Traffic and Parking<br>Note: Schedules have been updated up to June 25, 2026.</td>'
                          '<td></td></tr>')).encode()
        parsed = corpus.parse_chapters(doc, "clerk")
        self.assertEqual(parsed["implicit_rows"], 1)
        self.assertEqual(parsed["discarded_decorative_anchors"], 1)
        self.assertIsNone(parsed["chapters"][1]["url"])
        self.assertEqual(parsed["chapters"][2]["schedule_amendments_through"], "2026-06-25")
        self.assertEqual(parsed["chapters"][2]["title"], "Traffic and Parking")

    def test_missing_part_rejected(self):
        with self.assertRaisesRegex(corpus.CorpusError, "three parts"):
            corpus.parse_chapters(b"<html><body>upstream navigation changed</body></html>", "clerk")

    def test_unlinked_amendment_is_not_silently_dropped(self):
        row = '<tr><td>Chapter {}</td><td>Reserved</td><td>{}</td></tr>'
        bad = (table(1, row.format(1, "")) + table(2, row.format(611, "1513-2025"))
               + table(3, row.format(950, ""))).encode()
        with self.assertRaisesRegex(corpus.CorpusError, "unlinked or multiply"):
            corpus.parse_chapters(bad, "clerk")
