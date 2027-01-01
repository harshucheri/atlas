#!/usr/bin/env python3
"""Check that a row's hotlinked photo URL actually returns an image.

A row can carry a photo URL that is not a picture: the host answered once and now serves a 404, or the
CDN returns an HTML error page with a 200. The app treats any URL as a picture, so such a row renders
as a card whose image fails and falls back to a tile - it looks empty while the data says it has a
photograph, which is how dusseldorf's eleven hotel rows came to show nothing at all.

  tools/check_photo_urls.py --city dusseldorf            # report only
  tools/check_photo_urls.py --city dusseldorf --apply    # drop the dead ones

The verdict is conservative, because a dropped URL is a picture this door cannot put back:

  ok          a 2xx whose content-type is an image - untouched, however slow.
  dead        404 or 410, or a 2xx that is not an image. Dropped with --apply.
  unverified  a timeout, a connection error, a 403 or any 5xx. Kept and named: a site that refuses
              this probe has not said its picture is gone.

imgs is a list and img/photo are single values; a dead entry comes out of the list and a dead single
value comes off the row. Nothing else on the row is touched.
"""
import argparse
import glob
import json
import os
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = 'Mozilla/5.0 (compatible; atlas-photo-url-check)'
TIMEOUT = 15


def probe(url):
    req = urllib.request.Request(url, headers={'user-agent': UA, 'range': 'bytes=0-2047',
                                               'accept': 'image/*,*/*'})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            ctype = (r.headers.get('content-type') or '').lower()
            return ('ok' if ctype.startswith('image/') else 'dead'), r.status, ctype
    except urllib.error.HTTPError as e:
        if e.code in (404, 410):
            return 'dead', e.code, ''
        return 'unverified', e.code, ''
    except Exception as e:
        return 'unverified', 0, str(e)[:60]


def urls_of(row):
    out = []
    if isinstance(row.get('imgs'), list):
        out += [u for u in row['imgs'] if isinstance(u, str) and u.strip().lower().startswith('http')]
    for k in ('img', 'photo'):
        v = row.get(k)
        if isinstance(v, str) and v.strip().lower().startswith('http'):
            out.append(v)
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--city', action='append', default=[])
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--workers', type=int, default=16)
    a = ap.parse_args(argv[1:])

    paths = ([os.path.join(REPO, 'data', 'cities', c + '.json') for c in a.city] if a.city
             else sorted(p for p in glob.glob(os.path.join(REPO, 'data', 'cities', '*.json'))
                         if '/idx/' not in p))
    todo = []
    for p in paths:
        city = os.path.basename(p)[:-5]
        try:
            doc = json.load(open(p, encoding='utf-8'))
        except Exception as exc:
            print('cannot read %s: %s' % (p, exc), file=sys.stderr)
            return 2
        rows = cityfile.rows_of(doc)
        if not isinstance(rows, list):
            continue
        for i, r in enumerate(rows):
            if not isinstance(r, dict):
                continue
            for u in urls_of(r):
                todo.append((city, p, i, u))
    print('%d hotlink url(s) across %d file(s)' % (len(todo), len(paths)))
    if not todo:
        return 0

    verdicts = {}
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        for url, v in zip([t[3] for t in todo], pool.map(lambda t: probe(t[3]), todo)):
            verdicts[url] = v
    counts = {'ok': 0, 'dead': 0, 'unverified': 0}
    dead_rows, unverified = {}, []
    for city, p, i, u in todo:
        kind, code, detail = verdicts[u]
        counts[kind] += 1
        if kind == 'dead':
            dead_rows.setdefault(p, {}).setdefault(i, []).append((u, code))
        elif kind == 'unverified':
            unverified.append((city, i + 1, u, code, detail))
    print('ok %d, dead %d, unverified %d' % (counts['ok'], counts['dead'], counts['unverified']))
    for city, row, u, code, detail in unverified[:40]:
        print('  unverified %s row %d %s (%s %s)' % (city, row, u[:80], code, detail))
    if len(unverified) > 40:
        print('  ... %d more unverified' % (len(unverified) - 40))
    for p in sorted(dead_rows):
        for i in sorted(dead_rows[p]):
            print('  dead %s row %d: %s' % (os.path.basename(p)[:-5], i + 1,
                                            ', '.join('%s (%s)' % (u[:70], c) for u, c in dead_rows[p][i])))
    if not a.apply:
        print('report only; nothing written')
        return 0
    if not dead_rows:
        print('nothing to drop')
        return 0
    for p in sorted(dead_rows):
        doc, rows, dumper, shape = cityfile.load(p)
        rows = cityfile.rows_of(doc)
        for i, pairs in dead_rows[p].items():
            r = rows[i]
            gone = {u for u, _ in pairs}
            if isinstance(r.get('imgs'), list):
                keep = [u for u in r['imgs'] if u not in gone]
                if len(keep) != len(r['imgs']):
                    r['imgs'] = keep
            for k in ('img', 'photo'):
                if isinstance(r.get(k), str) and r.get(k) in gone:
                    r.pop(k, None)
        cityfile.write(p, doc, dumper)
        print('wrote %s: %d row(s) lost a dead url' % (os.path.basename(p), len(dead_rows[p])))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
