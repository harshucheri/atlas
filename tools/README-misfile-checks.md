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

## Which test decides where a row belongs

Main's ruling, 29 Dec: coordinates first, address second, name matching only
where neither settles it.

So a row inside its city's box is kept even when its postal address names another
city, and the address city is written on the row so a reader sees the postal city
without the venue moving. Hosur's SAR Fantasy Water Park, KIDZTOPIAA and
Racepace Go-Karting all print Bengaluru while their coordinates fall inside the
Hosur box, which is what a state-line town looks like.

The other direction is the misfile: a row outside the box whose place page names
a different city, when the row's own name does not carry that city either. A row
whose name does carry it - "KidZania | Mumbai" in Bhiwandi's file - is
corroborated rather than misfiled, and keeps its place page.

## Two thin-edge files, one move pass

29 Dec: Mahbubnagar's file holds Hyderabad's venues, 60 to 100 km away - 18 of
its rows - and Hosur's holds Bengaluru's, 11 of them. The misfiled list in
misfiled-area-rows.json is now the input to a single move pass across every
thin-edge file rather than a per-city chore, and each entry carries the target
city and, where the target file already has that venue, its row and name.
