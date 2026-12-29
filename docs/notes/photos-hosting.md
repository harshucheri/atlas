# Where the frames live, and when that has to change

Written 2026-12-29. Nothing here is executed. It is the plan for the day the photos
repository stops being the right home, so that day is a decision and not a surprise.

## The numbers, measured 2026-12-29

- photos directory: 2,013,695,398 bytes (2.01 GB, 1.88 GiB) across 36,579 image files
  (19,114 webp averaging 54,292 B, 17,465 jpg averaging 55,595 B), covering 35,743 photo_file rows.
- atlas-photos repository: .git 2.12 GB (1.97 GiB), working tree 2.23 GB (2.08 GiB), total about 4.05 GiB.
  The pack is 1.72 GiB. That pack figure is the baseline: an earlier note in this session quoted
  1.02 GiB, but that number was the atlas repo, not atlas-photos, and the two must not be compared.
- atlas repository: .git 1.18 GB (1.10 GiB), working tree 0.33 GB, total 1.41 GiB, and it carries
  no frames at all. The app repo's photos/ directory was removed in commit 89c39bd90 and must not
  come back: the app reads frames from atlas-photos and nothing else.
- Full coverage projection for 89,014 rows at the current 1000px q82 standard, using the corpus
  average of 54,292 B per frame: 4.83 GB (4.50 GiB) of photos.
- At 600px the measured projection is about 4.09 GB; at 400px about 2.50 GB. 400px looks soft at
  full width, which is why it is not the standard.

## What GitHub allows

- Repository size: "ideally less than 1 GB, and less than 5 GB is strongly recommended". No
  published hard cap; GitHub Support writes if a repository impacts infrastructure.
- Files: warning above 50 MiB, blocked above 100 MiB.
- Pages: source repository recommended limit 1 GB; published site no larger than 1 GB; deploys time
  out after 10 minutes; soft bandwidth 100 GB per month.
- The atlas repo is the Pages source, so it carries the 1 GB source guidance and its published site
  the hard 1 GB. atlas-photos is a plain repo: 1 GB ideal, 5 GB strongly recommended. Frames are
  served from raw.githubusercontent.com, not from Pages, so they are outside the Pages site limit
  and the Pages bandwidth limit.

## The arithmetic that sets the ceiling

Photos would total 4.83 GB at full coverage, and the repository currently runs at roughly 1x its
content size, so the repository would land just under the 5 GB strongly-recommended line with no
headroom for the next city. Every re-encode also adds the new bytes to history permanently: the
eight 400px-to-1000px replacements on 2026-12-29 added about 125 MB of content that cannot be
reclaimed by deleting files later.

That is why the standard stays at 1000px: quality is the point of the programme, so the plan is to
move the store rather than trade the quality away.

The standing rule that follows: **frames are added, never replaced.** A replacement is the one kind
of photo work that costs history twice, and the eight 400px-to-1000px cities on 2026-12-29 were
worth it only because 400px was a real defect.

## The trigger

When the photos directory passes **3.5 GB**, migrate. Not at 5 GB, not when a push fails: at 3.5 GB
there is still room to migrate calmly, and the remaining growth after that point is a handful of
cities.

## Where they would go

An S3-compatible object store, Cloudflare R2 being the obvious candidate: 10 GB free with no egress
charge, S3 API compatible, and it serves over a plain HTTPS base URL. Any equivalent store works the
same way; the app only needs a URL prefix.

## What the app changes

One constant. `app.v241.js` builds every frame URL from

    const PHOTO_BASE = 'https://raw.githubusercontent.com/harshucheri/atlas-photos/main/';

and `photoLocal()` joins that to a row's `photo_file`. Moving stores means changing that string to
the bucket's base URL and keeping the same `<city>/<slug>.webp` key layout, so no row, no city file
and no index entry changes. The fallback chain (photo_file, then imgs, then photo) is untouched.

## What happens to the 36,579 existing files

1. Upload the existing tree to the bucket under the same keys. Nothing is renamed, so the switch is
   a base-URL change and not a data migration.
2. Point PHOTO_BASE at the bucket and verify a sample of frames across cities at both viewports.
3. Leave atlas-photos in place, read-only, for a cooling-off period. Deleting it or rewriting its
   history reclaims nothing on GitHub that matters here, and keeping it costs nothing while the new
   store is proven.
4. Only then decide whether to stop committing new frames to GitHub. Until that decision, new frames
   go to both, which keeps a working fallback.

## What Harsh has to do

The only parts that are not ours:

- create the Cloudflare account (or choose another S3-compatible store),
- create an R2 bucket and an API token with write access to it,
- put the token somewhere the agent can read it (the vault), never in chat or in the repository,
- confirm the bucket's public base URL once it exists.

Everything else - upload, base-URL change, verification, the cooling-off period - is agent work.

## Frame size: a 1000 px long edge, never upscaled (2026-12-29)

The standard for a new frame is a 1000 px LONG EDGE, not a 1000 px width. A portrait
at 750x1000 is correct. Forcing it to 1000 wide would upscale it or crop the place out
of the picture, and both are worse than the frame we already have.

A frame whose source is smaller than 1000 on its long edge is REPORTED, never enlarged:
upscaling invents pixels and turns a small photograph into a bad one, which is a worse
lie than a smaller frame.

So the verification line for a batch reads "built to a 1000 px long edge, none
upscaled", and the check is tools/frame_size_check.py <city>, which reports anything
under 1000 on the long edge and exits non-zero. Older frames from the base ingest
(before the re-encode work) can be smaller; they are reported, not rewritten.

## Hotlinked frames are photographs too

A row with no curated `photo_file` still draws a picture: `rowImages()` falls back to `imgs`, then `img`, then `photo`, all hotlinked from the place's Google gallery. Those rows count as framed for a reader, and they sit in the weakest rights position in the atlas - no licence, and a URL we do not control that can rot. Any licensing question about the atlas photographs covers these rows as well as the curated frames we host.

## A search link that does not open its place panel

Some Maps search links land on the results list rather than opening the place panel, and a plain harvest reads an empty panel. Opening the search and clicking through to the place works where the harvest did not. Use that route for a search-link row instead of recording it as frameless - it is what produced the Jehangir Art Gallery frontage on 29 Dec.

## A listing page's gallery may not be on the food-delivery CDN

Two cities lost rows to the same mistake on 29 Dec: the gallery for a district.in event page sits on the platform's own CDN (cdn.district.in), not on the swiggy/zomato image host the harvest was reading. "The page carries no venue gallery" was really "no gallery on the CDN I was looking at". Before a listing page is blanked for having no gallery, check the platform's own CDN - Delhi recovered five rows and Jaipur ten that way.

## Hotels are the exception

Hotel rows carry their picture as a hotlinked Booking.com CDN url in `photo` and
`photos[]`, not as a file in the photo repo: 3,523 rows across 454 cities, 116 of
which also have a curated `photo_file` that wins when present. That is a known
dependency on a host we do not control, and it is written up in
`docs/notes/hotel-photos.md` rather than counted as a defect. The migration below
does not change it: a Booking url is not a key in this repo, so it would not move.
