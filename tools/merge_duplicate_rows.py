#!/usr/bin/env python3
"""Merge the row pairs the duplicate scan found: one venue, two rows.

The rule, from the instruction that set this up: the surviving row takes the union of both -
the week from whichever row has one, the frame from whichever has one, every note, and the
hold state as the union, because a hold is a caution and dropping one loses information.
The survivor keeps the name the naming rule chose; nothing is renamed.

Two things the rule cannot settle, and this script refuses rather than choosing:
  * both rows carry a week and the weeks disagree - the plan must say week_from and why;
  * both rows carry a hold and the holds differ.

Every merge writes one line to the merge log holding the retired row whole and every field
of the survivor that changed, so a merge can be undone without reading a diff.

Usage:
  python3 tools/merge_duplicate_rows.py tools/merge-plan-2026-12-31.json [--dry-run]
"""
import argparse, json, os, sys, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import cityfile
import placeid
from dupe_place_id_scan import ids_of

LOG = os.path.join(HERE, 'merge-log.jsonl')

# A field the survivor does not carry at all is filled from the retired row. Never the other
# way round: a survivor's own value is what the row already said, and the rule unions rather
# than picks.
FILL_IF_EMPTY = ['description', 'price_note', 'imgs', 'lat', 'lng', 'resolved_place_id',
                 'source_detail', 'category_source', 'veg', 'veg_flag', 'veg_level', 'hours',
                 'photo_file', 'photo_source', 'hours_anchor', 'hours_anchor_text',
                 'hours_opened', 'hours_empty_class']
# The week is a block, not a field: taking a week means taking the source, basis and anchors
# that say where it came from.
WEEK_BLOCK = ['hours_week', 'hours_source', 'hours_basis', 'hours_anchor', 'hours_anchor_text',
              'hours_opened']


def empty(v):
    return v in (None, '', [], {})


def merge_one(city, path, doc, dumper, m, logf, dry):
    rows = cityfile.rows_of(doc)
    by_name = {}
    for i, r in enumerate(rows):
        if isinstance(r, dict):
            by_name.setdefault((r.get('name') or ''), []).append(i)
    for key in ('survivor', 'retired'):
        hits = by_name.get(m[key], [])
        if len(hits) != 1:
            raise SystemExit('%s: %s name %r matches %d rows - refusing'
                             % (city, key, m[key], len(hits)))
    si, ri = by_name[m['survivor']][0], by_name[m['retired']][0]
    s, r = rows[si], rows[ri]
    shared = ids_of(s) & ids_of(r)
    pid_from_plan = False
    if shared:
        pid = sorted(shared)[0]
    else:
        # A pair can be one place without the survivor already saying so: the retired row's own
        # link is the identity evidence, and the plan names the id that link carries. Taken only
        # when the plan states an id AND the retired row's link actually carries it, so a merge
        # still cannot invent an identity. 31 Dec: Pune's Metrocity survivor is a district.in row
        # with no id at all, and its duplicate is the Google page carrying that id.
        stated = (m.get('resolved_place_id') or '').strip()
        want = placeid.normalise(stated) if stated else ''
        # The id has to be one the pair already states, on either row: the retired row's link or
        # the survivor's own resolved_place_id. 31 Dec: Rage Cage's district.in link carries no id
        # at all and the survivor is the row that holds it.
        if not want or want not in {placeid.normalise(i) for i in (ids_of(r) | ids_of(s))}:
            raise SystemExit('%s: %r and %r share no place id and the plan names none the retired '
                             'row carries - refusing' % (city, m['survivor'], m['retired']))
        pid, pid_from_plan = stated, True

    before = json.loads(json.dumps(s))
    moved, conflicts = {}, {}
    if pid_from_plan and not (s.get('resolved_place_id') or '').strip():
        s['resolved_place_id'] = pid
        moved['resolved_place_id'] = pid

    # --- the frame --------------------------------------------------------
    # The rule unions the two rows, and the frame is one of the things it unions. Where both carry
    # one the survivor keeps its own unless the plan says the retired row's is the better picture:
    # "frame_from": "retired" with a "frame_why" that says what was compared. That is a judgement,
    # so it has to be stated in the plan rather than inferred here - and the frame it displaces is
    # recorded as unreferenced, because a path no row points at is a file to retire deliberately.
    frame_orphan = None
    if (m.get('frame_from') or '').strip() == 'retired':
        if empty(before.get('photo_file')):
            raise SystemExit('%s: the plan says the retired row\u2019s frame wins but %r carries none'
                             % (city, m['survivor']))
        if empty(r.get('photo_file')):
            raise SystemExit('%s: the plan says the retired row\u2019s frame wins but %r carries none'
                             % (city, m['retired']))
        if not (m.get('frame_why') or '').strip():
            raise SystemExit('%s: the plan swaps the frame and does not say why - refusing'
                             % city)
        frame_orphan = before['photo_file']
        for f in ('photo_file', 'photo_source', 'credit', 'image_license', 'image_source',
                  'photo_file_was'):
            if f in r:
                s[f] = json.loads(json.dumps(r[f]))
                moved[f] = r[f]
        moved['frame_from'] = 'retired: ' + m['frame_why'].strip()
        if (s.get('frame_note') or '').strip():
            # A note about the frame that has just left the row is a note about a picture nobody sees.
            s.pop('frame_note', None)
            moved['frame_note'] = None

    # --- the week -------------------------------------------------------
    sw, rw = s.get('hours_week'), r.get('hours_week')
    take_week = False
    if rw and empty(sw):
        take_week = True
    elif rw and sw and rw != sw:
        src = m.get('week_from')
        if src not in ('survivor', 'retired'):
            raise SystemExit('%s: %r and %r carry different weeks and the plan does not say '
                             'which to keep - refusing' % (city, m['survivor'], m['retired']))
        take_week = (src == 'retired')
        if not take_week:
            conflicts['hours_week'] = [sw, rw]
    if take_week:
        for f in WEEK_BLOCK:
            if f in r:
                s[f] = json.loads(json.dumps(r[f]))
                moved[f] = r[f]
        moved['week_from'] = m.get('week_from') or 'the only row with a week'

    # --- everything else that unions ------------------------------------
    # A plan may name the fields it wants moved. 2 January, for the Chandigarh pairs: the two rows are
    # one venue but the instruction was to take the district row's area and nothing else, because its
    # description, its rating and its price came from a source with no review count and no week. A
    # union of everything empty would have carried those across as well.
    only = m.get('only')

    def may(f):
        return only is None or f in only

    for f in FILL_IF_EMPTY + ['area', 'area_clean']:
        if only is not None and f not in only:
            continue
        if f in s and f in r and f in WEEK_BLOCK:
            continue
        if f == 'hours_empty_class' and not empty(sw):
            continue          # a week and a named-empty cannot both be true
        if empty(s.get(f)) and not empty(r.get(f)):
            s[f] = json.loads(json.dumps(r[f]))
            moved[f] = r[f]

    # --- the hold, as a union -------------------------------------------
    # only governs the whole move, not just the union below: a survivor that keeps its own week
    # must not also acquire the retired row's hold, which would say of the same row that its hours
    # are known and that they could not be read. 2 January, Chandigarh: five of the eight retired
    # District rows carried holds from the lane's 2 January reads, and every survivor already had
    # a week from the 26 December ingest, so the union was a contradiction waiting to happen.
    sh, rh = s.get('hours_hold'), r.get('hours_hold')
    if may('hours_hold'):
        if rh and empty(sh):
            s['hours_hold'] = rh
            moved['hours_hold'] = rh
        elif rh and sh and rh != sh:
            raise SystemExit('%s: %r carries hold %r and %r carries %r - a union of two holds is '
                             'not a hold, refusing' % (city, m['survivor'], sh, m['retired'], rh))

    # --- notes: every one survives --------------------------------------
    notes = []
    for v in (before.get('hours_note'), r.get('hours_note')):
        if v and v not in notes:
            notes.append(v)
    if not may('hours_note'):
        pass
    elif m.get('hours_note_override'):
        s['hours_note'] = m['hours_note_override']
        moved['hours_note'] = m['hours_note_override']
    elif notes:
        joined = ' | '.join(notes)
        if joined != before.get('hours_note'):
            s['hours_note'] = joined
            moved['hours_note'] = joined

    # --- the later read wins the stamp ----------------------------------
    lc = [v for v in (before.get('last_checked'), r.get('last_checked')) if v]
    if may('last_checked') and lc and max(lc) != before.get('last_checked'):
        s['last_checked'] = max(lc)
        moved['last_checked'] = max(lc)

    # --- what the survivor keeps, and therefore what does not move ------
    orphan = frame_orphan
    if orphan is None and before.get('photo_file') and r.get('photo_file') and r['photo_file'] != before['photo_file']:
        orphan = r['photo_file']
    for f in sorted(set(before) | set(r)):
        if f in moved or f in ('name', 'week_from'):
            continue
        a, b = before.get(f), r.get(f)
        if a != b and not empty(a) and not empty(b) and f not in ('hours_note',):
            conflicts[f] = [a, b]

    changed = {f: [before.get(f), s.get(f)] for f in set(before) | set(s)
               if before.get(f) != s.get(f)}

    line = {
        'at': datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
        'city': city,
        'survivor': {'name': s.get('name'), 'place_id': pid, 'row_before': si + 1},
        'retired': {'name': r.get('name'), 'place_id': pid, 'row_before': ri + 1, 'row': r},
        'why': m.get('why', ''),
        'facts_moved': moved,
        'survivor_fields_changed': changed,
        'kept_from_survivor_where_they_differ': conflicts,
        'photo_now_unreferenced': orphan,
    }
    if not dry:
        logf.write(json.dumps(line, ensure_ascii=False) + '\n')
        del rows[ri]
        cityfile.write(path, doc, dumper, expected=1, changed=1)
    return line, len(rows)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('plan')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args(argv[1:])
    plan = json.load(open(a.plan, encoding='utf-8'))
    logf = None if a.dry_run else open(LOG, 'a', encoding='utf-8')
    by_city = {}
    for m in plan['merges']:
        by_city.setdefault(m['city'], []).append(m)
    for city, merges in sorted(by_city.items()):
        path = os.path.join(REPO, 'data', 'cities', '%s.json' % city)
        doc, rows, dumper, shape = cityfile.load(path)
        n0 = len(rows)
        for m in merges:
            line, n = merge_one(city, path, doc, dumper, m, logf, a.dry_run)
            print('%-11s %-58s <- %-56s moved %d field(s)%s'
                  % (city, line['survivor']['name'][:58], line['retired']['name'][:56],
                     len(line['facts_moved']),
                     ' | orphan frame ' + line['photo_now_unreferenced']
                     if line['photo_now_unreferenced'] else ''))
            if line['kept_from_survivor_where_they_differ']:
                print('            kept survivor value, differs: %s'
                      % ', '.join(sorted(line['kept_from_survivor_where_they_differ'])))
        after = len(cityfile.rows_of(doc)) - (0 if not a.dry_run else 0)
        print('%s: %d rows -> %d rows%s (%s)'
              % (city, n0, after, ' expected' if a.dry_run else '', shape))
    if logf:
        logf.close()
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
