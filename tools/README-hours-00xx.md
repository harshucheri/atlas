# The 00:00 signature list (hours-suspect-00xx.json)

**This list is not a verdict.** It is a candidate list, and it cannot tell the two things it collects apart.

## How it was built

A scan of `hours_week` across every city file for any window that opens at exactly 00:00 and closes within two hours. 346 rows, 1,986 windows.

## Why it over-counts

Two flaws, both in the scan itself:

1. A correct midnight tail looks identical to a lost opening. A place open noon to 00:30 is stored as `[["00:00","00:30"],["12:00","23:59"]]` — the tail is a real window. The two-hour cap and the 00:00 opening catch it exactly as they catch a false one.
2. The file stores only the flagged windows, never the day's other windows. So it cannot distinguish a tail from a lost opening even in principle, from its own contents.

## What the recount found

Re-reading every city file for the narrow signature — a day whose *only* window opens 00:00, excluding single 00:00-23:59/24:00 rows — gives **135 windows on 34 rows in 15 cities**: Delhi 41 windows / 7 rows, Faridabad 39 / 8, Gurgaon 32 / 6, Kolkata 7 / 1, Budapest 5 / 1, Rome 2, and one row each in Ahmedabad, Bangkok, Bologna, Krakow, Lucknow, Madrid, Malaga, New York City, Tallinn. One of those 34 is in this list.

That defect is not the noon parser. It is a source that printed a closing time and no opening, which the parser defaulted to midnight: Smaaash Dwarka reads mon 00:00-23:30 against sat 10:00-23:30. Those 34 rows are fixed by blanking the day rather than inferring an opening.

A literal reading of the narrow rule also flags 6,004 windows that are single-window days opening 00:00 and closing 23:59 or 24:00 (Goa 386, Istanbul 321, Faridabad 288, Dubai 280, Rome 273). Those are 24-hour places and are correct; they are excluded above.

## City files and the `hours` key

The week table lives under `hours_week`, and the app reads `hours_week` first and falls back to `hours` only when that is absent (app.v237.js `hoursWeek()`). Many city files also carry an `hours` key that is an empty string, so counting `hours` alone shows a city as having no hours when it has them: Noida 151 rows / 103 with `hours_week`, Gurgaon 197 / 121, Jaipur 289 / 118, Udaipur 75 / 34.

## Wrong-venue resolutions

A hours read can resolve to a different business with a similar name. Each of these was named empty instead of shipped, and they are kept here because the shape matters more than the count.

- Hanging Garden, Mumbai -> Osaka Garden. Distinctive-word test.
- Bhuleshwar Market, Mumbai -> BMC Market. Distinctive-word test.
- Zaveri Bazaar, Mumbai -> Zaveri Bazaar Jewelers. Same name, different kind of place; caught by the extra-word test, not the distinctive-word one.
- MUMBAI MARKET, Mumbai -> "Mumbai Market Indian Pakistani Grocery". A shop whose name contains every word of the row, so no name test can catch it; caught by reading the page title against the row's kind.
- National Gallery of Modern Art, Mumbai -> National Gallery of Art East Building, Washington.
- Sunset Point, Mumbai -> "360 CHICAGO", a Chicago observation deck, because the row's link is a text search rather than a place id.
- Fashion Street, Mumbai -> Men's Wearhouse, United States.
- Fort George, Mumbai -> Fort George Brewery. The distinctive word matched; only the extra word in the title gave it away.

- BEST Museum, Mumbai -> the Art Institute of Chicago. Caught by the kind test; also a country failure.
- Shri Saibaba's Temple, Mumbai -> Sai Samsthan USA. Caught by the kind test; also a country failure.
- Main Market, Mumbai -> a US supermarket chain. Caught by the kind test.

The last three are the first catches made by the kind of business rather than the name, and two of them were also in the wrong country - a cheaper test than any name rule, and the one to run first.

The country test is not only a catch, it is the fix. Mumbai's first batch after country pinning went in carried three American pages in eleven records; the next carried none in eleven.

## The implausibility test

Some pages parse cleanly into a week that cannot be true. Nothing ships on those - the row is named empty with the reason, because a week that looks plausible on the page is exactly what a reader cannot check.

Six catches so far: two Wroclaw restaurants, a museum and a market in Mumbai, a temple, and Wet n Joy's water park printing 13:00-15:00 every day. The venue decides what is implausible, not the duration: thirty minutes on a fountain is a real show slot, two hours on a water park is a parse of the wrong block.

The kind guard can be wrong in the other direction. "Kitchen" was mapped to eat, so three cooking schools whose pages call them somebody's kitchen were being rejected as restaurants - a false positive that would have quietly emptied a whole class of rows. The word is out of the vocabulary; restaurant, cafe, bakery, brewery, bar, pub, diner, bistro and pizzeria stay, because they still catch the case the guard exists for.

## Palermo's Holiday hours pattern

Five rows in Palermo carry a Friday or Thursday whose page reads "Closed, Holiday
hours" - Villa Zito, Palazzo Butera, No Mafia Memorial, the Museum of Geology
(both Thursday and Friday) and Palazzo Branciforte. Every one is recorded as an
unknown day rather than a closed day, and the note on the row says which.

That is a standing feature of Palermo's Google data, not a run of bad luck: a
holiday annotation beside a closure means the page has told us the day is not
ordinary, and printing it as closed would put a wrong closing day on a live page.
Expect the count to keep rising as the city is read, and do not treat a new one
as a fresh defect. A plain "Closed" with no annotation is a closed day and ships
as one - the distinction is the annotation, not the word Closed.

## Palermo's garden gates

Five Palermo rows now carry a note saying their week is a gate's opening hours
rather than a venue's staffed hours - the 150-year ficus, Giardino Garibaldi,
Parco d'Orleans, the Orto Botanico and Giardino della Zisa. Several of the city's
green spaces print only when the gate opens and shuts, so a reader should not
expect a person at any of them, and a later pass should not read a gate time as a
missing service window.
