# The 110 rows whose empty hours object was removed, 31 December

`hours_week: {}` carries no information and the canonical spelling in this schema is the key
absent - 72,837 rows already had it absent. These 110 keys were removed and nothing else was
touched. The 26 rows marked with a legacy string now show it: with the empty object gone the app
falls back to `hours`, which it could never reach while the object was there.

| city | row | name | legacy hours string |
|---|---|---|---|
| ahmedabad | 92 | Campanella - Rooftop Restro-Café | Daily 12:00-12:00 |
| ahmedabad | 97 | Nutsweet - The Dessert Lounge | Daily 14:00-14:00 |
| ahmedabad | 174 | K's Charcoal Ahmedabad | Daily 12:00-12:00 |
| ahmedabad | 201 | Basil The OtherSide | Daily 15:00-15:00 |
| amsterdam | 157 | MOS |  |
| amsterdam | 201 | Casa Nostra |  |
| barcelona | 33 | Sant Miquel del Fai |  |
| barcelona | 120 | Bemba Smash Burger |  |
| barcelona | 180 | Pizzeria Bar Ottantotto |  |
| barcelona | 192 | Albé Barcelona |  |
| barcelona | 239 | Can Dende |  |
| barcelona | 252 | paradero \| Barcelona |  |
| barcelona | 261 | Breakfast Club Brunch Barcelona |  |
| barcelona | 266 | Koy Shunka |  |
| barcelona | 312 | Restaurant Hofmann |  |
| barcelona | 328 | Chennai Masala Dosa |  |
| barcelona | 333 | Mont Bar |  |
| barcelona | 336 | Compartir Barcelona |  |
| berlin | 222 | The Greens - Coffee & Plants | Mon closed; Tue closed; Wed closed; Sat closed; Sun closed |
| bologna | 141 | Yuzuya |  |
| bologna | 168 | Le Golosità Di Nonna Aurora |  |
| bologna | 174 | Da Cesari |  |
| bologna | 191 | Osteria Santa Caterina |  |
| bologna | 221 | Ristorante Pizzeria Pinterrè |  |
| bologna | 239 | Il Portico di San Donato |  |
| bologna | 253 | I Matti Anni 30 |  |
| bologna | 257 | Trattoria Boni |  |
| bologna | 266 | All'Osteria Bottega |  |
| bologna | 279 | Ristorante Pizzeria Valfiore |  |
| bremen | 42 | Wuseum | Mon closed; Tue closed; Wed closed; Thu closed; Fri closed;  |
| brighton | 63 | RYBKA (the fish likes to swim) | Mon closed; Tue closed; Wed closed; Thu closed; Fri closed;  |
| budapest | 75 | Holocaust Memorial Center |  |
| budapest | 148 | Vaslap hamburgers |  |
| budapest | 283 | Shrimpy Food Bar |  |
| delhi | 15 | Infinity Arcade |  |
| delhi | 29 | Lazer X Arena |  |
| delhi | 256 | Viva All Day Dining |  |
| delhi | 452 | K3 |  |
| faridabad | 22 | Skycrest Gaming Cafe |  |
| faridabad | 28 | Bowling & Beyond |  |
| faridabad | 57 | Singh Sabha Gurudwara |  |
| faridabad | 135 | Baag Wala Mandir Chandila Badoli |  |
| florence | 127 | Ristorante Mario Alla Querciola |  |
| florence | 230 | Le Vespe Cafè |  |
| gurgaon | 20 | Zoreko - Gurugram |  |
| hamburg | 90 | philipps Restaurant |  |
| hamburg | 91 | Le Golden Igel |  |
| hamburg | 110 | Sugarfree Hamburg |  |
| hamburg | 152 | Nasch |  |
| hamburg | 185 | am kai \| restaurant. seafood. drinks. elbblick |  |
| hamburg | 209 | Ristorante Alitalia |  |
| kolkata | 263 | Bunosilo Artisanal |  |
| krakow | 107 | Bread & Butter Breakfast & Brunch Kraków | Mon closed; Tue closed; Wed closed; Sat closed; Sun closed |
| leeds | 24 | M&S Archive | Mon closed; Tue closed; Wed closed; Thu closed; Fri closed;  |
| lisbon | 136 | Mercearia do Século |  |
| lisbon | 222 | PONTO COM Sabores - Restaurante Em Lisboa |  |
| lisbon | 226 | A Provinciana |  |
| lisbon | 270 | River Steakhouse |  |
| lisbon | 314 | Osteria - Cucina di Amici |  |
| london | 63 | Battersea Park |  |
| london | 75 | Kyoto Garden |  |
| london | 87 | Holland Park |  |
| london | 106 | E Pellicci |  |
| london | 128 | Jam Delish Islington |  |
| london | 138 | Double J's Cafe |  |
| london | 190 | Wild Thyme London |  |
| london | 205 | Grasso |  |
| london | 270 | Akoko |  |
| london | 334 | Da Mario Covent Garden |  |
| london | 354 | Ikoyi Restaurant |  |
| madrid | 118 | Frutas Prohibidas – Brunch y Café de Especialidad en Madrid |  |
| malaga | 82 | Restaurante Italiano Da Saveria |  |
| malaga | 107 | Lettus Larios - Healthy Food |  |
| milan | 14 | Farm 65 - Culinary Hub in Milan | Mon closed; Tue closed; Wed closed; Thu closed; Fri closed;  |
| milan | 198 | Trattoria Trippa | Mon closed; Tue closed; Wed closed; Thu closed; Fri closed;  |
| milan | 219 | Trattoria Milanese | Mon closed; Tue closed; Wed closed; Thu closed; Fri closed;  |
| milan | 276 | Ratanà | Mon closed; Tue closed; Wed closed; Thu closed; Fri closed;  |
| milan | 291 | Trattoria Mirta | Mon closed; Tue closed; Wed closed; Thu closed; Fri closed;  |
| milan | 312 | BLUES CANAL | Mon closed; Tue closed; Wed closed; Thu closed; Fri closed;  |
| milan | 357 | Trattoria de la Trebia Milano | Mon closed; Tue closed; Wed closed; Thu closed; Fri closed;  |
| milan | 360 | Trattoria del Pescatore | Mon closed; Tue closed; Wed closed; Thu closed; Fri closed;  |
| montpellier | 48 | Takkito | Mon closed; Tue closed; Wed closed; Thu closed; Fri closed;  |
| montpellier | 71 | Le Raffiné | Mon closed; Tue closed; Wed closed; Thu closed; Fri closed;  |
| montreal | 14 | Redpath Museum | Mon closed; Tue closed; Wed closed; Thu closed; Fri closed;  |
| montreal | 60 | Pizza Il Focolaio | Mon closed; Tue closed; Wed closed; Thu closed; Fri closed;  |
| montreal | 71 | Lola Rosa Milton | Mon closed; Tue closed; Wed closed; Thu closed; Fri closed;  |
| naples | 161 | Mangi & Bevi |  |
| odz | 62 | Miska u Liska | Mon closed; Tue closed; Wed closed; Thu closed; Fri closed;  |
| odz | 90 | Restauracja Piwnica Łódzka | Mon closed; Tue closed; Wed closed; Thu closed; Fri closed;  |
| paris | 27 | Jardin du Luxembourg |  |
| paris | 159 | Zakuro |  |
| paris | 191 | Chez Haki |  |
| paris | 203 | My Noodles |  |
| paris | 256 | GEMÜSE - Berliner Kebap |  |
| paris | 275 | Le Sens Unique |  |
| paris | 313 | Sanukiya |  |
| rotterdam | 19 | Arboretum trompenburg | Mon closed; Tue closed; Wed closed; Thu closed; Fri closed;  |
| rotterdam | 60 | Restaurant Langoest | Mon closed; Tue closed; Wed closed; Thu closed; Fri closed;  |
| santiago-de-compostela | 103 | Parrilla O Establo |  |
| santiago-de-compostela | 112 | ANACO. |  |
| turin | 122 | Il Vicolo |  |
| turin | 135 | L'Acino Restaurant |  |
| turin | 179 | Brün - Buona Pasta Fresca |  |
| turin | 210 | A Casa di Pulcinella |  |
| venice | 172 | Osteria al Cicheto |  |
| venice | 184 | Trattoria Da Gigio |  |
| venice | 188 | Trattoria Bar Pontini |  |
| venice | 248 | Osteria Al Pozzo Roverso |  |
| venice | 272 | Ristorante San Trovaso |  |
| venice | 281 | La Palanca |  |
