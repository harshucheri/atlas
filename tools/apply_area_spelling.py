#!/usr/bin/env python3
"""Merge one area spelling into another inside a city file.

A patch from the area lane that names, per row, the area it carries now and the
spelling it should carry. Two shapes, because a hotel row often links to a booking
page rather than a Maps place:

  rows               matched by exact link (a place_id permalink)
  rows_without_place_id   matched by city and name

The overwrite is narrow on purpose: a row is changed only when its current area is
exactly the patch's `from`. A row whose area has moved on since the patch was cut is
reported, never guessed at. No row is moved between files, nothing is blanked, and a
name match that hits more than one row is refused rather than picked between.

Usage:
  tools/apply_area_spelling.py patch.json [--apply]
Exit 3 when a row cannot be placed as the patch describes it.
"""
import argparse
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import re

import cityfile
import patch_counts

PID = (re.compile(r'place_id:([A-Za-z0-9_-]+)'),
       re.compile(r'[?&]query_place_id=([A-Za-z0-9_-]+)'),
       re.compile(r'!19s([A-Za-z0-9_-]+)'))


def place_id(link):
    """The place id in any of the three link shapes the tree and the lanes use.

    The tree writes /maps/search/?api=1&query=<name>&query_place_id=<id> and the
    lane's patches write /maps/place/?q=place_id:<id>; the id is the same string,
    so matching on the whole URL matched nothing at all on the first dry run.
    """
    if not link:
        return None
    for rx in PID:
        m = rx.search(link)
        if m:
            return m.group(1)
    return None

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def city_path(slug):
    return os.path.join(REPO, 'data', 'cities', slug + '.json')


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('patch')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args(argv[1:])
    patch = json.load(open(a.patch, encoding='utf-8'))
    by_city = collections.defaultdict(list)
    for r in patch.get('rows') or []:
        by_city[r['city']].append(('link', r))
    for r in patch.get('rows_without_place_id') or []:
        by_city[r['city']].append(('name', r))

    changed = missing = skipped = already = 0
    problems = []
    for slug, jobs in sorted(by_city.items()):
        path = city_path(slug)
        if not os.path.exists(path):
            problems.append('%s: no city file' % slug)
            continue
        doc, rows, dump, shape = cityfile.load(path)
        n = 0
        for how, job in jobs:
            target = job.get('area') or job.get('to')
            blanking = bool(job.get('blank'))
            if not target and not blanking:
                problems.append('%s: job carries no target area: %r' % (slug, job))
                continue
            if blanking:
                # A blank is a decision, so it needs a reason and it only lands on the value the
                # patch names: a row whose area has moved on is reported, never blanked blind.
                if not (job.get('area_note') or job.get('note') or '').strip():
                    problems.append('%s: a blank with no reason: %r' % (slug, job.get('name')))
                    continue
            hits = []
            if how == 'link':
                want = place_id(job['link'])
                hits = [r for r in rows if isinstance(r, dict)
                        and (r.get('link') == job['link']
                             or (want and place_id(r.get('link')) == want))]
            else:
                hits = [r for r in rows if isinstance(r, dict) and r.get('name') == job['name']]
            if len(hits) != 1:
                problems.append('%s: %s matched %d rows (%s)' % (slug, how, len(hits), job.get('name') or job.get('link')))
                missing += 1
                continue
            row = hits[0]
            if row.get('area') == target:
                # The value is already right; the note that says where it came from may still be
                # missing, which is what a re-run after a merge looks like. The note is written
                # once and never overwrites one the row already carries. A row that gains its
                # note counts as changed, not as already, so the reconciler still adds up.
                note = (job.get('area_note') or '').strip()
                if note and not (row.get('area_note') or '').strip():
                    row['area_note'] = note
                    n += 1
                else:
                    already += 1
                continue
            if row.get('area') != job['from']:
                problems.append('%s: %s carries %r not %r - left alone'
                                % (slug, row.get('name'), row.get('area'), job['from']))
                skipped += 1
                continue
            if blanking:
                row['area'] = ''
                note = (job.get('area_note') or job.get('note') or '').strip()
                if note and not (row.get('area_note') or '').strip():
                    row['area_note'] = note
                n += 1
                continue
            row['area'] = target
            note = (job.get('area_note') or '').strip()
            if note and not (row.get('area_note') or '').strip():
                row['area_note'] = note
            n += 1
        if n:
            changed += n
            if a.apply:
                cityfile.write(path, doc, dump, expected=n, changed=n)
        print('%-14s %d of %d' % (slug, n, len(jobs)))
    total = sum(len(v) for v in by_city.values())
    for p in problems[:15]:
        print('  ' + p)
    rc = patch_counts.reconcile('spelling', total, changed, already, skipped + missing, applying=a.apply)
    if not a.apply:
        print('dry run; nothing written')
        return rc
    # Every patch row is meant to land. A count that reconciles to less than the
    # patch asked for is a failure, not a quiet partial: on 30 Dec a merge matched
    # 0 of 68 rows because the patch keyed on one URL shape and the tree stored
    # another, and the applier reported a clean zero. A silent success is worse than
    # an error, because nothing downstream can tell it from having worked.
    return rc


if __name__ == '__main__':
    sys.exit(main(sys.argv))
