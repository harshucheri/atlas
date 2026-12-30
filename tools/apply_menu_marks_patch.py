#!/usr/bin/env python3
"""Apply a marks-only patch: diet marks and names, and nothing else.

A section re-cut carries the sections it did not read, and the rows it carried keep
whatever the old parse gave them. This is the narrow door for repairing those rows: a
patch that names a stored row by index, dish, price and section together, and asks only
for the mark and the name.

It refuses more than it accepts:

  - a row whose stored_index, dish, price and section do not ALL agree with the patch.
    No partial match and no fallback to the index alone: an index is a position, and
    positions move. A repair that lands on the wrong dish is worse than a refusal;
  - a patch row that would change anything other than veg, veg_source, printed_mark and
    the name;
  - a venue that matches no row, or more than one;
  - a batch where any row fails, checked before anything is written.

Usage: tools/apply_menu_marks_patch.py patch.json [--apply]
Exit 3 when a row cannot be placed as the patch describes it.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile
import patch_counts

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALLOWED = {'stored_index', 'dish', 'price', 'sec', 'veg', 'veg_source', 'printed_mark',
           'veg_basis', 'was', 'was_veg', 'was_veg_source', 'page_index', 'page_url',
           'deck_section', 'name_note', 'currency'}


def name_of(item):
    return (item.get('dish') or item.get('item') or item.get('printed_name') or '').strip()


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('patch')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--match-stored-name', action='store_true',
                    help='match a row on its stored name when the stored_index no longer '
                         'points at it, which happens when a re-cut rebuilt the menu after '
                         'the patch was cut. Still requires price and section to agree and '
                         'exactly one row to match.')
    a = ap.parse_args(argv[1:])
    p = json.load(open(a.patch, encoding='utf-8'))
    city = (p.get('city') or '').strip().lower()
    venue = (p.get('venue') or '').strip()
    rows = p.get('rows') or []
    if not city or not venue or not rows:
        print('REFUSING: the patch names no city, no venue or carries no rows', file=sys.stderr)
        return 3
    unknown = sorted({k for r in rows for k in r} - ALLOWED)
    if unknown:
        print('REFUSING: patch rows carry keys this applier does not consume: %s'
              % ', '.join(unknown), file=sys.stderr)
        return 3
    path = os.path.join(REPO, 'data', 'cities', city + '.json')
    doc, city_rows, dump, shape = cityfile.load(path)
    hits = [r for r in city_rows if isinstance(r, dict) and (r.get('name') or '').strip() == venue]
    if len(hits) != 1:
        print('REFUSING: %s matches %d rows in %s' % (venue, len(hits), city), file=sys.stderr)
        return 3
    row = hits[0]
    menu = row.get('menu')
    if not isinstance(menu, list) or not menu:
        print('REFUSING: %s carries no menu in the city file' % venue, file=sys.stderr)
        return 3
    problems, plans = [], []
    for r in rows:
        i = r.get('stored_index')
        if not isinstance(i, int) or not (0 <= i < len(menu)):
            problems.append('%s: stored_index %r is not in the stored menu' % (r.get('dish'), i))
            continue
        it = menu[i]
        _want_name = (r.get('dish') or '').strip()
        if a.match_stored_name and name_of(it) != _want_name:
            # The index is stale: a re-cut rebuilt this menu after the patch was cut, and the
            # patch carries the stored name in `was` for exactly this. Match on that name with
            # price and section still agreeing, and on nothing less - one row or none.
            was = (r.get('was') or '').strip()
            cand = [k for k, m in enumerate(menu) if isinstance(m, dict) and name_of(m) == was
                    and m.get('price') == r.get('price') and (m.get('sec') or '') == (r.get('sec') or '')]
            if len(cand) != 1:
                problems.append('%s: the stored name %r matches %d rows at that price and section'
                                % (r.get('dish'), was, len(cand)))
                continue
            print('  note: %r moved from %d to %d since the patch was cut'
                  % (was, i, cand[0]))
            i = cand[0]
            it = menu[i]
            _want_name = was  # the row still carries its stored name; the patch renames it
        got = (name_of(it), it.get('price'), (it.get('sec') or ''))
        want = (_want_name, r.get('price'), (r.get('sec') or ''))
        if got != want:
            problems.append('%s: the stored row at %d holds %r at %r in %r, the patch says %r at %r in %r'
                            % (r.get('dish'), i, got[0], got[1], got[2], want[0], want[1], want[2]))
            continue
        plans.append((i, r))
    if problems:
        for pr in problems[:20]:
            print('REFUSING: %s' % pr, file=sys.stderr)
        print('REFUSING: %d problem(s); nothing was written' % len(problems), file=sys.stderr)
        return 3
    rc = patch_counts.reconcile('menu-marks', len(rows), len(plans), 0, 0, applying=a.apply)
    if rc:
        return rc
    for i, r in plans:
        it = menu[i]
        print('  %-3d %-40s %s -> %s   %s -> %s' % (i, (r.get('dish') or '')[:40],
              it.get('veg'), r.get('veg'), it.get('veg_source'), r.get('veg_source')))
        if not a.apply:
            continue
        it['name_was'] = name_of(it)
        it['veg_was'] = it.get('veg')
        it['veg_source_was'] = it.get('veg_source')
        it['dish'] = (r.get('dish') or '').strip()
        it['veg'] = r.get('veg')
        it['veg_source'] = r.get('veg_source')
        if r.get('printed_mark'):
            it['printed_mark'] = r['printed_mark']
        if r.get('veg_basis'):
            it['veg_basis'] = r['veg_basis']
        if r.get('page_url'):
            it['page_url'] = r['page_url']
        if r.get('page_index') is not None:
            it['page_index'] = r['page_index']
        if r.get('name_note'):
            it['name_note'] = r['name_note']
        row['menu_checked'] = row.get('menu_checked') or '2026-12-30'
    if not a.apply:
        print('dry run; nothing written')
        return 0
    row['menu_marks'] = {
        'printed': sum(1 for d in menu if isinstance(d, dict) and d.get('veg_source') == 'printed'),
        'guessed': sum(1 for d in menu if isinstance(d, dict) and d.get('veg_source') == 'guessed'),
        'unknown': sum(1 for d in menu if isinstance(d, dict) and d.get('veg_source') not in ('printed', 'guessed'))}
    cityfile.write(path, doc, dump, expected=len(city_rows), changed=len(city_rows))
    print('wrote %s: %d row(s) re-marked on %s' % (path, len(plans), venue))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
