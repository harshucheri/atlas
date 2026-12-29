#!/usr/bin/env python3
"""Report venue pairs in the same city that share a dish set.

A swap is a menu sitting on the wrong venue's row: both menus are valid, both
venues are valid, and only the pairing is wrong, so no other check sees it.
The signature is two venues of different brands in one city whose dish sets
overlap at --min-jaccard or more, usually at the same index or one apart.

Chains are exempt: a brand family (Doolally twice, Nando's twice, Adige Dosa
House twice) legitimately shares its menu, so pairs whose names contain one
another or match at --brand-similarity are reported separately and not as
candidates.

Usage:  python3 tools/menu_swap_check.py [--min-jaccard 0.7] [--json]
Exit code is 0 whether or not pairs are found; this reports, it does not fail
a build. Read the pairs by eye against each venue's own deck before changing
anything.
"""
import argparse, difflib, glob, json, os, re, sys

def norm(s):
    return re.sub(r'[^a-z0-9 ]+', ' ', (s or '').lower()).strip()

def dishset(items):
    return {norm(x.get('dish') or x.get('item') or '') for x in items if (x.get('dish') or x.get('item'))}

def same_brand(a, b, cutoff):
    a, b = norm(a), norm(b)
    if not a or not b:
        return False
    if a in b or b in a:
        return True
    # a brand is usually the first token or two: Nando's City Centre Deira and
    # Nando's The Walk at JBR share a menu because they are one chain.
    if a.split()[:2] == b.split()[:2]:
        return True
    return difflib.SequenceMatcher(None, a, b).ratio() >= cutoff

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='data/cities')
    ap.add_argument('--min-items', type=int, default=5)
    ap.add_argument('--min-jaccard', type=float, default=0.7)
    ap.add_argument('--brand-similarity', type=float, default=0.72)
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    candidates, families = [], []
    for path in sorted(glob.glob(os.path.join(a.root, '*.json'))):
        city = os.path.basename(path)[:-5]
        try:
            rows = json.load(open(path))
        except Exception as e:
            print('skip %s: %s' % (path, e), file=sys.stderr)
            continue
        venues = []
        for i, r in enumerate(rows):
            if not isinstance(r, dict):
                continue
            items = r.get('menu') or []
            if len(items) < a.min_items:
                continue
            s = dishset(items)
            if s:
                venues.append((i, r.get('name') or '', s, len(items)))
        for x in range(len(venues)):
            for y in range(x + 1, len(venues)):
                ia, na, sa, la = venues[x]
                ib, nb, sb, lb = venues[y]
                j = len(sa & sb) / len(sa | sb)
                if j < a.min_jaccard:
                    continue
                rec = {'city': city, 'jaccard': round(j, 3),
                       'a': {'index': ia, 'name': na, 'items': la},
                       'b': {'index': ib, 'name': nb, 'items': lb},
                       'index_gap': abs(ia - ib)}
                (families if same_brand(na, nb, a.brand_similarity) else candidates).append(rec)
    candidates.sort(key=lambda r: (-max(r['a']['items'], r['b']['items']), -r['jaccard']))
    if a.json:
        print(json.dumps({'candidates': candidates, 'brand_families': families}, indent=1))
        return
    print('candidates (different brands sharing a dish set): %d' % len(candidates))
    for r in candidates:
        print('  %-12s J=%.2f  %-40s[%d,%d]  %-40s[%d,%d]  gap %d' % (
            r['city'], r['jaccard'], r['a']['name'][:40], r['a']['index'], r['a']['items'],
            r['b']['name'][:40], r['b']['index'], r['b']['items'], r['index_gap']))
    print('brand families (expected to share): %d' % len(families))
    for r in families:
        print('  %-12s J=%.2f  %s / %s' % (r['city'], r['jaccard'], r['a']['name'][:38], r['b']['name'][:38]))

if __name__ == '__main__':
    main()
