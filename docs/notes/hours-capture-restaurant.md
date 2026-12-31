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
