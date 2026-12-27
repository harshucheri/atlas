#!/usr/bin/env python3
"""Build the Atlas search index from data/cities/*.json.

    python3 build_index.py

Writes data/cities/idx/: q/<key>.json, places/<slug>.json, areas/<letter>.json,
cats.json, manifest.json, and bumps the `generated` stamp in data/cities/index.json
so every client refetches the new shards. Excluded from the walk: index.json,
search.json (the retired flat index) and suggest.json.

Shard row is [name, area, id, kind, rating, reviews, category] and id is the row's
position in its city file, which is what the place page opens with. The category is
the row's own category, never a classifier index.
"""
import json, os, re, time, glob, collections

ROOT = os.path.dirname(os.path.abspath(__file__))
CITY_DIR = os.path.join(ROOT, 'data', 'cities')
IDX = os.path.join(CITY_DIR, 'idx')

STOP = {'the','a','an','le','la','les','el','il','los','las','de','der','die','das','al','un','une','of','and'}
AREA_WORDS = re.compile(r'\b(road|rd|street|st|avenue|ave|lane|ln|highway|nh|sh|block|sector|phase|floor|shop|mall|plot|near|opp|behind|building|complex|tower|nagar extension)\b', re.I)

def shard_key(name):
    for w in re.findall(r'[a-z0-9]+', str(name or '').lower()):
        if w in STOP:
            continue
        return w[:3] if len(w) >= 3 else None
    return None

def shard_letter(s):
    c = str(s or '').strip().lower()[:1]
    return c if 'a' <= c <= 'z' else '_'

def area_of(row):
    return str(row.get('area_clean') or row.get('area') or '').strip()

def plausible(name):
    s = str(name or '').strip()
    if not s or len(s) > 30 or ',' in s:
        return False
    if any(ch.isdigit() for ch in s):
        return False
    return not AREA_WORDS.search(s)

def main():
    index_path = os.path.join(CITY_DIR, 'index.json')
    index = json.load(open(index_path))
    entries = {e['file']: e for e in index['index']}

    q = collections.defaultdict(lambda: collections.defaultdict(list))
    places = {}
    areas = collections.defaultdict(lambda: collections.Counter())
    cats = set()
    rows_total = 0
    files = sorted(f for f in glob.glob(os.path.join(CITY_DIR, '*.json'))
                   if os.path.basename(f) not in ('index.json', 'search.json', 'suggest.json'))
    for path in files:
        base = os.path.basename(path)
        data = json.load(open(path))
        rows = data.get('rows') if isinstance(data, dict) else data
        slug = base[:-5]
        city = (entries.get(base, {}).get('city') or
                (rows[0].get('city') if rows else slug))
        packed = []
        counts = collections.Counter()
        for i, r in enumerate(rows or []):
            name = str(r.get('name') or '').strip()
            kind = str(r.get('kind') or '').strip()
            cat = str(r.get('category') or '').strip()
            if cat:
                cats.add(cat)
            rec = [name, area_of(r), i, kind, r.get('rating'), r.get('review_count'), cat]
            packed.append(rec)
            counts[kind] += 1
            k = shard_key(name)
            if k:
                q[k][slug].append(rec)
            a = rec[1]
            if a and plausible(a):
                areas[shard_letter(a)][(a, slug)] += 1
        places[slug] = {'c': city, 'r': packed}
        rows_total += len(packed)
        e = entries.get(base)
        if e:
            e['rows'] = len(packed)
            for kind in ('eat', 'sight', 'activity'):
                e[kind] = counts.get(kind, 0)
            e['areas'] = len({a for a in (area_of(r) for r in rows or []) if a and plausible(a)})
            # counts the app shows on the city index: rows with a picture, and
            # eat rows with structured opening hours. Computed here, never typed.
            e['photo'] = sum(1 for r in (rows or [])
                             if str(r.get('kind') or '') in ('eat', 'sight')
                             and (r.get('photo_file') or (isinstance(r.get('imgs'), list) and r.get('imgs'))))
            e['hours'] = sum(1 for r in (rows or [])
                             if str(r.get('kind') or '') == 'eat' and r.get('hours_week'))

    # write the shards
    for d in ('q', 'places', 'areas', 'attr'):
        os.makedirs(os.path.join(IDX, d), exist_ok=True)
    # q/ is packed one file per first letter: {'k': {key: {slug: rows}}}.
    # The client fetches one letter and picks its three-letter key in memory.
    qb = collections.defaultdict(dict)
    for k, by_city in q.items():
        qb[k[0] if 'a' <= k[0] <= 'z' else '_'][k] = by_city
    old_q = set(os.listdir(os.path.join(IDX, 'q')))
    for letter, keys in qb.items():
        with open(os.path.join(IDX, 'q', letter + '.json'), 'w') as fh:
            json.dump({'k': keys}, fh, ensure_ascii=False, separators=(',', ':'))
        old_q.discard(letter + '.json')
    for stale in ():   # stale three-letter shards are left in place; harmless, and deleting 4,000 files on this volume takes minutes
        os.remove(os.path.join(IDX, 'q', stale))
    for slug, payload in places.items():
        with open(os.path.join(IDX, 'places', slug + '.json'), 'w') as fh:
            json.dump(payload, fh, ensure_ascii=False, separators=(',', ':'))
    old_a = set(os.listdir(os.path.join(IDX, 'areas')))
    for letter, counter in areas.items():
        items = [[name, slug, n] for (name, slug), n in counter.most_common() if n >= 2]
        with open(os.path.join(IDX, 'areas', letter + '.json'), 'w') as fh:
            json.dump({'a': items}, fh, ensure_ascii=False, separators=(',', ':'))
        old_a.discard(letter + '.json')
    for stale in old_a:
        os.remove(os.path.join(IDX, 'areas', stale))
    with open(os.path.join(IDX, 'cats.json'), 'w') as fh:
        json.dump(sorted(cats), fh, ensure_ascii=False, separators=(',', ':'))

    stamp = time.strftime('%Y%m%d-%H%M', time.gmtime())
    area_total = sum(1 for c in areas.values() for _k, n in c.items() if n >= 2)
    attrs = len(os.listdir(os.path.join(IDX, 'attr')))
    manifest = {'cut': stamp + ' / %d rows live' % rows_total, 'cities': len(places),
                'rows': rows_total, 'areas': area_total, 'attrs': attrs, 'cats': len(cats)}
    with open(os.path.join(IDX, 'manifest.json'), 'w') as fh:
        json.dump(manifest, fh, ensure_ascii=False, separators=(',', ':'))

    # the data stamp: every client refetches when this moves
    index['generated'] = time.strftime('%Y-%m-%dT%H%M', time.gmtime())
    index['cities'] = len(places)
    index['rows'] = rows_total
    with open(index_path, 'w') as fh:
        json.dump(index, fh, ensure_ascii=False, indent=1)
    print('built', manifest, 'generated', index['generated'])

if __name__ == '__main__':
    main()
