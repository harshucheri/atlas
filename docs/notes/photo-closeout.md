# A photo close-out reports two numbers, and only one of them is visible

Written 30 December, rewritten twice the same afternoon after two wrong answers. The
history is kept at the bottom, because the way this went wrong is the useful part.

## The two numbers

**Framed rows** - rows that can draw a frame by any route: `photo_file`, `photo`,
`photos`, `imgs`, `img`, `image`. `tools/count_photos.py` owns this count.

**Visible frames** - framed rows that the list actually draws. This is the number
that answers "does a reader see a picture here", and it is the finish line.

They are equal in most cities and far apart in some, so both are reported, always as
a pair, with a clause saying why they differ when they do.

## What the page actually does

The bar is the list. `app.js` `passes()` returns false for any row that fails
`meetsFloor`:

    if (!meetsFloor(r)) return false;

and the city list is `tabRows.filter(r => passes(r))`. His ruling, 30 December: "no
700 and 1000 is strict", "if it will cross such reviews then only tell me", "i am fine
avoiding it". A row under the bar keeps its page, its numbers and its link, and leaves
the list. A tab whose every row is under the bar draws "No place here clears the bar
yet" instead of cards.

So there are two different gaps, and they need different work:

- **A row under the bar with a frame on it**: the frame exists and no reader reaches
  it. 4,050 frames across 622 cities today. Nothing in the photo lane fixes that; it
  is the bar, and the bar is his.
- **A city with frames and none visible** (42 cities today, Hubballi's 68 the
  largest): every frame it has sits on a row the list does not draw.
- **A city that draws cards with no frames**: the photo lane's work.

## The tool

    python3 tools/photo_drawn.py             # the pair, and the worst cities
    python3 tools/photo_drawn.py --json      # writes tools/photo-coverage.json
    python3 tools/photo_drawn.py --selftest  # pins the copied bar to app.js

The bar is copied from `app.js` (`KIND_FLOOR`, `eatFloorRating`, `meetsFloor`,
`canonKind`). `--selftest` reads `app.js`, runs the renderer's own functions and the
copy over 1,352 rating and review combinations, and fails on any disagreement; it also
fails if `passes()` stops testing `meetsFloor`. A change to the bar in the app cannot
silently make the record wrong.

## What went wrong, twice

**First answer: the bar filters, and that is why Oaxaca drew 42 cards.** Right about
the bar, wrong about the number. Oaxaca's dining tab holds 42 rows and every one of
them clears the bar, so 42 cards was the tab's row count, not a filtered subset.

**Second answer: the bar does not filter, it only sorts.** Wrong. This was inferred
from `floorTier` and a stale comment about under-bar rows keeping their cards, without
reading `passes()`. It produced a per-tab model in which a city either draws all its
cards or none.

**What caught it**: Groningen's Activities tab drew 9 cards for 10 rows. The missing
row was TeamSport E-Karting & Bowling, 4.2 with 3,149 reviews, the only row in the city
failing its floor (activity needs >4.2), and it failed alone. One row missing is not a
tab-level switch. The code says the same: `passes()` line 1508.

**The lesson worth keeping**: a card count is evidence about the renderer only when it
disagrees with the row count. Two cities where every row cleared the bar produced
numbers that fitted both wrong models, and one city where a single row failed settled
it. Read the filter function before modelling the filter.

## What the code enforces, in one line per gate

- **A place (dining)**: no entry under 700 ratings; at 700 it needs 4.7; the
  requirement falls in a straight line to 4.2 at 1,000 ratings; above 1,000 it stays
  at 4.2. Written out in `eatFloorRating`, nothing rounds it.
- **A sight**: the same sliding shape, 150 ratings at 4.4 down to 500 ratings at 4.1.
- **An activity**: more than 4.2 with at least 150 reviews. Strict, so exactly 4.2 fails.
- **A hotel**: 8.3 or above on its own 10-point scale with 500 reviews.
- **`passes()` is applied per row** to build the list: any row failing `meetsFloor`
  returns false before the user's filters are read. The bar is per row, not per tab.
  A tab draws "No place here clears the bar yet" only when every row in it fails.

Read these off `app.js` (`KIND_FLOOR`, `eatFloorRating`, `meetsFloor`, `passes`), and
`tools/photo_drawn.py --selftest` fails if the copy drifts from them.
