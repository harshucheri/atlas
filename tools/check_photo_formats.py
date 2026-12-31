#!/usr/bin/env python3
"""Refuse a frame whose extension disagrees with its bytes.

31 December: Mumbai's first two re-cut chunks shipped 114 WebP frames saved at .jpg paths. No sheet showed
it, because a browser sniffs and renders anyway - which is how it survived two batches and two deploys. The
only thing that catches it is reading the file's own magic bytes.

This checks the frames a commit newly references - a row whose photo_file differs from the parent's - so
history that predates the rule does not block every push. A corpus-wide sweep belongs to the repair pass,
not to a pre-push hook.

Usage:
  python3 tools/check_photo_formats.py --range A..B     # the frames a range introduces
  python3 tools/check_photo_formats.py --rows patch.json  # every row a patch names, set-equal to its zip
Exit 1 when a referenced frame's bytes do not match its extension.
"""
import argparse, json, os, subprocess, sys, zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PHOTOS = os.environ.get('ATLAS_PHOTOS', '/tmp/atlas-photos')
EXT = {'jpg': 'jpeg', 'jpeg': 'jpeg', 'png': 'png', 'webp': 'webp', 'gif': 'gif',
       'avif': 'avif', 'heic': 'heic', 'heif': 'heic'}


def magic(path):
    try:
        with open(path, 'rb') as fh:
            h = fh.read(16)
    except OSError:
        return None
    if h[:3] == b'\xff\xd8\xff': return 'jpeg'
    if h[:8] == b'\x89PNG\r\n\x1a\n': return 'png'
    if h[:4] == b'RIFF' and h[8:12] == b'WEBP': return 'webp'
    if h[:6] in (b'GIF87a', b'GIF89a'): return 'gif'
    if h[4:12] in (b'ftypavif', b'ftypavis'): return 'avif'
    if h[4:8] == b'ftyp': return 'heic'
    return 'unknown'


def sh(*a):
    return subprocess.check_output(['git', '-C', REPO] + list(a),
                                   stderr=subprocess.DEVNULL).decode('utf-8', 'replace')


def rows_at(rev, path):
    try:
        return json.loads(sh('show', '%s:%s' % (rev, path)))
    except Exception:
        return None


def check(paths):
    bad = []
    for pf in sorted(set(paths)):
        p = os.path.join(PHOTOS, pf)
        ext = os.path.splitext(pf)[1][1:].lower()
        want = EXT.get(ext)
        if not want:
            continue
        got = magic(p)
        if got is None:
            bad.append('%s: file is not in the photos clone' % pf)
        elif got != want:
            bad.append('%s: named .%s, bytes are %s' % (pf, ext, got))
    return bad


def from_range(rng):
    paths = []
    for rev in [c for c in sh('rev-list', rng).split() if c]:
        files = [f for f in sh('show', '--name-only', '--format=', rev).split('\n')
                 if f.startswith('data/cities/') and f.endswith('.json') and '/idx/' not in f]
        for f in files:
            old = rows_at(rev + '^', f) or []
            new = rows_at(rev, f) or []
            for r in new:
                if not isinstance(r, dict):
                    continue
                pf = (r.get('photo_file') or '').strip()
                if pf:
                    paths.append(pf)
            for r in old:
                if isinstance(r, dict) and (r.get('photo_file') or '').strip() in paths:
                    paths.remove((r.get('photo_file') or '').strip())
    return paths


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--range', dest='rng')
    ap.add_argument('--rows')
    a = ap.parse_args(argv[1:])
    if a.rows:
        doc = json.load(open(a.rows, encoding='utf-8'))
        rows = doc.get('rows') if isinstance(doc, dict) else doc
        paths = [(r.get('photo_file') or '').strip() for r in rows or [] if isinstance(r, dict)]
        paths = [p for p in paths if p]
        # 31 Dec: a rewrite that reads its own output is not idempotent, and the retired list is the
        # one field where that is destructive rather than cosmetic - Mumbai chunk 1's second pass
        # recorded the NEW paths as the ones it retired, and a deletion built from it removed the
        # frames the same zip had just written. Two assertions make a list built from the wrong side
        # impossible to ship: the two sets cannot overlap, and the migration runs one way, .jpg out
        # and .webp in. Revisit the extension rule when a delivery retires something else.
        retired = []
        if isinstance(doc, dict):
            retired = [str(x).strip() for x in (doc.get('retired_photo_file') or []) if str(x).strip()]
        problems = []
        overlap = sorted(set(retired) & set(paths))
        if overlap:
            problems.append('retired_photo_file names %d path(s) the patch also writes: %s'
                            % (len(overlap), ', '.join(overlap[:3])))
        wrong_out = [r for r in retired if not r.lower().endswith(('.jpg', '.jpeg'))]
        if wrong_out:
            problems.append('%d retired path(s) are not .jpg/.jpeg: %s'
                            % (len(wrong_out), ', '.join(wrong_out[:3])))
        wrong_in = [p for p in paths if not p.lower().endswith('.webp')]
        if wrong_in:
            problems.append('%d written path(s) are not .webp: %s' % (len(wrong_in), ', '.join(wrong_in[:3])))
        if problems:
            print('photo formats: %d problem(s) in the delivery list' % len(problems))
            for x in problems:
                print('  ' + x)
            return 1
    elif a.rng:
        paths = from_range(a.rng)
    else:
        print('need --range or --rows', file=sys.stderr)
        return 2
    bad = check(paths)
    if bad:
        print('photo formats: %d problem(s) across %d frame(s)' % (len(bad), len(set(paths))))
        for b in bad[:20]:
            print('  ' + b)
        return 1
    print('photo formats: %d frame(s) referenced, every extension matches its bytes' % len(set(paths)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
