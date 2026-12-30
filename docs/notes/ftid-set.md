# The feature-id rows: what the ftid defect was, and where the set stands

635 rows in the atlas carry a `/maps/place/` link whose identity is a feature id after `!1s`
(`0x..:0x..`) and no ChIJ anywhere in the link. They are place-encoded - the applier's anchor test
accepts them by URL - so they were never refused a fill. What went wrong is narrower and worse: the
harvester rebuilt its navigation URL from `query_place_id`, and a feature-id link has no such
parameter, so the rebuilt URL came back empty and the read fell through to a name search. The row's
week was then written as if it had been read from the row's own page.

The fix was to read at `https://www.google.com/maps?ftid=<the row's own 0x..:0x..>`, which resolves
to the venue page without touching the row's link, and to record `resolved_place_id` on every row
read that way.

## Where the set stands, 31 December

- 635 feature-id rows, in 18 cities.
- 237 carry a week; 398 carry none.
- Of the 237, **118 were written by this programme** and have now been re-read at their own feature
  id: mumbai 51, gurgaon 33, bengaluru 29, navi-mumbai 1. Of those, 113 carry `resolved_place_id`.
  The other five are mumbai's: four are held `reverify` because the re-read could not confirm the
  week, and one - KidZania | Mumbai - is held because it shares its link with another row in the
  city, which is a duplicate question rather than a read question.
- 124 rows carry a week with no `resolved_place_id`. They are ingest-era, not this programme's, and
  they stay unproven: the first candidates for any verification pass.
- 398 rows carry no week at all. They are ordinary fillable work, not a defect.

Per city, the four that were re-read: mumbai 70 feature-id rows / 56 with a week / 50 with a
resolved id / 6 held; gurgaon 44 / 42 / 33 / 0; bengaluru 71 / 29 / 29 / 0; navi-mumbai 1 / 1 / 1 / 0.

## Seven week changes, and each says what moved

The re-read changed seven weeks across the 118, every one naming the days that moved and carrying
the previous week in its note. The rest were confirmed as they stood, which is the outcome that
matters most: a re-read that changes nothing is evidence the original read was right.

## Closures: 25 of the 237, and the number to watch

25 rows in the feature-id set carry a printed closure - an empty list for a day, which is a fact
and not an absence. In the four re-read cities the file holds 15, while the patches declared 12:
the three others already had their closure before the re-read, so a patch-level count and a
file-level count answer different questions and both should be printed.

Twelve closures across 114 rows is low enough to be worth a standing question rather than a result.
A venue shut one day a week is ordinary; a corpus where almost none is more likely to be the parser
not emitting them than the world. Every close-out should count closures, and a city of a hundred-odd
rows returning zero is a reason to read the parser before believing the city.
