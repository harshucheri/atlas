# The contact sheet sorts; the built-size read decides

31 December. Third city in a row where a clean contact sheet shipped frames
that failed at 1000 px. Scottsdale's built-size pass found eight. Lviv's found
seven in one build. The audit lane's sweep of the inherited Mumbai frames is
running at 32 per cent wrong.

A 330 px tile answers one question: is there a picture here at all. It cannot
show a neighbouring shop's sign at the frame edge, a 360 crop's distortion, a
motion-blurred pedestrian, or a banner in another brand's script. So a sheet is
a sort, not a verdict.

## The rule

Every frame is read at 1000 px, in the two-view form, before it is patched -
not after the patch is built and not on a re-cut. A sheet that has not been
read at built size is not a review.

The two-view form is the built file at its shipped size, read beside the row's
own name and place_id, so the frame is judged against the row it will land on
and not against the gallery it came from.

## What the failures were

Lviv, one build, seven rows, and the contact sheet passed every one of them.
The first report of this pass said six and named five; the gallery reads found
two more in the same pass, so the number here is seven, and one of the seven
does not belong in the table for the reason given under it.

| row (live file) | venue | what the pick was |
| --- | --- | --- |
| want 7 | Vernissage | a street market of parked cars and tents, no restaurant |
| want 23 | Добрий Друг на площі Ринок | a 360 doorway |
| want 36 | Ресторан Fayno | a decor wall with no room in it |
| want 37 | Red Monkey · Skoryka | a noren banner in another brand's script |
| want 65 | ЕПІК ЧІЗБУРГЕР КАФЕ | a motion-blurred frontage with blurred pedestrians |
| want 104 | МОРЕРИБИ / #MOREFISH | nine plated dishes; a frontage was read into the tiles at 330 px |

Every one was a subject substitution at small scale, and none of them was
visible at 330 px.

That is not a gallery problem and not a sheet problem. It is what happens when
the pick is made from the gallery instead of from the built frame. Read the
built frame, every time, and the class goes away.

One more was re-picked in the same pass and does not belong in the table.
Tartufo Trattoria (want 113) was a room with a pasta dish in the foreground,
and it was replaced with the shopfront. The room was the subject and the dish
sat in front of it, which the bar allows, so that re-pick was stricter than the
rule; it is recorded here so the next lane does not treat a dish in front of a
room as a failure.


## When the best frame carries a neighbour's sign

Crop the source file and keep the original beside it. Lviv row 61 is the case:
the only usable frame was the venue's own green sign and door, and a neighbour
shop's lettering sat at the left edge, so the source was cropped to
0.28-1.0 x 0.10-0.56 and the untouched original kept in the working copy as
`37_1.orig.png`. It does not travel with the patch: a zip has to stay set-equal
to the patch's photo_file list, and the same assertion that catches a bad frame
would fail on an extra file.

The crop is baked into the shipped file, so the patch carries no crop
instruction and the applier copies the cropped pixels by basename. Name the
crop row in the delivery message so the record says the frame was cut, and give
the rectangle and what it removed.

Never ship a frame carrying another operator's name in it, however small.

## A third-party mark blanks the row (added 31 December, audit lane)

Mumbai row 383 shipped a chilli chicken plate carrying a recipe site's logo,
inset about 8 per cent up from the bottom edge in the bottom-right corner. A
sweep of the last few rows of pixels could not see it.

The bottom-strip sweep is now the bottom 15 per cent of the frame, both bottom
corners included, not the edge.

Any third-party mark anywhere in a frame blanks the row with the reason: a
recipe site's logo, a blog's watermark, a camera app's grey string, an
aggregator's mark. It is not a quality call, it is a licensing one - the atlas
may be published, and a mark is somebody else's photograph or somebody else's
claim on ours. The built-size read shows the whole frame, so the mark is
usually visible there; the strip sheet is the second net, not the first.

Row 383 carries a second mark as well: a small circular device on the plate at
the lower left. Two marks in two different places on one frame, which is the
strongest argument for the whole-frame read being primary and the strip being
only the net underneath it.
