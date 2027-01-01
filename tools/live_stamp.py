#!/usr/bin/env python3
"""Read the live build stamp, and say why a stale read is stale.

The deployed build number lives in data/cities/idx/build-stamp.json, not in index.html: the page's own
number is filled by script, so grepping the HTML shows nothing and reading a cached copy shows the
previous build.

A poll started the moment a push returns will always spend several attempts on the old build. That is
not a cache bug and not a race in the reading: every attempt here carries a fresh cache-buster, which
makes each request a unique cache key, so each one is an x-cache MISS straight to the origin - and the
origin still holds the old file until GitHub Pages finishes deploying, which takes roughly 20 to 45
seconds after the push. The retry count therefore measures Pages' deploy, not our build. Polling
faster only adds stale reads to the count.

    python3 tools/live_stamp.py                      # wait for the number index.html names
    python3 tools/live_stamp.py --expect v917 --tries 12 --interval 5
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = 'https://harshucheri.github.io/atlas/data/cities/idx/build-stamp.json'
NOTE = ('a stale attempt here is GitHub Pages still deploying (roughly 20-45 s after the push). The '
        'previous copy comes back either from the edge (x-cache HIT) or from the origin before the '
        'deploy lands (x-cache MISS), and a cache-buster on the query string does not change that - '
        'Pages does not key its cache on it. The retry count measures the deploy, not our build')


def page_build():
    try:
        s = open(os.path.join(REPO, 'index.html'), encoding='utf-8').read()
    except OSError:
        return ''
    m = re.search(r'id="build">v(\d+)<', s)
    return 'v' + m.group(1) if m else ''


def fetch(url):
    req = urllib.request.Request('%s?cb=%d' % (url, int(time.time() * 1000) % 10 ** 9),
                                 headers={'cache-control': 'no-cache'})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode('utf-8')), r.headers.get('x-cache', '?')


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--expect', default=None, help='the build to wait for; defaults to index.html')
    ap.add_argument('--url', default=URL)
    ap.add_argument('--tries', type=int, default=12)
    ap.add_argument('--interval', type=float, default=5.0)
    a = ap.parse_args(argv[1:])
    want = a.expect or page_build()
    if not want:
        print('no --expect and index.html states no build number', file=sys.stderr)
        return 2
    stale = 0
    for n in range(1, a.tries + 1):
        try:
            rec, cache = fetch(a.url)
        except Exception as exc:
            print('try %d: cannot read the stamp (%s)' % (n, exc))
            time.sleep(a.interval)
            stale += 1
            continue
        got = rec.get('page_stamp') or '?'
        print('try %d: %s  (x-cache %s)' % (n, got, cache))
        if got == want:
            print('live stamp %s after %d check(s), %d stale - %s'
                  % (got, n, stale, NOTE if stale else 'first read, nothing to explain'))
            return 0
        stale += 1
        if n < a.tries:
            time.sleep(a.interval)
    print('STILL STALE after %d check(s): the live stamp is not %s. %s. If it is still not %s a '
          'minute later, the push did not reach Pages.' % (a.tries, want, NOTE, want), file=sys.stderr)
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
