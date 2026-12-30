#!/usr/bin/env python3
"""Attach a District identity to a row that already exists under another source.

The District lane writes district_slug, district_link and district_name on every row it
sends. For a venue the atlas already holds from another source it sends those three as
an attach patch against the existing row rather than as a new row, because a venue has
identities, not rows: a second row would split one restaurant's identity across two
counts, which is what the Indore duplicate on 30 December was.

The applier is narrow on purpose:

  - the anchor is the place id from the row's own `place_id` or its link; a row with
    neither is matched by city and name, folded for case, accents and punctuation;
  - a name match that hits more than one row is refused rather than picked between;
  - a row that already carries a different district_slug is refused - an identity is
    never overwritten here;
  - only district_slug, district_link and district_name are written, and the row's own
    name is left exactly as it is: District prints punctuation other sources do not,
    and that difference is information rather than drift;
  - a row already carrying the same slug is counted as already and passes, so a
    re-applied attach is a no-op rather than an error.

Usage:
  tools/apply_district_attach.py patch.json [patch.json ...] [--apply]
Exit 3 when a row cannot be placed as the patch describes it.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile
import patch_counts

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIELDS = ('district_slug', 'district_link', 'district_name')
PID = re.compile(r'(?:place_id[=:]|!19s)([A-Za-z0-9_-]{10,})')


def place_id(s):
    m = PID.search(s or '')
    return m.group(1) if m else None


def fold(s):
    s = (s or '').lower()
    return re.sub(r'[^a-z0-9]+', '', s)


def city_path(slug):
    return os.path.join(REPO, 'data', 'cities', slug.replace(' ', '-').lower() + '.json')


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('patch', nargs='+')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args(argv[1:])

    per_city = {}
    for f in a.patch:
        d = json.load(open(f, encoding='utf-8'))
        rows = d.get('rows') if isinstance(d, dict) else d
        for want in rows or []:
            city = (want.get('city') or '').strip()
            if not city:
                print('REFUSING: a patch row names no city', file=sys.stderr)
                return 2
            per_city.setdefault(city, []).append(want)

    changed = already = 0
    problems = []
    for city, items in sorted(per_city.items()):
        path = city_path(city)
        if not os.path.exists(path):
            problems.append('%s: no city file' % city)
            continue
        doc, rows, dump, shape = cityfile.load(path)
        n = 0
        for want in items:
            slug = (want.get('district_slug') or '').strip()
            link = (want.get('district_link') or want.get('link') or '').strip()
            name = (want.get('district_name') or want.get('name') or '').strip()
            if not slug or not link:
                problems.append('%s: %r carries no district_slug or district_link' % (city, name[:40]))
                continue
            pid = (want.get('place_id') or '').strip() or place_id(want.get('link'))
            hits = [r for r in rows if isinstance(r, dict) and pid and place_id(r.get('link')) == pid]
            if not hits:
                hits = [r for r in rows if isinstance(r, dict)
                        and fold(r.get('name')) and fold(r.get('name')) in (fold(name), fold(want.get('name')))]
            if len(hits) != 1:
                problems.append('%s: %r matched %d rows' % (city, name[:40], len(hits)))
                continue
            row = hits[0]
            have = (row.get('district_slug') or '').strip()
            if have and have != slug:
                problems.append('%s: %r already carries the District slug %s' % (city, row.get('name', '')[:40], have))
                continue
            if have == slug:
                already += 1
                continue
            row['district_slug'] = slug
            row['district_link'] = link
            if name:
                row['district_name'] = name
            n += 1
        if n:
            changed += n
            if a.apply:
                cityfile.write(path, doc, dump, expected=len(rows), changed=len(rows))
        print('%-16s attached %d of %d' % (city, n, len(items)))
    for p in problems[:15]:
        print('  ' + p)
    rc = patch_counts.reconcile('district-attach', changed + already + len(problems),
                                changed, already, len(problems), applying=a.apply)
    print('dry run; nothing written' if not a.apply else ('written' if not rc else 'nothing written'))
    return rc


if __name__ == '__main__':
    sys.exit(main(sys.argv))
