#!/usr/bin/env python3
"""Remove a frame that two rows share, from the row that does not own it.

An image URL used by more than one row is a photograph of one venue, so it is
evidence for at most one of them. The sweep finds the pairs; this applier writes
the verdicts, and it is deliberately narrow:

  - a row is found by its exact link in the file the patch names, and that link
    must match one row;
  - the row's name must fold to the name the patch gives it, so a stale name is a
    refusal rather than a silent removal from whatever row now holds the link;
  - every URL the patch removes must be on the row, in whichever of the image
    fields it sits - a URL that is not there is a patch written against a file
    that has moved on, and it stops the run;
  - a row that ends with no image at all must be declared in the patch's blanks,
    because an empty frame is a decision and not a side effect of a removal;
  - a row the patch does not name is never touched.

The keeper is recorded in the patch and not asserted here. After the removals the
applier prints every row in the tree that still holds each removed URL, so a
frame that is still shared shows up in the run instead of being discovered later.
Where a shared frame is really one venue in two rows, that is an attach case for
the dedupe lane: this applier removes photographs, it never merges or deletes rows.

Usage:
  tools/apply_shared_frame_patch.py patch.json            # dry run
  tools/apply_shared_frame_patch.py patch.json --apply
Exit 2 on a bad argument or unreadable patch, 3 when an op is refused, 0 otherwise.
"""
import argparse
import glob
import json
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STR_FIELDS = ('photo', 'img', 'image', 'photo_url', 'thumb', 'thumbnail')
LIST_FIELDS = ('imgs', 'photos', 'images', 'photo_urls')


def fold(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', ' ', s).strip()


def urls_of(row):
    out = []
    for k in STR_FIELDS:
        v = row.get(k)
        if isinstance(v, str) and v.startswith('http'):
            out.append(v)
    for k in LIST_FIELDS:
        v = row.get(k)
        if isinstance(v, list):
            out += [x for x in v if isinstance(x, str) and x.startswith('http')]
    return out


def has_image(row):
    """A curated frame counts: photo_file is an image even though it is a path, not a URL."""
    return bool((row.get('photo_file') or '').strip()) or bool(urls_of(row))


def remove_url(row, url):
    """Drop one URL from every image field it sits in. Returns the number of hits."""
    hits = 0
    for k in STR_FIELDS:
        if row.get(k) == url:
            row[k] = ''
            hits += 1
    for k in LIST_FIELDS:
        v = row.get(k)
        if isinstance(v, list) and url in v:
            row[k] = [x for x in v if x != url]
            hits += 1
    return hits


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('patch')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args(argv[1:])

    patch = json.load(open(a.patch, encoding='utf-8'))
    ops = patch.get('ops') or []
    blanks = patch.get('blanks') or []
    if not ops:
        print('REFUSING: the patch carries no ops', file=sys.stderr)
        return 2

    blank_keys = {(b['file'], int(b['row']['idx'])) for b in blanks}
    by_file = {}
    for o in ops:
        by_file.setdefault(o['file'], []).append(o)

    removed = []
    changed = 0
    touched = set()
    for path in sorted(by_file):
        doc, rows, dumper, shape = cityfile.load(os.path.join(REPO, path))
        print('%s shape %s rows %d' % (path, shape, len(rows)))
        by_link = {}
        for i, r in enumerate(rows):
            # 1 Jan: an empty link indexed every row that carries none, so a patch row with no
            # link could match one. Only a stated link is an identity.
            if (r.get('link') or '').strip():
                by_link.setdefault(r.get('link'), []).append(i)
        for o in by_file[path]:
            row = o['row']
            if not (row.get('link') or '').strip():
                print('REFUSING: an op names no link, so nothing identifies the row: %r'
                      % (row.get('name') or row.get('idx')), file=sys.stderr)
                return 3
            if not fold(row.get('name')):
                print('REFUSING: an op names no name to corroborate its link: %s'
                      % row['link'][:60], file=sys.stderr)
                return 3
            idxs = by_link.get(row['link'], [])
            if len(idxs) != 1:
                print('REFUSING: link matches %d rows: %s' % (len(idxs), row['name']), file=sys.stderr)
                return 3
            i = idxs[0]
            r = rows[i]
            if i != int(row['idx']):
                print('REFUSING: %s is row %d in the patch but row %d in the file'
                      % (row['name'], int(row['idx']), i), file=sys.stderr)
                return 3
            if fold(r.get('name')) != fold(row['name']):
                print('REFUSING: row %d is %r, the patch says %r'
                      % (i, r.get('name'), row['name']), file=sys.stderr)
                return 3
            have = set(urls_of(r))
            missing = [u for u in o['remove'] if u not in have]
            if missing:
                print('REFUSING: %s does not hold %d of the URLs to remove, first %s'
                      % (row['name'], len(missing), missing[0][:80]), file=sys.stderr)
                return 3
            for u in o['remove']:
                remove_url(r, u)
                removed.append(u)
            if not has_image(r) and (path, i) not in blank_keys:
                print('REFUSING: %s ends with no image and is not declared a blank' % row['name'],
                      file=sys.stderr)
                return 3
            touched.add((path, i))
            changed += 1
            print('  %-46s -%d frames%s' % (row['name'][:46], len(o['remove']),
                                            '  BLANK' if not has_image(r) else ''))
        if a.apply:
            cityfile.write(os.path.join(REPO, path), doc, dumper, expected=len(by_file[path]),
                           changed=len(by_file[path]))

    print('rows changed %d, blanks declared %d, urls removed %d' % (changed, len(blanks), len(removed)))

    # what still holds each removed URL: the keeper is fine, two holders is not.
    # Only meaningful on the applied tree, so a dry run stops here rather than
    # reporting every row as still shared because nothing was written.
    if not a.apply:
        print('dry run')
        return 0
    still = {}
    for path in sorted(glob.glob(os.path.join(REPO, 'data', 'cities', '*.json')) +
                       glob.glob(os.path.join(REPO, 'data', 'hotels', '*.json'))):
        try:
            rows = json.load(open(path, encoding='utf-8'))
        except Exception:
            continue
        if not isinstance(rows, list):
            continue
        for i, r in enumerate(rows):
            if not isinstance(r, dict):
                continue
            for u in set(urls_of(r)):
                if u in removed:
                    still.setdefault(u, []).append((os.path.relpath(path, REPO), i, r.get('name', '')))
    for u in sorted(set(removed)):
        holders = still.get(u, [])
        if len(holders) > 1:
            print('STILL SHARED: %s' % u[:90])
            for h in holders:
                print('    %s %d %s' % h)
        elif not holders:
            print('gone from the tree: %s' % u[:70])
    print('applied')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
