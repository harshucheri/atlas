# A count in a commit message is read from the file, never typed

31 December, 8a523f68c: the message said "16 named-empty (8 no_week_published, 8 open_access_land),
holds 66". The file said 11 and 5, and 58 holds. The numbers had been typed from the previous block's
split plus the one row and seven rows the two patches were expected to land. The data was right, the
diff was right, and the sentence describing them was wrong - and the message is the only record a
later reader has of why the change happened.

So the counts come from the same read that produces the report, taken after the write and before the
commit:

    $ python3 tools/city_stats.py bengaluru
    bengaluru: 857 rows, 768 weeks, 58 holds (empty_table 8, identity 29, incomplete_label_set 2,
    needs_human_read 19), 16 named-empty (no_week_published 5, open_access_land 11), 1 closed

In a commit body:

    Bengaluru block 36: ...

    $(python3 tools/city_stats.py bengaluru)

`--json` gives the same read for a projection. The tool reads `data/cities/<city>.json` and nothing
else, so it cannot inherit a patch's expectation. It reports rows, weeks, holds by kind, named-empty
by class, closed and framed, which is the set every batch report quotes.

The rule this replaces is a good intention - "compute, then interpolate" - and a good intention is
what failed here. A command substitution cannot be typed wrong.
