#!/usr/bin/env python3
"""Every frame more than one row points at, across every city.

This is the check that catches an overwrite which has already shipped. A photo file is named from the
row's own slug, so two rows that share a name - two listings of one venue, or two different venues that
happen to be called the same thing - produce the same filename. The second write silently replaces the
first row's picture, and both rows then serve whichever bytes were written last. Nothing in the build
notices: every row still has a photo_file, and every file still exists.

  tools/check_shared_frames.py [--city dusseldorf] [--json]

Exit 0 when no path is shared. Exit 3 and the full list when one is, because a shared frame is a
wrong-venue picture on at least one live row until somebody decides which row it belongs to. The list
carries what the decision needs: city, row index, the row's place id, and whether the rows share a name.

It cannot say which row the picture belongs to - that needs the file's history - so it says what it
knows and leaves the judgement where it belongs.
"""
import argparse
import collections
import glob
import json
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CITY_DIR = os.path.join(REPO, 'data', 'cities')
PLACE_ID = re.compile(r'(?:query_place_id=|place_id[=:]|!19s)([A-Za-z0-9_-]{10,})')


def rows_of(doc):
    if isinstance(doc, list):
        return doc
    if isinstance(doc, dict) and isinstance(doc.get('rows'), list):
        return doc['rows']
    return []


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--city', default=None)
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)

    files = ([os.path.join(CITY_DIR, a.city + '.json')] if a.city
             else sorted(glob.glob(os.path.join(CITY_DIR, '*.json'))))
    shared = []
    for f in files:
        if os.path.basename(f) == 'index.json':
            continue
        city = os.path.basename(f)[:-5]
        try:
            rows = rows_of(json.load(open(f, encoding='utf-8')))
        except Exception as exc:
            print('REFUSING: cannot read %s: %s' % (f, exc), file=sys.stderr)
            return 3
        by = collections.defaultdict(list)
        for i, r in enumerate(rows):
            if isinstance(r, dict) and (r.get('photo_file') or '').strip():
                by[r['photo_file'].strip()].append(i)
        for path, idxs in sorted(by.items()):
            if len(idxs) < 2:
                continue
            shared.append({
                'city': city,
                'photo_file': path,
                'rows': [{
                    'idx': i,
                    'row': i + 1,
                    'name': rows[i].get('name'),
                    'place_id': (PLACE_ID.findall(rows[i].get('link') or '') or [None])[0],
                    'area': rows[i].get('area') or '',
                } for i in idxs],
                'same_name': len({rows[i].get('name') for i in idxs}) == 1,
            })

    if a.json:
        print(json.dumps(shared, ensure_ascii=False, indent=1))
    else:
        if not shared:
            print('no shared frames: every photo_file belongs to one row')
        for s in shared:
            print('%s: %s' % (s['city'], s['photo_file']))
            for r in s['rows']:
                print('    row %-5d %-34s place id %-28s area %r'
                      % (r['idx'], (r['name'] or '')[:34], r['place_id'] or '-', r['area']))
            print('    same name on every row: %s - a shared name is a decision, not a pass'
                  % s['same_name'])
    return 3 if shared else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
