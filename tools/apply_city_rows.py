#!/usr/bin/env python3
"""Append delivered rows to a city file.

The batch is a plain list of rows for one city. The applier refuses anything it cannot
place exactly:

  - a row whose city does not fold to the city the file is named for;
  - a row with no link, or a link the file already holds, or a link twice in the batch;
  - a row with no name or no kind.

Nothing is overwritten: this applier only adds rows, and it reports the count it wrote.

Usage:
  tools/apply_city_rows.py <city-slug> batch.json [batch.json ...] [--apply]
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile
import patch_counts

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def fold(s):
    return ''.join(ch for ch in str(s or '').lower() if ch.isalnum())


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('city')
    ap.add_argument('batch', nargs='+')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args(argv[1:])

    p = os.path.join(REPO, 'data', 'cities', a.city + '.json')
    if not os.path.exists(p):
        print('REFUSING: no city file for %r' % a.city, file=sys.stderr)
        return 3
    doc, rows, dump, shape = cityfile.load(p)
    have = {}
    for r in rows:
        k = (r.get('link') or '').strip()
        if k:
            have[k] = r.get('name')

    incoming, problems, seen = [], [], {}
    for f in a.batch:
        data = json.load(open(f, encoding='utf-8'))
        if not isinstance(data, list):
            print('REFUSING: %s is not a list of rows' % os.path.basename(f), file=sys.stderr)
            return 3
        for r in data:
            name = (r.get('name') or '').strip()
            link = (r.get('link') or '').strip()
            if not name or not r.get('kind'):
                problems.append('%s: a row has no name or no kind' % os.path.basename(f))
                continue
            if not link:
                problems.append('%s: %r has no link' % (os.path.basename(f), name[:40]))
                continue
            if link in have:
                problems.append('%s: %r is already in %s as %r' % (os.path.basename(f), name[:40], a.city, (have[link] or '')[:40]))
                continue
            if link in seen:
                problems.append('%s: %r appears twice in the batch' % (os.path.basename(f), name[:40]))
                continue
            if fold(r.get('city')) and fold(r.get('city')) != fold(a.city):
                problems.append('%s: %r names the city %r' % (os.path.basename(f), name[:40], r.get('city')))
                continue
            seen[link] = name
            incoming.append(r)
    if problems:
        for pr in problems[:20]:
            print('REFUSING: %s' % pr, file=sys.stderr)
        print('REFUSING: %d problem(s); nothing was written' % len(problems), file=sys.stderr)
        return 3

    total = len(incoming) + len(problems)
    rc = patch_counts.reconcile(a.city, total, len(incoming), 0, len(problems), applying=a.apply)
    print('%-22s %d rows -> %d rows (%d new)' % (a.city, len(rows), len(rows) + len(incoming), len(incoming)))
    if rc:
        return rc
    if not a.apply:
        print('dry run; nothing written')
        return 0
    rows.extend(incoming)
    cityfile.write(p, doc, dump, expected=len(rows), changed=len(rows))
    print('written')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
