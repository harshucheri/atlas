# Every commit names the venues it touches

A commit message is the only record of why a change happened. When it claims work its
diff does not contain, every later pass reads the tree wrong and leaves no trace: on
30 December a commit's message said a venue's 199 rows had been retired and rebuilt,
its diff never touched the row, and a wrong price stayed live for twelve hours because
everyone who read the message believed the venue was fixed.

So a commit that touches a city file names what it touched, one venue per line:

    venues: delhi/272 Tamra
    venues: delhi/273 Shang Palace

A commit that touches no venue row says so:

    venues: none

`tools/venues_trailer_check.py` holds the list to the diff: every named venue must have
a row that changed, every changed row must be named, and a venue the message mentions
that the trailer omits is a failure. The third check is the one that catches the
30 December case.

The check runs before a push over the commits being pushed (the pre-push hook), and by
hand over the last twenty:

    python3 tools/venues_trailer_check.py
