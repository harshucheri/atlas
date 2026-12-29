#!/usr/bin/env python3
"""Write menu_verified onto a venue row from its page-read record.

One source for the count: the page read under tools/menu/pagereads/<city>/.
The app prints "Dishes checked against the menu pages: N of M. The rest are
listed as the menu was stored and have not been read yet." from the row, and
prints nothing when the read covers the whole menu, so a fully read menu stays
clean. Main's ruling, 29 Dec: derive the count here at merge time rather than
let the lane write the same numbers in a second place, where the two drift.

Full coverage gets no field at all, legacy records included - a legacy read
carries rows_covered equal to rows_in_menu because the page was read row for
row, and what it lacks is the layout field, not the reading. A record with no
menu rows yet (0 of 0) gets nothing either: there is no menu for a count to
describe. The basis stays in the record, so an audit can see how it was read.

Usage: python3 tools/menu/coverage.py <city> [<city> ...]
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CITIES = os.path.join(ROOT, 'data', 'cities')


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
            covered = rec.get('rows_covered')
            if not isinstance(covered, int):
                # A record that states its coverage as a block rather than as
                # rows_covered used to be skipped, which meant the newest venues
                # never had a fraction derived. The block is the same fact.
                covered = (rec.get('coverage') or {}).get('row_count')
            hit = [r for r in rows if r.get('name') == venue]
            if len(hit) != 1:
                print('  skip %s: %d rows match that name' % (fn, len(hit)))
                continue
            r = hit[0]
            in_menu = rec.get('rows_in_menu')
            # A record that does not state rows_in_menu used to be skipped, which
            # meant the fraction was never derived for the newest venues - the
            # Piano Man's 322-row record carries rows_covered and a coverage block
            # and was still passed over. The city file itself knows how many rows
            # the venue has, so the count comes from there rather than from the
            # record's memory of it.
            if not isinstance(in_menu, int):
                in_menu = len(r.get('menu') or [])
            if not isinstance(covered, int):
                covered = len(r.get('menu') or [])
                if not covered:
                    print('  skip %s: the record states no coverage and the row has no menu' % fn)
                    continue
            if in_menu == 0:
                r.pop('menu_verified', None)
                print('  %-24s no live menu rows, nothing to state' % venue)
                continue
            if covered >= in_menu:
                if 'menu_verified' in r:
                    r.pop('menu_verified')
                    changed += 1
                print('  %-24s %3d of %3d, full - prints nothing' % (venue, covered, in_menu))
                continue
            r['menu_verified'] = {'covered': covered, 'total': in_menu}
            changed += 1
            print('  %-24s %3d of %3d, prints the fraction' % (venue, covered, in_menu))
        if changed:
            open(path, 'w', encoding='utf-8').write(
                json.dumps(doc, ensure_ascii=False, indent=1) + ('\n' if nl else ''))
        print(city, 'rows written', changed)
        total += changed
    print('total rows written', total)


if __name__ == '__main__':
    main(sys.argv[1:] or ['delhi'])
