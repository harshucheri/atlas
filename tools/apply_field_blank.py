#!/usr/bin/env python3
"""Take one field off rows that already carry it, and say why on the row.

A subset re-cut cannot remove a value that has already landed, so a value that turns
out to be unreadable needs its own shape. This is that shape:

    {"kind_of_patch": "blank", "mode": "blank", "key": "link",
     "field": "hours_week",
     "rows": [{"name": "...", "link": "...", "hours_note": "why it was taken off"}]}

It refuses anything it cannot place exactly:
  - a row whose link is not in the city file, or whose link matches more than one row;
  - a row that does not carry the field at all (nothing to blank, so the patch is stale);
  - a field the patch does not name, or a field that is not blankable here;
  - a blank with no reason: the reason is the whole point, because the value is gone.

Only the named field is touched, and only by removing it. Nothing else in the row changes
except the reason it leaves behind.

The reason can go stale, so a second shape rewrites one note and nothing else:

    {"kind_of_patch": "note", "mode": "note", "key": "link",
     "field": "hours_note",
     "rows": [{"name": "...", "link": "...", "hours_note": "what the row is now"}]}

That branch takes a note field (hours_note, area_note, price_note_note, description_note, photo_note),
places one row by place id or, when the patch carries no link, by exact name, refuses a row
that still carries the value the note is about (a note-only correction is for a blanked row),
and refuses text the row already has. It exists because a patch nothing knows is a refusal,
and because the hours applier refuses to write at all when no row changed - so a batch that
fills nothing would otherwise drop its named-empty reason on the floor, leaving the row
looking unexamined to the next pass. 30 Dec: BoxPark's note still said its week shipped as
printed after the week was blanked, and Lahore's gap batch carried a reason it could not write.

Usage: tools/apply_field_blank.py <city> <patch.json> [--apply]
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile
import patch_counts

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLANKABLE = ('hours_week', 'hours', 'area', 'price_note', 'description')
NOTE_FIELD = {'hours_week': 'hours_note', 'hours': 'hours_note', 'area': 'area_note',
              'price_note': 'price_note_note', 'description': 'description_note'}
# 30 Dec: a blank leaves a reason behind, and a reason can later go stale - BoxPark's said
# the week was shipped as printed after the week was taken off. The lane cuts those as
# kind_of_patch "note"; before this branch no applier knew the shape, and a patch nothing
# knows is a refusal, so the stale reason would have sat there for the next pass to read.
NOTE_ONLY = {'hours_note': ('hours_week', 'hours'), 'area_note': ('area',),
             'price_note_note': ('price_note',), 'description_note': ('description',),
             # 31 Dec: a frameless row now says why it has none. The note is the sentence the
             # page shows; the reason it was cut is a second field (photo_note_reason), so a
             # note-only rewrite here must not be mistaken for that one.
             'photo_note': ('photo_file', 'imgs')}


def apply_note(patch, a):
    field = patch.get('field')
    if field not in NOTE_ONLY:
        print('REFUSING: %r is not a note field (%s)' % (field, ', '.join(NOTE_ONLY)))
        return 2
    stem = cityfile.resolve_city(a.city)
    if not stem:
        print('REFUSING: no city file for %r' % a.city)
        return 2
    path = os.path.join(REPO, 'data', 'cities', '%s.json' % stem)
    doc, rows, dump, shape = cityfile.load(path)

    problems, jobs = [], []
    for job in patch.get('rows') or []:
        new = (job.get(field) or job.get('note') or '').strip()
        # 2 Jan, main's ruling on Olive: a note a later read disproved comes off through this door
        # rather than by hand, and it comes off under the same guard as a note going on. The patch
        # names the row, states the week the row holds, and says clear - so the note being removed
        # is one that described that week. A clear with no week stated, or with a week the row does
        # not hold, is refused below by the same check that refuses a contradicting note.
        clearing = bool(job.get('clear')) and not new
        if not new and not clearing:
            problems.append('%r: no new text' % (job.get('name') or '?'))
            continue
        link = (job.get('link') or '').strip()
        want = place_id(link) if link else None
        if link:
            hits = [r for r in rows if isinstance(r, dict)
                    and ((r.get('link') or '') == link or (want and place_id(r.get('link')) == want))]
        else:
            name = (job.get('name') or '').strip()
            # 1 Jan: a row with no link is placed by its name, and an empty name matched every
            # row that carries none. A note-only correction with no link and no name names no
            # row, so it is a problem rather than a match on an empty string.
            if not name:
                problems.append('%r: no link and no name to place the row by'
                                % (job.get('name') or '?'))
                continue
            hits = [r for r in rows if isinstance(r, dict) and (r.get('name') or '').strip() == name]
        if len(hits) != 1:
            problems.append('%r matched %d rows' % (job.get('name') or (link or '?')[:40], len(hits)))
            continue
        row = hits[0]
        for value_field in NOTE_ONLY[field]:
            if (row.get(value_field) or '') not in ('', [], {}, None):
                # 2 Jan, main's ruling: a note may sit beside a value it AGREES with. The patch states
                # the week the row already carries, this door checks that the two are the same week,
                # and only then does the note land. So the rule is "a note may not contradict the
                # field beside it" rather than "no note on a filled row" - the second reading refused
                # the one patch that exists to repair a note whose week never changed.
                if value_field in ('hours_week', 'hours') and 'hours_week' in job:
                    if _norm_week(job.get('hours_week')) == _norm_week(row.get('hours_week')):
                        continue
                elif clearing:
                    problems.append('%r: a clear states the row\u2019s own week so the note it '
                                    'removes is one that described that week' % row.get('name'))
                    break
                problems.append('%r still carries %s - a note-only correction is for a blanked row'
                                % (row.get('name'), value_field))
                break
        else:
            if clearing:
                if not (row.get(field) or '').strip():
                    problems.append('%r carries no %s to clear - the patch is stale'
                                    % (row.get('name'), field))
                    continue
                jobs.append((row, None))
                continue
            if (row.get(field) or '').strip() == new:
                problems.append('%r already carries that text - the patch is stale' % row.get('name'))
                continue
            jobs.append((row, new))

    if problems:
        for p in problems:
            print('REFUSING: ' + p)
        print('REFUSING: %d problem(s); nothing was written' % len(problems))
        return 3

    for row, new in jobs:
        if new is None:
            row.pop(field, None)
        else:
            row[field] = new
    print('%-14s %d note(s) rewritten on %s' % (stem, len(jobs), field))
    patch_counts.reconcile('note:%s' % stem, len(patch.get('rows') or []), len(jobs), 0, 0, applying=a.apply)
    if not a.apply:
        print('dry run; nothing written')
        return 0
    cityfile.write(path, doc, dump, expected=len(patch.get('rows') or []), changed=len(jobs))
    print('written %s' % os.path.relpath(path, REPO))
    return 0


def _norm_week(w):
    """One week in a shape two of them can be compared in: days sorted, windows as lists."""
    if not isinstance(w, dict):
        return None
    return {k: [list(x) for x in v] if isinstance(v, (list, tuple)) else v for k, v in sorted(w.items())}


def place_id(link):
    import re
    for pat in (r'place_id:([A-Za-z0-9_-]+)', r'[?&]query_place_id=([A-Za-z0-9_-]+)', r'!19s([A-Za-z0-9_-]+)'):
        m = re.search(pat, link or '')
        if m:
            return m.group(1)
    return None


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('city')
    ap.add_argument('patch')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args(argv[1:])

    patch = json.load(open(a.patch, encoding='utf-8'))
    field = patch.get('field')
    if patch.get('kind_of_patch') == 'note' or patch.get('mode') == 'note':
        return apply_note(patch, a)
    if patch.get('kind_of_patch') != 'blank' and patch.get('mode') != 'blank':
        print('REFUSING: not a blank patch (kind_of_patch %r)' % patch.get('kind_of_patch'))
        return 2
    if field not in BLANKABLE:
        print('REFUSING: field %r is not blankable here (%s)' % (field, ', '.join(BLANKABLE)))
        return 2

    stem = cityfile.resolve_city(a.city)
    if not stem:
        print('REFUSING: no city file for %r' % a.city)
        return 2
    path = os.path.join(REPO, 'data', 'cities', '%s.json' % stem)
    doc, rows, dump, shape = cityfile.load(path)

    problems, jobs = [], []
    for job in patch.get('rows') or []:
        link = (job.get('link') or '').strip()
        note = (job.get(NOTE_FIELD[field]) or job.get('note') or '').strip()
        if not link:
            problems.append('%r has no link' % (job.get('name') or '?'))
            continue
        if not note:
            problems.append('%r: a blank with no reason' % (job.get('name') or link[:40]))
            continue
        want = place_id(link)
        hits = [r for r in rows if isinstance(r, dict)
                and ((r.get('link') or '') == link or (want and place_id(r.get('link')) == want))]
        if len(hits) != 1:
            problems.append('%r matched %d rows' % (job.get('name') or link[:40], len(hits)))
            continue
        row = hits[0]
        if field not in row:
            problems.append('%r does not carry %s - the patch is stale' % (row.get('name'), field))
            continue
        jobs.append((row, note))

    if problems:
        for p in problems:
            print('REFUSING: ' + p)
        print('REFUSING: %d problem(s); nothing was written' % len(problems))
        return 3

    for row, note in jobs:
        row.pop(field, None)
        nf = NOTE_FIELD[field]
        if note and not (row.get(nf) or '').strip():
            row[nf] = note
    print('%-14s %d row(s) blanked on %s' % (stem, len(jobs), field))
    patch_counts.reconcile('blank:%s' % stem, len(patch.get('rows') or []), len(jobs), 0, 0, applying=a.apply)
    if not a.apply:
        print('dry run; nothing written')
        return 0
    cityfile.write(path, doc, dump, expected=len(patch.get('rows') or []), changed=len(jobs))
    print('written %s' % os.path.relpath(path, REPO))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
