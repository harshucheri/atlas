# Postcode route: the three pre-tests

Written 30 Dec 2026, after three cities where a cheap check would have saved the reads.

## The tests, in the order to run them

**1. Does the postcode resolve to a name that covers it, or to one member of a set?**
Portugal. A four-digit prefix can map to a merged freguesia that is exactly the prefix (Porto's 4000/4050 -> "Cedofeita, Santo Ildefonso, Sé, Miragaia, São Nicolau e Vitória", usable, shortened to Centro Histórico) or to one parish inside a prefix that covers several (Funchal's 9000 -> "Imaculado Coração de Maria", which would be wrong for most rows).
Two lookups answer it. If it is one member of a set, the city is not doable by prefix and goes to the street-level method instead.

**2. Can the postcode count produce three areas with none over half the rows?**
Germany. Count distinct PLZ against row count before harvesting. Berlin: 29 PLZ for 226 rows, fine. Regensburg: 5 PLZ for 59 rows, one area 43 rows - fails, so the rail is suppressed and the rows keep the value.
If the count cannot produce three areas, skip the city and record it as postcodes-coarser-than-the-chip. That is a note, not a gap.

**3. Is the area exact per postcode, or many-to-one?**
Netherlands is exact (a six-character postcode resolves to one buurt, and its wijk above it). Germany is many-to-one (a PLZ can straddle two Ortsteile). Exact needs no note on the row; many-to-one always carries one, so a later method with polygon data can refine it without re-deriving where the value came from.

## What each country's route actually is

- France: the arrondissement is the last two digits of a Paris 750XX postcode. Deterministic, no lookup, no table. Outside Paris the postcode is the commune and fails test 2 (it is the city itself).
- Portugal: four-digit prefix to freguesia through OSM Nominatim, `postalcode=NNNN&countrycodes=pt`, take `address.suburb`. Test 1 decides usability.
- Netherlands: full six-character postcode to buurt/wijk through AlleCijfers.nl (CBS data), read the `Wijk` row, not `Buurt` - the buurt gave 27 singletons in 106 rows against 14 for the wijk.
- Germany: five-digit PLZ to Ortsteil through Nominatim, `postalcode=NNNNN&countrycodes=de`, take `address.suburb`. Many-to-one; note on every row.
- Italy, Spain: the postcode resolves to the comune or municipio, which is the city. Expect test 2 to fail; probe once before closing.

## Where the method has failed and why

- Funchal: test 1 failed. Blank and recorded, pending street-level resolution.
- Regensburg: test 2 failed. Rows carry Altstadt, rail suppressed.
- Porto: test 1 passed on the merged union; the chip was shortened and the union name kept on the row.
- Amsterdam: test 3 exact, no notes needed.
- Berlin: test 3 many-to-one, notes on every row.

## The next method, already scoped

Street-level freguesia resolution: take the street name from the row's address and resolve the parish from the street rather than from the postcode prefix. It fixes Funchal (145 blanks) and Porto's 288 address-line residue in one pass. It needs a street-to-parish source, which Nominatim can give one address at a time but not in bulk, so the cost is one lookup per distinct street rather than per postcode.

## Where the area notes point

This is the reference for the area chip lane's postcode work. The rules it
records are enforced in two places in the repo:

- `build_index.py` writes area shards only for a name with two or more rows in
  that city, so a one-place area is carried on the row and never becomes a chip.
- `app.js` draws no area rail when a city has fewer than three names or when one
  name covers more than half its rows (Regensburg: 43 of 59 in one Altstadt
  chip). The rows keep their value and their note either way.

An inferred area carries its inference as `area_note` on the row, written by
`tools/apply_area_patch.py`, which also takes a note-only row for a patch that
annotates an area already applied.
