# The closure flag is a verdict, not a reading

31 December 2026, after Trapeze. `closed: true` is the boolean the app reads: a closed row leaves the
browse list, stays out of the places-to-go counts, and renders "Closed permanently" on its page if
someone reaches it by link or by search.

## The rule

Nothing from a Google page is promoted to `closed: true` on its own any more. The page produces
evidence - the phrase it printed, in the row's own note - and the reopening watch produces the verdict,
because the watch is the lane that looks at more than one source.

Setting the flag needs a second source named in `confirmed_by`. Clearing it needs the source that
contradicted the claim named in `reversed_by`. Both directions need a `why`. A phrase saying
temporarily closed never sets the flag at all.

The reason is asymmetric harm. A false permanently-closed removes a good venue from the app for good. A
temporary closure already tells someone not to go tonight. Both harms are real and only one of them is
undoable.

## Who writes it

`tools/apply_closed_flag.py`, and only that. `tools/apply_hours.py` refuses any patch that carries the
flag, names the row, and says where the flag belongs - the hours lane stopped being able to write a
closure verdict at all, because the lane that reads one page is not the lane that can settle it.

## Trapeze, the case that set the rule

Google's place page said permanently closed. The venue's own District page said "Temporarily closed"
and still showed five photos and a live booking page. A venue that is bookable is not gone, so the flag
came off and the row is held as `needs_human_read` with both claims in its note - not closed, not
named-empty, and not deleted.

Scary House stays `closed: true`: its page printed the claim twice and nothing contradicted it.

One row carries the flag.

## How many cities there are

1,579 is the live indexed figure - what `data/cities/index.json` carries and what the app builds from.
The counts of 1,593 and 1,599 are file counts, not city counts, and `docs/notes/city-file-count.md`
settles the three-way disagreement; it is not repeated here.

## Rows a read routed to the watch, with no claim on the page

Not every closure read prints the words. A page whose weekday table is Closed on every day is neither a
week to publish nor a named-empty: a tower or a church shut for the season looks exactly like this, and so
does a venue that has gone. The row keeps the week it has - removing it would be a verdict, and the verdict
is the watch's - and the read is recorded here so the watch picks it up on its own cadence.

| city | row | name | what the page showed | seen |
| --- | --- | --- | --- | --- |
| palermo | 107 | Torre di San Nicolò | Closed on all seven days, no hours printed at all | 2027-01-02 |
