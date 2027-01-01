#!/usr/bin/env python3
"""Retire photo FILES from a photos tree, and nothing else.

A row leaves the atlas through apply_retire.py. A frame leaves through a patch's retired list, and
until now that list was carried out by hand: check every row file for the path, then git rm it. A
retired-only patch keeps arriving - the three mumbai files left behind by a blank were the second in a
day - and a sequence somebody has to remember is a sequence somebody will eventually get wrong. This is
that sequence in code.

Usage:
  tools/apply_retired_files.py patch.json [patch.json ...] [--apply]
  tools/apply_retired_files.py --list paths.txt [--apply]

A patch is read for retired_photo_file, or retired - the academies lane writes the second name and it
means the same list. A --list file is one path per line, blank lines and #comments ignored.

It refuses the WHOLE batch, and removes nothing, when:

  - a path is not shaped like a frame in the tree it is being removed from: photos/<city>/<file> for
    the atlas, photos/<file> for a repo that keeps its photos flat (pass --flat);
  - any row still references the path. The refusal names the file, the row and the field, because
    "it is still referenced" without the row is a fact nobody can act on.

Where the rows live is a flag, not an assumption: by default this reads the atlas city files, and
--rows-from points it at another app's own JSON (academies.json, for the academies repo). Any JSON
shape is walked, so a row nested under categories and areas is found the same way as a row in a list.

A path that is already gone is reported and skipped rather than refused: a batch re-run after a
partial failure should finish, not fail on its own earlier success. When nothing is left to remove the
run says so and exits 0 - nothing is committed here, so there is no empty commit to guard against.

The removal is `git rm` in the clone given by --photos, else $ATLAS_PHOTOS, else ../atlas-photos beside
this repo. This door does not commit and does not push: the files come out of the index and the working
tree, and the commit is a separate, visible step.
"""
import argparse
import json
import os
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CITY_DIR = os.path.join(REPO, 'data', 'cities')


def photos_repo(explicit=None):
    for cand in (explicit, os.environ.get('ATLAS_PHOTOS'),
                 os.path.join(os.path.dirname(REPO), 'atlas-photos'), '/tmp/atlas-photos'):
        if cand and os.path.isdir(os.path.join(cand, '.git')):
            return cand
    return None


def default_row_files():
    out = []
    if os.path.isdir(CITY_DIR):
        for name in sorted(os.listdir(CITY_DIR)):
            if name.endswith('.json') and name != 'index.json':
                out.append(os.path.join(CITY_DIR, name))
    return out


def walk_rows(node, where, out):
    """Every dict that looks like a row: it names a frame, or it carries a list of them."""
    if isinstance(node, dict):
        name = node.get('name') or node.get('id') or node.get('slug') or ''
        pf = node.get('photo_file')
        if isinstance(pf, str) and pf:
            out.append((pf, where, name, 'photo_file'))
        for field in ('photos', 'imgs'):
            for u in (node.get(field) or []):
                if isinstance(u, str) and u:
                    out.append((u, where, name, field))
        for v in node.values():
            walk_rows(v, where, out)
    elif isinstance(node, list):
        for v in node:
            walk_rows(v, where, out)


def references(paths, row_files):
    hits = {p: [] for p in paths}
    for f in row_files:
        try:
            doc = json.load(open(f, encoding='utf-8'))
        except Exception as exc:
            print('REFUSING: cannot read %s: %s' % (f, exc), file=sys.stderr)
            return None
        found = []
        walk_rows(doc, os.path.basename(f), found)
        for path, where, name, field in found:
            if path in hits:
                hits[path].append((where, name, field))
    return hits


def paths_from_patch(path):
    data = json.load(open(path, encoding='utf-8'))
    if isinstance(data, dict):
        got = data.get('retired_photo_file', data.get('retired'))
        if not isinstance(got, list):
            raise SystemExit('%s carries neither retired_photo_file nor retired' % path)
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
    ap.add_argument('patch', nargs='*', help='patch json carrying the retired list')
    ap.add_argument('--list', action='append', default=[], help='text file, one path per line')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--photos', default=None, help='path to the photos clone')
    ap.add_argument('--flat', action='store_true',
                    help='the tree keeps photos flat (photos/<file>) rather than photos/<city>/<file>')
    ap.add_argument('--rows-from', action='append', default=[],
                    help='JSON file holding the rows to check; default is the atlas city files')
    a = ap.parse_args(argv)

    if not a.patch and not a.list:
        ap.error('give at least one patch or --list')

    wanted = []
    for p in a.patch:
        wanted.extend(paths_from_patch(p))
    for l in a.list:
        wanted.extend(paths_from_list(l))
    seen = set()
    paths = [p for p in wanted if not (p in seen or seen.add(p))]
    if not paths:
        print('nothing to retire: the batch names no path')
        return 0

    bad_shape = []
    for p in paths:
        if not p.startswith('photos/'):
            bad_shape.append(p)
        elif a.flat and p.count('/') != 1:
            bad_shape.append(p)
        elif not a.flat and p.count('/') < 2:
            bad_shape.append(p)
    if bad_shape:
        for p in bad_shape:
            print('REFUSING: %s is not shaped like a frame in this tree (%s)'
                  % (p, 'photos/<file>' if a.flat else 'photos/<city>/<file>'), file=sys.stderr)
        return 3

    row_files = a.rows_from or default_row_files()
    if not row_files:
        print('REFUSING: no row files to check against; pass --rows-from', file=sys.stderr)
        return 3
    hits = references(paths, row_files)
    if hits is None:
        return 3
    referenced = {p: v for p, v in hits.items() if v}
    if referenced:
        for p, v in sorted(referenced.items()):
            print('REFUSING: %s is still referenced by %d row(s):' % (p, len(v)), file=sys.stderr)
            for where, name, field in v[:8]:
                print('    %s %s (%s)' % (where, name, field), file=sys.stderr)
        print('nothing removed: a batch removes all of its files or none of them', file=sys.stderr)
        return 3

    photos = photos_repo(a.photos)
    if not photos:
        print('REFUSING: no photos clone found; pass --photos, set ATLAS_PHOTOS, or keep one beside '
              'this repo', file=sys.stderr)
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
