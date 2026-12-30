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

**A colour is never a mark on its own.** An icon becomes a veg mark only when the
page's own legend or its section headings say what it means, and where a page
explains its marks in words, the words win. A mark we cannot name is not a mark.
Two cases from 29 December 2026, one an anecdote and one a rule:

- The Big Chill, Noida: the dessert pages print red and green dots, and a printed
  sentence on the page defines them as egg and eggless. The icon pass read the red
  dot as a veg mark and wrote 26 dessert rows as non-veg - every one a dessert the
  reader can eat, marked in a way that tells him not to.
- Cafe Delhi Heights, Janakpuri: the pages are printed on red and pink panels and
  the same sampler read the panel as a red icon, marking almost the whole deck
  non-veg. Its foot legend is an allergen and nutrition set - Gluten, Dairy, Soy,
  Spicy, Nuts, Fish, Power House - not a veg legend at all, so the deck has no
  printed diet mark anywhere and every row takes a derived one.

The rule stays: a green block is veg, a red block is non-veg, two icons mean the
dish is offered both ways and stays unknown, and no clear colour block stays
unknown. Where an icon is printed, the icon decides and a derived reading never
overwrites it. Where the venue prints no icon at all, the derivation rule under
"Rules that are not negotiable" applies, records `veg_source: guessed`, and the
app draws that mark as our reading rather than as the kitchen's claim. This
paragraph used to say a dish is never marked veg from its name; that was
superseded on 29 December when the derivation rule was measured, and leaving
both sentences in the same document is how one lane ships empty marks while the
lane next door ships derived ones.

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

**A coloured background, and a deck the parser cannot be trusted on.** Where the
page is printed on a saturated panel, the mark sampler reads the panel and every
mark it returns is worthless; where the parser also returns far fewer rows than
the page visibly holds, the deck is unread rather than partially read. Cafe Delhi
Heights is both: 20 pages gave 61 rows against several hundred printed, and the
marks were almost all non-veg. A deck in that state should refuse to produce a
patch rather than produce one, and the guard is `tools/ocr_guard.py` - it drops
every mark on a page whose background is more than half saturated, and refuses a
page whose row count falls below one row per 400 characters of OCR text (that
deck's page 3 carries 3,364 characters and five rows). Where the guard cannot
decide, the judgement is a person's: row count against what the pages visibly
hold.

**What a guard sweep does and does not certify.** Running the guard over the page
images reads each deck fresh, and a fresh read returns far fewer rows than the
shipped menu holds - Rooh gives 15 rows over 10 pages against 224 shipped items,
because the shipped menu came from a fuller read than the reader alone gives. So a
sweep says whether the reader can read the deck; it does not say whether the
shipped menu is right. The shipped menus were checked the other way, venue by
venue: read the deck's own identity, then compare the rows against it. Measured on
Delhi and Gurgaon on 29 December, the sweep's distribution runs 42 to 189
characters of OCR text per row against a threshold of 400, so the threshold is a
floor with no deck near it rather than a line drawn through the data - and that is
the useful thing it establishes: the guard will not condemn working decks.

Illustrated poster menus are beyond it. The Big Chill Noida prints its burgers
page as decorative script on a painted background and tesseract returns one
mangled row for thirteen dishes. Those venues are reported, not half-written.

## Rules that are not negotiable

- Re-read the venue. Do not try to repair stored names with regexes: no regex
  recovers letters the parser never captured.
- Run the parser on the page images, never on a stored name.
- Never store a name that still fails the sanity check. A venue that cannot be
  read cleanly stays as it is and is reported, rather than half-written.
- The veg mark comes first from the printed icon. Where the icon is a colour
  block it can be read; where it is monochrome the mark stays unknown. Never
  overwrite a printed mark with a reading.
- Where a venue prints no icon at all, the mark is derived from the dish name
  and marked `veg_source: guessed`, so the app draws it as our reading and not
  as the kitchen's claim. The rule, ruled 29 Dec 2026, replaces the older
  "do not infer veg from paneer, soya or tofu":

  * a printed `veg` / `non-veg` / `n-veg` word in the name outranks everything
  * a meat, fish or seafood word marks non-veg - chicken, murgh, mutton, lamb,
    gosht, keema, prawn, fish, seabass, crab, pork, beef, bacon, ham, anchovy,
    squid, calamari, duck, sausage, steak, mince
  * an egg word, or an omelette, marks egg - kept apart from veg and non-veg,
    because he eats eggs
  * a strong veg word marks veg - paneer, dal, aloo, gobi, mushroom, spinach,
    palak, tofu, soya, rajma, chana, bhindi, baingan, kadhi
  * a weak one - cheese, cream, corn, curd, makhani - marks veg only when the
    dish is not an ambiguous form
  * the ambiguous forms are pasta, pizza, burger, sandwich, wrap, roll, soup,
    salad, noodles, ramen, risotto, toast, omelette, maggi, quesadilla, taco,
    sushi, dim sum, fried rice, manchurian. A dish that is one of those and
    carries no meat word and no strong veg word is unknown, because the stock
    and the cheese are the question. `Paneer Tikka Pizza` is veg; `Penne
    Alfredo` is unknown
  * neither leaves it unknown, and unknown stays unknown
  * `eggplant`, `eggless`, `brinjal` and `aubergine` are not egg words, and
    `goat cheese` and `cottage cheese steak` are not meat

  Measured on the 1,293 stored rows whose marks a menu actually printed:

  | rule | marked | right of those | non-veg dish marked veg |
  |------|--------|----------------|--------------------------|
  | meat / veg words | 893 (69%) | 869 (97.3%) | 16 (1.80% of marks) |
  | + the ambiguous forms as written | 891 (69%) | 870 (97.6%) | 16 (1.80%) |
  | + omelette as egg, weak veg word losing to an ambiguous form | 876 (68%) | 860 (98.2%) | 10 (1.14%) |

  The ambiguous list on its own changed nothing, because every one of the 16
  bad rows also carried a veg word and the veg word outranked the form. What
  moved the number was making an omelette an egg dish and letting an ambiguous
  form outrank a weak veg word. Nine of the ten that remain are desserts at one
  Noida venue - cheesecakes, waffles, a tiramisu - printed non-veg, which reads
  as the venue's own mark being wrong rather than the rule's; the tenth is a
  mushroom pasta a venue prints non-veg as a house rule.
- **Dish-name overlap is not a signature of a shared import.** Measured over
  Delhi's 87 candidate venues on 29 Dec 2026: 708 pairs share three or more exact
  dish names, and 20 venues form one cluster at fifteen shared names or more. None
  of it indicates a shared import. Lord Of The Drinks and PCO share 32 rows and 28
  of them are one or two words - aperol, bacardi black, belvedere, bombay sapphire,
  breezer, budweiser, campari, corona, diet coke, ginger ale, glenfiddich, grey
  goose, classic liit. A bar's stock list is near-interchangeable across venues, so
  overlap at that level measures the vocabulary of Delhi bars, not ownership. The
  same test run on breakfast dishes found no cluster at all: shakshuka in one
  venue, overnight oats and full English in one, muesli in two, Turkish eggs in
  three, against sourdough in 13, pancake in 13 and omelette in 12. Taking either
  result as a signature would have condemned twenty venues on the strength of a
  spirits list and the damage would have looked like diligence.
- **For a venue whose menu is mostly commodity items the rows cannot say whose
  menu it is.** A bar, a coffee chain, a dessert parlour: the rows are the same
  rows whoever printed them. Identity has to come from the deck - the venue's own
  name or logo on the page - recorded as `deck_owner` before any comparison. This
  is how Cafe Saka (182 tandoori rows under a continental deck), Wafflesome (a
  tea-house list under a waffle shop) and Cafe Amudham (a European brunch list
  under a South Indian card) were each caught.
- **Is this deck this venue's? Answer it before any dish is compared.** The test
  is the first two pages, not the first: Cafe Delhi Heights prints "cafe Delhi
  Heights" across the top of page two, and page one is an unbranded Red Bull and
  Pepsi energy-and-RTD page with no venue name on it at all, so a page-one test
  would have failed a venue that passes. A page that prints only dishes and no
  name is not a failure either - YouMee's deck carries no venue name on its food
  pages and is its own menu. What settles identity is the venue's own name or a
  recognisable logo anywhere in the first two pages, recorded per venue as
  `deck_owner` before anything is compared. Where no name or logo is printed at
  all, identity comes from the district page the deck came from and is recorded
  as such rather than asserted.

Two worked examples of the derivation rule deciding rather than a list firing.
Coffee Island's "Islander Masala Omelette" and its two egg-toast rows come out
egg - not veg and not non-veg - which is the third value doing its job for a
reader who eats eggs. Wafflesome's "Cheese Cake Slice" comes out veg on the weak
word alone, with no meat word anywhere in the name.

A low derivation count is not an incomplete one. Cafe Saka keeps 106 of its 156
rows empty after the derivation because they are coffee, frappe, iced tea and
juice rows, where neither list applies and marking anything would be inventing;
Cafe De Flora derives one row of its 145, garlic bread with cheese, and leaves
the other 62 empty for the same reason. Reading 106 empty rows as a job half done
is how a reader ends up inventing marks for drinks.

- A page can carry more than one mark system at once, and each has to be read
  separately. The Big Chill prints dots for egg content, a circled symbol for
  alcohol, and printed headings for veg, all on one card. Reading a dot as a
  veg mark where the page's own sentence defines it as egg wrote 26 desserts
  as non-veg - an error in the direction that tells a vegetarian not to eat
  something he can.
- An icon is a veg mark only when the page's legend or its section headings
  say so. Where a page explains its marks in words, the words win, exactly as
  a printed price beats a badge.
- A mark we cannot name is not a mark. If a page prints a symbol and nothing
  on the page says what it means, the row is unknown, and the unknown is
  recorded with the symbol described so the next reader knows why it stayed
  unmarked.
- Find the page by a dish name, never by position. Take a dish whose mark
  you are checking, find the page whose text carries that name, and read that
  page. Picking a page by number lands on covers, logo panels and drinks
  lists, which carry no marks at all - the same waste that cost two lanes a
  fetch each tonight. The stored rows carry a page tag and the cached page
  text gives the lookup.
- Before accepting a mark, ask whether the deck uses both symbols and whether
  the proportions are plausible for the venue. A mark that appears on every
  row is not telling you anything - that is the Cafe Delhi Heights failure,
  where a coloured panel was read as an icon and the whole deck came out
  non-veg.
- A square is the FSSAI veg / non-veg mark and needs no legend in India: green
  square for veg, brown or red square for non-veg. Where a row's mark comes
  from that convention the basis says so, naming the convention rather than a
  venue legend. Anything else - a bare dot, a letter, a coloured circle - needs
  a legend on the deck, and without one the row is unknown with the symbol
  described.
**Comparing a name to a page title: whole name first, tokens last.** A matcher
that reaches for tokens first produces false contradictions in the direction that
looks diligent. Four Mumbai rows out of 365 failed that way on 29 December and all
four were sound: "Pa Pa Ya" has no token longer than two letters, "Torii by Gauri
Khan" sits under a title of "Torii", "Carnival By Tresind" against "Carnival By
Trèsind" differed only by an accent, and "OT's Cafe & Bar" differed only by its
apostrophe. So the order is: fold the accents, normalise ampersands to "and" and
drop apostrophes, compare the whole name against the title, and only then compare
tokens of four letters or more. A title that is nothing but the platform's own name
- "Google Maps", "Zomato", "Swiggy", "District" - is unconfirmable, not a
contradiction, because it says nothing about the venue either way. A contradiction
is a title that names a different business: Gurgaon row 179, "Reflex - Bar,
Brewery, Dining", whose own district page now serves "Porche Brewpub | Sector 66".

**A listing page is a pointer, not an identity, so a confirmation has to be
re-tested.** On 29 December 2026 the district page for Reflex - Bar, Brewery,
Dining at Sector 50 began serving Porche Brewpub at Sector 66: same URL, another
business, and the menu on our row had silently become someone else's. In a random
sample of 221 district-linked live menus that was 1 case, 0.5 per cent. That rate
is why `tools/menu_basis_recheck.py` exists and why it runs on a cadence -
quarterly to start - over every row whose basis is a listing page's title. It
writes what no longer matches to `tools/menu/basis-review-queue.json` and changes
nothing itself: a person reads the queue, because a title that has changed may mean
a closed venue, a repointed page or a wrong row, and only a person can tell those
apart. The 0.5 per cent is the figure that justifies the cadence and it will move,
so it is recorded with its date rather than as a fact about the corpus.

A row whose link is a google listing is unconfirmable by this test and is recorded
that way - tested, and the page cannot answer - rather than skipped. On 29 December
that was paris 39, dubai 35 and singapore 23, every one of them a page whose title
is only "Google Maps".

**Why the fetcher must record the page, and why better name matching cannot
replace it.** Read across all 155 unfetched menu files on 29 December: 43 print
the venue's own name on their pages, 69 print dishes and no business name at all,
42 have no deck to read, and 1 prints another business. So for most of them
identity can only come from provenance - which page the deck was fetched from -
and provenance is exactly what those files do not record, because the applier wrote
items from the fields it knew and `page_url` was not among them. That is not a
matcher problem and it does not get solved by a cleverer name test: a deck that
prints no name has no name to match. It is why `tools/apply_venue_menu.py` now
refuses to write an item without a `page_url` or `page_id`, why
`tools/menu_sources_gate.py` fails the build on a new file that carries neither,
and why the 42 files whose page no longer serves a deck sit at 0 in
`tools/menu/reread-queue.json` rather than live with a menu nobody can re-read.

- A patch keys on a stable identifier - the venue's link, or its name resolved
  against the city file at build time - and never on a row index. Row indices
  move every time a venue is inserted, dropped or moved between files, and a
  patch that addresses rows by position lands on whatever venue now holds that
  position. The 27-29 Dec veg and egg passes are the worked example: their 169
  Delhi entries were keyed by index, and two days later not one of those
  indices held the same venue - the file's 271 was Anardana, while 271 in the
  live file is Cafe De Flora. Applied, it would have written Anardana's menu
  onto Cafe De Flora's row and done the same 168 more times. The same files
  also said "every veg_source is guessed", which would have overwritten the
  printed marks at every venue that prints a real symbol.
- A patch that misdescribes itself is worse than a patch that is late. Those
  files carried the note "dish set identical to live" and, by name, 315 of
  their venues no longer matched the live dish set - the note was true when it
  was written and the corpus moved underneath it. State what a patch was built
  against, with the commit, so the next reader can tell staleness from a lie.
- Run `tools/menu_swap_check.py` over the city files. A swap is a menu on the
  wrong venue's row: both menus valid, both venues valid, only the pairing
  wrong, so no other check sees it. The signature is two venues of different
  brands in one city sharing a dish set at 0.7 or more, usually at the same
  index or one apart. Brand families are reported separately - a chain shares
  its menu legitimately - and the check reports rather than fails a build.
- A pair is not a fix. Read each venue's own deck before changing either row,
  then replace from the deck and retire the wrong rows with a note naming what
  they were. Chianti and Burma Burma are the worked example: the 19 stored
  rows are Chianti's white wine list, printed on Chianti's own page 1, sitting
  on Burma Burma's row - a teetotal Burmese restaurant with a wine list.
- One page load per venue is expected. Correct beats fast.
- The third failure mode, named 30 December: a list that was published once and
  has since been withdrawn, sitting on two venues that never had it. Esak and
  KANDY Rooftop Cafe, delhi 306 and 308, stored the same 19 rows word for word -
  a festive and winter list - and not one of the 19 appears on either venue's own
  deck. So it is not a swap (neither menu belongs to the other venue) and it is
  not one venue wearing another's (both are wrong in the same way). The swap check
  will keep flagging pairs like this, and the answer for such a pair is that both
  are stale: read each deck, replace from it, retire the shared rows with a note
  naming what they were. Do not assume the flagged pair is a swap just because the
  signature matches.


## Facts a page prints that are not the dish or its price

`tools/apply_venue_menu.py` carries five more per-row facts onto the item, verbatim
from the patch, and refuses a patch row carrying any other key:

- `price_alts` - a list of `{"label", "price"}`, for a page that prints a named
  alternative: half portion, tea by cup, pot and pack, a cooler by glass and
  pitcher. Never a guessed portion; only what the page names.
- `price_flag` - a short string where one price stands above a group of rows rather
  than beside each one.
- `jain`, `vegan`, `gluten_free` - the printed letters, as booleans. J is Jain-able,
  V is vegan, and gluten free is a word with a badge; all three are the page's own
  claim, not our reading, so they are stored as printed rather than as `veg_source`.
- `price_layout` - how the page laid its prices out, from a closed set: `single`,
  `two_column_portion` (full and half, or any other portion column), or
  `section_header`. A portion column gets `two_column_portion`; it is never recorded
  as something nearly true such as a container shape. A value outside the set is
  refused rather than stored.

The vocabulary itself lives in `tools/menurow.py` as `LAYOUTS` and
`PATCH_LAYOUTS`, and both `tools/apply_venue_menu.py` and `tools/menu/mergegate.py`
import it. They used to hold separate copies of the same enum: adding
`two_column_portion` to the applier left the gate refusing it as unknown, which is
the same fault as two counts disagreeing on one page - one fact stored twice. If
another copy of any enum in this toolset turns up, collapse it into the one source
rather than editing both.

These survive a reissue through `tools/menurow.py`'s `merge_item`, which carries
every key the patch does not mention. The render does not draw them yet; storing
them now keeps the page's facts from being lost while the drawing is built.

## A read record is not a patch

`tools/apply_venue_menu.py` writes `tools/menu/pagereads/<city>/<slug>.json` when it
applies, and that file is what `tools/menu/mergegate.py` reads next time. Until
30 December the applier wrote the patch object there verbatim, which meant a patch
had to carry the gate's own evidence fields - `layout`, `images`, `dishes_matched` -
or applying it wrote a record the gate would then refuse. That is backwards: a page
read is a record of what was seen and a patch is a change, and it only worked while
every patch happened to carry the record.

The applier now derives that evidence from the rows it just built: the page images
are the distinct `page_url` values, the count is the row count, and the layout is the
set of `price_layout` values on the rows - one value if they agree, `mixed` if they do
not, and never a claim about every page when the pages differ. Anything the patch
states itself is kept. A patch therefore no longer has to carry the gate's fields.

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

## A menu that does not exist at origin: the same patch shape

A venue with no `data/menus/<city>/<row>.json` at origin needs no special patch
type. The applier keys on the venue name, creates the menu file if it is absent,
and writes the row's own copy in the same commit. In the patch, the only
difference is that `stored_menu_reconciliation` carries zeros: `stored_rows` 0,
`matched` 0, `corrected` 0, `retired` 0, `entries` [].

The patch object:

    {
      "patch_type": "venue_menu_repair",
      "city": "<lowercase slug naming data/cities/<city>.json>",
      "venue": "<the row's name exactly as stored>",
      "venue_key": {"name": ..., "index": <int or null>, "city_file": ...,
                    "source_commit": ..., "read_at": ..., "menu_source": ...,
                    "link": ...},
      "coverage": {"pages_in_deck": .., "pages_read": .., "pages_with_rows": ..,
                   "row_count": .., "rows_by_section": {"Food": .., "Beverages": ..},
                   "rows_in_patch": .., "rows_excluded_as_seasonal": 0,
                   "rows_landing_in_city_file": .., "rows_in_stored_menu": 0,
                   "rows_in_deck": .., "note": "..."},
      "rows": [ {dish, name, printed_name, price, currency, veg, veg_source,
                 veg_basis, sec, page_index, page_id, page_url}, ... ],
      "stored_menu_reconciliation": {...},
      "duplicate_check": {...}, "glyph_checks": {...},
      "name_provenance": "...", "bar_layout": {...}, "notes": [...]
    }

`rows[]`, per printed dish:

- `dish` and `name` and `printed_name`: the name as printed on the page.
- `price`: an integer, no currency symbol, no thousands separator.
- `currency`: `"INR"` (the menu file stores it per item).
- `veg`: `veg`, `non-veg`, `egg`, or `unknown`.
- `veg_source`: `printed` when the page prints a mark, `none` when it prints
  none, `guessed` only if something was inferred - and a guessed mark must never
  be shipped as printed.
- `veg_basis`: the sentence that shows the evidence, page and printed context.
- `sec`: `Food` or `Beverages`. `page_index`: 1-based. `page_id`, `page_url` as read.

Two writes, one commit:

1. `data/menus/<city>/<row index>.json` - a JSON array of
   `{item, dish, price, currency, veg, veg_source, sec, page}`, one object per
   dish, `item` and `dish` both the printed name, serialised with
   `json.dumps(items, ensure_ascii=False, indent=0)` plus a newline. That is the
   shape the existing menu files carry.
2. The city row: `row.menu` = the same array, `row.menu_marks` =
   `{"printed": n, "guessed": n, "unknown": n}` counted from the rows written,
   `row.menu_checked` = the read date, `row.has_menu` = 1.

Why both, from the app rather than from habit: `app.js` fetches
`data/menus/<slug>/<i>.json` for a row, and it uses the row's own menu when that
is already an array (`row.has_menu && !Array.isArray(row.menu)`). The file serves
anything that reads the file; the inline copy is what the page renders. A row
with one and not the other renders differently depending on which path reads it.

Identity is the exact name. `venue_key.index` may be null and is only a hint -
the applier matches by name and refuses when the name matches zero rows or more
than one. `tools/apply_venue_menu.py <patch.json> [--apply]` does the whole
thing, and the commit goes through `tools/safe_commit.sh`, whose message states
the items written and the marks read back from the file.

## The fourth case: a menu that belongs to no venue at all

Three cases were already on record for a stored menu that has to go - the venue's own card
read badly, a card that belongs to another venue in the tree (`collision`, with
`collision_owner` naming it), and a scope retirement where the card is right but the rows
fall outside what is stored. The fourth case has no owner to name.

Pa Pa Ya, Delhi row 400, is the case. Its 59 stored rows were a multi-cuisine card - pizza,
pasta and risotto, mezze and tandoori platters, Punjabi and Mughlai mains, a coffee-shop
drinks list, several names carrying OCR debris - and not one of them appears on the venue's
own current 23-page deck at any price or under any variant. The deck is a modern Asian
bistro card: sushi maki, sashimi and nigiri, dim sum, ramen, stone bowls, a bar and three
chef's-menu pages. Sixteen distinctive stored names were then checked across all 1,592 city
files: they turn up at many unrelated venues, the best single match covering 6 of 56, and
neither of the other two Pa Pa Ya rows holds the list either. So the card is nobody's.

`retirement_kind` reads `foreign_menu` and `collision_owner` stays null, because naming an
owner would be a guess. The reason on every row says what was compared and what was found,
and the note lists the closest candidates rather than pretending there were none. The venue
is then rebuilt from its own deck in the same patch, so the retire and the replace land
together: a foreign menu is retired only when there is a real one to put in its place.

## Two standards for a diet mark (30 December)

The statutory marks - the green filled dot for vegetarian and the brown triangle for
non-vegetarian - are printed evidence even when the card carries no legend naming them,
because Indian food regulation defines them. Any other coloured bullet is a house mark and
needs the card's own words before it means anything; that is the Di Ghent rule of this
morning. Two different marks, two different standards: the statutory pair is read from the
dot itself, a house mark is read from the legend.
