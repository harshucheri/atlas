"""City bounding boxes for the link-repair coordinate guard.

A landed Google place must fall inside the city it is being written to. Name and
title checks catch a wrong venue in the same street; they do not catch the right
name in another country (a "Millennium Park" in Chicago, a "Get Nail'd" in
Illinois). So every repaired link is checked against the city's own box.

Boxes are derived from the coordinates already stored in that city's rows: the
place URLs carry !3d<lat>!4d<lon>. The box is the min/max of those points, padded
by 5 km, or by 15 km when the city has fewer than eight coordinate-bearing rows,
because a box built from six points is a guess and should say so.

    python3 tools/city_bbox.py build     # rewrite tools/city-bboxes.json
    python3 tools/city_bbox.py check <city> <lat> <lon>
"""
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CITIES = os.path.join(ROOT, 'data', 'cities')
OUT = os.path.join(HERE, 'city-bboxes.json')
NOT_CITY = {'index.json', 'search.json', 'suggest.json', 'geo.json',
            'url-only.json', 'url-only-sources.json'}
COORD = re.compile(r'!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)')
PAD_KM = 5.0
PAD_KM_WEAK = 15.0
WEAK_POINTS = 8


def points_for(path):
    pts = []
    with open(path, encoding='utf-8') as f:
        rows = json.load(f)
    if not isinstance(rows, list):
        return pts
    for r in rows:
        if not isinstance(r, dict):
            continue
        blob = (r.get('link') or '') + ' ' + (r.get('image_source') or '')
        for m in COORD.finditer(blob):
            pts.append((float(m.group(1)), float(m.group(2))))
            break
    return pts


def build():
    boxes = {}
    for path in sorted(glob.glob(os.path.join(CITIES, '*.json'))):
        name = os.path.basename(path)[:-5]
        if os.path.basename(path) in NOT_CITY:
            continue
        pts = points_for(path)
        if not pts:
            continue
        lats = [p[0] for p in pts]
        lons = [p[1] for p in pts]
        weak = len(pts) < WEAK_POINTS
        pad = (PAD_KM_WEAK if weak else PAD_KM) / 111.0
        boxes[name] = {
            'min_lat': round(min(lats) - pad, 5), 'max_lat': round(max(lats) + pad, 5),
            'min_lon': round(min(lons) - pad, 5), 'max_lon': round(max(lons) + pad, 5),
            'points': len(pts), 'weak': weak,
        }
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump({'what': 'Derived city bounding boxes for the link-repair coordinate guard. '
                          'Built from the coordinates already in each city\'s rows; pad 5 km, '
                          'or 15 km where a city has fewer than 8 such rows (weak).',
                   'generated': '2026-12-29', 'cities': boxes}, f, indent=1, sort_keys=True)
    return boxes


def load():
    with open(OUT, encoding='utf-8') as f:
        return json.load(f)['cities']


def inside(city, lat, lon, boxes=None):
    boxes = boxes or load()
    b = boxes.get(city)
    if not b:
        return None  # no box: the caller must refuse or check by hand, never assume
    return b['min_lat'] <= lat <= b['max_lat'] and b['min_lon'] <= lon <= b['max_lon']


if __name__ == '__main__':
    if len(sys.argv) >= 2 and sys.argv[1] == 'build':
        b = build()
        print('boxes', len(b), 'weak', sum(1 for x in b.values() if x['weak']))
    elif len(sys.argv) >= 5 and sys.argv[1] == 'check':
        r = inside(sys.argv[2], float(sys.argv[3]), float(sys.argv[4]))
        print('inside' if r else ('no-box' if r is None else 'outside'))
    else:
        print(__doc__)
