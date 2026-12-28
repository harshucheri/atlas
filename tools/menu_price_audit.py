#!/usr/bin/env python3
"""How many menu dishes still carry a fused price?

A leading digit from the printed page is glued onto some District prices: 140
becomes 2140, 419 becomes 2419, 279 becomes 2279. The patches blank or re-price
the ones the lane found; this counts what is left, so a menu round can be judged
by whether the class shrinks rather than by how many dishes it touched.

Two numbers, because neither alone is honest:

  raw      Food-section dishes priced 1000 or more. Fast, and it over-counts:
           a fine-dining platter can honestly cost 1400.
  fused    Food-section dishes priced 1000 or more in a venue whose median Food
           price is under 1000, and whose price minus its leading digit lands
           inside that venue's own price range. That is the shape a glued digit
           leaves, and it cannot be produced by an expensive menu.

Bar and Beverages sections are excluded: a 4-digit bottle price is legitimate.

Usage: python3 tools/menu_price_audit.py [--city slug ...] [--top N]
"""
import glob, json, os, statistics, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = {'geo.json', 'search.json', 'suggest.json', 'url-only-sources.json',
        'url-only.json', 'index.json'}


def food_prices(row):
    return [x['price'] for x in (row.get('menu') or [])
            if x.get('sec') == 'Food' and isinstance(x.get('price'), int)]


def fused_prices(row):
    """Prices that look like a printed price with a leading digit glued on."""
    prices = food_prices(row)
    if len(prices) < 4:
        return []
    median = statistics.median(prices)
    if median >= 1000:
        return []          # an expensive venue, not a parse fault
    out = []
    for p in prices:
        if p < 1000:
            continue
        tail = p % 1000
        if 50 <= tail <= 999 and min(prices) <= tail <= max(prices):
            out.append(p)
    return out


def main(argv):
    cities = None
    top = 10
    if '--city' in argv:
        cities = set(argv[argv.index('--city') + 1:])
    if '--top' in argv:
        top = int(argv[argv.index('--top') + 1])
    raw = fused = 0
    raw_venues = fused_venues = 0
    per_city = {}
    for f in sorted(glob.glob(os.path.join(ROOT, 'data', 'cities', '*.json'))):
        slug = os.path.basename(f)[:-5]
        if slug in SKIP or (cities and slug not in cities):
            continue
        rows = json.load(open(f, encoding='utf-8'))
        if not isinstance(rows, list):
            continue
        c_raw = c_fused = 0
        for r in rows:
            if not isinstance(r, dict):
                continue
            prices = food_prices(r)
            hi = [p for p in prices if p >= 1000]
            fp = fused_prices(r)
            if hi:
                raw_venues += 1
            if fp:
                fused_venues += 1
            c_raw += len(hi)
            c_fused += len(fp)
        raw += c_raw
        fused += c_fused
        if c_raw:
            per_city[slug] = (c_raw, c_fused)
    print(f'raw    {raw:6d} Food dishes at 1000 or more, in {raw_venues} venues')
    print(f'fused  {fused:6d} matching the glued-digit signature, in {fused_venues} venues')
    print()
    for slug, (a, b) in sorted(per_city.items(), key=lambda kv: -kv[1][1])[:top]:
        print(f'  {slug:22s} raw {a:5d}  fused {b:5d}')


if __name__ == '__main__':
    main(sys.argv[1:])
