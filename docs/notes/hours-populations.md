# The two hours populations

Written 31 Dec 2026, after Surat. Every row without a week belongs to one of two
populations, and they are filled by different methods. Adding them together, or filling
them the same way, is how a week ends up on the wrong business.

## Population one - the link carries the identity

The row's link is a Google Maps place URL with the place encoded in it (a `ChIJ...` id, or
a `/maps/place/...` path). The row is identified by that id, so its hours can be read from
that page and written with confidence.

- Size at 31 Dec: 65,048 rows with no week are place-encoded. The atlas holds 91,926 rows,
  of which 80,221 are place-encoded (87.3%).
- Method: read the page, parse the panels, write the week. `tools/apply_hours.py` in mode
  `fill` accepts these.
- The Surat tranche ran here and produced 18 anchored fills out of 195 rows.

## Population two - the link carries only a name

The link is a district.in or zomato page, another site, or a plain Maps search query
(`/maps/search/?api=1&query=<name>`). There is no place id anywhere in it, so the only thing
identifying the row is its name.

- Size at 31 Dec: about 8,400 rows with no week - district 5,936, other-site 4,920 and plain
  search 723 across the atlas, less the ones already filled.
- Method: resolve the name to one place page first, record the resolved place id, then read
  that page. The applier refuses a fill on such a link unless the row carries
  `resolved_place_id`, and writes that id onto the row.
- A row moves from population two to population one only by having a resolved id written
  onto it. Never by assumption, and never because a name search returned something that
  looked right.

## What Surat taught

Surat 1 filled 72 rows, of which 54 had to be pulled: their weeks came from a name search
that landed on results lists or on other businesses, and the lane's own record showed
headings that were not the venue - four of them literally "Hours". The pull was decided row
by row on the evidence (place-encoded link AND the heading matched the name), not on a
count, because the count moved three times in an hour (17, 58, 73) and each version was
measuring a different population.

Two states that look the same in the file and are not: a row that was never read, and a row
that was read wrongly and pulled. The pulled rows carry a note saying so, because only one
of the two deserves a re-read first.
