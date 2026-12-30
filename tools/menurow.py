"""Row-level rules for a menu rewrite, kept apart so they can be tested without
running an applier.

A reissue writes whole rows. The first version of tools/apply_venue_menu.py built
every item from the fields it knew and dropped the rest, so provenance notes and
page ids the lane had put on the row disappeared with no line in any report.
Main, 29 Dec: preserving unknown keys on write is the other half of refusing
unknown keys on read.
"""

import re


def slug(name):
    """The one filename a venue's read record gets, shared by the gate and the applier."""
    return re.sub(r'[^a-z0-9]+', '-', (name or '').lower()).strip('-')


def merge_item(old, new):
    """Return `new` with every key of `old` it does not mention carried over."""
    out = dict(new)
    for k, v in (old or {}).items():
        if k not in out:
            out[k] = v
    return out

# How a page laid its prices out. One vocabulary, imported by both the gate and
# the applier: they used to hold separate copies, and changing one left the other
# refusing valid work. A value is patch-legal only if it is in PATCH_LAYOUTS; the
# rest are known to the gate so it can name why it refuses them.
LAYOUTS = {
    'single': 'one price column',
    'two_column_portion': 'two columns, a full portion and a half or similar - each price carries its own label',
    'glass-bottle': 'two columns, glass and bottle - matched column by column',
    'inr-points': 'two columns, INR and loyalty points - REFUSED, the read crosses them',
    'crossed': 'two columns of separate sections read across the gutter - REFUSED, names and prices come from different items',
    'side-by-side-sections': 'two sections side by side, each column read on its own and matched to its own prices',
    'section_header': 'one price printed above a group of rows',
    'three_column_measure': 'three price columns on one line - a measure (60 ml), a bottle price and a discounted bottle price - each figure carried under its printed label, the smallest measure as the row price',
    'mixed': 'more than one price layout across the deck - each row records its own price_layout, and the venue-level value is this rather than a claim about every page',
    'unknown': 'column layout not established - REFUSED',
}

# What a patch may name. The refusal-only values stay out of it.
PATCH_LAYOUTS = {'single', 'two_column_portion', 'section_header', 'three_column_measure'}
