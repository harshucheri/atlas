# A photo close-out reports two numbers, and only one of them is visible

Written 30 December, after two close-outs reported the wrong second number.

## The two numbers

**Framed rows** - rows that can draw a frame by any route: `photo_file`, `photo`,
`photos`, `imgs`, `img`, `image`. `tools/count_photos.py` owns this count.

**Visible frames** - framed rows in a tab the page actually draws. This is the
number that answers "does a reader see a picture here", and it is the finish line.

They are equal in most cities and wildly different in some, so both are reported,
always as a pair, with a clause saying why they differ when they do.

## What the page actually does

The city page draws every row of the selected tab. The bar does not filter:

- `floorTier` sorts under-bar rows below the ones that clear it.
- His 29 December ruling keeps their cards and their numbers: "a place with its own
  page and a real address that does not appear in its own city's list is, from his
  side, a place the app does not have."
- What the bar decides is whether the **tab draws at all**. When no row in a tab
  clears it, the tab shows "No place here clears the bar yet" and none of its cards,
  framed or not.

So a city can hold 81 rows and 68 frames and show neither, which is Hubballi's
dining tab today: 0 of 81 clear, the message draws, and 68 frames sit behind it.
Its sights tab draws 11 cards and none of them has a frame.

Two kinds of gap follow from that, and they need different work:

- **A tab under the bar with frames in it** (22 cities, Hubballi's 68 the largest):
  the frames exist and are unreachable. Nothing in the photo lane can fix it; it is
  the bar, and the bar is his.
- **A city that draws cards with no frames** (394 cities): the photo lane's work.

## The tool

    python3 tools/photo_drawn.py             # the pair, and the worst cities
    python3 tools/photo_drawn.py --json      # writes tools/photo-coverage.json
    python3 tools/photo_drawn.py --selftest  # pins the copied bar to app.js

The bar is copied from `app.js` (`KIND_FLOOR`, `eatFloorRating`, `meetsFloor`,
`canonKind`). `--selftest` reads `app.js`, runs the renderer's own functions and the
copy over 1,352 rating/review combinations, and fails on any disagreement, so a
change to the bar in the app cannot silently make the record wrong.

## What went wrong without it

Caracas was reported as "the bar holds 42 of 71 rows back" and Oaxaca as "the grid
draws 42 because the bar filters". Both were wrong. Caracas drew 41 dining cards
because Caracas has 41 dining rows; Oaxaca drew 42 for the same reason. The count
that looked like a filtered subset was just the tab's row count, and the thumbnail
count was the tab's rows minus its blanks. Reading a card count as a bar count
would have made every city look like it was hiding rows it was not hiding.
