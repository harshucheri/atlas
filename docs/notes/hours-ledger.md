# Hours ledger

Dated decisions that a later reader would otherwise have to re-derive. One entry per judgement,
written when it was made, naming the rows so it can be checked.

## 2 Jan 2027

**Poznan, Restauracja Ratuszova A.D. 1954 Stary Rynek Poznan - left as incomplete_label_set.**
Seen and judged, not missed. The row's page carries a booking date range ("Tuesday, January 12 to
Wednesday, January 13") and no weekday hours panel. It is a restaurant, so hotel_booking_panel is
the wrong name for it, and re-cutting Poznan a third time for one row's label is not worth the
patch. If the class list ever gains a "booking_panel" name that is not hotel-specific, this row is
the first one to move.

**The date-range label bug (found on Stockholm's six identity rows).** The label matcher read a
booking panel's date range as a weekday label, because "Tuesday, March 2 to Wednesday, March 3"
starts with a weekday name. Two consequences, both fixed in build/build_patch.py: a label carrying
"to" and two calendar dates is dropped before any label parsing, and the kind of panel is decided
before the row's name is judged. Cost check across every raw harvest held at the time - Stockholm
15, Poznan 15, Frankfurt 4, Brussels 7, Bengaluru 10 date-range rows - no row was ever filled from
one; all were held. So the cost was a wrong label, not a wrong week.

**Identity audit across the cities already done (are any identity holds really booking panels?).**
Asked of every city, answered from the live files at HEAD 90c1165 plus the raw harvests held:
- Brussels 0 identity holds. Poznan 0 (the five were re-cut: one filled, four hotel_booking_panel).
  Stockholm 0 (the six were re-cut to hotel_booking_panel). None.
- Frankfurt 1: Kroren Restaurant (Loulan Xinjiang), and it carries seven weekday labels, so it is a
  name question on a page that has hours. A genuine identity hold.
- Bengaluru 29: none is a booking panel. All 29 have no weekday labels at all, which under today's
  naming is a read failure (reached_no_panel), not an identity question. They were written by an
  earlier pass, not by this lane, and were left alone pending a decision on whether to re-class
  them as their own 29-row patch.

**The stale-CDN trap: read city files at the commit sha, never from raw.githubusercontent's branch path.**
2 Jan, found on Stockholm. After the publisher applied the Stockholm patch, `raw.githubusercontent.com/harshucheri/atlas/main/data/cities/stockholm.json`
still returned the pre-patch file: 226 rows, zero weeks, zero holds. Adding a cache-busting query
string did not help. The file at HEAD (`raw.githubusercontent.com/harshucheri/atlas/<sha>/data/cities/stockholm.json`,
sha from `api.github.com/repos/harshucheri/atlas/commits?per_page=1`) showed 160 weeks and 52 holds,
which is what the publisher had committed. A lane that reads the branch path after a patch reports a
false zero, and a false zero reads exactly like a city nobody has done.
Rule from here: every count that goes into a report is read at the commit sha. The dry-run's own
input file is fetched the same way, so a dry run is never validated against a file older than the
one the patch will land on. The publisher's note on the same commit - "when a count disagrees with
the applier, assume the applier" - is the same lesson from the other side.

**"Changed" is not "changed state".** 2 Jan, Jeddah. Nine of the 24 rows were already named-empty;
the patch rewrote them with fresh evidence, so the applier counted 24 changed while only one row
actually moved state. Closing numbers come from the file read after the patch, never from
before + changed: 193 with a week + 10 named-empty + 14 held = 217, and the file agrees.

**No mechanical prefix rule for identity. Decided 2 Jan, Bengaluru's 29 identity rows.**
The temptation was to accept a heading that is a prefix of the row name (or the reverse) as the same
venue, which is true often enough to look like a rule. Checked against the twenty rows that have a
full week and a differently-named heading, it fails twice in a way that matters: "Timezone | Nexus
Mall - Bengaluru" and "Timezone | Orion Mall - Bengaluru" both land on a page headed just
"Timezone", the brand page, so a prefix rule fills each mall branch with whichever branch's hours
the brand page happens to show. Uttari Betta is the same fault from the other side: the heading is
the hill, the row is a paid trek product by a named operator. A rule that can put another venue's
hours on a row is worse than any number of holds. So identity stays a per-pair human decision, and
a pair that a person has judged goes on tools/hours_identity_allowlist.json with its reason - never
on a pattern.

**Bengaluru's activity tab holds ticketing products, not places. Content observation, 2 Jan.**
Twenty of the twenty-nine identity rows are district.in (and one museumsofindia) listings: a game
theatre's slot-booking page, a parasailing session at Jakkur aerodrome, a Kodaikanal weekend trip
sold from Bengaluru, three separate Uttari Betta treks. Their pages are products with a price and a
date, not a venue with hours, so no amount of re-reading gives them a week. This is the second city
where a tab is a business list rather than a place list - Ankara's twelve tour agencies were the
first - and the count is being kept before anything is decided about it. Two cities is not a
pattern; five would be.

**What an identity-allowlist entry must carry, and what opens the gate. 2 Jan, after the publisher's flag.**
The first two entries leaned on a sentence ("judged by a person") that nothing on the applier's side
could check. The bar now is: `row` (the row's name), `place_id` (the id the ROW'S OWN LINK spells -
not the page's id, not an id copied from a read), `landed_h1` (the exact heading, character for
character), `reason` (the judgement, which is a note and no longer the thing that opens the gate),
and `added`. The applier refuses to load an entry missing any of them, and at fill time it passes a
row only when the entry's `landed_h1` matches the page's heading exactly AND the entry's `place_id`
is one the row's own link spells. Fail closed: a row whose link carries no place id cannot be
allowlisted at all.
Check of the two entries at the bar: Forni Rossi 543 passed on its own (its link spells
ChIJBYykGYFbBEcRIOGpfHSzCrM). Eat Meat did NOT - it carried the landed page's ftid spelling
0x487bb38cb48b58cf:0x755decd684777068 while the row's link spells ChIJz1iLtIyze0gRaHB3hNbsXXU - so
the entry was corrected to the link's spelling rather than removed: same place, and now the id in the
file is the id that is checked. Two spellings of one id is the fault this pipeline keeps paying for.

**Which applier is authoritative, and the difference that matters.** 2 Jan. Two copies of
tools/apply_hours.py were in circulation: the one in this repo, and one from the hours lane. They differ
in one place that decides whether the gate means anything.

This repo's copy passes an allowlisted row only when the entry's landed heading matches the page's
heading exactly **and** the entry's place id, normalised, is one the row's own link states. There is no
name branch: a matching row name on its own opens nothing.

The lane's copy checked the heading, then passed on `entry.row == row_name` before it looked at any id,
and carried the id check only in the fallback branch. A matching name is a string, not evidence, so that
copy re-opens the hole the allowlist was tightened to close. It was read, compared and not taken; the
lane has been asked to pull this one and delete its name branch.

The rule for a future reader: this repo's copy is authoritative. If a copy from a lane differs anywhere
in the gate, the difference is the thing to look at before the file is, and a newer timestamp is not a
reason to prefer it.

**An allowlist entry spells the id the way the row's link spells it.** 2 Jan. The same place has two
spellings - the `ChIJ…` token and the `0x…:0x…` pair - and the applier normalises both to one id, so an
entry written in either form passes today. It is still written in the form the row's own link uses, so
the gate does not depend on the normaliser being right. Both entries on file pass either way; that is
exactly the kind of thing that is true until it is not, and the cost of writing the link's own spelling
is nothing.
