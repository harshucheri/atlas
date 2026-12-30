#!/usr/bin/env python3
"""Take one field off rows that already carry it, and say why on the row.

A subset re-cut cannot remove a value that has already landed, so a value that turns
out to be unreadable needs its own shape. This is that shape:

    {"kind_of_patch": "blank", "mode": "blank", "key": "link",
     "field": "hours_week",
     "rows": [{"name": "...", "link": "...", "hours_note": "why it was taken off"}]}

It refuses anything it cannot place exactly:
  - a row whose link is not in the city file, or whose link matches more than one row;
  - a row that does not carry the field at all (nothing to blank, so the patch is stale);
  - a field the patch does not name, or a field that is not blankable here;
  - a blank with no reason: the reason is the whole point, because the value is gone.

Only the named field is touched, and only by removing it. Nothing else in the row changes
except the reason it leaves behind.

Usage: tools/apply_field_blank.py <city> <patch.json> [--apply]
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile
import patch_counts

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLANKABLE = ('hours_week', 'hours', 'area', 'price_note', 'description')
NOTE_FIELD = {'hours_week': 'hours_note', 'hours': 'hours_note', 'area': 'area_note',
              'price_note': 'price_note_note', 'description': 'description_note'}


def place_id(link):
    import re
    for pat in (r'place_id:([A-Za-z0-9_-]+)', r'[?&]query_place_id=([A-Za-z0-9_-]+)', r'!19s([A-Za-z0-9_-]+)'):
        m = re.search(pat, link or '')
        if m:
            return m.group(1)
    return None


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('city')
    ap.add_argument('patch')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args(argv[1:])

    patch = json.load(open(a.patch, encoding='utf-8'))
    field = patch.get('field')
    if patch.get('kind_of_patch') != 'blank' and patch.get('mode') != 'blank':
        print('REFUSING: not a blank patch (kind_of_patch %r)' % patch.get('kind_of_patch'))
        return 2
    if field not in BLANKABLE:
        print('REFUSING: field %r is not blankable here (%s)' % (field, ', '.join(BLANKABLE)))
        return 2

    stem = cityfile.resolve_city(a.city)
    if not stem:
        print('REFUSING: no city file for %r' % a.city)
        return 2
    path = os.path.join(REPO, 'data', 'cities', '%s.json' % stem)
    doc, rows, dump, shape = cityfile.load(path)

    problems, jobs = [], []
    for job in patch.get('rows') or []:
        link = (job.get('link') or '').strip()
        note = (job.get(NOTE_FIELD[field]) or job.get('note') or '').strip()
        if not link:
            problems.append('%r has no link' % (job.get('name') or '?'))
            continue
        if not note:
            problems.append('%r: a blank with no reason' % (job.get('name') or link[:40]))
            continue
        want = place_id(link)
        hits = [r for r in rows if isinstance(r, dict)
                and ((r.get('link') or '') == link or (want and place_id(r.get('link')) == want))]
        if len(hits) != 1:
            problems.append('%r matched %d rows' % (job.get('name') or link[:40], len(hits)))
            continue
        row = hits[0]
        if field not in row:
            problems.append('%r does not carry %s - the patch is stale' % (row.get('name'), field))
            continue
        jobs.append((row, note))

    if problems:
        for p in problems:
            print('REFUSING: ' + p)
        print('REFUSING: %d problem(s); nothing was written' % len(problems))
        return 3

    for row, note in jobs:
        row.pop(field, None)
        nf = NOTE_FIELD[field]
        if note and not (row.get(nf) or '').strip():
            row[nf] = note
    print('%-14s %d row(s) blanked on %s' % (stem, len(jobs), field))
    patch_counts.reconcile('blank:%s' % stem, len(patch.get('rows') or []), len(jobs), 0, 0, applying=a.apply)
    if not a.apply:
        print('dry run; nothing written')
        return 0
    cityfile.write(path, doc, dump, expected=len(patch.get('rows') or []), changed=len(jobs))
    print('written %s' % os.path.relpath(path, REPO))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
