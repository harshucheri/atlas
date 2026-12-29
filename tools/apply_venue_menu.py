import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
patch_path = sys.argv[1]
apply = '--apply' in sys.argv

patch = json.load(open(patch_path, encoding='utf-8'))
city = patch['city']
venue = patch['venue']
idx_hint = (patch.get('venue_key') or {}).get('index')

city_path = os.path.join(REPO, 'data', 'cities', city + '.json')
raw = open(city_path, encoding='utf-8').read()
doc = json.loads(raw)
rows = doc['rows'] if isinstance(doc, dict) else doc


def layouts(d):
    # Six shapes, not four: row-per-line and compact each with or without a
    # trailing newline, and indent 1 or 2 each with or without one. Toronto and
    # Mumbai are indent 1 with no newline; Delhi is indent 1 with one.
    out = []
    if isinstance(d, list):
        body = '[' + ',\n'.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in d) + ']'
        for tail in ('', '\n'):
            out.append(('rowperline' + ('_nl' if tail else ''), body + tail))
    flat = json.dumps(d, ensure_ascii=False, separators=(',', ':'))
    for tail in ('', '\n'):
        out.append(('compact' + ('_nl' if tail else ''), flat + tail))
    for ind in (1, 2):
        for tail in ('', '\n'):
            out.append(('indent%d%s' % (ind, '_nl' if tail else ''), json.dumps(d, ensure_ascii=False, indent=ind) + tail))
    return out


dump = None
for name, text in layouts(doc):
    if text == raw:
        tail = '\n' if name.endswith('_nl') else ''
        if name.startswith('rowperline'):
            dump = lambda d, tail=tail: '[' + ',\n'.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in d) + ']' + tail
        elif name.startswith('compact'):
            dump = lambda d, tail=tail: json.dumps(d, ensure_ascii=False, separators=(',', ':')) + tail
        else:
            ind = int(name[6])
            dump = lambda d, ind=ind, tail=tail: json.dumps(d, ensure_ascii=False, indent=ind) + tail
        print('layout:', name)
        break
if dump is None:
    print('LAYOUT NOT REPRODUCED - refusing', file=sys.stderr)
    sys.exit(2)

matches = [i for i, r in enumerate(rows) if r.get('name') == venue]
print('rows named %r: %d' % (venue, len(matches)))
if len(matches) != 1:
    print('REFUSING: need exactly one row by exact name', file=sys.stderr)
    sys.exit(3)
idx = matches[0]
if idx_hint is not None and idx_hint != idx:
    print('note: patch index %r, name match %r - the name wins' % (idx_hint, idx))
row = rows[idx]
old_items = len(row.get('menu') or [])
print('row %d %s: stored items %d' % (idx, row['name'], old_items))

items = []
for e in patch['rows']:
    veg = str(e.get('veg') or '').strip().lower()
    items.append({'item': e['dish'], 'dish': e['dish'], 'price': e['price'],
                  'currency': e.get('currency') or 'INR',
                  'veg': veg or 'unknown',
                  'veg_source': str(e.get('veg_source') or ''),
                  'sec': e.get('sec'), 'page': e.get('page_index')})
marks = {'printed': sum(1 for i in items if i['veg_source'] == 'printed'),
         'guessed': sum(1 for i in items if i['veg_source'] == 'guessed'),
         'unknown': sum(1 for i in items if i['veg_source'] in ('', 'none'))}
print('items %d, marks %s' % (len(items), json.dumps(marks)))
print('sections %s' % json.dumps({s: sum(1 for i in items if i['sec'] == s) for s in {i['sec'] for i in items}}))

if not apply:
    print('dry run; pass --apply to write')
    sys.exit(0)

row['menu'] = items
row['menu_marks'] = marks
row['menu_checked'] = '2026-12-29'
# 29 Dec, Main's ruling: has_menu 1 means the venue has a menu in either form,
# 0 means it has none. A venue we just wrote a menu for has one.
row['has_menu'] = 1
open(city_path, 'w', encoding='utf-8').write(dump(doc))
mp = os.path.join(REPO, 'data', 'menus', city, str(idx) + '.json')
os.makedirs(os.path.dirname(mp), exist_ok=True)
open(mp, 'w', encoding='utf-8').write(json.dumps(items, ensure_ascii=False, indent=0) + '\n')
pr = os.path.join(REPO, 'tools', 'menu', 'pagereads', city,
                  venue.lower().replace(' ', '-').replace('&', 'and')[:60] + '.json')
os.makedirs(os.path.dirname(pr), exist_ok=True)
json.dump(patch, open(pr, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
open(pr, 'a', encoding='utf-8').write('\n')
print('wrote %s (%d items) and %s' % (mp, len(json.load(open(mp))), pr))
