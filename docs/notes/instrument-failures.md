# When the instrument answers instead of the data

Every one of these reported success, or a number, while measuring something other than what
it claimed. None of them was a data defect. They are collected here because they share one
signature: the check ran, the output looked plausible, and the thing being checked was not
what the check was looking at.

## A rendered string standing in for the fact
Hours compared as formatted text rather than as times: "5 to 10 PM" and "17:00-22:00" read as
a conflict when they are the same week. Fifteen of Lahore's seventeen flagged rows were this.
`tools/hours_norm.py` exists because of it.

## A filter on a derived field inheriting the derivation's blind spots
The Maps-only harvester filtered on the Maps URL it derived from a place id, so a row linking
to Maps without a query_place_id produced an empty derived URL and was invisible. Bengaluru
read "candidates left 0 of 624" with 50 rows sitting unread. A pool that reads zero is a claim
about the filter before it is a claim about the data.

## A shape standing in for an identity
Rows were counted as unanchored because their link was a `/maps/search/` URL, when 635 of
those URLs carried a `query_place_id` and were anchored. The unanchored population was 88,
not 723. The test is whether the link carries a place id, not whether it looks like a place
URL.

## A fetch that succeeded and a lookup that missed
The photo-version map was fetched with a 200 and every photo URL still went out without a
version, because the map was keyed by file name and the lookup used the full path. The page
looked correct.

## A count of the wrong population under the right name
The city index's `rows` counted rows that were not closed, because a packed record gains an
eighth field when a row is closed. Bengaluru read 861 against 862 in the file, and the name
said rows. `rows` now counts every row, with `open` and `closed` beside it.

## A run that said "written" and wrote nothing
A new counter was missing from the condition that saves the file, so the applier reported
success and left the row untouched. The row is the only evidence.

## The rule that comes out of all of them
Read the file after the write, not the output of the write. Print the denominator beside the
number. When a check says everything is missing, suspect the check first: all-absent is
almost never a data fact.
