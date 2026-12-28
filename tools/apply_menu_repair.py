#!/usr/bin/env python3
"""Apply a menu repair patch.

Patch shape (the convention the repair agent emits, adopted here):
  {city, generated, venues: [{row, i, venue, source, before, after, pages,
                              marks, menu: [ {item, dish, price, currency,
                                              veg, sec}, ... ]}]}

For each venue it writes the new menu to data/menus/<city>/<i>.json - that is
the file the app actually fetches - and keeps the row's own copy in step, so a
row read by anything else is not left stale.

Provenance travels with the marks: a dish whose veg came from the printed icon
gets veg_source "printed"; a dish the parser could not read gets "". A guessed
mark must never render as a fact, so nothing here invents one. The row also
carries menu_marks with the printed and unknown counts.

Usage: python3 tools/apply_menu_repair.py <patch.json> [--apply]
"""
import argparse
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def mark_menu(menu):
    """Mark a menu's veg provenance without inventing any.

    A dish that arrives with its own veg_source keeps it: a guess stays a
    guess, a printed icon stays printed. Only a dish with no source at all
    falls back to "printed", which is the case the original repair path was
    built for. Counts come back for the row's menu_marks.
    """
    printed = guessed = unknown = 0
    out = []
    for d in menu:
        if not isinstance(d, dict):
            continue
        v = str(d.get('veg') or '').strip().lower()
        item = dict(d)
        incoming = str(d.get('veg_source') or '').strip().lower()
        if v in ('veg', 'egg', 'non-veg', 'nonveg'):
            src = incoming or 'printed'
            item['veg_source'] = src
            if src == 'guessed':
                guessed += 1
            elif src == 'printed':
                printed += 1
        else:
            item['veg_source'] = ''
            unknown += 1
        out.append(item)
    return out, printed, guessed, unknown


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('patch')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()

    p = json.load(open(a.patch))
    city = str(p.get('city') or '').strip()
    venues = p.get('venues') or []
    if not city or not venues:
        print('patch has no city or no venues', file=sys.stderr)
        return 1

    city_path = os.path.join(REPO, 'data', 'cities', city + '.json')
    rows = json.load(open(city_path))
    applied = 0
    for v in venues:
        idx = v.get('row')
        i = v.get('i')
        menu, printed, guessed, unknown = mark_menu(v.get('menu') or [])
        row = rows[idx] if isinstance(idx, int) and 0 <= idx < len(rows) else None
        if row is None or str(row.get('name') or '').strip() != str(v.get('venue') or '').strip():
            print('row mismatch at %s: patch says %r, file has %r' % (
                idx, v.get('venue'), (row or {}).get('name')), file=sys.stderr)
            continue
        if i != idx:
            print('note: patch i %r differs from row %r; the app fetches <row>.json, '
                  'so the row index wins' % (i, idx))
        mp = os.path.join(REPO, 'data', 'menus', city, str(idx) + '.json')
        if a.apply:
            os.makedirs(os.path.dirname(mp), exist_ok=True)
            open(mp, 'w').write(json.dumps(menu, ensure_ascii=False, indent=0) + '\n')
            row['menu'] = menu
            row['menu_marks'] = {'printed': printed, 'guessed': guessed, 'unknown': unknown}
            applied += 1
        print('%-40s row %s i %s  dishes %d (printed %d, guessed %d, unknown %d)' % (
            v.get('venue'), idx, i, len(menu), printed, guessed, unknown))
    if a.apply and applied:
        # Keep the city file's own shape: these files are compact in most
        # cities, and a reformat would bury the real change in the diff.
        with open(city_path) as fh:
            was_compact = '\n' not in fh.read()
        body = (json.dumps(rows, ensure_ascii=False, separators=(',', ':'))
                if was_compact else json.dumps(rows, ensure_ascii=False, indent=1) + '\n')
        open(city_path, 'w').write(body)
    print(json.dumps({'applied': applied, 'of': len(venues), 'wrote': bool(a.apply)}, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
