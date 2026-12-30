#!/usr/bin/env python3
"""Refuse a commit that leaves a build-generated file behind.

31 Dec: three commits in one night left a path out of a git add, and two of them were files
the build generates - data/photov/<city>.json, whose absence sent 114 photo URLs out without
a version, and the Como map again in the same commit. A rule you have to remember is not a
rule; this is the rule.

Run as a pre-commit hook. It reads the staged paths and refuses when a commit that touches a
city's frames does not also carry that city's photo-version map, and when a commit carries a
city file whose photov map is stale on disk.
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def staged():
    out = subprocess.run(['git', 'diff', '--cached', '--name-only'],
                         capture_output=True, text=True, cwd=ROOT).stdout
    return [p.strip() for p in out.splitlines() if p.strip()]


def main():
    paths = staged()
    if not paths:
        return 0
    cities = set()
    for p in paths:
        if p.startswith('data/cities/') and p.endswith('.json') and '/idx/' not in p:
            cities.add(os.path.basename(p)[:-5])
        if p.startswith('data/photos/'):
            cities.add(os.path.basename(p)[:-5])
    missing = []
    for c in sorted(cities):
        data = os.path.join(ROOT, 'data', 'cities', c + '.json')
        map_path = os.path.join(ROOT, 'data', 'photov', c + '.json')
        if not os.path.exists(data):
            continue
        # A city whose rows carry photo_file needs its map in the same commit when the map
        # on disk differs from the staged one.
        try:
            rows = json.load(open(data, encoding='utf-8'))
            rows = rows.get('rows') if isinstance(rows, dict) else rows
            framed = any(isinstance(r, dict) and (r.get('photo_file') or '').strip()
                         for r in (rows or []))
        except (OSError, ValueError):
            framed = False
        if not framed:
            continue
        rel = 'data/photov/%s.json' % c
        if os.path.exists(map_path) and rel not in paths:
            changed = subprocess.run(['git', 'diff', '--name-only', 'HEAD', '--', rel],
                                     capture_output=True, text=True, cwd=ROOT).stdout.strip()
            if changed:
                missing.append(rel)
        elif not os.path.exists(map_path):
            missing.append(rel + ' (missing on disk)')
    if missing:
        print('REFUSING the commit: these build-generated photo maps are not in it:',
              file=sys.stderr)
        for m in missing:
            print('  %s' % m, file=sys.stderr)
        print('A commit that carries frames must carry their version map, or the URLs go out '
              'unversioned and a replaced frame stays cached.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
