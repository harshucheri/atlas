#!/usr/bin/env python3
"""The hours gate: a week table is checked before it is written, not after it ships.

Run by the applier on the week it is about to write, and by a batch script over a
whole city file. It refuses the four shapes that have already reached the live app:

  * a table whose every day is an empty list - the app reads an empty list as a
    printed closure, so the venue shows Closed every day of the week;
  * a window that closes when it opens ("12:00-12:00") - a page printed a window
    with no length, which is the page being useless, not the venue being closed;
  * an end written past midnight as 24:xx - it is an overnight close and is
    written with the next day's clock (24:15 -> 00:15);
  * a day whose ranges overlap or run backwards.

What it deliberately does NOT refuse: a long day. A bar open 06:00 to 03:00 is a
real week, and a cap that throws it away is worse than no cap. A day is judged by
whether its windows are structurally possible, not by whether it looks busy.
Long non-overnight days are reported as advisory and are not a refusal.

Usage as a gate (import):
    import hours_gate
    problems = hours_gate.check_week(week)          # [] means it may be written
Usage from a shell:
    python3 tools/hours_gate.py data/cities/milan.json
    python3 tools/hours_gate.py --patch patch.json
"""
import json
import re
import sys

DAYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']
_START = re.compile(r'^([01]\d|2[0-3]):([0-5]\d)$')
_END = re.compile(r'^(([01]\d|2[0-3]):([0-5]\d)|24:00)$')


def _mins(hm):
    h, m = hm.split(':')
    return int(h) * 60 + int(m)


def check_week(week):
    """Return a list of refusal strings. Empty means the table may be written."""
    bad = []
    if week is None:
        return bad
    if not isinstance(week, dict):
        return ['the table is not an object']
    extra = set(week) - set(DAYS)
    if extra:
        bad.append('day keys that are not weekdays: %s' % ', '.join(sorted(extra)))
    ranges = 0
    for day in DAYS:
        v = week.get(day)
        if v is None:
            continue
        if not isinstance(v, list):
            bad.append('%s is not a list of windows' % day)
            continue
        prev_end = None
        for i, seg in enumerate(v):
            if not (isinstance(seg, (list, tuple)) and len(seg) == 2):
                bad.append('%s: window %r is not a [start, end] pair' % (day, seg))
                continue
            a, b = seg[0], seg[1]
            if not isinstance(a, str) or not isinstance(b, str):
                bad.append('%s: window %r is not a pair of clock strings' % (day, seg))
                continue
            if not _START.match(a):
                bad.append('%s: start %r is not a clock time' % (day, a))
                continue
            if not _END.match(b):
                if re.match(r'^24:[0-5]\d$', b) and b != '24:00':
                    bad.append('%s: end %r is past midnight and must be written as an '
                               'overnight close (00:%s), not 24:%s' % (day, b, b[3:], b[3:]))
                else:
                    bad.append('%s: end %r is not a clock time' % (day, b))
                continue
            ranges += 1
            if a == b:
                bad.append('%s: window %s-%s closes when it opens' % (day, a, b))
                continue
            overnight = _mins(b) <= _mins(a)
            # An overnight window that is not the last of the day is not refused.
            # A 24-hour gaming lounge prints 12:00-06:00 and then 10:00-00:00, and
            # that is the page's order, not a broken parse. It is reported by
            # advisories() for a person to look at and nothing more.
            if prev_end is not None and _mins(a) < _mins(prev_end):
                bad.append('%s: window %s-%s overlaps or runs before the previous one ending %s'
                           % (day, a, b, prev_end))
            prev_end = b
    if week and ranges == 0 and not bad:
        bad.append('every day is an empty list - an empty table is never hours and never closed')
    return bad


def advisories(week):
    """Not refusals: a person may want to look. A long non-overnight day, or an
    overnight window printed before another window of the same day."""
    out = []
    if not isinstance(week, dict):
        return out
    for day in DAYS:
        v = week.get(day)
        if not isinstance(v, list) or not v:
            continue
        for i, seg in enumerate(v):
            if not (isinstance(seg, (list, tuple)) and len(seg) == 2):
                continue
            a, b = seg
            if not (_START.match(str(a)) and _END.match(str(b))):
                continue
            if _mins(b) <= _mins(a) and i != len(v) - 1:
                out.append('%s: an overnight window %s-%s is printed before another window of the same day'
                           % (day, a, b))
        for seg in v:
            if not (isinstance(seg, (list, tuple)) and len(seg) == 2):
                continue
            a, b = seg
            if not (_START.match(str(a)) and _END.match(str(b))):
                continue
            if _mins(b) <= _mins(a):
                continue  # overnight: the long-day case the cap must not touch
            span = _mins(b) - _mins(a)
            if span > 16 * 60:
                out.append('%s: %s-%s is a %d-hour day' % (day, a, b, span // 60))
    return out


def check_rows(rows, key='hours_week'):
    problems = []
    for r in rows:
        w = r.get(key)
        if w is None:
            continue
        for msg in check_week(w):
            problems.append('%s: %s' % (r.get('name') or r.get('link') or '?', msg))
    return problems


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    if '--patch' in argv:
        doc = json.load(open(args[0], encoding='utf-8'))
        problems = check_rows(doc.get('rows') or [])
        print('%d patch row(s), %d problem(s)' % (len(doc.get('rows') or []), len(problems)))
    else:
        doc = json.load(open(args[0], encoding='utf-8'))
        rows = doc if isinstance(doc, list) else doc.get('rows', [])
        problems = check_rows(rows)
        print('%s: %d row(s), %d problem(s)' % (args[0], len(rows), len(problems)))
    for p in problems:
        print('  ' + p)
    return 1 if problems else 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
