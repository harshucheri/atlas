"""Download a venue's District menu pages so they can be read as images."""
import json, os, re, subprocess, sys
sys.path.insert(0, '/tmp/menu')
import district

def slug(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')

def link_for(city, name):
    out = subprocess.run(['git', '-C', '/tmp/atlasrepo', 'show', 'origin/main:data/cities/%s.json' % city],
                         capture_output=True, text=True).stdout
    for r in json.loads(out):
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
