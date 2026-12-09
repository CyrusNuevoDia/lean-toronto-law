#!/usr/bin/env python3
"""Audit the factual ID/link layer of Toronto's three published by-law indexes."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import re
import sys
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
BASE = 'https://www.toronto.ca/city-government/by-laws-municipal-code/bylaws/'
SOURCES = (
    ('by-laws-1998-to-2009', 1998, 2009),
    ('by-laws-2010-to-2019', 2010, 2019),
    ('by-laws-2020s', 2020, 2026),
)
FIELDS = ('id', 'index_label', 'document_url', 'index_sort_number')
ID_RE = re.compile(r'([1-9][0-9]*)[\-–]([0-9]{4})')
PDF_RE = re.compile(r'/legdocs/bylaws/([0-9]{4})/law([0-9]+)\.pdf', re.I)


def sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def identity(label: str) -> tuple[int, int]:
    # The City's 2005 table displays ". 111-2005."; preserve the display
    # spelling separately. Only surrounding dots/space are normalized.
    m = ID_RE.fullmatch(label.strip('. '))
    if not m:
        raise ValueError(f'unrecognized by-law label {label!r}')
    number, year = map(int, m.groups())
    return year, number


def canonical(key: tuple[int, int]) -> str:
    return f'{key[1]}-{key[0]}'


class Index(HTMLParser):
    """Read the first, integer-sorted cell of each official index row."""
    def __init__(self, url: str):
        super().__init__(convert_charrefs=True)
        self.url = url
        self.in_row = False
        self.first_cell = False
        self.current = None
        self.entries = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'tr':
            self.in_row, self.first_cell = True, True
        if tag in ('td', 'th') and self.in_row and self.first_cell:
            self.first_cell = False
            if tag == 'td' and re.fullmatch(r'[0-9]+', attrs.get('data-order') or ''):
                self.current = [int(attrs['data-order']), [], []]
        if tag == 'a' and self.current and attrs.get('href'):
            self.current[2].append(urljoin(self.url, attrs['href']))

    def handle_endtag(self, tag):
        if tag == 'td' and self.current is not None:
            n, pieces, hrefs = self.current
            label = ' '.join(''.join(pieces).split())
            key = identity(label)
            if len(hrefs) > 1:
                raise ValueError(f'{self.url}: ambiguous document link for {label!r}')
            href = hrefs[0] if hrefs else ''
            self.entries.append((key, dict(zip(FIELDS, (canonical(key), label, href, str(n))))))
            self.current = None
        if tag == 'tr':
            self.in_row = False

    def handle_data(self, data):
        if self.current is not None:
            self.current[1].append(data)


def parse(raw: bytes, url: str, first: int, last: int):
    parser = Index(url)
    parser.feed(raw.decode('utf-8'))
    parser.close()
    rows = dict(parser.entries)
    if len(rows) != len(parser.entries):
        raise ValueError(f'{url}: duplicate identifier in published table')
    if {key[0] for key in rows} != set(range(first, last + 1)):
        raise ValueError(f'{url}: actual year coverage disagrees with declared {first}–{last}')
    if len(rows) < 500 * (last - first + 1):
        raise ValueError(f'{url}: incomplete-looking index ({len(rows)} rows)')
    return rows


def encode(rows) -> bytes:
    output = io.StringIO(newline='')
    writer = csv.DictWriter(output, fieldnames=FIELDS, lineterminator='\n')
    writer.writeheader()
    for key in sorted(rows):
        writer.writerow(rows[key])
    return output.getvalue().encode('utf-8')


def stats(rows):
    counts = {}
    without_link, different_link, labels, sort_key_mismatches = [], [], [], []
    for key, row in sorted(rows.items()):
        counts[str(key[0])] = counts.get(str(key[0]), 0) + 1
        if canonical(key) != row['index_label']:
            labels.append(row['id'])
        if int(row['index_sort_number']) != key[1]:
            sort_key_mismatches.append({'id': row['id'], 'sort_number': int(row['index_sort_number'])})
        href = row['document_url']
        if not href:
            without_link.append(row['id'])
            continue
        url = urlparse(href)
        match = PDF_RE.fullmatch(url.path)
        if url.scheme != 'https' or url.netloc not in ('www.toronto.ca', 'toronto.ca'):
            raise ValueError(f'non-City document link for {row["id"]}: {href!r}')
        if not (match and (int(match[1]), int(match[2])) == key):
            different_link.append(row['id'])
    return {
        'total': len(rows), 'by_year': counts, 'unlinked_ids': without_link,
        'noncanonical_document_paths': different_link, 'normalized_labels': labels,
        'sort_key_mismatches': sort_key_mismatches,
    }


def read_source(slug: str, source_dir: Path | None) -> bytes:
    if source_dir:
        return (source_dir / (slug + '.html')).read_bytes()
    req = Request(BASE + slug + '/', headers={'User-Agent': 'lean-toronto-law/0.1 (published index audit)'})
    with urlopen(req, timeout=45) as response:
        return response.read()


def build(source_dir: Path | None, captured_at: str):
    manifest = {'schema_version': 1, 'captured_at_utc': captured_at, 'sources': []}
    rows = {}
    for slug, first, last in SOURCES:
        raw = read_source(slug, source_dir)
        url = BASE + slug + '/'
        chunk = parse(raw, url, first, last)
        if rows.keys() & chunk.keys():
            raise ValueError(f'{url}: duplicate identifier across source indexes')
        rows.update(chunk)
        manifest['sources'].append({
            'file': slug + '.html', 'url': url, 'first_year': first, 'last_year': last,
            'source_bytes': len(raw), 'source_sha256': sha256(raw), 'rows': len(chunk),
        })
    data = encode(rows)
    manifest['csv_sha256'] = sha256(data)
    manifest['audit'] = stats(rows)
    return data, manifest


def decode(data):
    reader = csv.DictReader(io.StringIO(data.decode('utf-8'), newline=''))
    if tuple(reader.fieldnames or ()) != FIELDS:
        raise ValueError('invalid index columns')
    rows = {}
    for row in reader:
        key = identity(row['index_label'])
        if row['id'] != canonical(key) or key in rows:
            raise ValueError(f'inconsistent or duplicate identifier: {row["id"]!r}')
        rows[key] = row
    if encode(rows) != data:
        raise ValueError('CSV is not in deterministic canonical order and format')
    return rows


def load(data_dir):
    data = (data_dir / 'enactments.csv').read_bytes()
    manifest = json.loads((data_dir / 'enactments.sources.json').read_text())
    rows = decode(data)
    if sha256(data) != manifest.get('csv_sha256') or stats(rows) != manifest.get('audit'):
        raise ValueError('snapshot and manifest disagree')
    if manifest.get('schema_version') != 1:
        raise ValueError('unknown snapshot version')
    expected_sources = [(BASE + slug + '/', first, last) for slug, first, last in SOURCES]
    actual_sources = [(s['url'], s['first_year'], s['last_year']) for s in manifest['sources']]
    if actual_sources != expected_sources:
        raise ValueError('manifest source ranges disagree with the archive scope')
    for src in manifest['sources']:
        declared = src['rows']
        observed = sum(src['first_year'] <= year <= src['last_year'] for year, _ in rows)
        if declared != observed:
            raise ValueError(f'{src["url"]}: row count disagrees with snapshot')
    return data, manifest, rows


def crosscheck(rows, chapters):
    report = {}
    for tag in ('clerk', 'public'):
        found, discrepant, absent, out_of_range = [], [], [], []
        for chapter in chapters[tag]['chapters']:
            for edge in chapter['amendments']:
                key = identity(edge['id'])
                anchor = {'chapter': chapter['id'], 'id': edge['id']}
                if key[0] < SOURCES[0][1] or key[0] > SOURCES[-1][2]:
                    out_of_range.append(anchor)
                elif key not in rows:
                    absent.append(anchor)
                elif rows[key]['document_url'] != edge['url']:
                    discrepant.append(anchor | {'chapter_url': edge['url'], 'archive_url': rows[key]['document_url']})
                else:
                    found.append(anchor)
        report[tag] = {'same_id_and_url': len(found), 'id_present_different_url': discrepant,
                       'not_listed_within_captured_years': absent, 'outside_captured_years': out_of_range}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=ROOT / 'data')
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('audit').add_argument('--details', action='store_true')
    lookup = sub.add_parser('lookup')
    lookup.add_argument('id')
    check = sub.add_parser('crosscheck')
    check.add_argument('--chapters', type=Path, default=ROOT / 'data' / 'catalogue.json')
    capture = sub.add_parser('capture')
    capture.add_argument('--source-dir', type=Path)
    capture.add_argument('--out-dir', type=Path, required=True)
    capture.add_argument('--captured-at')
    verify = sub.add_parser('replay')
    verify.add_argument('--source-dir', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'capture':
        stamp = args.captured_at or datetime.now(timezone.utc).isoformat(timespec='seconds')
        data, manifest = build(args.source_dir, stamp)
        args.out_dir.mkdir(parents=True, exist_ok=True)
        (args.out_dir / 'enactments.csv').write_bytes(data)
        (args.out_dir / 'enactments.sources.json').write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n')
        print(f'captured {manifest["audit"]["total"]} published rows')
        return 0
    data, manifest, rows = load(args.data_dir)
    if args.command == 'audit':
        detail = manifest['audit']
        summary = {k: len(v) if isinstance(v, list) else v for k, v in detail.items()}
        print(json.dumps(detail if args.details else summary, indent=2, sort_keys=True))
    elif args.command == 'lookup':
        key = identity(args.id)
        if key not in rows:
            print(f'{canonical(key)} is not listed in this snapshot', file=sys.stderr)
            return 1
        print(json.dumps(rows[key], ensure_ascii=False, indent=2))
    elif args.command == 'crosscheck':
        print(json.dumps(crosscheck(rows, json.loads(args.chapters.read_text())), indent=2, sort_keys=True))
    else:
        regenerated, current = build(args.source_dir, manifest['captured_at_utc'])
        if regenerated != data or current != manifest:
            raise ValueError('published source bytes or derived snapshot changed; inspect rather than overwrite')
        print(f'replayed {len(rows)} rows byte for byte')
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError) as exc:
        print(f'enactments: {exc}', file=sys.stderr)
        raise SystemExit(2)
