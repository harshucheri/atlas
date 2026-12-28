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

## Two routes, decided by one page load

1. **Image menu (OCR route).** If the venue page carries
   `data/menus/<brand>/<venue>/<hash>` URLs, the menu is a scanned page. Download
   those images and run `tools/district_ocr.py`. It finds the column gutter from
   the ink profile, OCRs each column separately, rebuilds lines from tesseract
   word boxes by position, strips the leading icon token, cuts the name at `//`
   or the first price, and refuses any name still starting lowercase, with a
   digit, or with a symbol. Example venues: **Cafe Tesu** (Delhi) and **Family
   Tree** (Mumbai).
2. **Text menu (DOM route).** Some venues have no menu images at all; their menu
   is District's own markup, so its broken names came from a different path and
   need a read of the page structure, not an OCR pass. Example venue: **Indigo
   Spice** (Mumbai), 160 broken of 212 dishes, zero menu images on the page.

The route is set on first load: any menu section carrying a `pages` array means
the OCR route, absent means the DOM route. Do not test for one CDN path: District
serves menu pages from both `data/menus/<brand>/<venue>/<hash>.jpg` (Family Tree,
Cafe Tesu) and `data/dining_catalog/<hash>/<file>.jpeg` (Indigo Spice, The Big
Chill). Testing only the first path reports "no images" on half the image menus.
`tools/broken-menus.json` carries `route` per venue, with `unchecked` where no
page has been opened yet.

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

Also stripped: trailing nutrition figures (`291g/603kcal`), trailing `®`/`™`,
and a price printed as a run of sizes (`295/315/345`) now yields the first
number, which is the figure the stored menus already carry.

## What it still cannot read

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
