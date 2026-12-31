#!/usr/bin/env python3
"""Prove the place-id conversion round-trips, and that it fails where it should.

31 December: two lanes and one applier each refused real rows because a patch carried ChIJ tokens
while the rows carried 0x...:0x... feature pairs. The conversion between them is exact, so it is
checked here rather than discovered again: token to pair, pair to token, both directions byte for
byte, on pairs taken from real rows.

A conversion that silently returns something plausible is worse than one that returns None, so the
negative cases matter as much as the positive ones: a malformed token decodes to None, an
undecodable id normalises to itself, and two different places never compare equal.

    python3 tests/placeid_check.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import placeid  # noqa: E402

# Tokens and pairs taken from rows in the corpus, not invented.
PAIRS = [
    ('ChIJX_NtUvVRgUcRUoe0QmT90Os', '0x478151f5526df35f:0xebd0fd6442b48752'),   # Bergamo
    ('ChIJ9wksMmYQW0cRkseM-zEkSdw', '0x475b1066322c09f7:0xdc492431fb8cc792'),   # Novi Sad
    ('ChIJFZfTmzhxw0cR1abY_zPXW9g', '0x47c371389bd39715:0xd85bd733ffd8a6d5'),   # Ghent, 't Klokhuys
    ('ChIJRetJnTWpvhQRY1cnjrSDPas', '0x14bea9359d49eb45:0xab3d83b48e275763'),   # Izmir
]

failures = []


def check(ok, what):
    if not ok:
        failures.append(what)


for tok, ftid in PAIRS:
    check(placeid.ftid_from_token(tok) == ftid, 'token -> pair: %s gave %r' % (tok, placeid.ftid_from_token(tok)))
    check(placeid.token_from_ftid(ftid) == tok, 'pair -> token: %s gave %r' % (ftid, placeid.token_from_ftid(ftid)))
    check(placeid.normalise(tok) == placeid.normalise(ftid), 'normalise differs for %s' % tok)
    check(placeid.same_place(tok, ftid), 'same_place says no for %s against its own pair' % tok)

# A permalink and a search link for one place are the same place.
LINK_FTID = 'https://www.google.com/maps/place/Chiesa+di+San+Bernardino+da+Siena/data=!4m7!3m6!1s0x478151f5526df35f:0xebd0fd6442b48752!8m2!3d45.7!4d9.66'
LINK_TOKEN = 'https://www.google.com/maps/search/?api=1&query=Chiesa+di+San+Bernardino+da+Siena&query_place_id=ChIJX_NtUvVRgUcRUoe0QmT90Os'
check(placeid.same_place(LINK_FTID, LINK_TOKEN), 'a permalink and a search link for one place did not match')
check(placeid.ids_in(LINK_FTID) == [placeid.normalise(PAIRS[0][0])], 'ids_in on a permalink gave %r' % placeid.ids_in(LINK_FTID))
check(placeid.ids_in(LINK_TOKEN) == [placeid.normalise(PAIRS[0][0])], 'ids_in on a search link gave %r' % placeid.ids_in(LINK_TOKEN))

# Different places never match, and neither do two blanks.
check(not placeid.same_place(PAIRS[0][0], PAIRS[1][0]), 'two different places compared equal')
check(not placeid.same_place('', ''), 'two blank ids compared equal')
check(not placeid.same_place(None, ''), 'None and blank compared equal')

# A malformed or foreign id is left alone rather than guessed at.
check(placeid.ftid_from_token('ChIJnot-a-real-token') is None, 'a malformed token decoded to something')
check(placeid.ftid_from_token('https://example.com/x') is None, 'a non-token decoded to something')
check(placeid.token_from_ftid('0x1') is None, 'a non-pair encoded to something')
check(placeid.normalise('something-else') == 'something-else', 'an undecodable id was rewritten')
check(placeid.same_place('something-else', 'something-other') is False, 'two unrelated strings matched')

# And the failure path itself: a wrong pair must be caught, or this file proves nothing.
check(not placeid.same_place(PAIRS[0][0], PAIRS[1][1]), 'a token matched another place\'s pair')
check(placeid.ftid_from_token(PAIRS[0][0]) != PAIRS[1][1], 'two different tokens decoded to one pair')

if failures:
    for f in failures:
        print('FAIL: %s' % f)
    print('%d failure(s) in the place-id conversion' % len(failures))
    sys.exit(1)
print('place-id conversion: %d pairs round-trip exactly, %d negative cases hold' % (len(PAIRS), 10))
