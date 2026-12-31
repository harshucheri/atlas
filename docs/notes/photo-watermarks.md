# A camera watermark strip is not a band the gate can see

Mumbai, 31 December, inherited-frame audit. 13 of 583 hosted frames carry a camera
watermark baked across the bottom edge - "vivo V30 Pro | ZEISS | 34mm f/1.88 1/17s
ISO1582 08/09/2026 00:23" on row 7 GameCraft, "Shot on OnePlus / By MayankT /
2021/11/13 13:39" on row 46 Visava, "XIAOMI 11T PRO | MAHESH M.C.V" on row 65, and
ten more. tools/photo_band_gate.py reports 0 of 583, because it looks for a flat
full-width row at the TOP of the frame and these sit on the last 40 to 90 pixels.

Two things follow. The strip is a legal problem before it is an ugly one: a camera
and a contributor name burned into the picture is an attribution the licence does not
grant. And it is invisible to every check we run - the file exists, the bytes are
healthy, the venue is right, and the eye reads the subject.

The check that finds them is cheap and does not need OCR: crop the bottom 50 px of
every frame and look at the strips in batches of 20 at native width. Row 7's strip is
a white band; row 46's is grey text straight on the photograph, so a brightness test
catches only some of them - the eye catches all of them in about four minutes for a
city of 583.
