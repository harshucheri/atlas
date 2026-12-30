# A duplicated venue is a missing insert, not a merge fault

Indore, 30 December. "The Village - By Maa Ki Rasoi" exists twice in the city file:
row 78 as "Maa Ki Rasoi" with 4,773 reviews, row 99 as "The Village By Maa Ki Rasoi"
with 5,154. Both source google_maps, both Sudama Nagar, both framed, and neither
carries a District link.

So the District row for that venue never landed at all. It was not merged away by a
dedupe that chose one identity over another; there was no District-linked row to
merge, and the duplicate happened to hide the gap. That distinction matters: a merge
fault would be visible as a row with one source where there should be two, while a
missing insert looks like a healthy row until someone notices the same venue twice.

## The rule that was applied

Keep the row with more reviews - the listing people actually use is the only fact
that settles which of two Google rows is the venue's primary one. On a tie, or with
no counts, keep the fuller name, since it contains the other. Row 78 was retired with
its name and review count recorded in data/reports/city-integrity-log.json.

## A venue has identities, not rows

Main's correction, and the rule the Indore case teaches: when a second source for a
place arrives, it enriches the keeper rather than adding a row. The first attempt at
Indore inserted the District row beside the Google row, which put the same restaurant
in the same neighbourhood twice and split its identity across two counts - the exact
fault the dedupe existed to prevent, arriving from the other direction.

So the kept row (98, "The Village By Maa Ki Rasoi", 5,154 reviews, with its frame)
now carries the District identity itself: district_link, district_slug
(the-village-by-maa-ki-rasoi-sudama-nagar) and district_name, the name District
prints. The inserted row was removed and Indore is back to 248 rows with one row for
the venue. There is no earlier row in the tree carrying a second venue link, so these
three key names are new; anything that keys on a District venue should read
district_slug.

The test for one place is the address and the name together, not the source. A
matching neighbourhood and a name that contains the other is a merge; anything less is
a question.

## The sweep this implies, not yet run

If one venue is doubled this way, others are. A routine sweep should pair rows inside
a city by proximity and name similarity across sources - a doubled venue inflates a
city's count and splits its reviews, which makes a city look richer than it is.

Not run. It is its own job, and it needs the same keeper rule: name both rows, keep
the one with the better evidence, and record which was kept and why.
