# Hours capture on restaurant pages

31 December 2026. The hours lane and the photo lane both read Google Maps place pages, and both
lost weeks the same way. This is the cause and the fix, with the evidence, so it can be read from
the repo rather than from a message.

## The cause

Google Maps prints the weekday week inline on the attraction template and keeps it behind a
collapsed row on the restaurant template. A reader that only collects day aria-labels and table
rows therefore finds nothing on a restaurant, and finds the week on a museum.

Evidence, Scottsdale 31 Dec: of 73 rows read, 40 came back with no hours at all. 35 of those 40
were restaurants; the 33 rows that read cleanly were 9 restaurants and 24 attractions. That is a
template split, not a city that publishes no hours. A second pass with the row opened recovered
35 of the 40 on the first attempt, with no retries.

## The fix

Open the row before reading. In the page script, immediately before the hours block:

```js
const c=[...document.querySelectorAll('div,span,button,[role="button"],[tabindex]')]
  .filter(e=>/Closes|Opens/.test(e.innerText||'') && (e.innerText||'').trim().length<70)
  .sort((a,b)=>(a.innerText||'').length-(b.innerText||'').length)[0];
if(c){ const t=c.closest('button,[role="button"],[tabindex]')||c;
       t.scrollIntoView({block:'center'}); await sleep(800);
       try{t.click();}catch(e){} await sleep(2200); }
```

Three things about it that were each paid for:

- The scroll is load-bearing. A click without `scrollIntoView` lands on nothing.
- Key the search on `Closes|Opens`, not on `Open/Closed`. An "Open/Closed" match grabs the map's
  open-now filter instead of the hours row and reads zero days - that false negative cost a test
  round on 31 Dec and read as "the fix does not work".
- Take the shortest match and climb to its clickable ancestor. The text sits in a span inside the
  row's button.

After the click the day aria-labels appear and the table fallback shows the same rows, so the
existing readers work unchanged.

## What it does not disturb

Validated end to end on ZuZu (Scottsdale): the same pass returned the full seven-day week and 11
photo urls, so opening the hours row does not affect a gallery harvest running in the same script.

## Still not a week

Five Scottsdale rows returned nothing even with the row opened: Arizona Boardwalk, Pinnacle Peak
Park, Chaparral Park, Arizona Falls, Medieval Times. Four are parks. Those are named empty as
`no_week_published`, not held.

## Closure state, free on the same page

The returned object also carries closure, because every lane reading a page is already on it and
almost nothing in the atlas says whether a venue has shut: 91,926 rows, nobody to sweep them at 300
pages a day.

Corrected 31 December, later the same night: a working closure flag does now exist. A row carries
`closed: true`, the app drops it from the browse list and renders "Closed permanently" on its page,
and two rows carry it - Trapeze in Kolkata and Scary House in Bengaluru, both from a page that printed
the words. The phrase pair below is how more get found; it is not a substitute for a flag that does
not exist.

    permanentlyClosed: !!pc, closurePhrase: pc ? pc[0] : '',
    temporarilyClosed: !!tc, temporaryPhrase: tc ? tc[0] : '',

where `pc` and `tc` are matches of /Permanently closed/i and /Temporarily closed/i on the page
text. A boolean plus the matched phrase, so a lane cannot mistake an absence for a false: an
empty phrase with `false` means the page was read and did not say it.

Only the permanent pair sets `closed: true`. A venue that is temporarily shut is coming back, and the
app says "Closed permanently" from that boolean alone, so a temporarily closed row arriving with the
flag set is refused by the applier rather than written.

The `body` field is gone. It was `innerText.slice(0,100)`, which is the same hundred characters on
every row and cannot distinguish a gap from a good read - and it was read as evidence once, which
produced a wrong "navigation chrome only" why on 40 rows. `bodyLen` and `hrsDays` replace it: two
numbers that actually separate the cases.

## The file

`js6.txt` is the photo lane's harvester JS with this step in it, validated on ZuZu and then used
for the 40-row re-read.

## Several hour groups on one page: the first is the week, the rest are never written

A Google place page for a restaurant often carries more than one hours group. The venue's own week
comes first; after it come groups with their own headings - Happy hours, Kitchen, Brunch, Bar, and
sometimes a second copy of the main block. They are all rendered as the same `[aria-label]` shape:

    Monday, 11 AM to 2 PM, 5 to 9 PM, Copy open hours

So a reader that keeps the last label it sees for a day keeps whatever group came last. On 2 January
a Scottsdale pass read Maple & Ash as "4 to 6 PM" every day: that is its happy hour. The venue's own
week, sitting in the first group on the same page, was 11 AM to 3 PM and 4 to 10 PM on the days it
serves lunch. Nothing in the applier can tell those apart - both are well-formed weeks - so the rule
has to be in the reader:

* The first group per day is the venue's week. Take the first occurrence of each weekday name and
  never overwrite it with a later one.
* Every other group is recorded as evidence and never written: `panel_count` says how many groups
  the page carried, and the row's `hours_note` says so too, so a later pass can see that a choice
  was made rather than a group missed.
* A page whose first group is incomplete (fewer than seven days) is not a week. Hold it; do not
  patch the gap from a later group, which is a different set of hours wearing the same day names.

The same trap sits in a re-read: a row that was filled from a secondary group reads back as a clean
seven-day week and passes every shape check. `panel_count > 1` on a stored row is the only trace that
its week came from a page with several groups, which is why the audit samples those rows first.

## The two sweep shapes, and what neither of them proves

The dropped-range defect has two detectable signatures, and they are not equally trustworthy.

**One short range every open day, none over four hours.** This is the lunch-only shape, and it is a
real signal: a venue that prints two services almost never prints one short window on all seven days.
260 rows carried it tree-wide on 2 January; a third of the first twenty-four read turned out to be
missing a service.

**Some days with two ranges, some with one.** 1,399 rows carried this shape on the same day, 1,239 of
them food. It is mostly innocent: a restaurant open for lunch and dinner six days and dinner only on
Sunday looks exactly like it, and so does one that closes its kitchen at lunch on a quiet day. It is a
place to look, not a backlog of errors, and nobody should later read that number as a defect count.
The sample that decides whether the rest are worth reads has to be spread across cities, because a city
captured by one lane in one sitting fails the same way twenty times and says nothing about the others.

**Every open day already carries two ranges.** 2,573 rows. The shape cannot show the defect at all, so
nothing offline will find one there, and a read pass over them is not worth its cost.

### What the mixed sample actually returned

Two of twenty, read on 2 January across twenty cities, one row each, food only, oldest capture first:

* 8 matched the stored week exactly,
* 10 carried holiday text and could not be compared at all,
* 2 differed - berlin/213 House of Small Wonder on 5 days, lyon/74 Nishiki Ramen on all 7.

So the hit rate on the ten rows the day could judge was two in ten, against roughly five in ten on the
lunch-only shape. **The mixed shape does not earn a read pass over its remaining ~1,200 rows while the
lunch-only shape is unfinished.** That is the decision, and the two-in-ten with its 10 unjudgeable rows is the
evidence for it.

The caveat travels with the number: half the sample was unreadable because of the Epiphany week, so the true rate
may be higher once European pages clear. The mixed pass is worth reconsidering after 7 January, with European rows
in the sample, and only if the lunch-only shape is done everywhere by then. Berlin 213 and Lyon 74 are the first
rows of that pass when it runs.
