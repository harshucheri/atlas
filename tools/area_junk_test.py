#!/usr/bin/env python3
"""Flag the two mechanical classes of junk in the area field, and nothing else.

Main's ruling, 30 December: take the two classes that can be tested without a
language before the ones that need a suffix list per language.

  code        a value of exactly four capitals, A-Z, used once in its city. The
              live sample carried HHTO, GXRX, PCHR, HHFF, VWXM, MMXQ, VFPX. A
              four-capital value that is the city's own name, or that spells the
              country, is not a code - BALI and ROMA are real places - so those
              are excluded by name, not by a list of exceptions.
  venue       a value that is also a row's name in the same city file. The chip
              is repeating a venue, not naming an area. Only an exact match after
              folding case and spacing counts: a chip that merely shares a word
              with a venue is not evidence.

Singleton scope: a value used by one row in its city. A value used by several
rows is not this pass's business even when it looks like junk, because the same
test on a shared value needs its own read.

Usage:
  python3 tools/area_junk_test.py                 # counts by class and city
  python3 tools/area_junk_test.py --list [N]      # the flags themselves
  python3 tools/area_junk_test.py --patch FILE    # write the blanking patch
Exit 0 always: this reports, it does not decide.
"""
import collections
import glob
import json
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = ('index.json', 'search.json', 'suggest.json', 'geo.json',
        'url-only.json', 'url-only-sources.json')
CODE = re.compile(r'^[A-Z]{4}$')


def fold(s):
    return re.sub(r'\s+', ' ', (s or '').strip()).casefold()


def cities():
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
        yield base[:-5], path, rows


def scan():
    """[(city, value, class, evidence)] for every singleton flag."""
    out = []
    for city, path, rows in cities():
        vals = collections.Counter()
        for r in rows:
            if isinstance(r, dict):
                a = r.get('area')
                if isinstance(a, str) and a.strip():
                    vals[a.strip()] += 1
        names = {}
        for r in rows:
            if isinstance(r, dict):
                n = fold(r.get('name'))
                if n:
                    names.setdefault(n, r.get('name'))
        country = ''
        cityname = ''
        for r in rows:
            if isinstance(r, dict):
                country = (r.get('country') or country)
                cityname = (r.get('city') or cityname)
                if country and cityname:
                    break
        guard = {fold(city), fold(cityname), fold(country)}
        for v, n in vals.items():
            if n != 1:
                continue
            if CODE.match(v) and fold(v) not in guard:
                out.append((city, v, 'code', ''))
                continue
            hit = names.get(fold(v))
            if hit:
                out.append((city, v, 'venue', hit))
    return out


def main(argv):
    flags = scan()
    by_class = collections.Counter(c for _, _, c, _ in flags)
    print('singleton area values flagged: %d (code %d, venue %d)'
          % (len(flags), by_class['code'], by_class['venue']))
    if '--list' in argv:
        n = 0
        for a in argv[argv.index('--list') + 1:]:
            if a.isdigit():
                n = int(a)
                break
        for row in (flags[:n] if n else flags):
            print('  %-22s %-34s %-6s %s' % row)
    if '--patch' in argv:
        dest = argv[argv.index('--patch') + 1]
        rows = []
        for city, v, cls, ev in flags:
            rows.append({'city': city, 'name': '', 'from': v, 'to': '',
                         'area_note': 'junk chip (%s)%s' % (cls, (': ' + ev) if ev else '')})
        json.dump({'rows_without_place_id': rows}, open(dest, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        print('patch written: %s, %d rows' % (dest, len(rows)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
