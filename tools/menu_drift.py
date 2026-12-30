#!/usr/bin/env python3
"""Compare the two stores a menu lives in, city by city.

Every has_menu row carries its own copy of the menu in the city file (row['menu'],
summarised in row['menu_marks']) and the app fetches data/menus/<slug>/<i>.json. A
patch that writes one side and not the other leaves the app right and every reader of
the row copy wrong - which is how a withdrawn veg mark came back.

    python3 tools/menu_drift.py            # every city, summary per city
    python3 tools/menu_drift.py bengaluru  # one city, row by row
"""
import collections, glob, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from menukey import menu_key  # a menu file is named for its row's key, not its position

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def file_counts(items):
    return {
        'items': len(items),
        'veg': sum(1 for x in items if x.get('veg') == 'veg'),
        'non_veg': sum(1 for x in items if x.get('veg') == 'non-veg'),
        'unknown': sum(1 for x in items if x.get('veg') not in ('veg', 'non-veg')),
        'printed': sum(1 for x in items if x.get('veg_source') == 'printed'),
    }


def row_counts(row):
    menu = row.get('menu') or []
    marks = row.get('menu_marks') or {}
    return {
        'items': len(menu),
        'veg': sum(1 for x in menu if x.get('veg') == 'veg'),
        'non_veg': sum(1 for x in menu if x.get('veg') == 'non-veg'),
        'unknown': sum(1 for x in menu if x.get('veg') not in ('veg', 'non-veg')),
        'printed': marks.get('printed', 0),
    }


def city(slug, verbose=False):
    rows = json.load(open(os.path.join(ROOT, 'data', 'cities', f'{slug}.json'), encoding='utf-8'))
    rows = rows['rows'] if isinstance(rows, dict) else rows
    drifted, compared, missing = [], 0, 0
    for i, r in enumerate(rows):
        if not isinstance(r, dict) or not r.get('has_menu'):
            continue
        mk = menu_key(r)
        if not mk:
            missing += 1
            continue
        path = os.path.join(ROOT, 'data', 'menus', slug, mk + '.json')
        if not os.path.exists(path):
            missing += 1
            continue
        items = json.load(open(path, encoding='utf-8'))
        a, b = file_counts(items), row_counts(r)
        compared += 1
        if a != b:
            drifted.append({'row': i, 'name': r.get('name'), 'file': a, 'row_copy': b})
    return {'city': slug, 'compared': compared, 'drifted': drifted, 'row_without_file': missing}


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    slugs = [only] if only else sorted(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(ROOT, 'data', 'cities', '*.json'))
                                       if not p.endswith(('index.json', 'search.json', 'suggest.json')))
    total_rows = total_drift = 0
    per_city = []
    for s in slugs:
        res = city(s, verbose=bool(only))
        total_rows += res['compared']
        total_drift += len(res['drifted'])
        if res['drifted'] or only:
            per_city.append(res)
        if only:
            for d in res['drifted']:
                print(d['row'], d['name'], '| file', d['file'], '| row copy', d['row_copy'])
    print(f'compared {total_rows} has_menu rows with a menu file; {total_drift} drift')
    for res in sorted(per_city, key=lambda r: -len(r['drifted'])):
        if not only:
            print(f"  {res['city']}: {len(res['drifted'])} drifted of {res['compared']} compared"
                  + (f", {res['row_without_file']} has_menu rows with no file" if res['row_without_file'] else ''))


if __name__ == '__main__':
    main()
