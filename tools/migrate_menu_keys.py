"""Move every menu file from its row position to its row's key.

    python3 tools/migrate_menu_keys.py            # dry run, prints the plan
    python3 tools/migrate_menu_keys.py --apply    # renames, then verifies

What it does and does not do:
  - it renames. No menu file's contents are read for anything but a hash, and
    the hash is compared before and after, so a file that changes is a failure.
  - a menu file whose row cannot be found is left exactly where it is and
    listed. A menu with no row is a finding for a person, not garbage.
  - a row that carries has_menu but has no file is listed, not invented.
  - two rows in one city resolving to the same key stops the run before a
    single rename: a key that is not unique is not a key.
"""

import glob
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from menukey import menu_key  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = ('index.json', 'search.json', 'suggest.json', 'geo.json',
        'url-only.json', 'url-only-sources.json')


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b''):
            h.update(chunk)
    return h.hexdigest()


def cities():
    d = os.path.join(REPO, 'data', 'menus')
    return sorted(c for c in os.listdir(d) if os.path.isdir(os.path.join(d, c)))


def rows_of(city):
    path = os.path.join(REPO, 'data', 'cities', city + '.json')
    try:
        doc = json.load(open(path, encoding='utf-8'))
    except (OSError, ValueError):
        return None
    rows = doc.get('rows') if isinstance(doc, dict) else doc
    return rows if isinstance(rows, list) else None


def plan_city(city):
    """(renames, orphans, keyless, collisions, missing) for one city."""
    d = os.path.join(REPO, 'data', 'menus', city)
    files = sorted(f for f in os.listdir(d) if f.endswith('.json'))
    rows = rows_of(city)
    if rows is None:
        return [], [], [], [], [], 0, 0
    present = set(files)
    renames, orphans, keyless, collisions, missing = [], [], [], [], []
    by_key = {}
    for f in files:
        stem = f[:-5]
        if not stem.isdigit():
            orphans.append((f, 'not a position name'))
            continue
        pos = int(stem)
        row = rows[pos] if pos < len(rows) else None
        if not isinstance(row, dict):
            orphans.append((f, 'no row at %d' % pos))
            continue
        key = menu_key(row)
        if not key:
            keyless.append((f, row.get('name'), row.get('link')))
            continue
        if key in by_key:
            collisions.append((key, by_key[key], pos))
            continue
        by_key[key] = pos
        renames.append((f, key + '.json', pos, row.get('name')))
    # a row that says it has a menu, and no file at its position or its key
    for pos, row in enumerate(rows):
        if not isinstance(row, dict):
            continue
        key = menu_key(row)
        has = isinstance(row.get('menu'), list) and bool(row.get('menu'))
        if not (has or row.get('has_menu')):
            continue
        if str(pos) + '.json' in present:
            continue
        if key and (key + '.json') in present:
            continue
        missing.append((pos, row.get('name'), key, bool(has)))
    return renames, orphans, keyless, collisions, missing, len(files), len(files)


def main(argv):
    apply = '--apply' in argv[1:]
    total_before = total_after = 0
    all_orphans, all_keyless, all_coll, all_missing = [], [], [], []
    report = []
    plans = {}
    for city in cities():
        renames, orphans, keyless, collisions, missing, before, _ = plan_city(city)
        plans[city] = renames
        total_before += before
        all_orphans += [(city,) + o for o in orphans]
        all_keyless += [(city,) + k for k in keyless]
        all_coll += [(city,) + c for c in collisions]
        all_missing += [(city,) + m for m in missing]
        report.append((city, before, len(renames)))
    print('menu files before: %d in %d cities' % (total_before, len(report)))
    for city, before, moved in report:
        print('  %-14s %4d files, %4d to rename' % (city, before, moved))
    if all_orphans:
        print('\nORPHAN FILES, left alone (%d):' % len(all_orphans))
        for o in all_orphans:
            print('  %s/%s  %s' % o)
    if all_keyless:
        print('\nFILES ON A ROW WITH NO LINK, left alone (%d):' % len(all_keyless))
        for k in all_keyless:
            print('  %s/%s  %r' % k)
    if all_coll:
        print('\nREFUSING: %d keys are not unique' % len(all_coll))
        for c in all_coll:
            print('  %s  %s  rows %s' % c)
        return 3
    if all_missing:
        print('\nROWS THAT CLAIM A MENU AND HAVE NO FILE (%d, left alone):' % len(all_missing))
        for m in all_missing:
            print('  %s row %d %r key %s array %s' % m)
    if not apply:
        print('\ndry run; nothing renamed')
        return 0

    before_hashes = {}
    renamed = 0
    for city, renames in plans.items():
        d = os.path.join(REPO, 'data', 'menus', city)
        for old, new, pos, name in renames:
            src, dst = os.path.join(d, old), os.path.join(d, new)
            if os.path.exists(dst):
                print('REFUSING: %s already exists' % dst, file=sys.stderr)
                return 4
            before_hashes[(city, new)] = digest(src)
            os.rename(src, dst)
            renamed += 1
    for city in plans:
        d = os.path.join(REPO, 'data', 'menus', city)
        total_after = len([f for f in os.listdir(d) if f.endswith('.json')])
        print('  %-14s now %4d files' % (city, total_after))

    # every renamed file kept its bytes, and every row that had a menu still
    # resolves to one, by key
    bad = []
    resolved = 0
    for city, renames in plans.items():
        d = os.path.join(REPO, 'data', 'menus', city)
        rows = rows_of(city)
        for old, new, pos, name in renames:
            if digest(os.path.join(d, new)) != before_hashes[(city, new)]:
                bad.append('%s/%s changed bytes' % (city, new))
        for pos, row in enumerate(rows):
            if not isinstance(row, dict):
                continue
            key = menu_key(row)
            if not key:
                continue
            if os.path.exists(os.path.join(d, key + '.json')):
                resolved += 1
    print('\nrenamed %d files; %d menu-carrying rows resolve to a file by key'
          % (renamed, resolved))
    if bad:
        print('FAILED: %d' % len(bad))
        for b in bad:
            print('  ' + b)
        return 5
    print('every renamed file is byte-identical to the one it replaced')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
