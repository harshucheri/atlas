#!/usr/bin/env python3
"""A city whose name is shorter than the tokenizer's floor must still vouch for its own addresses.

2 January, Bath. The locality gate reads "the city" off the city file rather than hardcoding it, and its
tokenizer drops words under five letters. Bath is four, so `city_tokens('bath', rows)` came back empty and
the address check could not pass for any fill in the city: "Marlborough Ln, Bath BA1 2NQ, United Kingdom"
was refused as naming neither the city nor any place the row names, on a row whose page was in Bath. That
is a check that can only fail, which is not a check.

The fix is that the city's own name counts as a token however short it is, matched as a whole word. This
pins both directions, and pins that a longer city name behaves exactly as it did before:

  Bath's own address passes;
  an address naming Wells, or Bradford-on-Avon, while the row is in Bath still fails;
  an address that merely contains the city name inside a longer word ("Bathurst", "bathroom") fails;
  a five-letter city (Leeds) passes on its own address and still fails on another town's.

    python3 tests/locality_short_city_check.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
import locality_gate as G

failures = []


def check(ok, what, detail=''):
    if not ok:
        failures.append(what + (': ' + detail if detail else ''))
    print(('ok   ' if ok else 'FAIL ') + what)


ROW = {'name': 'Royal Victoria Park', 'area': '', 'link': 'https://www.district.in/x/royal-victoria-park'}
ROWS = [ROW]
# The park's own coordinates: the gate's centre check is not what this test is about.
LATLNG = (51.3861504, -2.3720165)


def gate(city, address, latlng=LATLNG):
    pr = {'landed_address': address, 'landed_lat': latlng[0], 'landed_lng': latlng[1],
          'name': ROW['name'], 'link': ROW['link']}
    return G.check(ROW, pr, city, ROWS, centre_pt=latlng)


# 1. the city's own name, however short, vouches for its own address.
why = gate('bath', 'Marlborough Ln, Bath BA1 2NQ, United Kingdom')
check(not why, 'Bath\'s own address passes', str(why))

# 2. another town in the same county does not.
for other in ('Market St, Wells BA5 2RP, United Kingdom',
              'Silver St, Bradford-on-Avon BA15 1JX, United Kingdom',
              '1 High St, Bristol BS1 4DJ, United Kingdom'):
    why = gate('bath', other)
    check(any('names neither the city' in w for w in why), 'an address in %s fails' % other.split(',')[1].strip(), str(why))

# 3. the city name inside a longer word is not the city.
for trick in ('12 Bathurst Rd, London, United Kingdom', 'Unit 4, The Bathroom Centre, Swindon, United Kingdom'):
    why = gate('bath', trick)
    check(any('names neither the city' in w for w in why), 'a longer word containing the city name fails: %s' % trick[:34], str(why))

# 4. a five-letter city behaves as before: its own address passes, another town's fails.
row_leeds = {'name': 'Kirkstall Abbey', 'area': 'Kirkstall', 'link': 'https://www.district.in/x/kirkstall'}
why = G.check(row_leeds, {'landed_address': 'Abbey Rd, Leeds LS5 3EH, United Kingdom',
                          'landed_lat': 53.8207, 'landed_lng': -1.6069,
                          'name': row_leeds['name'], 'link': row_leeds['link']},
              'leeds', [row_leeds], centre_pt=(53.8207, -1.6069))
check(not why, 'Leeds\'s own address passes, as before', str(why))
why = G.check(row_leeds, {'landed_address': '1 The Headrow, Bradford BD1 1AA, United Kingdom',
                          'landed_lat': 53.8207, 'landed_lng': -1.6069,
                          'name': row_leeds['name'], 'link': row_leeds['link']},
              'leeds', [row_leeds], centre_pt=(53.8207, -1.6069))
check(any('names neither the city' in w for w in why), 'an address in Bradford still fails for a Leeds row', str(why))

# 5. the tokens themselves: Bath now yields its name, and the floor still applies to other words.
check('bath' in G.city_name_words('bath'), 'the city name is a word however short it is')
check('bath' not in G._tokens('bath'), 'the five-letter floor still drops short words from area labels')

if failures:
    print('\n%d failure(s):' % len(failures))
    for f in failures:
        print('  ' + f)
    sys.exit(1)
print('\nthe city\'s own name vouches for its addresses, and nothing else does')
