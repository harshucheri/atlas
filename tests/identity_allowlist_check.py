#!/usr/bin/env python3
"""Prove the identity allowlist passes a pair on numbers, and only on numbers.

2 January: the first version passed an entry on a heading match plus a prose reason. Then the Chandigarh
dining pass showed the other half of the problem - twenty-one rows whose Google heading is a shorter form
of the row name, on district.in links that state no place id, so the id path could never fire. Main's
ruling: the entry may carry the address and the coordinates that were read, and the fill's own address and
coordinates must agree with them within a tight tolerance before the pair passes.

  a fill whose address and coordinates match the entry passes;
  a fill 5 km away does not;
  a fill whose address names a different sector does not;
  a fill whose heading is not the entry's heading does not;
  a row with no entry does not pass, whatever it looks like;
  the place-id path still passes a row that states the id.

    python3 tests/identity_allowlist_check.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import identity_allowlist as ia

failures = []


def check(ok, what, detail=''):
    if not ok:
        failures.append(what + (': ' + detail if detail else ''))
    print(('ok   ' if ok else 'FAIL ') + what)


ENTRY = {'row': 'TAO Cafe Kitchen Bar', 'landed_h1': 'Tao', 'place_id': '0x390fed21ee71c6bd:0xd1f0b76c8a174e16',
         'address': 'Sco 43, Sector 26, Chandigarh, 160019, India', 'lat': 30.7299586, 'lng': 76.8101038,
         'reason': 'the heading is the brand where the row names the venue, cafe, kitchen and bar',
         'added': '2027-01-02'}
ROW = {'name': 'TAO Cafe Kitchen Bar', 'link': 'https://www.district.in/dining/chandigarh/tao-cafe-kitchen-bar-sector-26'}
IDENT = {'row': 'Forni Rossi 543 Pizza Napoletana & Detroit Style Pizza', 'landed_h1': 'Forni Rossi Pizza Napoletana & Detroit Slice Pizza (R)',
         'place_id': 'ChIJBYykGYFbBEcRIOGpfHSzCrM', 'reason': 'branch number differs', 'added': '2027-01-02'}


def hit(**kw):
    a = dict(dict(row_name='TAO Cafe Kitchen Bar',
                  landed_address='Sco 43, Sector 26, Chandigarh, 160019, India',
                  landed_coords=(30.7299586, 76.8101038)), **kw)
    return ia.allowlist_hit([ENTRY], a.pop('heading', 'Tao'), ia.row_place_ids(ROW), **a)


def main():
    e, basis = hit()
    check(e is ENTRY and basis == 'address+coordinates', 'a matching address and coordinates passes', str(basis))
    e, _ = hit(landed_coords=(30.78, 76.85))
    check(e is None, 'a fill five kilometres away does not pass')
    e, _ = hit(landed_address='SCO 9, Sector 35, Chandigarh', landed_coords=(30.7299586, 76.8101038))
    check(e is None, 'an address naming another sector does not pass')
    e, _ = hit(heading='Tao Restaurant and Bar')
    check(e is None, 'a different heading does not pass')
    e, _ = hit(row_name='Some Other Venue')
    check(e is None, 'a row with no distinctive token in the heading does not pass')
    e, basis = ia.allowlist_hit([IDENT], IDENT['landed_h1'],
                                ia.placeid.normalise('ChIJBYykGYFbBEcRIOGpfHSzCrM') and {ia.placeid.normalise('ChIJBYykGYFbBEcRIOGpfHSzCrM')},
                                row_name='Forni Rossi 543 Pizza Napoletana & Detroit Style Pizza')
    check(e is IDENT and basis == 'place id', 'the place-id path still passes', str(basis))
    # The tail folding is bounded: one or two extra letters pass, more do not.
    check(ia._names_agree('Medusa Cafe & Bar', 'La Medusaa Bar and Lounge'), 'a one-letter tail passes')
    check(ia._names_agree('OvenFresh', 'Oven Fresh'), 'the same name spaced differently passes')
    check(not ia._names_agree('Medusa Cafe', 'Medusavilla Lounge'), 'a long tail difference does not pass')
    e, _ = ia.allowlist_hit([ENTRY], 'Tao', set(), row_name='TAO Cafe Kitchen Bar',
                            landed_address='Sco 43, Sector 26, Chandigarh', landed_coords=(30.7299586, 76.8101038))
    check(e is ENTRY, 'the numbers pass without any place id on the row')
    if failures:
        print('\n%d check(s) failed' % len(failures))
        for f in failures:
            print('  - ' + f)
        return 1
    print('\nall checks passed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
