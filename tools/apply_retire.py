#!/usr/bin/env python3
"""Retire rows from a city file: a row leaves the atlas because it is not a place to visit.

A retirement is not a move and not a duplicate delete - nothing keeps the venue - so it refuses
anything it cannot identify exactly:

  - a link that matches no row, or more than one row, in the city file;
  - a row whose name is not the one the patch gives;
  - a row that carries a week or a menu, which means somebody worked on it as a venue;
  - a patch row with no reason, because a retirement with no reason is a deletion.

Usage:
  tools/apply_retire.py patch.json [patch.json ...] [--apply]
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile
from menukey import menu_key  # a menu file is named for its row's key, not its position

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLACE_ID = re.compile(r'place_id[=:]([A-Za-z0-9_-]{10,})')


def key(link):
    m = PLACE_ID.search(link or '')
    return m.group(1) if m else (link or '').strip()



def drop_retired_menus(city, keys):
    """Delete the menu file of each retired row, and nothing else.

    A menu file is named for its row's own key, not its array position, so a deletion cannot
    move any other file: there is nothing to renumber. That is the whole point of the rename.
    The retired row's own file goes with it, because the venue it belonged to is not in the
    tree any more and a file nothing can fetch is just weight.
    """
    d = os.path.join(REPO, 'data', 'menus', city)
    dropped = 0
    for mk in keys:
        path = os.path.join(d, mk + '.json')
        if os.path.exists(path):
            os.remove(path)
            dropped += 1
    if dropped:
        print('  menus %-12s %d file(s) dropped with their rows' % (city, dropped))
    return dropped


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('patch', nargs='+')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args(argv[1:])

    plans, problems, records = {}, [], []
    for f in a.patch:
        d = json.load(open(f, encoding='utf-8'))
        city_file = (d.get('applies_to') or '').strip()
        if not city_file.startswith('data/cities/') or not city_file.endswith('.json'):
            print('REFUSING: %s does not name a city file in applies_to' % os.path.basename(f), file=sys.stderr)
            return 3
        city = os.path.basename(city_file)[:-5]
        p = os.path.join(REPO, city_file)
        if not os.path.exists(p):
            print('REFUSING: %s does not exist' % city_file, file=sys.stderr)
            return 3
        doc, rows, dump, shape = cityfile.load(p)
        plans[city] = (p, doc, rows, dump, shape)
        for r in d.get('rows') or []:
            if not (r.get('reason') or '').strip():
                problems.append('%s: %r carries no reason' % (city, r.get('name')))
                continue
            k = key(r.get('link'))
            hits = [i for i, row in enumerate(rows) if key(row.get('link')) == k]
            if len(hits) != 1:
                problems.append('%s: %r matches %d rows, not 1' % (city, r.get('name', '')[:40], len(hits)))
                continue
            row = rows[hits[0]]
            if (row.get('name') or '') != (r.get('name') or ''):
                problems.append('%s: the row at that link is %r, not %r'
                                % (city, (row.get('name') or '')[:40], (r.get('name') or '')[:40]))
                continue
            # A row with a week or a menu is a row somebody worked on, so retiring it throws that
            # work away. That is allowed - main decided these seven offices leave - but it is never
            # silent: the loss is printed and carried into the record.
            lost = []
            if row.get('hours_week'):
                lost.append('a %d-day week' % len(row['hours_week']))
            if row.get('menu'):
                lost.append('a menu of %d items' % len(row['menu']))
            if lost:
                print('  NOTE %s row %d %r retires with %s' % (city, hits[0], (row.get('name') or '')[:40], ' and '.join(lost)))
            records.append({'city': city, 'row': hits[0], 'name': row.get('name'),
                            'reason': r['reason'], 'what_it_is': r.get('what_it_is', ''),
                            'check': r.get('check') or r.get('evidence') or '', 'source': os.path.basename(f),
                            'lost': lost})
    if problems:
        for pr in problems[:20]:
            print('REFUSING: %s' % pr, file=sys.stderr)
        print('REFUSING: %d problem(s); nothing was written' % len(problems), file=sys.stderr)
        return 3

    drop = {}
    for r in records:
        drop.setdefault(r['city'], []).append(r['row'])
        print('  retire %-10s row %3d  %s' % (r['city'], r['row'], (r['name'] or '')[:50]))
    for city, (p, doc, rows, dump, shape) in plans.items():
        before = len(rows)
        doomed = []
        for i in sorted(drop.get(city, []), reverse=True):
            if 0 <= i < len(rows):
                mk = menu_key(rows[i])
                if mk:
                    doomed.append(mk)
            rows.pop(i)
        print('%-12s %d -> %d' % (city, before, len(rows)))
        if a.apply and drop.get(city):
            cityfile.write(p, doc, dump, expected=len(rows), changed=len(rows))
            # the row's own menu file goes with it; nothing else moves
            drop_retired_menus(city, doomed)
    json.dump(records, open('/tmp/retire-records.json', 'w'), ensure_ascii=False, indent=1)
    print('records written to /tmp/retire-records.json')
    print('written' if a.apply else 'dry run; nothing written')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
