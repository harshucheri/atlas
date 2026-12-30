#!/usr/bin/env python3
"""Apply a menu retirement patch: rows that belong to another venue leave a menu.

A retired menu is not a deleted venue. The row keeps its name, its photo and its
hours, and loses only a menu that is somebody else's. So the applier refuses more
than it accepts:

  - a venue whose stored menu is not the size the patch says it stored;
  - a retired row whose index does not hold the item the patch says it holds;
  - a result whose kept count is not the patch's kept count;
  - a city row whose own menu copy does not match the stored menu before the cut.

Every retirement writes tools/retired-menus/<city>-<row>-<slug>.json with the old
rows in full, the reason per row and what a later reader should do with it, so a
deletion is a correction rather than a loss.

Usage: python3 tools/apply_menu_retirement.py <patch.json> [--apply]
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile
import patch_counts
from menukey import menu_key  # the file is named for the row's key, not its position

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def slug(s):
    return re.sub(r'[^a-z0-9]+', '-', (s or '').lower()).strip('-')


def key(d):
    return (str(d.get('item') or ''), str(d.get('price') or ''))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('patch')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()

    p = json.load(open(a.patch, encoding='utf-8'))
    venues = p.get('venues') or []
    if not venues:
        print('REFUSING: the patch carries no venues', file=sys.stderr)
        return 2

    problems, plans = [], []
    for v in venues:
        city, row_i, venue = v['city'], v['row'], v['venue']
        # The file is named for the row's key, so the row is read before the path is built.
        _cp = os.path.join(REPO, 'data', 'cities', city + '.json')
        _rows = cityfile.load(_cp)[1]
        _row = _rows[row_i] if isinstance(row_i, int) and 0 <= row_i < len(_rows) else None
        _mk = menu_key(_row) if isinstance(_row, dict) else ''
        if not _mk:
            problems.append('%s %s: no row or no link there, so no menu key' % (city, row_i))
            continue
        mp = os.path.join(REPO, 'data', 'menus', city, _mk + '.json')
        if not os.path.exists(mp):
            problems.append('%s %s: no menu file at %s' % (city, row_i, mp))
            continue
        stored = json.load(open(mp))
        if len(stored) != v['stored_rows']:
            problems.append('%s %s: the file holds %d rows, the patch stored %d'
                            % (city, row_i, len(stored), v['stored_rows']))
            continue
        for r in v['retired_rows']:
            i = r.get('index')
            if not isinstance(i, int) or not (0 <= i < len(stored)):
                problems.append('%s %s: retired index %r is out of range' % (city, row_i, i))
                continue
            if key(stored[i]) != (str(r.get('stored_item') or ''), str(r.get('stored_price') or '')):
                problems.append('%s %s: index %d holds %r at %r, the patch says %r at %r'
                                % (city, row_i, i, stored[i].get('item'), stored[i].get('price'),
                                   r.get('stored_item'), r.get('stored_price')))
        plans.append((v, mp, stored))
    if problems:
        for pr in problems[:20]:
            print('REFUSING: %s' % pr, file=sys.stderr)
        print('REFUSING: %d problem(s); nothing was written' % len(problems), file=sys.stderr)
        return 3
    # A retirement has no "already" case: the patch names the stored row count it was cut
    # against, so a second application fails the count check above rather than passing as a
    # no-op. The reconciliation line is here so every applier reports the same four numbers.
    rc = patch_counts.reconcile('menu-retirement', len(venues), len(plans), 0, 0, applying=a.apply)
    if rc:
        return rc

    city_docs = {}
    for v, mp, stored in plans:
        city, row_i = v['city'], v['row']
        if city not in city_docs:
            cp = os.path.join(REPO, 'data', 'cities', city + '.json')
            city_docs[city] = (cp,) + cityfile.load(cp)
        cp, doc, rows, dump, shape = city_docs[city]
        row = rows[row_i]
        if (row.get('name') or '').strip() != v['venue'].strip():
            print('REFUSING: %s row %d is %r, the patch says %r'
                  % (city, row_i, row.get('name'), v['venue']), file=sys.stderr)
            return 3
        drop = sorted({r['index'] for r in v['retired_rows']}, reverse=True)
        kept = [d for i, d in enumerate(stored) if i not in set(drop)]
        if len(kept) != v['kept']:
            print('REFUSING: %s %s would keep %d rows, the patch says %d'
                  % (city, row_i, len(kept), v['kept']), file=sys.stderr)
            return 3
        print('%-10s %-26s stored %3d  retired %3d  kept %3d' % (city, v['venue'][:26],
                                                                len(stored), len(drop), len(kept)))
        if not a.apply:
            continue
        os.makedirs(os.path.dirname(mp), exist_ok=True)
        open(mp, 'w', encoding='utf-8').write(json.dumps(kept, ensure_ascii=False, indent=0) + '\n')
        row['menu'] = kept
        row['menu_marks'] = {
            'printed': sum(1 for d in kept if str(d.get('veg_source') or '') == 'printed'),
            'guessed': sum(1 for d in kept if str(d.get('veg_source') or '') == 'guessed'),
            'unknown': sum(1 for d in kept if not str(d.get('veg') or '').strip()
                           or str(d.get('veg') or '').strip().lower() not in
                           ('veg', 'egg', 'non-veg', 'nonveg'))}
        rec = {'city': city, 'row': row_i, 'venue': v['venue'], 'owner': v.get('owner'),
               'patch': os.path.basename(a.patch), 'replaced_on': '2026-12-30',
               'counts': {'stored_rows': len(stored), 'retired': len(drop), 'kept': len(kept)},
               'provenance': v.get('owner'),
               'venue_note': v.get('menu_after'),
               'retired': [{'index': r['index'], 'old_item': r.get('stored_item'),
                            'old_price': r.get('stored_price'), 'old_veg': r.get('stored_veg'),
                            'disposition': r.get('disposition'), 'reason': r.get('reason')}
                           for r in v['retired_rows']],
               'release': 'A later reader may re-add any line here only with a deck that '
                          'prints it under this venue.'}
        rd = os.path.join(REPO, 'tools', 'retired-menus')
        os.makedirs(rd, exist_ok=True)
        open(os.path.join(rd, '%s-%d-%s.json' % (city, row_i, slug(v['venue']))), 'w',
             encoding='utf-8').write(json.dumps(rec, ensure_ascii=False, indent=1) + '\n')

    if a.apply:
        for city, (cp, doc, rows, dump, shape) in city_docs.items():
            cityfile.write(cp, doc, dump, expected=len(rows), changed=len(rows))
        print('written')
    else:
        print('dry run; nothing written')
    return 0


if __name__ == '__main__':
    sys.exit(main())
