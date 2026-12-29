# Repairing District menu names

19.5% of the 84,833 dishes in the atlas carry a name that fails a sanity check
(16,519 dishes; measured 2026-12-28). The damage is not in the app and not in
the render: the names are stored broken in the city files.

## What went wrong

District serves most menus as a photograph of the printed page, on Zomato's CDN
(`b.zmtcdn.com/data/menus/<brand>/<venue>/<hash>.jpg`). The old parse read the
whole page as one flat run of text, so:

- the two printed columns interleaved into each other,
- the veg / non-veg icon in front of every dish was read as letters or
  punctuation (`"S`, `@`, `<`, `"=`),
- a line that split at the icon lost its opening letters.

Typical stored values: `4 "S Truffle Sweet Potato Fries`, `tary Whee ee
Bruschetta`, `A L A ) § -<SKaffir Lime`, `Prawn Tempura Roll ®@ Sumac Grilled
Chicken` (two dishes fused).

## One route: the menu is a page image

Every venue in the repair queue serves its menu as page images, so there is one
route and no branch to choose between. Download the page images and run
`tools/district_ocr.py`. Do not test for one CDN path: District serves menu pages
from both `data/menus/<brand>/<venue>/<hash>.jpg` (Family Tree, Cafe Tesu) and
`data/dining_catalog/<hash>/<file>.jpeg` (Indigo Spice, The Big Chill); testing
only the first path reports "no images" on half the image menus. Example venues:
**Cafe Tesu** (Delhi), **Family Tree** (Mumbai), **Indigo Spice** (Mumbai).
`tools/broken-menus.json` carries `route` per venue, all of them `image`.

## What the parser does with a page (revised 2026-12-28)

The first version of this parser reproduced the damage instead of repairing it.
Measured on Indigo Spice (212 dishes): 474 rows out, 112 of them byte-identical
to the stored broken names, 187 still carrying icon glyphs, 96 description
paragraphs emitted as dishes, and no veg mark read at all. Three faults, all
fixed in the committed parser:

1. **The icon is printed after the name, not in front of it.** On Indigo Spice,
   By The Mekong, Smoke House Deli, YouMee and The Dine Room the veg / non-veg
   mark sits to the right of the dish name, before the price. Stripping only a
   leading token left the glyph inside the name (`Chicken Kadai [4]`) and left
   the mark unread. The parser now strips glyph runs at either end and reads the
   mark on both sides of the name.
2. **A line is a dish only when the printed line carries a price.** Section
   headings, description paragraphs and the legend footer carry none. This is
   what removes the prose. Where a template prints the price at the end of the
   description instead of on the name line (The Dine Room), the price is handed
   back to the name line above it.
3. **The temp file was a fixed path.** `/tmp/_ocr.png` meant two pages OCR'd at
   once overwrote each other, and a parallel run silently returns one page's
   rows for another. Now unique per page, so pages can run in parallel.

Two more faults, found on real Hyderabad menus (2026-12-28):

4. **A token skip that dropped anything two characters or shorter ate every
   two-digit price.** `Fresh Lime Water 55` lost its price and then its dish.
   Skip only tokens with no letter and no digit.
5. **A price printed on its own baseline.** Some pages set the price slightly
   above or below the name, so the two never share a line. The list is printed
   in order, so the k-th name owns the k-th price; where the counts differ (an
   MRP item has no number) each price line goes to the nearest name line above
   or below, only when that name is unambiguous. A price of `MRP` is kept as
   MRP, never as a number.
   A line carrying a printed calorie or quantity parenthetical
   (`(180 Calories, 250 ml Quantity )`) is a description, not a dish.

Also stripped: trailing nutrition figures (`291g/603kcal`), trailing `®`/`™`,
and a price printed as a run of sizes (`295/315/345`) now yields the first
number, which is the figure the stored menus already carry.

## Spelling and case

A pass runs on every name after the parse. It is deliberately narrow, because a
dish renamed by a spell-checker is worse than the typo:

- A word that is shouting is set to title case (`CAESAR SALAD` -> `Caesar
  Salad`). A word the OCR glued together (`BananaMilkShake`) is left as read, so
  the glue shows instead of being hidden.
- A short fixed map corrects ordinary English words the OCR misread
  (`BROCALLI` -> `Broccoli`, `SPAGIETTI` -> `Spaghetti`, `VEGTEABLES` ->
  `Vegetables`, `AVACADO` -> `Avocado`, `MINIsTRONE` -> `Minestrone`).
- Indian dish names, transliterations and brand names are never passed to a
  spell-checker. Chole, chhole, chana, tikki, kulcha, bhurji, momo, thukpa,
  seekh, galouti, kasundi and the like stay exactly as the menu prints them.
- Doubled spaces, trailing separators and stray end punctuation come off.
- Anything ambiguous is left as the menu prints it.

## Tasting notes

A beer or wine list prints the name, then a shouted run of tasting words, then
sometimes a country: `Budweiser Premium SMOOTH. MALTY. CRISP. Lager Usa`. The
name is what comes before the shouted run. That split is applied before the case
pass, because the case pass would otherwise quieten the very shouting it keys
on. A line whose head would be a single word is left whole and the patch builder
drops it, rather than storing a name with its tasting note attached.

## The sanity check

A name is refused when it is under three characters, starts lower case, starts
with a digit or a symbol, is a single shouted word of four letters or fewer,
carries a glyph run, has unbalanced brackets, three or more commas, or is a
legend line. **A first word of one or two letters is also refused** unless it is
one of the short words a menu really prints (`La`, `Le`, `El`, `Al`, `Il`, `Os`,
`Au`, `De`, `Da`, `Di`, `Un`, `Une`, `Of`, `The`, `My`, `Mr`). That closes
`"As gl"`, which is three characters and starts with a capital and used to pass.

## The veg mark

The icon is printed immediately before the dish name and the OCR swallows it
into the first token (`"(s] Dal Makhani"`, `"El] Chicken Curry"`, `"[e] Cream of
Tomato Soup"`). Two consequences, both fixed:

- The colour must be sampled from the box of those leading glyph tokens, and
  only there. Sampling a window beside the name found nothing, and accepting red
  blobs anywhere within 46px of the line found the dark red section banners,
  which marked whole menus non-veg.
- `is_description()` used to treat any line starting `(` as a description, so
  every row whose icon read as a bracket was thrown away. The leading glyph
  tokens come off before a line is judged, and a line with an icon in front of
  it is a dish line however the rest of it reads.

The rule stays: a green block is veg, a red block is non-veg, two icons mean the
dish is offered both ways and stays unknown, and no clear colour block stays
unknown. A dish is never marked veg from its name or from the venue.

## What it still cannot read

**Fused prices, partly.** The rupee sign prints immediately before the number
and the OCR reads it as a digit, so `₹195` becomes `7195`. Tesseract's boxes are
no help (it segments the rupee as a digit and returns the whole run as one
symbol), and the glyph is digit-width, so width does not separate it either.
What does work is the image: measure the ink profile of the price box and look
for a blank column after the first glyph. Where the rupee is printed with normal
spacing there is one, and the price is recovered (`7195` -> `195`, `7530` ->
`530`, `7379` -> `379`). On Paradise Biryani page 2 that takes fused prices from
14 of 20 checked to 2.

What it cannot do is a three-digit fused price (`₹20` read as `220`), because a
genuine `250` and a fused rupee-2-50 are identical in every measurement
available. Those stay exactly as read. The build gate treats a fused price as an
unreadable menu rather than showing it.

Illustrated poster menus are beyond it. The Big Chill Noida prints its burgers
page as decorative script on a painted background and tesseract returns one
mangled row for thirteen dishes. Those venues are reported, not half-written.

## Rules that are not negotiable

- Re-read the venue. Do not try to repair stored names with regexes: no regex
  recovers letters the parser never captured.
- Run the parser on the page images, never on a stored name.
- Never store a name that still fails the sanity check. A venue that cannot be
  read cleanly stays as it is and is reported, rather than half-written.
- The veg mark comes from the printed icon, not from dish words. Where the icon
  is a colour block it can be read; where it is monochrome the mark stays
  unknown. Do not infer veg from paneer, soya or tofu.
- One page load per venue is expected. Correct beats fast.

## Counting

`tools/broken-menus.json` is generated from the city files with the same sanity
check: trim trailing `~`, `//` and dashes first (the menus print them), then
flag a name under three characters, starting lowercase (mid-word), starting with
a digit, starting with a non-alphanumeric character, a stray single letter before
a capitalised word, or containing glyph runs.

## Two printed prices per dish (agreed 29 Dec, not yet in the data)

Some District pages print a veg price and a non-veg price on the same line, as
`140 / 180`. The menus lane will write `price` as the first printed price - the
veg one on those rows - and `price_nonveg` only where a second is printed.

The display side, when the field first appears in the city files:

- show both when both exist, in the order the page prints them;
- show one when there is one;
- never average them, never pick one silently, and never split a dish into two
  rows to carry both prices, because that doubles the dish in every count and in
  search;
- a row with no `price_nonveg` renders exactly as it does today.

Do not render the field before it is in the data. Nothing in the app changes
until a city file carries it.

Pending, next to the marks change (ruled 29 Dec, not built yet):

- where a dish carries two prices and a veg mark, say once on the sheet that the
  mark applies to the first price: the first price is the veg version and the
  second belongs to the non-veg one. The same place as the other heading note.
- Do not build it until `price_nonveg` is actually in a city file. Until then
  the case cannot arise. As of 29 Dec no city file carries the field.
