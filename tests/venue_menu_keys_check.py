#!/usr/bin/env python3
"""A reissued row keeps the keys the patch never mentions.

The first version of tools/apply_venue_menu.py rebuilt every item from the fields
it knew, so a key the old row carried - a provenance note, a page id - was gone
after a reissue and nothing said so. This is the fixture for that: a row carrying
a key the patch never mentions comes out the other side with it intact, and the
fields the patch does name still win.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'tools'))
import menurow  # noqa: E402

fails = 0


def check(label, got, want):
    global fails
    if got != want:
        print('FAIL %s: got %r want %r' % (label, got, want))
        fails += 1


old = {'dish': 'Chocolate Mousse', 'veg': 'non-veg', 'veg_source': 'printed',
       'reader_note': 'dot is egg per the page sentence', 'page_id': 'p3'}
new = {'dish': 'Chocolate Mousse', 'veg': 'egg', 'veg_source': 'printed',
       'veg_basis': 'the page defines the red dot as egg'}

merged = menurow.merge_item(old, new)
check('the patch value wins', merged['veg'], 'egg')
check('the new basis is kept', merged['veg_basis'], 'the page defines the red dot as egg')
check('an unmentioned key survives', merged['reader_note'], 'dot is egg per the page sentence')
check('another unmentioned key survives', merged['page_id'], 'p3')
check('a new row with no old row is unchanged', menurow.merge_item(None, new), new)
check('every old key is still there', set(old) <= set(merged), True)

print('venue menu keys: %d assertions, %d failures' % (6, fails))
sys.exit(1 if fails else 0)
