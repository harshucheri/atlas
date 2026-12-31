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
Rows were counted as unanchored because their link was not a `/maps/place/` URL, and anchored
because it was. Neither shape is the identity. Of the 723 Google rows that carry no ChIJ id,
635 are `/maps/place/` URLs whose identity is a feature id after `!1s` (`0x..:0x..`) and 88 are
`/maps/search/` URLs with no id of any kind. The applier's own test - a place URL or a ChIJ -
already accepted the 635, so the unanchored population is 88, not 723. The test is whether the
row carries a place identity, not whether the link looks like a place page.

The same mistake one level down: a count of "no ChIJ anywhere" then read 11,705 rows, of which
10,982 are district and other-provider rows that never had a Google link and were never meant
to. Three questions, three populations, and only the third one orders work.

## A live file that reads stale for a minute after a push
Surat and Brussels landed, the build stamp read 689, and github.io still served the previous
city files. raw.githubusercontent.com had the new rows about 45 seconds earlier. A stale Pages
read after a push is a deploy in flight, not a failed write, and the difference matters because
the natural response to "the write did not land" is to apply the patch again. A double-applied
fill is harmless; a double-applied replace is not. The proof of the commit is the commit: read it
back with `git show <sha>:<path>`. raw is a second opinion and it too can lag a few seconds - on
the Brussels push it still served the old rows ten seconds in - so retry it rather than believing
the first read either way. Pages is for the render, not for the write.

## A fetch that succeeded and a lookup that missed
The photo-version map was fetched with a 200 and every photo URL still went out without a
version, because the map was keyed by file name and the lookup used the full path. The page
looked correct.

## A count of the wrong population under the right name
The city index's `rows` counted rows that were not closed, because a packed record gains an
eighth field when a row is closed. Bengaluru read 861 against 862 in the file, and the name
said rows. `rows` now counts every row, with `open` and `closed` beside it.

## An empty object that read as a week in one language and as no week in another
A row can carry `hours_week: {}`. Python calls that falsy, so the census counted those rows as
having no hours; JavaScript calls it truthy, so the harvest filter skipped them as already having
some. The same committed bytes gave two different populations depending on which language read
them, and the browser looked stale only because the two readers disagreed. 124 rows atlas-wide,
121 of them anchored. The app has the same bug in hoursWeek(): an empty object passes its object
test, so the row renders an empty hours block instead of "Hours not printed for this place".

Pair this with the closure bug below: there an empty list was a value the builder dropped, here an
empty object was an absence the filter invented. Empty is a value, absent is not, and no language's
truthiness gets to decide which one it is looking at.

## A transform that filters on emptiness cannot tell a value from an absence
The Mumbai ftid re-cut had the closures right in the parser and dropped them in the builder: the
comprehension that assembled the week kept a day only when it had values, so a printed closure -
an empty list, which is a fact - left the week as if it had never been there. Ten rows would have
lost a closed day and shipped looking merely unstated. The first patch also carried
`closure_days_kept: 0` while ten of its own rows held a closure, so the count that existed to
prove the preservation could not have caught it.

## A patch that matches the same row twice reads as two writes
Mumbai holds one place twice under two names with an identical link. A 51-row patch carrying both
matched the same row both times, because a link with no query id and no `!19s` resolves by exact
link and the last row wins. The run reported 51 changed, 0 unmatched - a clean count over one row
written twice and one left untouched, still unproven and still looking verified. The applier
counts patch rows, not distinct rows.

## A run that said "written" and wrote nothing
A new counter was missing from the condition that saves the file, so the applier reported
success and left the row untouched. The row is the only evidence.

## A count with no rows behind it, in a file that existed to make rows findable

`tools/hours-owed-jan2.json` carried 413 owed rows across 19 cities, counted from the hours lane's
own HOURS-OWED file on 29 December. Checked on 31 December: every row note in all 19 cities,
searched for holiday, new year, override, supplement, defer, deferral, 2027, eve, closed for and
special hours. Zero hits in every city. Frankfurt, the largest entry at 118, has 122 rows without a
week and not one of them carries a note at all.

So the file was a list of beliefs. Nothing in the repo could check a single number in it, and nothing
could act on it: a job that read it on 2 January would have known which cities and how many, never
which rows to re-read. The rows existed, in the lane's own file, outside the repo - which is the same
failure as a held count written from a run's summary rather than read out of rows, one level up. The
instrument that was supposed to make the work findable recorded only that the work existed.

Philadelphia is the same shape at 52 rows: the dated re-read is in its close-out, the row names are
only in the lane's file. A date in a file nobody reads is the same as no date.

The fix is the shape, not the number. The file now carries row-level entries - city, name, link,
place_id, state, owed_date, reason, source patch - and keeps the per-city counts beside them so
anything already reading it still works. Each merged entry also carries `state_in_file`, read out of
the city file at merge time, so a row the lane calls held and the file calls named-empty says so
instead of the merge choosing one.

A count is a claim about a set, and a set you cannot enumerate is a number you cannot check.

## A check keyed on something narrower than the change

Three of these in one night, and they share a shape: the change was real, the mechanism that was
supposed to record or notice it was keyed on a narrower fact, and the record therefore said nothing
had happened.

The venues trailer. `tools/venues_trailer_check.py` compares a commit's trailer to its diff, and it
works. It reported a failure - commit cc601c4fc names 24 of the 47 rows it changed - and the push went
out anyway, because `core.hooksPath` in that clone was `/dev/null`. The hook existed, was executable,
and had never run once. A check that reports and does not block is a report, and a report nobody reads
is nothing. It now lives in `tools/hooks/pre-push`, is installed by `tools/install-hooks.sh`, checks
the range being pushed rather than the last twenty commits, and refuses the push.

The commit message arithmetic. A commit said the owed list held 1,032 rows across 36 cities; the file
held 1,011 across 54. The number was written rather than read, in a commit whose entire purpose was to
record a count. Two hours after the rule "compute, then interpolate" was written down, which is the
evidence that a rule is not yet a habit.

The frame_note. `apply_city_photos.py --replace-frames` decides what changed by comparing the row's
`photo_file` path to the patch's. Honolulu's rows 12 and 23 were re-cut over the same filenames - new
bytes, new frame, a `frame_note` saying what the inherited frame was - and the applier reported
"replaced 0, already the same path 2" and refused to write. The frame moved and the row's own record of
what it replaced did not. It now counts a differing note as a change.

The pattern is not carelessness in each case; it is that the instrument was asked a narrower question
than the one that mattered. Path equal, not "is the frame the same". Trailer compared, not "did anyone
see it fail". A count stated, not "is this the number in the file". The test to apply before trusting
any of these: name the fact the mechanism is keyed on, and check it is the same fact as the change.

## The rule that comes out of all of them
Read the file after the write, not the output of the write. Print the denominator beside the
number. When a check says everything is missing, suspect the check first: all-absent is
almost never a data fact.
## A field that says the same thing on every row is not evidence about any row

Two of these in one night. Scottsdale's forty "capture gaps" were explained by a `body` field that was
the first hundred characters of `innerText`, so every row in the file carried the same hundred
characters and the field could not tell a failed capture from a good read. And 453 of the 469 rows
whose `photo_source` names Swiggy carry one identical string, which makes it a default the harvester
stamped rather than an observation about any image.

The test is cheap: count the distinct values. A field with one value across hundreds of rows is a
constant, and a constant cannot be evidence for a particular row. Both of these were read as though the
value had been observed per row, and both were wrong in the same direction - they made an unknown look
answered.

## A source URL is not bound to the row's page

The bulk-photo contract (`docs/bulk-photo-patch.md:9-12`) says the fetcher reads the row's own Google
Maps place page and takes the first `googleusercontent` image in its photo strip. The applier does not
enforce that relationship. Its `fetch()` at `tools/apply_photo_patch.py:101-125` downloads the URL it is
given, and the call site at `tools/apply_photo_patch.py:338-341` passes the patch's `source_url`. There
is no check that the image URL came from the row's page, or even that the two URLs use the same host.
The patch format therefore does not enforce the source-page claim in the contract.

On current main, none of the 469 eat rows whose `photo_source` names Swiggy has `photo_bulk: true`.
Sixteen have an `image_source` page URL for Swiggy that matches the row's link; the other 453 have no
`image_source`. The 16 are recorded separately, and their `image_source` values are page URLs, not
direct image-file URLs. For the 453 with no per-row source record, the Swiggy label cannot be traced to
the stored image. A row link host is not proof of the image host. Remove an unsupported company label
rather than replacing it with a guess, and mark the source as not recorded until a re-pick records its
own page and image URL.

A successful download proves only that a URL returned an image. It does not prove that the image came
from the row's page. Future patch checks need to bind the image URL to per-row source evidence before
the source label is accepted.

## A count in a sentence is a claim like any other

Three counts moved tonight without an explanation, and one of them was in a message rather than in a
file. A delivery sentence said "six substitutions" and named six rows; the record it described had six
rows in its table and a seventh underneath, and one of the six named in the sentence had never been a
failure at all - it was a 360 of the bar interior, accepted at built size, with a frame note.

The count was written from the shape of the pass rather than read off the rows, which is the same
failure as a trailer written from memory: the sentence becomes the record, and a later reader checks the
sentence instead of the tree. The cost is small here and larger the moment someone reconciles the two.
Count the rows, then write the number; if the number in the sentence and the number in the table
disagree, the sentence is what gets fixed.
## A gate that was present, executable, configured, and never invoked

The pre-push hook existed at `.git/hooks/pre-push`, was executable, and `.git/config` said
`core.hooksPath = .git/hooks`. It had never run. The environment injects
`GIT_CONFIG_PARAMETERS='core.hookspath'='/dev/null'` into every git command, and a command-line config
parameter outranks the local config file, so hooks were switched off for every push from this machine
with nothing in the repo to show it. Two commits went out unchecked, one of them with a venues trailer
in a shape the check rejects.

The check itself was fine. The finding is that "the hook is installed" and "the hook ran" are different
facts, and only the second one is worth anything. Two things came out of it: push with
`env -u GIT_CONFIG_PARAMETERS git push` here, and verify a gate by watching it fail on something known
bad - the hook was run by hand against the offending commit and exited 1, which is the only evidence
that it works that anyone has.

The same shape as the rest of this file: the mechanism looked present because the thing that was
supposed to invoke it looked configured. Ask what invokes the check, not what the check is.
