#!/usr/bin/env python3
"""Name a photo file for a place, and never let it come out empty.

A photo file is named after the place, folded to ascii:

    "Cafe Marlette"          -> cafe-marlette.webp
    "Mama'esh Business Bay"  -> mama-esh-business-bay.webp

Some names fold to nothing at all. Arabic, Chinese, Japanese and Korean names
carry no ascii letters, so the fold returns an empty string and the path comes
out as "photos/constantine/.jpg" - a broken frame with no way to tell which
place it belonged to. Constantine's صنوبر لاند did exactly that.

So when the fold is empty the name falls back to the place id, which every
Google Maps link carries:

    صنوبر لاند, place id ChIJ...9xY  -> p-chij-9xy.webp

The id is stable, unique and ascii, so the frame can always be traced back to
its place. A name with no place id falls back to a short hash of its link.

    python3 tools/photo_names.py --check                 # scan the city files
    python3 tools/photo_names.py --check --fix           # rewrite empty slugs
    python3 tools/photo_names.py --city constantine --name "صنوبر لاند" --link URL
"""
import argparse
import hashlib
import json
import os
import re
import sys
import unicodedata

# What a folded name may keep. Everything else becomes a dash.
SLUG_KEEP = re.compile(r'[^a-z0-9]+')
PLACE_ID = re.compile(r'(?:query_)?place_id[:=]([A-Za-z0-9_-]+)|!1s(0x[0-9a-f]+:0x[0-9a-f]+)|!16s%2Fg%2F([A-Za-z0-9_-]+)')


def fold(text):
    """Ascii letters and digits only, words joined by single dashes."""
    s = unicodedata.normalize('NFKD', str(text or ''))
    s = ''.join(c for c in s if not unicodedata.combining(c))
    s = s.encode('ascii', 'ignore').decode()
    return SLUG_KEEP.sub('-', s.lower()).strip('-')


def place_key(link):
    """A short ascii token from the link: the place id, else a hash of the link."""
    m = PLACE_ID.search(str(link or ''))
    if m:
        token = next((g for g in m.groups() if g), '')
        token = re.sub(r'[^A-Za-z0-9]', '', token).lower()
        if token:
            return token[:24]
    if link:
        return hashlib.sha1(str(link).encode('utf-8')).hexdigest()[:12]
    return ''


def photo_file_for(city, name, link, ext='webp'):
    """The photo path for a place, never with an empty slug."""
    city_slug = fold(city) or 'city'
    slug = fold(name)
    if not slug:
        key = place_key(link)
        slug = 'p-' + key if key else 'p-' + hashlib.sha1(str(name).encode('utf-8')).hexdigest()[:12]
    return 'photos/%s/%s.%s' % (city_slug, slug, ext)


EMPTY_SLUG = re.compile(r'^photos/[^/]+/\.(?:jpe?g|png|webp|avif)$', re.I)


def empty_slug_rows(cities_dir):
    """Every row whose photo_file names a file with no slug at all."""
    out = []
    for name in sorted(os.listdir(cities_dir)):
        if not name.endswith('.json'):
            continue
        path = os.path.join(cities_dir, name)
        try:
            rows = json.load(open(path))
        except Exception:
            continue
        if not isinstance(rows, list):
            continue
        city = name[:-5]
        for i, r in enumerate(rows):
            if not isinstance(r, dict):
                continue
            pf = str(r.get('photo_file') or '')
            if pf and EMPTY_SLUG.match(pf):
                out.append((city, i, r.get('name') or '', pf, path))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cities', default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'cities'))
    ap.add_argument('--check', action='store_true', help='report rows whose photo_file has an empty slug')
    ap.add_argument('--fix', action='store_true', help='rewrite those rows to the place-id fallback')
    ap.add_argument('--city')
    ap.add_argument('--name')
    ap.add_argument('--link')
    args = ap.parse_args()

    if args.name is not None:
        print(photo_file_for(args.city or '', args.name, args.link or ''))
        return 0

    bad = empty_slug_rows(args.cities)
    print('%d row(s) with an empty photo slug' % len(bad))
    for city, i, name, pf, path in bad:
        print('  %s row %d %r -> %s' % (city, i, name, pf))

    if args.fix and bad:
        by_file = {}
        for city, i, name, pf, path in bad:
            by_file.setdefault(path, []).append(i)
        fixed = 0
        for path, idxs in by_file.items():
            rows = json.load(open(path))
            city = os.path.basename(path)[:-5]
            for i in idxs:
                r = rows[i]
                ext = (r.get('photo_file') or '').rsplit('.', 1)[-1] or 'webp'
                new = photo_file_for(city, r.get('name'), r.get('link'), ext)
                print('  fix %s row %d -> %s' % (city, i, new))
                r['photo_file'] = new
                fixed += 1
            json.dump(rows, open(path, 'w'), ensure_ascii=False, separators=(',', ':'))
        print('fixed %d row(s)' % fixed)
    return 0


if __name__ == '__main__':
    sys.exit(main())
