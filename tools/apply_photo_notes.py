#!/usr/bin/env python3
"""Say why a row has no picture, in two fields, so the two reasons stay separable.

A frameless row is three different things and the app has to be able to tell them apart:

  filled        the row carries a frame (photo_file or imgs)
  named-empty   the row has no frame and the tree says why (photo_note)
  held          nobody has looked yet, which is silence and reads as an oversight

This applier writes only the middle one, from the lane's unmatched file:

  photo_note         "gallery could not be matched to this venue" - the one sentence the
                     page shows, never a merged string
  photo_note_reason  name_gate   the gallery was dropped before it was read, because the
                                  page's name did not clear the name gate
                     unproved    the gallery was read under the city gate and its identity
                                  was never proved, so it is not used

The two are separate fields on purpose: 31 December's chunk 4b dropped 157 rows at the name
gate and 51 more were read and unproved, and folding them into one sentence would lose the
difference the next pass needs - a name-gate drop can be re-cut with a better name, an
unproved row needs its identity settled first.

It writes nothing else. No frame, no id: a note pass that also moved a frame would be two
changes wearing one commit, and the frame has its own door (apply_city_photos).

It refuses the whole run rather than skipping a row:

  - a row whose link does not match exactly one row in its city file, or whose row there
    carries a different name (the link is the identity; a name legitimately recurs in a city);
  - a row that already carries a frame, because "no picture" on a framed row is a lie;
  - a row whose lane_note does not name one of the two reason classes;
  - a patch whose counts do not add up (rows_read == noted), the same standard apply_hours holds.

Usage:
  tools/apply_photo_notes.py unmatched.json            # dry run, prints the plan
  tools/apply_photo_notes.py unmatched.json --apply
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# The lane's own words, kept verbatim: the page shows the reason field, and a paraphrase
# here would drift from the file the lane cut.
NOTE = 'gallery could not be matched to this venue'
REASONS = (
    ('dropped by the name gate', 'name_gate'),
    ('read under the city gate, identity not proved', 'unproved'),
)


def reason_class(lane_note):
    text = (lane_note or '').strip()
    for prefix, name in REASONS:
        if text.startswith(prefix):
            return name
    return None


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('patch')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args(argv[1:])

    doc = json.load(open(a.patch, encoding='utf-8'))
    rows = doc if isinstance(doc, list) else (doc.get('rows') or [])
    if not rows:
        raise SystemExit('%s: no rows' % os.path.basename(a.patch))

    cache = {}

    def load(city):
        if city not in cache:
            path = os.path.join(REPO, 'data', 'cities', '%s.json' % city)
            if not os.path.exists(path):
                raise SystemExit('REFUSING: no city file for %r' % city)
            doc_, crow, dump, shape = cityfile.load(path)
            cache[city] = [path, doc_, crow, dump, shape]
        return cache[city]

    jobs = []
    for want in rows:
        city = (want.get('city') or '').strip()
        if not city:
            raise SystemExit('REFUSING: a row with no city: %r' % want.get('name'))
        path, doc_, crow, dump, shape = load(city)
        link = (want.get('link') or '').strip()
        name = (want.get('name') or '').strip()
        # 1 Jan: the link is this tool's identity and the name corroborates it. An empty link
        # matched every row that carries no link, and an empty name corroborated nothing, so a
        # row with neither could land on a row it was never about - a check passing on an empty
        # needle. Both are refused by name instead.
        if not link:
            raise SystemExit('REFUSING: %s in %s carries no link, and the link is the identity '
                             'this tool places a row by' % (name or '(no name)', city))
        if not name:
            raise SystemExit('REFUSING: a row in %s carries no name to corroborate the link %s'
                             % (city, link[:60]))
        by_link = [i for i, r in enumerate(crow) if (r.get('link') or '').strip() == link]
        if len(by_link) != 1:
            raise SystemExit('REFUSING: %s in %s matches %d rows by its own link'
                             % (name, city, len(by_link)))
        idx = by_link[0]
        # The link is the identity; the name only has to corroborate it. A name is not unique in
        # a city and does not have to be: 31 December's file holds Pondicherry Kamatchi in both
        # White Town and Villianur, Indian Coffee House in COD Area and Wright Town, and the same
        # for Maharani Zaika and The Highbrooks Cafe. Each has its own link and its own row.
        if (crow[idx].get('name') or '').strip() != name:
            raise SystemExit('REFUSING: the row at that link in %s is %r, not %r'
                             % (city, crow[idx].get('name'), name))
        shared = sum(1 for r in crow if (r.get('name') or '').strip() == name)
        if shared > 1:
            print('  %s: %r is one of %d rows with that name; placed by its link (%s)'
                  % (city, name, shared, crow[idx].get('area') or 'no area'))
        row = crow[idx]
        if row.get('photo_file') or row.get('imgs'):
            raise SystemExit('REFUSING: %s in %s already carries a frame - a note saying it has '
                             'none would be false' % (name, city))
        cls = reason_class(want.get('lane_note'))
        if not cls:
            raise SystemExit('REFUSING: %s in %s has a lane_note naming no reason class: %r'
                             % (name, city, (want.get('lane_note') or '')[:80]))
        jobs.append((city, path, doc_, crow, dump, shape, idx, name, cls))

    print('%-14s %6s %10s %9s' % ('city', 'noted', 'name_gate', 'unproved'))
    by_city = {}
    for city, path, doc_, crow, dump, shape, idx, name, cls in jobs:
        c = by_city.setdefault(city, {'name_gate': 0, 'unproved': 0})
        c[cls] += 1
    for city in sorted(by_city):
        c = by_city[city]
        print('%-14s %6d %10d %9d' % (city, c['name_gate'] + c['unproved'], c['name_gate'],
                                      c['unproved']))
    print('photo_notes: %d row(s) noted, %d name_gate, %d unproved'
          % (len(jobs), sum(1 for j in jobs if j[8] == 'name_gate'),
             sum(1 for j in jobs if j[8] == 'unproved')))

    if not a.apply:
        print('dry run; nothing written')
        return 0

    for city, path, doc_, crow, dump, shape, idx, name, cls in jobs:
        row = crow[idx]
        row['photo_note'] = NOTE
        row['photo_note_reason'] = cls
    for city in sorted(by_city):
        path, doc_, crow, dump, shape = cache[city]
        n = by_city[city]['name_gate'] + by_city[city]['unproved']
        cityfile.write(path, doc_, dump, expected=n, changed=n)
        print('wrote %s (%d row(s))' % (path, n))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
