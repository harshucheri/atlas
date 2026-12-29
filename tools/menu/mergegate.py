"""Merge gate: a menu may be merged only after its page has been read as an image.

Main's ruling, 29 Dec: the two-column check goes in front of the merge, not behind
it. A venue whose page prints a second price column (loyalty points, another
currency, glass/bottle, per-portion) is refused at merge and recorded with that
reason. The glyph fusion can be found after the fact by its signature; the layout
case cannot, so the only reliable place to catch it is here.

A page read is on record when tools/menu/pagereads/<city>/<slug>.json exists and
names the column layout it actually saw. The gate trusts the record; it does not
invent one. Reading the page and writing the record is the work.

Usage: python3 mergegate.py <city> <venue name> [<venue name> ...]
Exit 0 when every venue passes, 1 when any is refused.
"""
import datetime, json, os, re, sys

LAYOUTS = {
    'single': 'one price column',
    'glass-bottle': 'two columns, glass and bottle - matched column by column',
    'inr-points': 'two columns, INR and loyalty points - REFUSED, the read crosses them',
    'crossed': 'two columns of separate sections read across the gutter - REFUSED, names and prices come from different items',
    'side-by-side-sections': 'two sections side by side, each column read on its own and matched to its own prices',
    'unknown': 'column layout not established - REFUSED',
    'legacy': 'read before this gate existed; the page was read and matched, the layout was not recorded at the time',
}

REPO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)))

def read_dir(city):
    for d in (os.path.join(REPO_DIR, 'pagereads', city), '/tmp/menu/pagereads/%s' % city):
        if os.path.isdir(d):
            return d
    return os.path.join(REPO_DIR, 'pagereads', city)

def refusal_path(city):
    return os.path.join(REPO_DIR, 'refusals-%s.json' % city)

def menu_rows(city, name):
    """How many rows the live city file carries for this venue. Main, 29 Dec: a
    read that certifies seventeen dishes out of a hundred and fifty-two must not
    hand its certification to the rest, so the gate needs the size of the menu it
    is passing."""
    import subprocess
    rows = None
    for repo in ('/tmp/atlasrepo', '/tmp/atlasmenu'):
        try:
            out = subprocess.run(['git', '-C', repo, 'show', 'origin/main:data/cities/%s.json' % city],
                                 capture_output=True, text=True, timeout=20).stdout
            if out:
                rows = json.loads(out); break
        except Exception:
            pass
    if rows is None:
        for path in (os.path.join(REPO_DIR, '..', '..', 'data', 'cities', '%s.json' % city),
                     '/tmp/atlasrepo/data/cities/%s.json' % city):
            if os.path.exists(path):
                try:
                    rows = json.load(open(path)); break
                except Exception:
                    pass
    if rows is None:
        return None
    for r in rows:
        if isinstance(r, dict) and (r.get('name') or '').strip() == name.strip():
            m = r.get('menu')
            return len(m) if isinstance(m, list) else 0
    return None

def slug(name):
    return re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')

def check(city, name):
    p = os.path.join(read_dir(city), '%s.json' % slug(name))
    if not os.path.exists(p):
        return False, 'no page read on record - read the pages as images before merging'
    try:
        rec = json.load(open(p))
    except Exception as e:
        return False, 'page read record unreadable: %s' % e
    layout = rec.get('layout')
    if layout not in LAYOUTS:
        return False, 'page read record names no known layout (%r) - REFUSED' % layout
    if layout in ('inr-points', 'crossed', 'unknown'):
        return False, '%s: %s' % (LAYOUTS[layout], rec.get('evidence', '')[:160])
    if not rec.get('images'):
        return False, 'page read record names no page image - a read without an image is not a read'
    if not rec.get('dishes_matched'):
        return False, 'page read record matches no dishes and prices'
    covered = rec.get('dishes_matched') or 0
    total = menu_rows(city, name)
    if total is None:
        return True, '%s, %d dishes matched against %d page images; menu size unknown, coverage not stated' % (
            LAYOUTS[layout], covered, len(rec['images']))
    if total == 0:
        return True, '%s, %d dishes matched against %d page images; no live menu yet, so nothing inherits the read' % (
            LAYOUTS[layout], covered, len(rec['images']))
    frac = covered / float(total)
    if covered >= total:
        return True, 'FULL: %s, %d of %d rows covered against %d page images' % (
            LAYOUTS[layout], covered, total, len(rec['images']))
    return True, 'PARTLY VERIFIED: %s, %d of %d rows covered (%.0f%%); the rest inherit nothing' % (
        LAYOUTS[layout], covered, total, frac * 100)

def record_refusal(city, name, why):
    """Main, 29 Dec: when the gate refuses a venue, the refusal and its reason stay
    with the venue, so the next person sees why it has no menu instead of
    discovering it again."""
    path = refusal_path(city)
    try:
        led = json.load(open(path))
    except Exception:
        led = {'city': city, 'note': 'Venues the merge gate refused, with the reason. A venue here has no menu because it did not pass the gate; the reason says which check failed and on what evidence.', 'venues': []}
    for v in led['venues']:
        if v['venue'] == name:
            v['reason'] = why
            v['last_refused'] = datetime.date.today().isoformat()
            break
    else:
        led['venues'].append({'venue': name, 'reason': why, 'first_refused': datetime.date.today().isoformat(), 'last_refused': datetime.date.today().isoformat()})
    json.dump(led, open(path, 'w'), indent=1)

def main(argv):
    city, names = argv[1], argv[2:]
    bad = 0
    for n in names:
        ok, why = check(city, n)
        print('%-4s %-34s %s' % ('PASS' if ok else 'REFUSE', n[:34], why))
        if not ok:
            record_refusal(city, n, why)
        bad += 0 if ok else 1
    print('\n%d venue(s) checked, %d refused' % (len(names), bad))
    return 0 if bad == 0 else 1

if __name__ == '__main__':
    sys.exit(main(sys.argv))
