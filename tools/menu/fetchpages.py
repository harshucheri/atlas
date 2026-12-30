"""Download a venue's District menu pages so they can be read as images."""
import json, os, re, subprocess, sys
sys.path.insert(0, '/tmp/menu')
import district

def slug(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')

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

def link_for(city, name):
    for r in _repo_rows(city):
        if isinstance(r, dict) and (r.get('name') or '').strip().lower() == name.strip().lower():
            return r.get('link'), len(r.get('menu') or [])
    return None, 0

def main(city, names):
    for name in names:
        link, rows = link_for(city, name)
        if not link:
            print('%-26s no District link in the city file' % name); continue
        mp = district.menu_pages(link)
        if not mp or not mp.get('sections'):
            print('%-26s no menu images (%s)' % (name, (mp or {}).get('updated', 'no page'))); continue
        paths = []
        n = 0
        for sec in mp['sections']:
            for u in sec['pages']:
                n += 1
                b = district.fetch(u)
                if not b:
                    continue
                p = '/tmp/menu/probe/%s_p%d.jpeg' % (slug(name), n)
                open(p, 'wb').write(b)
                paths.append((n, sec['title'], p))
        print('%-26s %d live rows, %d sections, %d pages downloaded, updated %s' % (
            name, rows, len(mp['sections']), len(paths), mp.get('updated')))
        for n, t, p in paths:
            print('    p%-3d %-28s %s' % (n, str(t)[:28], p))

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2:])
