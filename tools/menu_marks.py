#!/usr/bin/env python3
"""Derive a row's marks summary from its own items, so the two cannot disagree.

The summary used to be an independent field written beside the menu, and on
29 December 39 of 1,164 rows carried one that disagreed with their items - Ivorry
said printed 0 against 99 printed marks. A number that is computed cannot drift
from what it counts, so the build derives it.

A row that carries no summary at all is left alone: absence is a state the app
already handles, and inventing one for a row whose marks were never written is a
different change from correcting one that is wrong.

Usage: python3 tools/menu_marks.py [--report]
"""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cityfile  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from menukey import menu_key  # a menu file is named for its row's key, not its position

REPO = os.path.dirname(HERE)


def marks_from_items(items):
    printed = guessed = unknown = 0
    for it in items or []:
        if not isinstance(it, dict):
            continue
        src = (it.get('veg_source') or '').strip()
        if src == 'printed':
            printed += 1
        elif src == 'guessed':
            guessed += 1
        else:
            unknown += 1
    return {'printed': printed, 'guessed': guessed, 'unknown': unknown}


def row_items(row, city, index):
    items = row.get('menu')
    if isinstance(items, list) and items:
        return items
    mk = menu_key(row)
    if not mk:
        return []
    path = os.path.join(REPO, 'data', 'menus', city, mk + '.json')
    if os.path.exists(path):
        try:
            loaded = json.load(open(path, encoding='utf-8'))
            if isinstance(loaded, list):
                return loaded
        except Exception:
            return []
    return []


def main():
    report = '--report' in sys.argv
    fixed = 0
    checked = 0
    examples = []
    for f in sorted(glob.glob(os.path.join(REPO, 'data', 'cities', '*.json'))):
        city = os.path.basename(f)[:-5]
        if city == 'index':
            continue
        doc, rows, dump, shape = cityfile.load(f)
        if not isinstance(rows, list):
            continue
        changed = 0
        for i, row in enumerate(rows):
            if not isinstance(row, dict):
                continue
            have = row.get('menu_marks')
            if not isinstance(have, dict):
                continue
            items = row_items(row, city, i)
            if not items:
                continue
            checked += 1
            want = marks_from_items(items)
            if any(int(have.get(k, -1)) != want[k] for k in want):
                if len(examples) < 8:
                    examples.append((city, i, row.get('name'), have, want))
                row['menu_marks'] = want
                changed += 1
        if changed:
            cityfile.write(f, doc, dump, expected=changed, changed=changed)
            fixed += changed
    print('menu_marks derived from items: %d rows checked, %d corrected' % (checked, fixed))
    if report:
        for e in examples:
            print('  %s %s %s: was %s, now %s' % (e[0], e[1], (e[2] or '')[:22], e[3], e[4]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
