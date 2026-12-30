"""The two halves of the menu key must agree to the character.

    python3 tests/menu_key_check.py

The app fetches data/menus/<city>/<menuKey(row)>.json. The build writes that file
from tools/menukey.py and the page asks for it with the JavaScript in app.js (kept
here as tools/menukey.js so it can be run). One character of disagreement and
every menu 404s while the files sit on disk looking correct, so this check runs
both over every menu-carrying row in the tree and fails on the first difference.

Exits 0 when every key matches, 1 otherwise. Needs node on PATH.
"""

import glob
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, 'tools'))
from menukey import menu_key  # noqa: E402

SKIP = ('index.json', 'search.json', 'suggest.json', 'geo.json',
        'url-only.json', 'url-only-sources.json')
JS = os.path.join(REPO, 'tools', 'menukey.js')


def links():
    """Every link a menu-carrying row carries, and the city it is in."""
    out = []
    for path in sorted(glob.glob(os.path.join(REPO, 'data', 'cities', '*.json'))):
        base = os.path.basename(path)
        if base in SKIP:
            continue
        try:
            doc = json.load(open(path, encoding='utf-8'))
        except (OSError, ValueError):
            continue
        rows = doc.get('rows') if isinstance(doc, dict) else doc
        if not isinstance(rows, list):
            continue
        slug = base[:-5]
        present = set()
        d = os.path.join(REPO, 'data', 'menus', slug)
        if os.path.isdir(d):
            present = set(f for f in os.listdir(d) if f.endswith('.json'))
        for pos, row in enumerate(rows):
            if not isinstance(row, dict):
                continue
            m = row.get('menu')
            if (isinstance(m, list) and m) or row.get('has_menu') or (str(pos) + '.json') in present:
                out.append({'city': slug, 'pos': pos, 'link': row.get('link') or '',
                            'name': row.get('name') or ''})
    return out


def main():
    rows = links()
    with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8') as fh:
        json.dump(rows, fh)
        tmp = fh.name
    script = (
        'const {menuKey} = require(%s);'
        'const rows = require(%s);'
        'process.stdout.write(JSON.stringify(rows.map(r => menuKey(r))));'
        % (json.dumps(JS), json.dumps(tmp))
    )
    try:
        got = subprocess.run(['node', '-e', script], capture_output=True, text=True)
    except FileNotFoundError:
        print('node is not on PATH; the JavaScript half was not checked', file=sys.stderr)
        return 2
    finally:
        os.unlink(tmp)
    if got.returncode != 0:
        print(got.stderr.strip(), file=sys.stderr)
        return 2
    js = json.loads(got.stdout)
    bad = []
    for row, j in zip(rows, js):
        p = menu_key(row)
        if p != j:
            bad.append((row['city'], row['pos'], row['name'], p, j))
    if bad:
        print('menu key: %d of %d rows disagree between Python and JavaScript' % (len(bad), len(rows)))
        for b in bad[:20]:
            print('  %s row %d %r python %r js %r' % b)
        return 1
    keys = {}
    for row, j in zip(rows, js):
        keys.setdefault(row['city'], []).append(j)
    dupes = [(c, len(k), len(set(k))) for c, k in keys.items() if len(k) != len(set(k))]
    if dupes:
        print('menu key: keys are not unique inside a city: %s' % dupes)
        return 1
    print('menu key: %d rows, python and javascript agree on every one, no key repeats inside a city'
          % len(rows))
    return 0


if __name__ == '__main__':
    sys.exit(main())
