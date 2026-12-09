#!/usr/bin/env python3
"""Capture Toronto publisher inputs outside Git, or replay a pinned snapshot offline."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
import time
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

import corpus
import enactments
import schedule_feed

ROOT = Path(__file__).resolve().parents[1]
LAYERS = ('indexes', 'provisions', 'companion', 'traffic-feed')
CITY = 'www.toronto.ca'
CKAN = urlsplit(schedule_feed.PACKAGE).netloc
MIB = 1024**2
INDEX_LIMIT = 16 * MIB
FEED_LIMIT = 1024 * MIB


def outside_checkout(path, root=ROOT):
    resolved = path.resolve()
    if resolved == root or root in resolved.parents:
        raise ValueError('use a staging workspace outside the checkout')
    return resolved


def check_url(url, host):
    parsed = urlsplit(url)
    if parsed.scheme != 'https' or parsed.netloc != host or parsed.fragment:
        raise ValueError(f'expected an HTTPS source on {host}')


class OfficialRedirect(HTTPRedirectHandler):
    def __init__(self, host):
        self.host = host

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl, self.host)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url, destination, host, limit):
    check_url(url, host)
    request = Request(url, headers={
        'User-Agent': 'Lean Toronto Law source replay (official public sources)',
        'Accept-Encoding': 'identity',
    })
    partial = destination.with_suffix(destination.suffix + '.part')
    opened = finished = False
    deadline = time.monotonic() + 900
    try:
        with partial.open('xb') as stream:
            opened = True
            with build_opener(OfficialRedirect(host)).open(request, timeout=40) as response:
                check_url(response.geturl(), host)
                size = 0
                advertised = response.headers.get('Content-Length')
                if advertised and (not advertised.isdecimal() or int(advertised) > limit):
                    raise ValueError('source exceeds its byte limit or reports a bad length')
                while chunk := response.read(min(MIB, limit - size + 1)):
                    size += len(chunk)
                    if size > limit or time.monotonic() > deadline:
                        raise ValueError('source exceeds its byte or time limit')
                    stream.write(chunk)
                if not size or advertised and int(advertised) != size:
                    raise ValueError('empty or incomplete source response')
            finished = True
    finally:
        if opened and not finished:
            partial.unlink(missing_ok=True)
    partial.rename(destination)


def run(script, *args):
    subprocess.run([sys.executable, str(ROOT / 'tools' / script), *map(str, args)],
                   cwd=ROOT, check=True)


def capture(layer, directory):
    if directory.exists() or directory.is_symlink():
        raise ValueError(f'{directory} already exists; use a fresh staging workspace for capture')
    if layer == 'provisions':
        from capture_provision_sources import known_jobs
        catalogue = corpus.read_json(corpus.SNAPSHOT)
        run('capture_provision_sources.py', directory, '--workers', 3)
        manifest = json.loads((directory / 'capture.json').read_bytes())
        if set(manifest) != set(known_jobs(catalogue)) or any(
                item['status'] != 'captured' for item in manifest.values()):
            raise ValueError('provision capture is incomplete; read capture.json in the workspace')
        return
    directory.mkdir(parents=True, mode=0o700, exist_ok=False)
    if layer == 'indexes':
        for kind, url in corpus.SOURCES.items():
            download(url, directory / (kind + '.html'), CITY, INDEX_LIMIT)
        for slug, _, _ in enactments.SOURCES:
            download(enactments.BASE + slug + '/', directory / (slug + '.html'), CITY, INDEX_LIMIT)
    elif layer == 'companion':
        run('companion.py', 'capture', '--raw', directory / 'raw', '--output', directory / 'capture.json')
        companion = json.loads((directory / 'capture.json').read_bytes())
        if companion['sourceFailures']:
            raise ValueError('companion capture has unavailable sources; review capture.json')
    elif layer == 'traffic-feed':
        metadata = directory / 'package.json'
        download(schedule_feed.PACKAGE, metadata, CKAN, MIB)
        package = json.loads(metadata.read_bytes())
        if package.get('success') is not True:
            raise ValueError('no successful official CKAN response')
        item = package['result']
        resources = [r for r in item['resources'] if r['format'].upper() == 'JSON']
        if item.get('license_id') != 'open-government-licence-toronto' or len(resources) != 1:
            raise ValueError('the official resource or license changed; review before fetching')
        download(resources[0]['url'], directory / 'files.json', CKAN, FEED_LIMIT)


def replay(layer, directory):
    if layer == 'indexes':
        expected = corpus.read_json(corpus.SNAPSHOT)
        inputs = {key: (directory / (key + '.html')).read_bytes() for key in corpus.SOURCES}
        result = corpus.capture(inputs, expected['captured_at'])
        corpus.validate(result, corpus.read_json(corpus.RULES))
        if corpus.json_bytes(result) != corpus.SNAPSHOT.read_bytes():
            raise ValueError('catalogue input bytes or projection drifted')
        run('enactments.py', 'replay', '--source-dir', directory)
    elif layer == 'provisions':
        run('provisions.py', 'replay', '--raw', directory / 'raw')
    elif layer == 'companion':
        run('companion.py', 'replay', '--raw', directory / 'raw')
    elif layer == 'traffic-feed':
        run('schedule_feed.py', 'replay', '--raw', directory / 'files.json',
            '--metadata', directory / 'package.json')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('capture', 'replay'))
    parser.add_argument('--workspace', required=True, type=Path, help='staging directory outside Git')
    parser.add_argument('--layer', choices=('all', *LAYERS), default='all')
    args = parser.parse_args(argv)
    try:
        root = outside_checkout(args.workspace)
        if args.action == 'capture':
            root.mkdir(parents=True, mode=0o700, exist_ok=True)
        if not root.is_dir():
            raise ValueError('staging workspace does not exist')
        failed = []
        for layer in LAYERS if args.layer == 'all' else (args.layer,):
            print(f'{args.action}: {layer}', flush=True)
            directory = root / layer
            try:
                if directory.is_symlink():
                    raise ValueError('use a real layer directory, not a symbolic link')
                (capture if args.action == 'capture' else replay)(layer, directory)
            except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
                failed.append(layer)
                print(f'{layer}: {error}', file=sys.stderr, flush=True)
        if failed:
            print('Not reproduced: ' + ', '.join(failed) +
                  '. Inspect source changes or missing inputs; do not replace the baseline.',
                  file=sys.stderr)
            return 1
    except (OSError, ValueError) as error:
        print(f'reproduce: {error}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
