import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import compile_law
import provisions


def row(key, page, line, context=("article:II",), evidence="outline_and_text"):
    return dict(id=key, page=page, line=line, context=context, evidence=evidence)


class CompileLaw(unittest.TestCase):
    def test_multilevel_clause_crosses_page_and_raw_layout_remains_exact(self):
        pages = [
            ["TORONTO MUNICIPAL CODE", "CHAPTER 349, SAMPLE", "§ 349-5. Fixture.",
             "A. A specimen clause.", "   (1) First subclause.", "        (a) A deeper line.",
             "349-1    September 1, 2026", ""],
            ["TORONTO MUNICIPAL CODE", "CHAPTER 349, SAMPLE", "            Continues here.",
             "   (2) Its sibling.", "A clause wraps here as part of the sibling.",
             "[Amended by By-law 31-2026]", "", "§ 349-6. Another rule.", "B. New text.", ""],
        ]
        chapter = {"id": 349, "contents_boundary": [1, 3]}
        got = compile_law.classify(chapter, pages, [row("349-5", 1, 3), row("349-6", 2, 8)])
        self.assertEqual([[line for b in page for line in b.lines] for page in got], pages)
        continuing = next(b for b in got[1] if b.first_line == 3)
        self.assertEqual((continuing.provision.key, continuing.clause_path), ("349-5", ("A.", "(1)", "(a)")))
        sibling = next(b for b in got[1] if b.first_line == 4)
        self.assertEqual(sibling.clause_path, ("A.", "(2)"))
        editorial = next(b for b in got[1] if b.role == "editorial")
        self.assertEqual(editorial.mentions(), [(31, 2026)])
        self.assertEqual(editorial.clause_path, ())
        self.assertEqual(next(b for b in got[1] if b.first_line == 9).provision.key, "349-6")

    def test_ambiguous_heading_cannot_inherit_previous_section(self):
        lines = [["§ 349-5. Example.", "Its rule.", "§ 349-6. Ambiguous.", "Unassigned text."]]
        chapters = {"id": 349}
        locators = [row("349-5", 1, 1), row("349-6", 1, 3), row("349-7", 1, 3, ["article:III"])]
        r, = compile_law.classify(chapters, lines, locators)
        self.assertEqual([b.role for b in r], ["sectionHeading", "continuation", "unresolvedHeading", "unassigned"])
        self.assertIsNone(r[-1].provision)

    def test_one_heading_with_multiple_outline_paths_preserves_them(self):
        pages = [["§ 349-5. Example.", "The provision body."]]
        ch = {"id": 349}
        r, = compile_law.classify(ch, pages, [row("349-5", 1, 1, []), row("349-5", 1, 1, ["article:III"])])
        self.assertEqual(r[0].role, "sectionHeading")
        self.assertEqual(r[1].provision.outlines, ((), ("article:III",)))

    def test_contents_do_not_become_provision_bodies(self):
        pages = [["§ 349-5. Example."], ["§ 349-5. Example.", "Body."]]
        c = {"id":349, "contents_boundary":[2,1]}
        r = compile_law.classify(c, pages, [row("349-5", 1, 1, evidence="contents_only"), row("349-5", 2, 1)])
        self.assertEqual(r[0][0].role, "frontMatter")
        self.assertIsNone(r[0][0].provision)
        self.assertEqual(r[1][1].provision.key, "349-5")

    def test_same_size_source_substitution_is_rejected(self):
        pinned = b"%PDF-pinned"
        record = dict(status="captured", bytes=len(pinned), sha256=hashlib.sha256(pinned).hexdigest())
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "c349.pdf").write_bytes(b"%PDF-tamper")
            with self.assertRaisesRegex(provisions.CaptureError, "bytes differ"):
                provisions.source_file(base, "c349", record)

    def test_lean_quotes_escape_control_and_slashes(self):
        self.assertEqual(compile_law.text_lean('a\f"\\\n\ré'), r'"a\x0c\"\\\n\ré"')

    def test_generation_is_deterministic_and_contains_prose(self):
        c = dict(id=349,pages=1,printed_footer_dates=[],
                 capture=dict(url="https://example.com/fixture.pdf", sha256="0"*64, capture_utc="2026-01-10T00:00:00+00:00"))
        pages = [[ "§ 349-5. Fixture.", "A. This full line matters.", "  The continuation also matters." ]]
        a = compile_law.classify(c, pages, [row("349-5", 1, 1)])
        b = compile_law.classify(c, pages, [row("349-5", 1, 1)])
        source = compile_law.render_source(c,list(enumerate(a,1)))
        self.assertEqual(source, compile_law.render_source(c,list(enumerate(b,1))))
        self.assertIn("This full line matters.",source)
        self.assertIn("The continuation also matters.",source)
        self.assertIn('#["A."]',source)


if __name__ == "__main__":
    unittest.main()
