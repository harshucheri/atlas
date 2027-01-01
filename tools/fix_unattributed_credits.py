#!/usr/bin/env python3
"""Give every frame an attribution, or say honestly that we do not know it.

1 Jan: two appliers could land a frame without a source - one defaulted it to
"google-maps-place", the other wrote an empty string - so 510 live rows carry either Google's name
on a picture nobody attributed to Google, or nothing at all. Neither is acceptable: a false
attribution is a lie about provenance, and a blank one is invisible.

The evidence is the patch that produced the frame. Where it carries an image URL, the host names
the source and that is a fact, not a guess. Where it carries none, both fields become
"Source not recorded" - unknown is survivable, invented is not.

Only rows whose photo_file appears in one of the named patches are touched.
"""
import json
import os
import sys
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PATCHES = [
    '/downloads/atlas-unrecorded-source-453-69142783.json',
    '/downloads/ljubljana-city-tourfix2-eed453cc.json',
    '/downloads/tulum-place-ids-d4845d27.json',
    '/downloads/atlas-recorded-source-16-17c37c7b.json',
]

# host fragment -> (photo_source, credit). Only hosts that actually serve pictures go here; a
# venue page URL (a listing, not an image) is evidence of the listing, not of the photograph.
HOSTS = [
    ('zmtcdn.com', 'Zomato via District', 'Zomato'),
    ('swiggy.com', 'swiggy-listing', 'Swiggy'),
    ('googleusercontent.com', 'Google Maps place gallery', 'Google Maps contributor'),
    ('district.in', 'District listing photo', 'District.in'),
    ('wanderlog.com', 'wanderlog-place', 'Wanderlog'),
    ('google.com', 'Google Maps place gallery', 'Google Maps contributor'),
    ('commons.wikimedia.org', 'Wikimedia Commons', ''),
]

UNKNOWN = ('Source not recorded', 'Source not recorded')


def image_url(row):
    """The URL the patch recorded for the picture's source, whatever host it names.

    The host is the evidence: zmtcdn is Zomato's CDN, googleusercontent is Google's, swiggy's own
    domain means the picture came from a Swiggy listing. A row's link is not used - the tulum
    patch carries a Google Maps search link and no image source, and reading Google out of a
    search link is exactly the guess that put Google's name on 80 pictures.
    """
    for k in ('image_url', 'image_source', 'image_source_url'):
        v = (row.get(k) or '').strip() if isinstance(row.get(k), str) else ''
        if v.startswith('http'):
            return v
    return ''


def classify(row):
    u = image_url(row)
    if u:
        host = urlparse(u).netloc.lower()
        for frag, src, credit in HOSTS:
            if frag in host:
                return src, credit, 'host:' + frag
    return UNKNOWN[0], UNKNOWN[1], 'unknown'


def main(argv):
    apply = '--apply' in argv
    ev = {}
    for p in PATCHES:
        d = json.load(open(p, encoding='utf-8'))
        rows = d.get('rows') if isinstance(d, dict) else d
        for r in rows:
            if isinstance(r, dict) and (r.get('photo_file') or '').strip():
                ev[r['photo_file'].strip()] = r
    print('patch rows with a frame:', len(ev))
    per_city = {}
    for city_file in sorted(os.listdir(os.path.join(REPO, 'data', 'cities'))):
        if not city_file.endswith('.json'):
            continue
        path = os.path.join(REPO, 'data', 'cities', city_file)
        doc, rows, dump, shape = cityfile.load(path)
        if not isinstance(rows, list):
            continue
        touched = []
        for r in rows:
            if not isinstance(r, dict):
                continue
            pf = (r.get('photo_file') or '').strip()
            if pf not in ev:
                continue
            src, credit, how = classify(ev[pf])
            cur = (r.get('photo_source') or '').strip()
            # A row that already carries a real attribution keeps it. Only the two bad states are
            # repaired: a false label (google-maps-place applied by default) and no label at all.
            if cur not in ('', 'Source not recorded', 'google-maps-place'):
                # Already attributed. If the patch's host corroborates that source and the row
                # prints no credit, the credit is the missing half and it is evidence, not a guess.
                if credit and how != 'unknown' and not (r.get('credit') or '').strip():
                    touched.append((r, cur, credit, how + ' credit', cur))
                continue
            if cur == src and (r.get('credit') or '').strip() == credit:
                continue
            touched.append((r, src, credit, how, cur))
        if not touched:
            continue
        per_city[city_file[:-5]] = [(t[3], t[4], t[1]) for t in touched]
        if apply:
            for r, src, credit, how, cur in touched:
                r['photo_source'] = src
                if credit:
                    r['credit'] = credit
            cityfile.write(path, doc, dump, expected=len(touched), changed=len(touched))
    print('%-14s %7s %-22s %s' % ('city', 'rows', 'from', 'to'))
    for city in sorted(per_city):
        items = per_city[city]
        hosts = {}
        for how, cur, new in items:
            hosts.setdefault((how, new), 0)
            hosts[(how, new)] += 1
        for (how, new), n in sorted(hosts.items()):
            print('%-14s %7d %-22s %s' % (city, n, how, new))
    print('total rows:', sum(len(v) for v in per_city.values()))
    print('dry run' if not apply else 'written')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
