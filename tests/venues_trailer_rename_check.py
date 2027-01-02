#!/usr/bin/env python3
"""Prove the venues trailer check sees a renamed row, and says so when a name matches no row.

2 January: a week landed on the wrong row of a two-branch name, and the diff that followed showed one
row gone and one row arrived - which every name-keyed comparison calls "unchanged". The same day a
trailer entry carrying trailing words ("... The Coffee Bean & Tea Leaf area corrected") matched no row
at all and was reported as "its row is unchanged", a true sentence about a row that does not exist.
Both shapes are pinned here, in a throwaway repo, against the real checker:

  a rename the trailer names by row number passes;
  a rename the trailer does not name fails, and the failure names the row;
  a trailer entry whose venue matches no row in the file fails as "no row by that name", not as
  unchanged;
  an area-only change is still caught when the trailer does not name the row.

    python3 tests/venues_trailer_rename_check.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKER = os.path.join(ROOT, 'tools', 'venues_trailer_check.py')

failures = []


def check(ok, what, detail=''):
    if not ok:
        failures.append(what + (': ' + detail if detail else ''))
    print(('ok   ' if ok else 'FAIL ') + what)


def git(repo, *args):
    return subprocess.check_output(['git', '-C', repo] + list(args),
                                   stderr=subprocess.STDOUT).decode('utf-8', 'replace')


def write_city(repo, rows):
    path = os.path.join(repo, 'data', 'cities', 'testville.json')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write('[' + ',\n'.join(json.dumps(r, ensure_ascii=False, separators=(',', ':'))
                                  for r in rows) + ']\n')


def commit(repo, message, rows):
    write_city(repo, rows)
    git(repo, 'add', 'data/cities/testville.json')
    git(repo, 'commit', '-q', '-m', message)


def run_checker(repo, rng='HEAD~1..HEAD'):
    p = subprocess.run([sys.executable, os.path.join(repo, 'tools', 'venues_trailer_check.py'),
                        '--range', rng], cwd=repo, capture_output=True, text=True)
    return p.returncode, (p.stdout or '') + (p.stderr or '')


BASE = [
    {'name': 'Alpha Cafe', 'area': 'Sector 1', 'resolved_place_id': '0xtest:0xalpha1',
     'hours_week': {'mon': [['09:00', '17:00']]}},
    {'name': 'Beta Bakery', 'area': 'Sector 2', 'resolved_place_id': '0xtest:0xbeta1',
     'hours_week': {'mon': [['10:00', '18:00']]}},
    {'name': 'Gamma Grill', 'area': 'Sector 3', 'resolved_place_id': '0xtest:0xgamma1',
     'hours_week': {'mon': [['11:00', '19:00']]}},
]


def main():
    tmp = tempfile.mkdtemp(prefix='trailer-rename-')
    try:
        repo = os.path.join(tmp, 'repo')
        os.makedirs(os.path.join(repo, 'tools'))
        shutil.copy2(CHECKER, os.path.join(repo, 'tools', 'venues_trailer_check.py'))
        git(repo, 'init', '-q')
        git(repo, 'config', 'user.email', 'test@example.invalid')
        git(repo, 'config', 'user.name', 'test')

        commit(repo, 'seed: testville created\n\nvenues: testville/* created', BASE)

        # 1. a rename the trailer names by row number passes.
        renamed = [dict(r) for r in BASE]
        renamed[1] = dict(renamed[1], name='Beta Bakery and Coffee House',
                          resolved_place_id='0xtest:0xbeta1')
        commit(repo, 'rename Beta by its row number\n\nvenues: testville/2 Beta Bakery and Coffee House',
               renamed)
        rc, out = run_checker(repo)
        check(rc == 0, 'a rename named by row number passes', out.strip())

        # 2. a rename the trailer does not name fails, and the failure names the row.
        renamed2 = [dict(r) for r in renamed]
        renamed2[1] = dict(renamed2[1], name='Beta Bakery House of Bread')
        commit(repo, 'rename Beta without naming it\n\nvenues: testville/1 Alpha Cafe', renamed2)
        rc, out = run_checker(repo)
        check(rc != 0 and 'renamed' in out and 'Beta Bakery and Coffee House' in out
              and 'Beta Bakery House of Bread' in out,
              'an unnamed rename fails and names both sides of it', out.strip())

        # 3. a trailer entry that matches no row fails as "no row by that name", not as unchanged.
        touched = [dict(r) for r in renamed2]
        touched[2] = dict(touched[2], area='Sector 30')
        commit(repo, 'area change with a trailer naming a venue that does not exist\n\n'
                     'venues: testville/9 Ghost Venue', touched)
        rc, out = run_checker(repo)
        check(rc != 0 and 'no row by that name' in out,
              'a trailer naming no row fails as "no row by that name"', out.strip())
        check('its row is unchanged' not in out,
              'that failure is not reported as an unchanged row', out.strip())

        # 4. an area-only change is still caught when the trailer does not name the row.
        touched2 = [dict(r) for r in touched]
        touched2[2] = dict(touched2[2], area='Sector 31')
        commit(repo, 'area change without naming the row\n\nvenues: testville/1 Alpha Cafe kept', touched2)
        rc, out = run_checker(repo)
        check(rc != 0 and ('Gamma Grill' in out or 'row 3' in out),
              'an unnamed area-only change still fails', out.strip())
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    if failures:
        print('\n%d failure(s):' % len(failures))
        for f in failures:
            print('  ' + f)
        return 1
    print('\nall rename and no-such-row checks pass')
    return 0


if __name__ == '__main__':
    sys.exit(main())
