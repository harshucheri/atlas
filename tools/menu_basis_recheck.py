#!/usr/bin/env python3
"""Re-test every menu whose basis is a listing page's title.

A listing page is not a stable identity: on 29 December a district page that served
Reflex - Bar, Brewery, Dining at Sector 50 began serving Porche Brewpub at Sector
66, which means the menu on that row had silently become another business's. The
rate in the sample was 1 in 221, 0.5 per cent, which is why this runs on a cadence
rather than once.

What it does: for every row whose menu_basis says the listing page title confirmed
it, fetch the row's link, apply the name-to-title rule (accents folded, ampersands
to "and", apostrophes dropped, whole name before tokens of four letters or more),
and write anything that no longer matches to a review queue. It never changes a
row: a person reads the queue.

Usage: python3 tools/menu_basis_recheck.py [--limit N] [--queue PATH]
"""
import collections
import glob
import html as H
import json
import os
import re
import subprocess
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36'
CONFIRMED = 'confirmed from the listing page title'
GENERIC_TITLES = {'google maps', 'zomato', 'swiggy', 'district', 'district by zomato',
                  'justdial', 'tripadvisor', 'facebook', 'instagram'}
GENERIC = {'the', 'and', 'bar', 'cafe', 'restaurant', 'kitchen', 'best', 'near', 'new'}


def norm(x):
    x = H.unescape(x or '')
    x = unicodedata.normalize('NFKD', x)
    x = ''.join(c for c in x if not unicodedata.combining(c))
    x = x.lower().replace('&', ' and ').replace("'", '').replace('\u2019', '')
    return re.sub(r'[^a-z0-9 ]', ' ', x).strip()


def titles_for(link):
    html = subprocess.run(['curl', '-sL', '--max-time', '20', '-A', UA, link],
                          capture_output=True, text=True).stdout or ''
    out = []
    for pat in (r'<title[^>]*>(.*?)</title>', r'property="og:title"\s+content="([^"]+)"',
                r'<h1[^>]*>(.*?)</h1>'):
        for m in re.findall(pat, html, re.S | re.I)[:2]:
            t = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', m)).strip()
            if t:
                out.append(H.unescape(t))
    return out


def judge(name, titles):
    blob = norm(' '.join(titles))
    whole = re.sub(r'\s+', ' ', norm(name)).strip()
    toks = [t for t in norm(name).split() if len(t) >= 4 and t not in GENERIC]
    if not titles:
        return 'unconfirmable', 'the page returned no title'
    if titles[0].strip().lower() in GENERIC_TITLES:
        return 'unconfirmable', 'the page title is only the platform name'
    if whole and whole in blob:
        return 'confirmed', 'the page title names the venue: %s' % titles[0][:70]
    if [t for t in toks if t in blob]:
        return 'confirmed', 'the page title carries %s' % ', '.join(t for t in toks if t in blob)
    if not toks:
        return 'unconfirmable', 'no distinctive token in the row name'
    return 'contradicted', 'the page title now reads: %s' % titles[0][:70]


def main():
    limit = None
    queue_path = os.path.join(HERE, 'menu', 'basis-review-queue.json')
    if '--limit' in sys.argv:
        limit = int(sys.argv[sys.argv.index('--limit') + 1])
    if '--queue' in sys.argv:
        queue_path = sys.argv[sys.argv.index('--queue') + 1]
    rows_checked = 0
    queue = []
    counts = collections.Counter()
    for f in sorted(glob.glob(os.path.join(REPO, 'data', 'cities', '*.json'))):
        city = os.path.basename(f)[:-5]
        if city == 'index':
            continue
        data = json.load(open(f, encoding='utf-8'))
        rows = data.get('rows') if isinstance(data, dict) else data
        for i, r in enumerate(rows or []):
            if not isinstance(r, dict):
                continue
            if not str(r.get('menu_basis') or '').startswith(CONFIRMED):
                continue
            if limit is not None and rows_checked >= limit:
                break
            verdict, why = judge(r.get('name') or '', titles_for(r.get('link') or ''))
            rows_checked += 1
            counts[verdict] += 1
            if verdict != 'confirmed':
                queue.append({'city': city, 'row': i, 'name': r.get('name'),
                              'link': r.get('link'), 'verdict': verdict, 'why': why})
    json.dump({'generated': '2026-12-29',
               'what': 'Rows whose listing-page confirmation no longer holds. A person reads this; the script never changes a row.',
               'counts': dict(counts), 'queue': queue},
              open(queue_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('re-checked %d rows: %s' % (rows_checked, json.dumps(dict(counts))))
    print('queue: %s (%d rows)' % (queue_path, len(queue)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
