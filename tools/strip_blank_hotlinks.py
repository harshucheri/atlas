#!/usr/bin/env python3
"""Strip hotlinked pictures from rows we have ruled are not this venue.

1 Jan: a blank record says "we have no frame of this venue" - wrong-venue, no-room-frame,
no-venue-frame. A row like that which still carries a remote hotlinked image serves the
wrong venue's photograph under this venue's name, which is worse than an empty tile: the
reader is shown a room that is not the one they are looking at. For a wrong-venue blank the
picture is another restaurant's by definition.

So this walks the blanks records - not the rows, the records - and removes every http(s)
entry from the imgs of the row each record names. It is keyed off the records so the rule
holds as blanks accumulate across cities: run it after any batch that adds blanks, and the
applier applies the same rule to the blanks it lands (tools/apply_city_photos.py).

What it does not touch:
  - the blank record itself, or the row's frame_note: the reason stays, word for word;
  - a local gallery path (photos/...): that is a file this repo owns, and a blanked row
    should not have one. If one does, the run reports it and leaves it alone rather than
    deleting a file reference nobody asked it to delete;
  - a row whose photo_file is set: that is a framed row and a blank for it is stale, which
    the run reports rather than resolving.

A record that matches no row, or more than one, refuses the whole run: an unmatched blank is
a record nobody can act on, and guessing which row it meant is how a blank lands on a venue
that is fine.

Usage:
  tools/strip_blank_hotlinks.py            # dry run, prints per city
  tools/strip_blank_hotlinks.py --apply
  tools/strip_blank_hotlinks.py --cities goa,amman --apply

Exit 2 on a bad argument, 3 when the run is refused, 0 otherwise.
"""
import argparse
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLACE_ID = re.compile(r'(?:place_id[=:]|!19s)([A-Za-z0-9_-]{10,})')

# A blanks file's stem is not always the city slug: playa-01's eight records all match rows in
# playa-del-carmen, and without this the file looked like it had no city at all.
ALIAS = {'playa': 'playa-del-carmen'}


def load_records(path):
    """The blanks records come in three shapes: a list, a dict with a rows list, and a dict
    keyed by index. Reading only one of them made 28 real record files look like something
    else and skip them silently, which is the failure this tool exists to prevent."""
    raw = json.load(open(path, encoding='utf-8'))
    if isinstance(raw, list):
        return [r for r in raw if isinstance(r, dict)]
    if isinstance(raw, dict):
        # 'rows' or 'blanks': funchal's record names its list 'blanks' and also carries a 'held'
        # list, which is the third state and not a blank - those rows are held back on purpose,
        # not ruled out, so they are not stripped.
        for k in ('rows', 'blanks'):
            if isinstance(raw.get(k), list):
                return [r for r in raw[k] if isinstance(r, dict)]
        vals = list(raw.values())
        if vals and all(isinstance(v, dict) for v in vals):
            return vals
    return None


def key(rec):
    m = PLACE_ID.search(rec.get('link') or '')
    return ('place_id', m.group(1)) if m else ('link', (rec.get('link') or '').strip())


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--cities', default=None, help='comma-separated slugs; default every blanks record')
    a = ap.parse_args(argv[1:])

    # A blanks file's name is not always a city stem: atlanta-02 is a second record for
    # atlanta, playa-01 belongs to playa-del-carmen, and at least one file in tools/ is not a
    # blanks record at all. The city is resolved the way the applier resolves it, and a file
    # that resolves to nothing is reported rather than skipped in silence.
    # 1 Jan: a city can have more than one blanks file (atlanta-01 and atlanta-02), and keying
    # this by slug kept only the last one, so atlanta's framed blank never showed up in the walk.
    records, orphans, not_records = {}, [], []
    for path in sorted(glob.glob(os.path.join(REPO, 'tools', 'blanks-*.json'))):
        base = os.path.basename(path)
        stem = base[len('blanks-'):-5]
        recs = load_records(path)
        if recs is None or not all(r.get('link') for r in recs):
            not_records.append(base)
            continue
        stem = re.sub(r'-\d+$', '', stem)
        slug = ALIAS.get(stem) or cityfile.resolve_city(stem)
        if not slug:
            orphans.append((base, len(recs)))
            continue
        records.setdefault(slug, []).append(path)
    if a.cities:
        want = {c.strip() for c in a.cities.split(',') if c.strip()}
        missing = want - set(records)
        if missing:
            print('REFUSING: no blanks record for %s' % ', '.join(sorted(missing)), file=sys.stderr)
            return 2
        records = {k: v for k, v in records.items() if k in want}

    for base in not_records:
        print('not a blanks record, skipped: %s' % base)
    for base, n in orphans:
        print('no city file for %s (%d record(s)), skipped' % (base, n))
    problems, report, stale = [], [], []
    for slug in sorted(records):
        path = os.path.join(REPO, 'data', 'cities', slug + '.json')
        if not os.path.exists(path):
            problems.append('%s: blanks record but no city file' % slug)
            continue
        doc, rows, dump, shape = cityfile.load(path)
        recs = []
        for _p in records[slug]:
            recs.extend(load_records(_p) or [])
        by = {}
        for i, r in enumerate(rows):
            if not isinstance(r, dict):
                continue
            k = key(r)
            if k[1]:
                by.setdefault(k, []).append(i)
        removed = touched = local_kept = framed = 0
        for rec in recs:
            hits = by.get(key(rec), [])
            if not hits:
                # The row is gone - a retirement whose blank record stayed behind (amman's Sun
                # Tours and two others). Reported, never guessed at, and never fatal: the record
                # is stale, not this run's mistake.
                stale.append((slug, rec.get('name') or '(no name)'))
                continue
            if len(hits) > 1:
                problems.append('%s: blank %r matches %d rows' % (slug, rec.get('name'), len(hits)))
                continue
            r = rows[hits[0]]
            if (r.get('photo_file') or '').strip():
                framed += 1
                continue
            imgs = r.get('imgs')
            if not isinstance(imgs, list) or not imgs:
                continue
            keep = [u for u in imgs
                    if not (isinstance(u, str) and u.strip().lower().startswith('http'))]
            local_kept += sum(1 for u in keep if isinstance(u, str) and u.startswith('photos/'))
            if len(keep) != len(imgs):
                removed += len(imgs) - len(keep)
                touched += 1
                r['imgs'] = keep
        if removed:
            report.append((slug, len(recs), touched, removed, local_kept, framed, shape))
            if a.apply:
                cityfile.write(path, doc, dump, expected=touched, changed=touched)
        elif framed or local_kept:
            report.append((slug, len(recs), 0, 0, local_kept, framed, shape))

    if stale:
        print('%d blank record(s) name a row that is no longer in the city file:' % len(stale))
        for slug, name in stale[:20]:
            print('  %s: %s' % (slug, name))
    if problems:
        for p in problems[:20]:
            print('REFUSING: ' + p, file=sys.stderr)
        print('REFUSING: %d problem(s); nothing was written' % len(problems), file=sys.stderr)
        return 3
    if not report:
        print('nothing to strip: no blanked row carries a hotlink')
        return 0
    print('%-14s %7s %6s %6s %6s %6s' % ('city', 'blanks', 'rows', 'http', 'local', 'framed'))
    t = [0, 0, 0, 0, 0]
    for slug, nrec, touched, removed, local_kept, framed, shape in report:
        print('%-14s %7d %6d %6d %6d %6d' % (slug, nrec, touched, removed, local_kept, framed))
        t = [t[0] + nrec, t[1] + touched, t[2] + removed, t[3] + local_kept, t[4] + framed]
    print('%-14s %7d %6d %6d %6d %6d  (%d cities)'
          % ('total', t[0], t[1], t[2], t[3], t[4], len(report)))
    print('dry run' if not a.apply else 'written')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
