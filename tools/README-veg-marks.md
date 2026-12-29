# Veg marks: what the atlas can claim

Veg status is unknown for the atlas, and this file records why, so that no
later lane repeats the probes behind it. Measured 2026-12-29 on the Bengaluru
and Mumbai city files and on live District and Zomato pages.

## What is stored today

Nine cities carry 86,088 dishes. 24,926 of them hold a veg mark, every one of
them a guess (`veg_source` "guessed"), and 61,162 are unknown. Eight dishes
carry a mark read off a printed page: MISU, Bengaluru, row 322.

## Dish-level printed marks are rare and fragile

One template works. The page prints the dish name, a green Veg dot, a red
Non-Veg dot, two or three prices in the same order as the dots, and a variant
line under the name: `(Veg / Chicken / Shrimp)`.

A row is marked only when three things agree:

1. the green dot sits on the price the row stores,
2. the printed variant line starts with Veg,
3. the stored name matches exactly one dish on the page.

Three traps, all of them found by reading pages rather than extractions:

- **Read the legend first.** Garden By Su prints only VEGAN and GLUTEN FREE in
  its legend, so its green blobs are not veg marks. A page with no Veg entry in
  its legend cannot carry a veg mark at all.
- **Colour is not the claim.** A green circle, a green square and a green leaf
  are three different claims on three different menus, and green Gluten-Free
  icons appear on the same pages as green Veg dots.
- **The dish name is not evidence.** Menus print "Veg Clear Soup" and "Exotic
  Veg & Cheese Sandwich", so a veg token near a dish proves nothing unless it
  comes from a variant line.

Yield: of the 29 Bengaluru venues whose stored names carry icon glyphs, the
reader certified 8 rows at MISU, could not certify 2 at Harley's Fine Baking
for want of a legend, and certified nothing at the other 16 venues examined.
This route does not scale.

## Venue-level: "Vegetarian only" on Zomato is not a food fact

Zomato prints "Vegetarian only" in a venue's More Info amenities block. The
same block also prints "Vegetarian friendly", and both phrases appear together
on the same page. Fisco Hub Restobar in Mumbai carries "Vegetarian only" while
its own page lists wine and beer, so the tag cannot be a statement about food.

Sample: 14 atlas venues across Bengaluru and Mumbai, each found by search and
read on its own Zomato page. Every one had a page. Two carried the phrase, both
contradicted inside the same block. None of the 14 appeared in Zomato's Pure
Veg delivery filter.

That filter is the only operational veg label the platform publishes, and it is
a delivery list: it barely overlaps a dining-out dataset, which is what the
atlas is.

District publishes no veg field at all. Its venue payload carries no pure-veg,
veg-only or serves-non-veg key; the string "veg" does not occur in it for the
venues checked.

## The rule

- A veg mark is shown only when a page states it for that dish or that venue,
  unambiguously, and the mark names its source the way a rating does.
- Nothing is inferred from a dish name, from the colour of an icon, or from an
  amenities flag.
- Otherwise the mark stays unknown. Unknown is the honest state and the app
  renders it as unknown.
- No source currently meets the bar for a venue-level veg mark. If one appears,
  it is a venue-level fact, not a dish-level one, and it is measured before
  anything is built on it.
