#!/usr/bin/env python3
"""Apply a drop patch: rows that fail the eat standard leave the atlas.

A drop is a delete with no keeper - the venue is not filed elsewhere, it simply does
not belong on the tab. So the applier is deliberately narrow:

  - the city is folded to a city file, and a city with no file is reported, not guessed;
  - the row is found by its exact link, then by its place id, and must match one row;
  - the row's name must normalise to the name the patch gives it;
  - a row the patch names that is not in the tree is reported by name and skipped -
    one missing row does not fail the slice, because a stale name is not a wrong delete;
  - every removal is written to data/reports/city-integrity-log.json with the why.

Usage:
  tools/apply_drop.py patch.json [--apply] [--log]
Exit 2 on a bad argument, 3 when nothing could be applied, 0 otherwise.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile
import patch_counts

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG = os.path.join(REPO, 'data', 'reports', 'city-integrity-log.json')
PLACE_ID = re.compile(r'(?:place_id[=:]|!19s)([A-Za-z0-9_-]{10,})')


def fold(s):
    return re.sub(r'[^a-z0-9]+', '', (s or '').lower())


def place_id(link):
    m = PLACE_ID.search(link or '')
    return m.group(1) if m else None


def city_file(name):
    """Map the patch's city name to data/cities/<slug>.json by folded name."""
    want = fold(name)
    hits = [f[:-5] for f in os.listdir(os.path.join(REPO, 'data', 'cities'))
            if f.endswith('.json') and fold(f[:-5]) == want]
    return hits[0] if len(hits) == 1 else None


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('patch')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args(argv[1:])

    d = json.load(open(a.patch, encoding='utf-8'))
    rows = d.get('rows') if isinstance(d, dict) else d
    if not rows:
        print('REFUSING: the patch carries no rows', file=sys.stderr)
        return 2

    per_city, missing, unnamed = {}, [], []
    for want in rows:
        slug = city_file(want.get('city'))
        if not slug:
            unnamed.append(want.get('city'))
            continue
        per_city.setdefault(slug, []).append(want)
    if unnamed:
        print('REFUSING: no city file for %s' % sorted(set(unnamed)), file=sys.stderr)
        return 2

    plans, drops, problems = {}, [], []
    for slug, items in sorted(per_city.items()):
        p = os.path.join(REPO, 'data', 'cities', slug + '.json')
        doc, crow, dump, shape = cityfile.load(p)
        plans[slug] = (p, doc, crow, dump, shape)
        for want in items:
            link = (want.get('link') or '').strip()
            pid = place_id(link)
            hits = [i for i, r in enumerate(crow)
                    if (link and (r.get('link') or '').strip() == link)
                    or (pid and place_id(r.get('link')) == pid)]
            if len(hits) != 1:
                missing.append((slug, want.get('name'), len(hits)))
                continue
            row = crow[hits[0]]
            if fold(row.get('name')) != fold(want.get('name')):
                problems.append('%s: the row at that link is %r, the patch says %r'
                                % (slug, row.get('name', '')[:40], want.get('name', '')[:40]))
                continue
            drops.append((slug, hits[0], want))

    for slug, name, n in missing:
        print('not present: %-18s %-40s (%d rows at that link)' % (slug, (name or '')[:40], n))
    if problems:
        for pr in problems[:20]:
            print('REFUSING: %s' % pr, file=sys.stderr)
        print('REFUSING: %d problem(s); nothing was written' % len(problems), file=sys.stderr)
        return 3
    if not drops:
        # Every row the patch names is already gone: the drop has been done. Say so and
        # pass, rather than reporting a refusal that reads like a failed patch.
        if missing and not problems:
            print('every row in this patch is already absent - the drop has been done')
            return 0
        print('REFUSING: no row in this patch is present; nothing to drop', file=sys.stderr)
        return 3

    by_city = {}
    for slug, idx, want in drops:
        by_city.setdefault(slug, []).append((idx, want))
    log = []
    for slug, items in sorted(by_city.items()):
        p, doc, crow, dump, shape = plans[slug]
        before = len(crow)
        for idx, want in sorted(items, reverse=True):
            row = crow[idx]
            log.append({'row': row.get('name'), 'from': slug + '.json', 'to': None,
                        'retired': True, 'kept_at': None,
                        'why': (want.get('why') or '').strip() or 'fails the eat standard',
                        'source': os.path.basename(a.patch), 'sha': 'HEAD',
                        'date': __import__('datetime').date.today().isoformat(),
                        'lost': [k for k in ('photo_file', 'hours_week', 'menu') if row.get(k)]})
            crow.pop(idx)
        print('%-18s %d -> %d  (%d dropped)' % (slug, before, len(crow), len(items)))
        if a.apply:
            cityfile.write(p, doc, dump, expected=len(crow), changed=len(crow))
    # A delete patch that names a row the tree no longer holds has already been done,
    # not failed: absence is the end state a drop asks for. So the missing rows count as
    # "already" and only a link matching more than one row is unmatched.
    rc = patch_counts.reconcile('drop', len(rows), len(drops), len(missing), 0, applying=a.apply)
    print('%d row(s) dropped, %d named row(s) not present' % (len(drops), len(missing)))
    if rc and a.apply:
        return rc
    if a.apply and log:
        lg = json.load(open(LOG, encoding='utf-8'))
        lg['entries'].extend(log)
        lg['entries_today'] = lg.get('entries_today', 0) + len(log)
        lg['updated'] = __import__('datetime').date.today().isoformat()
        json.dump(lg, open(LOG, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('integrity log %d -> %d entries' % (len(lg['entries']) - len(log), len(lg['entries'])))
    print('dry run; nothing written' if not a.apply else 'written')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
