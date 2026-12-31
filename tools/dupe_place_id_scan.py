#!/usr/bin/env python3
"""Rows that share a place id inside one city.

31 Dec: Bengaluru holds two rows for one venue with the same place id, which is why a patch row keyed on
that id could not say which row it meant. Before deciding how to merge them, the size of the class matters:
one city with a handful is a hand fix, the same shape across many cities is a rule.

Reads the city files, not a patch or a ledger. A row's identity comes from its link - query_place_id, !19s,
a ChIJ, or a !1s0x..:0x.. feature id - because that is what a patch keys on. Rows with no id at all are
counted separately: they cannot be grouped and are a different question.

Usage: python3 tools/dupe_place_id_scan.py [--json out.json]
"""
import argparse, collections, glob, json, os, re, sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = ('index.json', 'search.json', 'suggest.json', 'geo.json', 'url-only.json', 'url-only-sources.json')
PID = re.compile(r'(?:place_id[=:]|!19s)([A-Za-z0-9_-]{10,})')
FTID = re.compile(r'(0x[0-9a-f]+)(?::|%3A)(0x[0-9a-f]+)')


def ids_of(row):
    out = set()
    link = row.get('link') or ''
    for m in PID.findall(link):
        out.add(m)
    for m in re.findall(r'ChIJ[A-Za-z0-9_-]{10,}', link):
        out.add(m)
    for a, b in FTID.findall(link):
        out.add(a + ':' + b)
    rp = (row.get('resolved_place_id') or '').strip().replace('%3A', ':')
    if rp:
        out.add(rp)
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--json')
    a = ap.parse_args(argv[1:])
    cities = {}
    noid = 0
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
        by = collections.defaultdict(list)
        for i, r in enumerate(rows):
            if not isinstance(r, dict):
                continue
            rows_total += 1
            ids = ids_of(r)
            if not ids:
                noid += 1
                continue
            for pid in ids:
                by[pid].append((i, r.get('name') or '', bool((r.get('photo_file') or '').strip())))
        groups = []
        seen = set()
        for pid, hits in by.items():
            if len(hits) < 2:
                continue
            key = tuple(sorted(i for i, _n, _f in hits))
            if key in seen:
                continue
            seen.add(key)
            groups.append({'place_id': pid,
                           'rows': [{'index': i, 'name': n, 'framed': f} for i, n, f in hits]})
        if groups:
            cities[city] = groups
    dupe_rows = sum(len(g['rows']) for gs in cities.values() for g in gs)
    out = {'what': 'rows sharing one place id inside one city, read off data/cities/*.json',
           'rows_total': rows_total, 'rows_without_any_id': noid,
           'cities_with_duplicates': len(cities), 'duplicate_groups': sum(len(v) for v in cities.values()),
           'rows_in_duplicate_groups': dupe_rows,
           'by_city': {c: len(g) for c, g in sorted(cities.items(), key=lambda kv: -len(kv[1]))},
           'groups': cities}
    if a.json:
        json.dump(out, open(a.json, 'w'), ensure_ascii=False, indent=1)
    print('rows %d, rows with no id at all %d' % (rows_total, noid))
    print('cities with a duplicate %d, groups %d, rows inside a group %d'
          % (len(cities), out['duplicate_groups'], dupe_rows))
    for c, n in list(out['by_city'].items())[:25]:
        print('  %-28s %d group(s)' % (c, n))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
