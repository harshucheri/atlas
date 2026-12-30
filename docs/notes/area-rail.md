# When a city gets an area rail, and when it does not

The area rail on a city page is drawn from `row.area`. The app decides whether to
draw it at render time (app.js, `drawPicker`), on two conditions:

- at least three distinct names, and
- at least three rows outside the largest name.

Fail either and the picker is hidden. The rows keep their area values and their
notes either way: a suppressed rail damages no evidence, it only stops the page
drawing a filter that cannot narrow anything.

The second condition used to be "no single name covering more than half the rows",
which is wrong in both directions. Utrecht's Dining tab is 58 rows across 8 areas
with Binnenstad holding 79 per cent - half the rows fail that test, yet 12 places
sit in the other 7 chips and the rail is worth drawing. Regensburg's Dining tab is
33 rows with one Altstadt name and almost nothing outside it, and that is the case
that should lose its rail. Both fail "largest over half"; only one deserves to.
How lopsided a city is remains worth reporting, and the patches still report it; it
just does not decide the rail.

## The test runs per tab, not per city

This is the part that matters and that a city-wide count gets wrong. `drawPicker`
is called with the rows of one kind tab, so the proportion it tests is that tab's,
not the city file's. Measured on live v508 (30 Dec):

| city | tab | rows | first chip | rail |
| --- | --- | --- | --- | --- |
| Regensburg | Dining | 33 | Altstadt over half | hidden |
| Regensburg | Sights | 21 | - | hidden |
| Regensburg | Activities | 7 | All areas 7, Altstadt 2 | drawn |
| Rotterdam | Dining | 86 | Rotterdam Centrum 17 (20%) | drawn |
| Rotterdam | Sights | 29 | Feijenoord 3, Rotterdam Centrum 3 | drawn |
| Rotterdam | Activities | 15 | - | fewer than three names |
| Rotterdam | Hotels | 8 | - | never drawn, hotels carry no area of their own |

So no city is suppressed wholesale. Regensburg's Dining rail is hidden because one
Altstadt name holds most of those rows; its Activities rail is drawn. Rotterdam's
Dining rail is drawn and useful, because the 92 rows in Rotterdam Centrum are
mostly hotels and sights rather than dining, and the dining tab spreads across the
wijken.

## What the patch flag means

A patch may carry `rail_suppressed` and `rail_reason`. Nothing reads them. They
record the lane's own conclusion next to the rows it applies, and a city-wide
proportion is not the number the app evaluates - Rotterdam's patch says it fails
the half test at 92 of 129 rows, and on screen its Dining rail draws with Centrum
at 17 of 86. Treat the flag as the lane's note, never as a claim about the screen.
If the flag and the screen disagree, the screen is right, and the fix is to the
flag.

## Regensburg

`e6dc58a30` deleted the area tile rail that was never appended to the DOM, and the
area values from the Regensburg patch stayed. Its Altstadt chip holds 43 of 59 rows
city-wide, and the Dining tab is where that shows: the picker hides rather than
offering "all of it" as the only useful chip.

## A number the code never computes

A city-wide share of area rows is not a number this app ever calculates: the
picker runs per tab, over that tab's rows. A patch flag built on the city-wide
share therefore describes something that does not happen on screen, and it reads
as a claim about the screen because that is what flags are for.

This is the third check today that measured something the code does not do:

- the area tile rail was audited, widened and photographed, and the rail was
  never appended to the DOM at all (`1012b14f0`);
- the menu fragments were maintained beside the rows, and the loader fetches them
  by position, so 616 files disagreed with the row they were served for
  (`fcb867a1c`);
- a city-wide area share decided whether a rail should draw, and the rail is
  decided per tab (`605fb1cee`).

The pattern to look for: a number or a file that is checked against the *idea* of
what the code does rather than against the code path that consumes it. The fix is
the same each time - read the consumer, then measure what it actually consumes.
