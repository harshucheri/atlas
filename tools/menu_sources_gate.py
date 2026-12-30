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


_ROWS = {}


def row_at(city, pos):
    """The city-file row a fragment is served for.

    A fragment is fetched by position (loadMenu asks for <slug>/<pos>.json), so the
    row at that position is the fragment's owner. The row records where its deck
    came from in menu_source or menu_from; that is a real attribution, and it is
    the one that survives a regeneration because the build now derives every
    fragment from its row.
    """
    if city not in _ROWS:
        try:
            doc = json.load(open(os.path.join(REPO, 'data', 'cities', city + '.json'), encoding='utf-8'))
            _ROWS[city] = doc.get('rows') if isinstance(doc, dict) else doc
        except (OSError, ValueError):
            _ROWS[city] = None
    rows = _ROWS[city]
    if not isinstance(rows, list) or not 0 <= pos < len(rows):
        return None
    row = rows[pos]
    return row if isinstance(row, dict) else None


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
        row = row_at(parts[2], int(parts[3][:-5]))
        if row and (row.get('menu_source') or row.get('menu_from')):
            continue
        out.append(rel)
    return out


def main():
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
