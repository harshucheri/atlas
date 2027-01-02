#!/usr/bin/env python3
"""Prove a note never lands beside a week it disagrees with, and does land beside the one it matches.

2 January: a Chandigarh fill was refused because the row already carried a different week, and the
applier had already written the patch's hours_note before it refused. The row came back with the older
week and a note describing a panel it had never been read from - a note contradicting the field beside
it, which is worse than no note at all.

So two things are pinned here, in a throwaway repo, through the real appliers:

  apply_hours   a row that keeps its own week because the patch states a different one keeps its own
                note and route as well, while still taking the read's evidence (landed h1 and address,
                the place id, the source, last_checked);
  apply_hours   a row whose week the patch states identically still takes the patch's note, because
                that note describes the week the row holds;
  apply_field_blank   a note patch that states the row's current week lands, and one that states a
                different week is refused.

    python3 tests/hours_note_gate_check.py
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
MODULES = ('apply_hours.py', 'apply_field_blank.py', 'cityfile.py', 'patch_counts.py',
           'place_id.py', 'hours_gate.py', 'hours_norm.py', 'hours_parse.py',
           'identity_allowlist.py', 'patch_counts.py')

failures = []


def check(ok, what, detail=''):
    if not ok:
        failures.append(what + (': ' + detail if detail else ''))
    print(('ok   ' if ok else 'FAIL ') + what)


PID_A = 'ChIJaaaaaaaaaaaaaaaaaaaaaa'
PID_B = 'ChIJbbbbbbbbbbbbbbbbbbbbbb'
WEEK_OLD = {'mon': [['11:45', '23:00']], 'tue': [['11:45', '23:00']], 'wed': [['11:45', '23:00']],
            'thu': [['11:45', '23:00']], 'fri': [['11:45', '00:15']], 'sat': [['11:45', '00:15']],
            'sun': [['11:45', '23:00']]}
WEEK_NEW = {'mon': [['11:30', '23:30']], 'tue': [['11:30', '23:30']], 'wed': [['11:30', '23:30']],
            'thu': [['11:30', '23:30']], 'fri': [['11:30', '01:00']], 'sat': [['11:30', '01:00']],
            'sun': [['11:30', '23:30']]}
OLD_NOTE = 'the overnight close was written from the printed 24:15'


def rows():
    return [
        {'name': 'Kept Row', 'city': 'Chandigarh', 'link': 'https://www.google.com/maps/place/?q=place_id:' + PID_A,
         'hours_week': WEEK_OLD, 'hours': 'Mon 11:45-23:00; Fri 11:45-24:15',
         'hours_note': OLD_NOTE, 'hours_source': 'google_maps', 'last_checked': '2026-12-30'},
        {'name': 'Fresh Row', 'city': 'Chandigarh', 'link': 'https://www.google.com/maps/place/?q=place_id:' + PID_B,
         'hours': ''},
    ]


def repo(tmp):
    os.makedirs(os.path.join(tmp, 'tools'))
    os.makedirs(os.path.join(tmp, 'data', 'cities'))
    # every module, because an applier imports its helpers by bare name and one missing module turns
    # the whole run into a traceback that looks like a data problem.
    for name in os.listdir(TOOLS):
        if name.endswith('.py'):
            shutil.copy(os.path.join(TOOLS, name), os.path.join(tmp, 'tools', name))
    path = os.path.join(tmp, 'data', 'cities', 'notetest.json')
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(json.dumps(rows(), ensure_ascii=False, separators=(',', ':')))
    return path


def zip_patch(tmp, name, patch):
    p = os.path.join(tmp, name + '.zip')
    with zipfile.ZipFile(p, 'w') as z:
        z.writestr('patch.json', json.dumps(patch, ensure_ascii=False))
    return p


def run(applier, *args, cwd=None):
    p = subprocess.run([sys.executable, applier] + list(args), capture_output=True, text=True, cwd=cwd)
    return p.returncode, p.stdout, p.stderr


def main():
    with tempfile.TemporaryDirectory() as tmp:
        cityfile_path = repo(tmp)
        hours = os.path.join(tmp, 'tools', 'apply_hours.py')
        blanker = os.path.join(tmp, 'tools', 'apply_field_blank.py')
        link_a = 'https://www.google.com/maps/place/?q=place_id:' + PID_A
        link_b = 'https://www.google.com/maps/place/?q=place_id:' + PID_B

        patch = {
            'applies_to': 'notetest', 'cities': ['data/cities/notetest.json'], 'mode': 'fill',
            'what': 'a fill onto a row that already carries a different week',
            'counts': {'census_rows': 2, 'rows_read': 2, 'read': 2, 'filled': 2,
                       'named_empty': 0, 'held': 0},
            'rows': [
                {'name': 'Kept Row', 'link': link_a, 'resolved_place_id': PID_A,
                 'hours_week': WEEK_NEW, 'hours': 'Mon 11:30-23:30; Fri 11:30-25:00',
                 'hours_note': 'page carries a second weekday panel; the first is the venue\u2019s',
                 'hours_anchor': 'name_search', 'source': 'google',
                 'landed_h1': 'Kept Row', 'landed_address': '1 Test Street, Chandigarh',
                 'landed_lat': 30.7333, 'landed_lng': 76.7794},
                {'name': 'Fresh Row', 'link': link_b, 'resolved_place_id': PID_B,
                 'hours_week': WEEK_NEW, 'hours': 'Mon 11:30-23:30',
                 'landed_h1': 'Fresh Row', 'landed_address': '2 Test Street, Chandigarh',
                 'landed_lat': 30.7333, 'landed_lng': 76.7794},
            ],
        }
        zp = zip_patch(tmp, 'fill', patch)
        rc, out, err = run(hours, 'notetest', zp, cwd=tmp)
        check(rc == 0, 'the fill batch applies', (err or out).strip()[-300:])

        row = json.load(open(cityfile_path, encoding='utf-8'))[0]
        check(row.get('hours_week') == WEEK_OLD, 'the kept row kept its own week',
              json.dumps(row.get('hours_week'))[:120])
        check(row.get('hours_note') == OLD_NOTE,
              'the kept row kept its own note instead of the one describing the refused week',
              repr(row.get('hours_note')))
        check(not row.get('hours_anchor'),
              'the kept row did not take the route that produced the refused week',
              repr(row.get('hours_anchor')))
        check(row.get('landed_h1') == 'Kept Row' and row.get('landed_address') == '1 Test Street, Chandigarh',
              'the read evidence still records that the attempt happened',
              repr((row.get('landed_h1'), row.get('landed_address'))))
        check(row.get('resolved_place_id') == PID_A, 'and the place id it was read against',
              repr(row.get('resolved_place_id')))
        fresh = json.load(open(cityfile_path, encoding='utf-8'))[1]
        check(fresh.get('hours_week') == WEEK_NEW and fresh.get('hours'),
              'the row with no week was filled', json.dumps(fresh.get('hours_week'))[:120])

        # A row whose week the patch states identically still takes the note.
        patch2 = dict(patch)
        patch2['mode'] = 'note'
        patch2['rows'] = [{'name': 'Kept Row', 'link': link_a, 'resolved_place_id': PID_A,
                           'hours_week': WEEK_OLD, 'hours_note': 'the same week, said better',
                           'landed_h1': 'Kept Row', 'landed_address': '1 Test Street, Chandigarh',
                 'landed_lat': 30.7333, 'landed_lng': 76.7794}]
        patch2['counts'] = {'census_rows': 1, 'rows_read': 1, 'read': 1, 'filled': 1,
                            'named_empty': 0, 'held': 0}
        zp2 = zip_patch(tmp, 'same', patch2)
        rc, out, err = run(hours, 'notetest', zp2, cwd=tmp)
        row = json.load(open(cityfile_path, encoding='utf-8'))[0]
        check(row.get('hours_note') == 'the same week, said better',
              'a row whose week the patch states identically takes the note',
              repr(row.get('hours_note')))

        # The note door: a patch that states the row's current week lands, one that states a
        # different week is refused.
        note_patch = {'kind_of_patch': 'note', 'mode': 'note', 'field': 'hours_note',
                      'rows': [{'name': 'Kept Row', 'link': link_a, 'hours_week': WEEK_OLD,
                                'hours_note': 'restored: the note that describes this week'}]}
        np = os.path.join(tmp, 'note.json')
        json.dump(note_patch, open(np, 'w', encoding='utf-8'), ensure_ascii=False)
        rc, out, err = run(blanker, 'notetest', np, '--apply', cwd=tmp)
        check(rc == 0, 'a note patch stating the row\u2019s own week lands', (err or out).strip()[-300:])
        row = json.load(open(cityfile_path, encoding='utf-8'))[0]
        check(row.get('hours_note') == 'restored: the note that describes this week',
              'and the note is on the row', repr(row.get('hours_note')))
        check(row.get('hours_week') == WEEK_OLD, 'with the week untouched',
              json.dumps(row.get('hours_week'))[:120])

        note_patch['rows'][0]['hours_week'] = WEEK_NEW
        note_patch['rows'][0]['hours_note'] = 'a note about a week the row does not hold'
        json.dump(note_patch, open(np, 'w', encoding='utf-8'), ensure_ascii=False)
        rc, out, err = run(blanker, 'notetest', np, '--apply', cwd=tmp)
        check(rc == 3, 'a note patch stating a different week is refused', 'rc=%d' % rc)
        check('still carries hours_week' in (out + err),
              'and the refusal names the field', (out + err).strip()[-300:])

        # Clearing. 2 January, main's ruling on Olive: a note a later read disproved comes off
        # through this door, under the same guard as a note going on - the patch states the row's
        # current week, so the note it removes described that week.
        note_patch['rows'][0]['hours_week'] = WEEK_OLD
        note_patch['rows'][0]['hours_note'] = ''
        note_patch['rows'][0]['clear'] = True
        json.dump(note_patch, open(np, 'w', encoding='utf-8'), ensure_ascii=False)
        rc, out, err = run(blanker, 'notetest', np, '--apply', cwd=tmp)
        check(rc == 0, 'a clear stating the row\u2019s own week lands', (err or out).strip()[-300:])
        row = json.load(open(cityfile_path, encoding='utf-8'))[0]
        check(not row.get('hours_note'), 'and the note is gone', repr(row.get('hours_note')))
        check(row.get('hours_week') == WEEK_OLD, 'with the week untouched',
              json.dumps(row.get('hours_week'))[:120])

        # A clear that states a week the row does not hold is refused, like any other note patch,
        # and the note it would have removed stays where it was.
        doc = json.load(open(cityfile_path, encoding='utf-8'))
        doc[0]['hours_note'] = OLD_NOTE
        json.dump(doc, open(cityfile_path, 'w', encoding='utf-8'), ensure_ascii=False,
                  separators=(',', ':'))
        note_patch['rows'][0]['hours_week'] = WEEK_NEW
        json.dump(note_patch, open(np, 'w', encoding='utf-8'), ensure_ascii=False)
        rc, out, err = run(blanker, 'notetest', np, '--apply', cwd=tmp)
        check(rc == 3, 'a clear stating a different week is refused', 'rc=%d' % rc)
        check(json.load(open(cityfile_path, encoding='utf-8'))[0].get('hours_note') == OLD_NOTE,
              'and the note stays on the row', '')

        # A clear with no week stated at all is refused: the guard is the week, not the intent.
        note_patch['rows'][0].pop('hours_week')
        json.dump(note_patch, open(np, 'w', encoding='utf-8'), ensure_ascii=False)
        rc, out, err = run(blanker, 'notetest', np, '--apply', cwd=tmp)
        check(rc == 3, 'a clear with no week stated is refused', 'rc=%d' % rc)

    if failures:
        print('\n%d check(s) failed' % len(failures))
        for f in failures:
            print('  - ' + f)
        return 1
    print('\nall checks passed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
