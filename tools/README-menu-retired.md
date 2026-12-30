# Retired menu rows: the file, and what it has to say

When a menu is rebuilt, rows on the stored menu may not survive: they belong to another
venue, they were read badly, or the venue simply no longer prints them. Deleting them
leaves a hole nobody can explain later. So every retirement writes a file beside the city
row, and the file is what makes the change a correction rather than a loss.

    tools/menu-retired-<city>-<row>-<slug>.json

The shape, which two independent retirements have now arrived in without being told it:

    city, row, venue, venue_key, patch, replaced_on
    counts      {stored_rows, matched, corrected, retired, unmatched}
    provenance  the finding: whose list this was, and how that was established
    venue_note  one sentence on the row itself, when the retirement is not a collision
    retired[]   old_item, old_price, old_veg, disposition, reason - per row, never a header
    kept[]      the stored rows that survived, and under what name
    release     what a later reader should do with this file

Rules that matter more than the shape:

A retirement that is not a collision must say so in `venue_note`, and the same sentence
goes on the venue row with `--venue-note`. "49 rows retired" reads as a collision to
everyone who did not do the work; an earlier card the venue no longer prints is a
different event from another venue's menu filed against this one, and the row should say
which it was.

Every retired row carries its own reason. A single header explaining 49 rows is a summary,
not a record: the next person to look at one line needs to know what happened to that line.

Nothing is deleted from the record. A retired row is a row we can point at and say what it
was and why it went. If the venue prints it again, a fresh read supersedes this file rather
than restoring these rows, because a menu is what the venue prints now.
