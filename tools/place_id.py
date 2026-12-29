"""One place_id reader, so a placeholder is never mistaken for an id.

The city files carry a literal `NONE` in some image_source values
(`.../place/?q=place_id:NONE`). A naive regex reads that as a place id, and every
such row in a city then looks like a duplicate of every other - which is how two
Mbabane hotels were once merged into a third row by mistake. Anything that
resolves to NONE, NULL, UNDEFINED or an empty string is not an id.
"""
import re

_COORD = re.compile(r'!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)')
_PATTERNS = (
    re.compile(r'query_place_id=([A-Za-z0-9_\-]+)'),
    re.compile(r'place_id:([A-Za-z0-9_\-]+)'),
    re.compile(r'!1s0x[0-9a-f]+:0x([0-9a-f]+)'),
)
_BAD = {'', 'NONE', 'NULL', 'UNDEFINED', 'NAN'}


def place_id(*urls):
    for url in urls:
        for pat in _PATTERNS:
            m = pat.search(url or '')
            if m:
                v = m.group(1)
                if v.upper() not in _BAD:
                    return v
    return None


def coords(*urls):
    for url in urls:
        m = _COORD.search(url or '')
        if m:
            return (float(m.group(1)), float(m.group(2)))
    return None
