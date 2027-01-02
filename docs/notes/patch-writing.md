# Writing a patch into a city file

## Prove the change row by row, not by the diff

`git diff --stat` on a city file is a poor check. A correct patch can produce a
six-figure diff and a wrong one can produce a small one.

Suppressing 62 menus on 29 December 2026 removed 183,000 lines and added
136,000, because every stored menu is hundreds to thousands of lines in these
indent-1 files. The first reading of that number was "layout churn" and it was
wrong: a load-and-dump round trip of the same file is byte-identical, so
nothing sorts or rebuilds the rows.

The check that settles it: parse `HEAD:data/cities/<city>.json` and the working
copy, then compare row by row. Every row that is not a target must be identical
once serialised with `sort_keys=True`, and every target must differ only in the
fields the patch names. Print a count of problems; it must be zero.

## Keep each file's own layout

City files come in at least four shapes: one line, one compact row per line,
`indent=1`, and `indent=1` with a trailing newline. Detect the shape by
re-serialising the parsed file and comparing it to the raw text before touching
anything, then write back in that same shape. Rewriting in the wrong shape
turns a one-row change into a whole-file diff.

## Keying a patch on a Google Maps link

Read the ftid out of the full link on the row, not out of an excerpt printed
somewhere else. A Maps link carries a pair after `!1s` (the hex id) and `:`
(the second half); half a pair opens an empty place page, and an empty place
page looks exactly like a missing venue. The same link can also carry query
params after the ftid (`?authuser=`, `hl=`, `g_ep=`, `rclk=`) that a printed
copy often drops, so match on the place id or on an exact name with a single
match, and assert that one link is a prefix of the other before writing.

## A patch that matches what is already there

Check a patch's values against the rows before describing it as a write. The
Dubai photo batch of 29 Dec carried `hours_week` on six rows, and every one of
those weeks was already on the row: the file had 465 of 490 rows with a week
before the batch arrived. Applying it changed no data, so the commit that
"landed the hours" is a no-op and its message was wrong until this note.

Two habits follow. Count changed days as you apply - a zero is a real answer,
not a failure - and if it is zero, say the values already matched rather than
reporting a merge. And when a batch bundles fields you were not asked to write,
diff them against the rows first: if they already agree there is nothing to
decide, and if they disagree you have found a real question instead of a
bookkeeping one.

## Count the changed rows before the commit runs

An applier can die before it writes - a city name in the wrong case is enough -
and if the commit line runs anyway it produces a commit whose message describes
work that never happened. That is how d46a99162 went out on 29 Dec, one commit
before the real one (95d6dd70f) did the work.

So: print the number of rows changed, assert it is above zero, and only then
commit. A zero stops the commit and sends you back to the applier. The check
costs one line and it is the difference between a history that records what
happened and one that records what was intended.

## Counting bare search links

Two people counting the same city can disagree without either test being wrong:
one of them is counting at a different commit. The predicate is in
`tools/maps-search-links.json` under `predicate`, and it is: the link contains
`google.com/maps/search`, it carries no non-empty `query_place_id=`, no `!1s0x`
ftid, and it is not a `/maps/place/` page. One row, one count, at the commit the
patch names.

At 7246e64 that gave Mumbai 86 and Jaipur 55, which is what the resolver
reported. The 82 and 54 were the same predicate run after 71 and 53 rows had been
applied. Same test, later commit - and the only way to tell the difference is to
say which commit the number belongs to.


## City boxes, and why a box is not built from the links it polices

Main's ruling, 29 Dec, after the two of us disagreed by a factor of two on the
same file: the boxes come from the resolver's own parse, and the numbers to use
are the ones it published (Kolkata 73, Mumbai 77). A box built by scraping
`!3d`/`!4d` out of the rows' links reads 89 and 147 on the same files, because a
row whose link points at the wrong city puts that city's coordinate inside the
box. The box would then admit exactly the wrong links it exists to catch.

The same ruling settled coordinate-free cities. 1213 city files carry no
coordinate pair at all, so refusing every coordinate-free row would empty most
of the atlas. A row with a coordinate is tested against the box and refused if
it falls outside; a row without one cannot be geography-tested, so the box test
does not apply, the row is admitted on its provenance, and it is marked
`coordinate_free`. It still has to pass the venue tests. Barcelona and Thane are
admitted that way, with coordinates on their rows as the real backlog.

## When the pad and the address disagree, the address wins

The 12 km pad is a cheap proxy for "is this row in this city". A place page's own
address is the fact itself. So a row outside the box whose page names the city is
admitted, with the address string kept on the row (`address_admitted`) so a
future reader sees why without hunting for a patch record; and a row inside the
pad whose address names a different city, district or municipal corporation is
refused regardless of distance.

Worked example, 29 Dec: four Mumbai rows arrived inside a widened pad - Nalasopara
in Vasai-Virar, Virar, Ambernath in Thane district, and one at pin 412106 in Bhor,
Pune district, about 100 km away - and the address test refused all four while
admitting Riverland Dubai, Mount Batur and Besakih Temple, each well outside its
box and each named in its own address. The pad was doing the box's job badly; the
address does it properly.

## A box resting on too few points is not a box

Main's ruling, 29 Dec, from Bhiwadi. Its box was drawn from three coordinate rows
and spanned 30 km, and the seven venues that first passed it sit at 28.42 to
28.50N, 77.08 to 77.12E - Gurgaon and Aerocity, not Bhiwadi. A three-point box
spanning 30 km is the rows talking, not the city.

So a box that rests on fewer than five coordinate rows is not trusted, and such a
city is treated as having no box at all: a row is admitted only on an address that
names the city. This is the coordinate-free principle with a different trigger. A
box built from too few points is not evidence, it is an artefact of the sample,
and it admits a neighbouring city's venues while looking authoritative - exactly
the failure the box exists to prevent.

The consequence is that some cities now resolve to zero where they used to
resolve a handful. That is correct rather than a regression, and the resolver
writes `weak_box_note` into the patch so the file says why without anyone having
to reconstruct this argument.

## Six shapes, not four

City files come in six layouts, and a detector that knows four skips a third of
the corpus without saying so:

    one compact row per line, with or without a trailing newline   (485 files have the newline)
    one compact line, with or without a trailing newline           (Riyadh)
    indent 1, with or without a trailing newline                   (Toronto and Mumbai have no newline; Delhi has one)
    indent 2, with or without a trailing newline

On 29 Dec the has_menu pass silently skipped every city it could not reproduce
and reported ten changed rows instead of 693; the only reason it wrote nothing is
that it counts before it writes. Every applier now refuses on a shape it cannot
reproduce rather than guessing, and `tools/apply_hours.py`,
`tools/apply_venue_menu.py` and `tools/apply_links.py` all know the six.

## A patch keys on a stable identifier, never on a row index

Row indices move. On 29 December, Ivorry was row 386 and became 380, Elito was 305
and became 299, Cafe De Flora was 277 and became 271 - and today's 271 is Anardana.
A patch that addresses a row by position therefore writes one venue's menu onto
another venue's row, and it does so silently, because the write succeeds. That is
what the previous lane's four veg passes would have done on every single row; they
were deleted rather than applied, and what they did is in the git history of
27 and 29 December for anyone who wants to know.

Key on the row's link, or on its exact name when the patch carries no link, and
assert one and only one match before writing. Every patch that has gone in clean
since 29 December keyed on the link. The one that addressed rows by position is the
one that would have been wrong on every row.

## Two marks on one dish is not a veg dish

A deck that prints a legend in words (Openhouse Cafe, 30 December: a green leaf in
a circle = Veg, a red mark = Non-Veg) prints some dishes twice over: a veg mark and
a non-veg mark against the same line, because the kitchen offers the dish both
ways. Eight rows on that deck do it - Asian Soups, the Schnitzel Caesar Salad, Old
School Honey Chilli, the Loaded Hummus Platter, Bianco Parmesan, Paneer/Chicken
Kadhai Wala, Paneer 65 / Chicken 65 Biryani, Thai Curry with Steamed Rice.

Those go in as `veg: unknown` with `veg_source: printed` and a basis saying both
marks are printed. Neither mark is the answer, and picking the green one because it
is first is the same mistake as guessing. `unknown` here does not mean unread: the
basis names what the page printed.

## A blank column is not a zero

The same deck prints six rows with one column empty: Penfolds 389 with no glass
price, five premium whiskies with a blank 25-shots column. The row carries the
price that is printed and nothing is invented for the blank - no zero, no copy of
the neighbouring column, no estimate. The read record's notes name each blank row
and which column was empty, so the absence is on the record rather than left to be
read as an oversight. Same rule as MRP in the other direction: a page that prints
no number has not printed a number.

## Diff a correction as a multiset, never by name

A deck prints the same dish name more than once - the same mojito in the body list
and again on a happy-price page, the same paneer tikka at two prices. So a dict keyed
on the dish name keeps whichever occurrence it saw last, and comparing a correction
patch against the applied menu that way reports differences that are not there.

On 30 December the Open Tap correction was checked by name first and reported six
changed rows; compared as a multiset of dish, price and section it was two, which is
what the lane said it was. The four extra were duplicate names whose second
occurrence had been read as a change.

The comparison that works: build a Counter of (printed name, price, section) for both
sides. Rows only in one side are additions or removals; equal counts mean nothing
moved. Then compare the fields that matter on the rows that match - veg, price_flag,
note - and report those separately. A name-keyed diff is fine for a first look and
wrong for a count.

## A note survives a reissue unless the patch replaces it

The same rule as merge_item: a fact on a row survives unless something explicitly
replaces it. Notes are carried across a rebuild keyed on dish, price and section -
not on the name, for the duplicate-name reason above - and the patch's own note wins
where it states one.

A stored note that matches no single row in the patch is a refusal, not a drop: the
row is gone or its price moved, and either way the judgement call recorded in that
note needs a person to say what happened to it. The apply log prints how many notes
were carried and how many the patch replaced, so the count is on the record rather
than assumed.

## A row the lane read and did not ship

Filled and not-filled were the only two outcomes anyone counted, and not-filled was never
broken down. That made two very different rows identical on the file: a row read and
deliberately held back, and a row never read at all. One deserves a re-read first; the other is
simply next in the queue.

A patch marks a hold with `hold` (the kind) and `why` (what was seen). The kinds are
`needs_human_read`, `incomplete_label_set`, `empty_table`, `duplicate_name`, `already_done` and
`reverify`.

`reverify` is the one kind that may sit beside a week, and the only one. It says the week the row
already ships could not be confirmed on a re-read and asserts nothing about the value: the note
reads `reverify: <why>` rather than `held (<kind>): <why>`. Every other kind is refused on a row
that carries a week, whether the week comes from the patch or is already on the row, because a
week beside a hold is worse than either alone - the row looks verified and is not. `reverify` on a
row with no week is refused too: there is nothing to doubt.

A patch may not reach one row twice, and may not choose between two. Two patch rows that resolve to
the same row are refused and both are named: the second write lands where the first did and the run
still counts two changes, so its success number cannot be wrong. One patch row that matches more
than one row is refused too, unless its name singles out exactly one of them - a link that names two
rows is a question, not a key, and a name settles it only when it settles it.
`apply_hours.py` writes `hours_hold` and a `held (<kind>): <why>` note onto the row, counts it as
a row the run wrote, and touches the file so a batch of nothing but holds still saves.

The contract is strict on purpose. A hold without a `why` is refused, a kind outside the six is
refused, and a row that carries both a hold and a `hours_week` is refused: a held row ships no
week, and a patch that says both cannot be read. When a later patch fills a held row, the
applier clears `hours_hold` and the `held (...)` note, so a filled row never carries a stale
hold.

A hold and a named-empty are different answers and the difference is not stylistic. A hold means we
could not find out; a named-empty means we found out there is nothing. A beach publishes no hours
because it has none to publish - nothing to open, nothing to close - so once the page has actually
been read and shows no hours table, the honest state is a named-empty saying so, not a hold. A hold
on such a row is outstanding work that will never resolve, and a city that reports twenty holds when
it has twenty finished rows reads worse than it is.

So the rule is: read the page, and if the page is read and has no hours, that is named-empty; hold
only what the read could not settle - a control not clicked, a label set that does not cover the
week, two panels that disagree.

A named-empty clears any hold on the row. A hold says we could not find out; a named-empty says we
found out there is nothing. They are the same row at two moments and the later one is the answer, so
a row carrying both contradicts itself. The named-empty writes its reason, drops `hours_hold` and
replaces the held note, and a row that already carries a note of its own keeps it.

A no_table entry is a plain string - "<name> - <reason>" - or an object carrying `name`, `reason` and
optionally `place_id` or `link`. A name is not an identity: Goa holds two rows called "Colva Beach",
so a line naming that row addressed neither until the entry could carry an id. When an object
carries a place id the applier addresses that row exactly, matching either the id in its link or the
`resolved_place_id` on the row; a link does the same by exact link. A plain string behaves as it
always did and can only address a name that is unique in the city, and the applier says which name
matched how many rows and leaves them alone when it cannot.

The count to report is therefore three numbers, not a rate: filled, named-empty (read, page has
no hours table) and held (read, deliberately not shipped). A row with neither a week nor a note
is unambiguously never read.

## Checking a write: grep for the writer's variable, not the loop's

A check for whether a key is written must name the variable the writer assigns, which is usually not
the variable the loop iterates. The applier walks the patch as `r` and hands each row to a helper
that calls it `row`, so a search for `r['hours']` over the whole file returns nothing while the write
sits four lines into `write_hours_string` as `row['hours']`. That search was read as "nothing writes
this field" on 2 January, and the field did have a writer; the real defect was somewhere else - a
patch shape that reached a branch with no call at all.

Two habits follow. Grep for the bare key, `'hours'`, then read the lines it finds rather than
trusting a count. And when a run reports success, do not ask the applier or the patch how many rows
it wrote: read the file before and after and compare leaves. On 2 January a dry run reported 99 of
99 applied while the file gained no key, and only the before-and-after comparison showed zero
changed leaves.

## A count that disagrees with the applier: assume the applier

Twice on 2 January a check reported a verdict from a key the code was not writing. `r['hours']` found
nothing where the writer assigned `row['hours']`, and a count of `named_empty_class` found zero
named-empty rows where the applier had just written fourteen under `hours_empty_class`. In both cases
the applier was right and the check was reading its own guess at the field name.

So: read the key the writer writes - open the applier and copy the string - and when a count disagrees
with the applier's own line, assume the applier first and go looking for what the check got wrong. A
check that cannot see the field reports zero with the same confidence as a real zero, and a wrong zero
in a summary is worse than no number at all.

## Merging two rows for one venue: drop the duplicate before moving its link

A merge moves the loser's own-site link onto the survivor. Do it before the drop and the drop applier
refuses, correctly: two rows now carry that link and it will not guess which one to remove. The order
is drop first, then move the link, and the same holds for any applier that addresses a row by its link
or place id - the identifier has to be unique at the moment the applier looks, not after.

The survivor's shape, once merged: `link` is the venue's own page and `place_link` is the Maps place,
which is what the page already does everywhere else - the Maps button reads the place link and the site
button reads the link, so both stay one click away and neither URL is lost.

## An allowlist entry spells the id the row's link spells

The same place has two spellings, a `ChIJ…` token and an `0x…:0x…` pair, and the id check normalises
both, so an entry in either form passes. Write the one the row's own link carries anyway: it costs
nothing, and it means the gate rests on the row rather than on the normaliser being right.
docs/notes/hours-ledger.md has the longer entry, including which copy of the applier is authoritative.
