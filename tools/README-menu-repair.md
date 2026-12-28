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

The route is set on first load: menu image URLs present means the OCR route,
absent means the DOM route. `tools/broken-menus.json` carries `route` per venue,
with `unchecked` where no page has been opened yet.

## Rules that are not negotiable

- Re-read the venue. Do not try to repair stored names with regexes: no regex
  recovers letters the parser never captured.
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
