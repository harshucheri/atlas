# Names and file names for CJK venues

Settled 29 Dec 2026, when Taichung's first patch brought five Chinese-only
names. There was no rule before this; the practice had drifted, so this is the
rule for every CJK-named venue from here on.

## The row's display name

The display name stays in the original script, exactly as the venue prints it.
Never romanise it. A reader in Taichung reads 永成旅行社, not "Yongcheng Travel
Agency", and a guide that translates the signboard makes the shop harder to
find, not easier.

## The photo file name

A file name is ASCII, lowercase, and words separated by single hyphens.

- Romanisation: Hanyu Pinyin for Chinese, Hepburn for Japanese, Revised
  Romanisation for Korean.
- Tone marks and diacritics are dropped. `天天饅頭` becomes `tian-tian-mantou`,
  not `tiān tiān mántou`.
- Words are separated, not run together: `yongcheng-travel-agency`, not
  `yongchengtravelagency`.
- Where the page prints a Latin name of its own, that Latin name is used and no
  romanisation is invented: `BOK舶克遊艇` is `bok-yacht-dadocheng`.
- A city or branch word is added only to disambiguate, and it takes the same
  form as the rest of the name: `taichung-xisilong-fresh-seafood`.
- Where a CJK-only name has no confident reading, do not guess one. Fall back to
  the neutral `venue-<n>` form the Tainan pass used, so a wrong reading never
  becomes a permanent file name.

## Applying it

The five Taichung rows already comply: the display names are in the original
script and the file names are lower-case romanisations with no tone marks. No
file was renamed for this note.
