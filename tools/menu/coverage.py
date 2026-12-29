#!/usr/bin/env python3
"""Write menu_verified onto a venue row from its page-read record.

One source for the count: the page read under tools/menu/pagereads/<city>/.
The app prints "Dishes checked against the menu pages: N of M" from the row and
prints nothing when the read covers the whole menu, so a fully read menu stays
clean. Main's ruling, 29 Dec: derive it here at merge time rather than have the
lane write the same numbers in a second place, where the two would drift.

Usage: python3 tools/menu/coverage.py <city> [<city> ...]
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CITIES = os.path.join(ROOT, 'data', 'cities')


def slug(name):
    return re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')


def main(argv):
    total = 0
    for city in argv:
        reads = os.path.join(HERE, 'pagereads', city)
        if not os.path.isdir(reads):
            continue
        path = os.path.join(CITIES, city + '.json')
        raw = open(path, encoding='utf-8').read()
        doc = json.loads(raw)
        rows = doc['rows'] if isinstance(doc, dict) else doc
        nl = raw.endswith('\n')
        changed = 0
        for fn in sorted(os.listdir(reads)):
            if not fn.endswith('.json'):
                continue
            rec = json.load(open(os.path.join(reads, fn), encoding='utf-8'))
            venue = rec.get('venue')
            covered = rec.get('dishes_matched')
            total_rows = rec.get('live_rows')
            hit = [r for r in rows if r.get('name') == venue]
            if len(hit) != 1:
                print('  skip %s: %d rows match that name' % (fn, len(hit)))
                continue
            if not isinstance(covered, int) or not isinstance(total_rows, int):
                print('  skip %s: the record carries no coverage numbers (legacy read)' % fn)
                continue
            r = hit[0]
            r['menu_verified'] = {'covered': covered, 'total': total_rows}
            changed += 1
            print('  %-28s %3d of %3d' % (venue[:28], covered, total_rows))
        if changed:
            open(path, 'w', encoding='utf-8').write(
                json.dumps(doc, ensure_ascii=False, indent=1) + ('\n' if nl else ''))
        print(city, 'rows annotated', changed)
        total += changed
    print('total', total)


if __name__ == '__main__':
    main(sys.argv[1:] or ['delhi'])
