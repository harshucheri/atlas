#!/usr/bin/env python3
"""Reduce an area label to the locality a person would name.

"Middle Circle, Connaught Place, Central Delhi" -> "Connaught Place"
"Dwarka, South West Delhi"                      -> "Dwarka"
"Unity One Mall, Rohini, New Delhi"             -> "Rohini"
"N Block, Connaught Place"                      -> "Connaught Place"

The rule: split on commas, drop trailing segments that are only the district,
state, country or the city itself, drop a leading sub-block or building, then keep
the LAST segment left. That removes the sub-block in front and the district behind
without inventing anything: the chip is always text that was already in the row. A
label with no comma is left alone. The result is written to area_clean, which the
app reads first; area and area_group stay as the source wrote them.

1 January: the leading drop covers buildings as well as sub-blocks. Rows written
"Venue, Quarter" were keeping the venue, so a restaurant inside a hotel got the
hotel as its chip and the quarter disappeared from the index: "Sayaji Hotel, Vijay
Nagar" became "Sayaji Hotel", "Select Citywalk, Saket" became "Select Citywalk". A
chip that reads "ITC Maurya" is a filter nobody would use. The test is the segment's
own words - a hotel, resort, inn, suites or mall word, or one of the brand names in
BUILDING - and never the row's name, because a venue whose name carries its quarter
("Drama Connaught Place") must keep the quarter and not lose it to a rule that reads
the venue name as a building.

Usage: python3 tools/area_normalise.py --cities data/cities [--apply]
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile

GENERIC = re.compile(
    r'^(?:(?:north|south|east|west|central|new|old|upper|lower)\s+)?'
    r'(?:delhi|mumbai|bombay|bengaluru|bangalore|kolkata|chennai|pune|hyderabad|'
    r'gurgaon|gurugram|noida|ghaziabad|faridabad|india|u\.?s\.?a?|united states|'
    r'united kingdom|england|france|spain|italy|portugal|germany|netherlands|'
    r'belgium|austria|greece|japan|china|thailand|indonesia|uae|united arab emirates)$',
    re.I)
SUBUNIT = re.compile(r'^(?:block|phase|plot|shop|unit|floor)\b', re.I)
# A sub-block is a place inside a locality, not a locality: a circle, a block, a
# building, a mall. Those come off the front; everything else is kept, because
# "Basant Lok, Vasant Vihar" is Basant Lok and "Hudson Lane, GTB Nagar" is
# Hudson Lane - the first locality named, not the last.
SUBBLOCK = re.compile(
    r'^(?:(?:middle|inner|outer)\s+circle|block\s+[a-z0-9]+|[a-z0-9]\s*block|'
    r'.*\b(?:building|house|tower|mall|complex|plaza|arcade|centre|center|'
    r'market|showroom)\b.*)$', re.I)


BUILDING = re.compile(
    r'.*\b(?:hotel|hotels|resort|resorts|inn|suites|motel|guesthouse|welcomhotel|'
    r'citywalk|marriott|radisson|sheraton|hyatt|novotel|sayaji|itc|leela|oberoi|'
    r'promenade|residency|daspalla|greenpark|effotel|infiniti|essentia|papaya|dolphin)\b.*$',
    re.I)
# A brand that is also a place word: "The Park" is a hotel here and "Panchshila Park" is a
# colony, so the word alone cannot decide and only the whole segment can.
BUILDING_EXACT = {'the park'}


def is_building(seg):
    s = str(seg or '').strip()
    return bool(s) and (s.casefold() in BUILDING_EXACT or bool(BUILDING.match(s)))


def normalise(label, city='', state='', country=''):
    s = str(label or '').strip()
    if not s or ',' not in s:
        return s
    parts = [p.strip() for p in s.split(',') if p.strip()]
    if not parts:
        return s
    drop = {str(x).strip().lower() for x in (city, state, country) if str(x or '').strip()}
    while len(parts) > 1:
        last = parts[-1]
        if last.lower() in drop or GENERIC.match(last) or SUBUNIT.match(last):
            parts.pop()
            continue
        break
    while len(parts) > 1 and SUBBLOCK.match(parts[0]):
        parts.pop(0)
    while len(parts) > 1 and is_building(parts[0]):
        parts.pop(0)
    if not parts:
        return s
    first = parts[0]
    if first.lower() in drop or GENERIC.match(first):
        return parts[-1]
    return first


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--cities', required=True)
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()

    before_labels = after_labels = 0
    rows_changed = 0
    for name in sorted(os.listdir(a.cities)):
        if not name.endswith('.json'):
            continue
        p = os.path.join(a.cities, name)
        try:
            doc, rows, dump, shape = cityfile.load(p)
        except Exception:
            continue
        if not isinstance(rows, list):
            continue
        seen_before = set()
        seen_after = set()
        changed = 0
        for r in rows:
            if not isinstance(r, dict):
                continue
            raw = str(r.get('area') or r.get('area_group') or '').strip()
            if not raw:
                continue
            seen_before.add(raw)
            clean = normalise(raw, r.get('city'), r.get('state'), r.get('country'))
            seen_after.add(clean)
            if clean and clean != r.get('area_clean'):
                r['area_clean'] = clean
                changed += 1
        before_labels += len(seen_before)
        after_labels += len(seen_after)
        rows_changed += changed
        if changed and a.apply:
            # 1 January: this used to write the file with json.dumps(indent=1), which is not the
            # shape most city files use - 1,572 of 1,579 would have been reformatted whole, and a
            # diff nobody can read is a change nobody can check. cityfile keeps each file's own
            # shape, the same way every other applier writes a city file.
            cityfile.write(p, doc, dump, expected=changed, changed=changed)
    print(json.dumps({'distinct_area_labels_before': before_labels,
                      'distinct_area_labels_after': after_labels,
                      'rows_changed': rows_changed, 'applied': bool(a.apply)}, indent=1))
