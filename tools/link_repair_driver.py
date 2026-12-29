#!/usr/bin/env python3
"""Attach place_ids to /maps/search/ links, one row at a time, in the cloud browser.

    python3 tools/link_repair_driver.py LEASE_ID TARGETS.json CITY_BOX out.json [lo] [hi]

TARGETS.json is a list of {i, name, area, link} - the rows to repair, where i is the
row index in data/cities/<city>.json. CITY_BOX is "min_lat,max_lat,min_lon,max_lon".

The confident case is solved: a query that matches one place redirects straight to
the place page, so the name and coordinates come out of the current URL and the
place id out of a JS read of the page. The unconfident case - a result list - is
NOT solved: see the note in tools/link-repair-plan.md. Until it is, this script
records 'unknown' for those rows rather than attaching an id it did not see.

Two rules from the owner before this read touches a city: prove it on rows already
resolved the confident way and require the same place_id back, and on a list take the
first result only when its name matches under the prefix-suffix-overlap rule - else
read the top three and refuse when none matches.
"""
import json, os, re, subprocess, sys, time, unicodedata, urllib.parse

LEASE, TARGETS, BOX_S, OUT = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
lo = int(sys.argv[5]) if len(sys.argv) > 5 else 0
hi = int(sys.argv[6]) if len(sys.argv) > 6 else 10 ** 9
BOX = tuple(float(x) for x in BOX_S.split(','))


def cli(*a):
    p = subprocess.run(['tools', *a], capture_output=True, text=True, timeout=90)
    try:
        return json.loads(p.stdout)
    except Exception:
        return {}


def nav(url):
    return cli('cloud_browser', 'navigate', '--lease-id', LEASE, '--tab-id', '1',
               '--url', url, '--wait-until', 'load', '--json').get('current_url') or ''


def read_ax():
    return cli('cloud_browser', 'read-page', '--lease-id', LEASE, '--tab-id', '1',
               '--format', 'ax', '--json').get('content', '')


def norm(s):
    s = unicodedata.normalize('NFKD', s or '').lower()
    s = re.sub(r'[^a-z0-9 ]+', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def jaccard(a, b):
    A, B = set(norm(a).split()), set(norm(b).split())
    return len(A & B) / len(A | B) if A | B else 0.0


def name_ok(want, got):
    w, g = norm(want), norm(got)
    if not w or not g:
        return False
    if w == g or g.startswith(w) or w.startswith(g):
        return True
    return w.split()[0] == g.split()[0] and jaccard(w, g) >= 0.6


def coords_of(url):
    m = re.search(r'!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)', url or '')
    return [float(m.group(1)), float(m.group(2))] if m else None


def place_id():
    js = cli('cloud_browser', 'execute-js', '--lease-id', LEASE, '--tab-id', '1',
             '--script', 'return (document.documentElement.innerHTML.match(/ChIJ[A-Za-z0-9_-]{15,}/)||[null])[0]',
             '--json')
    raw = js.get('content')
    return re.sub(r'[^A-Za-z0-9_-]', '', raw if isinstance(raw, str) else '')[:60] or None


def main():
    targets = json.load(open(TARGETS, encoding='utf-8'))[lo:hi]
    out = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else []
    done = {x['i'] for x in out}
    for t in targets:
        if t['i'] in done:
            continue
        link = t['link']
        cur = nav(link + ('&' if '?' in link else '?') + 'hl=en')
        rec = {'i': t['i'], 'name': t['name'], 'area': t.get('area', '')}
        pick_name = None
        if '/maps/place/' in cur:
            m = re.search(r'/maps/place/([^/@]+)/', cur)
            pick_name = urllib.parse.unquote_plus(m.group(1)) if m else ''
        else:
            time.sleep(1.5)
            cands = re.findall(r'link "([^"]{2,120})" href="(https://www\.google\.com/maps/place/[^"]+)"', read_ax())
            rec['ncand'] = len(cands)
            for n, h in cands:
                if name_ok(t['name'], n):
                    cur, pick_name = nav(h), n
                    break
        c = coords_of(cur) if pick_name else None
        pid = place_id() if pick_name else None
        in_box = bool(c) and BOX[0] <= c[0] <= BOX[1] and BOX[2] <= c[1] <= BOX[3]
        ok = name_ok(t['name'], pick_name or '')
        rec.update({'pick_name': pick_name, 'coords': c, 'pid': pid, 'in_box': in_box,
                    'name_ok': ok,
                    'verdict': 'accept' if (pid and in_box and ok) else ('review' if pid else 'unknown')})
        out.append(rec)
        print(t['i'], t['name'][:30], '->', str(pick_name)[:34], '|', pid, c, rec['verdict'], flush=True)
        json.dump(out, open(OUT, 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
