#!/usr/bin/env python3
"""The two photo counts, computed one way over the whole set, every time.

    python3 tools/count_photos.py

photo_file rows  - a row whose photo_file names a frame in the photos repo.
any-frame rows   - a row that can draw a frame by any route: photo_file, photo,
                   photos, imgs or image.
The programme figure is the photo_file one; the two are always reported as a
labelled pair. Counting this way (one pass over data/cities/*.json) is the only
formula, so a move in the numbers is a move in the data, never in the method.
"""
import glob, json

SKIP = ('index.json', 'search.json', 'suggest.json')


def counts():
    photo_file = any_frame = 0
    for fp in glob.glob('data/cities/*.json'):
        if fp.endswith(SKIP):
            continue
        d = json.load(open(fp, encoding='utf-8'))
        rows = d['rows'] if isinstance(d, dict) else d
        if not isinstance(rows, list):
            continue
        for r in rows:
            if not isinstance(r, dict):
                continue
            if str(r.get('photo_file') or '').strip():
                photo_file += 1
            if (str(r.get('photo_file') or '').strip() or r.get('imgs')
                    or r.get('img') or r.get('photo') or r.get('image')
                    or r.get('photos')):
                any_frame += 1
    return photo_file, any_frame


if __name__ == '__main__':
    pf, anyf = counts()
    print(f'photo_file rows {pf:,}  any-frame rows {anyf:,}')
