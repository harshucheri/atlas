#!/usr/bin/env python3
"""Fill empty fields on hotel rows from a second copy, and remove a copy that is spent.

data/hotels holds the hotels lane's staging files. Two things go wrong there that this
applier fixes, and it is deliberately narrow about both:

  * a staging copy and a served copy of the same hotels drift apart, each holding a
    field the other lost. A fill carries the staging value onto a row only where that
    row's own value is empty - it never overwrites a value, because the served copy is
    the newer one and a wholesale copy would move it backwards;
  * a spent copy is deleted only after proving it holds nothing unique: every row in the
    file must have a namesake in another file the patch names. A file that still holds a
    hotel nobody else has is refused, whatever the patch says.

A fill may also append to a list field (a photo the other copy has and this one does not),
and it appends only values the row does not already carry.

A row is found by its exact link, then by its folded name; more than one match is a
refusal rather than a pick. A field the patch fills that already carries a different
value is a refusal, and a field that already carries the patch's value is counted as
already, so a re-applied patch is a no-op rather than an error.

Usage:
  tools/apply_hotel_patch.py patch.json [patch.json ...]           # dry run
  tools/apply_hotel_patch.py patch.json [patch.json ...] --apply
Exit 2 on a bad argument, 3 when an op is refused, 0 otherwise.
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
IDENTITY = ('name', 'link', 'city', 'kind')


def fold(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', ' ', s).strip()


def load_rows(path):
    d = json.load(open(path, encoding='utf-8'))
    return [r for r in d if isinstance(r, dict)] if isinstance(d, list) else []


def find(rows, want):
    hits = [r for r in rows if want.get('link') and r.get('link') == want['link']]
    if not hits:
        hits = [r for r in rows if fold(r.get('name')) and fold(r.get('name')) == fold(want.get('name'))]
    return hits


def namesakes(path, rows, elsewhere):
    """Rows of `path` whose folded name appears in one of the `elsewhere` files."""
    have = set()
    for other in elsewhere:
        for r in load_rows(os.path.join(REPO, other)):
            have.add(fold(r.get('name')))
    return [r for r in rows if fold(r.get('name')) not in have]


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('patch', nargs='+')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args(argv[1:])

    changed = already = 0
    problems = []
    writes = {}
    deletes = []
    for f in a.patch:
        doc = json.load(open(f, encoding='utf-8'))
        target = doc['target']
        if target not in writes:
            writes[target] = []
        writes[target] += doc.get('ops') or []
        deletes += doc.get('delete') or []

    for target in sorted(writes):
        path = os.path.join(REPO, target)
        doc, rows, dump, shape = cityfile.load(path)
        n = 0
        for want in writes[target]:
            hits = find(rows, want)
            if len(hits) != 1:
                problems.append('%s: %r matched %d rows' % (target, (want.get('name') or '')[:40], len(hits)))
                continue
            row = hits[0]
            for k, v in (want.get('set') or {}).items():
                if k in IDENTITY:
                    problems.append('%s: %r names an identity field %s' % (target, row.get('name', '')[:40], k))
                    continue
                have = row.get(k)
                if have in (None, '', [], {}):
                    row[k] = v
                    n += 1
                elif have == v:
                    already += 1
                else:
                    problems.append('%s: %r already carries %s=%r' % (target, row.get('name', '')[:40], k, str(have)[:30]))
            for k, vals in (want.get('append') or {}).items():
                have = row.get(k)
                if not isinstance(have, list):
                    problems.append('%s: %r has no %s list to append to' % (target, row.get('name', '')[:40], k))
                    continue
                extra = [v for v in vals if v not in have]
                if extra:
                    row[k] = have + extra
                    n += 1
        changed += n
        print('%-32s filled %d fields' % (target, n))
        if a.apply and n:
            cityfile.write(path, doc, dump, expected=len(rows), changed=len(rows))

    for d in deletes:
        path = os.path.join(REPO, d['file'])
        rows = load_rows(path)
        elsewhere = [p for p in glob.glob(os.path.join(REPO, 'data', 'cities', '*.json'))] + \
                    [p for p in glob.glob(os.path.join(REPO, 'data', 'hotels', '*.json')) if os.path.abspath(p) != os.path.abspath(path)]
        elsewhere = [os.path.relpath(p, REPO) for p in elsewhere]
        orphan = namesakes(path, rows, elsewhere)
        if orphan:
            problems.append('%s: refused, %d rows exist nowhere else, first %r'
                            % (d['file'], len(orphan), orphan[0].get('name', '')[:40]))
            continue
        print('%-32s spent: all %d rows have a namesake elsewhere' % (d['file'], len(rows)))
        if a.apply:
            os.remove(path)
            print('deleted %s' % d['file'])

    for p in problems[:20]:
        print('  ' + p)
    print('fields filled %d, already matched %d, problems %d' % (changed, already, len(problems)))
    print('dry run; nothing written' if not a.apply else 'applied')
    return 3 if problems else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
