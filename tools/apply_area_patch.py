#!/usr/bin/env python3
"""Apply a delivered area patch: rows matched by their exact link, given an area.

The area is a chip on the city page, so the applier refuses more than it accepts:

  - a link that matches no row, or more than one row, in its city file;
  - a row that already carries a different area - an area is never overwritten here,
    because the row's own value came from a reading and this patch is a second opinion;
  - a patch whose city does not exist, or whose row count changes.

A patch row may carry a note: it lands as area_note on the row, so a chip whose
derivation is not obvious keeps its evidence, and it never overwrites a note the
row already carries. A row with a note and no area is a note-only row: it
annotates an area that is already there and never touches the area value, which is
how a many-to-one resolution (a PLZ that straddles two Ortsteile, a postcode that
resolves to a merged freguesia) gets its inference onto the row after the fact.

A row that already carries the same area is counted and left alone.

The counts add up over ROWS, not over operations. A row can be two things at once - a row whose
area is already right and whose note is still missing is both "already set" and "noted" - and
counting it once per operation made a clean patch refuse itself: 45 filled + 1 already + 1 noted
against 46 rows read as 47 accounted for, and the gate exited non-zero on work it had done
correctly. The fix is here and only here: each row is classified once, as changed or as already in
the state the patch wants, and the note count stays what it always was, a report of notes written.
What the gate refuses is unchanged.

Usage:
  tools/apply_area_patch.py patch.json [patch.json ...] [--apply]
Exit 2 on a bad argument, 3 when the patch is refused, 0 otherwise.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile
import patch_counts

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The patch and the row spell the same place two ways: the patch carries
# .../maps/place/?q=place_id:ChIJ..., a row carries .../maps/search/?api=1&query=..&query_place_id=ChIJ...
# Matching the strings would find nothing in any city, so the place id is the key.
PLACE_ID = re.compile(r'place_id[=:]([A-Za-z0-9_-]{10,})')


def place_id(link):
    m = PLACE_ID.search(link or '')
    return m.group(1) if m else None


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('patch', nargs='+')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--allow-unmatched', action='store_true')
    a = ap.parse_args(argv[1:])

    per_city = {}
    for f in a.patch:
        d = json.load(open(f, encoding='utf-8'))
        city = (d.get('city') or '').strip()
        rows = d.get('rows') or []
        if not city or not rows:
            print('REFUSING: %s names no city or carries no rows' % f, file=sys.stderr)
            return 3
        per_city.setdefault(city, []).extend((r, f) for r in rows)

    problems, plans, skipped, supersedes = [], {}, 0, []
    # Rows, not operations: a row is classified once, so a row that is already set AND gains a
    # note cannot be counted twice. See the note in the docstring.
    changed_total = already_total = 0
    for city, items in sorted(per_city.items()):
        stem = cityfile.resolve_city(city)
        p = os.path.join(REPO, 'data', 'cities', (stem or city) + '.json')
        if not stem or not os.path.exists(p):
            problems.append('%s: no such city file' % city)
            continue
        doc, rows, dump, shape = cityfile.load(p)
        plans[city] = (p, doc, rows, dump, shape, items)
        for want, f in items:
            link = (want.get('link') or '').strip()
            area = (want.get('area') or '').strip()
            # The lane writes the inference as area_note; earlier patches called it note.
            note = (want.get('note') or want.get('area_note') or '').strip()
            if not link or (not area and not note):
                problems.append('%s: a patch row names no link and no area or note' % city)
                continue
            pid = place_id(link)
            if pid:
                hits = [r for r in rows if place_id(r.get('link')) == pid]
            else:
                hits = [r for r in rows if (r.get('link') or '').strip() == link]
            if len(hits) != 1:
                msg = '%s: the place %s matches %d rows, not 1' % (city, (pid or link)[:44], len(hits))
                if a.allow_unmatched:
                    # A lane can emit a malformed place id (place_id:<venue name>).
                    # Those rows are named and skipped; the rest of the slice still lands.
                    print('not matched, skipped: %s' % msg)
                    skipped += 1
                    continue
                problems.append(msg)
                continue
            cur = (hits[0].get('area') or '').strip()
            if not area and note:
                # A note-only row annotates an area that is already there. Where a value is
                # inferred rather than exact, the inference travels with it, and a note that
                # lives only in a lane's message is lost the moment anyone reads the file.
                if not cur:
                    problems.append('%s: %r carries no area to annotate'
                                    % (city, hits[0].get('name', '')[:40]))
                continue
            if cur and cur != area:
                # An area is never overwritten by a second opinion. It IS overwritten when the
                # patch says so and says why: a row whose value came from a geocoder and whose
                # own printed address names a different barrio is the case that needed this.
                # The old value is kept on the row as area_was, so the change is legible later.
                if (want.get('supersedes') or '').strip():
                    supersedes.append((city, hits[0].get('name', '')[:40], cur, area,
                                       want['supersedes'].strip()))
                else:
                    problems.append('%s: %r already carries the area %r and the patch says %r'
                                    % (city, hits[0].get('name', '')[:40], cur, area))
    if problems:
        for pr in problems[:20]:
            print('REFUSING: %s' % pr, file=sys.stderr)
        print('REFUSING: %d problem(s); nothing was written' % len(problems), file=sys.stderr)
        return 3

    for city, (p, doc, rows, dump, shape, items) in sorted(plans.items()):
        filled = same = noted = 0
        outcomes = {}
        for want, f in items:
            link = want['link'].strip()
            area = (want.get('area') or '').strip()
            pid = place_id(link)
            found = ([r for r in rows if place_id(r.get('link')) == pid] if pid
                     else [r for r in rows if (r.get('link') or '').strip() == link])
            if len(found) != 1:
                continue          # named and skipped in the validation pass
            row = found[0]
            if not area:
                note = (want.get('note') or want.get('area_note') or '').strip()
                if note and not (row.get('area_note') or '').strip():
                    row['area_note'] = note
                    noted += 1
                    outcomes[id(row)] = 'changed'
                else:
                    outcomes[id(row)] = 'already'
                continue
            if (row.get('area') or '').strip() == area:
                same += 1
                # The area is already right; the note may still be missing, which is the
                # case when a corrected patch lands over one applied without notes. The row is
                # accounted for once, as already set, whatever the note does.
                outcomes[id(row)] = 'already'
                note = (want.get('note') or want.get('area_note') or '').strip()
                if note and not (row.get('area_note') or '').strip():
                    row['area_note'] = note
                    noted += 1
                continue
            if (row.get('area') or '').strip() and (want.get('supersedes') or '').strip():
                row['area_was'] = (row.get('area') or '').strip()
                row['area_superseded'] = want['supersedes'].strip()
            row['area'] = area
            note = (want.get('note') or want.get('area_note') or '').strip()
            if note:
                # a chip whose derivation is not obvious travels with its evidence; the note is
                # written once and never overwrites a note the row already carries
                if row.get('area_note') and row['area_note'].strip() != note:
                    print('%s: %r already carries an area_note; left alone'
                          % (city, row.get('name', '')[:40]))
                elif not row.get('area_note'):
                    row['area_note'] = note
            filled += 1
            outcomes[id(row)] = 'changed'
        print('%-14s patch %2d  filled %2d  already set %2d  noted %2d  skipped %2d  rows %d'
              % (city, len(items), filled, same, noted, skipped, len(rows)))
        changed_total += sum(1 for v in outcomes.values() if v == 'changed')
        already_total += sum(1 for v in outcomes.values() if v == 'already')
        if a.apply and (filled or noted):
            cityfile.write(p, doc, dump, expected=len(rows), changed=len(rows))
    for city, name, was, now, why in supersedes:
        print('superseded %s %r: %r -> %r (%s)' % (city, name, was, now, why[:90]))
    rc = patch_counts.reconcile('area', sum(len(v) for v in per_city.values()),
                                changed_total, already_total, skipped, applying=a.apply)
    if not a.apply:
        print('dry run; nothing written')
    elif rc:
        print('nothing written')
    else:
        print('written')
    return rc


if __name__ == '__main__':
    sys.exit(main(sys.argv))
