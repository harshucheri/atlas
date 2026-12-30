#!/usr/bin/env python3
"""Apply a bulk photo patch: rows matched by their Google place id, given a frame.

A bulk frame is a fallback, so the applier refuses more than it accepts:

  - a row the patch's city file does not hold exactly once for that place id;
  - a row that already carries photo_file - a curated frame is never overwritten
    by a bulk one, and the row is counted and left alone;
  - a patch whose name does not normalise to the row's name (a place id that
    resolves to a different venue is a wrong frame, not a rename);
  - a photo_file whose basename is not the slug the row's own name produces;
  - a file that is missing, is not a readable webp, is smaller than 800x500,
    or whose real dimensions disagree with the width/height the patch claims.

Only photo_file, photo_source and photo_bulk are written; every other key on
the row must come out of the run byte-identical.

Usage:
  tools/apply_photo_patch.py patch.json [patch.json ...] [--apply] [--photos DIR]
Exit 2 on a bad argument, 3 when a patch is refused, 0 otherwise.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PHOTOS = '/tmp/atlas-photos'
PLACE_ID = re.compile(r'place_id[=:]([A-Za-z0-9_-]{10,})')
MIN_W, MIN_H = 800, 500
FIELDS = ('photo_file', 'photo_source', 'photo_bulk')


def place_id(link):
    m = PLACE_ID.search(link or '')
    return m.group(1) if m else None


def slug(name):
    return re.sub(r'[^a-z0-9]+', '-', (name or '').lower()).strip('-')


def norm(name):
    return re.sub(r'[^a-z0-9]+', ' ', (name or '').lower()).strip()


def image_size(path):
    """Return (w, h) from the webp header, or None if it is not a readable webp."""
    try:
        from PIL import Image
    except ImportError:
        return None
    try:
        with Image.open(path) as im:
            if im.format != 'WEBP':
                return None
            return im.size
    except Exception:
        return None


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('patch', nargs='+')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--photos', default=PHOTOS)
    a = ap.parse_args(argv[1:])

    per_city = {}
    for f in a.patch:
        d = json.load(open(f, encoding='utf-8'))
        city = (d.get('city') or '').strip()
        rows = d.get('rows') or []
        if not city or not rows:
            print('REFUSING: %s names no city or carries no rows' % f, file=sys.stderr)
            return 3
        per_city.setdefault(city, []).extend((r, f) for r in rows)

    problems, plans = [], {}
    for city, items in sorted(per_city.items()):
        p = os.path.join(REPO, 'data', 'cities', city + '.json')
        if not os.path.exists(p):
            problems.append('%s: no such city file' % city)
            continue
        doc, rows, dump, shape = cityfile.load(p)
        plans[city] = (p, doc, rows, dump, shape, items)
        for want, f in items:
            pid = (want.get('place_id') or '').strip()
            pf = (want.get('photo_file') or '').strip()
            if not pid or not pf:
                problems.append('%s: a patch row names no place_id or no photo_file' % city)
                continue
            hits = [r for r in rows if place_id(r.get('link')) == pid]
            if len(hits) != 1:
                problems.append('%s: place %s matches %d rows, not 1' % (city, pid[:30], len(hits)))
                continue
            row = hits[0]
            if (row.get('photo_file') or '').strip():
                continue                      # already framed: counted, never overwritten
            if norm(want.get('name')) != norm(row.get('name')):
                problems.append('%s: place %s is %r in the tree and %r in the patch'
                                % (city, pid[:30], row.get('name', '')[:40], want.get('name', '')[:40]))
                continue
            base = os.path.basename(pf)
            want_slug = slug(row.get('name'))
            if not re.fullmatch(re.escape(want_slug) + r'(-\d+)?\.webp', base):
                problems.append('%s: photo_file %r is not the slug of %r'
                                % (city, base, row.get('name', '')[:40]))
                continue
            if not pf.startswith('photos/%s/' % city):
                problems.append('%s: photo_file %r is outside photos/%s/' % (city, pf, city))
                continue
            disk = os.path.join(a.photos, city, base)
            size = image_size(disk)
            if not size:
                problems.append('%s: %s is missing or not a readable webp' % (city, base))
                continue
            w, h = size
            if w < MIN_W or h < MIN_H:
                problems.append('%s: %s is %dx%d, under %dx%d' % (city, base, w, h, MIN_W, MIN_H))
                continue
            if want.get('width') and want.get('height') and (want['width'], want['height']) != (w, h):
                problems.append('%s: %s is %dx%d, the patch claims %sx%s'
                                % (city, base, w, h, want.get('width'), want.get('height')))
                continue
    if problems:
        for pr in problems[:25]:
            print('REFUSING: %s' % pr, file=sys.stderr)
        print('REFUSING: %d problem(s); nothing was written' % len(problems), file=sys.stderr)
        return 3

    for city, (p, doc, rows, dump, shape, items) in sorted(plans.items()):
        filled = framed = 0
        for want, f in items:
            pid = want['place_id'].strip()
            row = [r for r in rows if place_id(r.get('link')) == pid][0]
            if (row.get('photo_file') or '').strip():
                framed += 1
                continue
            before = {k: v for k, v in row.items() if k not in FIELDS}
            row['photo_file'] = want['photo_file'].strip()
            row['photo_source'] = (want.get('photo_source') or 'google-maps-place-bulk').strip()
            row['photo_bulk'] = True
            after = {k: v for k, v in row.items() if k not in FIELDS}
            if before != after:
                print('REFUSING: a row outside %s changed; nothing written' % (FIELDS,), file=sys.stderr)
                return 3
            filled += 1
        print('%-16s patch %3d  filled %3d  already framed %3d  rows %d'
              % (city, len(items), filled, framed, len(rows)))
        if a.apply and filled:
            cityfile.write(p, doc, dump, expected=len(rows), changed=len(rows))
    print('dry run; nothing written' if not a.apply else 'written')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
