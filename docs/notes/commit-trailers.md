# Every commit names the venues it touches

A commit message is the only record of why a change happened. When it claims work its
diff does not contain, every later pass reads the tree wrong and leaves no trace: on
30 December a commit's message said a venue's 199 rows had been retired and rebuilt,
its diff never touched the row, and a wrong price stayed live for twelve hours because
everyone who read the message believed the venue was fixed.

So a commit that touches a city file names what it touched, one venue per line:

    venues: delhi/272 Tamra
    venues: delhi/273 Shang Palace

A commit that touches no venue row says so:

    venues: none

`tools/venues_trailer_check.py` holds the list to the diff: every named venue must have
a row that changed, every changed row must be named, and a venue the message mentions
that the trailer omits is a failure. The third check is the one that catches the
30 December case.

The check runs before a push over the commits being pushed (the pre-push hook), and by
hand over the last twenty:

    python3 tools/venues_trailer_check.py

## Two markers, and one commit that carries a malformed trailer

A close-out does two things the plain form cannot express: it retires a row, and it names
rows it looked at and deliberately left alone. Both have a marker, and both are checked
against the diff rather than taken from the message:

    venues: amman/7 Sun Tours retired      the row must be absent from the commit's file
    venues: amman/24 Alwakeel Travel kept  the row is exempt from the changed-row test

`retired` fails if the row is still there, and `kept` only exempts a row from having
changed - it does not exempt a row the trailer never names. Neither marker is a way to
name a row the commit did not look at.

**8ccac3c1d carries a malformed trailer and is left that way.** Its retirement lines were
written as `venues: amman/Sun Tours retired`, putting the venue name where the row index
belongs, so the check read "Tours retired" as a name and failed the commit. The diff is
correct and the retirements landed; the message is wrong. It is not rewritten because
rewriting a pushed commit to make a check green is worse than a red check with a note. The
check was asleep for nothing - it caught the commit, the commit was pushed anyway, and this
paragraph is the record of that.

## The hook has to be installed, and it has to block

On 31 December the trailer check reported a failure and the push went out anyway: this clone's
`core.hooksPath` was `/dev/null`, so `.git/hooks/pre-push` existed and never ran. The commit that got
through names 24 of the 47 rows it changed. A check that reports and does not block is a report, and
a report nobody reads is nothing.

Two things came out of it. The hook's source of truth is now `tools/hooks/pre-push`, installed with
`sh tools/install-hooks.sh`, because a hook that lives only inside `.git/` is a hook one clone can
lose silently. And the hook checks the range being pushed - `remote_sha..local_sha`, read from the
stdin git hands it - rather than the last twenty commits, because a check that fails on history
predating the convention blocks every future push and then gets switched off.

A wrong trailer on a pushed commit cannot be amended without rewriting shared history, so the only
free fix is the one that happens before the push.
