# Menu fragments: one key, and the build writes them

A venue's menu lives in two places: `row.menu` in the city file, and
`data/menus/<city>/<i>.json`, which is what the app actually fetches.

The app fetches by position. `loadMenu(slug, i)` asks for
`data/menus/<slug>/<i>.json` where `i` is the row's index in the city file, and it
is called only for a row that has `has_menu` and no `row.menu` array. So the file
name is the row's position, and nothing else.

That makes the pair fragile: any delete above a menu row shifts every later row
one place and leaves the fragments naming the venues above the ones on screen.
Mumbai lost one row to the geography pass after its fragments were written and
341 of 344 files ended up one place early, with nothing warning.

So the build derives them. `sync_menu_files()` in build_index.py writes every
fragment from the row at that position on every run, including the run where no
input changed; it adds what is missing, removes files no row claims, and keeps
each file's existing style. `build_index.py --verify` fails when a fragment
disagrees with its row.

## row.i is not the key

Rows carry an `i` field, and it is not the position: on thousands of rows it
differs, and on bengaluru every row differs. It is a source index, the loader
never reads it, and keying the files by it would 404 every row that falls back to
the file. A re-key to `i` is a paired change - the loader and the writer together,
in one patch, with the fallback path proven on a row where the two disagree - not
a fix to the files alone.

## A row with has_menu and no array

Some rows carry `has_menu` and no `menu` array; the file at their position is
their only menu. Nothing in the tree can rebuild those, so the build counts them
and leaves them alone. If one of them ever reads wrong on screen, the fix is a
re-read of that venue's menu, not a regeneration.
