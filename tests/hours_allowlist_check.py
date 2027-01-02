#!/usr/bin/env python3
"""The identity allowlist passes a pair on the row's own place id, not on a sentence.

2 Jan 2027: the first version of the allowlist let an entry through when its heading matched and
either the row name or the place id matched, and the reason field was prose saying a person had
judged the pair. A runtime flag made the point that a sentence is not a check. The gate now needs the
entry's place id to be one the row states for itself, and these cases pin that:

  - heading exact and place id on the row          -> passes, and the id is named
  - heading exact, place id not on the row         -> refuses
  - heading exact, entry carries no place id       -> refuses
  - heading differs                                -> refuses
  - the row's resolved id counts as its own        -> passes
  - the same place in the other spelling            -> passes (ids are normalised, not compared raw)

Usage: tests/hours_allowlist_check.py ; exit 0 when every case behaves.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
import identity_allowlist as A

ROW = {
    'name': 'Eat Meat Halal Steakhouse Manchester',
    'link': 'https://www.google.com/maps/search/?api=1&query=Eat+Meat&query_place_id=ChIJz1iLtIyze0gRaHB3hNbsXXU',
    'resolved_place_id': 'ChIJz1iLtIyze0gRaHB3hNbsXXU',
}
PAIR = '0x487bb38cb48b58cf:0x755decd684777068'
IDS = A.row_place_ids(ROW)

def entry(**kw):
    e = {'row': ROW['name'], 'landed_h1': 'Eat Meat', 'place_id': PAIR,
         'reason': 'shorter heading for the same place', 'added': '2027-01-02'}
    e.update(kw)
    return e

fails = []
def check(ok, what):
    if not ok:
        fails.append(what)

hit, pid = A.allowlist_hit([entry()], 'Eat Meat', IDS)
check(hit is not None, 'an exact heading plus a place id the row states should pass')
# The second value is the basis the pass rested on, not the id: the numbers path returns 'numbers'
# and this path returns 'place id'. This assertion asked for the id itself and had been failing since
# the numbers path landed, which is why the suite reported "7 checks FAILED" with no detail.
check(pid == 'place id', 'the pass should say it rested on the place id: got %r' % (pid,))

hit, _ = A.allowlist_hit([entry(place_id='0x1111111111111111:0x2222222222222222')], 'Eat Meat', IDS)
check(hit is None, 'a place id the row does not state must refuse')

hit, _ = A.allowlist_hit([entry(place_id='')], 'Eat Meat', IDS)
check(hit is None, 'an entry with no place id must refuse')

hit, _ = A.allowlist_hit([entry(landed_h1='Eat Meat Manchester')], 'Eat Meat', IDS)
check(hit is None, 'a heading that is not the landed heading must refuse')

hit, _ = A.allowlist_hit([entry(place_id='ChIJz1iLtIyze0gRaHB3hNbsXXU')], 'Eat Meat', IDS)
check(hit is not None, 'the same place in the other spelling must pass')

ROW_NO_LINK = {'name': 'x', 'link': 'https://example.com/venue'}
check(A.allowlist_hit([entry()], 'Eat Meat', A.row_place_ids(ROW_NO_LINK))[0] is None,
      'a row with no place id of its own must refuse, whatever the entry says')

check(not fails, '\n'.join(fails))
print('allowlist: %d checks %s' % (7, 'pass' if not fails else 'FAILED'))
sys.exit(1 if fails else 0)
