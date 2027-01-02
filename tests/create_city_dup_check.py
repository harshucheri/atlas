#!/usr/bin/env python3
"""Prove the rule a new city file is created under: one row per name and area together.

2 January: create_city.py refused Moradabad's batch because it holds two rows named KFC. The
refusal said "appears twice in the batches under the same area", but the check compared the
folded name alone and ignored the area, so two outlets on two different streets looked like one
duplicate. Both were confirmed as separate venues on District's own pages: one at Raj Complex,
Peeli Kothi Chauraha, Civil Lines (385 ratings), the other at Hansa House, Delhi Road, near Sai
Hospital (547 ratings). The tree already holds 119 city files with a repeated name.

So the pair must separate, and a genuine duplicate must still join. Folding is part of the rule
and is checked here too, because a file read by a person who sees one card twice is the failure
this rule exists to prevent.

    python3 tests/create_city_dup_check.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import create_city  # noqa: E402

key = create_city.place_key
failures = []


def check(ok, what):
    if not ok:
        failures.append(what)


# The Moradabad pair as it ships: same name, two streets, the second row's area read off its own
# page because the batch left it blank.
CIVIL_LINES = {'name': 'KFC', 'area': 'Civil Lines',
               'link': 'https://www.district.in/dining/moradabad/kfc-moradabad-locality'}
DELHI_ROAD = {'name': 'KFC', 'area': 'Delhi Road',
              'link': 'https://www.district.in/dining/moradabad/kfc-2-moradabad-locality'}

check(key(CIVIL_LINES) != key(DELHI_ROAD),
      'two outlets that share a name and not a street are two keys')

# The row as the batch delivered it, area blank. Still a different key from the other outlet, so a
# blank area never collapses two rows into one.
check(key(dict(CIVIL_LINES, area='')) != key(DELHI_ROAD),
      'a blank area is its own key, not a wildcard for the other row')

# A genuine duplicate: same name, same area, different link. One key, so one row.
check(key(CIVIL_LINES) == key(dict(CIVIL_LINES, link='https://example.invalid/other')),
      'same name and same area is one key whatever the link')

# Folding is part of the key, on both halves.
check(key({'name': 'kfc', 'area': 'civil lines'}) == key({'name': 'KFC', 'area': 'Civil Lines'}),
      'case and spacing fold')
check(key({'name': 'Café-13', 'area': 'SECTOR 13'}) == key({'name': 'Cafe 13', 'area': 'Sector 13'}),
      'accents and punctuation fold on name and area alike')

# A row with no name is refused before this rule is reached, but the key must not crash on it.
check(key({'area': 'Delhi Road'}) == ('', 'delhiroad'), 'a nameless row still keys without crashing')

if failures:
    for f in failures:
        print('FAIL: %s' % f)
    print('%d failure(s)' % len(failures))
    sys.exit(1)
print('create-city duplicate rule: %d checks pass' % 6)
