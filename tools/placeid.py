#!/usr/bin/env python3
"""One place, whichever way its id is spelled.

Google writes the same place id in two forms in this corpus, and comparing them as strings says
they are different places:

    ChIJX_NtUvVRgUcRUoe0QmT90Os                 the token, which most search links carry as
                                               ?query_place_id= or ?q=place_id:
    0x478151f5526df35f:0xebd0fd6442b48752       the feature pair, which a /maps/place/ permalink
                                               carries in its data parameter as !1s0x...:0x...

The token is the base64 of a four-field protobuf that holds that same pair: 0x0a, the length, 0x09,
eight bytes of cell id little-endian, 0x11, eight bytes of feature id little-endian. Decoding and
re-encoding are both exact, so either spelling can be turned into the other and compared.

31 December: apply_photo_patch refused all fifteen of Bergamo's rows as "matches 0 rows" because
the patch carried tokens and the rows carried permalinks. The rows were right there. The same shape
then cost the photo-gap lane three cities. So this lives in one place and the lanes call it.

    import placeid
    placeid.normalise('ChIJX_NtUvVRgUcRUoe0QmT90Os')
        '0x478151f5526df35f:0xebd0fd6442b48752'
    placeid.token('0x478151f5526df35f:0xebd0fd6442b48752')
        'ChIJX_NtUvVRgUcRUoe0QmT90Os'
    placeid.same_place(patch_id, row_link_or_id)      # True for either spelling
    placeid.ids_in(link)                              # every id the link states, normalised

A name is still not an identity: this compares ids, and an id it cannot decode is returned as it
came in rather than guessed at.

    python3 tools/placeid.py ChIJX_NtUvVRgUcRUoe0QmT90Os     # show the round trip
"""
import base64
import re
import sys

# The two spellings as they appear in a link or as a bare value.
TOKEN = re.compile(r'ChI[A-Za-z0-9_-]{10,}')
FTID = re.compile(r'0x[0-9a-fA-F]+:0x[0-9a-fA-F]+')
# A link can carry a token after place_id= / place_id: / !19s, and the pair after !1s.
IN_LINK_TOKEN = re.compile(r'(?:place_id[=:]|!19s)(ChI[A-Za-z0-9_-]{10,})')
IN_LINK_FTID = re.compile(r'!1s(0x[0-9a-fA-F]+:0x[0-9a-fA-F]+)')


def _b64decode(tok):
    return base64.urlsafe_b64decode(tok + '=' * (-len(tok) % 4))


def ftid_from_token(tok):
    """The feature pair a ChIJ token encodes, as 0x...:0x..., or None if it does not decode."""
    tok = (tok or '').strip()
    if not tok.startswith('ChI'):
        return None
    try:
        raw = _b64decode(tok)
    except Exception:
        return None
    if len(raw) < 20 or raw[0] != 0x0a:
        return None
    body = raw[2:2 + raw[1]]
    if len(body) != 18 or body[0] != 0x09 or body[9] != 0x11:
        return None
    cell = int.from_bytes(body[1:9], 'little')
    fp = int.from_bytes(body[10:18], 'little')
    return '0x%x:0x%x' % (cell, fp)


def token_from_ftid(ftid):
    """The ChIJ token a feature pair encodes, or None if it is not a pair."""
    ftid = (ftid or '').strip()
    m = re.fullmatch(r'0x([0-9a-fA-F]+):0x([0-9a-fA-F]+)', ftid)
    if not m:
        return None
    cell = int(m.group(1), 16)
    fp = int(m.group(2), 16)
    body = b'\x09' + cell.to_bytes(8, 'little') + b'\x11' + fp.to_bytes(8, 'little')
    raw = b'\x0a' + bytes([len(body)]) + body
    return base64.urlsafe_b64encode(raw).decode('ascii').rstrip('=')


def normalise(pid):
    """One canonical spelling for comparison: the feature pair when the id can be decoded.

    A token and a pair for the same place normalise to the same string; anything else is returned
    stripped and otherwise untouched, because an id this cannot decode is still an id and must not
    be turned into a different one."""
    pid = (pid or '').strip().replace('%3A', ':')
    if not pid:
        return ''
    ft = ftid_from_token(pid)
    return ft or pid


def ids_in(link):
    """Every id a link states, normalised. A permalink states one pair; a search link one token."""
    link = (link or '').replace('%3A', ':')
    out = []
    for m in IN_LINK_FTID.finditer(link):
        out.append(normalise(m.group(1)))
    for m in IN_LINK_TOKEN.finditer(link):
        out.append(normalise(m.group(1)))
    # A permalink can state both spellings for one place, and two ids that normalise to the same
    # key are one id: an index built straight from this list would hold the same row twice and a
    # lookup would then read as "matches 2 rows", which is a refusal for a row that is not ambiguous.
    seen, uniq = set(), []
    for i in out:
        if i and i not in seen:
            seen.add(i)
            uniq.append(i)
    return uniq


def same_place(a, b):
    """True when a and b name the same place in either spelling.

    a may be an id or a whole link; b the same. Empty or undecodable values never match: a blank
    id is not a place, and two blanks are not the same place."""
    left = set(ids_in(a)) | ({normalise(a)} if normalise(a) else set())
    right = set(ids_in(b)) | ({normalise(b)} if normalise(b) else set())
    left.discard('')
    right.discard('')
    return bool(left & right)


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    for value in argv[1:]:
        ft = ftid_from_token(value)
        print('%s' % value)
        if ft:
            print('  feature pair  %s' % ft)
            print('  back to token %s' % token_from_ftid(ft))
            print('  round trip    %s' % ('exact' if token_from_ftid(ft) == value else 'MISMATCH'))
        elif FTID.fullmatch(value.strip()):
            tok = token_from_ftid(value)
            print('  token         %s' % tok)
            print('  back to pair  %s' % ftid_from_token(tok))
            print('  round trip    %s' % ('exact' if ftid_from_token(tok) == normalise(value) else 'MISMATCH'))
        else:
            print('  not a place id this can decode; normalised to %r' % normalise(value))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
