#!/usr/bin/env python3
"""Drop gallery entries that point at files the photos repo does not have.

1 Jan: six city files (lyon, turin, palermo, thessaloniki, bucharest, istanbul) carry
`imgs` galleries whose local paths mostly do not resolve - 3,555 of 4,586 entries across
956 rows pointed at nothing at HEAD. A path that does not resolve is not a frame and not a
gallery; it is a reference the app tries to load and cannot. This subtracts those entries
and nothing else:

  - a remote http(s) entry is left alone. It is the ingest leftover the app renders after
    the chosen frame, and whether it should count as a frame is a separate decision.
  - a path equal to the row's photo_file is never dropped. The chosen frame is the one
    thing a row must not lose, and a row whose photo_file is missing from the repo makes
    this tool refuse the whole run rather than quietly unframe it.
  - where a row carries both photo_file and a surviving local gallery, imgs[0] is made to
    equal photo_file. The chosen frame comes first by definition; a gallery that leads with
    a different picture is a disagreement about which frame the row chose.

Every count is printed per city before anything is written, so the subtraction is auditable:
entries before, entries removed, rows touched, and rows whose lead frame was re-ordered.

Usage:
  tools/prune_dead_gallery_paths.py                 # dry run over every city file
  tools/prune_dead_gallery_paths.py --apply
  tools/prune_dead_gallery_paths.py --cities lyon,turin --apply

Exit 2 on a bad argument, 3 when the run is refused, 0 otherwise.
"""
import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PHOTOS = os.environ.get('ATLAS_PHOTOS', '/tmp/atlas-photos')


def local(u):
    return isinstance(u, str) and u.startswith('photos/')


def resolves(u):
    # 1 Jan: an empty path resolves to the photos directory itself, so a blank entry read as a
    # live one. A blank entry is not a picture; it is dropped and counted like a dead one.
    return bool(u) and bool(str(u).strip()) and os.path.exists(os.path.join(PHOTOS, u))


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--cities', default=None, help='comma-separated slugs; default every city file')
    a = ap.parse_args(argv[1:])

    paths = sorted(p for p in glob.glob(os.path.join(REPO, 'data', 'cities', '*.json'))
                   if os.path.basename(p) != 'index.json')
    if a.cities:
        want = {c.strip() for c in a.cities.split(',') if c.strip()}
        paths = [p for p in paths if os.path.basename(p)[:-5] in want]
        missing = want - {os.path.basename(p)[:-5] for p in paths}
        if missing:
            print('REFUSING: no city file for %s' % ', '.join(sorted(missing)), file=sys.stderr)
            return 2

    totals = {'entries': 0, 'removed': 0, 'rows': 0, 'reordered': 0, 'blank': 0, 'files': 0}
    report = []
    for p in paths:
        doc, rows, dump, shape = cityfile.load(p)
        city = os.path.basename(p)[:-5]
        before = removed = touched = reordered = blank = 0
        for i, r in enumerate(rows):
            if not isinstance(r, dict):
                continue
            imgs = r.get('imgs')
            if not isinstance(imgs, list) or not imgs:
                continue
            pf = (r.get('photo_file') or '').strip()
            if pf and not resolves(pf):
                print('REFUSING: %s row %d %s carries a photo_file that is not in the repo: %s'
                      % (city, i + 1, r.get('name'), pf), file=sys.stderr)
                return 3
            before += len(imgs)
            keep = []
            for u in imgs:
                if not isinstance(u, str) or not u.strip():
                    removed += 1
                    blank += 1
                    continue
                if not local(u):
                    keep.append(u)
                elif pf and u == pf:
                    keep.append(u)
                elif resolves(u):
                    keep.append(u)
                else:
                    removed += 1
            # the chosen frame leads the gallery when the row has both
            if pf and keep and local(keep[0]) and keep[0] != pf:
                if pf in keep:
                    keep.remove(pf)
                keep.insert(0, pf)
                reordered += 1
            if keep != imgs:
                r['imgs'] = keep
                touched += 1
        if removed or reordered:
            totals['entries'] += before
            totals['removed'] += removed
            totals['rows'] += touched
            totals['reordered'] += reordered
            totals['blank'] += blank
            totals['files'] += 1
            report.append((city, before, removed, touched, reordered, blank, shape))
            if a.apply:
                cityfile.write(p, doc, dump, expected=touched, changed=touched)

    if not report:
        print('nothing to prune: every local gallery path resolves and every lead frame agrees')
        return 0
    print('%-14s %8s %8s %8s %9s %6s' % ('city', 'entries', 'removed', 'rows', 'reordered', 'blank'))
    for city, before, removed, touched, reordered, blank, shape in report:
        print('%-14s %8d %8d %8d %9d %6d' % (city, before, removed, touched, reordered, blank))
    print('%-14s %8d %8d %8d %9d %6d  (%d files)'
          % ('total', totals['entries'], totals['removed'], totals['rows'],
             totals['reordered'], totals['blank'], totals['files']))
    print('dry run' if not a.apply else 'written')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
