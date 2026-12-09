import csv
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import enactments


class ArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.manifest, cls.rows = enactments.load(ROOT / 'data')

    def test_snapshot_count_order_and_coverage(self):
        self.assertEqual(len(self.rows), 37151)
        self.assertEqual(min(self.rows), (1998, 1))
        self.assertEqual(max(self.rows), (2026, 1299))
        self.assertNotIn((2026, 587), self.rows)
        self.assertEqual(self.data, enactments.encode(self.rows))
        self.assertEqual(len(self.manifest['sources']), 3)

    def test_uses_visible_id_and_retains_sort_metadata(self):
        self.assertEqual(self.rows[(2005, 111)]['index_label'], '. 111-2005.')
        self.assertEqual(self.rows[(2006, 861)]['index_sort_number'], '860')
        self.assertTrue(self.rows[(2006, 861)]['document_url'].endswith('/2006/law0861.pdf'))
        self.assertFalse(self.rows[(1998, 497)]['document_url'])
        self.assertNotIn((2026, 999999), self.rows)

    def test_duplicate_rejected(self):
        first = next(csv.DictReader(io.StringIO(self.data.decode())))
        once = enactments.encode({(1998, 1): first})
        rowline = once.splitlines(keepends=True)[1]
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            enactments.decode(once + rowline)

    def test_changed_snapshot_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d)
            (target / 'enactments.csv').write_bytes(self.data.replace(b'law0001.pdf,1', b'law8142.pdf,1', 1))
            (target / 'enactments.sources.json').write_text(json.dumps(self.manifest))
            with self.assertRaisesRegex(ValueError, 'manifest disagree'):
                enactments.load(target)

    def test_independent_index_consistency(self):
        chapters = json.loads((ROOT / 'data' / 'catalogue.json').read_text())
        report = enactments.crosscheck(self.rows, chapters)
        self.assertEqual(report['clerk']['same_id_and_url'], 83)
        self.assertEqual(report['public']['same_id_and_url'], 73)
        for case in report.values():
            self.assertFalse(case['id_present_different_url'])
            self.assertFalse(case['not_listed_within_captured_years'])
        self.assertEqual(len(report['public']['outside_captured_years']), 24)

if __name__ == '__main__':
    unittest.main()
