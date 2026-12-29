#!/usr/bin/env python3
"""Refuse a city commit whose rows point at photo files the photo repo does not carry.

29 Dec: 158 rows across two cities referenced frames that were never pushed to
harshucheri/atlas-photos. Nagpur's 112 came from a batch whose rows landed in
1187b5a87 while its files stayed in /downloads; Surat's 46 were framed in an
earlier batch and never had files at all. The rows were written and the files
were not, in two separate steps, and nothing between them noticed.

So the check is at the file: every photo_file a row carries must exist in the
photo repo at HEAD before the row commit runs. A path that is missing is a
failure, not a warning.

Usage:
  tools/photo_refs_gate.py --city surat            # gate one city, exit 1 if any ref is missing
  tools/photo_refs_gate.py --all                   # every city, one line each
  tools/photo_refs_gate.py --all --json FILE       # also write the per-row record
"""
import argparse
import json
import os
import subprocess
import sys

PHOTOS = os.environ.get('ATLAS_PHOTOS', '/tmp/atlas-photos')
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CITY_DIR = os.path.join(REPO, 'data', 'cities')
SKIP = {'index.json', 'search.json', 'manifest.json'}


def tree():
    out = subprocess.check_output(['git', '-C', PHOTOS, 'ls-tree', '-r', '--name-only', 'HEAD'])
    return set(out.decode().split())


def variants(path):
    if path.startswith('photos/'):
        return {path, path[7:]}
    return {path, 'photos/' + path}


def rows_of(city):
    path = os.path.join(CITY_DIR, city + '.json')
    doc = json.load(open(path, encoding='utf-8'))
    rows = doc['rows'] if isinstance(doc, dict) else doc
    return [r for r in rows if isinstance(r, dict)]


def check(city, files):
    missing = []
    for i, r in enumerate(rows_of(city)):
        p = r.get('photo_file')
        if not p:
            continue
        if not (variants(p) & files):
            missing.append({'city': city, 'row': i, 'name': r.get('name'),
                            'kind': r.get('kind'), 'photo_file': p,
                            'city_file': 'data/cities/%s.json' % city})
    return missing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--city')
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--json')
    a = ap.parse_args()

    files = tree()
    if a.city:
        missing = check(a.city, files)
        print('%s: %d rows reference a file the photo repo does not carry'
              % (a.city, len(missing)))
        for m in missing[:20]:
            print('  row %d %s - %s' % (m['row'], m['name'], m['photo_file']))
        if a.json:
            json.dump(missing, open(a.json, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        return 1 if missing else 0

    cities = sorted(f[:-5] for f in os.listdir(CITY_DIR)
                    if f.endswith('.json') and f not in SKIP)
    allmissing = []
    bad = []
    for c in cities:
        m = check(c, files)
        if m:
            bad.append((c, len(m)))
            allmissing.extend(m)
    for c, n in bad:
        print('%-22s %4d rows   data/cities/%s.json' % (c, n, c))
    print('cities with a missing frame: %d, rows: %d' % (len(bad), len(allmissing)))
    if a.json:
        json.dump({'generated': '2026-12-29',
                   'basis': 'every photo_file in every city file checked against git ls-tree -r HEAD of harshucheri/atlas-photos, either path layout (photos/<city>/x or <city>/x)',
                   'cities': [{'city': c, 'rows': n} for c, n in bad],
                   'rows': allmissing},
                  open(a.json, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        print('record written to %s' % a.json)
    return 1 if allmissing else 0


if __name__ == '__main__':
    sys.exit(main())
