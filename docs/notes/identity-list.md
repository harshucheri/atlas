# Rows with no place identity

A row whose link is a bare maps search query and lands on a results page has nothing to read: no venue
name, no address, no hours. It is not an hours problem and no amount of re-reading settles it. It goes
here, with what the link actually resolves to, so one pass can match each venue to a real place page
instead of spending a read per row to learn the same thing again.

The test is the landed page, not the link's shape: a `search/?api=1&query=...` link that carries a
`query_place_id` resolves to the place and is fine. A link with no place id, or one whose page comes
back headed "Results", has no identity.

| city | row | name | link | what it resolves to | seen |
| --- | --- | --- | --- | --- | --- |
| faridabad | 103 | Jagannath Temple | `search/?api=1&query=Jagannath+Temple+Sector+31+Gurgaon` | a "Results" list page, no place panel, no hours, no address | 2027-01-02 |
