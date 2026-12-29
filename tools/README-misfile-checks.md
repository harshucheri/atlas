# Misfile checks: what works, what does not, and why

Written 29 Dec after the Saint-Louis and Fort Portal cases. The point of this
file is to stop the next person re-running a check that cannot see the thing
they are looking for.

## What was checked, and what it found

| check | reach | result |
|---|---|---|
| coordinates outside the city's country | 15.2% of rows (13,535 of 89,014) | 0 rows more than 300 km from their own city's median |
| coordinates against geo.json | 1,345 cities | 22 cities stored in the wrong place; fixed to the median of their own rows |
| another country's postal signature in the address | 96% of rows | 25 matches, all explainable (Gibraltar GX11, an Irish Eircode, an Israeli "IL 88000") |
| another Indian city's name in the address | all rows, name match | dominated by false positives, see below |

## The three traps

**Dwarka.** 21 Delhi rows match "Dwarka", which is both a Delhi district and a
Gujarat city. Smaaash Dwarka, ISKCON Temple Dwarka, Dwarka Kalibari are all
correctly in Delhi. A domestic city name match is a candidate, never a finding.

**Cafe Delhi Heights.** It sat in delhi.json with a Google listing for the Malad
West, Mumbai outlet: a row 1,400 km from the city it was filed under, and no
cheap check can see it. Not coordinates (the row carries none), not a postal
signature (the address is a locality string), not a PIN (see below). Only a
gazetteer lookup resolves it.

**No PINs in the NCR.** Not one row in Delhi, Gurgaon, Noida, Greater Noida,
Ghaziabad or Faridabad carries a six-digit PIN in its address text. A PIN-zone
test has nothing to read in exactly the cities the owner uses most.

## Street suffixes are not a detector

"Blvd", "Hwy", "Suite" across non-US rows gives 98 hits and almost all are
legitimate (Anzac Hwy in Adelaide, Kennedy Hwy in Cairns, Marina Blvd in
Darwin). Noise, not signal. Do not use it.

## The hours bug signature

A week-table window that opens at exactly 00:00 and closes within two hours is
what "12 PM-12:30 AM" became when the noon repair fired on an unambiguous time.
346 rows across 26 cities carry it; the list is in hours-suspect-00xx.json.
Candidate, not finding: a venue genuinely open from midnight for an hour looks
the same, so re-read the raw day rows first.
