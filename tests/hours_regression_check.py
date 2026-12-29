#!/usr/bin/env python3
"""Fixed regression set for the opening-hours parser.

Run before any parser change ships:  python3 hours_regression_check.py
Exits non-zero if any sample row's parse disagrees with the expected result.
Samples were hand-read against the stored raw page text; see HOURS_PARSER_NOTES.md.
"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE = os.path.join(HERE, 'hours_regression.json')
PARSER = os.environ.get('HOURS_PARSER', '/tmp/hours_pull.py')

def load_parse_day():
    src = open(PARSER).read().split("slug=sys.argv[1]")[0]
    ns = {}; exec(src, ns); return ns['parse_day']

def main():
    parse_day = load_parse_day()
    data = json.load(open(SAMPLE))
    fails = []
    total = 0
    for city, rows in data.items():
        for r in rows:
            total += 1
            got = {d: parse_day(t) for d, t in r['raw'].items()}
            if json.dumps(got, sort_keys=True) != json.dumps(r['expected'], sort_keys=True):
                fails.append((city, r['name'], r['raw'], r['expected'], got))
    for f in fails:
        print('FAIL', f[0], '|', f[1], '\n  raw', f[2], '\n  want', f[3], '\n  got ', f[4])
    print('%d sample rows, %d failures' % (total, len(fails)))
    return 1 if fails else 0

if __name__ == '__main__':
    sys.exit(main())
