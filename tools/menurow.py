"""Row-level rules for a menu rewrite, kept apart so they can be tested without
running an applier.

A reissue writes whole rows. The first version of tools/apply_venue_menu.py built
every item from the fields it knew and dropped the rest, so provenance notes and
page ids the lane had put on the row disappeared with no line in any report.
Main, 29 Dec: preserving unknown keys on write is the other half of refusing
unknown keys on read.
"""


def merge_item(old, new):
    """Return `new` with every key of `old` it does not mention carried over."""
    out = dict(new)
    for k, v in (old or {}).items():
        if k not in out:
            out[k] = v
    return out
