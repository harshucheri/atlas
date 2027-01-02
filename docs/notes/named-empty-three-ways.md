# "No weekday labels" is three different facts

31 December 2026. A Google Maps place page with no weekday labels on it can mean three things, and the
reader that collects labels cannot tell them apart:

- the venue publishes no hours at all - open access land, a park, a beach, a stretch of water;
- the venue is open around the clock, which the page states as "Open 24 hours" and never as seven days;
- the page did not open, because the venue was shut at the moment of reading and the hours block printed
  "Closed, Opens 10 AM Thu, See more hours" instead of a table.

A fourth case sat behind the first: a venue that never closes and a venue with nothing to publish both
render as an absence, and a first read that finds nothing was being written down as the first of them.

## What the evidence says

The forced-click re-read, run over every named-empty row this lane had written in the previous two days:

| city | rows re-read | gained a week |
| --- | --- | --- |
| Poznan | 3 | 0 |
| Hyderabad | 21 | 0 |
| Chennai | 22 | 3 |

Then a fourth Chennai row (Pallavaram Mountain) came back on its second read as 00:00-24:00 seven days,
having shown nothing at all on the first. Three of the four were 24-hour venues.

Hyderabad is the useful control: twenty-one named-empty rows, every one empty again with the click forced,
which says the fault was those specific pages rather than the city or the day. The hole cost four rows in
this lane, not a city's worth.

## The rule

A first read that finds nothing is never a verdict on its own. Every named-empty needs a second read with the
hours row opened, and a row whose second read still shows nothing is named empty with the reason on it.

A venue read as open around the clock ships as a full week - 00:00-24:00 on all seven days - with a note
saying the claim came from the page's 24-hour status line rather than from a weekday table, so a later pass
can verify it rather than inherit it as fact.

This will recur in every city whose remaining rows are parks, beaches and hills, which is most of them.

## The other direction: a page with nothing behind the status line

Chase Field in Phoenix is the worked example of the case the rule has to keep apart. Its page does show a
status line, the click opens it, and there is no weekly panel behind it and no see-more control anywhere on
the page. That is a venue publishing no week, not a panel that would not open, and it is the reason the second
read has to be a read of the page rather than a second attempt at the same click.

The harvester now reports which route produced a week - the anchor it fired, the text it fired on, and whether
the basis was a weekday table or a status line - so a week that turns out to have been read the wrong way can
be found again. A week that does not say how it was found cannot be re-checked at all.

## The settle rule: never read the hours block before the table has drawn

2 January 2027, Taipei. Thirty-eight rows whose first read found no weekday table were read again with a
longer wait, and fifteen of them had a full seven-day week:

    45, 65, 72, 85, 91, 98, 102, 108, 117, 133, 135, 146, 153, 156, 160

Nothing about those venues had changed. The first pass read each page about two seconds after navigation,
before Google had drawn the weekday block, and wrote the absence down as a fact about the venue. A
two-second read cannot tell "this venue publishes no hours" from "the table has not drawn yet", and the
difference is the whole of the named-empty class.

So the lane rule is:

- a read waits for the weekday block itself, not for a fixed sleep alone: poll for a weekday-labelled
  element and for the status line, and treat the page as settled when one of them is there;
- the floor is five to six seconds even when the poll says settled early - at four seconds, five of eight
  Taipei rows came back with no coordinates and no table;
- a page that shows neither a weekday block nor a status line after that wait is a read that did not
  happen, and it is held as `reached_no_panel`, never written as named-empty;
- named-empty needs a second source read directly - the venue's own site or its own Facebook page. A
  second look at the same Google page proves nothing new. A venue with neither is held as one-source.

Every named-empty row written before this rule is a candidate for the same error. Chandigarh's 10 are
being re-checked first, then the other 44 cities that carry one (205 rows in total on 2 January).
