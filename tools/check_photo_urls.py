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
import time
import json
import os
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 2 Jan: this checker used a bot user agent and sixteen workers, and its 403s were read as evidence
# about the links. They were evidence about the checker: manipal's 44 "dead" URLs came back 200 to a
# single browser-agent request, 103 of 104 of them with real bytes. A CDN answering a burst of bot
# requests with 403 is throttling, not a dead picture, and a checker that cannot tell the two apart
# costs a night of work per false positive.
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) '
      'Chrome/131.0.0.0 Safari/537.36')
TIMEOUT = 20
# A 403 or 429 is retried once, spaced, before it is recorded at all. Only a second refusal counts,
# and even then it is 'throttled' - kept, named, never dropped - because a CDN that refuses this
# probe has not said its picture is gone.
RETRY_CODES = (403, 429)


def probe(url):
    req = urllib.request.Request(url, headers={'user-agent': UA,
                                               'accept': 'image/avif,image/webp,image/*,*/*;q=0.8',
                                               'accept-language': 'en-US,en;q=0.9'})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            ctype = (r.headers.get('content-type') or '').lower()
            return ('ok' if ctype.startswith('image/') else 'dead'), r.status, ctype
    except urllib.error.HTTPError as e:
        if e.code in (404, 410):
            return 'dead', e.code, ''
        if e.code in RETRY_CODES:
            return 'retry', e.code, ''
        return 'unverified', e.code, ''
    except Exception as e:
        return 'unverified', 0, str(e)[:60]


def probe_spaced(url, retry_delay):
    """One request; a 403/429 is retried once after retry_delay and only then judged.

    Throttling looks exactly like a dead link from a single burst, so the second answer is the one
    that counts. A second refusal is reported as 'throttled' and the row keeps its URL.
    """
    kind, code, detail = probe(url)
    if kind != 'retry':
        return kind, code, detail
    time.sleep(retry_delay)
    kind, code, detail = probe(url)
    if kind == 'retry':
        return 'throttled', code, detail
    return kind, code, detail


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
    # One at a time by default: this checker's job is to tell a dead link from a busy CDN, and
    # concurrency is what made that impossible. --workers above 1 is allowed and warned about.
    ap.add_argument('--workers', type=int, default=1)
    ap.add_argument('--gap', type=float, default=1.0,
                    help='seconds between requests when running one at a time (default 1.0)')
    ap.add_argument('--retry-delay', type=float, default=60.0,
                    help='seconds to wait before re-asking after a 403/429 (default 60)')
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

    if a.workers > 1:
        print('WARNING: %d workers against one host produces 403s that are not about the link; '
              'use --workers 1 unless you are checking several hosts' % a.workers)
    verdicts = {}
    if a.workers <= 1:
        for n, t in enumerate(todo):
            if n:
                time.sleep(a.gap)
            verdicts[t[3]] = probe_spaced(t[3], a.retry_delay)
    else:
        with ThreadPoolExecutor(max_workers=a.workers) as pool:
            for url, v in zip([t[3] for t in todo], pool.map(lambda t: probe_spaced(t[3], a.retry_delay), todo)):
                verdicts[url] = v
    counts = {'ok': 0, 'dead': 0, 'unverified': 0, 'throttled': 0}
    dead_rows, unverified = {}, []
    for city, p, i, u in todo:
        kind, code, detail = verdicts[u]
        counts[kind] += 1
        if kind == 'dead':
            dead_rows.setdefault(p, {}).setdefault(i, []).append((u, code))
        elif kind in ('unverified', 'throttled'):
            unverified.append((city, i + 1, u, code, kind if kind == 'throttled' else detail))
    print('ok %d, dead %d, unverified %d, throttled %d'
          % (counts['ok'], counts['dead'], counts['unverified'], counts['throttled']))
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
