#!/usr/bin/env python3
"""Retire photo FILES from the photos repo, and nothing else.

A row leaves the tree through apply_retire.py. A frame leaves through a patch's retired_photo_file
list, and until now that list was carried out by hand: check every city file for the path, then git rm
it in the photos clone. A retired-only patch keeps arriving - the three mumbai files left behind by a
blank were the second one in a day - and a sequence somebody has to remember is a sequence somebody
will eventually get wrong. This is that sequence in code.

Usage:
  tools/apply_retired_files.py patch.json [patch.json ...] [--apply]
  tools/apply_retired_files.py --list paths.txt [--apply]

A patch is read for retired_photo_file. A --list file is one path per line, blank lines and #comments
ignored.

It refuses the WHOLE batch, and removes nothing, when:

  - a path is not of the shape photos/<city>/<file> - this door removes frames, and a path that is not
    one is a path somebody meant for another door;
  - any city file references the path, by photo_file or anywhere in imgs. The refusal names the rows,
    because "it is still referenced" without the row is a fact nobody can act on.

A path that is already gone from the photos repo is reported and skipped rather than refused: a batch
re-run after a partial failure should finish, not fail on its own earlier success. When nothing is
left to remove the run says so and exits 0 - nothing is committed here, so there is no empty commit
to guard against.

The removal is `git rm` in the photos clone, which is $ATLAS_PHOTOS, then ../atlas-photos beside this
repo. This door does not commit and does not push: the files come out of the index and the working
tree, and the commit is a separate, visible step.
"""
import argparse
import json
import os
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CITY_DIR = os.path.join(REPO, 'data', 'cities')


def photos_repo():
    for cand in (os.environ.get('ATLAS_PHOTOS'),
                 os.path.join(os.path.dirname(REPO), 'atlas-photos'),
                 '/tmp/atlas-photos'):
        if cand and os.path.isdir(os.path.join(cand, '.git')):
            return cand
    return None


def city_files():
    for name in sorted(os.listdir(CITY_DIR)):
        if not name.endswith('.json') or name == 'index.json':
            continue
        yield os.path.join(CITY_DIR, name)


def rows_of(doc):
    if isinstance(doc, list):
        return doc
    if isinstance(doc, dict) and isinstance(doc.get('rows'), list):
        return doc['rows']
    return []


def references(paths):
    """Every row that still points at one of these paths, by photo_file or in imgs."""
    hits = {p: [] for p in paths}
    for f in city_files():
        try:
            doc = json.load(open(f, encoding='utf-8'))
        except Exception as exc:
            print('REFUSING: cannot read %s: %s' % (f, exc), file=sys.stderr)
            return None
        for i, r in enumerate(rows_of(doc)):
            if not isinstance(r, dict):
                continue
            pf = (r.get('photo_file') or '')
            if pf in hits:
                hits[pf].append((os.path.basename(f), i, r.get('name'), 'photo_file'))
            for u in (r.get('imgs') or []):
                if isinstance(u, str) and u in hits:
                    hits[u].append((os.path.basename(f), i, r.get('name'), 'imgs'))
    return hits


def paths_from_patch(path):
    data = json.load(open(path, encoding='utf-8'))
    if isinstance(data, dict):
        got = data.get('retired_photo_file')
        if not isinstance(got, list):
            raise SystemExit('%s carries no retired_photo_file list' % path)
        return [str(x).strip() for x in got if str(x).strip()]
    if isinstance(data, list):
        return [str(x).strip() for x in data if str(x).strip()]
    raise SystemExit('%s is neither a patch nor a list of paths' % path)


def paths_from_list(path):
    out = []
    for line in open(path, encoding='utf-8'):
        line = line.strip()
        if line and not line.startswith('#'):
            out.append(line)
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('patch', nargs='*', help='patch json carrying retired_photo_file')
    ap.add_argument('--list', action='append', default=[], help='text file, one path per line')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--photos', default=None, help='path to the photos clone')
    a = ap.parse_args(argv)

    if not a.patch and not a.list:
        ap.error('give at least one patch or --list')

    wanted = []
    for p in a.patch:
        wanted.extend(paths_from_patch(p))
    for l in a.list:
        wanted.extend(paths_from_list(l))
    # Order kept, duplicates dropped: the same path named twice is one file.
    seen = set()
    paths = [p for p in wanted if not (p in seen or seen.add(p))]
    if not paths:
        print('nothing to retire: the batch names no path')
        return 0

    bad_shape = [p for p in paths if not p.startswith('photos/') or p.count('/') < 2]
    if bad_shape:
        for p in bad_shape:
            print('REFUSING: %s is not photos/<city>/<file> - this door removes frames, not rows or '
                  'anything else' % p, file=sys.stderr)
        return 3

    hits = references(paths)
    if hits is None:
        return 3
    referenced = {p: v for p, v in hits.items() if v}
    if referenced:
        for p, v in sorted(referenced.items()):
            print('REFUSING: %s is still referenced by %d row(s):' % (p, len(v)), file=sys.stderr)
            for city, i, name, field in v[:8]:
                print('    %s row %d %s (%s)' % (city, i + 1, name, field), file=sys.stderr)
        print('nothing removed: a batch removes all of its files or none of them', file=sys.stderr)
        return 3

    photos = a.photos or photos_repo()
    if not photos:
        print('REFUSING: no photos clone found; set ATLAS_PHOTOS or keep one beside this repo',
              file=sys.stderr)
        return 3

    present, gone = [], []
    for p in paths:
        (present if os.path.exists(os.path.join(photos, p)) else gone).append(p)
    for p in gone:
        print('already gone: %s' % p)
    for p in present:
        print('unreferenced: %s' % p)

    if not a.apply:
        print('would remove %d file(s); %d already gone (dry run, pass --apply to remove)'
              % (len(present), len(gone)))
        return 0
    if not present:
        print('nothing to remove: every path in this batch is already gone')
        return 0

    r = subprocess.run(['git', 'rm', '-q', '--'] + present, cwd=photos,
                       capture_output=True, text=True)
    if r.returncode != 0:
        print('REFUSING: git rm failed in %s: %s' % (photos, (r.stderr or r.stdout).strip()),
              file=sys.stderr)
        return 3
    print('removed %d file(s) from the photos repo at %s; %d already gone. Nothing is committed - '
          'the commit is the next, visible step.' % (len(present), photos, len(gone)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
