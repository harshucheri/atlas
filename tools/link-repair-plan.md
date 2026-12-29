# Search-style links: the census, and how the repair pass runs

A row's `link` is either a `query_place_id` URL (a specific place), a district.in URL (a specific page), or a search URL built from a name and a locality. Only the third kind can land on the wrong business, because a name search resolves to whatever Google thinks the name means.

## Counted 2026-12-29, live head

740 rows carry a search-style link, against 66,718 with a `query_place_id` and 21,556 others. They sit in 20 cities, and those are the cities the Google harvest worked: Hyderabad 110, Pune 90, Bengaluru 86, Chennai 86, Mumbai 86, Delhi 67, Jaipur 55, Gurgaon 51, then a tail.

Local set (his cities plus Dubai): Delhi 67 of 522, Gurgaon 51 of 197, Noida 37 of 151, Dubai 36 of 490, Faridabad 2 of 175, Greater Noida 0, Ghaziabad 0 = 193.

## Shape of the damage, from all 740

- 629 are `name + city`, the plain form.
- 49 carry a doubled locality: "Mystery Rooms | Connaught Place" queried as "Mystery Rooms | Connaught Place Connaught Place Delhi".
- 15 have the area in the name and again in the query without a literal doubled token: "The Grid | Kalyan Nagar Kalyan Nagar Bengaluru".
- 47 are a rewritten name rather than an appended locality: "Sri Karya Siddhi Anjaneya Temple" queried as "Karya Siddhi Anjaneya Temple Bengaluru".

So the assembly appends the area whether or not the name already ends in it, and something upstream also trims prefixes. The generator is **not in this repo** - the only maps/search code here is app.js's "open in Maps" helper, which builds its URL at click time and stores nothing - so the fix belongs in the harvest lane.

## How the repair pass runs

A search link is not automatically wrong: Qutb Minar, India Gate, Humayun's Tomb and the zoo all resolve correctly from theirs. The damage comes from names that are not unique. So the pass goes generic and shared names first, distinctive names later, and every row is verified by opening the page and matching the title to the row's name before the token is written.

Where two businesses share the name and neither is clearly the row's place, the link is left alone and the row is named in the report. A wrong token is worse than a search link, because it looks authoritative.

## Done

- **Red Fort, Delhi.** Was a search for "Red Fort Connaught Place Delhi", which resolves to Red Fort Capital, an office block. Now the verified place URL for ftid 0x390cfce26ec085ef:0x441e32f4fa5002fb, opened and read as "Red Fort", "Fortress · Netaji Subhash Marg". `image_source` set to the same URL. Photo was already the Diwan-i-Aam colonnade and was not touched; hours stay absent.

## Open

- Two Delhi rows have no link at all: Fig at Malcha, Shack Coffee Co. Not part of the 67.
