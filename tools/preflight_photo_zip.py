#!/usr/bin/env python3
"""Read a photo zip's member names and refuse the batch before anything is extracted.

This exists because of a real loss. Dusseldorf holds two listings called Cloud Kitchen, the first
already owned photos/dusseldorf/cloud-kitchen.webp, and a batch's frame for the second was named the
same. Unzipping wrote the file before any check could object, so the first listing's picture was
replaced by the second's - silently, and only visible on git status afterwards. A check that runs
after extraction is not a check.

  tools/preflight_photo_zip.py frames.zip --city dusseldorf [--patch patch.json]
                                            [--rename OLD=NEW]... [--rows-from city.json]

It reads the archive's names and nothing else. Against the city file it sorts every member into:

  addition    no row carries the name - fine.
  re-cut      exactly the row the patch says is being re-cut carries it - fine, that is the same path
              taking new bytes. When another row also carries the file it says so, because that row's
              picture changes too.
  collision   a row carries the name and the patch does not claim it for that row - refused, naming
              the row. This is the Cloud Kitchen shape: the file would be overwritten.

It also refuses when:

  - the archive cannot be read, or holds no files;
  - two members land on the same path;
  - a member is not shaped like a frame for this city, or is not an image the build can use;
  - --patch is given and the archive's names and the patch's names are not the same set - a file
    nobody claims, or a row whose frame is missing from the archive;
  - the city file cannot be read, or a row's photo_file is not a string, because then "is this name
    taken" has no answer and an unanswerable question is a refusal here, not a pass.

--rename records an intentional rename, so the Cloud Kitchen case has a shape that passes: the archive
holds cloud-kitchen.webp, the patch names cloud-kitchen-2.webp, and --rename says the first is written
as the second. Nothing is written, moved or removed by this tool. Exit 0 means extract; 3 means do not.
"""
import argparse
import json
import os
import re
import sys
import zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CITY_DIR = os.path.join(REPO, 'data', 'cities')
IMAGE_EXT = ('.jpg', '.jpeg', '.webp', '.png')
PLACE_ID = re.compile(r'(?:place_id[=:]|!19s)([A-Za-z0-9_-]{10,})')


def rows_of(doc):
    if isinstance(doc, list):
        return doc
    if isinstance(doc, dict) and isinstance(doc.get('rows'), list):
        return doc['rows']
    return []


def place_ids(link):
    return set(PLACE_ID.findall(link or ''))


def members(zip_path, city):
    try:
        with zipfile.ZipFile(zip_path) as z:
            names = [n for n in z.namelist() if not n.endswith('/')]
    except Exception as exc:
        print('REFUSING: cannot read %s: %s' % (zip_path, exc), file=sys.stderr)
        return None
    if not names:
        print('REFUSING: %s holds no files' % zip_path, file=sys.stderr)
        return None
    out = []
    for n in names:
        p = n.lstrip('./')
        if not p.startswith('photos/'):
            p = 'photos/%s/%s' % (city, os.path.basename(p))
        out.append(p)
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('zip')
    ap.add_argument('--city', required=True)
    ap.add_argument('--patch', default=None, help='the patch that pairs these frames with rows')
    ap.add_argument('--rename', action='append', default=[], metavar='OLD=NEW',
                    help='the archive holds OLD and it is written as NEW')
    ap.add_argument('--rows-from', default=None,
                    help='city json to check against (default: the live city file)')
    a = ap.parse_args(argv)

    city = a.city.strip().lower()
    paths = members(a.zip, city)
    if paths is None:
        return 3

    renames = {}
    for r in a.rename:
        if '=' not in r:
            print('REFUSING: --rename %r is not OLD=NEW' % r, file=sys.stderr)
            return 3
        old, new = [x.strip() for x in r.split('=', 1)]
        if old not in paths:
            print('REFUSING: --rename names %s, which is not in the archive' % old, file=sys.stderr)
            return 3
        renames[old] = new
    written = [renames.get(p, p) for p in paths]

    dupes = sorted({p for p in written if written.count(p) > 1})
    if dupes:
        for p in dupes:
            print('REFUSING: %s would be written more than once' % p, file=sys.stderr)
        return 3

    bad = [p for p in written
           if not p.startswith('photos/%s/' % city) or not p.lower().endswith(IMAGE_EXT)]
    if bad:
        for p in bad:
            print('REFUSING: %s is not a usable frame for %s (photos/%s/<file>, known extension)'
                  % (p, city, city), file=sys.stderr)
        return 3

    rows_path = a.rows_from or os.path.join(CITY_DIR, city + '.json')
    if not os.path.exists(rows_path):
        print('REFUSING: no city file at %s' % rows_path, file=sys.stderr)
        return 3
    try:
        rows = rows_of(json.load(open(rows_path, encoding='utf-8')))
    except Exception as exc:
        print('REFUSING: cannot read %s: %s' % (rows_path, exc), file=sys.stderr)
        return 3

    holders = {}
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            continue
        pf = r.get('photo_file')
        if pf is None or pf == '':
            continue
        if not isinstance(pf, str):
            print('REFUSING: row %d carries a photo_file that is not a string (%r), so whether a name '
                  'is taken has no answer' % (i + 1, pf), file=sys.stderr)
            return 3
        holders.setdefault(pf.strip(), []).append(i)

    # Which row each patch path is for, by link then place id.
    claim = {}
    if a.patch:
        try:
            patch = json.load(open(a.patch, encoding='utf-8'))
        except Exception as exc:
            print('REFUSING: cannot read the patch %s: %s' % (a.patch, exc), file=sys.stderr)
            return 3
        prows = patch.get('rows') or patch.get('patch') or []
        for p in prows:
            pf = (p.get('photo_file') or '').strip()
            if not pf:
                continue
            pids = place_ids(p.get('link')) | ({p['place_id']} if p.get('place_id') else set())
            cand = [i for i, r in enumerate(rows)
                    if (p.get('link') and r.get('link') == p.get('link'))
                    or (pids and place_ids(r.get('link')) & pids)]
            claim[pf] = cand
        unclaimed = sorted(set(written) - set(claim))
        missing = sorted(set(claim) - set(written))
        if unclaimed:
            for p in unclaimed:
                print('REFUSING: %s is in the archive but no patch row names it' % p, file=sys.stderr)
            return 3
        if missing:
            for p in missing:
                print('REFUSING: the patch names %s but the archive does not hold it' % p, file=sys.stderr)
            return 3

    collisions, additions, recuts = [], [], []
    for p in written:
        held = holders.get(p, [])
        if not held:
            additions.append(p)
            continue
        cand = claim.get(p, [])
        if len(cand) == 1 and cand[0] in held:
            recuts.append((p, cand[0], [i for i in held if i != cand[0]]))
        else:
            collisions.append((p, held))
    if collisions:
        for p, idxs in collisions:
            for i in idxs:
                print('REFUSING: %s is already carried by row %d (%s) in %s'
                      % (p, i + 1, rows[i].get('name'), city), file=sys.stderr)
        print('nothing extracted: a name that is taken would be overwritten. Give the frame its own '
              'path in the patch and pass --rename, or say which row is being re-cut.', file=sys.stderr)
        return 3

    print('preflight ok: %d member(s) - %d addition(s), %d re-cut(s), 0 taken'
          % (len(written), len(additions), len(recuts)))
    for p in written:
        if p in renames.values():
            old = [k for k, v in renames.items() if v == p][0]
            print('  renamed on the way in: %s -> %s' % (old, p))
    for p, i, others in recuts:
        print('  re-cut of row %d (%s): %s' % (i + 1, rows[i].get('name'), p))
        for j in others:
            print('    note: row %d (%s) carries the same file, so its picture changes too'
                  % (j + 1, rows[j].get('name')))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
