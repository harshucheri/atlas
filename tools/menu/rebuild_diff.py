"""Rebuild a venue's menu from its pages with the icon block masked, then diff it
against what is live.

This is the test the earlier word-matching audit failed: the masked read is built
into a menu first, and only then compared with the live rows, name against name,
so a shared word cannot pass for a match.

Usage: python3 rebuild_diff.py <city> "<venue>" [<venue> ...]
"""
import difflib, json, os, re, subprocess, sys, tempfile
sys.path.insert(0, '/tmp/menu')
import district, mask_icons, fetchpages

_HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OCR = (os.path.join(_HERE, 'tools', 'district_ocr.py')
       if os.path.exists(os.path.join(_HERE, 'tools', 'district_ocr.py'))
       else '/tmp/atlasrepo/tools/district_ocr.py')
CACHE = '/tmp/menu/rebuild-cache'

def _repo_rows(city):
    """The city file, from this repo first and the lane's clone second.

    These tools used to read only /tmp/atlasrepo. Where that path does not exist,
    git returns nothing, and a caller that turned nothing into [] reported a clean
    zero for a file it never read - the same fault that made wrapcheck print
    "0 candidate rows in 0 venues". A city file that cannot be read is a refusal.
    """
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    for path in (os.path.join(here, 'data', 'cities', '%s.json' % city),
                 '/tmp/atlasrepo/data/cities/%s.json' % city):
        if os.path.exists(path):
            doc = json.load(open(path, encoding='utf-8'))
            rows = doc['rows'] if isinstance(doc, dict) else doc
            if rows:
                return rows
    raise SystemExit('%s: no city file found in this repo or the lane clone - refusing to report zero'
                     % city)


def norm(s):
    return re.sub(r'[^a-z0-9]+', ' ', (s or '').lower()).strip()

def masked_items(img_bytes, tag):
    os.makedirs(CACHE, exist_ok=True)
    ip = os.path.join(CACHE, tag + '.jpeg')
    mp = os.path.join(CACHE, tag + '-masked.jpeg')
    if not os.path.exists(mp):
        open(ip, 'wb').write(img_bytes)
        mask_icons.mask_and_classify(ip, save=mp)
    r = subprocess.run(['python3', OCR, mp], capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except Exception:
        return []

def rebuild(city, name, max_pages=40):
    link, rows = fetchpages.link_for(city, name)
    if not link:
        return None
    mp = district.menu_pages(link)
    items = []
    n = 0
    for sec in (mp or {}).get('sections', []):
        for u in sec['pages']:
            n += 1
            if n > max_pages:
                break
            b = district.fetch(u)
            if not b:
                continue
            tag = '%s_%s_p%d' % (city, re.sub(r'[^a-z0-9]+', '-', name.lower()), n)
            for it in masked_items(b, tag):
                items.append({'name': it.get('name'), 'price': it.get('price'), 'mark': it.get('mark'),
                              'sec': sec.get('title'), 'page': n})
    return {'pages': n, 'items': items, 'rows': rows}

def diff(city, name):
    live_rows = fetchpages.link_for(city, name)
    out = rebuild(city, name)
    if not out:
        print('%-30s no District link' % name); return
    rec = next((r for r in _repo_rows(city) if isinstance(r, dict) and (r.get('name') or '').strip() == name), None)
    menu = (rec or {}).get('menu') or []
    names = [norm(i['name']) for i in out['items'] if i.get('name')]
    same = diffp = missing = 0
    changes = []
    for d in menu:
        k = norm(d['dish'])
        best = None; bs = 0.0
        for idx, nm in enumerate(names):
            s = difflib.SequenceMatcher(None, k, nm).ratio()
            if s > bs:
                bs, best = s, idx
        if best is None or bs < 0.86:
            missing += 1; continue
        cand = [i for i in out['items'] if i.get('name') and norm(i['name']) == names[best]]
        price = cand[0]['price'] if cand else None
        if price == d['price']:
            same += 1
        else:
            diffp += 1
            changes.append({'live_name': d['dish'], 'live': d['price'], 'page_name': cand[0]['name'] if cand else None,
                            'page_price': price, 'page': cand[0]['page'] if cand else None, 'score': round(bs, 2)})
    print('%-30s pages=%d items=%d | live=%d same=%d differ=%d not-found=%d' % (
        name, out['pages'], len(out['items']), len(menu), same, diffp, missing))
    for c in changes[:12]:
        print('    %-38s live=%-5s page=%-5s p%s  %s' % (str(c['live_name'])[:38], c['live'], c['page_price'], c['page'], str(c['page_name'])[:34]))
    json.dump({'venue': name, 'city': city, 'pages': out['pages'], 'live': len(menu), 'same': same,
               'differ': diffp, 'missing': missing, 'changes': changes},
              open('/tmp/menu/rebuild-%s.json' % re.sub(r'[^a-z0-9]+', '-', name.lower()), 'w'), indent=1)

if __name__ == '__main__':
    city = sys.argv[1]
    for name in sys.argv[2:]:
        diff(city, name)
