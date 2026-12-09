#!/usr/bin/env python3
"""Inventory the City's separate zoning consolidation and linked chapter 950 schedules."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urljoin, urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
ZBASE = 'https://www.toronto.ca/zoning/bylaw_amendments/'
ZROOT = 'ZBL_NewProvision_Chapter1.htm'
ZLANDING = ('https://www.toronto.ca/city-government/planning-development/'
            'zoning-by-law-preliminary-zoning-reviews/zoning-by-law-569-2013-2/')
TBASE = 'https://www.toronto.ca/legdocs/municode/'
TROOT = '1184_950.pdf'
ZFILE = re.compile(r'ZBL_NewProvision_Chapter\d+(?:_[A-Za-z0-9]+)*\.htm', re.I)
TFILE = re.compile(r'toronto-code-950-([0-9]{2}[A-Z]?)\.pdf')
ANCHOR = re.compile(r'[0-9]+(?:\.[0-9]+[A-Z]?){1,5}(?:\([0-9A-Z]+\))*', re.I)
TSECTION = re.compile(r'§\s*950\s*[-–−]\s*[0-9]+[A-Z]?', re.I)
ZREF = re.compile(r'\bregulations?\s+([0-9]+(?:\.[0-9]+[A-Z]?){2,5}(?:\s*\([0-9A-Z]+\))*)', re.I)
MAX_BODY = 64 * 1024 * 1024


def clean(text):
    return ' '.join(text.split())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def safe_relative(url, base, pattern):
    dest = urlparse(urljoin(base, url))
    expect = urlparse(base)
    leaf = dest.path.rsplit('/', 1)[-1]
    if (dest.scheme in ('http', 'https') and dest.hostname == expect.hostname
            and dest.path == expect.path + leaf and pattern.fullmatch(leaf)
            and not dest.query and not dest.username and not dest.password):
        return leaf, unquote(dest.fragment)
    return None


class Zoning(HTMLParser):
    def __init__(self, leaf: str):
        super().__init__(convert_charrefs=True)
        self.leaf = leaf
        self.names = Counter()
        self.links = set()
        self.unrecognized = Counter()
        self.other_local = set()
        self.current = None
        self.text = defaultdict(list)
        self.citations = set()

    def handle_data(self, text):
        if self.current:
            self.text[self.current].append(text)

    def summarize_citations(self):
        for source, parts in self.text.items():
            for match in ZREF.finditer(' '.join(parts)):
                target = re.sub(r'\s+', '', match[1])
                self.citations.add((source, target))
        self.text.clear()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for raw in dict.fromkeys([a.get('id'), a.get('name') if tag == 'a' else None]):
            if not raw:
                continue
            name = clean(unquote(raw))
            if ANCHOR.fullmatch(name):
                self.names[name] += 1
                self.current = name
            elif tag == 'a':
                self.unrecognized[name] += 1
        href = a.get('href')
        if tag == 'a' and href:
            url = urljoin(ZBASE + self.leaf, href.strip())
            recognized = safe_relative(url, ZBASE, ZFILE)
            if recognized:
                self.links.add(recognized)
            else:
                other = urlparse(url)
                if other.hostname == 'www.toronto.ca' and other.path.startswith(
                        '/zoning/bylaw_amendments/') and other.path.lower().endswith(('.htm','.html','.pdf')):
                    self.other_local.add(other.path)


def zoning(raw, leaf):
    result = Zoning(leaf)
    # The published HTML has legacy Windows-1252 in some leaves; all identifier
    # and file names we index are ASCII. Preserve source bytes separately.
    try:
        source = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        source = raw.decode('windows-1252', errors='replace')
    result.feed(source)
    result.close()
    result.summarize_citations()
    return result


def command(args):
    run = subprocess.run(args, check=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         timeout=90)
    return run.stdout


def schedules(root_pdf):
    urls = {}
    for line in command(['pdfinfo', '-url', str(root_pdf)]).splitlines():
        match = re.search(r'^\s*(\d+)\s+Annotation\s+(https?://\S+)', line)
        if match:
            leaf = safe_relative(match[2], TBASE, TFILE)
            if leaf:
                urls.setdefault(leaf[0], []).append(int(match[1]))
    if not urls:
        raise ValueError('parent traffic PDF did not yield separate schedule links')
    return {leaf: sorted(pages) for leaf, pages in sorted(urls.items())}


def fetch(raw_dir, base, leaf, refresh=False):
    local = raw_dir / leaf
    if local.is_file() and not refresh:
        return None
    url = base + leaf
    for attempt in range(2):
        try:
            req = Request(url, headers={'User-Agent': 'lean-toronto-law/0.2 (official public index audit)'})
            with urlopen(req, timeout=25) as response:
                actual = urlparse(response.geturl())
                if actual.scheme != 'https' or actual.hostname != 'www.toronto.ca':
                    raise ValueError(f'unexpected destination for {leaf}')
                data = response.read(MAX_BODY + 1)
            if not data or len(data) > MAX_BODY:
                raise ValueError('empty or oversized response')
            if leaf.endswith('.pdf') and not data.startswith(b'%PDF-'):
                raise ValueError('source did not return PDF bytes')
            if leaf.endswith('.htm') and not re.search(b'<html', data[:2500], re.I):
                raise ValueError('source did not return HTML bytes')
            local.write_bytes(data)
            return None
        except HTTPError as err:
            message = f'HTTP {err.code}'
            if err.code in (401, 403, 404, 429):
                return message
        except (OSError, URLError, ValueError) as err:
            message = type(err).__name__ + ': ' + str(err)
        if attempt == 0:
            time.sleep(1)
    return message


def ensure(raw_dir, base, leaves, errors, network):
    load = [leaf for leaf in sorted(leaves) if not (raw_dir / leaf).exists()]
    if not network:
        for leaf in load:
            if leaf not in errors:
                raise ValueError(f'missing raw input or recorded failure: {leaf}')
        return
    with ThreadPoolExecutor(max_workers=3) as pool:
        pending = []
        for leaf in load:
            pending.append((leaf,pool.submit(fetch,raw_dir,base,leaf)))
            time.sleep(0.23)
        for leaf,future in pending:
            result = future.result()
            if result is not None:
                errors[leaf] = result
            else:
                errors.pop(leaf, None)


def pdf_record(local, leaf, source_pages):
    pdf_info = command(['pdfinfo', str(local)])
    page_count = re.search(r'^Pages:\s*(\d+)', pdf_info, re.M)
    if not page_count:
        raise ValueError('missing PDF page count')
    first_page = command(['pdftotext','-f','1','-l','1','-layout',str(local),'-'])
    citations = list(dict.fromkeys(re.sub(r'[§\s]', '', s.replace('\u2013','-').replace('\u2212','-'))
                                    for s in TSECTION.findall(first_page)))
    raw = local.read_bytes()
    return {'id': TFILE.fullmatch(leaf)[1], 'sourceUrl': TBASE + leaf,
            'parentLinkPages': source_pages, 'sha256': sha(raw), 'bytes': len(raw),
            'pages': int(page_count[1]), 'firstPageSectionIds': citations}


def reference_inventory(pages):
    destinations = defaultdict(list)
    for p in pages:
        for value in p['anchors']:
            destinations[value].extend([p['leaf']] * p['duplicateAnchors'].get(value,1))
    return destinations


def status_for(target, destinations):
    direct = len(destinations.get(target, []))
    if direct > 1:
        return 'ambiguous_named_anchor'
    if direct == 1:
        return 'exactly_one_named_anchor'
    current = target
    while '(' in current:
        current = current[:current.rfind('(')]
        if destinations.get(current):
            return 'only_a_parent_anchor_found'
    return 'not_indexed_in_capture'


def build(raw_dir, errors, stamp, network=False):
    ensure(raw_dir, ZBASE, [ZROOT], errors, network)
    ensure(raw_dir, TBASE, [TROOT], errors, network)
    root_pdf = raw_dir / TROOT
    if not root_pdf.is_file() or not (raw_dir / ZROOT).is_file():
        raise ValueError('one of the official seed inputs is not available')
    links = schedules(root_pdf)
    ensure(raw_dir, TBASE, links, errors, network)
    agenda, sources = {ZROOT}, {}
    zone_records, unmatched_links = [], []
    while agenda:
        if len(sources) + len(agenda) > 350:
            raise ValueError('bounded crawl cap exceeded; update the explicitly scoped denominator')
        batch = sorted(agenda)
        agenda.clear()
        ensure(raw_dir, ZBASE, batch, errors, network)
        for leaf in batch:
            if not (raw_dir / leaf).is_file():
                sources[leaf] = None
                continue
            data = (raw_dir / leaf).read_bytes()
            parsed = zoning(data, leaf)
            sources[leaf] = parsed
            agenda.update(dep for dep, _ in parsed.links if dep not in sources and dep not in batch)
            zone_records.append({'leaf': leaf, 'url': ZBASE + leaf, 'sha256': sha(data),
                                 'bytes': len(data), 'anchors': sorted(parsed.names.keys()),
                                 'duplicateAnchors': {k:v for k,v in sorted(parsed.names.items()) if v > 1},
                                 'unclassifiedNamedAnchors': dict(sorted(parsed.unrecognized.items())),
                                 'otherCompanionLinks': sorted(parsed.other_local)})
    link_totals = Counter()
    for leaf, parsed in sorted(sources.items()):
        if parsed is None:
            continue
        for child, fragment in sorted(parsed.links):
            if not fragment or not ANCHOR.fullmatch(fragment):
                continue
            target = sources[child]
            state = ('target_source_unavailable' if target is None else
                     'missing_named_anchor_in_capture' if not target.names[fragment] else
                     'duplicate_target_anchor' if target.names[fragment] > 1 else 'found')
            link_totals[state] += 1
            if state != 'found':
                unmatched_links.append([leaf, child, fragment, state])
    refs = []
    ref_totals = Counter()
    destinations = reference_inventory(zone_records)
    for leaf, parsed in sorted(sources.items()):
        if parsed is None:
            continue
        for source, target in sorted(parsed.citations):
            state = status_for(target,destinations)
            refs.append([leaf,source,target,state])
            ref_totals[state] += 1
    traffic = []
    for leaf, parent_pages in links.items():
        if (raw_dir / leaf).is_file():
            traffic.append(pdf_record(raw_dir / leaf, leaf, parent_pages))
        else:
            traffic.append({'id':TFILE.fullmatch(leaf)[1], 'sourceUrl':TBASE+leaf,
                            'parentLinkPages':parent_pages, 'unavailable':errors[leaf]})
    expected = sorted(set(sources) | set(links) | {TROOT})
    return {'schemaVersion':1, 'observedAt':stamp,
            'coverage':{
                'traffic':{'parentUrl':TBASE+TROOT,'parentSha256':sha(root_pdf.read_bytes()),
                           'publishedSchedulePdfs':len(traffic),
                           'retrieved':sum('pages' in s for s in traffic),
                           'schedulePages':sum(s.get('pages',0) for s in traffic)},
                'zoning':{'indexUrl':ZBASE+ZROOT,'editionNoticeUrl':ZLANDING,
                          'cityWideAmendmentsThrough':'2026-04-30',
                          'siteSpecificAmendmentsThrough':'2024-07-31',
                          'linksWithinCaptureScope':len(sources),'retrieved':len(zone_records),
                          'anchorsByPage':sum(len(s['anchors']) for s in zone_records),
                          'distinctAnchorLabels':len({a for s in zone_records for a in s['anchors']}),
                          'explicitAnchorLinks':dict(sorted(link_totals.items())),
                          'heuristicRegulationReferences':dict(sorted(ref_totals.items()))},
            },
            'trafficSchedules':traffic,
            'zoningPages':sorted(zone_records, key=lambda r:r['leaf']),
            'anchorReview':unmatched_links,
            'regulationReferenceCandidates':refs,
            'sourceFailures':{leaf:errors[leaf] for leaf in expected if leaf in errors
                              and not (raw_dir / leaf).is_file()}}


def encoded(document):
    return (json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + '\n').encode()


def check(data):
    if data['schemaVersion'] != 1:
        raise ValueError('unsupported companion snapshot schema')
    cov = data['coverage']
    t, z = data['trafficSchedules'], data['zoningPages']
    ids = [r['id'] for r in t]
    if len(ids) != cov['traffic']['publishedSchedulePdfs'] or len(set(ids)) != len(ids):
        raise ValueError('duplicate or missing schedule rows')
    leaves = [r['leaf'] for r in z]
    if len(set(leaves)) != len(leaves):
        raise ValueError('duplicate zoning pages')
    failed = set(data['sourceFailures'])
    if ((set(leaves) & failed) or
        len(leaves) + sum(bool(ZFILE.fullmatch(x)) for x in failed) != cov['zoning']['linksWithinCaptureScope'] or
        {f'toronto-code-950-{r["id"]}.pdf' for r in t if 'unavailable' in r} !=
        {x for x in failed if TFILE.fullmatch(x)}):
        raise ValueError('source availability ledger does not cover the denominator')
    anchors = 0
    for page in z:
        names = page['anchors']
        if len(names) != len(set(names)) or any(not ANCHOR.fullmatch(k) for k in names):
            raise ValueError(f'duplicate or invalid anchor on {page["leaf"]}')
        anchors += len(names)
    if (sum('pages' in s for s in t) != cov['traffic']['retrieved']
            or sum(s.get('pages',0) for s in t) != cov['traffic']['schedulePages']
            or (len(leaves), anchors) != (cov['zoning']['retrieved'], cov['zoning']['anchorsByPage'])
            or len({a for r in z for a in r['anchors']}) != cov['zoning']['distinctAnchorLabels']):
        raise ValueError('coverage counts disagree with data')
    if sum(v for k,v in cov['zoning']['explicitAnchorLinks'].items() if k != 'found') != len(data['anchorReview']):
        raise ValueError('expected every unresolved or ambiguous hyperlink in review ledger')
    rows = data['regulationReferenceCandidates']
    per_page = {p['leaf']:set(p['anchors']) for p in z}
    lookup = reference_inventory(z)
    reviewed, classified = set(), Counter()
    for page, source, target, status in rows:
        key = (page,source,target)
        if key in reviewed or source not in per_page.get(page, set()):
            raise ValueError('duplicate candidate or unknown source anchor')
        if status_for(target, lookup) != status:
            raise ValueError('candidate resolution disagrees with the snapshot')
        reviewed.add(key)
        classified[status] += 1
    if dict(classified) != cov['zoning']['heuristicRegulationReferences']:
        raise ValueError('candidate verdict counts disagree with the snapshot')
    return cov


def render_lean(data):
    """A bounded certificate of exact identifier membership, not drafting intent."""
    keys = sorted({key for p in data['zoningPages'] for key in p['anchors']
                   if key.startswith('40.10.')})
    literals = ',\n'.join('  ' + json.dumps(k) for k in keys)
    return f"""-- Generated by tools/companion.py generate-lean. Do not edit.
import Std

namespace TorontoLaw.CompanionZoning

/-!
All distinct named anchor labels with prefix 40.10. in the captured city
office-consolidation HTML. The two strings below are independently read
from City By-law 333-2021 (LPAT) and the codified CR provision title page.
The certificate says nothing about effects, validity, or drafting intent.
-/
def crAnchorLabels : List String := [
{literals}
]

def exception347PrintedCitation : String := "40.10.2040(1)"
def dottedComparator : String := "40.10.20.40(1)"

theorem printedCitationNotIndexed :
    crAnchorLabels.contains exception347PrintedCitation = false := by decide

theorem dottedComparatorIndexed :
    crAnchorLabels.contains dottedComparator = true := by decide

end TorontoLaw.CompanionZoning
""".encode()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--snapshot',type=Path,default=ROOT/'data'/'companion.json')
    s = p.add_subparsers(dest='mode',required=True)
    s.add_parser('check')
    generate=s.add_parser('generate-lean')
    generate.add_argument('--output',type=Path,required=True)
    l = s.add_parser('lookup')
    l.add_argument('layer',choices=['zoning','schedule'])
    l.add_argument('key')
    for mode in ['capture','replay']:
        c=s.add_parser(mode)
        c.add_argument('--raw',type=Path,required=True)
        if mode=='capture':
            c.add_argument('--output',type=Path,required=True)
            c.add_argument('--observed-at',default=None)
    a=p.parse_args()
    if a.mode=='capture':
        a.raw.mkdir(parents=True,exist_ok=True)
        data=build(a.raw,{},a.observed_at or datetime.now(timezone.utc).isoformat(timespec='seconds'),True)
        check(data)
        a.output.write_bytes(encoded(data))
        print(json.dumps(data['coverage'],indent=2))
        return 0
    raw=a.snapshot.read_bytes()
    data=json.loads(raw)
    cov=check(data)
    cert=ROOT/'TorontoLaw'/'CompanionZoning.lean'
    if a.mode=='generate-lean':
        a.output.write_bytes(render_lean(data))
    elif a.mode=='replay':
        if encoded(build(a.raw, data['sourceFailures'], data['observedAt'])) != raw:
            raise ValueError('source bytes or regenerated metadata disagree with companion snapshot')
        print('Companion snapshot replayed byte for byte.')
    elif a.mode=='check':
        if cert.read_bytes()!=render_lean(data):
            raise ValueError('stale generated Lean zoning certificate')
        print(json.dumps(cov,indent=2))
    else:
        if a.layer=='schedule':
            records=[v for v in data['trafficSchedules'] if v['id']==a.key.upper().zfill(2)]
        else:
            records=[{'url':v['url']+'#'+a.key, 'duplicateAnchorOnPage':a.key in v['duplicateAnchors']}
                     for v in data['zoningPages'] if a.key in v['anchors']]
        if not records:
            print('Not indexed in the frozen companion sources; not a legal finding.',file=sys.stderr)
            return 1
        print(json.dumps(records,indent=2))
    return 0


if __name__=='__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as err:
        print(f'companion: {err}',file=sys.stderr)
        raise SystemExit(2)
