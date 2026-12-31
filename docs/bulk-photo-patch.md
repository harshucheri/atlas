# Bulk photo patches: the contract

**Retired 31 Dec 2026. This door never ran and will not run.** No city file ever carried
`photo_bulk`, and `git log -S '"photo_bulk"' -- data/cities` finds no commit that contained
it: the pass wrote zero rows in its life, and the 2,610 rows its log appeared to record were
curated work, because both doors append to the same file. The approach was dropped on the
measurement that 37,165 frameless rows at the lanes' measured failure rate would buy a worse
atlas and an audit debt, not a better one. `tools/apply_photo_patch.py` now refuses to run
without `--curated`. The page stays because the curated door's rules below are still the
rules it enforces.

A bulk patch gives a frameless row its first usable gallery image. The frame is a
fallback: a curated lane overwrites it later, and the applier never overwrites a
curated frame with a bulk one.

## Who does what

- The fetcher reads a Google Maps place page for the row's place id and takes the
  cover image from the photo strip (the first background image in the panel that is
  a `googleusercontent` URL and is not a reviewer avatar under `/a/` or `/a-/`). It
  sends the URL and nothing else: no files travel between agents.
- The applier (`tools/apply_photo_patch.py`) downloads, converts and writes. Only the
  applier writes.

## The slice

200 to 2,000 rows, one commit a slice, and a slice may span cities. One JSON object:

```json
{
  "source": "google-maps-bulk",
  "rows": [
    {
      "city": "new-orleans",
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

- `city` is on every row, so one slice can carry many cities. A row with no `city`
  falls back to a top-level `city` on the slice; a row with neither is refused. The
  applier groups by city internally and applies each city file separately.
- `place_id` is the key. It is matched against `place_id=` / `query_place_id=` in the
  row's own `link`, and must match exactly one row in that city file.
- `name` must normalise to the row's name (case and punctuation folded). A place id
  that resolves to a different venue is a wrong frame, not a rename.
- `photo_file` is `photos/<city>/<slug>.webp`, where `<slug>` is the row's name
  lowercased with diacritics folded and every non-alphanumeric run turned into `-`
  ("Raw Love Café" is `raw-love-cafe`). A collision inside one city takes `-2`, `-3`.
- `source_url` is required when the file is not already in the photos repo: the
  applier downloads it, converts to webp, and enforces 800x500 on the downloaded
  bytes. Fetch the source at its natural size; do not upscale.
- `width` and `height` are optional. They are not trusted and not compared: the
  file's own bytes are measured after the download and that is what the gate and the
  log use.

## What the applier writes

`photo_file`, `photo_source` (default `google-maps-place-bulk`), `photo_bulk: true`.
Every other key on the row must come out byte-identical, and the applier refuses the
whole slice if one does not. Each applied row is appended to
`tools/photo-apply-log.jsonl` with its source URL, bytes on disk, real dimensions and a
sha256, so a wrong frame can be traced and pulled.

## The curated door

A curated-lane patch runs with `--curated`: a bare list of link-keyed rows, no size
floor, the file's own basename accepted, `credit`, `image_source`, `frame_note` and
`image_license` written when present, and no `photo_bulk`.

`--curated` refuses any row that carries `photo_source: google-maps-place-bulk` or
`photo_bulk: true`. The two paths must not cross: the curated door has no floor, and a
bulk row coming through it is how 30,000 gallery thumbs would land unfiltered.

## Sizes

- Slice floor 200 rows, ceiling 2,000. `--allow-small` exists only for test slices.
- Frame floor 800x500 on the bytes on disk, after conversion. Under that the slice is
  refused; a row left blank is better than a frame that is a stretched thumbnail.

## What it refuses

- a row with no city, or a place id that matches no row or more than one;
- a row that already has `photo_file` (counted, left alone, not an error);
- a name that does not normalise to the row's name;
- a `photo_file` outside `photos/<city>/` or not the slug of the row's name;
- a download that fails, a file that will not decode, or a frame under 800x500.

A refused slice writes nothing at all, and any file it did download stays on disk for
the resent slice to use. The applier prints every problem with its row, so the fetcher
should drop those rows and resend the rest.
