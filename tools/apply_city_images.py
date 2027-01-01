#!/usr/bin/env python3
"""Attach a lane's image patch to rows that carry no picture yet.

A District batch lands the venue and its review count but no photograph, and the lane
sends the pictures separately, keyed on the District link the row already holds. This
applier is the narrow door for that shape, and it refuses more than it accepts:

  - a patch whose city has no file, or whose tab names no rows;
  - a link that matches no row, or more than one row;
  - a row that already carries a picture in any field (photo_file, photo, img, image,
    imgs, photos, images) - one frame path per row, never two;
  - a URL that is not http(s), that appears twice inside the patch, or that already
    sits on a different row anywhere in the tree, because an image URL used by two
    rows is a photograph of one venue;
  - a run whose changed count does not match the patch, checked before the write.

Usage:
  tools/apply_city_images.py patch.json [--apply]
Exit 2 on a bad argument or unreadable patch, 3 when a row is refused, 0 otherwise.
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
STR_FIELDS = ('photo_file', 'photo', 'img', 'image', 'photo_url', 'thumb', 'thumbnail')
LIST_FIELDS = ('imgs', 'photos', 'images', 'photo_urls')


def urls_of(row):
    out = []
    for k in STR_FIELDS:
        v = row.get(k)
        if isinstance(v, str) and v.strip():
            out.append(v)
    for k in LIST_FIELDS:
        v = row.get(k)
        if isinstance(v, list):
            out += [x for x in v if isinstance(x, str) and x.strip()]
    return out


def tree_urls():
    """url -> set of (city, row index) across every city file."""
    seen = {}
    for path in glob.glob(os.path.join(CITIES, '*.json')):
        slug = os.path.basename(path)[:-5]
        try:
            doc = json.load(open(path, encoding='utf-8'))
        except Exception:
            continue
        rows = doc.get('rows') if isinstance(doc, dict) else doc
        if not isinstance(rows, list):
            continue
        for i, r in enumerate(rows):
            if not isinstance(r, dict):
                continue
            for u in urls_of(r):
                if u.startswith('http'):
                    seen.setdefault(u, set()).add((slug, i))
    return seen


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('patch')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args(argv[1:])

    d = json.load(open(a.patch, encoding='utf-8'))
    city = d.get('city')
    patch = d.get('patch') or []
    if not city or not isinstance(patch, list) or not patch:
        print('REFUSING: patch carries no city or no rows', file=sys.stderr)
        return 2
    stem = cityfile.resolve_city(city)
    path = os.path.join(CITIES, (stem or city) + '.json')
    if not stem or not os.path.exists(path):
        print('REFUSING: no city file for %s' % city, file=sys.stderr)
        return 2
    doc, rows, dump, shape = cityfile.load(path)
    print('shape %s rows %d patch %d' % (shape, len(rows), len(patch)))

    by = {}
    for i, r in enumerate(rows):
        # 1 Jan: only a row that states a link is indexed by one. Indexing the rows that carry
        # none under the same key let a patch row with an empty link match a row it was never
        # about - a check that passes because its needle is empty.
        if (r.get('link') or '').strip():
            by.setdefault(r.get('link'), []).append(i)

    shared = tree_urls()
    in_patch = {}
    for p in patch:
        for u in p.get('imgs') or []:
            in_patch.setdefault(u, []).append(p.get('link'))

    changed = already = unmatched = 0
    for p in patch:
        link = (p.get('link') or '').strip()
        if not link:
            print('REFUSING: a patch row carries no link, so nothing identifies the row it means: %r'
                  % (p.get('name') or p.get('imgs') or '?'), file=sys.stderr)
            return 3
        imgs = [u for u in (p.get('imgs') or []) if isinstance(u, str) and u.strip()]
        if not imgs:
            print('REFUSING: row carries no image: %s' % link, file=sys.stderr)
            return 3
        bad = [u for u in imgs if not u.startswith('http')]
        if bad:
            print('REFUSING: not an http url on %s: %s' % (link, bad[0]), file=sys.stderr)
            return 3
        dup = [u for u in imgs if len(in_patch[u]) > 1]
        if dup:
            print('REFUSING: url claimed twice in this patch: %s' % dup[0][:90], file=sys.stderr)
            return 3
        idxs = by.get(link, [])
        if len(idxs) != 1:
            print('REFUSING: link matches %d rows: %s' % (len(idxs), link), file=sys.stderr)
            unmatched += 1
            continue
        r = rows[idxs[0]]
        if r.get('kind') and d.get('tab') and r.get('kind') != d['tab']:
            print('REFUSING: %s is a %s row, patch is for %s'
                  % (r.get('name'), r.get('kind'), d['tab']), file=sys.stderr)
            return 3
        if urls_of(r):
            print('REFUSING: row already framed: %s' % r.get('name'), file=sys.stderr)
            already += 1
            continue
        elsewhere = [(u, sorted(v)) for u, v in ((u, shared.get(u, set())) for u in imgs) if v]
        if elsewhere:
            print('REFUSING: url already on %s: %s'
                  % (elsewhere[0][1], elsewhere[0][0][:90]), file=sys.stderr)
            return 3
        r['imgs'] = imgs
        r['photo_source'] = p.get('photo_source', 'district gallery')
        changed += 1

    rc = patch_counts.reconcile('images:' + city, len(patch), changed, already, unmatched,
                                applying=a.apply)
    if rc:
        return rc
    if a.apply and changed:
        cityfile.write(path, doc, dump, expected=changed, changed=changed)
        print('written')
    elif a.apply:
        print('nothing to write')
    else:
        print('dry run; nothing written')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
