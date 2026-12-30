#!/usr/bin/env python3
"""Apply a delivered area patch: rows matched by their exact link, given an area.

The area is a chip on the city page, so the applier refuses more than it accepts:

  - a link that matches no row, or more than one row, in its city file;
  - a row that already carries a different area - an area is never overwritten here,
    because the row's own value came from a reading and this patch is a second opinion;
  - a patch whose city does not exist, or whose row count changes.

A patch row may carry a note: it lands as area_note on the row, so a chip whose
derivation is not obvious keeps its evidence, and it never overwrites a note the
row already carries.

A row that already carries the same area is counted and left alone.

Usage:
  tools/apply_area_patch.py patch.json [patch.json ...] [--apply]
Exit 2 on a bad argument, 3 when the patch is refused, 0 otherwise.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The patch and the row spell the same place two ways: the patch carries
# .../maps/place/?q=place_id:ChIJ..., a row carries .../maps/search/?api=1&query=..&query_place_id=ChIJ...
# Matching the strings would find nothing in any city, so the place id is the key.
PLACE_ID = re.compile(r'place_id[=:]([A-Za-z0-9_-]{10,})')


def place_id(link):
    m = PLACE_ID.search(link or '')
    return m.group(1) if m else None


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('patch', nargs='+')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args(argv[1:])

    per_city = {}
    for f in a.patch:
        d = json.load(open(f, encoding='utf-8'))
        city = (d.get('city') or '').strip()
        rows = d.get('rows') or []
        if not city or not rows:
            print('REFUSING: %s names no city or carries no rows' % f, file=sys.stderr)
            return 3
        per_city.setdefault(city, []).extend((r, f) for r in rows)

    problems, plans = [], {}
    for city, items in sorted(per_city.items()):
        p = os.path.join(REPO, 'data', 'cities', city + '.json')
        if not os.path.exists(p):
            problems.append('%s: no such city file' % city)
            continue
        doc, rows, dump, shape = cityfile.load(p)
        plans[city] = (p, doc, rows, dump, shape, items)
        for want, f in items:
            link = (want.get('link') or '').strip()
            area = (want.get('area') or '').strip()
            if not link or not area:
                problems.append('%s: a patch row names no link or no area' % city)
                continue
            pid = place_id(link)
            if pid:
                hits = [r for r in rows if place_id(r.get('link')) == pid]
            else:
                hits = [r for r in rows if (r.get('link') or '').strip() == link]
            if len(hits) != 1:
                problems.append('%s: the place %s matches %d rows, not 1'
                                % (city, (pid or link)[:44], len(hits)))
                continue
            cur = (hits[0].get('area') or '').strip()
            if cur and cur != area:
                problems.append('%s: %r already carries the area %r and the patch says %r'
                                % (city, hits[0].get('name', '')[:40], cur, area))
    if problems:
        for pr in problems[:20]:
            print('REFUSING: %s' % pr, file=sys.stderr)
        print('REFUSING: %d problem(s); nothing was written' % len(problems), file=sys.stderr)
        return 3

    for city, (p, doc, rows, dump, shape, items) in sorted(plans.items()):
        filled = same = 0
        for want, f in items:
            link = want['link'].strip()
            area = want['area'].strip()
            pid = place_id(link)
            row = ([r for r in rows if place_id(r.get('link')) == pid] if pid
                   else [r for r in rows if (r.get('link') or '').strip() == link])[0]
            if (row.get('area') or '').strip() == area:
                same += 1
                continue
            row['area'] = area
            note = (want.get('note') or '').strip()
            if note:
                # a chip whose derivation is not obvious travels with its evidence; the note is
                # written once and never overwrites a note the row already carries
                if row.get('area_note') and row['area_note'].strip() != note:
                    print('%s: %r already carries an area_note; left alone'
                          % (city, row.get('name', '')[:40]))
                elif not row.get('area_note'):
                    row['area_note'] = note
            filled += 1
        print('%-14s patch %2d  filled %2d  already set %2d  rows %d'
              % (city, len(items), filled, same, len(rows)))
        if a.apply and filled:
            cityfile.write(p, doc, dump, expected=len(rows), changed=len(rows))
    if not a.apply:
        print('dry run; nothing written')
    else:
        print('written')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
