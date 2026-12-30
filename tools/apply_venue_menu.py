import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from menukey import menu_key  # the file is named for the row's key, not its position

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
patch_path = sys.argv[1]
apply = '--apply' in sys.argv

# An applier that reports on a tree it did not read is the same failure as one that runs
# clean on zero rows. The menu lane's first --apply ran against a stale working tree and
# mis-reported, so every run now prints the commit it is actually standing on, next to the
# sha the patch was cut from.
try:
    import subprocess
    _HEAD = subprocess.check_output(['git', '-C', REPO, 'rev-parse', '--short', 'HEAD'],
                                    stderr=subprocess.DEVNULL).decode().strip()
except Exception:
    _HEAD = 'unknown'
print('HEAD AT APPLY: %s' % _HEAD)

patch = json.load(open(patch_path, encoding='utf-8'))
for need in ('city', 'venue', 'rows'):
    if need not in patch:
        print('REFUSING: the patch has no %r - nothing was written' % need, file=sys.stderr)
        sys.exit(3)
if not isinstance(patch['rows'], list) or not patch['rows']:
    print('REFUSING: the patch carries no rows - nothing was written', file=sys.stderr)
    sys.exit(3)
city = str(patch['city']).strip().lower()
venue = str(patch['venue']).strip()
idx_hint = (patch.get('venue_key') or {}).get('index')

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile  # noqa: E402
from menurow import merge_item, PATCH_LAYOUTS, slug  # noqa: E402

city_path = os.path.join(REPO, 'data', 'cities', city + '.json')
doc, rows, dump, shape = cityfile.load(city_path)
print('layout:', shape)
expected = len(patch['rows'])

matches = [i for i, r in enumerate(rows) if r.get('name') == venue]
print('rows named %r: %d' % (venue, len(matches)))
if len(matches) > 1:
    # Two outlets of one chain share a name. The patch says which page it was read
    # from, so the link settles it - never the index, which moves.
    src = ((patch.get('venue_key') or {}).get('menu_source') or '').strip()
    if src:
        narrowed = [i for i in matches if (rows[i].get('link') or '').strip() == src]
        print('disambiguated by menu_source: %d of %d' % (len(narrowed), len(matches)))
        matches = narrowed
    if len(matches) != 1:
        print('REFUSING: %d rows named %r and the link does not settle which one' % (len(matches), venue), file=sys.stderr)
        sys.exit(3)
if len(matches) != 1:
    print('REFUSING: need exactly one row by exact name', file=sys.stderr)
    sys.exit(3)
idx = matches[0]
if idx_hint is not None and idx_hint != idx:
    print('note: patch index %r, name match %r - the name wins' % (idx_hint, idx))
# 30 Dec: a patch is cut against a commit, and main moves under it. Three cities shifted
# rows tonight - dewas 26 to 12, mahbubnagar 42 to 3, sharjah 61 to 58 with rows reordered -
# so a patch cut before that would address rows that are no longer there. Two checks, both
# before anything is written: the city file must carry the same number of rows it carried
# when the patch was cut, and the venue_key index must describe the row the name found,
# under either meaning of the field, because the lane has used it for the array position
# and for the file's own i field in different patches.
import subprocess as _sp
_vk = patch.get('venue_key') or {}
_src = (_vk.get('source_commit') or '').strip()
if _src:
    try:
        _old = json.loads(_sp.check_output(['git', '-C', REPO, 'show', '%s:data/cities/%s.json' % (_src, city)]))
    except Exception as _exc:
        print('REFUSING: cannot read %s at the commit the patch was cut from (%s): %s'
              % (city, _src, _exc), file=sys.stderr)
        sys.exit(3)
    _oldrows = _old['rows'] if isinstance(_old, dict) else _old
    if len(_oldrows) != len(rows):
        # A city can also grow under a patch without any row moving: the hotel batch appended
        # rows to files that had none, and a menu patch cut before that refused on a count that
        # changed for a reason that cannot have moved the venue. The override names the growth,
        # and then the applier proves it: every row the patch's city file had at the cut sha
        # must still hold the same name at the same index, and the growth must be exactly the
        # number declared. A reorder fails that test; an append passes it.
        _appended = None
        for _i, _a in enumerate(sys.argv):
            if _a == '--rows-appended' and _i + 1 < len(sys.argv):
                try:
                    _appended = int(sys.argv[_i + 1])
                except ValueError:
                    _appended = None
        _grew = len(rows) - len(_oldrows)
        if _appended is None or _appended != _grew:
            print('REFUSING: %s had %d rows at %s and has %d now - the patch addresses rows that '
                  'may have moved. Re-cut it against current main, or name the growth with '
                  '--rows-appended N and let this applier prove the old rows did not move.'
                  % (city, len(_oldrows), _src[:9], len(rows)), file=sys.stderr)
            sys.exit(3)
        _moved = [(i, _oldrows[i].get('name'), rows[i].get('name'))
                  for i in range(len(_oldrows))
                  if _oldrows[i].get('name') != rows[i].get('name')]
        if _moved:
            print('REFUSING: %s grew by %d but %d of its original rows changed name - the growth '
                  'is not an append: %s' % (city, _grew, len(_moved), _moved[:3]), file=sys.stderr)
            sys.exit(3)
        print('%s grew by %d appended rows since %s; all %d original rows still hold their names'
              % (city, _grew, _src[:9], len(_oldrows)))
    print('patch cut from %s; %s still has its %d rows' % (_src[:9], city, len(rows)))
    # A count alone cannot see a reorder: sharjah lost three rows and had the rest moved, and
    # a city that swaps two rows keeps its count and re-points every index under it. So the
    # name at the patch's index is read from the city file at the cut sha and has to be the
    # venue the patch names, under either meaning of the index field.
    if 'index' in _vk:
        _n = _vk['index']
        _at = None
        if 0 <= _n < len(_oldrows) and _oldrows[_n].get('name') == venue:
            _at = 'array position'
        else:
            for _r in _oldrows:
                if _r.get('i') == _n and _r.get('name') == venue:
                    _at = 'file i field'
                    break
        if _at is None:
            _was = _oldrows[_n].get('name') if 0 <= _n < len(_oldrows) else 'no row at that index'
            print('REFUSING: at %s, index %r of %s held %r, not %r - the row has moved since the '
                  'patch was cut. Re-cut it against current main.'
                  % (_src[:9], _n, city, _was, venue), file=sys.stderr)
            sys.exit(3)
        print('at the cut sha, index %r was %r (%s)' % (_n, venue, _at))
if 'index' in _vk:
    _by_pos = (_vk['index'] == idx)
    _by_i = (rows[idx].get('i') == _vk['index'])
    if not (_by_pos or _by_i):
        print('REFUSING: the patch says index %r for %r and the name match is at position %d with '
              "i field %r - neither reading agrees, so the row has moved"
              % (_vk['index'], venue, idx, rows[idx].get('i')), file=sys.stderr)
        sys.exit(3)
    print('row identity: name match at position %d, i field %r, patch index %r (%s)'
          % (idx, rows[idx].get('i'), _vk['index'], 'array position' if _by_pos else 'file i field'))
row = rows[idx]
# The stored menu itself, not its length: the retirement block below enumerates it to write
# the record of what the replace dropped, and an integer there raised a TypeError after the
# menu and the city file had already been written - the tree then showed a rebuilt menu with
# the deleted rows unrecorded, which is the worst of both. Main, 30 Dec.
old_items = row.get('menu') or []
print('row %d %s: stored items %d' % (idx, row['name'], len(old_items)))

# The keys this applier consumes. A patch row carrying anything else is a
# failure, not a skip: a field nobody reads is a field the lane thinks landed.
# Fields where "absent from the patch row" is a meaningful state and not "leave what was
# there". A patch says a mark is now none, a price flag no longer applies, a pour size is
# gone. The carry in merge_item exists so a reissue does not drop provenance the lane never
# mentioned; for these it would instead restore a value the patch deliberately removed.
STATABLE = ('printed_mark', 'veg_basis', 'price_flag', 'price_alts', 'size',
            'jain', 'vegan', 'gluten_free', 'egg', 'retail', 'seasonal', 'chefs_special')
CONSUMED = {'dish', 'name', 'price', 'currency', 'veg', 'veg_source', 'veg_basis',
            'sec', 'page_index', 'page_id', 'page_url', 'printed_name', 'block',
            # Coffee Island tags retail packs and seasonal items on the row; the
            # tag is the deck's own, so it is carried rather than dropped.
            'retail', 'seasonal', 'chefs_special', 'size',
            # Facts a page prints that are not the dish or its single price:
            # a named alternative price (half portion, cup/pot/pack, glass and
            # pitcher), a flag where one price stands above a group, and the
            # printed diet letters J, V and gluten free.
            'price_alts', 'price_flag', 'jain', 'vegan', 'gluten_free', 'price_layout',
            # Egg is its own claim, not a shade of veg. India marks it as a third
            # category and FSSAI prints a third square for it, so a vocabulary
            # without it pushes the fact into a basis string where nothing reads
            # it. Main, 30 Dec: a boolean beside jain, vegan and gluten_free,
            # stored where the page prints it and empty where it does not.
            'egg',
            # A per-row qualifier: what the page said about this line that is not
            # its dish, price or mark ("Single / Pitcher of 4", "printed only on
            # the Happy Price Menu page"). The applier had no such field, so the
            # lane parked 79 of them in a top-level row_notes block where the app
            # cannot see them and a reader of the menu file sees none of it.
            'note',
            # Two names for the same fact, and one page-level mark worth keeping:
            # row_note is this lane's name for a per-row qualifier, and
            # printed_mark records what the page actually printed (veg, non-veg,
            # or none at all) separately from the veg value the row ends up with.
            'row_note', 'printed_mark',
            # The heading the page printed over the line, which is not always the
            # section the row is filed under (a promotion page's own heading sits
            # above rows whose sec is Food or Bar).
            'page_section'}

# The layout vocabulary lives in menurow.py, shared with the gate: two copies of
# one enum is how the gate came to refuse a value the applier had just accepted.
PRICE_LAYOUTS = PATCH_LAYOUTS
seen = set()
for e in patch['rows']:
    seen |= set(e)

# Every row is checked before anything is built, and every problem is a named
# refusal rather than a traceback: a crash tells the operator nothing about what
# to fix. A dish may be printed with no price - an unreadable figure, a
# market-price item, a price column that drifted - and the honest record is the
# dish with a flag saying what the page did. A row with neither is refused.
problems = []
for n, e in enumerate(patch['rows']):
    dish = (e.get('dish') or e.get('name') or '').strip()
    label = 'row %d (%s)' % (n, dish[:40] or 'no dish name')
    if not dish:
        problems.append('%s: no dish name' % label)
    price = e.get('price')
    if price is None:
        if not (e.get('price_flag') or '').strip():
            problems.append("%s: no price and no price_flag - say what the page did, or print the number" % label)
    elif not isinstance(price, (int, float)):
        problems.append('%s: price is %r, not a number or null' % (label, price))
    alts = e.get('price_alts')
    if alts is not None:
        if not (isinstance(alts, list) and all(isinstance(a, dict) and 'label' in a and 'price' in a for a in alts)):
            problems.append('%s: price_alts is not a list of {label, price}' % label)
    # 'unknown' is a real value: a page that prints a mark its own legend does not name.
    # The diet stays unknown and the mark is recorded as unnamed rather than guessed at,
    # which is the honest state for the amber square on Coast Cafe's cake page.
    if e.get('printed_mark') not in (None, 'none', 'veg', 'non-veg', 'nonveg', 'egg', 'unknown'):
        problems.append('%s: printed_mark is %r, not none, veg, non-veg, egg or unknown'
                        % (label, e.get('printed_mark')))
    for flag in ('jain', 'vegan', 'gluten_free', 'egg', 'retail', 'seasonal', 'chefs_special'):
        if e.get(flag) not in (None, True, False):
            problems.append('%s: %s is %r, not a boolean' % (label, flag, e.get(flag)))
if problems:
    for pr in problems[:20]:
        print('REFUSING: ' + pr, file=sys.stderr)
    print('REFUSING: %d problem(s) in this patch; nothing was written' % len(problems), file=sys.stderr)
    sys.exit(3)

# 30 Dec: a patch may carry a seasonal row in rows[] flagged seasonal:true and repeat it in
# seasonal_rows, with the note that it is not an extra row and does not land in the city
# file. Shipping it tagged would count one dish twice against the deck's own arithmetic, so
# the row is skipped here and written to its own record instead - dropped from the menu, not
# from the evidence.
_seasonal = [e for e in patch['rows'] if e.get('seasonal')]
if _seasonal:
    print('seasonal rows held out of the menu: %d (%s)'
          % (len(_seasonal), ', '.join((e.get('dish') or '')[:40] for e in _seasonal[:4])))
items = []
_normalised = []
for e in patch['rows']:
    if e.get('seasonal'):
        continue
    veg = str(e.get('veg') or '').strip().lower()
    items.append({'item': e.get('dish'), 'dish': e.get('dish'), 'price': e.get('price'),
                  'currency': e.get('currency') or 'INR',
                  'veg': veg or 'unknown',
                  'veg_source': str(e.get('veg_source') or ''),
                  'sec': e.get('sec'), 'page': e.get('page_index')})
    # The page the item was read from is what makes the file attributable later,
    # so it is carried onto the item rather than only being consumed here.
    if e.get('page_url'):
        items[-1]['page_url'] = e['page_url']
    if e.get('page_id'):
        items[-1]['page_id'] = e['page_id']
    # The name exactly as the page printed it, where that differs from the name the
    # row is filed under: accents, the deck's own spellings and typos. It was consumed
    # and dropped, so the only surviving name was the normalised one and a reader could
    # not check the row against the page.
    if e.get('printed_name') and e['printed_name'] != e.get('dish'):
        items[-1]['printed_name'] = e['printed_name']
    # A derived mark carries the words that produced it, so a reader can check
    # the reading rather than take it.
    if e.get('veg_basis'):
        items[-1]['veg_basis'] = e['veg_basis']
    if e.get('note'):
        items[-1]['note'] = e['note']
    if e.get('row_note'):
        items[-1]['note'] = e['row_note']
    # A patch that states a field states it even when the answer is empty. merge_item
    # carries any key the new item does not mention, so without this the old value came
    # back and a correction that removed it could not land - Coast Cafe's 35 and The Big
    # Tree's 64 both wrote nothing but a reordering until this existed.
    for _f in STATABLE:
        if _f in e:
            items[-1]['_stated_' + _f] = True
    if e.get('printed_mark') and e['printed_mark'] != 'none':
        # 30 Dec: the lane writes 'nonveg' on some patches and 'non-veg' on others for the
        # same printed mark. The app stores one value; normalising here keeps the record
        # comparable across venues instead of splitting one mark into two spellings.
        _pm = 'non-veg' if e['printed_mark'] == 'nonveg' else e['printed_mark']
        if _pm != e['printed_mark']:
            _normalised.append(e.get('dish'))
        items[-1]['printed_mark'] = _pm
    if e.get('page_section'):
        items[-1]['page_section'] = e['page_section']
    # A pour size is what the price is for - Bottle, 30 ml, Single Shot - and a chef's
    # special is a badge the page prints beside the line, not a diet. Both were refused
    # as unconsumed keys rather than dropped, which is the behaviour we want from this
    # applier; carrying them is the fix, not widening the refusal.
    if e.get('size'):
        items[-1]['size'] = e['size']
    for tag in ('retail', 'seasonal', 'jain', 'vegan', 'gluten_free', 'egg', 'chefs_special'):
        if e.get(tag):
            items[-1][tag] = True
    if e.get('price_alts'):
        items[-1]['price_alts'] = e['price_alts']
    if e.get('price_flag'):
        items[-1]['price_flag'] = e['price_flag']
    if e.get('price') is None:
        items[-1]['price'] = None
        items[-1].setdefault('price_flag', 'not_printed')
    if e.get('size') not in (None, '') and not isinstance(e.get('size'), str):
        problems.append('%s: size is %r, not a string' % (label, e.get('size')))
    if e.get('price_layout'):
        items[-1]['price_layout'] = e['price_layout']
# A patch that names a layout outside PATCH_LAYOUTS is refused, not skipped: the
# gate reads the record's layout, so an unknown value there would either fail
# later or, worse, pass as a claim about pages nobody read that way.
if patch.get('layout') and patch['layout'] not in PATCH_LAYOUTS:
    print('REFUSING: patch names layout %r, which is not patch-legal (legal: %s; known: %s)'
          % (patch['layout'], ', '.join(sorted(PATCH_LAYOUTS)), ', '.join(sorted(LAYOUTS))),
          file=sys.stderr)
    sys.exit(2)
bad_layout = sorted({e.get('price_layout') for e in patch['rows']
                    if e.get('price_layout') and e.get('price_layout') not in PRICE_LAYOUTS})
if bad_layout:
    print('REFUSING: price_layout values not in the enum: %s (known: %s)'
          % (', '.join(bad_layout), ', '.join(sorted(PRICE_LAYOUTS))), file=sys.stderr)
    sys.exit(3)
unknown_keys = sorted(seen - CONSUMED)
print('keys consumed: %s' % ', '.join(sorted(seen & CONSUMED)))
if unknown_keys:
    print('REFUSING: patch rows carry keys this applier does not consume: %s' % ', '.join(unknown_keys), file=sys.stderr)
    sys.exit(3)
# 30 Dec: a section-scoped re-cut. The patch carries only the rows that were read, and names
# the sections it did not read in carried_sections. Those sections' stored rows ride through
# this apply exactly as they are - not re-read, not repaired, not retired. A patch that
# re-cut one section used to have to restate the untouched sections as if it had read them,
# and a whole-deck patch built from a section read would retire them silently. This is the
# narrow form: the patch describes what was read, the applier preserves what was not.
_carried_sections = set(x for x in (patch.get('carried_sections') or []) if x)
_carried_rows = 0
# The rows this run actually carried, by identity. The attribution guard below exempts these
# and nothing else: keying the exemption on the section alone would also excuse a row that WAS
# read and came back with no page_url, which is the silent deletion that guard exists to stop.
_carried_ids = set()
if _carried_sections:
    _have = {((i.get('dish') or '').strip().lower(), i.get('price')) for i in items}
    for _st in (row.get('menu') or []):
        if (_st.get('sec') or '') not in _carried_sections:
            continue
        if ((_st.get('dish') or _st.get('item') or '').strip().lower(), _st.get('price')) in _have:
            continue
        _c = dict(_st)
        _c['note'] = ((_c.get('note') or '').strip() + ' Not re-read in this pass: the %s section was re-cut from the deck and this row is in the %r section, which was not read. It stands exactly as stored.' % (', '.join(sorted(_carried_sections)) or 're-cut', _c.get('sec') or '')).strip()
        items.append(_c); _carried_ids.add(id(_c)); _carried_rows += 1
    print('carried %d stored rows unchanged from the sections not re-read: %s'
          % (_carried_rows, ', '.join(sorted(_carried_sections))))

marks = {'printed': sum(1 for i in items if i['veg_source'] == 'printed'),
         'guessed': sum(1 for i in items if i['veg_source'] == 'guessed'),
         'unknown': sum(1 for i in items if i['veg_source'] in ('', 'none'))}
print('items %d, marks %s' % (len(items), json.dumps(marks)))
print('sections %s' % json.dumps({s: sum(1 for i in items if i['sec'] == s) for s in {i['sec'] for i in items}}))

# A menu file with no page_url on its items cannot be attributed later. This is
# the failure that made all 155 unfetched files unattributable at once.
sourceless = [i['dish'] for i in items
              if not (i.get('page_url') or i.get('page_id'))
              and id(i) not in _carried_ids]
if sourceless:
    print('REFUSING: %d of %d items carry no page_url or page_id, first is %r - a menu '
          'file that does not record its deck cannot be attributed later'
          % (len(sourceless), len(items), sourceless[0]), file=sys.stderr)
    sys.exit(3)

# A note is often the only place a judgement call is recorded, so it must survive a
# reissue unless the patch replaces it. merge_item carries it by dish name, which is
# the imprecise key: the same dish name appears twice on a deck at two prices, and a
# note would ride to the wrong line. So the notes are taken off the old items here,
# merge runs without them, and they are put back below keyed on dish, price and
# section - the same three fields row_notes matching uses.
_old_notes = []
for _it in (row.get('menu') or []):
    if _it.get('note'):
        _old_notes.append((_it.get('dish'), _it.get('price'), _it.get('sec'), _it['note']))
        _it.pop('note', None)

# A patch re-applied to its own output must be idempotent. The rows it wrote carry notes the
# patch itself states, and those notes have no entry in its reconciliation because they were
# never stored judgements - they are this read. Without this, running the same patch twice
# refuses the second time with every note listed as unmatched.
def _note_key(d, p_, s_, n_):
    try:
        p_ = round(float(p_), 2)
    except (TypeError, ValueError):
        pass
    return (str(d or '').strip(), p_, str(s_ or '').strip(), str(n_ or '').strip())


_own = set()
for _e in patch['rows']:
    _n = (_e.get('note') or _e.get('row_note') or '').strip()
    if _n:
        _own.add(_note_key(_e.get('dish'), _e.get('price'), _e.get('sec'), _n))
if _own:
    _before = len(_old_notes)
    _old_notes = [t for t in _old_notes if _note_key(*t) not in _own]
    if len(_old_notes) != _before:
        print('notes already this patch\'s own: %d of %d, not treated as stored'
              % (_before - len(_old_notes), _before))
old_by_name = {}
for it in (row.get('menu') or []):
    k = (it.get('printed_name') or it.get('dish') or '').strip().lower()
    if k:
        old_by_name[k] = it
def _merge(old, new):
    out = merge_item(old, new)
    for _f in STATABLE:
        if new.get('_stated_' + _f) and _f not in new:
            out.pop(_f, None)
    # A legacy page pointer is provenance for the read it came from. When the patch says
    # which page this row was read from now, the old 'pg' points at a different page of a
    # different read - Brewocrat carried 41 of them, none agreeing with the row's own page
    # index. It is dropped rather than carried, because a pointer that contradicts the row
    # beside it is worse than no pointer.
    if new.get('page_url') or new.get('page_id'):
        out.pop('pg', None)
    for _k in [k for k in out if k.startswith('_stated_')]:
        out.pop(_k, None)
    return out


items = [_merge(old_by_name.get((i.get('printed_name') or i.get('dish') or '').strip().lower()), i)
         for i in items]
row['menu'] = items
# The lane's row_notes block: qualifiers it recorded against a dish, its price and
# its page while the applier had no field to carry them. Matched on all four, so a
# note cannot land on the wrong line, and an entry that matches nothing or more
# than one row is a refusal rather than a skip.
_notes = (patch.get('row_notes') or {}).get('entries') or []
_note_hits = 0
_unmatched = []
for _e in _notes:
    _cand = [it for it in items
             if it.get('dish') == _e.get('dish') and it.get('price') == _e.get('price')
             and it.get('page') == _e.get('page_index') and it.get('sec') == _e.get('sec')]
    if len(_cand) != 1:
        _unmatched.append('%s (matched %d rows)' % (_e.get('dish'), len(_cand)))
        continue
    _cand[0]['note'] = _e.get('note')
    _note_hits += 1
if _unmatched:
    print('REFUSING: %d row note(s) match no single row: %s'
          % (len(_unmatched), '; '.join(_unmatched[:8])), file=sys.stderr)
    sys.exit(3)
if _notes:
    print('row_notes: %d of %d landed on their row' % (_note_hits, len(_notes)))

# Put the carried notes back, keyed on dish, price and section. A note whose row is
# gone, or whose row now has a different price so two lines could claim it, is a
# refusal: the operator decides what happened to that judgement call, and a silent
# drop would leave the row looking arbitrary.
#
# 30 Dec: a re-cut may supersede the stored notes when the patch records them itself.
# The carry-forward exists to stop a re-cut destroying a human judgement silently; a
# patch that states a note on every row it keeps and carries each stored note in its
# reconciliation keeps a stronger record, because the old note survives in the patch
# instead of being overwritten on a row.
#
# The reconciliation has to account for each stored note, not merely contain its
# words. A set-membership test passes on a patch whose entries record one copy of a
# boilerplate note that sat on three hundred rows, so the test here is a multiset of
# (stored item, stored price, stored note) against the notes actually on the row:
# every stored note needs an entry naming the same dish, the same price and the same
# text. Anything less falls back to the carry-forward and its refusals.
_sup_entries = (patch.get('stored_menu_reconciliation') or {}).get('entries') or []


def _price_key(v):
    try:
        return round(float(v), 2)
    except (TypeError, ValueError):
        return v


_old_note_count = collections.Counter((_d, _price_key(_p), _n) for _d, _p, _s, _n in _old_notes)
_rec_note_count = collections.Counter(
    (e.get('stored_item'), _price_key(e.get('stored_price')), e.get('stored_note'))
    for e in _sup_entries if e.get('stored_note'))
_unrecorded = list((_old_note_count - _rec_note_count).elements())
_rows_without_note = [i.get('dish') for i in items if not (i.get('note') or '').strip()]
_supersede = bool(_old_notes) and bool(_sup_entries) and not _rows_without_note and not _unrecorded
if _supersede:
    print('notes superseded: all %d stored note(s) are recorded in the patch reconciliation '
          'by dish, price and text, and all %d rows state their own note'
          % (len(_old_notes), len(items)))
elif _sup_entries and _rows_without_note:
    print('notes NOT superseded: %d row(s) state no note, first is %r'
          % (len(_rows_without_note), _rows_without_note[0]))
elif _sup_entries and _unrecorded:
    print('notes NOT superseded: %d stored note(s) have no matching entry in the patch '
          'reconciliation, first is %r' % (len(_unrecorded), _unrecorded[0][2][:60]))
_carried = 0
_lost = []
_lost_notes = []
for _d, _p, _sec, _n in ([] if _supersede else _old_notes):
    _cand = [it for it in items
             if it.get('dish') == _d and it.get('price') == _p and it.get('sec') == _sec]
    if len(_cand) != 1:
        _lost.append('%s (%s, %s): matched %d rows' % (_d, _p, _sec, len(_cand)))
        _lost_notes.append({'dish': _d, 'price': _p, 'sec': _sec, 'note': _n})
        continue
    if _cand[0].get('note'):
        continue          # the patch states its own note for this row; it wins
    _cand[0]['note'] = _n
    _carried += 1
# A whole-menu replacement retires every stored row, so every stored note becomes
# unmatched by design. That is still a decision rather than a default: the operator
# says so with --notes-retired-with-stored-rows, and the notes move into the read
# record under retired_notes, so the reasoning leaves the row and is not lost.
_retire_notes = '--notes-retired-with-stored-rows' in sys.argv
if _lost:
    if not _retire_notes:
        print('REFUSING: %d note(s) on the stored menu match no single row in this patch, '
              'and nothing in the patch replaces them: %s'
              % (len(_lost), '; '.join(_lost[:8])), file=sys.stderr)
        print('REFUSING: nothing was written. State the note in the patch, drop the row '
              'deliberately, or pass --notes-retired-with-stored-rows to move them onto '
              'the read record as retired notes.', file=sys.stderr)
        sys.exit(3)
    print('notes retired with their stored rows: %d, moved to the read record' % len(_lost_notes))
if _old_notes and not _supersede:
    print('notes carried: %d of %d stored notes, %d replaced by the patch'
          % (_carried, len(_old_notes), len(_old_notes) - _carried))
row['menu_marks'] = marks
# A venue-level note about its menu, in the field the corpus already uses for
# them (121 rows carry one: withheld menus, an excluded party deck, a second price
# set the deck prints). Three cases, and the report says which one happened,
# because a note is the one thing on a row that nothing else can reconstruct:
#   the patch states it      -> the patch's words land, replacing any older note
#   the patch states none    -> the row keeps the note it already has, so a
#                               reissue cannot silently lose one
#   the patch states ""      -> the note is cleared on purpose
_vn = patch.get('menu_note')
_note_state = 'stated by the patch'
if _vn is None:
    _note_state = None
    for _i, _a in enumerate(sys.argv):
        if _a == '--venue-note' and _i + 1 < len(sys.argv):
            _vn = sys.argv[_i + 1]
            _note_state = 'given on the command line'
    if _vn is None:
        _vn = row.get('menu_note')
        _note_state = 'carried from the row' if _vn else 'none on the row'
if _vn:
    row['menu_note'] = _vn
elif 'menu_note' in patch and 'menu_note' in row:
    row.pop('menu_note')
    _note_state = 'cleared by the patch'
# The venue-level fields about the menu belong to whoever writes the menu. The date
# was hardcoded to 2026-12-29, which stamped every later read with a day that had
# passed; it is the date of the write now.
from datetime import datetime, timezone, timedelta
TODAY = datetime.now(timezone(timedelta(hours=5, minutes=30))).date().isoformat()
row['menu_checked'] = TODAY
# A deck read page by page as images supersedes an OCR-era fault flag. Leaving
# menu_prices_suspect on a menu that was just read from its own page images asserts a
# fault that no longer exists, and the renderer draws no prices at all for a flagged
# venue. Cleared here, with the fact printed, rather than left for a later pass.
_cleared = []
# 30 Dec: a patch may nest its page images under page_images{note, images} instead of
# carrying them at the top level. Cafe Lota's did, so this branch was skipped and the
# venue shipped with menu_checked set and menu_from empty - a row that says when it was
# read and not what was read. Both shapes count now.
_imgs = patch.get('images') or ((patch.get('page_images') or {}).get('images') or [])
if _imgs:
    for _f in ('menu_prices_suspect', 'menu_prices_unverified'):
        if row.pop(_f, None) is not None:
            _cleared.append(_f)
    _read = 'district menu page images, read by eye, %d pages' % len(_imgs)
    if row.get('menu_from') != _read:
        row['menu_from'] = _read
    print('venue fields: menu_from set to the deck read, menu_checked %s%s'
          % (TODAY, (', cleared ' + ' and '.join(_cleared)) if _cleared else ''))
# 29 Dec, Main's ruling: has_menu 1 means the venue has a menu in either form,
# 0 means it has none. A venue we just wrote a menu for has one.
row['has_menu'] = 1
# The dry run stops here rather than before the items are built, so that every
# count it reports - marks, sections, row_notes - is the count the write would make.
if not apply:
    print('dry run; nothing written')
    sys.exit(0)
cityfile.write(city_path, doc, dump, expected=len(items), changed=len(items))
_mk = menu_key(row)
if not _mk:
    print('REFUSING: %s row %s has no link, so it has no menu key' % (city, idx), file=sys.stderr)
    sys.exit(3)
mp = os.path.join(REPO, 'data', 'menus', city, _mk + '.json')
os.makedirs(os.path.dirname(mp), exist_ok=True)
open(mp, 'w', encoding='utf-8').write(json.dumps(items, ensure_ascii=False, indent=0) + '\n')
pr = os.path.join(REPO, 'tools', 'menu', 'pagereads', city,
                  slug(venue)[:60] + '.json')
os.makedirs(os.path.dirname(pr), exist_ok=True)
# The read record used to be the patch object verbatim, which made a patch carry
# the gate's own evidence fields - backwards, because a read is a record of what
# was seen and a patch is a change. The applier now derives the evidence it can
# see for itself and keeps anything the patch states.
record = dict(patch)
if not record.get('images'):
    imgs = []
    for it in items:
        u = it.get('page_url')
        if u and u not in imgs:
            imgs.append(u)
    record['images'] = imgs
record.setdefault('dishes_matched', len(items))
if not record.get('layout'):
    layouts = {it.get('price_layout') for it in items if it.get('price_layout')}
    record['layout'] = 'mixed' if len(layouts) > 1 else (layouts.pop() if layouts else 'single')
if _lost_notes:
    record['retired_notes'] = _lost_notes
json.dump(record, open(pr, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
open(pr, 'a', encoding='utf-8').write('\n')
print('menu_note: %s' % _note_state)
print('wrote %s (%d items) and %s' % (mp, len(json.load(open(mp))), pr))

# 30 Dec: a retirement record has to be written by the replace itself. A second file sent
# afterwards has no state to verify against - Pa Pa Ya's 59 rows left with the replace, so a
# retirement pass arriving later could only refuse. So the replace writes the record of what
# it dropped, here, in the same run: the row's index in the stored menu, its name, price and
# section, and the kind the patch gives for it. Nothing is written when nothing was retired.
_rec = patch.get('stored_menu_reconciliation') or {}
_retired_n = _rec.get('retired') or 0
if _retired_n and old_items:
    import re as _re2
    _slug = _re2.sub(r'[^a-z0-9]+', '-', (row.get('name') or 'venue').lower()).strip('-')
    _rd = os.path.join(REPO, 'tools', 'retired-menus')
    os.makedirs(_rd, exist_ok=True)
    _by_key = {}
    for _e in (_rec.get('entries') or []):
        _by_key.setdefault((_e.get('stored_item'), _price_key(_e.get('stored_price'))), _e)
    _rows = []
    for _i, _it in enumerate(old_items):
        _nm = _it.get('dish') or _it.get('name') or _it.get('printed_name')
        _pr = _it.get('price')
        _e = _by_key.get((_nm, _price_key(_pr))) or {}
        _rows.append({'index': _i, 'name': _nm, 'price': _pr,
                      'sec': _it.get('sec') or _it.get('page_section'),
                      'veg': _it.get('veg'),
                      'retirement_kind': _e.get('retirement_kind') or _rec.get('retirement_kind'),
                      'collision_owner': _e.get('collision_owner'),
                      'reason': _e.get('reason') or _rec.get('reason')})
    _out = {'city': city, 'row': idx, 'venue': row.get('name'),
            'replaced_on': TODAY if 'TODAY' in globals() else patch.get('read_at'),
            'patch': os.path.basename(patch_path), 'counts': _rec,
            'venue_note': patch.get('venue_note'),
            'provenance': patch.get('provenance'),
            'retired_rows': _rows, 'kept': []}
    _rp = os.path.join(_rd, '%s-%d-%s.json' % (city, idx, _slug))
    with open(_rp, 'w', encoding='utf-8') as _fh:
        json.dump(_out, _fh, ensure_ascii=False, indent=1)
    print('retirement record written: %s (%d rows, kind %s)'
          % (os.path.relpath(_rp, REPO), len(_rows),
             sorted({r['retirement_kind'] for r in _rows if r['retirement_kind']}) or 'none stated'))
