#!/usr/bin/env python3
"""How much of the corpus has no hours, and which shipped cities are the reason
the hours programme has a list.

Reads tools/cities-shipped-without-hours.json and cross-checks it against the
index, so the record cannot quietly go stale: a city that now has hours is
reported as stale rather than left in the list, and a listed row count that no
longer matches its city file is reported too.
"""
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REC = os.path.join(REPO, 'tools', 'cities-shipped-without-hours.json')
IDX = os.path.join(REPO, 'data', 'cities', 'index.json')


def main():
    rec = json.load(open(REC, encoding='utf-8'))
    idx = json.load(open(IDX, encoding='utf-8'))
    by_city = {c['city'].lower(): c for c in idx['index']}
    zero = [c for c in idx['index'] if c.get('hours', 0) == 0 and c.get('rows', 0) > 0]
    print('%d of %d cities have no hours (%d rows between them)'
          % (len(zero), len(idx['index']), sum(c.get('rows', 0) for c in zero)))
    print('shipped with photos and no hours: %d' % len(rec['cities']))
    stale = 0
    for c in rec['cities']:
        e = by_city.get(c['city'].lower())
        rows = json.load(open(os.path.join(REPO, c['file']), encoding='utf-8'))
        rows = rows['rows'] if isinstance(rows, dict) else rows
        with_hours = sum(1 for r in rows if r.get('hours'))
        framed = sum(1 for r in rows if r.get('photo_file') or r.get('photo') or r.get('imgs'))
        flags = []
        if e is None:
            flags.append('not in the index')
        elif e.get('hours', 0) > 0:
            flags.append('index now counts %d rows with hours - remove it from this list' % e['hours'])
        if len(rows) != c['rows']:
            flags.append('record says %d rows, file has %d' % (c['rows'], len(rows)))
        if with_hours != c['rows_with_hours']:
            flags.append('record says %d rows with hours, file has %d' % (c['rows_with_hours'], with_hours))
        if framed != c['framed']:
            flags.append('record says %d framed, file has %d' % (c['framed'], framed))
        if e is not None and e.get('photo', 0) != framed:
            flags.append('index counts %d frames, file has %d' % (e.get('photo', 0), framed))
        print('  %-10s %4d rows, %3d framed, %d with hours%s'
              % (c['city'], len(rows), framed, with_hours, ('  <-- ' + '; '.join(flags)) if flags else ''))
        stale += 1 if flags else 0
    return 1 if stale else 0


if __name__ == '__main__':
    sys.exit(main())
