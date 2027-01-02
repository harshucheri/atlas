#!/usr/bin/env python3
"""Create a city file for a city the tree does not have yet.

Every other applier appends to a file that exists. This one makes the file, so it is the
one that can produce a second identity for a venue the tree already holds, and it refuses
more than it accepts:

  - a city file that already exists - appending is apply_city_rows' job, not this one;
  - a row whose link already sits anywhere in the tree (the same District venue filed in
    another city file), or whose folded name and folded area already sit in another city
    file that mentions this city - a chain branch in its own city is not a duplicate;
  - a row with no name, no kind or no link;
  - rows that disagree about the city name or the state;
  - a patch whose rows do not all land, checked before the write.

The new file is written in the layout of a sibling city file, so it reproduces under
cityfile like every other file. The index entry (city name, slug, state) is derived by
build_index.py from the file itself, so the slug the District links use is the file stem.

Usage:
  tools/create_city.py <slug> batch.json [batch.json ...] [--shape-from FILE] [--apply]
Exit 2 on a bad argument, 3 when a row is refused, 0 otherwise.
"""
import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile
import patch_counts

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CITIES = os.path.join(REPO, 'data', 'cities')


def tree_index():
    """(links, (folded name, folded area) -> [(city, name)]) across every city file."""
    links, named = set(), {}
    for path in glob.glob(os.path.join(CITIES, '*.json')):
        slug = os.path.basename(path)[:-5]
        if slug in ('index', 'search', 'suggest', 'geo'):
            continue
        try:
            doc = json.load(open(path, encoding='utf-8'))
        except Exception:
            continue
        rows = doc.get('rows') if isinstance(doc, dict) else doc
        if not isinstance(rows, list):
            continue
        for r in rows:
            if not isinstance(r, dict):
                continue
            link = (r.get('link') or '').strip()
            if link:
                links.add(link)
            key = (cityfile.fold_name(r.get('name')), cityfile.fold_name(r.get('area')))
            if key[0]:
                named.setdefault(key, []).append((slug, r.get('name')))
    return links, named


def place_key(row):
    """The identity a batch row is deduplicated on: its folded name and its folded area.

    2 January: this compared the folded name alone while the refusal it raised said "under the
    same area". Moradabad's batch held two rows named KFC - two outlets on two different
    streets, confirmed on their own pages - and the name-only test called them one duplicate.
    The tree already carries 119 files with a repeated name, so the rule is name and area
    together; the test beside this applier pins the pair that found it.
    """
    return (cityfile.fold_name((row.get('name') or '').strip()),
            cityfile.fold_name(row.get('area')))


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('slug')
    ap.add_argument('batches', nargs='+')
    ap.add_argument('--shape-from', default='')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args(argv[1:])

    path = os.path.join(CITIES, a.slug + '.json')
    if os.path.exists(path):
        print('REFUSING: %s already exists - appending is apply_city_rows\' job' % a.slug,
              file=sys.stderr)
        return 3

    incoming = []
    for f in a.batches:
        data = json.load(open(f, encoding='utf-8'))
        if not isinstance(data, list):
            print('REFUSING: %s is not a list of rows' % os.path.basename(f), file=sys.stderr)
            return 3
        incoming += data

    links, named = tree_index()
    problems, seen_links, seen_names = [], set(), {}
    cities, states = set(), set()
    for r in incoming:
        name = (r.get('name') or '').strip()
        link = (r.get('link') or '').strip()
        if not name or not r.get('kind'):
            problems.append('a row has no name or no kind')
            continue
        if not link:
            problems.append('%r has no link' % name[:40])
            continue
        if link in links:
            problems.append('%r: the link is already in the tree' % name[:40])
            continue
        if link in seen_links:
            problems.append('%r appears twice in the batches' % name[:40])
            continue
        key = place_key(r)
        if key in seen_names:
            problems.append('%r appears twice in the batches under the same area' % name[:40])
            continue
        # A same-name row in another city file is a duplicate only when that file is this
        # city's own file under another spelling; a chain branch elsewhere is not.
        for slug, other in named.get(key, []):
            if cityfile.resolve_city(r.get('city')) == slug:
                problems.append('%r already sits in %s.json' % (name[:40], slug))
                break
        seen_links.add(link)
        seen_names[key] = name
        cities.add((r.get('city') or '').strip())
        states.add((r.get('state') or '').strip())

    if len(cities) != 1:
        problems.append('rows name %d different cities: %s' % (len(cities), sorted(cities)))
    if len(states) != 1:
        problems.append('rows name %d different states: %s' % (len(states), sorted(states)))

    if problems:
        for p in problems[:20]:
            print('REFUSING: %s' % p, file=sys.stderr)
        print('REFUSING: %d problem(s); nothing was written' % len(problems), file=sys.stderr)
        return 3

    shape_from = a.shape_from
    if not shape_from:
        shape_from = os.path.join(CITIES, 'haridwar.json')
    _, _, dumper, shape = cityfile.load(shape_from)
    print('new city %s: %d rows, city %r, state %r, layout %s (from %s)'
          % (a.slug, len(incoming), sorted(cities)[0], sorted(states)[0], shape,
             os.path.basename(shape_from)))
    framed = sum(1 for r in incoming if r.get('imgs') or r.get('photo_file') or r.get('photo'))
    print('framed %d of %d' % (framed, len(incoming)))

    rc = patch_counts.reconcile('create:' + a.slug, len(incoming), len(incoming), 0, 0,
                                applying=a.apply)
    if rc:
        return rc
    if a.apply:
        text = dumper(incoming)
        if dumper(json.loads(text)) != text:
            print('REFUSING: the new file does not round trip', file=sys.stderr)
            return 3
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(text)
        print('wrote %s (%d rows)' % (path, len(incoming)))
    else:
        print('dry run; nothing written')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
