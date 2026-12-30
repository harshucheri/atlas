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


_PARSER_MOD = None


def load_parser(path):
    global _PARSER_MOD
    spec = importlib.util.spec_from_file_location('hours_parse', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    _PARSER_MOD = mod
    return mod.parse_day, getattr(mod, 'parse_labels', None), getattr(mod, 'first_set', None)


DAYS = ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun')


def main():
    parse_day, parse_labels, first_set = load_parser(PARSER)
    decide = getattr(_PARSER_MOD, 'decide', None)
    data = json.load(open(SAMPLE))
    fails = []
    total = 0
    for city, rows in data.items():
        if city.startswith('_'):
            continue
        for r in rows:
            total += 1
            got = {d: parse_day(t) for d, t in r['raw'].items()}
            if json.dumps(got, sort_keys=True) != json.dumps(r['expected'], sort_keys=True):
                fails.append((city, r['name'], r['raw'], r['expected'], got))
    # Label-list cases: a page that carries more than one weekday block. parse_labels is
    # handed the labels as the page printed them, and a case may state the week it must
    # produce, whether the page covers all seven days, or both.
    for c in data.get('_label_cases') or []:
        total += 1
        # One schema for every label case (31 Dec): expected carries status, panel_count and
        # week, compared against decide(). Cases written before that schema carried a bare
        # week under expected; both shapes are read here so an older case cannot be skipped
        # silently, which would look like coverage it is not.
        exp = c.get('expected')
        if isinstance(exp, dict) and 'status' in exp:
            if decide is None:
                fails.append(('label', c.get('id'), c.get('labels'), exp,
                              'parser has no decide()'))
                continue
            got = decide(c.get('labels') or [])
            got_view = {'status': got.get('status'),
                        'panel_count': got.get('panel_count'),
                        'week': got.get('week')}
            want = {'status': exp.get('status'),
                    'panel_count': exp.get('panel_count'),
                    'week': exp.get('week')}
            if json.dumps(got_view, sort_keys=True) != json.dumps(want, sort_keys=True):
                fails.append(('label', c.get('id'), c.get('labels'), want, got_view))
            continue
        if parse_labels is None:
            fails.append(('label', c.get('id'), c.get('labels'), c.get('expected'), 'parser has no parse_labels'))
            continue
        labels = c.get('labels') or []
        # A page can carry more than one weekday block. first_set takes the first complete
        # seven-day run, which is the whole point of these cases; without it the day-keyed
        # parse lets a later block overwrite the earlier one.
        if first_set is not None:
            labels, _set_complete = first_set(labels)
        week, _raw = parse_labels(labels)
        complete = set(week) == set(DAYS)
        if 'expected' in c:
            got = {d: week.get(d, []) for d in DAYS}
            if json.dumps(got, sort_keys=True) != json.dumps(c['expected'], sort_keys=True):
                fails.append(('label', c.get('id'), c.get('labels'), c['expected'], got))
                continue
        if 'expected_complete' in c and complete != c['expected_complete']:
            fails.append(('label', c.get('id'), c.get('labels'),
                          'complete=%s' % c['expected_complete'], 'complete=%s' % complete))
    for f in fails:
        print('FAIL', f[0], '|', f[1], '\n  raw', f[2], '\n  want', f[3], '\n  got ', f[4])
    print('%d cases, %d failures' % (total, len(fails)))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
