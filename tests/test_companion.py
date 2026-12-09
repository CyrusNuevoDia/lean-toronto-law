import copy
import io
import json
from pathlib import Path
import sys
from collections import defaultdict
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import companion
import schedule_feed


class CompanionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=json.loads((ROOT/'data'/'companion.json').read_text())
        cls.feed=json.loads((ROOT/'data'/'schedule-feed-summary.json').read_text())

    def test_frozen_companion_denominators(self):
        cov=companion.check(self.data)
        self.assertEqual((cov['zoning']['linksWithinCaptureScope'],cov['zoning']['retrieved']),(158,158))
        self.assertEqual((cov['traffic']['publishedSchedulePdfs'],cov['traffic']['retrieved']),(45,45))
        self.assertEqual(cov['zoning']['anchorsByPage'],11315)
        self.assertEqual(cov['traffic']['schedulePages'],3786)

    def test_first_last_and_non_integer_schedule_id(self):
        items={x['id']:x for x in self.data['trafficSchedules']}
        self.assertEqual(items['01']['sourceUrl'].split('-')[-1],'01.pdf')
        self.assertIn('950-1316B',items['17B']['firstPageSectionIds'])
        self.assertIn('950-1343',items['44']['firstPageSectionIds'])
        self.assertNotIn('17',items)

    def test_zoning_known_and_missing_sources(self):
        index=companion.reference_inventory(self.data['zoningPages'])
        self.assertIn(companion.ZROOT,index['1.5.1(1)'])
        self.assertIn('ZBL_NewProvision_Chapter900_2.htm',index['900.2.10(994)'])
        self.assertNotIn('9999.9999.9999',index)

    def test_mutations_in_scope_and_reference_verdict(self):
        snapshot=copy.deepcopy(self.data)
        snapshot['coverage']['zoning']['linksWithinCaptureScope']+=1
        with self.assertRaisesRegex(ValueError,'source availability ledger'):
            companion.check(snapshot)
        snapshot=copy.deepcopy(self.data)
        snapshot['regulationReferenceCandidates'][0][3]='fabricated'
        with self.assertRaisesRegex(ValueError,'resolution disagrees'):
            companion.check(snapshot)

    def test_no_false_resolution_for_missing_subanchor(self):
        known={'10.2.3(4)':['a.htm'], '5.1.3':['a.htm','b.htm']}
        self.assertEqual(companion.status_for('10.2.3(4)(C)',known),'only_a_parent_anchor_found')
        self.assertEqual(companion.status_for('5.1.3',known),'ambiguous_named_anchor')
        self.assertEqual(companion.status_for('9.8.7',known),'not_indexed_in_capture')

    def test_scope_rejects_external_and_adjacent_attachments(self):
        self.assertIsNone(companion.safe_relative('https://example.test/ZBL_NewProvision_Chapter1.htm',
                                                   companion.ZBASE,companion.ZFILE))
        self.assertIsNone(companion.safe_relative('../ZBL_NewProvision_Chapter1.htm',
                                                   companion.ZBASE,companion.ZFILE))

    def test_feed_agrees_with_schedule_pdf_universe(self):
        info=schedule_feed.check(self.feed)
        self.assertEqual(info['observedDetailRows'],78617)
        self.assertEqual(info['repeatedRecordIds'],0)
        self.assertEqual(set(info['scheduleTemplates']),{x['id'] for x in self.data['trafficSchedules']})
        self.assertEqual(info['latestActionSourceLabels']['Repealed'],14484)

    def test_bad_stream_not_silently_truncated(self):
        read=lambda s:list(schedule_feed.json_array(io.StringIO(s)))
        self.assertEqual(read('{"@odata.count":1,"value":[{"id":1}]}'),[(1,{'id':1})])
        for broken in ('{"@odata.count":1,"value":[{"id":1},]}','{"@odata.count":1,"value":[{"id":1}]'):
            with self.subTest(broken=broken), self.assertRaises(ValueError):
                read(broken)


if __name__=='__main__':
    unittest.main()
