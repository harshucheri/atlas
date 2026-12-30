import json, os, subprocess, sys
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
apply = '--apply' in sys.argv

# 30 Dec: a patch is cut against a commit and main moves under it. Two cities' worth of rows
# shifted tonight, so before anything is written the city file at the patch's own sha has to
# agree with the file in front of us: same number of rows, and the row at each patched index
# carrying the name the patch expects. The per-row name check below would catch a moved row
# one at a time; this catches it once, before a single write, and says which sha it compared.
# 30 Dec: six patches from yesterday sit on disk superseded by the regenerated set. A patch cut
# at an older sha can still pass a row-count check when its city has not changed since, so the
# manifest is the authority: when one is supplied, this patch has to be named in it and its sha
# has to be the manifest's. Without a manifest the patch's own sha is the only thing checked,
# and the run says so.
_manifest_path = None
for _i, _a in enumerate(sys.argv):
    if _a == '--manifest' and _i + 1 < len(sys.argv):
        _manifest_path = sys.argv[_i + 1]
if _manifest_path:
    _m = json.load(open(_manifest_path, encoding='utf-8'))
    _msha = (_m.get('sha') or '').strip()
    import re as _re

    def _stem(n):
        return _re.sub(r'-[0-9a-f]{8}\.json$', '.json', n or '')

    _names = {_stem(f.get('file')) for f in (_m.get('files') or [])}
    _base = os.path.basename(patch_path)
    if _stem(_base) not in _names:
        print('REFUSING: %s is not named in the manifest %s - it is not the patch this delivery '
              'ships' % (_base, os.path.basename(_manifest_path)), file=sys.stderr)
        sys.exit(3)
    if _msha and not (patch.get('sha') or '').startswith(_msha[:7]):
        print('REFUSING: the manifest is cut at %s and this patch says %s'
              % (_msha[:9], (patch.get('sha') or 'nothing')[:9]), file=sys.stderr)
        sys.exit(3)
    print('manifest %s names this patch at %s' % (os.path.basename(_manifest_path), _msha[:9]))
else:
    print('no manifest supplied: checking this patch against its own sha only')

_sha = (patch.get('sha') or '').strip()
if _sha:
    try:
        _old = json.loads(subprocess.check_output(['git', '-C', REPO, 'show', '%s:data/cities/%s.json' % (_sha, city)]))
    except Exception as exc:
        print('REFUSING: cannot read %s at the patch sha %s: %s' % (city, _sha[:9], exc), file=sys.stderr)
        sys.exit(3)
    _oldrows = _old['rows'] if isinstance(_old, dict) else _old
    if len(_oldrows) != len(rows):
        print('REFUSING: %s had %d rows at %s and has %d now - re-cut the patch against current main'
              % (city, len(_oldrows), _sha[:9], len(rows)), file=sys.stderr)
        sys.exit(3)
    _moved = []
    for e in resolved:
        i = e['row']
        if not (0 <= i < len(_oldrows)):
            _moved.append('%s (index %d did not exist at the cut)' % (e['name'], i))
        elif _oldrows[i].get('name') != e['name']:
            _moved.append('%s (index %d held %r at the cut)' % (e['name'], i, _oldrows[i].get('name')))
    if _moved:
        for m in _moved[:10]:
            print('REFUSING: row moved since the patch was cut: %s' % m, file=sys.stderr)
        print('REFUSING: %d row(s) no longer sit where the patch expects them at %s; nothing was written'
              % (len(_moved), _sha[:9]), file=sys.stderr)
        sys.exit(3)
    print('patch cut from %s; %s still has its %d rows and every patched index holds its row'
          % (_sha[:9], city, len(rows)))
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
if not apply:
    print('dry run; nothing written')
    sys.exit(0)
cityfile.write(path, doc, dump, expected=len(resolved), changed=changed)
print('written')
