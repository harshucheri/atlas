# Writing a patch into a city file

## Prove the change row by row, not by the diff

`git diff --stat` on a city file is a poor check. A correct patch can produce a
six-figure diff and a wrong one can produce a small one.

Suppressing 62 menus on 29 December 2026 removed 183,000 lines and added
136,000, because every stored menu is hundreds to thousands of lines in these
indent-1 files. The first reading of that number was "layout churn" and it was
wrong: a load-and-dump round trip of the same file is byte-identical, so
nothing sorts or rebuilds the rows.

The check that settles it: parse `HEAD:data/cities/<city>.json` and the working
copy, then compare row by row. Every row that is not a target must be identical
once serialised with `sort_keys=True`, and every target must differ only in the
fields the patch names. Print a count of problems; it must be zero.

## Keep each file's own layout

City files come in at least four shapes: one line, one compact row per line,
`indent=1`, and `indent=1` with a trailing newline. Detect the shape by
re-serialising the parsed file and comparing it to the raw text before touching
anything, then write back in that same shape. Rewriting in the wrong shape
turns a one-row change into a whole-file diff.

## Keying a patch on a Google Maps link

Read the ftid out of the full link on the row, not out of an excerpt printed
somewhere else. A Maps link carries a pair after `!1s` (the hex id) and `:`
(the second half); half a pair opens an empty place page, and an empty place
page looks exactly like a missing venue. The same link can also carry query
params after the ftid (`?authuser=`, `hl=`, `g_ep=`, `rclk=`) that a printed
copy often drops, so match on the place id or on an exact name with a single
match, and assert that one link is a prefix of the other before writing.
