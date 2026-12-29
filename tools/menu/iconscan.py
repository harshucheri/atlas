"""Icon-signature scan: does a venue's pages show the icon block read as characters?

The signature is a token no price could be: SOO for 500, 3O@ for 300, O0O for
000, as seen on Olive Garden page 8. A page carrying it had its icon block read
as the price, so its prices are not to be trusted.

This is a rate, not a verdict: it catches blending into nonsense, not blending
into a plausible number. Report it as pages-flagged of pages-scanned.

Usage: BUDGET=90 python3 iconscan.py <city> [<city> ...]
"""
import json, os, re, sys, time
sys.path.insert(0, '/tmp/menu')
import district, fetchpages

JUNK = re.compile(r'\b(?:SOO|3O@|O0O|30@|3OO|OO0|S0O)\b')
STATE = '/tmp/menu/icon-scan.json'

def load():
    try: return json.load(open(STATE))
    except Exception: return {'venues': {}, 'pages': 0, 'flagged_pages': 0}

def save(st):
    json.dump(st, open(STATE, 'w'), indent=1)

def main(cities):
    st = load()
    budget = float(os.environ.get('BUDGET', '90'))
    t0 = time.time()
    for city in cities:
        try:
            fl = json.load(open('/tmp/menu/flags-%s.json' % city))
        except Exception:
            continue
        for v in fl.get('venues', []):
            name = v['venue']
            key = '%s|%s' % (city, name)
            if key in st['venues']:
                continue
            if time.time() - t0 > budget:
                print('budget reached'); save(st); return
            link, _ = fetchpages.link_for(city, name)
            if not link:
                st['venues'][key] = {'pages': 0, 'flagged': [], 'why': 'no link'}; save(st); continue
            mp = district.menu_pages(link)
            pages = [u for s in (mp or {}).get('sections', []) for u in s['pages']]
            flagged = []
            for i, u in enumerate(pages, 1):
                txt = district.ocr(u) or ''
                # a volume header read as digits is not an icon: "500 ML" OCRs as
                # "SOO ML" and "300 ML" as "3OO ML", which is the same token the
                # icon block produces. Exclude any hit on a line that says ML.
                n = 0
                for line in txt.splitlines():
                    if JUNK.search(line) and not re.search(r'\bM\s?L\b', line, re.I):
                        n += 1
                if n:
                    flagged.append(i)
            st['venues'][key] = {'pages': len(pages), 'flagged': flagged}
            st['pages'] += len(pages)
            st['flagged_pages'] += len(flagged)
            save(st)
            print('%-30s %-26s pages=%2d flagged=%s' % (city, name[:26], len(pages), flagged[:6]))
    save(st)
    print('TOTAL pages=%d flagged_pages=%d venues_scanned=%d' % (st['pages'], st['flagged_pages'], len(st['venues'])))

if __name__ == '__main__':
    main(sys.argv[1:] or ['delhi'])
