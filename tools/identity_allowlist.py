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
    """Case, accents, punctuation and spacing folded away, so a heading and a name can be compared.

    2 January: an accented row name ("Sante") and the page's unaccented heading were being compared as
    different strings because the accent was stripped to nothing rather than folded to its letter.
    """
    import unicodedata
    s = unicodedata.normalize('NFKD', s or '')
    s = ''.join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r'[^0-9a-z\u0600-\u06ff ]+', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def row_place_ids(row):
    """Every id a row states for itself: the ids in its own link, and its resolved id."""
    ids = {placeid.normalise(i) for i in placeid.ids_in((row or {}).get('link') or '')}
    _r = placeid.normalise((row or {}).get('resolved_place_id') or '')
    if _r:
        ids.add(_r)
    return {i for i in ids if i}


STOP = {'the', 'and', 'cafe', 'bar', 'restaurant', 'hotel', 'kitchen', 'brewery', 'lounge',
        'rooftop', 'grill', 'cafe,', 'india', 'mohali', 'panchkula', 'chandigarh', 'sector'}
MAX_METRES = 150.0


def _distinctive(text):
    return {w for w in _flat(text).split() if len(w) >= 3 and w not in STOP}


def _names_agree(row_name, heading):
    """A distinctive token in common, allowing a spelling that only differs at the tail.

    "Medusa" against "La Medusaa" and "OvenFresh" against "Oven Fresh" are the same word written two
    ways, and the numbers still have to agree for the pair to pass - this widens nothing on its own.
    """
    a, b = _distinctive(row_name), _distinctive(heading)
    if a & b:
        return True
    for x in a:
        for y in b:
            if len(x) >= 5 and len(y) >= 5:
                short, longer = (x, y) if len(x) <= len(y) else (y, x)
                # Bounded: at most two characters of tail difference. A rule that accepts more will
                # eventually merge two different venues with similar names, and the numbers that
                # corroborate this pair would not stop it - they are checked before this runs, but a
                # chain of two nearby branches shares an address block.
                if longer.startswith(short) and len(longer) - len(short) <= 2:
                    return True
    if _flat(row_name).replace(' ', '') == _flat(heading).replace(' ', ''):
        return True
    return False


def _blocks(text):
    return set(re.findall(r'(?:sector|phase)[\s-]*(\d+[a-z]?)', _flat(text)))


def _metres(a, b):
    import math
    R = 6371000.0
    p = math.pi / 180
    dlat = (b[0] - a[0]) * p
    dlon = (b[1] - a[1]) * p
    x = math.sin(dlat / 2) ** 2 + math.cos(a[0] * p) * math.cos(b[0] * p) * math.sin(dlon / 2) ** 2
    return 2 * R * math.asin(math.sqrt(x))


def allowlist_hit(entries, heading, row_ids, row_name=None, landed_address=None, landed_coords=None):
    """The entry that lets this pair past the gate, and what the pass rested on.

    Two mechanical paths, and nothing here reads the reason:

      place id   the entry's id is one the row states for itself, in its link or its resolved id;
      numbers    the entry carries the address and the coordinates that were read, the fill states its
                 own, and the two agree - within 150 m, and on the sector or phase the address names -
                 with a distinctive token of the row name in the heading.

    2 January, main's ruling: address, coordinates and a distinctive name token agreeing is an identity
    proof a person would accept; the same evidence stated in prose is not, which is why the prose path
    was removed. A row with no entry still fails the gate.
    """
    for e in entries:
        if _flat(e.get('landed_h1')) != _flat(heading):
            continue
        pid = placeid.normalise(e.get('place_id') or '')
        if pid and pid in row_ids:
            return e, 'place id'
        ea = str(e.get('address') or '').strip()
        elat, elng = e.get('lat'), e.get('lng')
        if not ea or not isinstance(elat, (int, float)) or not isinstance(elng, (int, float)):
            continue
        if not landed_address or not landed_coords:
            continue
        if not _names_agree(row_name or '', heading):
            continue
        if _metres((float(elat), float(elng)), (float(landed_coords[0]), float(landed_coords[1]))) > MAX_METRES:
            continue
        eb, lb = _blocks(ea), _blocks(landed_address)
        if not (eb and lb and eb & lb):
            continue
        return e, 'address+coordinates'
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
