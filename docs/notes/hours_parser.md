# Opening-hours parser notes

Source: Google Maps place pages, the per-day hours table (aria-label rows, falling back to the
table text). Only the table is read; never the live status line ("Open . Closes 7 PM"), which is
a fact about the second it was read.

## Rule 1 - a day's ranges are parsed together (ordering)
An ambiguous start with no AM/PM must be chosen so it sits after the previous range's end.
Reason: a single range can be read in isolation; a second cannot, because it inherits a position
in the day. "5:30 to 10 PM" is 05:30 standing alone and 17:30 when it follows an 11:00-14:30
lunch service.

## Rule 2 - a bare start inherits its end's meridiem
"1 to 10:30 PM" is 13:00, not 01:00. Google shares the meridiem when it is the same at both ends,
and writes AM on the start whenever the two differ ("11 AM to 2:30 PM"). So a bare start takes the
end's AM/PM, flipped 12 hours only when inheriting would put it after the end: "11 to 2 AM" is
23:00, "11 to 2:30 PM" is 11:00.
Why the rule is right and not a convenient guess: Google's own panel prints "12:30-9:30 PM" with
no meridiem on the start. The page means 12:30 PM; a bare start inherits its end's meridiem
because that is what the source means, not because it is a shortcut. Confirmed on the Batbox
Indoor Cricket Nets panel on 2026-12-29, where the screenshot reads "Sunday 12:30-9:30 PM" while
the stored row said 00:30 - stale data from before this rule, not a live parser defect. Keep the
rule; do not "simplify" it back to a bare 12-hour read.

Reason this matters: testing both readings and taking the first that does not run backwards
quietly prefers the morning one. That put 103 of 176 Valencia rows and 51 of 186 Athens rows in
the wrong half of the day. Found by reading one Edinburgh row ("1 to 10:30 PM") by hand.

## Rule 3 - split the day on every comma; keep only segments that read as a range
A trailing annotation is its own segment and is dropped: "1 to 6 PM, Holiday hours" is
13:00-18:00, not nothing. "Closed, Holiday hours" is closed.
Reason: splitting only before a digit left the annotation glued to the range, the range match
failed, and the day came back empty. 281 days across the harvest were losing their hours this
way on rows that otherwise looked filled.

## Rule 4 - a bare twelve keeps its minutes
"12:30 to 1:30 PM" is 12:30-13:30. A special case for a bare twelve rebuilt the start as "12" plus
the end's meridiem and dropped ":30". The general rule (Rule 2) handles twelve correctly on its
own: "12 to 10 PM" is 12:00-22:00, "12 to 2 AM" is 00:00-02:00.

## Asserts before any patch is written
- every row carries at least one real range (a dict of seven empty lists is not a table);
- every day's ranges are ordered and non-overlapping, an overnight close (end < start) allowed;
- an all-empty table is never hours and never "closed" - closed only when the page says
  Permanently closed or Temporarily closed;
- never write the live status line; never write a placeholder; an empty field stays empty.

## The gate
Twenty rows per city - split days, bare starts, post-midnight closes, 24-hour days, closed days -
read by hand against the stored raw day text before the city ships. If any one disagrees, the
city does not ship. The samples and their expected parses are in hours_regression.json; run
hours_regression_check.py before and after any parser change.

## Auditing a city that is already live
Key rows on name plus link, or on name where the link is a Google search link
(`/maps/search/?api=1&query=...`). Keying on link alone turns a link difference into a missing
row: fifteen Delhi rows looked absent from the live file only because the harvest carried a
name-search link while live carried a place link for the same venue.

## The landmark class - leave it empty
Red Fort, Qutb Minar and Humayun's Tomb (and the class they stand for) return a live status line
- "Open 24 hours", "Closed - Opens 9 AM" - and no week table. That is not hours. Writing a week
from a status line is the same guess as writing 05:30 for 17:30. These rows stay empty until
official monument timings are sourced from somewhere other than Google.

## A whole day is written 00:00-24:00
One form across the atlas, chosen because 00:00-24:00 reads as a whole day to a person while
00:00-23:59 reads as a day that closes one minute early. The live rows are being normalised to
the same form; the parser emits it.

## Conclusion of the live audit (2026-12-29)
The four parser defects did not reach the cities built before this pass. 101 Google-sourced rows
sampled across nine cities, 13 differing, none showing a twelve-hour shift, a dropped day or a
rounded minute; every difference traced to a schedule that has moved since the row was built.

Two facts about the data, neither of them the parser's:
- staleness: roughly one row in eight carries hours its page no longer shows.
- wrong venue: about one in twenty rows in any sampling route that matches on name alone, which
  is why the venue check requires one leading name token in the landed page title.
- source: a city built from District or Zomato (Bengaluru: 398 District, 106 Zomato) disagrees
  with a Google page by construction. Split by source before counting anything.

## What a refresh would cost, and why none runs
Measured during the 2026-12-29 audit, so the next person does not have to derive it again:
a full refresh of every live hours row costs about 24 hours of browser time; a quarter of the
corpus costs about six. That price is the reason there is no standing refresh cycle. Work is
spent where a row is being read anyway, or where a sampled error names it, not on a sweep.

## The Riyadh goldset: a cross-implementation check

`tests/hours_riyadh_goldset.jsonl` holds 131 hand-read Riyadh rows with the raw
per-day page text and the parsed week side by side, captured on 29 December 2026
during the Riyadh pass. It is a cross-implementation check rather than a second
copy of the same logic: the lane that built it ran the existing `tools/hours_parse.py`
against these rows and got 131 agreements and 0 disagreements, and its own patch
builder imports nothing from `hours_parse.py`, so the two implementations are
independent. That is the evidence the parser here can be trusted at scale, and it
is the benchmark the hours programme is measured against. `raw` is the per-day cell
text exactly as captured, never tidied; compare a parser's output against `week`,
and use `unknown_days` and `hours_note` to see what was refused and why.

## A holiday override is not the regular week

Between about 24 December and 2 January, a large share of these pages print a
holiday override in place of the regular week: a cell that says "1 January,
closed" or "New Year's Eve, 18:00-01:00" where a weekday schedule belongs. A
parser that reads the cells and writes them puts one day's schedule into every
weekday column, which is worse than writing nothing, because it looks like a
week.

The rule: a cell marked as a holiday override is not the regular week. The row is
deferred, not written and not guessed, and the count of deferred rows goes on the
city's record so the January top-up has somewhere to start.

Measured on Frankfurt, 30 December 2026: of 217 rows, 99 carried a clean week and
were written; 77 carried at least one New Year holiday override and were deferred;
41 published no hours table at all (the same class as Granada's 37 and Vilnius's
37). That is 44 per cent of a city lost to the override rule in one night, which
is the number that makes the rule worth having: without it, 77 rows would have
carried a 1 January schedule in a Tuesday column.

The deferral lives in `tools/hours-owed-jan2.json`, which carries the per-city
count and, where it is known, the split between holiday-override rows and rows
with no table. Run the supplement on 2 January, not before: until then the
override is still on the page.

## "Open 24 hours" on a venue that cannot be (30 December)

Where a listing says "open 24 hours" for a venue that could not plausibly be continuously
open - an office, a travel agency, a shop - treat it as the listing's default rather than
as something the business prints, and find a second source before writing it. A mosque or a
park can be open around the clock; a travel agency cannot.

The Amman batch had one: a travel office whose listing said 24 hours, whose own site printed
no hours at all, and whose hours on a mirror of Google's data were 9 to 21. It was cut from
the batch rather than written, and the batch was reissued as a byte-identical subset.

## A midnight open on an office is the same rule (30 December)

The rule is about plausibility, not about the phrase "24 hours". A travel agency in Amman
prints Friday as 12 AM to 10 PM: a midnight open on an office reads as a listing artifact the
same way a 24-hour claim does, and the same test settles it - could this venue be open at
midnight on purpose? A shop can, on a late-night street; an office that opens at 9 on every
other day cannot.

It ships as printed, because it is what the listing says, and the row says what it is: the
note on the row states that the Friday midnight open reads as a listing artifact. A printed
oddity that is recorded stays a fact with its caveat; one that is silently "corrected" leaves
nothing for the next pass to check.

## A narrow window is not a mistake, and an internally odd week is not one either (30 December)

Two Amman rows test the same rule from the other side: a printed week that looks wrong to a
reader but is what the venue publishes.

A burger place prints 8 to 11 AM every day - a three-hour day. A pass that widened it to
something that looks like a restaurant's hours would be inventing. It ships as printed.

King Abdullah I Mosque prints 3:20 AM to 10:30 PM on six days and open 24 hours on Friday.
That is internally odd, and it is what the listing says, so it ships as printed with the note
on the row. The prayer-anchored pair repeated seven times is the same fact in a plainer form.

The rule underneath all of these: ship what the venue publishes, put the oddity in the row's
note, and never "correct" a printed time to a more plausible one. A later pass can then see
the oddity and check it; a silent correction leaves nothing to check.

## A name the title test cannot handle is not a name that failed it (30 December)

One Amman row, GG Amman, has a two-letter venue name: every token in it is generic, so the
page-title test drops the whole name and has nothing left to compare. The test did not fail;
it could not run.

That row ships because the corroboration is what decides: the title matches the row name
exactly and the address matches. The row's note says which test was bypassed and why, so the
next pass does not read the note as a weak match.

The distinction to keep: a name the test cannot handle needs corroboration from another
field; a name the test handled and rejected needs a second source or a blank.

## A patch overwrites only when it says so (30 December)

The applier used to write a patch's week over whatever the row already held, add_only or not. The
only thing standing between a fill patch and someone's real hours was the gate - a person reading
it - which works while one person reads every patch and stops the moment a patch arrives from a
lane that did not read the thread. A backfill aimed at empty rows would quietly rewrite every
filled row it touched.

Now: a row that already carries `hours_week` keeps it unless the patch declares `overwrite: true`
or names `mode` as correct, overwrite or fix. A fill patch that lands on filled rows is refused
outright with that reason. A `mode: note` patch still lands its note and leaves the week alone.

The three corrections of 30 December - BTM Park, Life Park and the Big Barrel note - were applied
before this rule existed. Under it, BTM Park and Life Park would have been rejected until they said
overwrite, which is the right outcome: they were corrections and they should have declared it.

`applies_to` is accepted as either the city name or the file path, and normalised to the name with
a printed line. The canonical form is the city name; the path is tolerated because the lane writes
it consistently and a hand fix per batch is a tax that teaches nobody anything.

## An unchanged stamp is not a failed build (30 December)

Two builds in a row produced the same `page_stamp` and the same `inputs` hash while both city files
had changed. The pages picked both changes up anyway.

The reason is where each surface reads from: a place page fetches `data/cities/<city>.json` at run
time, so an hours edit reaches it as soon as the city file deploys. `data/cities/idx/places/<city>.json`
is the search index - it carries name, kind and rating, not hours - so an hours-only change leaves
it untouched, and `build_index.py` can legitimately rewrite nothing but the stamp's own timestamp.

The check that settles it is the live page, not the diff. An unchanged idx is expected for an
hours-only change; rebuilding to "fix" it wastes an hour and risks a stamp nobody needed.

## A caveat is not an override

The holiday rule has one test, and it is about the value rather than the words on the page: a day is
overridden when its value differs from the regular week. A page that prints "hours might differ" on a
day whose times are unchanged has attached a caveat to a value it did not change, and that row ships
its week. Honolulu's last four rows are the case that named this - Pearl Harbor, Waikiki Beach, Ala
Moana and the Kahanamoku statue all repeat their ordinary hours on New Year's Eve and New Year's Day
with the caveat beside them, and holding them would have been the rule applied to the word rather than
to the thing.

The parser records `holiday_days` per weekday label and `holiday_override` per row, and the builder
refuses a week that carries an override, converting it to a hold with the days named. The override flag
is set by the value changing, not by the annotation being present, which is what makes the distinction
hold at Easter and Diwali as well as at New Year.

## An annotated day ships only when its value is also an unannotated day's (2 January 2027)

The holiday rule as written on 30 December ("a cell marked as a holiday override is not the regular
week") was applied on 2 January to pages that still carried the 1 January annotation on the Friday
slot, a day after the holiday. The word on the page cannot settle it: Google was still printing
"(New Year's Day)" beside a Friday cell on 2 January, and the 31 December record for those same rows
says the whole week had been held for holiday-only times.

The standing rule, main's ruling of 2 January 2027, is a test of the value rather than of the label:

- An annotated day whose times are ALSO printed by an unannotated day of the same week ships as
  printed. Whatever the label says, that value cannot be a holiday-only schedule, because the venue
  prints it on an ordinary day. This is the Honolulu case made mechanical: Baraka Shawarma Atlanta's
  Friday equals its six other days, The Big Ketch's Friday equals its Saturday, and both shipped.
- An annotated day whose times appear nowhere else in the week is held as holiday_override_window,
  with the day, the value and the reason in the hold note. The regular week for that day is not on the
  page, so there is nothing to write. H&W Steakhouse (Friday 17:00-23:00 against Mon-Thu
  11:30-14:00/17:00-22:00) and Wagyu House (Friday 17:00-01:00 against Mon-Thu 17:00-00:00) are the
  first two.
- An annotated day that prints closed is held the same way. An annotated closure is an unknown day,
  not a closed one (the Palermo rule), and three Atlanta rows - Lazy Betty, The Municipal Market, The
  Oddities Museum - were still printing the 1 January closure on 2 January.

Why the value test and not the word test: a caveat printed beside an unchanged value is not an
override (Honolulu, 30 December), and a holiday label printed beside a changed one is. Only the value
tells the two apart, and the week itself is the only reference available when the page shows one panel.
A held row costs one re-read tomorrow; a wrong Friday sits on a live page until a reader notices.

## Identical panels are one panel (2 January 2027)

A page can print the same seven cells more than once - a duplicated section, or one node read by a
selector that matched twice. Counting those as separate panels turned a settled week into a
needs_human_read hold: Frankfurt's Gruneberg park printed its week four times and NORDSEE five, and
both were held on a rule meant for pages that print two different weeks.

`decide()` now compares the panels' parsed seven-day values and collapses exact duplicates. But it
collapses ONLY when every panel on the page is identical, because that is the only case where the
answer is the same whichever panel is chosen. If two or more DIFFERENT weeks are printed the count
rule stands untouched - the three-block-24h regression case is exactly that page: three identical
"Open 24 hours" panels beside one panel of real service times (9:45-10 AM, 7-7:30 PM twice a day).
Collapsing those to two would accept "open 24 hours" for a place that opens for half an hour twice a
day, which is the defect the three-panel rule exists to prevent.

Measured on Frankfurt's twelve multi-panel holds: three resolve (Gruneberg park 4 panels to 1 unique,
NORDSEE 5 to 1, Heroes Premium Burgers 3 to 1) and nine stay held, because their panels print
genuinely different weeks - Tandoori Mahal 4 unique, Mera Masala 4, LEUCHTENDROTER 3, eatDOORI 3,
VAIVAI 3, Kiwis 5, Wirtshaus am Huhnermarkt 5, Zu den 12 Aposteln 3, Le Petit Cafe 5. So the dedupe is
worth having and is not the general fix: a page printing several real weeks still needs a person.
