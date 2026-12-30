"""Does the icon-run cause touch what is live?

Main, 29 Dec: the icon block sits where the price should be, so it does not
produce a plausible number at the edge of the band, it produces a number from a
different part of the page. Before anything else, find out whether the live menus
carry it.

The test is a masked re-read of the page that carries the suspect row. Masking
paints out the veg / non-veg blocks before OCR, so if a stored 3000 comes from an
icon run the masked read returns the real price (695). If the masked read still
returns 3xxx, the cause is the rupee sign and not the icon.

Usage: python3 audit_icons.py <city> [<city> ...]
"""
import json, os, re, subprocess, sys, tempfile
sys.path.insert(0, '/tmp/menu')
import district, mask_icons

_HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OCR = (os.path.join(_HERE, 'tools', 'district_ocr.py')
       if os.path.exists(os.path.join(_HERE, 'tools', 'district_ocr.py'))
       else '/tmp/atlasrepo/tools/district_ocr.py')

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

def city_rows(city):
    return _repo_rows(city)

def norm(s):
    return re.sub(r'[^a-z0-9 ]', ' ', (s or '').lower()).split()

def parse_masked(img_path):
    tmp = tempfile.mkdtemp()
    out = os.path.join(tmp, 'masked.jpeg')
    mask_icons.mask_and_classify(img_path, save=out)
    if not os.path.exists(out):
        return []
    r = subprocess.run(['python3', OCR, out], capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except Exception:
        return []

def audit(city, venues, done, budget):
    import time
    t0 = time.time()
    rows = city_rows(city)
    results = []
    for name, suspect in venues:
        if (city, name) in done:
            continue
        if time.time() - t0 > budget:
            print('budget reached, resume later'); break
        rec = next((r for r in rows if isinstance(r, dict) and (r.get('name') or '').strip() == name), None)
        if not rec:
            results.append({'venue': name, 'status': 'not in city file'}); continue
        menu = rec.get('menu') or []
        band = [d for d in menu if isinstance(d.get('price'), int) and 3000 <= d['price'] <= 3999]
        if not band:
            continue
        link = rec.get('link')
        mp = district.menu_pages(link) if link else None
        pages = [(sec['title'], u) for sec in (mp or {}).get('sections', []) for u in sec['pages']]
        for d in band:
            toks = [w for w in norm(d['dish']) if len(w) >= 6]
            if not toks:
                toks = [w for w in norm(d['dish']) if len(w) >= 5]
            key = toks[:2] if toks else norm(d['dish'])[:2]
            found = None
            for title, u in pages:
                t = district.ocr(u) or ''
                tl = norm(t)
                if key and any(w in tl for w in key):
                    found = (title, u); break
            if not found:
                results.append({'venue': name, 'dish': d['dish'], 'live': d['price'], 'status': 'page not located'})
                continue
            title, u = found
            b = district.fetch(u)
            tmpd = tempfile.mkdtemp(); ip = os.path.join(tmpd, 'p.jpeg'); open(ip, 'wb').write(b)
            items = parse_masked(ip)
            cand = [it for it in items if any(w in norm(it.get('name')) for w in key)]
            masked_price = cand[0]['price'] if cand else None
            verdict = 'unknown'
            if masked_price is not None:
                verdict = 'ICON - masked read gives %d' % masked_price if masked_price != d['price'] else 'same after masking - not the icon'
            results.append({'venue': name, 'dish': d['dish'], 'live': d['price'],
                            'masked': masked_price, 'section': title, 'verdict': verdict})
    return results

def main(cities):
    allres = []
    for city in cities:
        # shipped eight (delhi) plus every flagged venue in this city
        venues = []
        try:
            fl = json.load(open('/tmp/menu/flags-%s.json' % city))
            venues += [(v['venue'], True) for v in fl.get('venues', [])]
        except Exception:
            pass
        if city == 'delhi':
            venues += [(n, False) for n in ('Too Mikkii Tapas', 'Dana Choga', 'Cafe De Flora', 'Indian Accent',
                                            'Guppy', 'Nanking', 'Ivorry Cafe & Bar')]
        done = set()
        try:
            for r in json.load(open('/tmp/menu/icon-audit.json')):
                done.add((r.get('city'), r['venue']))
        except Exception:
            pass
        res = audit(city, venues, done, float(os.environ.get('BUDGET', '95')))
        for r in res:
            r['city'] = city
        allres += res
        print('%s: %d rows checked' % (city, len(res)))
        for r in res:
            print('   %-30s %-34s live=%-5s masked=%-5s %s' % (
                str(r['venue'])[:30], str(r.get('dish'))[:34], r.get('live'), r.get('masked'), r.get('verdict') or r.get('status')))
        prev = []
        try:
            prev = json.load(open('/tmp/menu/icon-audit.json'))
        except Exception:
            pass
        seen = {(r.get('city'), r['venue'], r.get('dish')) for r in allres}
        merged = allres + [r for r in prev if (r.get('city'), r['venue'], r.get('dish')) not in seen]
        json.dump(merged, open('/tmp/menu/icon-audit.json', 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1:] or ['delhi'])
