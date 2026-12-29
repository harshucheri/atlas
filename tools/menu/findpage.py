"""OCR each downloaded page and say which page carries a given dish name."""
import sys, re, glob
sys.path.insert(0,'/tmp/menu')
import district, fetchpages

def main(city, name, needle):
    link, rows = fetchpages.link_for(city, name)
    mp = district.menu_pages(link)
    n = 0; hits = []
    for sec in (mp or {}).get('sections', []):
        for u in sec['pages']:
            n += 1
            t = district.ocr(u) or ''
            if needle.lower() in t.lower():
                lines = [l for l in t.splitlines() if needle.lower() in l.lower()]
                hits.append((n, sec['title'], lines[:3]))
    print('%-24s pages=%d  needle=%r  hits=%s' % (name, n, needle, [(h[0], h[1], h[2]) for h in hits][:4]))

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3])
