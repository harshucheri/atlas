"""The key a menu file is named for.

A menu used to be fetched by the row's position in the city file -
data/menus/<city>/<i>.json - so deleting any row above it shifted every menu
below onto the wrong venue. Mumbai lost a row to the geo pass and 341 of its
files ended up one place early with nothing warning; the 21 retirements of
30 December left the gate failing on a file that had landed on a row with no
menu source. The key here is the row's own identity, so a deletion cannot move
any file at all.

The row carries no place_id field. What it carries is a link, and the link is
what the app already treats as a row's identity (rowLinkKey for hotel dedupe,
photoKeys for photographs). So the key is read off the link:

  p-<google place id>     the id in query_place_id= / place_id:, 70 of 1,261 rows
  d-<district slug>       district.in/dining/<city>/<venue>,      1,091 rows
  z-<zomato slug>         zomato.com/<city>/<venue>,                 63 rows
  o-<fold>-<hash8>        anything else, 37 rows, hash over the whole fold

Measured on the tree at 335ec80: 1,261 menu-carrying rows, 1,261 keys, no two
the same inside a city, longest key 70 characters.

app.js carries the same function in JavaScript. The two are checked against each
other over every row by tests/menu_key_check.py - if they drift by one character
the app 404s on every menu, so the check is the guard, not the comment.
"""

import re

PLACE_ID = re.compile(r'(?:query_)?place_id[:=]([A-Za-z0-9_-]+)')
DISTRICT = re.compile(r'district\.in/dining/[^/?#]+/([^/?#]+)', re.I)
ZOMATO = re.compile(r'zomato\.com/[^/?#]+/([^/?#]+)', re.I)
SCHEME = re.compile(r'^https?://', re.I)
NON_WORD = re.compile(r'[^a-z0-9]+')


def fold(s):
    """The comparison form of a link: no scheme, no query, no fragment, folded.

    Same fold the app uses, so the two sides agree to the character: lowercase,
    every run of anything that is not a-z or 0-9 becomes one dash, and the
    dashes at either end come off.
    """
    s = SCHEME.sub('', str(s or '').strip())
    s = s.split('#')[0].split('?')[0].rstrip('/')
    return NON_WORD.sub('-', s.lower()).strip('-')


def _fnv1a(s):
    """FNV-1a 32-bit over the folded string, the same arithmetic app.js hash32 does."""
    x = 2166136261
    for ch in s:
        x ^= ord(ch) & 0xFFFF
        x = (x * 16777619) & 0xFFFFFFFF
    return x


def menu_key(row):
    """The key a row's menu file is named for, or '' when the row has no link."""
    link = str((row or {}).get('link') or '').strip()
    if not link:
        return ''
    m = PLACE_ID.search(link)
    if m:
        return 'p-' + m.group(1).lower()
    m = DISTRICT.search(link)
    if m:
        return 'd-' + fold(m.group(1))
    m = ZOMATO.search(link)
    if m:
        return 'z-' + fold(m.group(1))
    f = fold(link)
    if not f:
        return ''
    if len(f) <= 60:
        return 'o-' + f
    return 'o-' + f[:60] + '-' + ('%08x' % _fnv1a(f))


def carries_menu(row, pos, present):
    """True when this row is one the menu tree answers for.

    Three ways a row carries a menu: the array is on the row, has_menu says the
    venue has one (the file is then the only copy), or a file sits at its
    position in the tree as it stands. The third is what picks up a row that
    carries neither field but is served today.
    """
    m = (row or {}).get('menu')
    if isinstance(m, list) and m:
        return True
    if (row or {}).get('has_menu'):
        return True
    return present is not None and (str(pos) + '.json') in present
