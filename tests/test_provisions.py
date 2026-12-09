import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / 'tools'))
import provisions as p
from provision_certificates import generate


# Locator controls read from the actual PDFs, chosen to include first, last,
# long tables, old-format headings and a known wrong front-contents location.
HOLDOUT_LOCATORS = [
    ('1-1', 2), ('19-1.1', 3), ('23-2.1', 2), ('27-1.1', 6),
    ('219-1', 5), ('349-5', 9), ('489-2', 2), ('591-2.3', 6),
    ('27-18.4', 89), ('667-8', 8), ('950-405', 29), ('950-1347', 68),
    # Independent second-reader check in the original City PDFs.
    ('179-4', 3), ('217-6', 9), ('545-293.4', 121), ('629-42', 44),
    ('880-2', 5), ('950-1001', 58),
]
# Whole selected PDF-page annotations for the supported marked numeric grammar:
# these include body citations, editorial mentions, reserved endpoints, list
# continuations and deliberate no-citation pages; section heads are not refs.
HOLDOUT_PAGES = {
    (27, 67): ['3-3A'],
    (23, 2): [],
    (489, 2): ['482-2B'],
    (489, 5): ['489-4','489-5','489-4'],
    (545, 76): ['545-40','545-66','545-67','545-122','545-123','545-130','545-131','545-152'],
    (667, 8): ['363-6','667-1','667-22','667-12'],
    (950, 29): ['950-1309','950-1309','950-1310','950-1311','950-1311'],
    (950, 68): [],
    (758, 10): ['758-6.3B','758-8.1','758-8.1'],
}


class FullSnapshot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((p.OUT/'sources.json').read_text())
        cls.catalog = json.loads(p.CAT.read_text())
        cls.sections = p.readrows(p.OUT/'sections.jsonl')
        cls.refs = p.readrows(p.OUT/'references.jsonl')

    def test_all_129_chapter_dispositions_explicit(self):
        m = self.manifest['summary']
        self.assertEqual((m['chapter_denominator'],m['chapter_pdfs_parsed']), (129,128))
        missing = [x['id'] for x in self.manifest['chapters'] if x['status'] != 'parsed']
        self.assertEqual(missing,[611])
        no_sections = [x['id'] for x in self.manifest['chapters'] if x['coverage'] == 'reserved_index_label']
        self.assertIn(832,no_sections)
        self.assertEqual(len(no_sections),9)
        self.assertEqual(m['amendment_candidates_printed_year_after_2026'],24)
        self.assertEqual((m['amendment_pdfs_captured'],m['amendment_pdf_heading_matches']), (88,88))
        self.assertGreater(m['observed_section_identities'],3000)

    def test_first_last_older_and_irregular_pdf_destinations(self):
        actual={(s['id'],s['page']) for s in self.sections if s['evidence'] != 'contents_only'}
        for pair in HOLDOUT_LOCATORS:
            with self.subTest(pair=pair):
                self.assertTrue(pair in actual,f'body locator missing: {pair}')
        self.assertNotIn(('19-1.1',1),actual)
        self.assertFalse(any(s['chapter']==832 for s in self.sections))

    def test_heldout_entire_pages_candidate_citations(self):
        for (ch,page),expected in HOLDOUT_PAGES.items():
            with self.subTest(chapter=ch, page=page):
                actual=[r['target'] for r in self.refs if (r['chapter'],r['page'])==(ch,page)]
                self.assertEqual(actual, expected)

    def test_distinguishes_current_looking_reference_from_editorial_history(self):
        a=[x for x in self.refs if x['source_id']=='27-18.4' and x['target']=='591-10H']
        self.assertTrue(any(x['result']=='unresolved_in_captured_chapter' and x['page']==89 for x in a))
        self.assertTrue(any(x['target']=='489-5' and x['result']=='editorial_history_mention' for x in self.refs))
        self.assertTrue(any(x['target']=='545-66' and x['result']=='reserved_display_mention' for x in self.refs))
        ref = dict(a[0],target='545-65')
        chapters = {x['id']:x for x in self.manifest['chapters']}
        self.assertEqual(p.classify(ref, {}, chapters),'target_printed_reserved_or_repealed_span')

    def test_duplicate_and_invalid_page_falsifiers(self):
        with self.assertRaisesRegex(p.CaptureError,'duplicate section locator'):
            p.validate(self.manifest,self.sections+[self.sections[0]],self.refs,self.catalog)
        edited=list(self.sections)
        edited[0]=dict(edited[0],page=999999)
        with self.assertRaisesRegex(p.CaptureError,'broken PDF page locator'):
            p.validate(self.manifest,edited,self.refs,self.catalog)
        tampered=list(self.refs)
        tampered[0]=dict(tampered[0],result='impossible_class')
        with self.assertRaisesRegex(p.CaptureError,'reference resolution mismatch'):
            p.validate(self.manifest,self.sections,tampered,self.catalog)

    def test_unknown_lookup_does_not_claim_absence(self):
        self.assertIsNone(p.lookup('591-10H',self.manifest,self.sections,self.refs))
        sample=p.lookup('591-3.2',self.manifest,self.sections,self.refs)
        self.assertIn('#page=10',sample['locators'][0]['url'])

    def test_ambiguous_competing_context_is_not_certified(self):
        s={'id':'1-1','chapter':1,'page':1,'context':['article:I'],
           'evidence':'outline_and_text','printed_markers':[]}
        other=dict(s,context=['schedule:A'])
        ch={1:{'status':'parsed','coverage':'numbered_provisions'}}
        ref={'target':'1-1','chapter':1,'region':'body_candidate','subdivision':''}
        self.assertEqual(p.classify(ref,{'1-1':[s,other]},ch),'ambiguous_locator')

    def test_cited_subdivision_not_mistaken_for_entire_reference(self):
        s={'id':'1-1','chapter':1,'page':1,'context':[],
           'evidence':'outline_and_text','printed_markers':[]}
        ch={1:{'status':'parsed','coverage':'numbered_provisions'}}
        ref={'target':'1-1','chapter':1,'region':'body_candidate','subdivision':'(A)'}
        self.assertEqual(p.classify(ref,{'1-1':[s]},ch),'parent_only_subdivision_unchecked')

    def test_temporal_signed_source_identity_preserved(self):
        sources = self.manifest['additional_source_controls']
        # The by-law may be linked from a City chapter in a later update.
        same = sources + self.manifest['amendments']
        relevant = [x['capture'] for x in same if x['capture'].get('url','').endswith('/2026/law0507.pdf')]
        self.assertEqual(len(relevant),1)
        self.assertEqual(relevant[0]['sha256'],'89adb4b4867b295e9a89eec7e8ce848408b32802e3e677a11eb5590914adca5a')

    def test_certificate_generator_refuses_falsely_resolved_target(self):
        bad = [{'result':'within_chapter_observed','target':'1-999999'}]
        with self.assertRaisesRegex(ValueError,'wrongly reported as observed'):
            generate(self.sections,bad)


class TokenGrammar(unittest.TestCase):
    def test_terminal_dot_nondigit_does_not_truncate_subdivisions(self):
        actual=list(p.reference_tokens(p.normalize('See §§ 27–1.1 and 27-1.2(3). 27-9 alone.')))
        self.assertEqual(actual, [('27-1.1','','marked'),('27-1.2','(3)','list_or_range_endpoint')])

    def test_declared_local_heading_pages_exclude_front_contents(self):
        pages=['§ 23-1. Title.\n§ 23-2. Title.',
               '§ 23-1. Title.\nSee § 23-2.\n§ 23-2. Title.']
        sections,refs,m = p.extract({'id':23},pages,[])
        self.assertEqual(m['contents_boundary'],[2,1])
        self.assertEqual([x['page'] for x in sections],[2,2])
        self.assertEqual(refs[0]['source_id'],'23-1')
