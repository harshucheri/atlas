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
