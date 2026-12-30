# Bulk photo patches: the contract

A bulk patch gives a frameless row its first usable gallery image. The frame is a
fallback: a curated lane overwrites it later, and the applier never overwrites a
curated frame with a bulk one.

## Who does what

- The fetcher reads a Google Maps place page for the row's place id and takes the
  cover image from the photo strip (the first background image in the panel that is
  a `googleusercontent` URL and is not a reviewer avatar under `/a/` or `/a-/`).
- The applier (`tools/apply_photo_patch.py`) writes the row. Only the applier writes.

## The file

One JSON object per city slice:

```json
{
  "source": "google-maps-bulk",
  "city": "new-orleans",
  "rows": [
    {
      "place_id": "ChIJEUghgt2lIIYRr-NZFkpLNW4",
      "name": "Caesars Superdome",
      "photo_file": "photos/new-orleans/caesars-superdome.webp",
      "photo_source": "google-maps-place-bulk",
      "source_url": "https://lh3.googleusercontent.com/grass-cs/...=w1200-h900-p-k-no",
      "width": 1200,
      "height": 900
    }
  ]
}
```

- `place_id` is the key. It is matched against `place_id=` / `query_place_id=` in the
  row's own `link`, and must match exactly one row in that city file.
- `name` must normalise to the row's name (case and punctuation folded). A place id
  that resolves to a different venue is a wrong frame, not a rename.
- `photo_file` is `photos/<city>/<slug>.webp`, where `<slug>` is the row's name
  lowercased with every non-alphanumeric run turned into `-`. A collision inside one
  city takes `-2`, `-3`.
- The file must exist in the photos repo at `<city>/<basename>`, be a readable webp,
  and be at least 800x500. No upscaling: fetch the source at its natural size, and do
  not claim `width`/`height` the file does not have.
- `source_url` is kept so a wrong frame can be traced and pulled.

## What the applier writes

`photo_file`, `photo_source` (default `google-maps-place-bulk`), `photo_bulk: true`.
Every other key on the row must come out byte-identical, and the applier refuses the
whole slice if one does not.

## Slices

Yes: 200-500 rows a slice, any mix of cities, one commit a slice. A slice that repeats
a place id already carrying `photo_file` is not an error - the row is counted as
already framed and left alone.

## What it refuses

- a place id that matches no row or more than one;
- a row that already has `photo_file` (counted, left alone, not an error);
- a name that does not normalise to the row's name;
- a `photo_file` outside `photos/<city>/` or not the slug of the row's name;
- a missing or unreadable file, a frame under 800x500, or dimensions the patch
  misstates.

A refused slice writes nothing at all. The applier prints every problem with its row.
