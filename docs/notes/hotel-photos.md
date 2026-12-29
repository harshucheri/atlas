# Hotels keep their photographs, and where those photographs come from

Written 2026-12-30, replacing an earlier decision whose reason turned out to be
untrue. The correction is the point of this file, so it goes first.

## The decision that was wrong

An earlier decision, taken the same night, held that a hotel renders as a plain
named row with no frame, because the kind carries no photo source anywhere in the
corpus. That premise is false, and the measurement is below. Because the premise
was false, the rule had nothing holding it up: enforcing it would have removed a
photograph from 3,407 rows across 454 cities to satisfy a rule justified only by
the thing that was not true. Nothing was stripped. No renderer change was made
either, so the code still does what it did.

## What the corpus actually carries, measured 2026-12-30

- 3,523 hotel rows across 454 city files.
- 3,523 of them carry a `photo` key, and every one is a `cf.bstatic.com` URL - the
  property's Booking.com listing photograph.
- 3,453 also carry a `photos[]` array of further listing pictures.
- 116 carry a `photo_file` (a curated frame in the photo repo) as well as a
  `photo`. Where both exist the curated frame wins, because it is chosen for this
  venue and served from a host we control.
- 0 hotel rows carry no image key at all.

## How the app draws them

- `rowImages()` in `app.v375.js` builds the candidate list in this order:
  `photo_file`, then `imgs`, then `img`, then `photo`.
- `hotelCard()` draws `rowImages(row)[0]`, so a hotel card shows the Booking URL
  when there is no curated frame.
- The hotel page builds its photo strip from `row.photo` followed by `row.photos`,
  up to six frames.

Checked against the live page rather than the code alone: on
`#/city/vilnius/hotels` all 9 hotel cards render an `img` whose `currentSrc` is
`cf.bstatic.com`, and no card shows the drawn tile. So these keys are load-bearing,
not vestigial.

## The dependency this leaves, written down as a dependency

Those pictures are hotlinked from Booking.com's CDN. They are the property's own
pictures, shown to identify the hotel, and they are not licensed for reuse - the
app's licences page already says this in those words.

Two consequences follow, and neither is a defect to fix tonight:

- a hotlinked image can stop loading, rate-limit us, or be blocked, and a broken
  image on a card reads worse than the designed tile;
- a hotel with no curated `photo_file` depends on a host we do not control for the
  one picture on its card.

The durable fix is the same one the rest of the corpus already has: a curated
frame per hotel, in the photo repo, chosen under the venue-as-subject rule. Until
then the Booking URL stays, because it is a real photograph of the right property
and the alternative is a tile.

## What not to do

- Do not strip `photo` or `photos` from hotel rows to "enforce" the old decision.
  It removes the picture, it does not enforce anything.
- Do not add a renderer rule that hotels ignore remote image keys. It would change
  3,407 cards to satisfy a premise that is false.
- Do not treat a missing `photo_file` on a hotel as a defect. It is the state of
  the curation, not a fault in the row.
