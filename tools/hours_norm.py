"""Canonical comparison helpers for the atlas hours lane.

Every conflict reported to anyone goes through this module first: source names are
mapped to one canonical set, and a value that maps to nothing is reported as an
unknown source rather than as a conflict. Times are compared as canonical blocks,
never as rendered strings.
"""
import re

_SRC_ALIASES = {
    'google_maps': 'google_maps', 'googlemaps': 'google_maps', 'gmaps': 'google_maps',
    'google': 'google_maps', 'maps': 'google_maps', 'google.com/maps': 'google_maps',
    'district': 'district', 'district.in': 'district',
    'zomato': 'zomato', 'zomato.com': 'zomato',
}

def canonical_source(value):
    """Map a source name to the canonical set. None/'' -> None. Unmapped -> 'unknown:<value>'."""
    if value is None: return None
    v = str(value).strip().lower()
    if not v: return None
    if v in _SRC_ALIASES: return _SRC_ALIASES[v]
    bare = v
    for suffix in ('https://', 'http://', 'www.'):
        bare = bare.replace(suffix, '')
    bare = bare.rstrip('/')
    if bare in _SRC_ALIASES: return _SRC_ALIASES[bare]   # a URL form, not an unknown source
    return 'unknown:' + str(value)

def link_source(url):
    """Canonical source implied by a row's own link, or None when it points nowhere known."""
    if not url: return None
    u = url.lower()
    if 'district.in' in u: return 'district'
    if 'zomato.' in u: return 'zomato'
    if 'google.com/maps' in u or 'maps.google' in u: return 'google_maps'
    if 'google.com' in u: return 'unknown:' + url
    return None

def _m(t):
    h, m = t.split(':'); return int(h) * 60 + int(m)

def canonical_blocks(blocks):
    """Order-independent canonical form of one day's blocks.
    Overnight tails (00:00-x after a 23:59 end) are merged; 23:59/24:00/00:00 are treated as midnight."""
    bl = [[a, ('00:00' if b in ('24:00', '23:59') else b)] for a, b in blocks]
    bl = [[a, b] for a, b in bl]
    # merge a leading 00:00-x tail onto a block that ends at midnight, in any order
    tail = [x for x in bl if x[0] == '00:00' and x[1] != '00:00']
    rest = [x for x in bl if x not in tail]
    if tail:
        t_end = tail[0][1]
        merged = False
        for b in rest:
            if b[1] == '00:00' and _m(b[0]) > _m('12:00'):
                b[1] = t_end; merged = True; break
        if not merged: rest.extend(tail)
    return sorted(rest, key=lambda x: _m(x[0]))

def compare_weeks(shipped, page):
    """Return list of (day, shipped_blocks, page_blocks) where the TIMES differ. Empty list = agree."""
    days = ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun')
    out = []
    for d in days:
        a = canonical_blocks((shipped or {}).get(d) or [])
        b = canonical_blocks((page or {}).get(d) or [])
        if a != b: out.append((d, a, b))
    return out

def provenance_conflicts(rows):
    """Real conflicts only: a set source that does not match the row's own link.
    Rows whose source is empty are returned separately as gaps; unknown sources are their own list."""
    conflicts, gaps, unknown = [], [], []
    for r in rows:
        ls = link_source(r.get('link'))
        cs = canonical_source(r.get('hours_source'))
        if cs is None: gaps.append(r); continue
        if cs.startswith('unknown:'): unknown.append(r); continue
        if ls and cs != ls: conflicts.append(r)
    return conflicts, gaps, unknown

def _main(argv):
    """Audit one or more city files: provenance conflicts, empty sources, unknown sources.

    Usage: python3 tools/hours_norm.py <city> [<city> ...]
    """
    import json, os, sys
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for city in argv:
        path = os.path.join(repo, 'data', 'cities', city + '.json')
        doc = json.load(open(path, encoding='utf-8'))
        rows = doc['rows'] if isinstance(doc, dict) else doc
        conflicts, gaps, unknown = provenance_conflicts(rows)
        print('%s: %d rows, %d conflict(s), %d empty source(s), %d unknown source(s)'
              % (city, len(rows), len(conflicts), len(gaps), len(unknown)))
        for r in conflicts[:20]:
            print('  conflict: %s  source=%r  link=%r'
                  % ((r.get('name') or '')[:48], r.get('hours_source'),
                     (r.get('link') or '')[:60]))
        for r in unknown[:20]:
            print('  unknown: %s  source=%r' % ((r.get('name') or '')[:48], r.get('hours_source')))


if __name__ == '__main__':
    import sys
    if len(sys.argv) < 2:
        sys.exit('usage: python3 tools/hours_norm.py <city> [<city> ...]')
    _main(sys.argv[1:])
