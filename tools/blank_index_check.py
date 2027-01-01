#!/usr/bin/env python3
"""Check every blank record against the row its index points at.

1 Jan: the applier used to blank rows[idx] on the record's word, so a record whose index had
drifted blanked whatever venue moved into that slot. This walks every blanks record in the tree
and answers one question per record: does its index still point at the row its link names?

  ok            the index points at the row the link names
  MOVED         the index points at a different row - the blank may have landed on the wrong venue
  no row        the link names no row at all (a retirement whose record stayed behind)
  no index      the record carries no idx, so no applier run ever used it
"""
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile
from strip_blank_hotlinks import load_records, key, ALIAS

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    cities = {}
    for path in sorted(glob.glob(os.path.join(REPO, 'tools', 'blanks-*.json'))):
        base = os.path.basename(path)
        stem = re.sub(r'-\d+$', '', base[len('blanks-'):-5])
        slug = ALIAS.get(stem) or cityfile.resolve_city(stem)
        if slug:
            cities.setdefault(slug, []).append(path)
    moved, norow, noidx, ok, nrec = [], [], 0, 0, 0
    for slug in sorted(cities):
        cpath = os.path.join(REPO, 'data', 'cities', slug + '.json')
        if not os.path.exists(cpath):
            continue
        doc = json.load(open(cpath, encoding='utf-8'))
        rows = doc if isinstance(doc, list) else doc.get('rows') or []
        by = {}
        for i, r in enumerate(rows):
            if isinstance(r, dict) and key(r)[1]:
                by.setdefault(key(r)[1], []).append(i)
        for path in cities[slug]:
            for rec in load_records(path) or []:
                nrec += 1
                if 'idx' not in rec:
                    noidx += 1
                    continue
                i = rec['idx']
                hits = by.get(key(rec)[1], [])
                if not hits:
                    norow.append((slug, os.path.basename(path), rec.get('name'), i))
                    continue
                if i < len(rows) and key(rows[i])[1] == key(rec)[1]:
                    ok += 1
                    continue
                tgt = rows[i] if i < len(rows) else {}
                moved.append((slug, os.path.basename(path), rec.get('name'), i + 1,
                              tgt.get('name'), (tgt.get('frame_note') or '')[:40],
                              [h + 1 for h in hits]))
    print('records %d: ok %d, MOVED %d, no row %d, no index %d' % (nrec, ok, len(moved), len(norow), noidx))
    for slug, base, name, idx, tgt, note, hits in moved:
        print('MOVED %-12s %-28s %-34s idx %d -> row %r %s (its link is at row %s)'
              % (slug, base, (name or '')[:34], idx, tgt, ('note: ' + note) if note else '(no note)', hits))
    for slug, base, name, idx in norow:
        print('NO ROW %-12s %-28s %s (idx %d)' % (slug, base, name, idx))
    return 0


if __name__ == '__main__':
    sys.exit(main())
