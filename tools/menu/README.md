# Menu working records

These files are the evidence the menu pipeline runs on. They live in the repo
rather than in a scratch directory because the merge gate reads them: a record
that disappears overnight turns into a menu that has to be re-read from scratch,
or worse, a menu merged without evidence.

- `mergegate.py` - the gate. Run `python3 tools/menu/mergegate.py <city> "<venue>"`
  before building any menu patch. It refuses a venue unless a page-read record
  exists naming the column layout the page actually showed, and it writes every
  refusal to `refusals-<city>.json` with its reason.
- `pagereads/<city>/<slug>.json` - one record per venue whose pages were read as
  images. Fields: `layout` (`single`, `glass-bottle`, `inr-points`, `unknown`,
  `legacy`), `images` (the page images the read came from), `dishes_matched`,
  and `evidence` for anything refused. Write it from the read, never from memory
  of the read.
- `cause-ledger.json` - one entry per venue carrying `menu_prices_suspect` at
  origin, with the cause recorded as each is read: `glyph` (the rupee sign read
  as a leading digit), `layout` (a second price column fused with the rupee
  column), `genuine` (the printed price really is four digits), or `unverified`.
  The flag suppresses prices whatever the cause; the cause decides the fix.
- `refusals-<city>.json` - venues the gate refused, with the reason and the
  dates. A venue here has no menu because it did not pass the gate.
- `alcohol-band-queue.json` - venues whose only four-digit prices sit on alcohol
  rows. Not suspect, but a read queue of their own.

`legacy` records are for venues shipped before the gate existed. They say plainly
that the layout was not recorded at the time rather than being backfilled with a
layout nobody noted. A gate fed with invented evidence is worse than no gate.
