#!/usr/bin/env python3
"""Exercise the to-hold branch of the move pass: a row that leaves with no destination.

2 Jan: the first row this branch exists for is Scottsdale 21, Arizona Museum of Natural History.
Its own place page is 53 N Macdonald, Mesa, and the tree has no Mesa file, so the locality gate
refuses it in a Scottsdale row and there is nowhere to move it. The other branch - a delete - is
guarded by a keeper row in the destination, which this shape does not have. So the row leaves and
the record it needs goes on the home list.

A hold is a delete, which is why the checks are strict: a row that leaves with no address, no hours
or no reason is a venue dropped with a shrug, and nobody later can tell whether it was meant to go.

    python3 tests/geo_hold_check.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import apply_geo_moves as geo  # noqa: E402

failures = []


def check(name, got, want):
    if got != want:
        failures.append('%s: got %r, wanted %r' % (name, got, want))


ROWS = [
    {'name': 'Some Other Museum', 'link': 'https://example.invalid/a'},
    {'name': 'Arizona Museum of Natural History', 'link': 'https://example.invalid/b'},
]

GOOD = {
    'from_city': 'scottsdale', 'row': 1,
    'name': 'Arizona Museum of Natural History',
    'address': '53 N Macdonald, Mesa, AZ 85201',
    'hours': 'mon closed; tue-fri 10:00-17:00; sat 10:00-17:00; sun 12:00-17:00',
    'reason': 'the place page is in Mesa and the tree has no Mesa file',
    'link': 'https://example.invalid/b',
}

# 1. a hold that carries everything is written
check('complete hold passes', geo.hold_problems(GOOD, ROWS, ''), [])

# 2. each of the three record fields is required on its own
for field in ('address', 'hours', 'reason'):
    bad = dict(GOOD)
    bad[field] = '   '
    problems = geo.hold_problems(bad, ROWS, '')
    check('a hold with no %s is refused' % field, len(problems), 1)
    check('the refusal names %s' % field, field in problems[0], True)

# 3. the row at that index must be the venue the patch names
wrong = dict(GOOD, name='Some Other Museum')
problems = geo.hold_problems(wrong, ROWS, '')
check('a name that is not at the index is refused', len(problems), 1)
check('the refusal quotes the row', 'Some Other Museum' in problems[0], True)

# 4. an index that is not in the file is refused, and refused alone
problems = geo.hold_problems(dict(GOOD, row=99), ROWS, '')
check('an out-of-range row is refused', len(problems), 1)
check('the out-of-range refusal says so', 'out of range' in problems[0], True)

# 5. the same venue cannot be held twice: the list would carry it twice and the second entry
#    would read as a venue that left again
problems = geo.hold_problems(GOOD, ROWS, '## Some Other Museum\n\n- address: x\n')
check('a different venue on the list does not block it', problems, [])
problems = geo.hold_problems(GOOD, ROWS, '## Arizona Museum of Natural History\n\n- address: x\n')
check('a venue already on the list is refused', len(problems), 1)
check('the refusal says it is already there', 'already on the home list' in problems[0], True)

# 6. the entry carries every field the list promises, and the date it was removed
entry = geo.home_entry(GOOD, '2027-01-02')
for needle in ('## Arizona Museum of Natural History', '- city it left: scottsdale row 2',
               '53 N Macdonald, Mesa, AZ 85201', 'mon closed; tue-fri 10:00-17:00',
               'the tree has no Mesa file', '2027-01-02', 'https://example.invalid/b'):
    check('entry carries %r' % needle[:34], needle in entry, True)

# 7. no link, no link line - an empty bullet is a field that looks filled and says nothing
entry = geo.home_entry({k: v for k, v in GOOD.items() if k != 'link'}, '2027-01-02')
check('no link means no link line', '- link:' in entry, False)

# 8. the row's own index is reported as a person counts it, not as a zero-based offset
entry = geo.home_entry(GOOD, '2027-01-02')
check('the row is quoted one-based', 'row 2' in entry, True)

if failures:
    for f in failures:
        print('FAIL %s' % f)
    print('%d failure(s)' % len(failures))
    sys.exit(1)
print('geo hold check: 8 cases, 0 failures')
