# The contact sheet sorts; the built-size read decides

31 December. Third city in a row where a clean contact sheet shipped frames
that failed at 1000 px. Scottsdale's built-size pass found eight. Lviv's found
six in one build. The audit lane's sweep of the inherited Mumbai frames is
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

Lviv, one build, six rows: a street market of parked cars picked for a
restaurant (Vernissage), a 360 doorway (Добрий Друг), a noren banner carrying
another brand's kanji (Red Monkey · Skoryka), a decor wall with no room in it
(Ресторан Fayno), a motion-blurred frontage with blurred pedestrians (ЕПІК
ЧІЗБУРГЕР), and a 360 wrap (4friends). Every one was a subject
substitution at small scale, and none of them was visible at 330 px.

That is not a gallery problem and not a sheet problem. It is what happens when
the pick is made from the gallery instead of from the built frame. Read the
built frame, every time, and the class goes away.

## When the best frame carries a neighbour's sign

Crop the source file, and keep the original in the lane's working copy rather
than in the zip. Lviv row 61 is the case: the only usable frame was the
venue's own green sign and door, and a neighbour shop's lettering sat at the
left edge, so the source was cropped to 0.28-1.0 x 0.10-0.56.

The original does not travel. A zip has to stay set-equal to the patch's
photo_file list, and an `.orig` beside a frame breaks that equality - the
earlier version of this note said the untouched original was kept as
`37_1.orig.png` and no such file was in the zip, which is the note claiming a
fact about the delivery that the delivery did not carry. Keep it where the crop
was made and name the rectangle, which is the part a reader can act on.

The crop is baked into the shipped file, so the patch carries no crop
instruction and the applier copies the cropped pixels by basename. Name the
crop row in the delivery message so the record says the frame was cut, and give
the rectangle and what it removed.

Never ship a frame carrying another operator's name in it, however small.
