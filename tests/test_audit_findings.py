"""Check the distinction between source evidence and extracted review candidates."""
import hashlib
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import audit_findings


class FindingsTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = audit_findings.Snapshot()

    def test_baseline_and_public_case_anchors(self):
        report = self.snapshot.report()
        self.assertEqual(audit_findings.encoded(report), (ROOT / "results/findings.json").read_text())
        doc = (ROOT / "AUDIT.md").read_text()
        findings = {row["id"]: row for row in report["findings"]}
        for key, review in findings.items():
            self.assertIn(f"## {key}: {review['title']}", doc)
        self.assertEqual(findings["TO-002"]["kind"], "reference_candidate")
        self.assertEqual(findings["TO-002"]["printed"], "349-4B")
        self.assertEqual(findings["TO-002"]["comparator_not_substitution"], "349-5B")
        self.assertEqual(findings["TO-004"]["status"], "closed_explained")

    def test_queues_have_explicit_denominators_and_pinpoints(self):
        report = self.snapshot.report()["counts"]
        municipal = self.snapshot.queues("municipal", "unresolved")
        self.assertEqual(len(municipal), report["municipal_body_by_result"]["unresolved_in_captured_chapter"])
        self.assertEqual(sum(report["municipal_body_by_result"].values()), report["municipal_body_candidates"])
        from_27 = [r for r in municipal if r["target"] == "591-10H"]
        self.assertEqual(len(from_27), 1)
        self.assertTrue(from_27[0]["source"]["url"].endswith("1184_027.pdf#page=89"))
        self.assertTrue(all(r["region"] == "body_candidate" for r in municipal))

        zoning = self.snapshot.queues("zoning", "unresolved")
        self.assertEqual(len(zoning), report["zoning_heuristic_by_result"]["not_indexed_in_capture"])
        from_347 = [r for r in zoning if r["printed_target"] == "40.10.2040(1)"]
        self.assertEqual(len(from_347), 1)
        self.assertTrue(from_347[0]["source"]["url"].endswith("#900.11.10(347)"))
        self.assertTrue(all("status" not in r for r in zoning))

    def test_review_rejects_changed_evidence(self):
        self.snapshot.zoning["ZBL_NewProvision_Chapter40_10.htm"]["anchors"].remove("40.10.20.40(1)")
        with self.assertRaisesRegex(ValueError, "TO-001"):
            self.snapshot.report()

    def test_same_size_pdf_tamper_fails_before_extraction(self):
        control = dict(self.snapshot.controls["1065-2022"])
        content = b"fixture A"
        control.update(bytes=len(content), sha256=hashlib.sha256(content).hexdigest())
        self.snapshot.controls = {"fixture": control}
        with tempfile.TemporaryDirectory() as tmp, patch.object(audit_findings.subprocess, "run") as poppler:
            raw = Path(tmp)
            (raw / control["file"]).write_bytes(b"fixture B")
            with self.assertRaisesRegex(ValueError, "bytes differ"):
                self.snapshot.replay_pdfs(raw)
            poppler.assert_not_called()

    def test_replay_rejects_lookalike_and_only_reads_selected_page(self):
        control = dict(self.snapshot.controls["1065-2022"])
        content = b"fixture"
        control.update(bytes=len(content), sha256=hashlib.sha256(content).hexdigest())
        self.snapshot.controls = {"fixture": control}
        with tempfile.TemporaryDirectory() as tmp, patch.object(audit_findings.subprocess, "run") as poppler:
            raw = Path(tmp)
            (raw / control["file"]).write_bytes(content)
            poppler.return_value = SimpleNamespace(stdout=b"C. 349-5A, 349-5B or 349-5E.")
            with self.assertRaisesRegex(ValueError, "citation not found"):
                self.snapshot.replay_pdfs(raw)
            self.assertEqual(poppler.call_args.args[0][1:6], ["-f", "2", "-l", "2", "-layout"])
            poppler.return_value = SimpleNamespace(stdout=b"C. 349-5A, 349-4B or 349-5E.")
            self.snapshot.replay_pdfs(raw)


if __name__ == "__main__":
    unittest.main()
