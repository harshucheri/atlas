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
