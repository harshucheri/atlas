# Delhi foreign-menu screen, 29 December 2026

OCR screen only. Every stored row of a venue was scored against every name read off its deck pages by `tools/district_ocr.py`, up to four pages per venue, stopping early once a row matched at 0.90.

**The score is not the verdict.** It is a screen: one row matching at 0.90 or better anywhere proves the menu is the venue's; zero matches at 0.70 across the whole deck, with the deck read, proves it is not; anything else is unread. Two known cases sit below 0.70 while being genuine or foreign for other reasons - Cafe Amudham 0.60 (its own menu, two-page deck) and Wafflesome 0.50 (foreign, but its white-on-black deck gave OCR only 8 names for 70 rows).

| venue | verdict | best sim | rows matched 0.70 | pages read / in deck | stored rows |
|---|---|---|---|---|---|
| Cafe Tesu | genuine | 1.0 | 32 | 2 / 19 | 318 |
| Rustique Cafe and Bar | genuine | 1.0 | 19 | 2 / 13 | 169 |
| Cafe De Flora | genuine | 1.0 | 8 | 2 / 18 | 145 |
| Kikli | genuine | 1.0 | 2 | 1 / 6 | 73 |
| Cafe Connaught ClubHouse | genuine | 1.0 | 2 | 4 / 28 | 245 |
| Deja Brew | genuine | 1.0 | 4 | 3 / 36 | 103 |
| Daisy Mae - Cantina | genuine | 1.0 | 2 | 4 / 30 | 199 |
| The Grammar Room | genuine | 1.0 | 13 | 4 / 11 | 224 |
| Zylo By Kakapo | genuine | 1.0 | 8 | 1 / 34 | 259 |
| Caffe Tonino | genuine | 0.929 | 3 | 1 / 21 | 47 |
| Cedar House | genuine | 0.867 | 3 | 4 / 28 | 297 |
| Wenger's | genuine | 0.846 | 4 | 4 / 6 | 53 |
| Big Yellow Door | genuine | 0.846 | 4 | 4 / 12 | 58 |
| Kheer | genuine | 0.844 | 1 | 14 / 14 | 6 |
| Barcode | genuine | 0.833 | 5 | 4 / 22 | 152 |
| Roslyn Coffee | genuine | 0.812 | 5 | 3 / 8 | 139 |
| Amaltas - Indian Tapas & Bar | genuine | 0.786 | 2 | 4 / 31 | 242 |
| Lord Of The Drinks | genuine | 0.778 | 3 | 4 / 31 | 260 |
| The Turkey Project | genuine | 0.778 | 2 | 4 / 10 | 246 |
| Elito Coffee Eatery | genuine | 0.762 | 3 | 4 / 25 | 305 |
| Havemore | genuine | 0.757 | 1 | 4 / 15 | 26 |
| Indy by Qla | genuine | 0.735 | 3 | 4 / 21 | 151 |
| Manam Chocolate | genuine | 0.727 | 2 | 4 / 24 | 238 |
| Cé La Vie Kitchen & Bar | genuine | 0.718 | 3 | 4 / 33 | 84 |
| NAO - Next Asian Outing | genuine | 0.711 | 1 | 4 / 27 | 184 |
| Cafe Amudham | foreign? | 0.6 | 0 | 2 / 2 | 71 |
| Wafflesome - Gourmet Waffles & Coffee | foreign? | 0.5 | 0 | 3 / 3 | 138 |
| Delilah's Cafe | foreign | 0.456 | 0 | 3 / 6 | 6 |
| Jamun | unresolved | 0.667 | 0 | 4 / 29 | 87 |
| Colocal Indian Origin Chocolates | unresolved | 0.643 | 0 | 4 / 10 | 95 |
| Sidecar | unresolved | 0.632 | 0 | 4 / 32 | 118 |
| YouMee | unresolved | 0.629 | 0 | 4 / 25 | 74 |
| Staple Bar And Bistro | unresolved | 0.621 | 0 | 3 / 28 | 77 |
| Breakin' Brew | unresolved | 0.615 | 0 | 4 / 8 | 28 |
| Coast Cafe | unresolved | 0.606 | 0 | 2 / 5 | 180 |
| Melt House | unresolved | 0.6 | 0 | 4 / 12 | 149 |
| Ministry Of Beer | unresolved | 0.595 | 0 | 4 / 33 | 112 |
| Cafe Sandoz | unresolved | 0.571 | 0 | 4 / 18 | 66 |
| Mayfair | unresolved | 0.571 | 0 | 4 / 34 | 21 |
| Olive Bar & Kitchen | unresolved | 0.571 | 0 | 4 / 36 | 140 |
| Aban by Thai High | unresolved | 0.562 | 0 | 4 / 27 | 52 |
| The Potbelly Bihari Kitchen & Bar | unresolved | 0.56 | 0 | 4 / 16 | 54 |
| Cafe Delhi Heights | unresolved | 0.55 | 0 | 4 / 20 | 55 |
| Sizzling Shack 24Hrs Bistro & Bar | unresolved | 0.549 | 0 | 4 / 28 | 43 |
| Chelvies Coffee | unresolved | 0.542 | 0 | 4 / 20 | 161 |
| Spezia Bistro, Hudson Lane | unresolved | 0.5 | 0 | 4 / 9 | 26 |
| Kiyan - The Roseate | unresolved | 0.492 | 0 | 4 / 19 | 31 |
| Drama, Connaught Place | unresolved | 0.489 | 0 | 3 / 28 | 7 |
| Fat Lulu's Cafe & Bar | unresolved | 0.476 | 0 | 4 / 25 | 49 |
| Kutumbh | unresolved | 0.444 | 0 | 3 / 13 | 35 |
| Libertario Coffee Co. & Roasters | unresolved | 0.433 | 0 | 4 / 18 | 42 |
| Quick Brown Fox | unresolved | 0.392 | 0 | 4 / 8 | 52 |
| The Big Tree | unresolved | 0.0 | 0 | 2 / 36 | 50 |
| BrewIQ Coffee Co. | unresolved | 0.0 | 0 | 4 / 19 | 57 |

## Not yet screened (33 of 87 venues)

- The Chatter House
- Suprasaad - Swaad South Ka
- BeeYoung Brewgarden
- Ivorry Cafe & Bar
- Cafe Lota
- The Salt Cafe Kitchen & Bar
- Miss Nora
- Elia Kitchen & Bar
- Dine House
- Seventh Sense
- Cafe Saka
- Pa Pa Ya
- Effingut
- EBISU Fine Japanese Cuisine
- Flow Brew & Dine
- Call Chotu All Day Diner & Bar
- Harajuku Tokyo Cafe
- IKVITI Coffee Roasters & Gourmet Kitchen
- Spaced Out Cafe
- Shack Coffee Co.
- Cafe Wink
- Home
- Smoke House Deli
- Greenr Cafe
- PCO
- Red
- Miss Pinto
- Gonzo Pan Asian Kitchen
- Leo's Artisan Pizza
- Too Mikkii Tapas
- Guppy
- Indian Accent
- Dana Choga
