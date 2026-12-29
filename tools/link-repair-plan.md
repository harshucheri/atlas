# Search-style links: the census, and how the repair pass runs

A row's `link` is either a `query_place_id` URL (a specific place), a district.in URL (a specific page), or a search URL built from a name and a locality. Only the third kind can land on the wrong business, because a name search resolves to whatever Google thinks the name means.

## Counted 2026-12-29, live head

740 rows carry a search-style link, against 66,718 with a `query_place_id` and 21,556 others. They sit in 20 cities, and those are the cities the Google harvest worked: Hyderabad 110, Pune 90, Bengaluru 86, Chennai 86, Mumbai 86, Delhi 67, Jaipur 55, Gurgaon 51, then a tail.

Local set (his cities plus Dubai): Delhi 67 of 522, Gurgaon 51 of 197, Noida 37 of 151, Dubai 36 of 490, Faridabad 2 of 175, Greater Noida 0, Ghaziabad 0 = 193.

## Shape of the damage, from all 740

- 629 are `name + city`, the plain form.
- 49 carry a doubled locality: "Mystery Rooms | Connaught Place" queried as "Mystery Rooms | Connaught Place Connaught Place Delhi".
- 15 have the area in the name and again in the query without a literal doubled token: "The Grid | Kalyan Nagar Kalyan Nagar Bengaluru".
- 47 are a rewritten name rather than an appended locality: "Sri Karya Siddhi Anjaneya Temple" queried as "Karya Siddhi Anjaneya Temple Bengaluru".

So the assembly appends the area whether or not the name already ends in it, and something upstream also trims prefixes. The generator is **not in this repo** - the only maps/search code here is app.js's "open in Maps" helper, which builds its URL at click time and stores nothing - so the fix belongs in the harvest lane.

## How the repair pass runs

A search link is not automatically wrong: Qutb Minar, India Gate, Humayun's Tomb and the zoo all resolve correctly from theirs. The damage comes from names that are not unique. So the pass goes generic and shared names first, distinctive names later, and every row is verified by opening the page and matching the title to the row's name before the token is written.

Where two businesses share the name and neither is clearly the row's place, the link is left alone and the row is named in the report. A wrong token is worse than a search link, because it looks authoritative.

## Done

- **Red Fort, Delhi.** Was a search for "Red Fort Connaught Place Delhi", which resolves to Red Fort Capital, an office block. Now the verified place URL for ftid 0x390cfce26ec085ef:0x441e32f4fa5002fb, opened and read as "Red Fort", "Fortress · Netaji Subhash Marg". `image_source` set to the same URL. Photo was already the Diwan-i-Aam colonnade and was not touched; hours stay absent.

## Open

- Two Delhi rows have no link at all: Fig at Malcha, Shack Coffee Co. Not part of the 67.

## Wrong city, and what the coordinate test can see (2026-12-29)

A row whose place sits in another city is worse than a missing label: the reader is sent to the wrong city. Four rows were moved to gurgaon.json after checking the target file held no copy of the venue: V Club and Bharat Tennis Academy | Palam Vihar from delhi.json, Green park and Sector 15 II Park from faridabad.json. delhi 522 to 520, faridabad 175 to 173, gurgaon 197 to 201, total rows unchanged.

Every border case was left alone. Jasola, Jasola Vihar, Kalindi Kunj and the Funky Island rows are south-east Delhi places within 5-7 km of Noida's centroid because the two cities meet there; a coordinate test cannot tell them from a misfile. The Dada Mota Mandir is ambiguous and stays.

**The test only reaches part of the data.** Coordinates on rows, by city: delhi 399 of 522, gurgaon 26 of 197, noida 0 of 151, greater-noida 5 of 127, ghaziabad 3 of 224, faridabad 8 of 175, dubai 357 of 490. So any wrong-city count from coordinates is a floor, not a count.

**Separate item for the area-chips work, not started:** geocode the rows that carry no coordinates. The map view is thin wherever those rows are, and the wrong-city test cannot see them at all.

## The coordinate guard (added 2026-12-29)

A landed place must fall inside the city's own bounding box, not just match the row's name.
Name and title checks catch a wrong venue on the same street; they do not catch the right name in
another country, and both happened on the first Delhi chunk - "Millennium Park" resolved to Chicago
and "Get Nail'd" to Illinois.

Boxes live in tools/city-bboxes.json, derived by tools/city_bbox.py from the coordinates already
stored in each city's rows (place URLs carry !3d<lat>!4d<lon>). Padding is 5 km, or 15 km where a
city has fewer than eight coordinate-bearing rows, and those boxes are marked `weak`. 370 cities
have a box; 96 of them are weak. A city with no box is a refusal, never an assumption.

    python3 tools/city_bbox.py check delhi 28.612912 77.2295097   # -> inside

Use it on every repair in every city. Rebuild the boxes with `python3 tools/city_bbox.py build`
when a city gains rows with coordinates.

## The name rule, with the thresholds and the cases that set them (2026-12-29)

A landed page passes the name test when, after lowercasing and dropping stopwords (the, a, an, at,
of, and):

1. the title's tokens are a prefix of the row's tokens, or the row's are a prefix of the title's;
2. or one is a suffix of the other;
3. or the first tokens are equal AND the token overlap (Jaccard) is at least 0.6.

All three are needed, and the reason is the cases that pass and the cases that fail.

Passes because Google publishes the shorter name:
- "Microgravity" for "Microgravity Gaming Hub" (prefix)
- "Masti Zone" for "Masti Zone - Esplanade Mall" (prefix)
- "SkyJumper Trampoline and Amusement Park" for "SkyJumper Amusement Park" (first token equal, overlap 0.75)
- "I Dig History" for "Exploration At: I Dig History" (suffix)

Fails, and must keep failing:
- "Lets Pickle - The Pickle Ball Club" against "The Pickle Club" - first tokens differ ("lets" vs
  "pickle"), so the overlap branch never runs.
- "Mio Play By Wooray" against "Wooray Kids Playzone" - first tokens differ ("mio" vs "wooray").
- "Get Nail'd" against "The Gel & War Mega" - nothing in common.

Do not loosen these to make one row pass. A looser rule - any shared token, or a substring test -
accepts both wrong-venue cases above, and the whole point of the rule is that it refuses them.
If a row will not pass, it goes to left_named with the reason, which is a visible gap; a wrong venue
is an invisible error.

## The merge guard (2026-12-29)

A merge is refused outright when both rows carry a real place_id and the two ids differ. Google
assigns one id per place, so two ids are two places - branches of a chain, or two shops in one mall.
No name similarity and no coordinate proximity overrides it. `tools/merge_dupes.py` implements it and
raises MergeRefused rather than writing anything.

The guard exists because a bad merge shipped once: three Mbabane hotels became one row, because their
image_source carried the literal string `place_id:NONE` and a naive reader treated "NONE" as an id.
`tools/place_id.py` is the single reader now, and it rejects NONE, NULL, undefined and empty.

Two more rules from the same pass: the union is carried (hours, photo, area move to the survivor when
only the retired row had them, and what moved is recorded per merge), and where the stored name
contradicts the place - a name saying "Sector 67" over a place URL for "Bumble Tumble 83" - the link
is right and the name is corrected. That is a different repair from a wrong link with a right name.

## Rows with no usable link

Four rows carry `place_id:NONE` (three in Mbabane, one in Maun). They are the same defect as an empty
link and get repaired in the link-repair pass, not left as they are: every sweep that reads them
treats them as duplicates of each other until they are fixed.

## Commit log note (2026-12-29)

Commit `bae938f00` is mislabelled: it says eight Chandigarh duplicates were merged, but it carried
only the index rebuild. The merge script failed before touching the city file because its input JSON
was in the wrong box. The real merge is `3f5e86b7c`. One merge, two commits, and the log reads as if
there were two - corrected here rather than by rewriting a pushed message.

## Evidence order for a duplicate or a link question (2026-12-29)

Link evidence beats coordinate evidence. When the retired row's own page names the
same venue - a booking.com hotel page whose slug is the hotel, a district.in branch
page, a ticket page for the venue - that page is the evidence, and a coordinate
read is a second opinion the decision does not need. Coordinates are for when the
link is ambiguous: two rows with no page of their own, a place_id that does not
resolve, or two areas that could be one branch or two.

Two different district branch pages are two branches. That is the named pattern
for a same-name pair that must stay apart.

Counts: photo_file rows and any-frame rows come from tools/count_photos.py, one
formula over the whole set, every time. Reports name the formula so a move in the
numbers is a move in the data.

## Reading a maps search result (2026-12-29)

A `search/?api=1&query=` link behaves two ways and the driver must handle both.

1. When the query is confident, maps redirects straight to a place page. The
   current URL then carries `/maps/place/<name>/` and `!3d..!4d..`, so the name and
   the coordinates come from the URL itself; the place id comes from a JS read of
   the page (`ChIJ` match).
2. When it is not, the page is a result list. Reading that list out of the
   accessibility tree as `link "name" href="https://www.google.com/maps/place/..."`
   only worked on some pages in the noida batch - 17 of 20 rows came back with no
   candidates, while the same regex found five on another row minutes earlier. The
   list is rendered late and its anchors are not consistently in the first
   snapshot. The next attempt should wait for a result selector, or click the first
   result by ref and then read the place page as in case 1, rather than scraping
   anchors.

Rows already repaired in noida by this route: 3 Superco, 4 Happy Hoppers,
17 PlayAll Sector 141. The other 34 targets are untouched.

### Before a new read touches a city (owner's rule, 2026-12-29)

Prove the new read against rows already resolved the confident way, where the right
place_id is known, and require the same answer back. A list read is trustworthy only
once it agrees with the route that already works.

On a result list, take the first result only when its name matches under the
prefix-suffix-overlap rule; otherwise read the top three and refuse when none
matches. The failure to guard against is not "no candidates found" - it is "the first
result is a different place and looks close enough".

### The second route: an exact rating match (owner's rule, 2026-12-29)

A link may be accepted when the page's rating and review count match the row's
exactly - 4.7 from 372 on both sides - even where the name overlap falls under the
0.6 line. Record it as accepted on the rating match and note the overlap, so the
reasoning is visible. Never use it where only one of the two numbers matches.

### Dubai's box is wider for Hatta (2026-12-29)

Hatta is part of Dubai emirate but sits at 56.1 degrees east, so the city box used for
Dubai runs to lon 56.25 rather than the city's own 55.70. Suhaila Lake, Hill Park Hatta
and Hatta Heritage Village went in on clean name matches under the wider box. This is
a documented exclave, not a loosened rule: the name rule and the duplicate guard still
apply unchanged.

### The third route: an identical token set (owner's rule, 2026-12-29)

A name whose tokens are identical in a different order is the same name - "Theatre of
Digital Art (TODA)" and "TODA - Theatre of Digital Art" - and is accepted where the
first-token test would otherwise reject it. The condition is exact: the two token sets
must be equal, not merely overlapping, and the row must still pass the city box.

So there are three routes, each narrow enough that a wrong place cannot slip through on
it: name prefix or suffix, an exact rating-and-count match, and an identical token set.
