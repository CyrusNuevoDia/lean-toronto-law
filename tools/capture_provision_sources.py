#!/usr/bin/env python3
"""Explicit online capture into a user's empty, non-repository staging directory."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from provisions import CAT, CaptureError, published_universe

MAX_CHAPTER_BYTES = 32 * 1024**2
MAX_AMENDMENT_BYTES = 512 * 1024**2
CONTROL_URL = 'https://www.toronto.ca/legdocs/bylaws/2026/law0507.pdf'


def known_jobs(cat):
    chs, amendments = published_universe(cat)
    jobs = {f"c{row['id']}": row['url'] for row in chs if row['url']}
    for a in amendments:
        if a['index_urls']:
            if len(a['index_urls']) != 1:
                raise CaptureError(f"competing URLs for {a['id']}: review before fetching")
            jobs[f"a{a['id']}"] = a['index_urls'][0]
    jobs.setdefault('a507-2026', CONTROL_URL)
    return jobs


def allowed(url):
    split = urlsplit(url)
    return split.scheme == 'https' and split.netloc == 'www.toronto.ca' and (
        split.path.startswith('/legdocs/municode/') or split.path.startswith('/legdocs/bylaws/'))


def capture_one(key, url, raw):
    if not allowed(url):
        raise CaptureError(f'{key}: not an official bounded City Clerk input')
    limit = MAX_CHAPTER_BYTES if key.startswith('c') else MAX_AMENDMENT_BYTES
    partial = raw / f'{key}.pdf.part'
    for trial in range(2):
        stamp = datetime.now(timezone.utc).isoformat(timespec='seconds')
        try:
            req = Request(url, headers={'User-Agent': 'LeanTorontoLaw structural publication audit/0.2'})
            with urlopen(req, timeout=18) as reply:
                if not allowed(reply.geturl()):
                    raise CaptureError('redirected away from official catalogue source scope')
                content_length = reply.headers.get('Content-Length', '')
                if content_length.isdecimal() and int(content_length)>limit:
                    raise CaptureError(f'PDF exceeds {limit} byte bound')
                size = 0
                digest = hashlib.sha256()
                deadline = time.monotonic() + 180
                with partial.open('xb') as stream:
                    while True:
                        if time.monotonic() > deadline:
                            raise CaptureError('download exceeded 180 second streaming bound')
                        chunk = reply.read(1024**2)
                        if not chunk:
                            break
                        if size == 0 and not chunk.startswith(b'%PDF-'):
                            raise CaptureError('response does not have a PDF file header')
                        size += len(chunk)
                        if size > limit:
                            raise CaptureError(f'PDF exceeds {limit} byte bound')
                        digest.update(chunk)
                        stream.write(chunk)
                if not size or content_length.isdecimal() and size != int(content_length):
                    raise CaptureError('empty or incomplete PDF transfer')
            partial.replace(raw / f'{key}.pdf')
            return key, {'url':url, 'capture_utc':stamp,
                         'bytes':size, 'sha256':digest.hexdigest(), 'status':'captured'}
        except HTTPError as ex:
            reason = f'HTTP {ex.code}'
            if ex.code < 500:
                break
        except OSError as ex:
            reason = f'{type(ex).__name__}: {ex}'
        except CaptureError as ex:
            reason = str(ex)
            break
        finally:
            partial.unlink(missing_ok=True)
        time.sleep(1 + trial)
    return key, {'url':url, 'capture_utc':stamp, 'status':'unavailable', 'reason':reason}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination',type=Path,help='Explicit empty directory outside this checkout')
    parser.add_argument('--workers',type=int,choices=range(1,5),default=3)
    args = parser.parse_args()
    destination = args.destination.resolve()
    root = CAT.parent.parent.resolve()
    if root == destination or root in destination.parents:
        raise CaptureError('raw PDFs must be staged outside this checkout')
    if destination.exists() and any(destination.iterdir()):
        raise CaptureError('capture destination is not empty; no files overwritten')
    raw = destination / 'raw'
    raw.mkdir(parents=True)
    jobs = known_jobs(json.loads(CAT.read_text()))
    records = {}
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for key, rec in pool.map(lambda x: capture_one(*x,raw),jobs.items()):
            records[key] = rec
    (destination/'capture.json').write_text(json.dumps(records,indent=2,sort_keys=True)+'\n')
    print(f"{sum(x['status']=='captured' for x in records.values())}/{len(records)} linked PDFs captured")
    print(f'Capture manifest: {destination / "capture.json"}')


if __name__ == '__main__':
    main()
