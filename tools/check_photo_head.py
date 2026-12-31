#!/usr/bin/env python3
"""A city commit must not reference a frame the photo repo does not have yet.

31 December: Lviv's city commit went out before its photos commit, so data/photov/lviv.json was built
from a photo repo HEAD that did not yet contain the 111 new frames, and every version hash in it was
wrong until a rebuild. The page looked fine - the frames loaded by path - and the only thing that
caught it was a `git status` in the photos clone afterwards.

The check is narrower than an ancestry test and catches more: for every city file the range changes,
read the photo_file values that are new in that range and assert each one exists in the photos repo at
its HEAD. A frame that has not been committed there is exactly the failure, whether the cause is
ordering, a forgotten `git add`, or a zip that was unpacked and never committed.

The photos clone is looked for at $ATLAS_PHOTOS, then beside this repo as ../atlas-photos. When it is
not there the check prints that it could not run and passes - a check that cannot see the other repo
must say so rather than pretend to have passed.

Usage: python3 tools/check_photo_head.py --range A..B
Exit 1 when a referenced frame is missing from the photos HEAD.
"""
import argparse, json, os, subprocess, sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = {'index', 'search', 'suggest', 'geo', 'url-only', 'url-only-sources'}


def git(*args, cwd=REPO):
    return subprocess.check_output(['git', '-C', cwd] + list(args), stderr=subprocess.DEVNULL).decode('utf-8', 'replace')


def photos_repo():
    for cand in (os.environ.get('ATLAS_PHOTOS'), os.path.join(os.path.dirname(REPO), 'atlas-photos')):
        if cand and os.path.isdir(os.path.join(cand, '.git')):
            return cand
    return None


def rows_at(rev, path):
    try:
        doc = json.loads(git('show', '%s:%s' % (rev, path)))
    except Exception:
        return None
    return doc if isinstance(doc, list) else (doc.get('rows') or [])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--range', required=True)
    a = ap.parse_args()
    lo, _, hi = a.range.partition('..')
    try:
        files = git('diff', '--name-only', lo or 'HEAD~1', hi or 'HEAD', '--', 'data/cities').split()
    except Exception:
        return 0
    files = [f for f in files if f.count('/') == 2 and f.endswith('.json') and f.split('/')[-1][:-5] not in SKIP]
    if not files:
        return 0
    photos = photos_repo()
    missing = []
    checked = 0
    for f in files:
        old = rows_at(lo or 'HEAD~1', f) or []
        new = rows_at(hi or 'HEAD', f) or []
        was = {r.get('photo_file') for r in old if r.get('photo_file')}
        for r in new:
            pf = r.get('photo_file')
            if not pf or pf in was:
                continue
            checked += 1
            if photos is None:
                continue
            try:
                git('cat-file', '-e', 'HEAD:%s' % pf, cwd=photos)
            except Exception:
                missing.append((f, r.get('name'), pf))
    if photos is None:
        print('photo-head: %d new frame(s) referenced and no photos clone to check them against '
              '(set ATLAS_PHOTOS or keep ../atlas-photos) - NOT CHECKED' % checked)
        return 0
    if missing:
        print('photo-head: %d of %d referenced frame(s) are not in the photos repo at HEAD:' % (len(missing), checked))
        for f, n, pf in missing[:10]:
            print('  %s  %s  %s' % (f, n, pf))
        print('photo-head: commit and push the photos first, then rebuild the photov map')
        return 1
    print('photo-head: %d new frame(s) referenced, all present in the photos repo at HEAD' % checked)
    return 0


if __name__ == '__main__':
    sys.exit(main())
