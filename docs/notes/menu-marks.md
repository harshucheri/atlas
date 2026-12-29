# Veg marks: what a mark is allowed to rest on

## A printed mark supersedes a guessed one

A row's `veg_source` says what the mark rests on. Three values matter:

- `printed` - the page prints a Veg label on the same line as the dish, and the price matches the
  row's stored price. This is evidence.
- `guessed` - inferred from the menu's layout, section or neighbours. This is a guess.
- `""` / unknown - nothing is known, and the row says so rather than showing a mark.

When a later read finds printed evidence for a row that currently carries a guess, the printed mark
wins and the row's source moves from `guessed` to `printed`. It is a change of provenance on the same
row, not an added row: `menu_marks` moves one from guessed to printed and the totals stay the same.
Applied 2026-12-29 on MISU (bengaluru): "Stir Fried Chinese Greens" went from guessed to printed
alongside the nine rows that were unknown.

The reverse never happens: a guess never overwrites a printed mark, and a colour never certifies
anything on its own. This menu template uses a green Gluten-Free dot in the same legend as the green
Veg dot, so a dot-only reader marked 22 rows where the printed text supported 10. A patch that marks
rows without the printed "(Veg ...)" text on the same line is refused and reported.

## Not hours

Two different facts, both written as no-table with their own note: a page that publishes no weekday
schedule at all, and a page whose table comes back with every day empty. Neither is a closure, and
neither is hours.

## Egg is a third value, not a shade of veg

India marks egg as its own category, and FSSAI prints a third square for it beside
the veg and non-veg ones. Until 30 December the row vocabulary had no field for it,
so the fact went into a basis string: six whiskey sour rows on The Piano Man's
gurgaon deck print an egg white in their ingredient line and carried it in prose,
where nothing can count it and no filter can use it.

The field is `egg`, a boolean beside `jain`, `vegan` and `gluten_free`, and it means
what those mean: the page's own claim. `egg: true` where the page prints egg, and no
key at all where the page does not say - never `false` for "we did not see it",
because a row that says nothing and a row that says no are different facts. The
applier consumes it, checks it is a boolean like the other flags, and carries it
onto the item; a patch that carries an `egg` value of anything else is refused with
the row and field named.

The six whiskey sour rows on that deck still carry the fact in prose: the field
landed with the patch that rebuilt the venue, and the rows are reissued with it
rather than hand-edited here.
