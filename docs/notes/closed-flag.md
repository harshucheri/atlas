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

`data/cities/` holds 1,598 JSON files, and counting files is not counting cities: fourteen are empty
stubs (agadez, banfora, benguela, dolisie, francistown, ganvie, ghadames, hargeisa, juba, manzini,
massawa, moundou, port-elizabeth, toamasina) and five are not city files at all (geo, search, suggest,
url-only, url-only-sources). 1,579 + 14 + 5 = 1,598. So 1,593 is the count including stubs, and 1,579 is
the number to quote.
