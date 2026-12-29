#!/usr/bin/env python3
"""Every photo_file in the atlas must exist in the photos repo.

    python3 tools/photo_resolve_check.py [city ...]

The gate on every photo patch: after writing rows, run this. It walks the city
files (or the ones named) and reports any row whose photo_file is not on disk in
the sibling atlas-photos clone. Exit code 1 when anything is missing.

This is the local twin of tools/photo_sweep.py, which asks raw.githubusercontent
instead. Run this before the push, that one after.
"""
import glob, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PHOTOS = os.path.join(os.path.dirname(ROOT), 'atlas-photos')


def main():
    only = set(sys.argv[1:])
    files = sorted(glob.glob(os.path.join(ROOT, 'data', 'cities', '*.json')))
    missing, checked, rows = [], 0, 0
    for fp in files:
        slug = os.path.basename(fp)[:-5]
        if slug in ('index', 'search', 'suggest'):
            continue
        if only and slug not in only:
            continue
        d = json.load(open(fp, encoding='utf-8'))
        d = d['rows'] if isinstance(d, dict) else d
        if not isinstance(d, list):
            continue
        checked += 1
        for r in d:
            if not isinstance(r, dict):
                continue
            p = str(r.get('photo_file') or '').strip()
            if not p:
                continue
            rows += 1
            if not os.path.exists(os.path.join(PHOTOS, p)):
                missing.append((slug, r.get('name'), p))
    print(f'{checked} city files, {rows} photo_file rows, {len(missing)} missing on disk')
    for slug, name, p in missing:
        print(f'  missing: {slug} | {name} | {p}')
    return 1 if missing else 0


if __name__ == '__main__':
    sys.exit(main())
