#!/usr/bin/env python3
"""Flag singleton area values that name a thoroughfare rather than an area.

The second pass, after the codes and the venue names. A street name in the area
chip is an address leak: it tells you where a place is on the map, not where in
the city it is, and the app already shows the address separately.

A thoroughfare is recognised by its own word, in the language of the city it is
in, because there is no other way to tell "Avinashi Road" from "Kala Ghoda". The
list is deliberately narrow and square words are NOT in it: a square, a tér, a
plaza is how a city names where it is - Trafalgar Square, Eyre Square, People's
Square and Hamra Square are all area names and all stay.

What it does not catch, and should not pretend to: a bare street name with no
marker word ("Zeil" in Frankfurt), a person's name with no suffix, and a language
this list does not know. Those need a read, not a rule.

Usage:
  python3 tools/area_street_test.py            # counts
  python3 tools/area_street_test.py --list [N]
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

# Latin-script markers. Nagar, colony, layout, sector and block are NOT here:
# those are how Indian cities name a locality, and blanking them would delete
# real areas.
LATIN = re.compile(r"""(
    \b(road|rd|street|str|st|lane|ln|avenue|ave|highway|hwy|boulevard|blvd|drive|dr
      |parkway|expressway|bypass|freeway|motorway|interchange|overpass|underpass
      |alley|esplanade|promenade|corniche|quay|wharf|pier
      |carretera|carr|calle|cll|avenida|avda|rua|rua|via|viale|viale|piazza|paseo
      |strasse|straße|str\.|ulica|ul\.|utca|u\.|fasor|sokak|sok|cadde|cad|caddesi
      |yolu|yol|caddesi|prospekti|prospekt|naberezhnaya|pereulok|shosse|proyezd)\b
    )""", re.I | re.X)

# Non-Latin markers, matched as substrings: a street word in these scripts never
# appears as part of an ordinary locality name.
OTHER = ('شارع', 'طريق', 'רחוב', 'רח׳', 'Đường', 'ĐƯỜNG', 'đường', 'Phố', 'PHỐ', 'phố',
         'ถนน', 'ถ.', ' jalan', 'Jl.', 'JL.', 'jalan ', 'Rruga', 'Rr.', 'улица', 'ул.',
         'проспект', 'переулок', 'boulevard ', 'Str.', 'Calle ', 'Carr.')


def fold(s):
    return re.sub(r'\s+', ' ', (s or '').strip())


def scan():
    out = []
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
        vals = collections.Counter()
        for r in rows:
            if isinstance(r, dict):
                a = r.get('area')
                if isinstance(a, str) and a.strip():
                    vals[fold(a)] += 1
        for v, n in vals.items():
            if n != 1:
                continue
            m = LATIN.search(v)
            why = ''
            if m:
                why = m.group(0).strip()
            else:
                for tok in OTHER:
                    if tok in v:
                        why = tok.strip()
                        break
            if why:
                out.append((base[:-5], v, why))
    return out


def main(argv):
    flags = scan()
    print('singleton area values that name a thoroughfare: %d' % len(flags))
    if '--list' in argv:
        n = 0
        for a in argv[argv.index('--list') + 1:]:
            if a.isdigit():
                n = int(a)
                break
        for row in (flags[:n] if n else flags):
            print('  %-20s %-42s %s' % row)
    by_word = collections.Counter(w.lower() for _, _, w in flags)
    print('by marker: %s' % ', '.join('%s %d' % (w, n) for w, n in by_word.most_common(12)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
