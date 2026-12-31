# When the holiday rule stops being an exception handler

31 December 2026. The hours lane holds a row rather than shipping a week when the page carries a
holiday override, because the regular week cannot be separated from the holiday one. That rule was
written against Indian cities, where an override is rare enough to be a finding.

Poznan, read the day before New Year, is the other regime:

- Block 25 read 76 rows: 48 fills, 3 named empty, 25 holds. Every hold was an override - THU and FRI
  being New Year's Eve and New Year's Day, WED Epiphany for some.
- Block 26 read 24 rows: 9 fills, 15 holds, and one fill to 1.7 holds.

So the ratio inverts across two blocks of the same city on the same day. The rule has not changed; what
changed is that on a European city on 31 December the override is the majority of pages rather than the
exception. That is the difference between a rule that catches exceptions and a rule that defines the
day's work, and it is why the city stops at 99 of 215 rows read rather than spending the day producing
holds: reading the remaining 115 candidates would produce the same ratio, the same rows read twice, and
no new weeks.

The holds are owed, not dropped: they go on the 2 January supplement with the day and both values
named, so the re-read is a comparison rather than a fresh read. The deferred candidates are not on that
list - they were never read, so they belong to the next working day's queue.

The general lesson for this programme: a rule's cost is a property of the day it runs on, not only of
the rule. Before reading a block on a holiday, ask what fraction of the block the rule is likely to
hold, and read that block against the answer.
