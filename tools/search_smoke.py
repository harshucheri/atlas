#!/usr/bin/env python3
"""Can a place be found by its name?

The app's search asks for one shard, q/<letter>.json, keyed by the first three
letters of the first word of the query that can make a key. This checks that
against the built index for a handful of names, so a change to the builder or
to the key function cannot take search out silently again: on 28 Dec the
builder started writing one file per key while the app still asked for the
letter file, and every query answered "the search index did not load" for
twenty hours.

Usage: python3 tools/search_smoke.py [--live]
"""
import json, os, re, sys, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDX = os.path.join(ROOT, 'data', 'cities', 'idx')
STOP = {'the','a','an','le','la','les','el','il','los','las','de','der','die',
        'das','al','un','une','of','and'}

CASES = [
    # (query, a name that must come back, why it is in the list)
    ('Sierra Leone Peace Museum', 'Sierra Leone Peace Museum', 'typed in full, under the sight floor'),
    ('Peace Museum', 'Sierra Leone Peace Museum', 'starts at the second word'),
    ('O Rueiro', 'O Rueiro', 'first word too short to be a key'),
    ('Tacugama', 'Tacugama Chimpanzee Sanctuary', 'a plain prefix'),
]


def fold(s):
    s = unicodedata.normalize('NFD', str(s or ''))
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'\s+', ' ', re.sub(r'[^a-z0-9\s]+', ' ', s.lower())).strip()


def shard_key(s):
    words = [w for w in re.findall(r'[a-z0-9]+', fold(s)) if w not in STOP]
    for w in words:
        if len(w) >= 3:
            return w[:3]
    joined = ''.join(words)
    return joined[:3] if joined else None


def load_letter(letter, live):
    if live:
        import urllib.request
        url = 'https://harshucheri.github.io/atlas/data/cities/idx/q/%s.json' % letter
        with urllib.request.urlopen(url + '?cb=smoke') as fh:
            return json.load(fh)
    path = os.path.join(IDX, 'q', letter + '.json')
    if not os.path.exists(path):
        raise SystemExit('missing shard %s: the app asks for this file and would say '
                         '"the search index did not load"' % path)
    with open(path) as fh:
        return json.load(fh)


def main():
    live = '--live' in sys.argv
    bad = 0
    for query, want, why in CASES:
        key = shard_key(query)
        if not key:
            print('FAIL  %-26r no key at all (%s)' % (query, why)); bad += 1; continue
        letter = key[0] if 'a' <= key[0] <= 'z' else '_'
        try:
            shard = load_letter(letter, live)
        except SystemExit as e:
            print('FAIL  %-26r %s' % (query, e)); bad += 1; continue
        rows = (shard.get('k') or {}).get(key) or {}
        names = [r[0] for city in rows.values() for r in city]
        hit = any(fold(want) == fold(n) for n in names)
        print('%s  %-26r key %-4s shard %s  %d names  want %r' % (
            'ok  ' if hit else 'FAIL', query, key, letter, len(names), want))
        if not hit:
            bad += 1
    print('%d of %d cases found%s' % (len(CASES) - bad, len(CASES),
                                      ' (live)' if live else ' (built index)'))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
