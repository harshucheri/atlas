import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
city = sys.argv[1]
patch_path = sys.argv[2]
path = f'{REPO}/data/cities/{city}.json'
doc, rows, dump, shape = cityfile.load(path)
print('layout:', shape)

patch = json.load(open(patch_path, encoding='utf-8'))
resolved = patch['resolved']
changed = 0
refused = []
wrote_place = wrote_addr = 0
for e in resolved:
    i = e['row']
    if not (0 <= i < len(rows)):
        refused.append((i, e['name'], 'row index out of range'))
        continue
    r = rows[i]
    if r.get('name') != e['name']:
        refused.append((i, e['name'], 'row name is %r' % r.get('name')))
        continue
    if r.get('link') != e['old_link']:
        refused.append((i, e['name'], 'row link is not the patch old_link'))
        continue
    pl = e['place_link']
    if '/maps/place/' not in pl:
        refused.append((i, e['name'], 'place_link is not a place page'))
        continue
    before = json.dumps(r, sort_keys=True)
    r['place_link'] = pl
    wrote_place += 1
    ac = None
    for k in ('address_city_matches_name', 'address_names_other_city'):
        v = e.get(k)
        if isinstance(v, dict) and v.get('city'):
            ac = v['city']
    if ac:
        r['address_city'] = ac
        wrote_addr += 1
    # 29 Dec: the resolver now states how far a resolved row sits from its city
    # centre. Keep it on the row - it is what makes a wide box visible.
    if e.get('km_from_city_centre') is not None:
        r['km_from_city_centre'] = e['km_from_city_centre']
    if json.dumps(r, sort_keys=True) != before:
        changed += 1

print('%s: resolved %d, place_link %d, address_city %d, rows changed %d, refusals %d'
      % (city, len(resolved), wrote_place, wrote_addr, changed, len(refused)))
for x in refused:
    print('  REFUSED row %s %s - %s' % x)
if refused or changed != len(resolved):
    print('REFUSING TO WRITE', file=sys.stderr)
    sys.exit(3)
cityfile.write(path, doc, dump, expected=len(resolved), changed=changed)
print('written')
