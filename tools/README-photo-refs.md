# Photo references: what the gate checks, and the three rules it cannot

`tools/photo_refs_gate.py` checks that every `photo_file` a city file carries
exists in `harshucheri/atlas-photos` at HEAD, in either path layout, and refuses
a city commit when one does not. Run it before the commit, not after the push:

    tools/photo_refs_gate.py --city surat          # gate one city
    tools/photo_refs_gate.py --all                 # every city, one line each

It catches a row written against a file that was never pushed. It cannot catch a
file that is present and wrong, so three rules belong beside it.

## A pick index is the file's k, never a position in a contact sheet

29 Dec, Kochi: the pick index was read as a position in a contact sheet that
sorted filenames as strings - 0, 1, 10, 11, 2, 3 - so "pick 5" returned file 5
rather than the fifth tile. Sixteen rows had more than ten gallery images and
were shifted. Those frames were wrong in content, not merely small: dish shots
where the note said the room, a hand holding a plate, a bowl of curry. A venue
with no venue frame at all went to blanks.

This recurs in any city where a row has more than ten gallery images, which is
most of them. The gate cannot see it: the file exists and its size is healthy.

## Capture the image URL's size suffix, never the default

An image id captured without `=w1600-h1200-k-no` is served at 512 px. Kochi's
first build was 512 for every frame and the harvest looked fine until the sheet
was read. Nagpur's 112 carry the same default. `tools/small_frames.py` measures a
harvest and names the frames under 1000 on the long edge; the running list is
`tools/refetch-small-frames.json`.

## Add named files to the photo repo, never a directory

The photo clone has no working tree, so `git add photos/<city>` stages a deletion
for every tracked file under that path that is not on disk. On 29 Dec that
deleted 137 files across four commits and put 404s in front of readers until they
were restored. Add the files you copied, by name.
