# Menu merge guards: what they hold and what they miss

> This file in the repo is the base. A lane that keeps its own copy will send a
> whole file cut at some earlier commit; treat it as a diff and merge the new
> sections into this one. Laying it over the top deletes whatever landed after
> the copy was taken - on 29 Dec that would have removed the resolution
> paragraph, the legend and block rules, and the fourth cause. Main's ruling,
> 29 Dec.

The merge that turns OCR'd menu text into dish rows has five guards. All of
them hold a row out of the menu and write it to
`/tmp/menu/review-<city>-names.json`; none of them rewrites a name. A held row
is a gap a reader can see and a reviewer can fix, which is the direction we
want: a wrong name is invisible and permanent.

Measured on Delhi, 29 December, 17,703 dishes across 216 menus.

## The guards

1. **Footer and boilerplate.** Lines about taxes, GST, service charge,
   disclaimers, allergens, timings, licences and addresses never become dishes.
   Before this guard, "Government taxes as applicable" was stored as a dish at
   38.
2. **Glyph strip.** Leading icon characters, and glyphs inside a name, are
   replaced with a space before the name is judged.
3. **Digit rule.** A digit adjacent to a letter is an OCR artefact, because that
   is what a misread glyph looks like: "DEWAR'S I5", "U8 Nizami", "2e2-s10k".
   Held: 445 names. A name that carries a number the page really prints, such as
   1800 Tequila or Jack Daniels Old No. 7, is left alone. The first version of
   this rule held every name containing a digit, 2,645 names across 181 venues,
   and was thrown out for exactly that reason.
4. **Prose rule.** A dish line is a name and a price. Two or more function words
   in one name means a description ran together with its dish: "Served with
   granola, nuts and seasonal fresh", "estates of Darjeeling that are plucked
   with". Identified 232 rows. Two of them are real dishes, "FRUITS OF THE SEA"
   and "REST OF THE WORLD - RED WINE", and they are on the review list rather
   than in the menu, which is the cost of the rule stated plainly.
5. **Venue-name and section-title match.** A name matching its own venue, or its
   block heading, is a heading that leaked in. This guard is inert on Delhi: it
   found zero rows, because our section field holds coarse API labels, Food
   8,827 rows, Bar 5,710, Beverages 2,724, and never the printed block headings
   the page shows.

## What is not caught

**The rupee sign read as a leading 3.** This is its own named shape, the same
failure as the bar pass's fused prices: the page prints 395 and the row stores
3395, the page prints 345 and the row stores 3345. It is caught only against the
page, never auto-corrected, because a four-digit price is sometimes real. A
3,200 bottle of wine exists.

**Triage for it, not a rule.** A four-digit price in the 3000 to 3999 band
sitting in a block of three-digit prices is the fingerprint. On Delhi's 50 newly
read venues, 22 carry it: Farmer's Basket 13 such prices, Guppy 14, Indian
Accent 12, Themis Barbecue 3, Nanking 2, and single ones at Kylin, Olive Garden,
Karigari, Wok In The Clouds, Kofuku, K3 and others. Those 22 are the venues to
read first; the band says where to look, the page says what is true.

**Printed block headings.** CHAATS, SOUPS & SALADS, ESPRESSO BAR: a heading
printed on the page in the same column as the dishes can still be stored as a
dish. No rule we have catches it. The heading reader that could read them off
the page image is not wired into the merge, deliberately: it would be machinery
for a handful of rows, and the page read is already the final gate before a
venue ships.

**Letter gibberish without a digit.** "aaa he Burmese Pepper Soup", "Recon ae
Drees hh hea eee" pass every rule above. A vowel heuristic was tried and
rejected: it flagged 8 dishes city-wide and missed both examples. The corpus
check below is the working answer.

**A stored menu that belongs to another business.** Every row in it is internally
consistent: names are words, prices sit in the right band, no glyph is fused, no
name wraps, no description runs on. Wrap repair, glyph fixing, the price band and
the plausibility pass all pass it, because there is nothing wrong with the rows.
What is wrong is the venue. Cafe Saka, Delhi, stored 182 rows of tandoori and
kebab dishes against a continental cafe deck; Wafflesome, Delhi, stored a
tea-house list naming Music & Mountains and Waverly Convent teas against a waffle
shop. Neither is in the duplicate-menu clusters, so the corpus does not hold the
same menu twice - a wrong deck was attached to the venue. The only test that
catches it is identity, and identity has to be read: the venue's own name, logo,
address or phone on the deck itself. A similarity score over OCR text is not that
test, because the decks that OCR worst (white type on black, photo layouts) score
lowest whether or not the menu is theirs.

## The corpus check

`/tmp/menu/vocabcheck.py <city>` builds its vocabulary from every stored dish
name in the atlas, currently 25,149 words, and flags a name with two or more
long words that appear nowhere in it. Delhi: 72 of 17,703 flagged. About a
quarter of those are real words or real foreign dish names, "CHARKHA MUSEUM",
"Dabeli Patakha Wheels", which is the false-flag rate to expect while the corpus
is still growing; those words will appear in other venues' menus as more cities
are read. It is a review flag, never a block, and it is not tuned on one city.

## After the guards

Delhi: 214 eat rows with a menu, 17,471 dishes, 692 names held across 149
venues. The 232-row drop from 17,703 is the prose rule doing its job, at a cost
of 2 real dishes now on the review list.

Every venue still has to pass the page gate before it ships: read at least one
of its pages as an image, match a run of dishes and prices exactly, and leave
the venue empty if any price in its read is fused. Fewer venues with a page read
is worth more than more venues with a guess.

## Four causes of a wrong price, kept apart

A wrong price in a menu is not one thing. Four causes are known, and only the
first is a glyph problem:

1. **The rupee sign read as a leading digit.** Page prints 395, row stores 3395.
   Read as 3, %, 7 or 2 depending on size. No text layer exists to fall back on
   (District serves page images only), and re-OCR at three times scale does not
   fix it.
2. **A genuine price.** Indian Accent's Johnnie Walker Blue at 3150 and Guppy's
   Villa Sandi Prosecco at 3700 are real, page-verified. Nanking's Steam Boat at
   3000 is a real hot pot.
3. **A second price column fused with the rupee column.** K3, Delhi, prints INR
   and Bonvoy Points side by side: 1199 / 3450, 1499 / 4314, 1599 / 4602. The
   stored row for XO Scallop and Asparagus reads 3699, which is neither the INR
   price nor the points value. A loyalty-points, second-currency or per-portion
   column will do this, and the currency-fused signature will flag it as a glyph
   problem when it is layout.

4. **A wrapped name, which shifts every price below it up one line.** A dish name that
   wraps onto a second line comes back as two rows, and each half takes the price of the
   line it landed on, so the second half carries the next line's price and the whole column
   below the wrap sits one dish out. It is not a glyph problem and it does not stay inside
   the 3000-3999 band, which is why the band does not find it: a wrapped name can put 795
   on a row whose own printed price is 945 and leave 945 nowhere. Cé La Vie, Delhi, is the
   worked case. The row reads "R725, R795 TIKKA MAKHANI" at 2795, and the row under it,
   "R945 Cuny Leaves, Malabar Paratha", sits at 795 - exactly the 795 printed in the row
   above's name. So the printed price that survived inside the name field is that row's own
   price, and the price column beside it belongs to the neighbouring line. The same shift
   shows at Daisy Mae (Classic Caesar Salad R475 stored at 575), Indy by Qla (Vegetarian
   INR 1125 stored at 1195) and Deja Brew (a name carrying 1,039 stored at 929).
   The finder that locates it is a name carrying a price token (R725, INR 1125, 1,039) or a
   name opening with a conjunction, which is the wrapped tail of the dish above. Neither is
   auto-corrected from the name alone when the name and the column disagree with no printed
   token to settle it: that row goes to review with both numbers.

The signature finds all three of the first causes. The page read is the only thing that
says which, and a printed price inside the name field is the one piece of evidence that
settles cause 4 without a page.

## Three rules the repair lane added on 29 December

**A legend is decoded against the venue's own key, never the common convention.**
Flow Brew & Dine's green leaf means vegan, not vegetarian, and that menu has no
plain-vegetarian icon at all. Reading it as the usual green square would have
marked a vegan dish vegetarian and a vegetarian reader would have trusted it.

**The block, not the number, tells you what a price is.** Twelve wine bottles at
3250 to 3850 sit correctly inside a wine block; the same four figures in a food
block are a fused glyph or a mis-read column. No price-band shortcut is safe,
which is why the band decides nothing on its own.

**Check page resolution before trusting a rebuild.** Nanking's 19 rows out of 126
came from reading pages that had been served at a smaller size than the deck, and
Nanking's pages stay 650 by 720 whatever is asked of them - the same nine rows at
q=90&w=1400, at a larger file size.

Page size varies per page, not per venue. Some assets serve at 2500 or more with a
quality and width parameter and some do not move at all. And where a page does
serve large, the parser reads more of it but still fuses portion prefixes and
loses names, so a large fetch improves a read without making it a read.

Olive Garden's page 8 at 2554 by 4504 unmasked returns twelve rows: six of the
page's eleven printed prices correct, five missed including both Calamari
portions, and one invented - 70680, fused out of the printed "Full portion 995
Half portion 695". A number that could not exist, produced from a page that was
perfectly legible.

So resolution is necessary and not sufficient, the mask alone does not fix it,
and the eye remains the only certifying instrument. What a large fetch buys is a
legible page for a person to read, which matters because Kofuku's pages run as
small as 490 pixels. A low row count is a fact about that page's pixels, not a
small menu, and it is not a bug to fix.
The signature finds all three. The page read is the only thing that says which.

## A fourth cause: the veg icon run read as a number

Olive Garden, Delhi, page 8. The stored row reads Calamari 3000; the page prints
Calamari 995 full / 695 half. The same page's OCR reads "Bruschetta SOO" and
"Fritto Misto 3O@", so what produced 3000 was not the price at all: it was the
coloured veg and non-veg icon block printed after each dish name, read as digits,
with the real price further right and lost.

This is the same family as the rupee sign read as a leading digit - a symbol
becoming a number - but it is not the same fix. The rupee case needs a digit rule
on a glyph in front of the price; this one needs the icon block masked before OCR,
because the icon sits between the name and the price and the price is what gets
dropped.

Four causes, four fixes:

1. rupee sign read as a leading digit    digit rule at the price
2. a genuine four-digit price            nothing, it is right
3. a second price column fused with INR  pick the rupee column
4. an icon run read as the price         mask the icon block before OCR

## The fifth cause: a menu that is not this venue's current menu

The four causes above are all ways for a stored price or name to be wrong inside a
menu that is the venue's own. The fifth is different in kind: the stored menu is
someone else's, so no repair inside it can be right.

How to tell, and what not to trust:

- **Not a similarity threshold.** A screen was run over all 87 of Delhi's candidate
  venues, OCRing up to four pages of each deck and scoring every stored row against
  every printed name. Under a 0.70 line 25 venues looked like their own menu and 4
  looked foreign, but the line separates decks that OCR well from decks that do not:
  Wafflesome is foreign and scored 0.50 because its white-on-black pages gave OCR 8
  names for 70 rows, and venues that are certainly their own score from 0.93 to 1.00
  with no case in between. Cafe Amudham is the worked example: 0.60 over its whole
  two-page deck, and the deck, read, is a South Indian card under the venue's own
  peacock logo while its 71 stored rows are a European brunch list - sourdough
  toasts, omelette, penne alfredo - so the header above says "not this venue's
  current menu" rather than another business's, because the rows cannot tell an
  old menu of this venue from a stranger's and the fix is the same either way.
- **The usable signal is binary, not a score.** One stored row matching a printed
  name at 0.90 or better anywhere in the deck means the menu is the venue's. Zero
  matches at 0.70 across the whole deck, with the deck's text read, means it is
  not. Anything between the two is unread, not foreign. A partial deck can never
  produce a foreign verdict: if the deck was not read to its end, zero matches is
  unread, not foreign.
- **A screen that can only clear, never condemn.** The two-page screen over 44
  venues cleared none of them, and the reason was the reading, not the menus:
  thirteen of those decks gave OCR no printed name at all, so "shares nothing
  with the stored rows" is what the reader sees whether the menu is the venue's
  or a stranger's. A test whose only possible verdict is a pass has to be read
  that way, and a deck with no printed name is unread, not foreign.
- **The verdict comes from the deck's identity, read by eye.** The name, logo,
  address or phone printed on the deck, recorded in the patch before any
  replacement. A foreign stored menu plus an unread deck is two unknowns.
- **Then replace, never repair.** A foreign stored menu has no rows worth
  reconciling: every stored row is retired with its nearest printed name and the
  similarity, and the patch header says the stored list was another business's.

## A key whitelist is a guard, not a formatting check (30 December)

Every applier refuses a patch row carrying a key it does not consume. That reads like
tidiness and it is not: on 30 December a marks-only patch - city, venue, four rows of diet
marks and names - was offered to the venue-menu applier, which found the right row, printed
"stored items 278", and would have replaced a 278-item menu with those four rows. The only
thing that stopped it was the whitelist refusing six keys it had never seen.

So: a key whitelist stops a patch being read as a whole-document replacement, and it is
load-bearing wherever an applier writes a document rather than a field. Keep it strict, and
when a new patch shape arrives, write the applier for that shape rather than widening the
keys of one that writes something bigger.

The order matters too: that applier read the row and reported what it held before it
decided. An applier that refuses before reading cannot tell you what it would have
destroyed.
