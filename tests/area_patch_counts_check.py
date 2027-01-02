#!/usr/bin/env python3
"""Prove the area applier counts rows, not operations.

2 January: a clean 46-row patch refused itself with "area accounted for 47 of 46 rows". One row was
already set and also gained its note, and the applier counted that row in both buckets - 45 filled
plus 1 already plus 1 noted against 46 rows. A gate that refuses correct work teaches everyone to
work around the gate, so the count now classifies each row once.

The check runs the real applier against a throwaway repo, so it exercises the real reconcile rather
than a copy of its arithmetic:

  - a patch whose row is already set AND gains a note lands clean (the case that refused);
  - a note-only row lands clean, and a note-only row that already carries the note counts as already;
  - a row carrying a different area is still refused;
  - a link matching no row is still refused.

    python3 tests/area_patch_counts_check.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, 'tools')
MODULES = ('apply_area_patch.py', 'cityfile.py', 'patch_counts.py', 'place_id.py')

failures = []


def check(ok, what, detail=''):
    if not ok:
        failures.append(what + (': ' + detail if detail else ''))
    print(('ok   ' if ok else 'FAIL ') + what)


def pid(letter):
    return 'ChIJ' + letter * 20


def link(letter):
    return 'https://www.google.com/maps/place/?q=place_id:%s' % pid(letter)


ROWS = [
    {'name': 'Alpha', 'link': link('a'), 'area': ''},
    {'name': 'Beta', 'link': link('b'), 'area': 'Sector 17'},
    {'name': 'Gamma', 'link': link('c'), 'area': ''},
    {'name': 'Delta', 'link': link('d'), 'area': 'Sector 8'},
    {'name': 'Epsilon', 'link': link('e'), 'area': 'Sector 5', 'area_note': 'known'},
]


def repo(tmp):
    os.makedirs(os.path.join(tmp, 'tools'))
    os.makedirs(os.path.join(tmp, 'data', 'cities'))
    for m in MODULES:
        shutil.copy(os.path.join(TOOLS, m), os.path.join(tmp, 'tools', m))
    path = os.path.join(tmp, 'data', 'cities', 'areatest.json')
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(json.dumps(ROWS, ensure_ascii=False, separators=(',', ':')))
    return os.path.join(tmp, 'tools', 'apply_area_patch.py')


def run(tmp, applier, rows, *args):
    patch = os.path.join(tmp, 'patch.json')
    with open(patch, 'w', encoding='utf-8') as fh:
        json.dump({'city': 'areatest', 'rows': rows}, fh, ensure_ascii=False)
    p = subprocess.run([sys.executable, applier, patch] + list(args),
                       capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def main():
    with tempfile.TemporaryDirectory() as tmp:
        applier = repo(tmp)

        # 1. The regression: Beta is already set AND gains a note, which used to count twice.
        rc, out, err = run(tmp, applier, [
            {'link': link('a'), 'area': 'Sector 17', 'note': 'read from the venue page'},
            {'link': link('b'), 'area': 'Sector 17', 'note': 'the value was already there'},
            {'link': link('c'), 'area': 'Sector 9'},
        ])
        check(rc == 0, 'a row that is already set and gains a note lands clean', err.strip()[:200])
        check('patch  3  filled  2  already set  1  noted  1' in out,
              'the per-city line still reports the operations', out.strip()[:200])
        check('area: patch 3, changed 2, already 1, unmatched 0' in out,
              'the reconciled count adds up over three rows', out.strip()[:200])

        # 2. A note-only row is one row, counted once.
        rc, out, err = run(tmp, applier, [
            {'link': link('d'), 'note': 'the district came from the printed address'},
        ])
        check(rc == 0, 'a note-only row lands clean', err.strip()[:200])
        check('area: patch 1, changed 1, already 0, unmatched 0' in out,
              'a note-only row is counted once', out.strip()[:200])

        # 3. A note-only row that already carries that note is already in the state the patch wants.
        rc, out, err = run(tmp, applier, [
            {'link': link('e'), 'note': 'known'},
        ])
        check(rc == 0, 'a note-only row already carrying the note lands clean', err.strip()[:200])
        check('area: patch 1, changed 0, already 1, unmatched 0' in out,
              'it is counted as already, not as nothing', out.strip()[:200])

        # 4. What the gate refuses, it still refuses.
        rc, out, err = run(tmp, applier, [{'link': link('b'), 'area': 'Sector 99'}])
        check(rc == 3, 'a row carrying a different area is still refused', 'rc=%d' % rc)
        check('already carries the area' in err, 'and the refusal names why', err.strip()[:200])

        # 5. An unmatched link is still a refusal, not a silent skip.
        rc, out, err = run(tmp, applier, [{'link': link('z'), 'area': 'Sector 1'}])
        check(rc == 3, 'a link matching no row is still refused', 'rc=%d' % rc)
        check('matches 0 rows, not 1' in err, 'and the refusal names why', err.strip()[:200])

    if failures:
        print('\n%d check(s) failed' % len(failures))
        for f in failures:
            print('  - ' + f)
        return 1
    print('\nall checks passed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
