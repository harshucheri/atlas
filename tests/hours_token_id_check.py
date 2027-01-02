#!/usr/bin/env python3
"""Pin the id a fill must carry when the row's own identity is a ChIJ token in its link.

2 January, Taipei: the city's rows carry their identity as a ChIJ token inside the link's
query_place_id and no resolved_place_id at all. A browser read states the same place as an FTID
(0x..:0x..), and placeid.ftid_from_token decodes one to the other - for all 89 Taipei rows the decode
equalled the read's FTID exactly.

Two things are pinned here, through the real applier in a throwaway repo:

  a fill whose read id decodes from the row's own token lands;
  a fill whose read id belongs to a different place is refused, and the row is left exactly as it was -
  the match it earned through its link or its name is not evidence about the place.

The refusal case fails on the version before the guard existed: there, the row took a week read from a
different venue.

    python3 tests/hours_token_id_check.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, 'tools')
MODULES = ('apply_hours.py', 'cityfile.py', 'placeid.py', 'patch_counts.py', 'place_id.py',
           'hours_gate.py', 'hours_norm.py', 'hours_parse.py', 'identity_allowlist.py',
           'locality_gate.py')

# The real pair: a Taipei row's token, and the FTID the same place carries when a browser reads it.
TOKEN = 'ChIJ2whYqGSpQjQRLkY9MejhsyE'
FTID = '0x3442a964a85808db:0x21b3e1e8313d462e'
# A different place: the Coffee Bean Sector 22 row's FTID, 8 km away in the same city.
OTHER_FTID = '0x390fedaf5a95f8dd:0xbbaf5ab5134afc86'

failures = []


def check(ok, what, detail=''):
    if not ok:
        failures.append(what + (': ' + detail if detail else ''))
    print(('ok   ' if ok else 'FAIL ') + what)


def build(repo, link):
    row = {'name': 'Somewhere Museum', 'link': link, 'area': 'Old Town', 'city': 'testville'}
    with open(os.path.join(repo, 'data', 'cities', 'testville.json'), 'w', encoding='utf-8') as fh:
        fh.write('[' + json.dumps(row, ensure_ascii=False, separators=(',', ':')) + ']\n')


def run(repo, zp):
    p = subprocess.run([sys.executable, os.path.join(repo, 'tools', 'apply_hours.py'),
                        'testville', zp], cwd=repo, capture_output=True, text=True)
    return p.returncode, (p.stdout or '') + (p.stderr or '')


def patch_zip(path, link, place_id):
    week = {d: [['09:00', '17:00']] for d in ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun')}
    patch = {'city': 'testville', 'applies_to': 'testville',
             'counts': {'city_rows': 1, 'read': 1, 'census_rows': 1, 'rows_read': 1,
                        'filled': 1, 'named_empty': 0, 'held': 0},
             'rows': [{'link': link, 'name': 'Somewhere Museum', 'place_id': place_id,
                       'landed_h1': 'Somewhere Museum',
                       'landed_address': '1 High Street, Testville',
                       'landed_lat': 25.0367, 'landed_lng': 121.515,
                       'hours_source': 'google_maps', 'hours_week': week}]}
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('patch.json', json.dumps(patch, ensure_ascii=False))


def read_rows(repo):
    with open(os.path.join(repo, 'data', 'cities', 'testville.json'), encoding='utf-8') as fh:
        doc = json.load(fh)
    return doc if isinstance(doc, list) else doc['rows']


def main():
    tmp = tempfile.mkdtemp(prefix='token-id-')
    try:
        repo = os.path.join(tmp, 'repo')
        os.makedirs(os.path.join(repo, 'tools'))
        os.makedirs(os.path.join(repo, 'data', 'cities'))
        for m in MODULES:
            src = os.path.join(TOOLS, m)
            if m == 'apply_hours.py' and os.environ.get('APPLY_HOURS_SRC'):
                src = os.environ['APPLY_HOURS_SRC']
            shutil.copy2(src, os.path.join(repo, 'tools', m))

        row_link = ('https://www.google.com/maps/search/?api=1&query=Somewhere'
                    '&query_place_id=' + TOKEN)
        # The patch's link is the one a browser read holds: the place URL the address bar carries,
        # whose !1s is the FTID. It is not the row's link, so the id has to be the key.
        read_link = ('https://www.google.com/maps/place/Somewhere+Museum/@25.0367,121.515,17z/'
                     'data=!4m2!3m1!1s' + FTID)

        # 1. the decode agrees with the row's own token: the fill lands.
        build(repo, row_link)
        zp = os.path.join(tmp, 'ok.zip')
        patch_zip(zp, read_link, FTID)
        rc, out = run(repo, zp)
        check(rc == 0, 'a fill whose id decodes from the row token applies', out.strip()[-500:])
        rows = read_rows(repo)
        check(len(rows[0].get('hours_week') or {}) == 7, 'the row took the week',
              json.dumps(rows[0].get('hours_week') or {}, ensure_ascii=False)[:160])

        # 2. the read id is another place: refused, row untouched.
        build(repo, row_link)
        zp2 = os.path.join(tmp, 'other.zip')
        patch_zip(zp2, read_link, OTHER_FTID)
        rc, out = run(repo, zp2)
        rows = read_rows(repo)
        check(not rows[0].get('hours_week'),
              'a fill naming another place leaves the row without a week', out.strip()[-500:])
        check('is not the id the row carries' in out,
              'the refusal says the read id is not the row\'s', out.strip()[-400:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    if failures:
        print('\n%d failure(s):' % len(failures))
        for f in failures:
            print('  ' + f)
        return 1
    print('\nthe read id must be the row\'s own, decoded or stated')
    return 0


if __name__ == '__main__':
    sys.exit(main())
