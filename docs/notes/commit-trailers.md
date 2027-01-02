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

## The format the check actually accepts

31 December, after two commits were written with a trailer the check rejects and one of them was pushed.

    venues: kolkata/290 Trapeze
    venues: scottsdale/15 Taliesin West kept

The entry is `city/<row> <Name>`. The check parses `^([\w-]+)/(\S+)\s+(.+)$`, so it wants a token
between the slash and the name - the row's number, by convention - and reads everything after the
first space as the venue name. `venues: kolkata/Trapeze` has no space and is refused as "not
city/row Name". `venues: hyderabad/District Gravity | The Adventure Park` parses with the venue as
`Gravity | The Adventure Park`, which names no row, and is refused as a name that changed nothing.
That second shape is the one this repo has been writing, because the hook had never run: the first
check over history found it in a commit that was already pushed.

Three markers, all read by the check and all needed when the message mentions a row the commit does
not change:

- `kept` - a row the commit looked at and deliberately left alone. Without it, check 3 fails any
  message that explains why a row stays as it is. Scottsdale's two unread rows and Poznan's refused
  row both needed this.
- `retired` - a row that is gone from the file.
- `city/* created` - only when the city file did not exist at the parent commit.

Generate the list from the diff, never from memory: every row that differs between the parent and the
commit must be named, and the trailer is the record a later pass reads instead of re-deriving the diff.

## The one commit that stays wrong

565b4d655 (Poznan block 25) is pushed with seventy-five entries in the shape `venues: poznan/Name` -
every name correct and complete, no city-and-row prefix. It fails the check and it stays that way:
rewriting published history to fix a format is a worse trade than one commit with the right names and
the wrong shape. It is recorded here so that a later reader running the check over a range containing
it, and seeing a failure, knows it is this and not a new one.

**5267ff484 misdescribes one frame and is left that way.** Its message says Hetjens-Museum shipped
the display-table frame the lane had rejected, and that a re-cut was queued. The diff is right; the
message is not. The zip carried the entrance frame with HETJENS MUSEUM over the door - I read it at
full size after the push and the lettering is legible over the doorway, with the Willkommen banner
beside it - and no re-cut was ever needed. The lane's own review sheet was stale and the message
repeated it. Rewriting a pushed commit to correct its prose is worse than a wrong paragraph with a
note beside it, which is this paragraph.

## The trailer comes off the diff, never off the applier's count

2 January 2027, the Chandigarh dining pass. apply_hours reported "applied 28" and the diff held 18 changed
rows, because ten of the twenty-eight were already carrying those weeks from earlier commits in the same
run. A trailer built from the applied count names rows the commit does not touch, which fails check 1; a
trailer built from memory misses renames, which is how a row renamed by the applier's name fix slipped
past. Build the list by diffing the city file against the parent commit, keyed on name AND link, and read
the result for names that appear in one version and not the other - a name-keyed diff alone cannot see a
row that changed its name.
