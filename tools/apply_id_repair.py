#!/usr/bin/env python3
"""Write a durable Google place id onto a row that has none, and hold the rows it must not touch.

The hours lane reads a venue's page and sometimes finds the place id it never had. That is a repair,
not a fill: resolved_place_id is the row's identity, and an id written over an id is a different
place claiming to be this one. So this applier is narrow on purpose.

What it writes, and only this:

  resolved_place_id   the id the patch states, exactly as stated (the lane may give a ChIJ token or
                      the 0x...:0x... feature pair; both are one identity, so it is not rewritten)
  landed_h1           the heading the search landed on, so a reader can see the id belongs here
  landed_address      the address that matched, for the same reason
  place_id_note       the patch's id_note, when it carries one: how the id was found

A hold patch writes no id at all. It records the reason on place_id_note and leaves the row
without one, because an event at a venue is not the venue: the page landed on the place the event
happens in, so an id there would make the row claim to be somewhere it is not. It also records the
landed h1, address and venue id on the row when the patch carries them, because the note's whole
argument is that the landed page is a different business: without them the note points at evidence
the row does not hold.

It refuses the whole run rather than skipping a row, so a city cannot come out half-repaired:

  - a patch row that does not match exactly one row in its city file, by link AND by name both;
  - a patch row whose row already carries a resolved_place_id - an overwrite is not a repair;
    the one exception is a patch row that carries `correction` where the stored id is a strict
    prefix of the new one, which is a truncated id and not a second place. The old value stays
    on the row as place_id_was and the correction text as place_id_note;
  - a row named in a hold patch and in an id patch in the same run;
  - a hold row that matches no row, or more than one row, in the city its patch names.
    A hold patch carries applies_to, so a venue that sits in two overlapping city files is
    resolved inside its own file rather than refused over a cross-file twin.
  - a patch whose own counts do not add up (see check_counts), the same standard apply_hours holds;
  - a row whose id is already on another row in the same city, which would make two rows one place.

Usage:
  tools/apply_id_repair.py patch.json [patch.json ...]            # dry run, prints the plan
  tools/apply_id_repair.py patch.json [patch.json ...] --apply
Exit 2 on a bad argument, 3 when a patch is refused, 0 otherwise.
"""
import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile  # noqa: E402
import placeid  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MULTI = 'multi'


def check_counts(name, d):
    """A patch states how many rows it read and what became of each; the sum has to match.

    The same rule apply_hours holds: a batch whose own arithmetic does not add up has a row the
    lane did not account for, and landing it would write a claim nobody checked."""
    c = d.get('counts') or {}
    read = c.get('rows_read')
    if not isinstance(read, int):
        raise SystemExit('%s: counts carries no rows_read' % name)
    parts = {k: c.get(k, 0) for k in ('filled', 'named_empty', 'held', 'id_written')}
    if not all(isinstance(v, int) for v in parts.values()):
        raise SystemExit('%s: counts carries a non-integer: %r' % (name, parts))
    total = sum(parts.values())
    if total != read:
        raise SystemExit('%s: filled %d + named_empty %d + held %d + id_written %d = %d, but the '
                         'patch says %d rows read' % (name, parts['filled'], parts['named_empty'],
                                                      parts['held'], parts['id_written'], total, read))
    rows = len(d.get('rows') or [])
    mode = (d.get('mode') or '').strip()
    if mode == 'id_repair':
        if parts['id_written'] != rows or read != rows:
            raise SystemExit('%s: an id_repair patch must write one id per row - id_written %d, '
                             'rows %d, rows_read %d' % (name, parts['id_written'], rows, read))
        if parts['filled'] or parts['named_empty'] or parts['held']:
            raise SystemExit('%s: an id_repair patch declares filled/named_empty/held; this applier '
                             'writes ids and nothing else' % name)
    elif mode == 'hold':
        if parts['held'] != rows or read != rows or parts['id_written']:
            raise SystemExit('%s: a hold patch must hold one row per row and write no id - held %d, '
                             'id_written %d, rows %d, rows_read %d'
                             % (name, parts['held'], parts['id_written'], rows, read))
    else:
        raise SystemExit('%s: mode %r is not one this applier takes (id_repair or hold)'
                         % (name, mode))
    return mode, parts


def load_city(city):
    path = os.path.join(REPO, 'data', 'cities', city + '.json')
    if not os.path.exists(path):
        raise SystemExit('no city file at %s' % path)
    doc, rows, dump, shape = cityfile.load(path)
    return path, doc, rows, dump, shape


def find_city_of(link, cache):
    """The city file a hold row lives in, found by its link across the tree."""
    hits = []
    for f in sorted(glob.glob(os.path.join(REPO, 'data', 'cities', '*.json'))):
        base = os.path.basename(f)
        if base in ('index.json', 'search.json', 'suggest.json'):
            continue
        if f not in cache:
            try:
                doc, rows, dump, shape = cityfile.load(f)
            except Exception:
                continue
            cache[f] = (doc, rows, dump, shape)
        doc, rows, dump, shape = cache[f]
        for i, r in enumerate(rows):
            if isinstance(r, dict) and (r.get('link') or '').strip() == link:
                hits.append((base[:-5], f, i))
    return hits


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('patch', nargs='+')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args(argv[1:])

    plans = []          # (city, path, doc, rows, dump, shape, [(idx, patch_row, kind)])
    already = []        # rows the patch names that already carry exactly that id
    hold_rows = []      # (city, idx, name, reason)
    id_links = set()
    cache = {}
    for p in a.patch:
        d = json.load(open(p, encoding='utf-8'))
        mode, parts = check_counts(os.path.basename(p), d)
        rows = d.get('rows') or []
        city = (d.get('city') or '').strip()
        if not city:
            applies = (d.get('applies_to') or '')
            if applies.endswith('.json'):
                city = os.path.basename(applies)[:-5]
        for want in rows:
            if mode == 'id_repair':
                if not city or city == MULTI:
                    raise SystemExit('%s: an id_repair patch must name its city' % os.path.basename(p))
                path, doc, crow, dump, shape = load_city(city)
                by_link = [i for i, r in enumerate(crow) if (r.get('link') or '').strip() == (want.get('link') or '').strip()]
                by_name = [i for i, r in enumerate(crow) if (r.get('name') or '').strip() == (want.get('name') or '').strip()]
                if len(by_link) != 1 or len(by_name) != 1 or by_link[0] != by_name[0]:
                    raise SystemExit('REFUSING: %s in %s matches by link %d and by name %d rows%s'
                                     % (want.get('name'), city, len(by_link), len(by_name),
                                        '' if by_link == by_name else ' (and not the same row)'))
                idx = by_link[0]
                row = crow[idx]
                new_id = (want.get('resolved_place_id') or '').strip()
                have = (row.get('resolved_place_id') or '').strip()
                if have:
                    # The same id already on the row is not an overwrite, it is the repair already
                    # done: 31 December's reconciled cut carried five Bengaluru rows that had been
                    # repaired in an earlier pass, and refusing them would have held a good patch
                    # over a no-op. A different id is the case the rule is for, and that refuses.
                    if placeid.normalise(have) == placeid.normalise(new_id):
                        # The id is already right, but the provenance may not be: Bengaluru's five
                        # were repaired before this tool existed and carried no h1 or address, so a
                        # reader could not see why the id belongs there. The id is left untouched
                        # and the provenance is filled in where it is missing.
                        if (want.get('landed_h1') or want.get('landed_address')) and not (
                                (row.get('landed_h1') or '').strip() and (row.get('landed_address') or '').strip()):
                            already.append((city, row.get('name'), new_id, 'provenance filled'))
                            plans.append((city, path, doc, crow, dump, shape, idx, dict(want, _provenance_only=True)))
                        else:
                            already.append((city, row.get('name'), new_id, 'left alone'))
                        continue
                    # A truncated id is the same id cut short, not a second place. 31 December:
                    # two greater-noida rows shipped with 0x98d and 0x265, typed off a fixed-width
                    # printed line, where the read record holds 0x98dfe4e96fde84cc and
                    # 0x26581c10094d8cd9. A patch that says it is a correction may replace the
                    # stored id only when the stored id is a strict prefix of the new one; the old
                    # value stays on the row as place_id_was. Anything else still refuses.
                    corr = (want.get('correction') or '').strip()
                    if corr and have and new_id.startswith(have) and len(new_id) > len(have):
                        print('  correct %-12s %-42s %s -> %s' % (city, (row.get('name') or '')[:42], have, new_id))
                        want = dict(want, _corrected_from=have, _correction=corr)
                        plans.append((city, path, doc, crow, dump, shape, idx, want))
                        continue
                    raise SystemExit('REFUSING: %s in %s already carries resolved_place_id %r and the '
                                     'patch would put %r there - an overwrite of a durable id is not a '
                                     'repair' % (row.get('name'), city, have, new_id))
                if not new_id:
                    raise SystemExit('REFUSING: %s in %s names no resolved_place_id' % (want.get('name'), city))
                # The id must not already be another row's, or two rows become one place.
                key = placeid.normalise(new_id)
                for j, other in enumerate(crow):
                    if j == idx or not isinstance(other, dict):
                        continue
                    mine = {placeid.normalise(other.get('resolved_place_id') or '')} | set(placeid.ids_in(other.get('link')))
                    if key in mine:
                        raise SystemExit('REFUSING: %s would take id %s, which %r in %s already carries'
                                         % (want.get('name'), new_id, other.get('name'), city))
                id_links.add((want.get('link') or '').strip())
                plans.append((city, path, doc, crow, dump, shape, idx, want))
            else:
                hits = find_city_of((want.get('link') or '').strip(), cache)
                # 31 Dec: a hold patch names its city, and a venue that sits in two or three
                # overlapping city files matched more than one row tree-wide and was refused -
                # three of patch 20's ten holds were held behind a cross-file twin whose own
                # city file carries the row exactly once. When the patch names its city the row
                # is resolved inside that file, exactly one match by link and its name the
                # patch's name; a patch that names no city keeps the tree-wide rule.
                if city and city != MULTI and len(hits) > 1:
                    in_city = [h for h in hits if h[0] == city]
                    if len(in_city) == 1 and (cache[in_city[0][1]][1][in_city[0][2]].get('name') or '').strip() == (want.get('name') or '').strip():
                        print('  hold %-12s %-40s resolved within %s; %d row(s) tree-wide carry this link'
                              % (in_city[0][0], (want.get('name') or '')[:40], in_city[0][0], len(hits)))
                        hits = in_city
                if len(hits) != 1:
                    raise SystemExit('REFUSING: hold row %r matches %d rows in the tree'
                                     % (want.get('name'), len(hits)))
                c, f, idx = hits[0]
                doc, crow, dump, shape = cache[f]
                row = crow[idx]
                if (row.get('resolved_place_id') or '').strip():
                    raise SystemExit('REFUSING: hold row %r in %s already carries resolved_place_id'
                                     % (row.get('name'), c))
                hold_rows.append((c, f, idx, want, row.get('name')))

    # A row cannot be both held and given an id in one run.
    for c, f, idx, want, name in hold_rows:
        if (want.get('link') or '').strip() in id_links:
            raise SystemExit('REFUSING: %r in %s is named in a hold patch and in an id patch in the '
                             'same run' % (name, c))

    if not plans and not hold_rows:
        print('nothing to do: every row in these patches already carries the id it names')
        return 0

    # Apply: ids first, then holds, grouped by file so each file is written once.
    by_file = {}
    for city, path, doc, crow, dump, shape, idx, want in plans:
        by_file.setdefault(path, [city, doc, crow, dump, shape, []])[5].append((idx, want, 'id'))
    for c, f, idx, want, name in hold_rows:
        doc, crow, dump, shape = cache[f]
        by_file.setdefault(f, [c, doc, crow, dump, shape, []])[5].append((idx, want, 'hold'))

    print('%-14s %6s %6s' % ('city', 'ids', 'held'))
    for path, (city, doc, crow, dump, shape, items) in sorted(by_file.items()):
        nid = sum(1 for _, _, k in items if k == 'id')
        nhold = sum(1 for _, _, k in items if k == 'hold')
        print('%-14s %6d %6d' % (city, nid, nhold))
        for idx, want, kind in items:
            row = crow[idx]
            if kind == 'id':
                if not want.get('_provenance_only'):
                    row['resolved_place_id'] = want['resolved_place_id'].strip()
                if want.get('landed_h1'):
                    row['landed_h1'] = want['landed_h1']
                if want.get('landed_address'):
                    row['landed_address'] = want['landed_address'].strip()
                if want.get('id_note'):
                    row['place_id_note'] = want['id_note'].strip()
                if want.get('_corrected_from'):
                    row['place_id_was'] = want['_corrected_from']
                    row['place_id_note'] = want['_correction']
            else:
                row['place_id_note'] = want.get('why', '').strip()
                row['id_hold'] = want.get('hold_kind', 'held').strip()
                # The note argues from the page the search landed on, so the row carries it too:
                # 31 December's -08 holds said "recorded above" while nothing was recorded.
                if want.get('landed_h1'):
                    row['landed_h1'] = want['landed_h1'].strip()
                if want.get('landed_address'):
                    row['landed_address'] = want['landed_address'].strip()
                if want.get('landed_venue_place_id'):
                    row['landed_venue_place_id'] = want['landed_venue_place_id'].strip()
    total_ids = sum(1 for _, _, _, _, _, _, _, _ in plans)
    print('id_repair: %d row(s) would carry a new id; %d already carried exactly that id and are left '
          'alone; holds: %d row(s) recorded without one'
          % (total_ids, len(already), len(hold_rows)))
    for city, name, pid, how in already:
        print('  already repaired: %s in %s (%s)' % (name, city, how))
    if not a.apply:
        print('dry run; nothing written')
        return 0
    for path, (city, doc, crow, dump, shape, items) in sorted(by_file.items()):
        changed = len(items)
        cityfile.write(path, doc, dump, expected=changed, changed=changed)
        print('wrote %s (%d row(s))' % (path, changed))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
