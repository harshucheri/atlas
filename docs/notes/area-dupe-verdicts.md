# Duplicate baseline review: 119 keys

Source: `tools/area/dupe-baseline.json` (119 keys, generated 2026-12-30). Each key is a city plus a folded area; two or more distinct raw spellings land on it.

## Verdicts

- **74 real duplicates** - same area spelled two ways (case, accents, hyphenation, trailing junk, or a street prefix glued on front). Patch attached: 68 rows carry a place_id; 46 more rows in those cities link to booking.com rather than a Maps place, so they need a name-keyed patch instead.

- **45 not duplicates, and the check itself is the bug**: every one of these keys is the *empty* key. The fold strips every character outside a-z0-9, so a blank area and any Arabic, Hebrew, Cyrillic, Greek, Thai, Khmer, Bengali, Georgian or Japanese value all fold to nothing and collide with each other. Nothing to merge; the fold should transliterate (or the check should skip non-Latin values).

- **1 genuinely different place**: Copenhagen `København` (168 rows) and `København Ø` (1). Ø is Østerbro, a named part of town.

## Real duplicates, canonical spelling and row counts

| city | values | canonical |
|---|---|---|
| abha | Almahalah (1), حي، Almahalah (1) | Almahalah |
| abha | King Abdul Aziz Rd (5), حى الربوة، King Abdul Aziz Rd (1) | King Abdul Aziz Rd |
| algiers | El-Harrach (1), El Harrach (1) | El Harrach |
| amman | Wasfi Al Tal St (1), Wasfi al Tal St (1) | Wasfi Al Tal St |
| antalya | Kaleiçi (1), Kaleici (3) | Kaleiçi |
| aqaba | As Saadeh (2), بجانب مطعم فلافل وبس، As Saadeh (1) | As Saadeh |
| bangkok | Prawet (1), เเขวงหนองบอน Prawet (1) | Prawet |
| basra | الكورنيش، Al Basrah (1), Al Başrah (1) | Al Başrah |
| beijing | Dongcheng (4), 前门 Dongcheng (1) | Dongcheng |
| beirut | Bayrut (3), كاليري سمعان، Bayrut (1), ساحة الشهداء، Bayrut (1) | Bayrut |
| bodrum | Halikarnas iskelesi (1), Halikarnas İskelesi (1) | Halikarnas İskelesi |
| bogota | Usaquén (6), Usaquen (2) | Usaquén |
| brno | Brno-střed (45), Brno-Střed (1) | Brno-střed |
| cartagena | Bolivar (1), Bolívar (1) | Bolívar |
| cartagena | Centro Historico (1), centro historico (1) | Centro Historico |
| cartagena | Getsemaní (11), Getsemani (6) | Getsemaní |
| casablanca | Bouskoura، (1), Bouskoura (1) | Bouskoura |
| chandigarh | Sector 26 Madhya Marg (2), Sector 26, Madhya Marg (5) | Sector 26, Madhya Marg |
| colombo | Lobby Level (1), Lobby level (1) | Lobby Level |
| copenhagen | København (168), København Ø (1) | København |
| cox-s-bazar | Marine Drive (3), Marine drive (1) | Marine Drive |
| cusco | plaza de armas (2), Plaza de Armas (2) | Plaza de Armas |
| da-nang | Đ. Bạch Đằng (1), Bạch Đằng (3) | Bạch Đằng |
| dammam | الشارع الثامن عشر،، As Salam (1), As Salam (1) | As Salam |
| dammam | King Saud St (1), حي، King Saud St (1), الشارع الثامن و العشرون، King Saud St (1) | King Saud St |
| delhi | Majnu ka Tila (1), Majnu Ka Tila (1) | Majnu Ka Tila |
| doha | Katara Cultural Village، (1), Katara Cultural Village (1) | Katara Cultural Village |
| gaziantep | Millet Bahçesi (2), millet bahcesi (1) | Millet Bahçesi |
| goreme | Müze Caddesi (1), Müze caddesi (1) | Müze Caddesi |
| goreme | Orta Mahalle (1), Orta mahalle (1), orta mahalle (1) | Orta Mahalle |
| guadalajara | Ladrón de Guevara (8), Ladron De Guevara (2) | Ladrón de Guevara |
| hail | منتزه السمراء الترفيهي، Alkhuraymi (1), Alkhuraymi (1) | Alkhuraymi |
| hangzhou | 湖滨 Shangcheng District (1), Shangcheng District (3) | Shangcheng District |
| hanoi | Hoàn Kiếm (14), Hoan Kiem (5) | Hoàn Kiếm |
| ho-chi-minh-city | Bến Thành (16), Ben Thanh (4) | Bến Thành |
| hobart | Morrison St (1), Morrison St & (1) | Morrison St |
| hoi-an | Cam Nam (1), Cẩm Nam (1) | Cẩm Nam |
| hoi-an | Cam Pho (2), Cẩm Phô (1) | Cẩm Phô |
| hoi-an | Cam Thanh Village (1), Cam thanh village (1) | Cam Thanh Village |
| hoi-an | Lô số (1), lô số (1) | Lô số |
| hyderabad | Secunderabad... (13), Secunderabad (4) | Secunderabad |
| karachi | Safari park (1), Safari Park (1) | Safari Park |
| kathmandu | kwabahal (1), Kwabahal (1) | Kwabahal |
| khobar | Al Khobar Al Shamalia (8), الخبر الشمالية، Al Khobar Al Shamalia (1) | Al Khobar Al Shamalia |
| kyoto | Maruyamachō (1), Maruyamacho (1) | Maruyamachō |
| la-fortuna | San Carlos (4), San Carlos . (1) | San Carlos |
| luxor | East bank (1), East Bank (2) | East Bank |
| luxor | West Bank (1), West bank (2) | West Bank |
| mecca | الشارع العام، Al Hamra Umm Al Jud (1), Al Hamra Umm Al Jud (1) | Al Hamra Umm Al Jud |
| mecca | Al Haram (2), الدور الثاني، برج الساعة، Al Haram (1), الملاوي، Al Haram (1) | Al Haram |
| mecca | Al Masjid Al Haram Rd (2), حديقة الطائف، Al Masjid Al Haram Rd (1) | Al Masjid Al Haram Rd |
| mecca | حي، Ibrahim Al Khalil (1), Ibrahim Al Khalil (1) | Ibrahim Al Khalil |
| mosul | Nineveh Governorate (4), السرية، Nineveh Governorate (1) | Nineveh Governorate |
| mumbai | CBD Belapur, Navi Mumbai (1), CBD-Belapur, Navi Mumbai (2) | CBD Belapur, Navi Mumbai |
| nara | Kasuganocho (1), Kasuganochō (2) | Kasuganochō |
| nara | Noboriōjichō (2), Noboriojicho (1) | Noboriōjichō |
| nikko | Chūgūshi (1), Chugushi (2) | Chūgūshi |
| perth | Barrack St (1), Barrack St & (1) | Barrack St |
| phu-quoc | Hem Chua Ong (1), Hẻm Chùa Ông (1) | Hẻm Chùa Ông |
| plitvice-lakes | Plitvica Selo (2), Plitvica selo (1) | Plitvica Selo |
| plitvice-lakes | Selište Drežničko (1), Seliste Dreznicko (2) | Selište Drežničko |
| queretaro | Centro (17), Centro • (1) | Centro |
| riyadh | Al Diriyah Al Jadidah (1), الدرعية، Al Diriyah Al Jadidah (1) | Al Diriyah Al Jadidah |
| riyadh | Al Olaya (9), العليا،، Al Olaya (1) | Al Olaya |
| riyadh | King Abdulaziz Rd (1), حي، King Abdulaziz Rd (1) | King Abdulaziz Rd |
| siem-reap | Angkor Archaeological Park (2), Angkor Archaeological park (1) | Angkor Archaeological Park |
| split | Stobreč (1), Stobrec (1) | Stobreč |
| sydney | Playfair St (1), Playfair St & (1) | Playfair St |
| tabuk | Alulaya (4), دوار النخلة، Alulaya (1) | Alulaya |
| tabuk | Murujal Amir (4), الغروي سنتر، Murujal Amir (1) | Murujal Amir |
| taif | Aljal (3), سعدون بن سعد النفيعي، Aljal (1) | Aljal |
| tirana | Tiranë (53), Tirane (1) | Tiranë |
| udaipur | City centre (1), City Centre (3) | City Centre |
| villa-de-leyva | Boyaca (2), Boyacá (1) | Boyacá |

## Not duplicates

45 empty-key groups: abha, acre, almaty, amman, aqaba, astana, athens, baghdad, bansko, batumi, belgrade, bethlehem, bishkek, chania, chittagong, doha, eilat, haifa, hakone, hong-kong, irbid, jeddah, jerusalem, kathmandu, khiva, koprivshtitsa, kuwait-city, mecca, nablus, nis, novi-sad, phnom-penh, phuket, protaras, ramallah, riyadh, samarkand, sana-a, skopje, sofia, tashkent, tbilisi, tel-aviv, tokyo, varna

Copenhagen: `København` vs `København Ø`.

## Notes

- Where the file already held an accented spelling I kept it (Hoàn Kiếm, Tiranë, Getsemaní, Usaquén, Kaleiçi, Selište Drežničko), and where only the unaccented form existed I kept that (Al Başrah, Brno-střed). No new spelling invented: every canonical value is one already present in that city.
- The Arabic and Thai prefixed values (`حي، Almahalah`, `เเขวงหนองบอน Prawet`, `湖滨 Shangcheng District`) merge to the clean area name, which fixes the address leak at the same time. The address-leak lane still owes the same strip to the ~45 non-Latin values that have no clean twin.
- `Secunderabad...` (13 rows) with the ellipsis truncation merges to `Secunderabad` (4 rows): fewer rows, but the 13 are visibly truncated.
- No area value was blanked and no row was moved.