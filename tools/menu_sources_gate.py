#!/usr/bin/env python3
"""Every menu file must record where its deck came from.

A menu file whose items carry no page_url and no page_id cannot be attributed:
on 29 December all 155 unfetched files were unattributable at once for exactly
that reason, and the same was true of the whole corpus - 1,215 files, every one
of them. So this gate does not pretend the backlog can be failed away. It freezes
today's list in tools/menu/no-source-baseline.json and fails on a file that is not
in it: an existing file may stay sourceless, a new one may not be added.

Usage: python3 tools/menu_sources_gate.py [--report]
Exit 1 when a menu file outside the baseline carries no source.
"""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
BASELINE = os.path.join(HERE, 'menu', 'no-source-baseline.json')

sys.path.insert(0, HERE)
from menukey import menu_key  # a fragment is named for its row's key, not its position


_ROWS = {}
_KEYS = {}


def rows_of(city):
    if city not in _ROWS:
        try:
            doc = json.load(open(os.path.join(REPO, 'data', 'cities', city + '.json'), encoding='utf-8'))
            _ROWS[city] = doc.get('rows') if isinstance(doc, dict) else doc
        except (OSError, ValueError):
            _ROWS[city] = None
    return _ROWS[city]


def row_for_key(city, mk):
    """The city-file row a fragment is served for.

    A fragment is named for its row's key (data/menus/<city>/<key>.json), so the row
    carrying that key is the fragment's owner. The row records where its deck came
    from in menu_source or menu_from; that is a real attribution, and it is the one
    that survives a regeneration because the build derives every fragment from its row.
    """
    if city not in _KEYS:
        rows = rows_of(city)
        table = {}
        if isinstance(rows, list):
            for r in rows:
                if isinstance(r, dict):
                    k = menu_key(r)
                    if k:
                        table.setdefault(k, r)
        _KEYS[city] = table
    return _KEYS[city].get(mk)


def remap_baseline():
    """Rewrite the baseline's file names from positions to keys, one entry at a time.

    The baseline is a record of which files had no source on the day it was frozen. A
    rename must not turn it into a list of names that no longer exist, and regenerating
    it from a fresh scan would make it a rubber stamp for whatever the tree holds now.
    So each entry is translated by its own row: position i becomes the key of the row at
    position i. An entry whose row is gone keeps its old name and is reported.
    """
    base = json.load(open(BASELINE, encoding='utf-8'))
    moved, stuck = 0, []
    for e in base.get('files', []):
        parts = e['file'].split('/')
        if len(parts) != 4 or not parts[3].endswith('.json'):
            stuck.append(e['file'])
            continue
        city, stem = parts[2], parts[3][:-5]
        if not stem.isdigit():
            continue  # already a key
        rows = rows_of(city)
        pos = int(stem)
        row = rows[pos] if isinstance(rows, list) and pos < len(rows) else None
        mk = menu_key(row) if isinstance(row, dict) else ''
        if not mk:
            stuck.append(e['file'])
            continue
        e['file'] = 'data/menus/%s/%s.json' % (city, mk)
        e['was'] = 'data/menus/%s/%s.json' % (city, stem)
        moved += 1
    base['files'] = sorted(base['files'], key=lambda x: x['file'])
    base['note'] = base.get('note', '') + (
        ' Renamed from row positions to row keys on 30 December; each entry was translated by '
        'its own row, not rescanned.')
    json.dump(base, open(BASELINE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    open(BASELINE, 'a', encoding='utf-8').write('\n')
    print('baseline: %d entries translated to keys, %d left as they were' % (moved, len(stuck)))
    for f in stuck:
        print('  UNRESOLVED ' + f)
    return 0


def scan():
    out = []
    for f in sorted(glob.glob(os.path.join(REPO, 'data', 'menus', '*', '*.json'))):
        try:
            items = json.load(open(f, encoding='utf-8'))
        except Exception:
            items = []
        if not isinstance(items, list):
            items = []
        if any(isinstance(i, dict) and (i.get('page_url') or i.get('page_id')) for i in items):
            continue
        rel = os.path.relpath(f, REPO)
        parts = rel.split(os.sep)
        row = row_for_key(parts[2], parts[3][:-5])
        if row and (row.get('menu_source') or row.get('menu_from')):
            continue
        out.append(rel)
    return out


def main():
    if '--remap-baseline' in sys.argv:
        return remap_baseline()
    sourceless = scan()
    base = json.load(open(BASELINE, encoding='utf-8')) if os.path.exists(BASELINE) else {'files': []}
    known = {e['file'] for e in base.get('files', [])}
    new = [f for f in sourceless if f not in known]
    print('menu files with no source: %d, of which new since the baseline: %d'
          % (len(sourceless), len(new)))
    if '--report' in sys.argv:
        for f in sourceless[:20]:
            print('  ' + f)
    if new:
        for f in new:
            print('  NEW WITHOUT SOURCE: ' + f, file=sys.stderr)
        print('refusing: a menu file written without a page_url or page_id on its items', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
