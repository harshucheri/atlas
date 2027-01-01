#!/usr/bin/env python3
"""Re-derive area_clean from area on the rows a patch names.

The app draws the chip from area_clean first - app.js areaKey reads area_clean, then
area, then area_group - and tools/apply_area_spelling.py writes area alone. So a fold
that lands on area and not on area_clean leaves the chip reading the old spelling while
every check that folds area reports the city clean. That is what happened on 1 January:
five rows moved and the area gate went green over all five, because it was folding a
field the app does not draw.

This is the second half of an area change, run on the rows that change touched:

  - a row is found by place id when the patch carries a link, else by its exact name in
    its city; no match, or more than one, refuses the whole run rather than picking;
  - area_clean is re-derived with tools/area_normalise.normalise, the pass's own rule,
    from area (or area_group when area is blank), so the chip is text the row already
    carries and nothing is invented;
  - a patch row may state `to` instead, for the case where the raw area legitimately
    carries a qualifier the chip should not: mumbai's three CBD rows all read
    "CBD Belapur, Navi Mumbai" and two of them were already chipped CBD-Belapur by the
    area lane, so the third is set to the same chip rather than derived back to a
    spelling the city does not use;
  - a row that already carries that value is counted as already, never rewritten;
  - a row with no area_clean is left alone unless --add-missing is passed, because the
    app already falls back to area and writing the field changes no chip - which is why
    a whole-tree run is mostly invisible: on 1 January it would have added the field to
    5,173 rows and changed the chip text on 439;
  - every row in the patch must land as changed or already, or nothing is written.

Usage:
  tools/area_clean_resync.py patch.json [--apply] [--add-missing]
Exit 2 on a bad argument, 3 when a row cannot be placed or accounted for.
"""
import argparse
import collections
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import area_normalise
import cityfile
import patch_counts
import placeid

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PID = (re.compile(r'place_id:([A-Za-z0-9_-]+)'),
       re.compile(r'[?&]query_place_id=([A-Za-z0-9_-]+)'),
       re.compile(r'!19s([A-Za-z0-9_-]+)'))


def place_id(link):
    if not link:
        return None
    for rx in PID:
        m = rx.search(link)
        if m:
            return placeid.normalise(m.group(1))
    return None


def city_path(slug):
    return os.path.join(REPO, 'data', 'cities', slug + '.json')


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('patch')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--add-missing', action='store_true')
    a = ap.parse_args(argv[1:])
    patch = json.load(open(a.patch, encoding='utf-8'))
    by_city = collections.defaultdict(list)
    for r in patch.get('rows') or []:
        # 1 Jan: a whitespace-only name is truthy, so it cleared this guard and then matched by a
        # name nothing carries. The guard reads the stripped values, like every check below it.
        if (not str(r.get('city') or '').strip()
                or not (str(r.get('name') or '').strip() or str(r.get('link') or '').strip())):
            print('REFUSING: a patch row needs a city and a name or a link: %r' % (r,), file=sys.stderr)
            return 2
        by_city[r['city']].append(r)

    changed = missing = already = skipped = added = 0
    problems = []
    for slug, jobs in sorted(by_city.items()):
        path = city_path(slug)
        if not os.path.exists(path):
            problems.append('%s: no city file' % slug)
            missing += len(jobs)
            continue
        doc, rows, dump, shape = cityfile.load(path)
        n = 0
        for job in jobs:
            if job.get('link'):
                want = place_id(job['link'])
                hits = [r for r in rows if isinstance(r, dict)
                        and (r.get('link') == job['link']
                             or (want and place_id(r.get('link')) == want))]
            else:
                hits = [r for r in rows if isinstance(r, dict) and r.get('name') == job['name']]
            if len(hits) != 1:
                problems.append('%s: %s matched %d rows' % (slug, job.get('name') or job.get('link'), len(hits)))
                missing += 1
                continue
            row = hits[0]
            raw = str(row.get('area') or row.get('area_group') or '').strip()
            stated = str(job.get('to') or '').strip()
            clean = stated or (area_normalise.normalise(raw, row.get('city'), row.get('state'), row.get('country')) or raw)
            if not clean:
                problems.append('%s: %s carries no area to derive a chip from' % (slug, row.get('name')))
                skipped += 1
                continue
            current = (row.get('area_clean') or '').strip()
            if not current:
                if not a.add_missing:
                    print('%s | %s | no area_clean, chip already reads %r - left alone'
                          % (slug, row.get('name'), clean))
                    already += 1
                    continue
                row['area_clean'] = clean
                added += 1
                n += 1
                print('%s | %s | added area_clean %r' % (slug, row.get('name'), clean))
                continue
            if current == clean:
                already += 1
                continue
            row['area_clean'] = clean
            n += 1
            print('%s | %s | chip %r -> %r' % (slug, row.get('name'), current, clean))
        if n:
            changed += n
            if a.apply:
                cityfile.write(path, doc, dump, expected=n, changed=n)
        print('%-14s %d of %d changed' % (slug, n, len(jobs)))
    total = sum(len(v) for v in by_city.values())
    for p in problems[:15]:
        print('  ' + p)
    if added:
        print('%d row(s) gained the field itself (--add-missing)' % added)
    rc = patch_counts.reconcile('area_clean', total, changed, already, skipped + missing, applying=a.apply)
    if not a.apply:
        print('dry run; nothing written')
    return rc


if __name__ == '__main__':
    sys.exit(main(sys.argv))
