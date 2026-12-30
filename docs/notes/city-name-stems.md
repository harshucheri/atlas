# City names, file stems and the two that lost their diacritics

A lane names a city the way its source prints it - `Kraków`, `Málaga`, `Düsseldorf` - and
the file stem is usually ASCII. Until 30 December `tools/apply_city_rows.py` folded a city
name by keeping only alphanumerics, which kept the accents: `Kraków` folded to `krakw`,
`Łódź` to `d`, and seven cities and 90 rows were refused as "names the city" when the row
was in fact correct and the comparison was not.

The fold now lives in `tools/cityfile.py` as `fold_name()` and `resolve_city()`. It folds
accents to ASCII, then the letters that have no decomposition (L-stroke, O-slash, D-stroke,
ae, oe, sharp s), then compares. `apply_city_rows`, `apply_area_patch` and
`apply_city_images` resolve a city through it. **The stored value is never rewritten:** a
row keeps the city name its source printed, and only the comparison folds.

## Two stems are not ASCII, and the index is what saves them

`data/cities/wroc-aw.json` and `data/cities/odz.json` were created with the L-stroke lost.
Their stems cannot match any fold of `Wrocław` or `Łódź`. Their `index.json` entries still
carry the real names, so `resolve_city()` reads the index's own city names *before* the
stems and both resolve correctly.

**Do not rename these files.** The stem is the live URL for a city page, and renaming it for
tidiness would break every link to it while gaining nothing: resolution already works. If a
third such stem ever appears, add it the same way - the index name is the authority.

Measured at 30 Dec 2026: 1,587 city files, two stems with lost diacritics, both resolved by
their index names.
