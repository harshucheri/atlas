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

## The duplicate census, run 31 December

Three groups in the whole atlas, six rows, in three cities - and one of the three is not a
duplicate place at all.

- Mumbai: "KidZania | Mumbai" (row 22) and "KidZania Mumbai Open House" (row 23), identical
  place link, both carrying a week. The same place under two names.
- Hyderabad: "Qutub Shahi Tombs" (row 223) and "Qutb Shahi Tombs" (row 231), identical place
  link, neither carrying a week. The same place under two spellings.
- Dubai: "Al Shindagha Museum" (row 50) and "Saruq Al Hadid Archaeology Museum" (row 52), which
  share a link to the authority's ticket-services page. Two different museums behind one source
  URL, so this is a shared source rather than a duplicated venue.

No group shares both a name and a link, so nothing here is a mechanical repeat.

Nothing is merged or retired. A duplicate is a removal decision, and removals are the owner's.
The three rows that carry a week - Mumbai 22, Mumbai 23 and Dubai 50 - are marked `reverify`,
because a row that shares its identity with another cannot be proven from that identity. The
Hyderabad pair carries no week, so there is nothing to doubt yet.

The census is `data/notes`-adjacent, not shipped: it was run from the city files with the link
normalised to its identity - a place id, a feature id, a search query, or a path with the query
string dropped - so that tracking parameters do not split a group and two pages of one site do
not join one.

## The one real duplicate, and the two that are not

Of the three groups, Hyderabad is the only duplicated venue: "Qutub Shahi Tombs" at row 223 and
"Qutb Shahi Tombs" at row 231, one place link, two spellings. Neither carries a week, so nothing is
marked, and that is the point to remember later: if a future pass fills one of those two rows, the
city will read as a place with hours beside a place with none, and the second one is not a gap. It
is a spelling. It gets resolved by the owner's decision to retire one row, not by a fill.

Mumbai's KidZania pair is a duplicate place under two names and is marked `reverify` on both rows.
Dubai's pair is one source page behind two different museums, which is a shared source rather than
a duplicate, and only Al Shindagha carries a week so only it is marked.

The disambiguation that lets a patch reach one row of a pair is exact name equality, character for
character - no case folding, no normalising, no prefix, no trimming. A patch whose name does not
match exactly falls through to the refusal, which is a safe failure.

