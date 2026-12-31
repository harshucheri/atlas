#!/usr/bin/env python3
"""Rename a row: the name a venue trades under, the name it used to be known by, and why.

A wrong name is worse than no hours, so this applier writes a name and nothing else, and it
refuses anything it cannot identify exactly:

  - a patch that names no city file;
  - a row with no link, or a link that matches no row or more than one row in that city file;
  - a row with no new name;
  - a row that already carries an alias the patch would replace with a different one.

What it writes, and only this:

  name        the name the page states, replacing the row's own
  alias       the name the row used to carry, kept so the row's old link still reads true
  name_note   the patch's name_note, when it carries one: where the new name came from

Every rename is printed by old name and new, so a rename can never pass silently. The old name
is not lost even when the patch carries no alias: the commit diff carries it.

Usage:
  tools/apply_rename.py patch.json [patch.json ...]            # dry run, prints the plan
  tools/apply_rename.py patch.json [patch.json ...] --apply
Exit 2 on a bad argument, 3 when a patch is refused, 0 otherwise.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile  # noqa: E402
import placeid  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_city(city):
    path = os.path.join(REPO, 'data', 'cities', city + '.json')
    if not os.path.exists(path):
        raise SystemExit('no city file at %s' % path)
    doc, rows, dump, shape = cityfile.load(path)
    return path, doc, rows, dump, shape


def find_row(rows, link):
    """The one row the patch's link names: the exact link first, then the same place id.

    A URL has more than one legal spelling and a place id does not, so a link that does not
    match byte for byte is still the same place when both sides carry the same id.
    """
    hits = [i for i, r in enumerate(rows) if (r.get('link') or '').strip() == link]
    how = 'link'
    if len(hits) != 1:
        want = set(placeid.ids_in(link))
        if want:
            hits = [i for i, r in enumerate(rows)
                    if want & set(placeid.ids_in(r.get('link') or ''))]
            how = 'place id'
    return hits, how


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('patch', nargs='+')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args(argv[1:])

    plans, problems = [], []
    for f in a.patch:
        d = json.load(open(f, encoding='utf-8'))
        city = (d.get('city') or '').strip()
        if not city:
            applies = (d.get('applies_to') or '').strip()
            if applies.startswith('data/cities/') and applies.endswith('.json'):
                city = os.path.basename(applies)[:-5]
        if not city:
            print('REFUSING: %s names no city file' % os.path.basename(f), file=sys.stderr)
            return 3
        path, doc, rows, dump, shape = load_city(city)
        for want in d.get('rows') or []:
            link = (want.get('link') or '').strip()
            new_name = (want.get('name') or '').strip()
            alias = (want.get('alias') or '').strip()
            note = (want.get('name_note') or '').strip()
            if not link:
                problems.append('%s: %r names no link' % (city, want.get('name') or want.get('old_name') or '?'))
                continue
            if not new_name:
                problems.append('%s: %s names no new name' % (city, link[:60]))
                continue
            hits, how = find_row(rows, link)
            if len(hits) != 1:
                problems.append('%s: %s matches %d rows, not 1' % (city, link[:60], len(hits)))
                continue
            row = rows[hits[0]]
            old_name = (row.get('name') or '').strip()
            have_alias = (row.get('alias') or '').strip()
            if have_alias and alias and have_alias != alias:
                problems.append('%s: %r already carries the alias %r and the patch says %r'
                                % (city, old_name[:40], have_alias, alias))
                continue
            plans.append((city, path, doc, rows, dump, shape, hits[0], old_name, new_name, alias,
                          note, how, os.path.basename(f)))
    if problems:
        for pr in problems[:20]:
            print('REFUSING: %s' % pr, file=sys.stderr)
        print('REFUSING: %d problem(s); nothing was written' % len(problems), file=sys.stderr)
        return 3

    by_city = {}
    for p in plans:
        by_city.setdefault(p[0], []).append(p)
    for city, items in sorted(by_city.items()):
        path, doc, rows, dump, shape = items[0][1], items[0][2], items[0][3], items[0][4], items[0][5]
        for (c, _p, _d, _r, _du, _s, idx, old_name, new_name, alias, note, how, src) in items:
            row = rows[idx]
            row['name'] = new_name
            if alias:
                row['alias'] = alias
            if note:
                row['name_note'] = note
            print('  rename %-12s row %3d  %-44s -> %s%s%s  [matched by %s]'
                  % (city, idx, old_name[:44], new_name,
                     '  alias %r' % alias if alias else '',
                     '  note %r' % note[:40] if note else '', how))
        print('%-12s %d rename(s), %d rows' % (city, len(items), len(rows)))
        if a.apply:
            cityfile.write(path, doc, dump, expected=len(rows), changed=len(rows))
    print('written' if a.apply else 'dry run; nothing written')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
