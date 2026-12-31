# A watermark strip is a blank-class defect the gate cannot see

Mumbai, inherited-frame audit, 31 December. Of the 583 hosted frames read, 18 carry
somebody's mark burned into the picture: 3.1 per cent. Thirteen are camera strips,
five are contributor or channel logos.

Camera strips, with the string on the frame:

  7    vivo V30 Pro | ZEISS | 34mm f/1.88 1/17s ISO1582 08/09/2026 00:23
  26   Shot on OnePlus
  46   Shot on OnePlus / By MayankT / 2021/11/13 13:39
  65   XIAOMI 11T PRO | MAHESH M.C.V | 19/05/2025
  97   Infinix ... "Galaxy S24 Ultra"
  102  Galaxy S21
  103  vivo T3 Ultra / Jagdish Maliya
  120  Galaxy S21
  125  REDMI K50I | AYAAN4NINE
  144  Galaxy S24
  156  Shot on Infinix Note Maker 7676039844
  170  vivo T3 Ultra / Jagdish Maliya
  207  date stamp 2020.11.07 17:19

Logos: 12 (a faint "image" wordmark), 49 (TRIPOTO), 76 (a circular avatar logo),
383 (SNASTHA'S RECIPE), 299 (a faint dark logo).

They cluster by contributor rather than falling at random. Rows 97 to 120 and 144 to
170 are two batches that read like a handful of phones, so a batch that has one
usually has several and the strip sheet finds them together.

`tools/photo_band_gate.py` reports zero of 583 on this directory. It reads the top
edge, looking for a flat full-width row at the start of the frame, and these sit in
the last 40 to 90 pixels. A brightness test does not close the gap either: row 7's
strip is a white band, but row 46's is grey text straight on the photograph.

So it is a standing step, not an observation: in every close-out, beside the name
check, run a bottom-strip sheet over every frame in the city, 20 strips a sheet at
native width, and report the count of marked frames. For a city of 583 that is 30
sheets and about four minutes of looking.

Two reasons it earns that place. A camera and a contributor name burned into a
published photograph is an attribution the licence does not grant, so it is a legal
problem before it is an ugly one. And it is invisible to every check we already run:
the file exists, the bytes are healthy, the venue is right, and the eye reads the
subject.

Verdicts use `fail: mark` for these rows: the subject is right and the bottom edge is
spoiled. That is a re-crop, or another frame from the same place, never a different
venue. It is a different job from a subject failure and its count belongs on its own
line.
