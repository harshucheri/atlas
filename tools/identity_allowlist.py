#!/usr/bin/env python3
"""The identity allowlist: pairs the name gate cannot pass honestly, and the check that lets them.

A fill needs its identity checked, and the gate is right to refuse a page whose heading does not carry
the row's name. But Google's heading for a venue is sometimes thinner than the row's own name - a row
naming a branch and a style lands on a page headed with the brand - and a similarity score in front of
every fill would be a guess wearing a number.

2 Jan 2027: the first version of this list passed an entry on a heading match plus either the row name
or the place id, with a reason field that was a sentence saying a person had judged the pair. A runtime
flag made the point that a sentence is not a check. So the entry now has to state the place id, and the
gate checks it against the ids the row states for itself - the ids in its own link, or its resolved id.
The heading still has to match exactly. The reason becomes a note about why the pair differs: printed
for the record, never the thing that decides.

The list is printed on every run, because an allowlist nobody can see the size of is a gate with a hole
in it.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import placeid

FIELDS = ('row', 'landed_h1', 'place_id', 'reason', 'added')


def _flat(s):
    """Case, punctuation and spacing folded away, so a heading and a name can be compared."""
    s = (s or '').lower()
    s = re.sub(r'[^0-9a-z\u0600-\u06ff ]+', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def row_place_ids(row):
    """Every id a row states for itself: the ids in its own link, and its resolved id."""
    ids = {placeid.normalise(i) for i in placeid.ids_in((row or {}).get('link') or '')}
    _r = placeid.normalise((row or {}).get('resolved_place_id') or '')
    if _r:
        ids.add(_r)
    return {i for i in ids if i}


def allowlist_hit(entries, heading, row_ids):
    """The entry that lets this pair past the gate, with the place id it rested on.

    Both halves are mechanical: the heading matches the landed heading exactly once case and
    punctuation are folded, and the entry's place id is one the row states for itself. Nothing here
    reads the reason.
    """
    for e in entries:
        if _flat(e.get('landed_h1')) != _flat(heading):
            continue
        pid = placeid.normalise(e.get('place_id') or '')
        if pid and pid in row_ids:
            return e, pid
    return None, None


def load(path):
    """Read and validate the list. An entry missing a field stops the run, not the row."""
    try:
        with open(path, encoding='utf-8') as fh:
            entries = json.load(fh)
    except FileNotFoundError:
        return []
    except Exception as exc:
        raise SystemExit('identity allowlist at %s is unreadable: %s' % (path, exc))
    if not isinstance(entries, list):
        raise SystemExit('identity allowlist at %s must be a list of entries' % path)
    for i, e in enumerate(entries):
        if not isinstance(e, dict):
            raise SystemExit('identity allowlist entry %d is not an object' % i)
        for k in FIELDS:
            if not str(e.get(k) or '').strip():
                raise SystemExit('identity allowlist entry %d carries no %r: every entry names the row, '
                                 'the heading it lands on, the place id that ties them and why they '
                                 'differ - the place id is what the gate checks mechanically' % (i, k))
    return entries
