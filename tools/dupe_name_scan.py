#!/usr/bin/env python3
"""Rows that look like one venue under two names, or that share a link outright.

The place-id scan found 8 groups in 3 cities, and it cannot see the pairs that matter next: two rows
for one tower with two different place ids are invisible to a key that groups on the id. So this scan
uses three different keys, all inside one city, and reports the size of each class without touching a
row:

  link      the two rows carry the identical link string
  name      the names are equal once folded and a leading article is dropped
  contains  one name's words appear as a whole-word run inside the other's
  near      edit-distance ratio above 0.9 on the folded names (blocked on the first word)

The classes overlap heavily and a chain of branches looks like a chain of duplicates, which is why
this reports counts and names offenders rather than proposing merges. 'near' is blocked on the first
word, so its count is a floor, not a ceiling.

Usage: python3 tools/dupe_name_scan.py [--json out.json] [--examples N]
"""
import argparse, collections, glob, json, math, os, re, sys, unicodedata
from difflib import SequenceMatcher

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'tools'))
from dupe_place_id_scan import ids_of

SKIP = ('index.json', 'search.json', 'suggest.json', 'geo.json', 'url-only.json',
        'url-only-sources.json')
ARTICLES = {'the', 'a', 'an', 'le', 'la', 'les', 'el', 'los', 'las', 'der', 'die', 'das',
            'il', 'lo', 'l', 'de', 'du', 'den'}


def fold(name):
    t = unicodedata.normalize('NFKD', name or '')
    t = ''.join(c for c in t if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]+', ' ', t.lower()).strip()


def words(name):
    w = fold(name).split()
    while w and w[0] in ARTICLES:
        w = w[1:]
    return w


def metres(a, b):
    """Rough distance between two rows' own coordinates, or None if either has none.

    A name that contains another is usually a branch of a chain, not a duplicate. Two rows for one
    venue sit at the same door, so distance is the discriminator that separates the two classes
    without opening a page."""
    try:
        la1, lo1, la2, lo2 = float(a['lat']), float(a['lng']), float(b['lat']), float(b['lng'])
    except (KeyError, TypeError, ValueError):
        return None
    p1, p2 = math.radians(la1), math.radians(la2)
    dp, dl = p2 - p1, math.radians(lo2 - lo1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371000 * math.asin(min(1, math.sqrt(h)))


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--json')
    ap.add_argument('--examples', type=int, default=5)
    a = ap.parse_args(argv[1:])
    by_key = collections.Counter()
    city_dist = collections.defaultdict(collections.Counter)
    city_samearea = collections.Counter()
    close_pairs = []
    mid_pairs = []
    city_pairs = collections.Counter()
    city_by_key = collections.defaultdict(collections.Counter)
    examples = collections.defaultdict(list)
    shared_id = 0
    multi = 0
    pairs_total = 0
    rows_total = 0
    for path in sorted(glob.glob(os.path.join(REPO, 'data', 'cities', '*.json'))):
        base = os.path.basename(path)
        if base in SKIP:
            continue
        try:
            doc = json.load(open(path, encoding='utf-8'))
        except (OSError, ValueError):
            continue
        rows = doc.get('rows') if isinstance(doc, dict) else doc
        if not isinstance(rows, list):
            continue
        city = base[:-5]
        items = []
        for i, r in enumerate(rows):
            if not isinstance(r, dict):
                continue
            rows_total += 1
            items.append((i, r.get('name') or '', words(r.get('name')), r.get('link') or '',
                          ids_of(r), r, r.get('area_clean') or r.get('area') or ''))
        pairs = {}

        def add(i, j, key):
            if i == j:
                return
            k = (min(i, j), max(i, j))
            pairs.setdefault(k, set()).add(key)

        # link: the identical string
        byl = collections.defaultdict(list)
        for i, name, w, link, ids, row, area in items:
            if link.strip():
                byl[link.strip()].append(i)
        for link, idxs in byl.items():
            for x in range(len(idxs)):
                for y in range(x + 1, len(idxs)):
                    add(idxs[x], idxs[y], 'link')
        # name: equal after folding and article drop
        byn = collections.defaultdict(list)
        for i, name, w, link, ids, row, area in items:
            if w:
                byn[' '.join(w)].append(i)
        for key, idxs in byn.items():
            for x in range(len(idxs)):
                for y in range(x + 1, len(idxs)):
                    add(idxs[x], idxs[y], 'name')
        # contains: a shorter name's words appear as a run inside a longer one
        index = {(' '.join(w)): i for i, name, w, link, ids, row, area in items if len(w) >= 2}
        for i, name, w, link, ids, row, area in items:
            if len(w) < 3:
                continue
            for start in range(len(w)):
                for end in range(start + 2, len(w) + 1):
                    other = index.get(' '.join(w[start:end]))
                    if other is not None and other != i:
                        add(i, other, 'contains')
        # near: edit distance ratio, blocked on the first word
        block = collections.defaultdict(list)
        for i, name, w, link, ids, row, area in items:
            if w:
                block[w[0]].append((i, ' '.join(w)))
        for key, group in block.items():
            if len(group) < 2 or len(group) > 60:
                continue
            for x in range(len(group)):
                for y in range(x + 1, len(group)):
                    i, s1 = group[x]
                    j, s2 = group[y]
                    if s1 == s2:
                        continue
                    if SequenceMatcher(None, s1, s2).ratio() > 0.9:
                        add(i, j, 'near')
        for (i, j), keys in pairs.items():
            pairs_total += 1
            d = metres(items[i][5], items[j][5])
            if d is not None:
                dist_bucket = '<=150m' if d <= 150 else '<=500m' if d <= 500 else '>500m'
                city_dist[city][dist_bucket] += 1
                if d <= 150:
                    close_pairs.append({'city': city, 'a': items[i][1], 'b': items[j][1],
                                        'keys': sorted(keys), 'metres': round(d)})
                elif d <= 500:
                    mid_pairs.append({'city': city, 'a': items[i][1], 'b': items[j][1],
                                      'a_kind': items[i][5].get('kind') or '',
                                      'b_kind': items[j][5].get('kind') or '',
                                      'a_address': items[i][5].get('address') or items[i][6] or '',
                                      'b_address': items[j][5].get('address') or items[j][6] or '',
                                      'keys': sorted(keys), 'metres': round(d)})
            if (items[i][6] or '') and items[i][6] == items[j][6]:
                city_samearea[city] += 1
            if len(keys) > 1:
                multi += 1
            if items[i][4] & items[j][4]:
                shared_id += 1
            for k in keys:
                by_key[k] += 1
                city_by_key[city][k] += 1
            city_pairs[city] += 1
            if len(examples[city]) < a.examples:
                examples[city].append({'a': items[i][1], 'b': items[j][1], 'keys': sorted(keys),
                                       'same_place_id': bool(items[i][4] & items[j][4])})
    out = {'what': 'pairs of rows inside one city that may be one venue, by three keys, read off '
                   'data/cities/*.json; nothing merged',
           'rows': rows_total, 'pairs': pairs_total,
           'pairs_firing_more_than_one_key': multi,
           'pairs_that_already_share_a_place_id': shared_id,
           'by_key': dict(by_key),
           'pairs_with_coordinates_by_distance': {c: dict(v) for c, v in city_dist.items()},
           'pairs_within_150m': len(close_pairs),
           'close_pairs': close_pairs[:200],
           'pairs_150_to_500m': len(mid_pairs),
           'mid_pairs': mid_pairs[:200],
           'pairs_with_the_same_area_label': sum(city_samearea.values()),
           'cities_with_pairs': len(city_pairs),
           'top_cities': city_pairs.most_common(25),
           'by_city_key': {c: dict(v) for c, v in city_by_key.items()},
           'examples': examples}
    if a.json:
        json.dump(out, open(a.json, 'w'), ensure_ascii=False, indent=1)
    print('rows %d | pairs %d | cities with a pair %d | firing more than one key %d | already sharing a place id %d'
          % (rows_total, pairs_total, len(city_pairs), multi, shared_id))
    print('by key:', dict(by_key))
    within150 = sum(v.get('<=150m', 0) for v in city_dist.values())
    within500 = sum(v.get('<=500m', 0) for v in city_dist.values())
    print('with coordinates: within 150 m %d | 150-500 m %d | pairs with the same area label %d'
          % (within150, within500, sum(city_samearea.values())))
    for c, n in sorted(collections.Counter(p['city'] for p in close_pairs).items(), key=lambda kv: -kv[1])[:12]:
        print('  close: %-24s %d pair(s) inside 150 m' % (c, n))
    print('top cities:')
    for c, n in city_pairs.most_common(15):
        print('  %-26s %4d pairs %s' % (c, n, dict(city_by_key[c])))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
