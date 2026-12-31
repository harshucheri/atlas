#!/usr/bin/env python3
"""The counts a commit message quotes, read from the file after the write.

31 Dec: a pushed commit said "16 named-empty (8 no_week_published, 8 open_access_land), holds 66"
when the file said 11 and 5, and 58 holds. The numbers had been typed from what the patch was expected
to do, on top of the previous block's split. The data and the diff were right; the sentence that
describes them was not, and a message is the only record a later reader has.

So the sentence is generated from the same read that produces the report:

    $ python3 tools/city_stats.py bengaluru
    bengaluru: 857 rows, 768 weeks, 58 holds (identity 29, empty_table 8, ...), 16 named-empty
    (open_access_land 11, no_week_published 5), 1 closed

Use it inside a commit body with $(...) after the write and before the commit, so the message cannot
disagree with the file. --json for a projection, --line for the one-line form.

Usage: tools/city_stats.py <city> [<city> ...] [--json] [--line]
"""
import collections, json, os, sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def stats(city):
    path = os.path.join(REPO, 'data', 'cities', '%s.json' % city)
    doc = json.load(open(path, encoding='utf-8'))
    rows = doc.get('rows') if isinstance(doc, dict) else doc
    if not isinstance(rows, list):
        raise SystemExit('%s: rows are not a list' % city)
    holds = collections.Counter(r.get('hours_hold') for r in rows
                                if isinstance(r, dict) and r.get('hours_hold'))
    empty = collections.Counter(r.get('hours_empty_class') for r in rows
                                if isinstance(r, dict) and r.get('hours_empty_class'))
    return {'city': city, 'rows': len(rows),
            'weeks': sum(1 for r in rows if isinstance(r, dict) and r.get('hours_week')),
            'holds': sum(holds.values()), 'holds_by_kind': dict(sorted(holds.items())),
            'named_empty': sum(empty.values()), 'named_empty_by_class': dict(sorted(empty.items())),
            'closed': sum(1 for r in rows if isinstance(r, dict) and r.get('closed')),
            'framed': sum(1 for r in rows if isinstance(r, dict)
                          and ((r.get('photo_file') or '').strip() or r.get('imgs')))}


def line(s):
    bits = ['%d rows' % s['rows'], '%d weeks' % s['weeks']]
    if s['holds']:
        bits.append('%d holds (%s)' % (s['holds'], ', '.join('%s %d' % kv for kv in s['holds_by_kind'].items())))
    else:
        bits.append('0 holds')
    if s['named_empty']:
        bits.append('%d named-empty (%s)' % (s['named_empty'],
                    ', '.join('%s %d' % kv for kv in s['named_empty_by_class'].items())))
    bits.append('%d closed' % s['closed'])
    return '%s: %s' % (s['city'], ', '.join(bits))


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    if not args:
        raise SystemExit(__doc__.strip().splitlines()[-1])
    out = [stats(c) for c in args]
    if '--json' in argv:
        print(json.dumps(out if len(out) > 1 else out[0], ensure_ascii=False, indent=1))
    else:
        for s in out:
            print(line(s))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
