#!/usr/bin/env python3
"""Exercise the transfer branch of the move pass, which the corpus cannot.

29 Dec: no row in the whole atlas has the shape the branch exists for - a misfiled
source with a real link whose target carries a bare search link. Checked across
88,946 rows by normalised name and there are zero candidates, so the branch would
ship untested. This runs it on fixtures instead, and fails loudly if it stops
working.

    python3 tests/transfer_check.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import move_pass  # noqa: E402

SEARCH = 'https://www.google.com/maps/search/?api=1&query=Snow+City&query_place_id=ChIJabc'
PLACE = 'https://www.google.com/maps/place/SNOW+CITY/data=!4m7!3m6!1s0x3962e37d:0x1!8m2!3d22.7!4d75.8'
DISTRICT = 'https://www.district.in/events/safari-adventure-park-indore-2026-buy-tickets'

failures = []


def check(name, got, want):
    if got != want:
        failures.append('%s: got %r, wanted %r' % (name, got, want))


# 1. a bare search target takes the source's District link, and nothing else moves
source = [{'name': 'Safari Adventure Park', 'link': DISTRICT, 'area': 'Indore'}]
target = [{'name': 'Safari Adventure Park', 'link': SEARCH, 'area': 'Indore'}]
decisions = move_pass.plan(source, target, [(0, 0)])
check('bare target is transferred', move_pass.summarise(decisions), {'transferred': 1})
move_pass.apply(source, target, decisions, 'Indore')
check('target link is now the District page', target[0]['link'], DISTRICT)
check('target area untouched', target[0]['area'], 'Indore')
check('source row removed', len(source), 0)

# 2. a target that already carries a real link is left alone
source = [{'name': 'Snow City', 'link': DISTRICT}]
target = [{'name': 'SNOW CITY', 'link': PLACE}]
decisions = move_pass.plan(source, target, [(0, 0)])
check('linked target is not overwritten', move_pass.summarise(decisions), {'target_linked': 1})
move_pass.apply(source, target, decisions, 'Indore')
check('target keeps its place page', target[0]['link'], PLACE)
check('source row removed anyway', len(source), 0)

# 3. a row with no target is appended, not deleted
source = [{'name': 'Laser Shooter', 'link': DISTRICT}]
target = []
decisions = move_pass.plan(source, target, [(0, None)])
check('no target means a move', move_pass.summarise(decisions), {'moved': 1})
move_pass.apply(source, target, decisions, 'Hyderabad')
check('appended to the target file', [r['name'] for r in target], ['Laser Shooter'])
check('city renamed on the moved row', target[0]['city'], 'Hyderabad')
check('source row removed', len(source), 0)

# 4. deleting from the middle does not shift a later decision
source = [{'name': 'a'}, {'name': 'b'}, {'name': 'c'}, {'name': 'd'}]
target = [{'name': 'a', 'link': PLACE}, {'name': 'd', 'link': PLACE}]
decisions = move_pass.plan(source, target, [(0, 0), (3, 1)])
move_pass.apply(source, target, decisions, 'X')
check('both sources gone, in the right order', [r['name'] for r in source], ['b', 'c'])

# 5. what counts as bare
check('search link is bare', move_pass.link_is_bare(SEARCH), True)
check('place page is not bare', move_pass.link_is_bare(PLACE), False)
check('district page is not bare', move_pass.link_is_bare(DISTRICT), False)
check('empty is not a search link', move_pass.link_is_bare(''), False)
check('empty is missing', move_pass.link_is_missing(''), True)
check('a target with no link at all still takes the source link',
      move_pass.summarise(move_pass.plan([{'name': 'x', 'link': DISTRICT}], [{'name': 'x'}], [(0, 0)])),
      {'transferred': 1})

if failures:
    print('%d failure(s)' % len(failures))
    for f in failures:
        print('  ' + f)
    sys.exit(1)
print('transfer check: all assertions passed, 0 failures')
