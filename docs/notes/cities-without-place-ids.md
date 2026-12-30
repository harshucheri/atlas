# Cities whose rows carry no Google place id

District prints no Google place id on a venue page. Sangli's lane probed all 903 of its
pages for resId, restaurantId, entityId and query_place_id and found none, and Hubli's
81 rows are the same. So a row from a District batch carries a stated absence:

    "place_id_note": "the source carries no place id (District prints none); see
                      docs/notes/cities-without-place-ids.md"

It is a field on the row, not a blank. An empty field reads as unfinished work to the
next pass, and the obvious way to finish it - searching Maps by name - is the identity
that was banned after Riyadh: a name match is not a place, and a wrong place id is
worse than none.

## What still works

The app derives everything it needs from the link. `rowLinkKey` (hotel dedupe) reads the
place id out of the link when there is one and otherwise keys on the link with its query
and fragment stripped; `menuKey` folds the whole link into an `o-` key when there is no
place id. A venue is listed and opened from its link and address alone.

## Known limits, written down so nobody discovers them later

1. **The app's own dedupe cannot catch a duplicate that arrives later.** With no place
   id, `rowLinkKey` falls back to the stripped link, so two rows for one venue filed
   under different District slugs produce different links and are not deduplicated.
   Sangli's batch was checked on name and address before it was cut - 63 distinct
   name-and-address keys across 65 rows, with Cafe Crush's three genuine branches as the
   only repeat - so it is clean on the way in. A later duplicate will not be caught by
   the app; it has to be caught before the batch is cut.

2. **The photo programme cannot reach these rows.** Every photo lane keys on a place id,
   so a city without one is invisible to it until something supplies an id by a route
   other than a name search.

3. **The backlog is counted, not hidden.** 146 rows across Sangli and Hubli wait on a
   place id.
