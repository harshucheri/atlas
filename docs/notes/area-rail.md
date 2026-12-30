# When a city gets an area rail, and when it does not

The area rail on a city page is drawn from `row.area`. The app decides whether to
draw it at render time (app.js, `drawPicker`), on two conditions:

- at least three distinct names, and
- no single name covering more than half the rows.

Fail either and the picker is hidden. The rows keep their area values and their
notes either way: a suppressed rail damages no evidence, it only stops the page
drawing a filter that cannot narrow anything.

## The two suppressed cities

**Regensburg** (30 Dec, `e6dc58a30`). One Altstadt chip held 43 of 59 rows. A rail
whose only useful chip is "all of it" reads as a city with no areas.

**Rotterdam** (30 Dec, `rotterdam-area-patch2`). Eleven distinct wijken, so the
count passes, and it still fails: Rotterdam Centrum holds 92 of 129 rows, 71 per
cent. A rail whose first chip is most of the city costs a line and tells a reader
nothing.

The difference worth keeping: Regensburg was decided on a name that covered most
rows among few names, Rotterdam on a name covering 71 per cent among eleven. The
second is the reason the test is a proportion rather than a name count - eleven
areas looks like a rail until you see what one of them holds. Rotterdam is also
the first city suppressed on a finished read rather than a partial one, so its
`rail_suppressed` and `rail_reason` in the patch describe a complete mapping.

Patches may carry `rail_suppressed` and `rail_reason` at the top level. Nothing
reads them: they record the lane's own conclusion next to the rows it applies,
and the app derives the same answer from the rows. If they ever disagree with the
rows, the rows win.
