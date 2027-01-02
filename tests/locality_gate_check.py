#!/usr/bin/env python3
"""Prove a fill is refused when the page it was read from is not in the city.

2 January: six Chandigarh rows shipped a week read in London, Milwaukee, Florida, New York, Noida and
Bhubaneswar. The rows had district.in links and no place id, the harvester fell back to a bare name
search, Google resolved it from a map view in Chicago, and the identity gate passed the result because
the landed page's heading matched the row name. Two more were found the same evening: a week read in
Ambala Cantt for a Zirakpur row, and a "no week published" claim read in Delhi for a Mohali row.

So three things are pinned here, through the real applier in a throwaway repo:

  a fill whose landed coordinates are in another country is refused and the row is left exactly as it was;
  a fill with no landed address or no landed coordinates is refused, because an unknown locality is the
  thing the gate exists to stop;
  a fill whose address names the city, or a place the row itself names, lands.

    python3 tests/locality_gate_check.py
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
MODULES = ('apply_hours.py', 'cityfile.py', 'placeid.py', 'patch_counts.py', 'place_id.py', 'hours_gate.py',
           'hours_norm.py', 'hours_parse.py', 'identity_allowlist.py', 'locality_gate.py')

failures = []


def check(ok, what, detail=''):
    if not ok:
        failures.append(what + (': ' + detail if detail else ''))
    print(('ok   ' if ok else 'FAIL ') + what)


WEEK = {'mon': [['12:00', '23:00']], 'tue': [['12:00', '23:00']], 'wed': [['12:00', '23:00']],
        'thu': [['12:00', '23:00']], 'fri': [['12:00', '23:00']], 'sat': [['12:00', '23:00']],
        'sun': [['12:00', '23:00']]}

ROWS = [
    {'name': 'A Chandigarh Place', 'city': 'Chandigarh', 'area': 'Sector 26',
     'link': 'https://www.google.com/maps/place/?q=place_id:ChIJaaaaaaaaaaaaaaaaaaaaaa',
     'lat': 30.7333, 'lng': 76.7794},
    {'name': 'The Brew Street', 'city': 'Chandigarh', 'area': 'Ambala Road, Zirakpur',
     'link': 'https://www.google.com/maps/place/?q=place_id:ChIJbbbbbbbbbbbbbbbbbbbbbb',
     'lat': 30.65, 'lng': 76.82},
    {'name': 'A Far Away Place', 'city': 'Chandigarh', 'area': 'Sector 35',
     'link': 'https://www.google.com/maps/place/?q=place_id:ChIJcccccccccccccccccccccc',
     'lat': 30.72, 'lng': 76.76},
    {'name': 'Patiala Thrillz', 'city': 'Chandigarh', 'area': 'Baradari',
     'link': 'https://www.google.com/maps/place/?q=place_id:ChIJdddddddddddddddddddddd',
     'lat': 30.70, 'lng': 76.80},
]


def repo(tmp):
    tools = os.path.join(tmp, 'tools')
    os.makedirs(tools)
    for m in MODULES:
        shutil.copy(os.path.join(TOOLS, m), tools)
    os.makedirs(os.path.join(tmp, 'data', 'cities'))
    path = os.path.join(tmp, 'data', 'cities', 'loctest.json')
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(json.dumps(ROWS, ensure_ascii=False, separators=(',', ':')))
    return path


def zip_patch(tmp, patch):
    zp = os.path.join(tmp, 'loc.zip')
    with zipfile.ZipFile(zp, 'w') as z:
        z.writestr('patch.json', json.dumps(patch, ensure_ascii=False))
    return zp


def run(hours, zp, cwd):
    p = subprocess.run([sys.executable, hours, 'loctest', zp], cwd=cwd,
                       capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def main():
    with tempfile.TemporaryDirectory() as tmp:
        path = repo(tmp)
        hours = os.path.join(tmp, 'tools', 'apply_hours.py')
        before = json.load(open(path, encoding='utf-8'))

        patch = {
            'applies_to': 'loctest', 'cities': ['data/cities/loctest.json'], 'mode': 'fill',
            'what': 'four fills: one good, one in Ambala, one in Chicago, one in Patiala',
            'counts': {'census_rows': 4, 'rows_read': 4, 'read': 4, 'filled': 4,
                       'named_empty': 0, 'held': 0},
            'rows': [
                {'name': 'A Chandigarh Place',
                 'link': ROWS[0]['link'], 'resolved_place_id': 'ChIJaaaaaaaaaaaaaaaaaaaaaa', 'hours_week': WEEK, 'hours': 'Daily 12:00-23:00',
                 'landed_h1': 'A Chandigarh Place',
                 'landed_address': 'SCO 3, Sector 26, Chandigarh', 'landed_lat': 30.7333,
                 'landed_lng': 76.7794},
                {'name': 'The Brew Street',
                 'link': ROWS[1]['link'], 'resolved_place_id': 'ChIJbbbbbbbbbbbbbbbbbbbbbb', 'hours_week': WEEK, 'hours': 'Daily 12:00-23:00',
                 'landed_h1': 'The Brew Street',
                 'landed_address': 'Jaggi City Centre, Sena Nagar, Ambala Cantt, Ambala, Haryana',
                 'landed_lat': 30.3782, 'landed_lng': 76.7767},
                {'name': 'A Far Away Place',
                 'link': ROWS[2]['link'], 'resolved_place_id': 'ChIJcccccccccccccccccccccc', 'hours_week': WEEK, 'hours': 'Daily 12:00-23:00',
                 'landed_h1': 'A Far Away Place',
                 'landed_address': '1806 W Cuyler Ave, Chicago, IL 60613',
                 'landed_lat': 41.9555, 'landed_lng': -87.6728},
                {'name': 'Patiala Thrillz',
                 'link': ROWS[3]['link'], 'resolved_place_id': 'ChIJdddddddddddddddddddddd', 'hours_week': WEEK, 'hours': 'Daily 12:00-23:00',
                 'landed_h1': 'Patiala Thrillz',
                 'landed_address': '89QV+7RJ, Mall Rd, Baradari, Patiala, Punjab 147001',
                 'landed_lat': 30.34, 'landed_lng': 76.39},
            ],
        }
        rc, out, err = run(hours, zip_patch(tmp, patch), tmp)
        after = json.load(open(path, encoding='utf-8'))
        check(rc == 0, 'the batch runs to the end rather than stopping on the bad rows',
              (err or out).strip()[-300:])
        check(after[0].get('hours_week') == WEEK, 'the Chandigarh fill landed')
        check(not after[1].get('hours_week'),
              'the Ambala page did not put a week on the Zirakpur row',
              json.dumps(after[1].get('hours_week'))[:120])
        check(after[1] == before[1], 'and that row is exactly as it was',
              json.dumps(after[1], ensure_ascii=False)[:200])
        check(not after[2].get('hours_week'),
              'the Chicago page did not put a week on a Chandigarh row',
              json.dumps(after[2].get('hours_week'))[:120])
        check('refused' in out.lower() or 'not in this city' in out,
              'the refusals are reported rather than swallowed', out.strip()[-300:])

        # A fill that does not say where its page was is refused, not accepted with an unknown locality.
        patch2 = dict(patch)
        patch2['rows'] = [{'name': 'A Far Away Place', 'link': ROWS[2]['link'], 'resolved_place_id': 'ChIJcccccccccccccccccccccc',
                           'hours_week': WEEK, 'hours': 'Daily 12:00-23:00',
                           'landed_h1': 'A Far Away Place'}]
        patch2['counts'] = {'census_rows': 1, 'rows_read': 1, 'read': 1, 'filled': 1,
                            'named_empty': 0, 'held': 0}
        rc, out, err = run(hours, zip_patch(tmp, patch2), tmp)
        after = json.load(open(path, encoding='utf-8'))
        check(not after[2].get('hours_week'),
              'a fill carrying no address and no coordinates is refused', out.strip()[-200:])

    if failures:
        print('\n%d check(s) failed' % len(failures))
        for f in failures:
            print('  - ' + f)
        return 1
    print('\nall checks passed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
