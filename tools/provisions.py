#!/usr/bin/env python3
"""Consolidated-city-code PDF provision locators and scoped citation observations."""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
CAT = ROOT / 'data/catalogue.json'
OUT = ROOT / 'data/provisions'
SCHEMA = 1
DIGEST = re.compile(r'[a-f0-9]{64}')
DASHES = str.maketrans({x: '-' for x in '‐‑‒–—−'})
SUFFIX = r'[A-Z]?\d+(?:\.\d+)*(?:[A-Z])?'
KEY = r'([1-9]\d{0,3})\s*-\s*(' + SUFFIX + ')'
TITLE = re.compile(r'^\s*(?:§\s*|section\s+)' + KEY + r'(?=\.(?:\s|$)|\s|$)', re.I)
BARE = re.compile(r'^\s*' + KEY + r'\.\s{2,}[A-Z\[]')
REF = re.compile(r'(?<!\w)(?:§{1,2}|sections?\b)\s*' + KEY
                 + r'(?P<sub>(?:\s*\([a-z0-9]+\))*)(?![\w-]|\.\d)', re.I)
CONT_REF = re.compile(r'\s*(?:,?\s*\b(?:and|or|to|through)\b|,)\s*(?:§{1,2}\s*)?' + KEY
                      + r'(?P<sub>(?:\s*\([a-z0-9]+\))*)(?![\w-]|\.\d)', re.I)
EDITORIAL = re.compile(r'^\s*(?:Editor[’\']s Note:|\[\s*(?:Amended|Added|History|Adopted)\b)', re.I)
SPECIFIC_MARKER = re.compile(r'^\s*[.\[( ]*\b(Reserved|Repealed)\b', re.I)
RESERVED_SPAN = re.compile(r'^\s*§{1,2}\s*(\d+)\s*-\s*(\d+)\s+(?:to|through)\s+(\d+)\s*-\s*(\d+)[.() ]*\b(Reserved|Repealed)\b', re.I)
RESERVED_DISPLAY = re.compile(r'^\s*§{1,2}.*\b(?:Reserved|Repealed)\b', re.I)
TABLE_AMOUNT = re.compile(r'^\s*§\s*\d+\s*-\s*\S+\s{2,}.+\s{2,}\$\s*\d')
CONTEXT = re.compile(r'^\s*(article|schedule|appendix|table)\s+([0-9]+(?:\.[0-9]+)*[A-Z]?|[IVXLCDM]+|[A-Z])\b', re.I)
FOOTER = re.compile(r'^\s*(\d+)-\d+\s{2,}((?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, \d{4})\s*$')
ARTICLE = re.compile(r'^(article|schedule|appendix|table):[A-Z0-9.]+$')
CATEGORIES = ('within_chapter_observed', 'other_chapter_observed', 'ambiguous_locator',
              'parent_only_subdivision_unchecked', 'contents_only', 'unresolved_in_captured_chapter',
              'target_chapter_not_extracted', 'outside_captured_chapter_universe',
              'editorial_history_mention', 'reserved_display_mention', 'table_label_mention',
              'target_printed_reserved_or_repealed', 'target_printed_reserved_or_repealed_span')

class CaptureError(ValueError):
    pass


def normalize(s):
    return unicodedata.normalize('NFKC', s).translate(DASHES)


def value(m):
    return f'{int(m[1])}-{m[2].upper()}'


def chapter_num(key):
    return int(key.partition('-')[0])


def sha(data):
    return hashlib.sha256(data).hexdigest()


def jbytes(x):
    return (json.dumps(x, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()


def linesbytes(rows):
    return b''.join((json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n').encode()
                    for x in rows)


def readrows(file):
    return [json.loads(s) for s in file.read_text().splitlines() if s]


def published_universe(catalog):
    versions = ['clerk', 'public']
    chapters = {}
    amendments = {}
    for view in versions:
        for x in catalog[view]['chapters']:
            n = x['id']
            row = chapters.setdefault(n, {'id': n, 'index_urls': {}, 'reserved_labels': {}})
            row['index_urls'][view] = x['url']
            row['reserved_labels'][view] = x['reserved']
            for a in x['amendments']:
                b = amendments.setdefault(a['id'], {'id': a['id'], 'index_urls': set(), 'chapter_ids': set()})
                if a['url']:
                    b['index_urls'].add(a['url'])
                b['chapter_ids'].add(n)
    for a in amendments.values():
        a['index_urls'] = sorted(a['index_urls'])
        a['chapter_ids'] = sorted(a['chapter_ids'])
    for row in chapters.values():
        urls = list(dict.fromkeys(u for u in row['index_urls'].values() if u))
        if len(urls) > 1:
            raise CaptureError(f"multiple different primary PDFs for chapter {row['id']}; review versions explicitly")
        row['url'] = urls[0] if urls else None
    return [row for n, row in sorted(chapters.items())], [amendments[k] for k in sorted(amendments, key=lambda x: tuple(map(int,x.split('-')[::-1])))]


def tools_status():
    def version(cmd):
        run = subprocess.run(cmd, text=True, capture_output=True, check=True)
        return (run.stdout or run.stderr).splitlines()[0]
    return {'pdftotext': version(['pdftotext', '-v']), 'qpdf': version(['qpdf', '--version'])}


def source_file(raw, key, record):
    p = raw / f'{key}.pdf'
    if record.get('status') != 'captured':
        if p.exists():
            raise CaptureError(f'{key}: unavailable source has a PDF not covered by its manifest')
        return None
    if not p.is_file():
        raise CaptureError(f'{p}: expected raw bytes are unavailable')
    if p.stat().st_size != record.get('bytes'):
        raise CaptureError(f'{p}: length differs from the capture manifest')
    with p.open('rb') as stream:
        if stream.read(5) != b'%PDF-':
            raise CaptureError(f'{p}: invalid PDF header')
        stream.seek(0)
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024**2), b''):
            digest.update(chunk)
        if digest.hexdigest() != record.get('sha256'):
            raise CaptureError(f'{p}: bytes differ from the capture manifest')
    return p


def get_layout(path):
    p = subprocess.run(['pdftotext', '-layout', str(path), '-'], capture_output=True, text=True, check=True)
    pages = p.stdout.split('\f')
    if pages[-1] == '':
        pages.pop()
    outlines = subprocess.run(['qpdf', '--json', '--json-key=outlines', str(path)], capture_output=True, text=True)
    if outlines.returncode not in (0, 3):
        raise CaptureError(f'PDF outline parser failed ({outlines.returncode})')
    return [normalize(x) for x in pages], json.loads(outlines.stdout).get('outlines', [])


def split_contents(headings):
    """Detect ordered front contents only when evidence reappears in sequence."""
    if len(headings) < 2:
        return None
    first = headings[0][0]
    for k in range(1, len(headings)):
        if headings[k][0] != first:
            continue
        lead = list(dict.fromkeys(x[0] for x in headings[:k]))
        # Published contents sometimes list maps/tables under the same section
        # as their parent schedule. Their repeated headings do not invalidate
        # a subsequently corroborated ordered contents/body boundary.
        if k > 1500 or len(lead) < k * .65:
            continue
        rest = [x[0] for x in headings[k: k + max(k * 2, 8)]]
        if k == 1:
            # Only a two-heading document that repeats a single section can
            # cleanly infer this otherwise weak boundary.
            if len(headings) == 2:
                return headings[k][1:3]
            continue
        found = 0
        ri = 0
        for item in lead:
            try:
                ri = rest.index(item, ri) + 1
                found += 1
            except ValueError:
                continue
        if found * 4 >= len(lead) * 3:
            return headings[k][1:3]
    return None


def heading_text(text):
    """Distinguish wrapped prose citations from a printed heading candidate."""
    m = TITLE.match(text) or BARE.match(text)
    if not m:
        return None
    title = text[m.end():].strip()
    if title.startswith('.'):
        title = title[1:].lstrip()
    if not title:
        return None  # A citation wrapped onto a line by itself, not a title.
    lead = title[0]
    if not (lead.isupper() or lead.isdigit() or lead in ('[', '(', '"', chr(39))):
        return None
    return m


def outline_sections(outlines, n, pages):
    found = collections.defaultdict(set)
    toc = {'seen': 0,'invalid_destination': 0}
    def walk(items, ctx):
        for x in items:
            title = normalize(x.get('title') or '')
            c = CONTEXT.match(title)
            path = ctx + (f'{c[1].lower()}:{c[2].upper()}',) if c else ctx
            pat = TITLE.match(title) or BARE.match(title)
            dest = x.get('destpageposfrom1')
            if pat and int(pat[1]) == n:
                toc['seen'] += 1
                if isinstance(dest, int) and 1 <= dest <= pages:
                    marker = SPECIFIC_MARKER.match(title[pat.end():])
                    found[value(pat)].add((path, dest, marker[1].lower() if marker else ''))
                else:
                    toc['invalid_destination'] += 1
            walk(x.get('kids') or [], path)
    walk(outlines, ())
    return found, toc


def reference_tokens(text):
    seen = set()
    for start in REF.finditer(text):
        chain = start
        mode = 'marked'
        while chain:
            label = (chain.start(1),chain.end(2))
            if label not in seen:
                seen.add(label)
                yield value(chain), re.sub(r'\s+', '', chain['sub']).upper(), mode
            chain = CONT_REF.match(text, chain.end())
            mode = 'list_or_range_endpoint'


def extract(chapter, pages, outline):
    n = chapter['id']
    text_hits = collections.defaultdict(list)
    headings = []
    dates = set()
    reserved_spans = []
    flags = collections.defaultdict(set)
    paragraphs = []
    for page, body in enumerate(pages, 1):
        lines = body.splitlines()
        paragraphs.append(lines)
        for line, text in enumerate(lines, 1):
            m = heading_text(text)
            if m and int(m[1]) == n:
                key = value(m)
                text_hits[key].append((page, line))
                headings.append((key, page, line))
                marker = SPECIFIC_MARKER.match(text[m.end():])
                if marker:
                    flags[(key,page)].add(marker[1].lower())
            span = RESERVED_SPAN.match(text)
            if span and int(span[1]) == n == int(span[3]) and int(span[2]) <= int(span[4]):
                reserved_spans.append({'first':int(span[2]),'last':int(span[4]),
                                       'marker':span[5].lower(),'page':page,'line':line})
            foot = FOOTER.match(text)
            if foot and int(foot[1]) == n:
                dates.add(foot[2])
    boundary = split_contents(headings)
    bookmarks, toc = outline_sections(outline, n, len(pages))
    sections = []
    starts = collections.defaultdict(list)
    for key in sorted(set(text_hits) | set(bookmarks)):
        tlocs = text_hits.get(key, [])
        bodylocs = [loc for loc in tlocs if boundary is None or loc >= boundary]
        locs = sorted(bookmarks.get(key, set()))
        outline_pages = set()
        if locs:
            # Duplicate outline items to the same page/scope collapse. Divergent
            # destinations/contexts stay explicit, as do corroborated text
            # headings not paired to any bookmark.
            by_location = collections.defaultdict(set)
            for path,page,marker in locs:
                if marker:
                    by_location[(path,page)].add(marker)
                else:
                    by_location[(path,page)]
            for (path,page),markers in sorted(by_location.items()):
                outline_pages.add(page)
                matching = [line for p, line in bodylocs if page == p]
                status = ('contents_only' if boundary and page < boundary[0] else ('outline_and_text' if matching else 'outline_only'))
                body_line = (matching[-1] if boundary is None else matching[0]) if matching else None
                row = {'chapter':n,'id':key,'context':list(path),'page':page,'line':body_line,
                       'text_heading_pages':sorted(set(p for p,_ in tlocs)),
                       'evidence':status, 'printed_markers':sorted(markers | flags[(key,page)])}
                sections.append(row)
                if body_line:
                    starts[page].append((body_line, (key, path)))
        evidence = ('text_body_candidate' if boundary and bodylocs else (
            'contents_only' if boundary else 'text_layout_unclassified'))
        # If no contents boundary could be measured and bookmarks exist, an
        # alternate text-only hit is too weak to call a separate destination.
        # With a boundary, retain every detected post-boundary physical page.
        available = ((bodylocs or tlocs) if boundary else tlocs[:1])
        if not boundary and locs:
            available = []
        if boundary and not bodylocs and locs:
            available = []
        emitted_pages=set()
        for page,line in available:
            if page in outline_pages or page in emitted_pages:
                continue
            emitted_pages.add(page)
            row = {'chapter':n,'id':key,'context':[],'page':page,'line':line,
                   'text_heading_pages':sorted(set(p for p,_ in tlocs)),
                   'evidence':evidence, 'printed_markers':sorted(flags[(key,page)])}
            sections.append(row)
            if evidence != 'contents_only':
                starts[page].append((line, (key, ())))
    reference_rows = []
    current = None
    for page, lines in enumerate(paragraphs, 1):
        editorial = False
        anchors = collections.defaultdict(list)
        for line, key in starts[page]:
            anchors[line].append(key)
        # A heading at which we cannot identify a source section doesn't assign
        # following prose to the previous section.
        for line, text in enumerate(lines, 1):
            if boundary and (page, line) < boundary:
                continue
            label = heading_text(text)
            own_heading = label and int(label[1]) == n
            if line in anchors:
                choices = set(anchors[line])
                current = next(iter(choices)) if len(choices) == 1 else None
            elif own_heading:
                # Non-selected duplicate or explicit contents may not begin the body.
                if not current or current[0] != value(label):
                    current = None
            if own_heading or not text.strip():
                editorial = False
            if own_heading or FOOTER.match(text):
                continue
            if EDITORIAL.match(text):
                editorial = True
            region = ('editorial_note' if editorial else (
                'reserved_display' if RESERVED_DISPLAY.match(text) else (
                    'table_label' if TABLE_AMOUNT.match(text) else 'body_candidate')))
            # Close a bracketed editor insertion after recording that line.
            if editorial and text.rstrip().endswith(']'):
                editorial = False
            # Permit only an explicit marker with target on the next line, or
            # section number split immediately after its dash. Keep start locator.
            # Do not join generic punctuation or multiple lines of tabular data.
            if line < len(lines) and (re.search(r'(?:§{1,2}|sections?)\s*$', text, re.I)
                or re.search(r'(?:§{1,2}|sections?)\s*\d{1,4}\s*-\s*$', text, re.I)):
                text += ' ' + lines[line].strip()
            for ordinal,(target,subs,kind) in enumerate(reference_tokens(text),1):
                ref = {'chapter':n,'source_id':current[0] if current else None,
                       'source_context':list(current[1]) if current else None,
                       'page':page,'line':line,'ordinal':ordinal,
                       'target':target,'subdivision':subs,'source_anchored':current is not None,
                       'region':region,'token_kind':kind}
                reference_rows.append(ref)
    info = {'pages':len(pages), 'text_pages':sum(bool(x.strip()) for x in pages),
            'contents_boundary':list(boundary) if boundary else None,
            'printed_footer_dates':sorted(dates), 'section_outline_entries':toc['seen'],
            'invalid_outline_destinations':toc['invalid_destination'],
            'text_heading_hits':len(headings),'section_rows':len(sections),
            'reference_rows':len(reference_rows),'printed_reserved_spans':reserved_spans}
    return sections, reference_rows, info


def classify(ref, ids, chapters):
    if ref['region'] != 'body_candidate':
        return {'editorial_note':'editorial_history_mention', 'reserved_display':'reserved_display_mention',
                'table_label':'table_label_mention'}[ref['region']]
    target = ref['target']
    n = chapter_num(target)
    if n not in chapters:
        return 'outside_captured_chapter_universe'
    if chapters[n]['status'] != 'parsed' or target not in ids and chapters[n]['coverage'] != 'numbered_provisions':
        return 'target_chapter_not_extracted'
    all_options = ids.get(target, [])
    options = [s for s in all_options if s['evidence'] != 'contents_only']
    if len(options) > 1:
        return 'ambiguous_locator'
    if all_options and not options:
        return 'contents_only'
    if options and options[0]['printed_markers']:
        return 'target_printed_reserved_or_repealed'
    if options and ref['subdivision']:
        return 'parent_only_subdivision_unchecked'
    if options:
        return 'within_chapter_observed' if n == ref['chapter'] else 'other_chapter_observed'
    if target[-1:].isalpha() and target[:-1] in ids and any(
            s['evidence'] != 'contents_only' for s in ids[target[:-1]]):
        return 'parent_only_subdivision_unchecked'
    part = target.partition('-')[2]
    if part.isdecimal() and any(a['first'] <= int(part) <= a['last']
                             for a in chapters[n].get('printed_reserved_spans', [])):
        return 'target_printed_reserved_or_repealed_span'
    return 'unresolved_in_captured_chapter'


def classified_refs(refs, sections, chapters):
    lookup = collections.defaultdict(list)
    for row in sections:
        lookup[row['id']].append(row)
    for row in refs:
        row['result'] = classify(row, lookup, chapters)


def fmt(manifest, sections, refs):
    s = linesbytes(sections)
    r = linesbytes(refs)
    board = manifest['chapters']
    manifest['summary'] = {
        'chapter_denominator':len(board),
        'chapter_pdfs_in_manifest':sum(x['url'] is not None for x in board),
        'chapter_pdfs_captured':sum(x['capture']['status']=='captured' for x in board),
        'chapter_pdfs_parsed':sum(x['status']=='parsed' for x in board),
        'pages':sum(x.get('pages',0) for x in board),
        'nontext_pages':sum(x.get('pages',0)-x.get('text_pages',0) for x in board),
        'chapters_with_observed_provisions':sum(x.get('section_rows',0)>0 for x in board),
        'observed_section_identities':len({x['id'] for x in sections}),
        'section_locator_rows':len(sections),
        'reference_occurrences':len(refs),
        'unanchored_reference_occurrences':sum(not x['source_anchored'] for x in refs),
        'sections_by_evidence':dict(sorted(collections.Counter(x['evidence'] for x in sections).items())),
        'refs_by_status':{k:sum(x['result']==k for x in refs) for k in CATEGORIES},
        'amendment_pdf_candidates':len(manifest['amendments']),
        'amendment_pdfs_captured':sum(x['capture']['status']=='captured' for x in manifest['amendments']),
        'amendment_pdf_heading_matches':sum(x['heading_check']['status']=='matches' for x in manifest['amendments']),
        'amendment_candidates_printed_year_after_2026':sum(x['printed_year_after_2026'] for x in manifest['amendments']),
        'section_jsonl_sha256':sha(s),'reference_jsonl_sha256':sha(r),
    }
    return {'sections.jsonl':s,'references.jsonl':r,'sources.json':jbytes(manifest)}


def amendment_first_page_identity(path, expected):
    if path is None:
        return {'printed_ids':[], 'status':'source_unavailable'}
    try:
        output = subprocess.run(['pdftotext','-layout','-l','1',str(path),'-'], timeout=90,
                                capture_output=True, text=True, check=True).stdout
    except (subprocess.SubprocessError, UnicodeError):
        return {'printed_ids':[], 'status':'first_page_parse_failed'}
    found=set()
    for line in normalize(output).splitlines()[:36]:
        # Match a standalone City heading only. Whitespace normalization is
        # important for 1517-2025, which encodes each letter/digit separately.
        compact=''.join(line.upper().split())
        m=re.fullmatch(r'(?:CITYOFTORONTO)?BY-LAW(?:NO\.?)?(\d{1,6}-\d{4})',compact)
        if m:
            found.add(m[1])
    return {'printed_ids':sorted(found), 'status':(
        'matches' if found=={expected} else ('unobserved' if not found else 'mismatch_or_ambiguous'))}


def build(raw, raw_manifest, catalog):
    universe, amendments = published_universe(catalog)
    seen = set()
    all_sections, all_refs = [], []
    for ch in universe:
        n = ch['id']
        if not ch['url']:
            ch['capture'] = {'status':'unlinked'}
            ch['status'] = 'unlinked'
            ch['coverage'] = 'no_document'
            continue
        k = f'c{n}'
        seen.add(k)
        rec = raw_manifest[k]
        if rec['url'] != ch['url']:
            raise CaptureError(f'{k}: capture URL differs from chapter index')
        ch['capture'] = rec
        path = source_file(raw, k, rec)
        if not path:
            ch['status'] = 'source_unavailable'
            ch['coverage'] = 'no_document'
            continue
        try:
            pages, outline = get_layout(path)
            sections, refs, stats = extract(ch, pages, outline)
        except (subprocess.SubprocessError, CaptureError, UnicodeError, json.JSONDecodeError) as exc:
            ch['status'] = 'parse_failed'
            ch['coverage'] = 'no_extraction'
            ch['parse_failure'] = str(exc)
            continue
        ch.update(stats)
        ch['status'] = 'parsed'
        ch['coverage'] = 'numbered_provisions' if sections else (
            'reserved_index_label' if any(ch['reserved_labels'].values()) else (
                'no_numbered_headings' if stats['text_pages'] else 'no_text'))
        all_sections.extend(sections)
        all_refs.extend(refs)
    for a in amendments:
        n = int(a['id'].split('-')[-1])
        k = f"a{a['id']}"
        a['printed_year_after_2026'] = n > 2026
        if not a['index_urls']:
            a['capture'] = {'status':'unlinked'}
            a['heading_check'] = amendment_first_page_identity(None, a['id'])
        elif len(a['index_urls']) != 1:
            raise CaptureError(f'{k}: alternate source URLs need explicit disambiguation')
        else:
            seen.add(k)
            a['capture'] = raw_manifest[k]
            if a['index_urls'][0] != a['capture']['url']:
                raise CaptureError(f'{k}: capture URL not the published amendment URL')
            path=source_file(raw, k, a['capture'])
            a['heading_check'] = amendment_first_page_identity(path,a['id'])
    extra = []
    for k in sorted(set(raw_manifest) - seen):
        if k != 'a507-2026':
            raise CaptureError(f'{k}: unclassified capture')
        source_file(raw, k, raw_manifest[k])
        extra.append({'purpose':'Independent temporal control for the Chapter 832 repeal',
                      'capture':raw_manifest[k]})
    classified_refs(all_refs, all_sections, {x['id']:x for x in universe})
    manifest = {'schema':SCHEMA,'parser_tools':tools_status(),'chapters':universe,'amendments':amendments,
                'additional_source_controls':extra}
    return fmt(manifest, all_sections, all_refs)


def validate(manifest, sections, refs, catalog):
    if manifest.get('schema') != SCHEMA:
        raise CaptureError('unsupported snapshot schema')
    expected, amend = published_universe(catalog)
    chs = {x['id']:x for x in manifest['chapters']}
    if len(chs) != len(expected) or len(manifest['chapters']) != len(expected):
        raise CaptureError('duplicate or missing chapter denominator')
    for a in expected:
        n = a['id']
        if n not in chs or any(chs[n].get(k) != v for k,v in a.items()):
            raise CaptureError(f'chapter {n} disagrees with v1 public indexes')
    if [dict((k,x.get(k)) for k in ('id','index_urls','chapter_ids')) for x in manifest['amendments']] != amend:
        raise CaptureError('amendment denominator differs from chapter indexes')
    for a in manifest['amendments']:
        rec=a['heading_check']
        if (rec['status']=='matches') != (rec['printed_ids']==[a['id']]):
            raise CaptureError(f'inconsistent first-page identity on {a["id"]}')
    for x in manifest['chapters'] + manifest['amendments'] + manifest['additional_source_controls']:
        capture = x['capture']
        if capture['status']=='captured':
            if not DIGEST.fullmatch(capture.get('sha256','')) or capture.get('bytes',0)<=0:
                raise CaptureError('malformed source identity')
    seen = set()
    page_lens = {n: v.get('pages',0) for n,v in chs.items()}
    sid = collections.defaultdict(set)
    for row in sections:
        n = row['chapter']
        loc = (row['id'],tuple(row['context']),row['page'])
        if loc in seen:
            raise CaptureError(f'duplicate section locator: {loc}')
        seen.add(loc)
        if not re.fullmatch(KEY, row['id']) or chapter_num(row['id']) != n:
            raise CaptureError(f'noncanonical or foreign heading {row["id"]}')
        if not 1 <= row['page'] <= page_lens.get(n,0):
            raise CaptureError(f'broken PDF page locator for {row["id"]}')
        if any(not ARTICLE.fullmatch(c) for c in row['context']):
            raise CaptureError(f'malformed article/schedule context for {row["id"]}')
        if any(x not in ('reserved','repealed') for x in row['printed_markers']):
            raise CaptureError(f'invalid printed status marker for {row["id"]}')
        if any(not 1 <= p <= page_lens[n] for p in row['text_heading_pages']):
            raise CaptureError(f'broken heading evidence page for {row["id"]}')
        sid[n].add((row['id'], tuple(row['context'])))
    seen.clear()
    for row in refs:
        n = row['chapter']
        loc = n,row['page'],row['line'],row['ordinal']
        if loc in seen:
            raise CaptureError(f'duplicate citation occurrence {loc}')
        seen.add(loc)
        if not 1 <= row['page'] <= page_lens.get(n,0) or row['line'] < 1 or row['ordinal']<1:
            raise CaptureError(f'broken citation locator {loc}')
        if row['source_id'] is not None and (row['source_id'], tuple(row['source_context'])) not in sid[n]:
            raise CaptureError(f'broken citation source {row["source_id"]}')
        if row['source_anchored'] != (row['source_id'] is not None) or (row['source_id'] is None) != (row['source_context'] is None):
            raise CaptureError('false source anchor flag')
        if row['region'] not in ('body_candidate','editorial_note','reserved_display','table_label') or row['token_kind'] not in ('marked','list_or_range_endpoint'):
            raise CaptureError('unrecognized citation source region or token')
        if not re.fullmatch(KEY, row['target']):
            raise CaptureError('noncanonical citation target')
    actual = [row['result'] for row in refs]
    classified_refs(refs,sections,chs)
    if actual != [row['result'] for row in refs]:
        raise CaptureError('reference resolution mismatch')
    c1,c2=collections.Counter(s['chapter'] for s in sections),collections.Counter(r['chapter'] for r in refs)
    if any(ch.get('section_rows',0)!=c1[n] or ch.get('reference_rows',0)!=c2[n] for n,ch in chs.items()):
        raise CaptureError('chapter extraction counts do not reconcile')
    return fmt(manifest,sections,refs)


def lookup(q, manifest, sections, refs):
    chapters={x['id']:x for x in manifest['chapters']}
    result=[]
    for row in sections:
        if row['id']!=q:
            continue
        ch=chapters[row['chapter']]
        row=dict(row)
        row['url']=f"{ch['url']}#page={row['page']}"
        result.append(row)
    if not result:
        return None
    outbound=[r for r in refs if r['source_id']==q]
    inbound=[r for r in refs if r['target']==q]
    return {'query':q,'locators':result,'outbound':outbound,'inbound':inbound}


def frozen_capture(manifest):
    records = {f"c{x['id']}":x['capture'] for x in manifest['chapters'] if x['url']}
    records.update({f"a{x['id']}":x['capture'] for x in manifest['amendments'] if x['index_urls']})
    for x in manifest['additional_source_controls']:
        control=x['capture']
        if not control['url'].endswith('/2026/law0507.pdf'):
            raise CaptureError('unrecognized supplemental replay source')
        records['a507-2026'] = control
    return records


def compare_snapshots(before, after):
    old={r['id']:r for r in before['chapters']}
    new={r['id']:r for r in after['chapters']}
    changed=[]
    for n in sorted(old.keys() | new.keys()):
        def projection(row):
            if not row:
                return None
            return {k:row.get(k) for k in ('status','section_rows','reference_rows','contents_boundary')} | {
                'url':row['url'],'sha256':row['capture'].get('sha256')}
        a,b=projection(old.get(n)),projection(new.get(n))
        if a!=b:
            changed.append({'chapter':n,'before':a,'after':b})
    return changed


def main(argv=None):
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--dir',type=Path,default=OUT)
    actions=cli.add_subparsers(dest='action',required=True)
    actions.add_parser('check')
    actions.add_parser('audit')
    actions.add_parser('capture-manifest')
    d=actions.add_parser('diff')
    d.add_argument('other',type=Path,help='path to the other sources.json')
    query=actions.add_parser('lookup')
    query.add_argument('provision')
    match=actions.add_parser('citations')
    match.add_argument('--target')
    match.add_argument('--chapter',type=int)
    match.add_argument('--result',choices=CATEGORIES)
    for action in ('generate','replay'):
        p=actions.add_parser(action)
        p.add_argument('--raw',required=True,type=Path)
        p.add_argument('--capture-manifest',required=(action=='generate'),type=Path)
    args=cli.parse_args(argv)
    catalog=json.loads(CAT.read_text())
    if args.action in ('generate','replay'):
        raw_manifest = (json.loads(args.capture_manifest.read_text()) if args.capture_manifest else
                        frozen_capture(json.loads((args.dir/'sources.json').read_text())))
        outputs=build(args.raw,raw_manifest,catalog)
        if args.action=='generate':
            args.dir.mkdir(parents=True,exist_ok=True)
            for name,b in outputs.items():
                (args.dir/name).write_bytes(b)
        else:
            for name,b in outputs.items():
                if (args.dir/name).read_bytes()!=b:
                    raise CaptureError(f'{name}: raw replay differs')
        report=json.loads(outputs['sources.json'])
        print(json.dumps(report['summary'], indent=2, sort_keys=True))
        return 0
    m=json.loads((args.dir/'sources.json').read_text())
    s=readrows(args.dir/'sections.jsonl')
    r=readrows(args.dir/'references.jsonl')
    outputs=validate(m,s,r,catalog)
    for name,b in outputs.items():
        if (args.dir/name).read_bytes()!=b:
            raise CaptureError(f'{name}: offline consistency or byte check differs')
    if args.action=='lookup':
        q=lookup(normalize(args.provision).strip().upper(), m, s, r)
        if q is None:
            print('No locator in this captured snapshot (not a legal absence finding).',file=sys.stderr)
            return 1
        print(json.dumps(q,indent=2,sort_keys=True))
    elif args.action=='citations':
        if args.target is None and args.chapter is None and args.result is None:
            cli.error('citations requires --target, --chapter, or --result')
        q = normalize(args.target).strip().upper() if args.target else None
        matched=[x for x in r if (q is None or x['target']==q) and
                 (args.chapter is None or x['chapter']==args.chapter) and
                 (args.result is None or x['result']==args.result)]
        sys.stdout.write(linesbytes(matched).decode())
    elif args.action=='audit':
        print(json.dumps(m['summary'],indent=2,sort_keys=True))
    elif args.action=='capture-manifest':
        sys.stdout.write(jbytes(frozen_capture(m)).decode())
    elif args.action=='diff':
        print(json.dumps(compare_snapshots(m,json.loads(args.other.read_text())),indent=2,sort_keys=True))
    else:
        print(f"Verified {len(m['chapters'])} chapter dispositions, {len(s)} section locators, {len(r)} classified reference observations.")
    return 0

if __name__=='__main__':
    try:
        raise SystemExit(main())
    except (CaptureError,KeyError,OSError,TypeError) as exc:
        print(f'provisions: {exc}',file=sys.stderr)
        raise SystemExit(2)
