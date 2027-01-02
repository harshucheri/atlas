#!/usr/bin/env python3
"""Where the page a fill was read from actually is.

2 January: six rows in Chandigarh shipped a week read off a page on another continent. Their rows carry
district.in links and no place id, so the harvester fell back to a bare name search, Google resolved that
search from the map view the browser happened to be sitting on, and the identity gate passed them because
the landed page's heading matched the row name. The heading was right and the venue was 7,000 km away.
Two more were found the same evening by the same test: a week read in Ambala Cantt for a Zirakpur row,
and a "no week published" claim read in Delhi for a Mohali row.

So a fill has to say where the page was, and the gate has to look:

  1. a fill carries the landed address and the landed coordinates, or it is refused. A fill with an
     unknown locality is the thing this exists to stop, so it is not accepted with a shrug.
  2. coordinates further from the city than a commuter would drive are refused.
  3. an address that names neither the city, nor one of the city's own localities, nor a place the row
     itself names, is refused. Rejecting far pages alone is not enough - a same-city wrong venue would
     still pass, and that is the case nobody sees from a coordinate check.

What counts as "the city" is read off the city file rather than hardcoded: the city's name, and the words
its own area labels use. A road is not a locality - "Ambala Road" is a way out of Zirakpur, not a claim
that the venue is in Ambala - so any area component that reads as a road is dropped before it can vouch
for an address.
"""
import math
import re

STOP = {'the', 'and', 'cafe', 'bar', 'restaurant', 'hotel', 'night', 'kitchen', 'food', 'house',
        'mall', 'plaza', 'gaming', 'zone', 'brewery', 'nightlife', 'india', 'floor', 'ground',
        'street', 'road'}
ROAD = re.compile(r'road|highway|marg|street|bypass|expressway|chowk|lane', re.I)
MAX_KM = 50.0


def _tokens(text):
    out = set()
    for part in re.split(r'[,|/]', text or ''):
        if ROAD.search(part):
            continue          # a road name says how to get there, not where it is
        out |= {w for w in re.findall(r"[a-z0-9']+", part.lower())
                if len(w) >= 5 and w not in STOP}
    return out


def _blocks(text):
    return set(re.findall(r'(?:sector|phase)[\s\-]*(\d+[a-z]?)', (text or '').lower()))


def centre(rows):
    """The city's own centre: the median of the coordinates its rows carry."""
    lats = sorted(r['lat'] for r in rows if isinstance(r.get('lat'), (int, float)))
    lngs = sorted(r['lng'] for r in rows if isinstance(r.get('lng'), (int, float)))
    if not lats or not lngs:
        return None
    return lats[len(lats) // 2], lngs[len(lngs) // 2]


def km(a, b):
    R = 6371.0
    p = math.pi / 180
    dlat = (b[0] - a[0]) * p
    dlon = (b[1] - a[1]) * p
    x = math.sin(dlat / 2) ** 2 + math.cos(a[0] * p) * math.cos(b[0] * p) * math.sin(dlon / 2) ** 2
    return 2 * R * math.asin(math.sqrt(x))


def city_name_words(city_name):
    """The city's own name, word by word, however short the words are.

    2 January, Bath: `_tokens` drops words under five letters, so a city called Bath contributed no token
    at all and the address check could never pass - "Marlborough Ln, Bath BA1 2NQ" was refused as not
    naming Bath, and every Bath fill would have been refused whatever its evidence. A check that can only
    fail is not a check. The city's own name is the one thing that must always count, and it is matched as
    a whole word so "Bath" cannot be vouched for by "Bathurst" or "bathroom".
    """
    return {w for w in re.findall(r"[a-z0-9']+", (city_name or '').lower())
            if len(w) >= 2 and w not in STOP}


def city_tokens(city_name, rows):
    """The city's name and the words its own area labels use, roads excluded."""
    out = _tokens(city_name or '')
    for r in rows:
        out |= _tokens(r.get('area') or '')
    return out


def coords_of(pr):
    for a, b in (('landed_lat', 'landed_lng'), ('lat', 'lng'), ('latitude', 'longitude')):
        x, y = pr.get(a), pr.get(b)
        if isinstance(x, (int, float)) and isinstance(y, (int, float)):
            return float(x), float(y)
    return None


def check(row, pr, city_name, rows, centre_pt=None):
    """Reasons this fill's page is not this row's place. Empty means it stands."""
    why = []
    addr = str(pr.get('landed_address') or '').strip()
    latlng = coords_of(pr)
    if not addr:
        why.append('the fill carries no landed address, so the locality of the page is unknown')
    if latlng is None:
        why.append('the fill carries no landed coordinates, so the locality of the page is unknown')
    c = centre_pt or centre(rows)
    if latlng and c and km(c, latlng) > MAX_KM:
        why.append('the page it was read from is %.0f km from the city centre (%s), which is not this '
                   'city' % (km(c, latlng), '%.4f,%.4f' % latlng))
    if addr:
        low = addr.lower()
        if any(t in low for t in city_tokens(city_name, rows)):
            return why
        if any(re.search(r'\b%s\b' % re.escape(w), low) for w in city_name_words(city_name)):
            return why          # the city's own name counts however short it is, as a whole word
        if _tokens(row.get('name') or '') & _tokens(addr):
            return why          # the row itself names the place the page is in
        if _blocks(row.get('area') or '') & _blocks(addr):
            return why
        if _blocks(row.get('link') or '') & _blocks(addr):
            return why
        why.append('the landed address %r names neither the city nor any place this row names'
                   % addr[:90])
    return why
