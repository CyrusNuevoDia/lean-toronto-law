#!/usr/bin/env python3
"""Stream the City open-data chapter 950 export into a non-identifying audit summary."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = 'https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/package_show?id=traffic-and-parking-by-law-schedules'
CATALOGUE = 'https://open.toronto.ca/dataset/traffic-and-parking-by-law-schedules'
LICENSE = 'https://open.toronto.ca/open-data-licence/'
TEMPLATE = re.compile(r'950-(\d{1,2}[A-Z]?)')
STATUS = {'Active','Added','Amended','Draft','Enacted','Existing','Expiring','Future','New','Ok','Proposed',
          'Published','Repealed','Replaced','Rescinded','Scheduled','Superseded','Unknown',
          'Unpublished','published','unpublished','',None}
CHUNK = 1 << 20


def json_array(stream):
    """Consume the one value array; reject broken delimiters or a truncated export."""
    d = json.JSONDecoder()
    buf = stream.read(65536)
    start = re.search(r'"value"\s*:\s*\[', buf)
    if not start:
        raise ValueError("no value array in the OData header")
    count = re.search(r'"@odata\.count"\s*:\s*(\d+)', buf[:start.start()])
    if not count:
        raise ValueError('no source-declared row count')
    declared = int(count.group(1))
    prefix, pos = buf[:start.end()], start.end()
    wants_value = True
    seen = False
    while True:
        if len(buf) - pos < 16384:
            buf, pos = buf[pos:] + stream.read(CHUNK), 0
        while pos < len(buf) and buf[pos].isspace():
            pos += 1
        if pos >= len(buf):
            raise ValueError('truncated value array')
        if buf[pos] == ']':
            if wants_value and seen:
                raise ValueError('trailing comma in value array')
            trailer = buf[pos:] + stream.read(1048576)
            if stream.read(1):
                raise ValueError('unexpected extra content after value array')
            outer = json.loads(prefix + trailer)
            if outer.get('@odata.count') != declared or outer.get('value') != []:
                raise ValueError('inconsistent top-level source metadata')
            return
        if not wants_value:
            if buf[pos] != ',':
                raise ValueError('expected record separator')
            pos += 1
            wants_value = True
            continue
        while True:
            try:
                row, pos = d.raw_decode(buf, pos)
                break
            except json.JSONDecodeError as exc:
                if len(buf) - pos > 16*CHUNK:
                    raise ValueError('row is invalid or too large') from exc
                extra = stream.read(CHUNK)
                if not extra:
                    raise ValueError('unfinished record') from exc
                buf, pos = buf[pos:] + extra, 0
        if not isinstance(row,dict):
            raise ValueError('non-object value item')
        yield declared,row
        wants_value, seen = False, True


def template(raw):
    m = TEMPLATE.fullmatch(raw or '')
    return m.group(1).zfill(2) if m else None


def safe_status(value):
    # Fixed whitelist: do not republish arbitrary free text from a row.
    if not isinstance(value,str):
        return '(no value)'
    if value in STATUS:
        return value or '(blank)'
    return '(other source label)'


def scan(raw):
    count, declared, unfamiliar, without_id = 0, None, 0, 0
    grouped, actions, publication, identifiers = Counter(), Counter(), Counter(), set()
    with raw.open(encoding='utf-8-sig') as stream:
        for declared, row in json_array(stream):
            count += 1
            kind = template(row.get('templateId'))
            if kind:
                grouped[kind] += 1
            else:
                unfamiliar += 1
            actions[safe_status(row.get('latestRegulationActionByStatus'))] += 1
            publication[safe_status(row.get('regulationPubstatus'))] += 1
            ident = row.get('id')
            if isinstance(ident,(int,str)) and ident:
                identifiers.add(str(ident))
            else:
                without_id += 1
    if declared != count:
        raise ValueError(f'row count differs from source: read {count}, expected {declared}')
    return {
        'observedDetailRows':count, 'declaredDetailRows':declared, 'scheduleTemplates':dict(grouped),
        'unrecognizedTemplateRows':unfamiliar, 'rowsWithoutRecordId':without_id,
        'repeatedRecordIds':count-without_id-len(identifiers),
        'latestActionSourceLabels':dict(actions), 'publicationSourceLabels':dict(publication),
    }


def file_sha(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(4*CHUNK), b''):
            h.update(chunk)
    return h.hexdigest()


def evidence(raw, metadata, companion, stamp):
    package_doc=json.loads(metadata.read_text())
    if package_doc.get('success') is not True:
        raise ValueError('expected official CKAN package response')
    package=package_doc['result']
    resources=[r for r in package['resources'] if r['format'].upper()=='JSON']
    if len(resources)!=1 or package.get('license_id')!='open-government-licence-toronto':
        raise ValueError('unrecognized resource count, format, or license')
    resource=resources[0]
    known={row['id'] for row in companion['trafficSchedules']}
    audit=scan(raw)
    observed=set(audit['scheduleTemplates'])
    return {'schemaVersion':1,'observedAt':stamp,'catalogue':CATALOGUE,'packageMetadata':PACKAGE,
            'license':LICENSE,'attribution':'Contains information licensed under the Open Government Licence – Toronto.',
            'resource':{'url':resource['url'],'resourceId':resource['id'],'bytes':raw.stat().st_size,
                        'sha256':file_sha(raw),'packageLastRefreshed':package.get('last_refreshed'),
                        'packageMetadataModified':package.get('metadata_modified')},
            'audit':audit,'pdfScheduleIdsWithoutMatchingTemplate':sorted(known-observed),
            'templateIdsWithoutMatchingPdfSchedule':sorted(observed-known)}


def check(doc):
    if doc['schemaVersion']!=1:
        raise ValueError('unknown feed snapshot schema')
    a=doc['audit']
    n=a['observedDetailRows']
    if n!=a['declaredDetailRows'] or sum(a['scheduleTemplates'].values())+a['unrecognizedTemplateRows']!=n:
        raise ValueError('row count mismatch')
    if any(sum(a[k].values())!=n for k in ('publicationSourceLabels','latestActionSourceLabels')):
        raise ValueError('unaccounted source statuses')
    if not re.fullmatch(r'[0-9a-f]{64}',doc['resource']['sha256']):
        raise ValueError('invalid input digest')
    return a


def encode(doc):
    return (json.dumps(doc,indent=2,sort_keys=True,ensure_ascii=False)+'\n').encode()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--snapshot',type=Path,default=ROOT/'data'/'schedule-feed-summary.json')
    p.add_argument('--companion',type=Path,default=ROOT/'data'/'companion.json')
    s=p.add_subparsers(dest='mode',required=True)
    s.add_parser('check')
    for mode in ['capture','replay']:
        c=s.add_parser(mode)
        c.add_argument('--raw',type=Path,required=True)
        c.add_argument('--metadata',type=Path,required=True)
        if mode=='capture':
            c.add_argument('--output',type=Path,required=True)
            c.add_argument('--observed-at')
    a=p.parse_args()
    if a.mode=='check':
        doc=json.loads(a.snapshot.read_text())
        check(doc)
    else:
        companion=json.loads(a.companion.read_text())
        if a.mode=='capture':
            stamp=a.observed_at or datetime.now(timezone.utc).isoformat(timespec='seconds')
        else:
            stamp=json.loads(a.snapshot.read_bytes())['observedAt']
        doc=evidence(a.raw,a.metadata,companion,stamp)
        check(doc)
        if a.mode=='capture':
            a.output.write_bytes(encode(doc))
        elif a.snapshot.read_bytes()!=encode(doc):
            raise ValueError('replay differs from the frozen feed summary')
    print(json.dumps({
        'observedDetailRows':doc['audit']['observedDetailRows'],
        'templates':len(doc['audit']['scheduleTemplates']),
        'repeatedRecordIds':doc['audit']['repeatedRecordIds'],
        'unrecognizedTemplateRows':doc['audit']['unrecognizedTemplateRows'],
        'pdfScheduleIdsWithoutMatchingTemplate':doc['pdfScheduleIdsWithoutMatchingTemplate'],
        'templateIdsWithoutMatchingPdfSchedule':doc['templateIdsWithoutMatchingPdfSchedule'],
    },indent=2))
    return 0


if __name__=='__main__':
    try:
        raise SystemExit(main())
    except (OSError,ValueError,KeyError) as err:
        print(f'schedule-feed: {err}',file=sys.stderr)
        raise SystemExit(2)
