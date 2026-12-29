#!/usr/bin/env python3
"""Fixed regression set for the opening-hours parser.

Run before any parser change ships:

    python3 tests/hours_regression_check.py

Exits non-zero if any sample row's parse disagrees with the expected result.
The parser under test is tools/hours_parse.py; override with HOURS_PARSER=<path>.
Samples were hand-read against the stored raw page text; see docs/notes/hours_parser.md.
"""
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
SAMPLE = os.path.join(HERE, 'hours_regression.json')
PARSER = os.environ.get('HOURS_PARSER', os.path.join(REPO, 'tools', 'hours_parse.py'))


def load_parser(path):
    spec = importlib.util.spec_from_file_location('hours_parse', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.parse_day


def main():
    parse_day = load_parser(PARSER)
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
