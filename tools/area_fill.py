#!/usr/bin/env python3
"""Give every row a real area instead of the "Other" bucket.

Three sources, strongest first, and nothing is ever overwritten:

  1. The row's own description: "Outdoor camp in Najafgarh with ..." names the
     locality. Accepted when it matches an area already used in that city, or
     when it reads like a locality (capitalised, at most four words, no street
     furniture such as Rd / near / Mall / Floor).
  2. The coordinates in the row's own maps link (!3d..!4d.. or /@lat,lon),
     matched to the nearest clean area centroid in the same city within 2.5 km.
  3. Otherwise the row keeps no area. It is not guessed from the venue name.

A "clean" area label is one already used in the city that has no comma, no more
than four words, and none of near / rd / road / mall / floor / block, so a
street description cannot become an area.

Usage: python3 tools/area_fill.py --cities data/cities [--apply]
"""
import argparse
import json
import math
import os
import re
import sys

COORD = re.compile(r'!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)')
AT = re.compile(r'/@(-?\d+\.\d+),(-?\d+\.\d+)')
IN_PHRASE = re.compile(r'\bin\s+([A-Z][\w\'’&.\- ]{2,38})')
BAD = re.compile(r'\b(near|rd|road|marg|mall|floor|block|opposite|behind|complex|market|plaza)\b', re.I)


def area_of(r):
    return str(r.get('area') or r.get('area_group') or '').strip()


def coords_of(r):
    for k in ('lat', 'latitude'):
        for k2 in ('lon', 'lng', 'longitude'):
            if isinstance(r.get(k), (int, float)) and isinstance(r.get(k2), (int, float)):
                return (float(r[k]), float(r[k2]))
    u = str(r.get('link') or '')
    m = COORD.search(u) or AT.search(u)
    if m:
        return (float(m.group(1)), float(m.group(2)))
    return None


def clean_label(a):
    if not a:
        return False
    if ',' in a:
        return False
    if len(a.split()) > 4:
        return False
    if BAD.search(a):
        return False
    return a[:1].isupper()


def hav(a, b):
    la1, lo1 = map(math.radians, a)
    la2, lo2 = map(math.radians, b)
    return 6371 * 2 * math.asin(math.sqrt(math.sin((la2 - la1) / 2) ** 2 +
                                          math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2))


CODE = re.compile(r'^[A-Z0-9]{3,8}$')


def plausible(cand, row):
    """A locality, not a city name, not a description fragment, not a code."""
    if not cand or len(cand) < 4:
        return False
    if not cand[:1].isupper():
        return False
    words = cand.split()
    if len(words) > 4:
        return False
    for w in words:
        # a lowercase word means a sentence fragment ("Rohini with lawns")
        if w[:1].islower() and w.lower() not in ('of', 'and', 'the'):
            return False
    if CODE.match(cand) and any(ch.isdigit() for ch in cand) and any(ch.isalpha() for ch in cand):
        return False
    for k in ('city', 'state', 'country'):
        v = str(row.get(k) or '').strip().lower()
        if v and cand.strip().lower() == v:
            return False
    return True


def fill_city(rows):
    known = {}
    for r in rows:
        a = area_of(r)
        if a:
            known.setdefault(a.lower(), a)
    centroids = {}
    for r in rows:
        a = area_of(r)
        c = coords_of(r)
        if a and c and clean_label(a):
            centroids.setdefault(a, []).append(c)
    cent = {a: (sum(x for x, _ in v) / len(v), sum(y for _, y in v) / len(v))
            for a, v in centroids.items()}

    filled_desc = filled_geo = 0
    for r in rows:
        if area_of(r):
            continue
        d = str(r.get('description') or '')
        got = None
        m = IN_PHRASE.search(d)
        if m:
            cand = m.group(1).strip().rstrip('.,;:')
            if cand.lower() in known:
                got = known[cand.lower()]
            elif clean_label(cand) and plausible(cand, r):
                got = cand
        if got:
            r['area'] = got
            filled_desc += 1
            continue
        c = coords_of(r)
        if c and cent:
            best = min(cent.items(), key=lambda kv: hav(c, kv[1]))
            if hav(c, best[1]) <= 2.5:
                r['area'] = best[0]
                filled_geo += 1
    return filled_desc, filled_geo


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--cities', required=True)
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()

    before = after = 0
    d_tot = g_tot = 0
    touched = 0
    for name in sorted(os.listdir(a.cities)):
        if not name.endswith('.json'):
            continue
        p = os.path.join(a.cities, name)
        try:
            rows = json.load(open(p))
        except Exception:
            continue
        if not isinstance(rows, list):
            continue
        rows = [r for r in rows if isinstance(r, dict)]
        if not rows:
            continue
        before += sum(1 for r in rows if not area_of(r))
        fd, fg = fill_city(rows)
        d_tot += fd
        g_tot += fg
        left = sum(1 for r in rows if not area_of(r))
        after += left
        if fd or fg:
            touched += 1
            if a.apply:
                open(p, 'w').write(json.dumps(rows, ensure_ascii=False, indent=1) + '\n')
    print(json.dumps({'rows_without_area_before': before, 'rows_without_area_after': after,
                      'filled_from_description': d_tot, 'filled_from_coordinates': g_tot,
                      'cities_touched': touched, 'applied': bool(a.apply)}, indent=1))
