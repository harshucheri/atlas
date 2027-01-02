#!/usr/bin/env python3
"""Apply one city's hours batch.

This is a WRITE tool: it has no --apply flag and no dry run. Invoking it writes the city
file. Its safety comes from its preconditions - the patch's row count, the rows' place ids,
and the day values it is given - not from a preview, so do not invoke it looking for one.
30 Dec: recorded after a batch was written while a dry run was being looked for.

Usage: tools/apply_hours.py <city> <batch.zip>
"""
import json,os,sys,zipfile,re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile
import hours_gate
import locality_gate
import placeid
import identity_allowlist
# The gate folds a heading and a name with the same helper the allowlist uses, so the two sides
# cannot drift: this alias is the binding, and without it every fill row raised NameError here.
_flat = identity_allowlist._flat
import patch_counts
# The date a write records is the date it was made. This was hardcoded to
# 2026-12-29, which stamped every later batch with a day that had already passed.
from datetime import datetime, timezone, timedelta
TODAY = datetime.now(timezone(timedelta(hours=5, minutes=30))).date().isoformat()

# 31 Dec, main's rule: the identity evidence a read was cut against belongs on the row, not only in
# the patch. This applier read landed_h1 and landed_address, checked them, and then dropped them, so
# every batch that shipped a fill without an address lost the fact the moment it landed - 38 rows of
# chunk 6 had to be re-read and topped up in a second pass. tools/apply_id_repair.py already writes
# both fields on the row it repairs; this is the same write, applied to whatever the patch states, so
# a row carries the page it was read from no matter which applier read it.
EVIDENCE_FIELDS = ('landed_h1', 'landed_address')
evidence_rows = 0
evidence_replaced = []

def write_hours_string(row, pr):
    """Put the patch's human-readable week on the row when it states one.

    2 January: `hours` sat in KNOWN_KEYS and nothing ever wrote it, so every patch that carried the
    string had it accepted and silently dropped - the exact failure the comment on KNOWN_KEYS warns
    about. It is not a legacy field: 10,851 rows in the tree carry one, and the app renders it for a
    row with no week, so a patch that states it gets it written. An empty string is silence, not a
    value, and never overwrites what the row holds.

    The assignment is `row['hours']`, and the applier's loop variable is `r`. A search for
    `r['hours']` therefore finds nothing in this file: check for a key by the bare key, then read the
    lines, never by a variable name guessed from the caller. docs/notes/patch-writing.md has the
    longer version.
    """
    v = pr.get('hours')
    if isinstance(v, str) and v.strip():
        row['hours'] = v.strip()
        return True
    return False


def write_evidence(row, pr):
    """Put the patch's landed h1 and address on the row, the way apply_id_repair does.

    Only fields the patch actually states are written, and an empty string never overwrites a value
    already on the row: a patch that carries no address says nothing about the address, and silence
    is not evidence. A row that already carries a different value is overwritten - the newer read is
    the better evidence - but it is named in the report, because a silent replace is how a field
    stops meaning what it says.
    """
    # 2 Jan, main's rule: an identity hold means the read landed on a different venue, so the heading
    # it landed on is not this row's heading. Writing it here records a wrong fact in the field a reader
    # trusts most - "Sri Jagannath Society of Greater Chicago" sitting on a Hyderabad temple is worse
    # than an empty field, because an empty field says nothing and a wrong name says something false.
    # For every other hold class the heading is the row's own and the hold is about the panels, so the
    # evidence stays. Only identity withholds it.
    if str(pr.get('hold') or pr.get('hold_kind') or '').strip() == 'identity':
        return False
    global evidence_rows
    wrote = False
    for fld in EVIDENCE_FIELDS:
        v = (pr.get(fld) or '').strip()
        if not v:
            continue
        if row.get(fld) and row.get(fld) != v:
            evidence_replaced.append((row.get('name') or '', fld))
        if row.get(fld) != v:
            row[fld] = v
            wrote = True
    if wrote:
        evidence_rows += 1
    return wrote
def detect(raw,d):
    # returns dump(doc) -> text reproducing raw
    # 29 Dec: Riyadh is a single compact line and this function did not know that
    # shape, so the batch died on an assert rather than writing. Four shapes are
    # now named: one line, one compact row per line, indent 1, indent 2.
    if isinstance(d,list):
        body='['+',\n'.join(json.dumps(r,ensure_ascii=False,separators=(',',':')) for r in d)+']'
        for tail in ('\n',''):
            if body+tail==raw: return (lambda doc: body_of(doc)+tail)
    flat=json.dumps(d,ensure_ascii=False,separators=(',',':'))
    for tail in ('\n',''):
        if flat+tail==raw: return (lambda doc,tail=tail: json.dumps(doc,ensure_ascii=False,separators=(',',':'))+tail)
    # 29 Dec, after the has_menu pass: there are six shapes, not four. Toronto and
    # Mumbai are indent 1 with no trailing newline; Delhi is indent 1 with one;
    # 485 files are one compact row per line with a trailing newline.
    if isinstance(d,list):
        for tail in ('\n',''):
            if body+tail==raw: return (lambda doc,tail=tail: body_of(doc)+tail)
    for ind in (1,2):
        for tail in ('','\n'):
            if json.dumps(d,ensure_ascii=False,indent=ind)+tail==raw:
                return (lambda doc,ind=ind,tail=tail: json.dumps(doc,ensure_ascii=False,indent=ind)+tail)
    for ind in (1,2):
        s=json.dumps(d,ensure_ascii=False,indent=ind)
        for tail in ('\n',''):
            if s+tail==raw: return (lambda doc,ind=ind,tail=tail: json.dumps(doc,ensure_ascii=False,indent=ind)+tail)
    return None
def body_of(doc):
    return '['+',\n'.join(json.dumps(r,ensure_ascii=False,separators=(',',':')) for r in doc)+']'
# A day may hold a list of windows, or null - and null is not an empty list: an empty list
# is a printed closure, null is a day with nothing printed at all. Coercing null to [] here
# would make the two compare equal and let a patch land on a row it was not cut against.
def norm(hw): return {k:([list(x) for x in v] if isinstance(v,(list,tuple)) else v)
                     for k,v in (hw or {}).items()}
KNOWN_KEYS={'link','name','city','city_file','hours_week','hours','hours_note','hours_source',
            'unknown_days','why','source','source_url','source_quote','kind',
            # Conversion patches (24:15 -> overnight, empty tables) carry three more keys:
            # place_id is the key they arrive on, prior_state is the bad value the patch was
            # cut against, converted_from_patch is provenance. The first two are used here;
            # the third is recorded by the lane's own patch file and adds nothing to the row.
            'place_id','prior_state','converted_from_patch',
            # 31 Dec: a named-empty arrives as a row with its class on it.
            'named_empty_class',
            # 31 Dec, batch 28: the lane's own marker on a row it read and found no week on. It says
            # nothing the class does not, and it is here so a patch that carries it is applied rather
            # than refused for a word this side had not seen.
            'named_empty',
            # 30 Dec: the conversion patches name the week they were cut against as
            # expected_hours_week. Without it in this list the whole batch is refused as
            # carrying an unknown key, which is how 142 rows would have died on arrival.
            'expected_hours_week',
            # 30 Dec: a provenance patch names the week it was cut against as `replaces`.
            # It is the same precondition as prior_state, not a source name.
            'replaces',
            # 30 Dec: the parser stopped guessing on pages that carry three or more complete
            # seven-day panels. Such a row ships needs_human_read with the panel count and the
            # status instead of a week, so the batch must be able to carry those keys; the
            # panels themselves stay in the lane's record and the row's note.
            'needs_human_read','panel_count','panel_status',
            # 31 Dec: a fill whose link does not carry the row's own place id must say which
            # place page it was read from. That is the difference between a method and a
            # shortcut: Surat filled 58 rows from a name search and none of them said so.
            'resolved_place_id',
            # 31 Dec: a row the lane read and deliberately did not ship. A row with no week and
            # no note is ambiguous between held and never read, and those are the two states
            # that most need telling apart: one deserves a re-read first and the other does not.
            # `hold` names the kind, `why` says what was seen. The row carries both.
            'hold',
            # 31 Dec: js7 reports which route produced a week - hoursAnchor, hoursAnchorText and
            # hoursBasis. A week that knows how it was found can be re-checked when a route turns out
            # to be wrong; a week that does not cannot, which is why the two harvester holes were
            # invisible for two days. They are recorded on the row, not dropped as provenance noise.
            'hours_anchor','hours_anchor_text','hours_basis','hours_opened',
            # 31 Dec: the lane writes the kind as `hold_kind`, the applier has always read `hold`.
            # Two spellings of one fact is the thing this pipeline keeps paying for, so both are read
            # here and the row keeps the one field the app reads.
            'hold_kind',
            # 31 Dec, batch 27: a legacy hold arrives as hours_hold: true with the free-text value it is
            # holding on legacy_hours_text. The kind is what groups it (holiday_override_window) and the
            # why says what was seen; the free-text value is the evidence the hold exists for, and it
            # stays on the row untouched, so the patch names it rather than carrying it away.
            'hours_hold',
            'legacy_hours_text',
            # 31 Dec, batch 28: the identity evidence a fill was cut against. landed_h1 and landed_address
            # are consumed by the gate below, which refuses a fill carrying neither and a fill whose h1
            # does not carry the row name. landed_url, read_note and labels_complete are the lane's own
            # record of the read; the patch file is where they are kept, not the row.
            # 31 Dec, main's rule: landed_h1 and landed_address are no longer consumed and dropped. The
            # gate still checks them, and write_evidence() then puts them on the row the way
            # apply_id_repair does, so a batch's evidence survives its own apply.
            'landed_h1',
            'landed_address',
            'landed_url',
            'read_note',
            # 2 Jan: the same kind of record for a read whose page carried no address block - the lane
            # writes what the page did and did not show, and what the week was read from. It is evidence
            # about the read, not a fact about the venue, so it stays in the patch file beside read_note
            # rather than landing on the seven rows that carry it when the other forty-six carry nothing.
            'address_note',
            'labels_complete',
            # 31 Dec: the closure flag. The app reads row.closed === true and renders "Closed
            # permanently", so the field is a boolean and nothing else spells it. It goes one way:
            # a patch may set it, never clear it, because a reopening is the reopening watch's
            # decision. The evidence travels in hours_note.
            'closed',
    'landed_lat',
    'landed_lng'}
# Every key the applier accepts is classified here as either landing on the row or being consumed
# without landing, and the check below refuses to load if any key is in neither list. That is what
# stops the next `hours`: a key added to KNOWN_KEYS without a writer used to be accepted and dropped
# in silence, which is how a patch could report success with its string nowhere on the row.
WRITTEN_KEYS = {
    'hours_week', 'hours', 'hours_note', 'hours_source', 'hours_anchor', 'hours_anchor_text',
    'hours_basis', 'hours_opened', 'closed', 'named_empty_class', 'needs_human_read',
    'panel_count', 'panel_status', 'hold', 'hours_hold', 'legacy_hours_text',
    'landed_h1', 'landed_address',
}
CHECKED_KEYS = {
    # consumed as a precondition, an identity, or a lane record the patch file keeps
    'link', 'name', 'city', 'city_file', 'kind', 'place_id', 'resolved_place_id',
    'prior_state', 'expected_hours_week', 'replaces', 'converted_from_patch',
    'named_empty', 'why', 'source', 'source_url', 'source_quote', 'unknown_days',
    'hold_kind', 'landed_url', 'read_note', 'address_note', 'labels_complete',
    # 2 Jan: the coordinates of the page a fill was read from. Consumed by the locality gate as a
    # precondition rather than written onto the row - the row keeps its own coordinates.
    'landed_lat', 'landed_lng',
}
_unclassified = KNOWN_KEYS - WRITTEN_KEYS - CHECKED_KEYS
if _unclassified:
    raise SystemExit('apply_hours: these keys are accepted but classified neither as written nor as '
                     'checked, so a patch could carry them and have them silently dropped: %s'
                     % ', '.join(sorted(_unclassified)))

# The kinds a hold may be. A hold whose kind is not on this list is refused rather than
# written, for the same reason an unrecognised patch key is: a hold nobody can group is a
# silence with a label on it, and the whole point of the field is that it can be counted.
# The classes a named-empty may carry. 31 Dec: the lane cuts a named-empty as a row with its class
# on it, and the class is the whole point - a named-empty with no class is a row nobody can group a
# year from now, and one with the wrong class is worse because it looks answerable. An unknown class
# is refused and named, the same way an unknown hold kind is.
EMPTY_CLASSES={'no_week_published','open_access_land','no_hours_published','no_venue_here',
               # 2 Jan, main's ruling: the data must not pretend two different amounts of proof are
               # the same. no_week_published says the venue publishes no week and a second source was
               # read - its own site or its own Facebook page. no_week_single_source says the Google
               # page shows a status line and no table (or offers "Add hours") and the venue has no
               # site of its own to read at all, so there is no second source to be had. The app may
               # draw both the same way; the row keeps which one it is, with the basis in its note.
               'no_week_single_source'}
# 2 Jan: an explicit allowlist for the one shape the name gate cannot pass honestly. Google's
# heading for a venue is sometimes thinner than the row's own name - Poznan's "Forni Rossi 543
# Pizza Napoletana & Detroit Style Pizza" lands on a page headed "Forni Rossi Pizza Napoletana &
# Detroit Slice Pizza". The gate below is right to refuse that: a fill needs its identity checked,
# and a similarity score in front of every fill is a guess wearing a number. So a pair that a
# person has looked at and decided goes on a short keyed list with its reason, and the gate stays
# exactly as strict for everything not on it. The list is printed on every run so it cannot grow
# quietly: an allowlist nobody can see the size of is a gate with a hole in it.
_ALLOWLIST_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hours_identity_allowlist.json')
IDENTITY_ALLOWLIST = identity_allowlist.load(_ALLOWLIST_PATH)
allowlisted = []


HOLD_KINDS={'needs_human_read','incomplete_label_set','empty_table','duplicate_name','already_done',
            # 31 Dec: seven complete weekday labels and a panel that came back with no week at
            # all. That is the parser failing on a page shape, not a label set that came up
            # short, and lumping the two together hides a bug behind a data note. Bremen's
            # Wuseum and the eight Milan trattorias are one shape failing, not nine misses.
            'labels_without_week',
            # 31 Dec: reverify is the one kind that may sit beside a week. It says the week the
            # row ships could not be confirmed on a re-read and asserts nothing about the value.
            # Without it that state is lost: the row looks verified and is not.
            'reverify',
            # 31 Dec, batch 27: a row carrying a legacy free-text hours value whose page, read today,
            # returns holiday hours for 31 December and 1 January. It is a hold about the window, not
            # about the venue: the week exists, it is just hidden behind an override until 2 January,
            # and the kind has to say so or the row is re-scanned instead of re-read.
            'holiday_override_window',
            # 31 Dec: the row's link and its place id point at different businesses, or the page's
            # title is not the row's name. Nothing about its hours can be trusted until a person
            # decides which venue the row is, so it is held rather than read again.
            'identity',
            # 2 Jan 2027, main's ruling - two classes that were being carried as
            # incomplete_label_set and hid two different faults behind one name.
            # hotel_booking_panel: the page renders a booking panel with a date range and no
            # weekday hours panel, so no re-read through the place page can fill it; the route
            # is the venue's own site.
            # multi_week_page: the page prints several genuinely different weeks and nothing on
            # it says which is the venue's. Read and refused, not never reached.
            'hotel_booking_panel','multi_week_page',
            # 2 Jan 2027: reached_no_panel is a failure of the READ, not a fact about the place -
            # the search landed on a list and no place panel was ever seen. It is kept out of
            # no_week_published, which is a claim that the page publishes no table.
            'reached_no_panel'}
# The patch's own arithmetic, checked before a row is read. Over five batches the lane's summary
# line drifted by seventeen rows - 146 filled against the 129 it reported - and nothing in the
# pipeline could tell, because a counts block nobody reconciles is a caption rather than a check.
# filled + named_empty + held must equal the rows the patch says were read.
def _check_census(d, name):
    """A budget that never reached the work is not a city with no work.

    Nine batch-6 cities ran on a 25-second budget that expired before they reached their row and
    produced empty ledgers that read as "nothing to do". The census says how many rows there were to
    read; the read count says how many were actually read. A patch that reports a census and reads
    none of it is a timeout wearing a result's clothes.

    From 31 December every patch carries census_rows and rows_read, and a patch that omits either is
    refused: from batch 8 forward both are standard, so a patch without them is a re-send of something
    older or a regression.
    """
    c = d.get('counts') or {}
    if not isinstance(c, dict):
        return
    census, read = c.get('census_rows'), c.get('rows_read')
    if census is None or read is None:
        # Batches before 8 carry the same two facts under the older names city_rows and read. They
        # are the same information, so they are read rather than refused - but a patch carrying
        # neither pair is refused, because then there is nothing to check.
        census, read = c.get('city_rows'), c.get('read')
        if census is not None and read is not None:
            print('%s: census from the older names city_rows/read (%d / %d)' % (name, census, read))
        else:
            raise SystemExit('%s: counts carries no census_rows/rows_read and no city_rows/read - '
                             'refusing. A patch that says neither how much there was to read nor how '
                             'much it read cannot be told from a timeout' % name)
    if not isinstance(census, int) or not isinstance(read, int):
        raise SystemExit('%s: census_rows/rows_read must be integers, got %r/%r' % (name, census, read))
    if census > 0 and read == 0:
        raise SystemExit('%s: the census says %d rows to read and the patch read none of them - '
                         'refusing. A budget that expired before the work is not a city with no work'
                         % (name, census))


def _check_counts(d, name):
    c = d.get('counts') or {}
    if not isinstance(c, dict) or 'read' not in c:
        return
    parts = {k: c.get(k, 0) for k in ('filled', 'named_empty', 'held')}
    if any(not isinstance(v, int) for v in parts.values()):
        raise SystemExit('%s: counts carries a non-integer in filled/named_empty/held: %r'
                         % (name, parts))
    total = sum(parts.values())
    if total != c['read']:
        # 2 Jan: a refused row is not counted in this sum, so a batch whose rows were all refused stopped
        # here without ever saying why. Taipei's 89 were refused row by row and the run printed only the
        # caption mismatch - the reasons existed in the refusals list and were never shown. Print them
        # before the caption is judged: a refusal the applier cannot explain is one the reader guesses at.
        _ref = globals().get('refused') or []
        _miss = globals().get('missing') or []
        if _miss:
            print('%s: %d patch row(s) matched no row in the file:' % (name, len(_miss)))
            for _m in _miss[:20]:
                print('  %s' % (_m,))
        if _ref:
            print('%s: %d row(s) were refused before this caption check:' % (name, len(_ref)))
            for _r in _ref[:40]:
                print('  %s: %s' % (_r.get('name') or _r.get('link') or '(unnamed)',
                                    '; '.join(_r.get('reasons') or [])))
            if len(_ref) > 40:
                print('  (%d more refused rows not shown)' % (len(_ref) - 40))
        raise SystemExit('%s: filled %d + named_empty %d + held %d = %d, but the patch says %d rows '
                         'were read - refusing rather than shipping a caption that does not add up'
                         % (name, parts['filled'], parts['named_empty'], parts['held'], total, c['read']))


city=sys.argv[1]; zp=sys.argv[2]
DRY = '--dry-run' in sys.argv
d=json.loads(zipfile.ZipFile(zp).read('patch.json').decode('utf-8'))
_check_census(d, os.path.basename(zp))
_check_counts(d, os.path.basename(zp))
# The batch names the city twice: applies_to is the atlas city, cities is the builder's
# working copy, which can be called anything (lahore_mini.json for lahore). Either is
# evidence of the city; the per-row link match below is what actually places a row.
# applies_to arrives two ways: the city name, or the file path. Both mean the city, so both
# are accepted and normalised here rather than failing and needing a hand fix per batch.
# The canonical form is the city name; a path is accepted and reported so the lane can see it.
_raw_to = (d.get('applies_to') or '').strip()
_to = _raw_to[:-5] if _raw_to.endswith('.json') else _raw_to
if _to.startswith('data/cities/'):
    _to = _to.rsplit('/', 1)[-1]
assert (_to == city
        or any(str(c).endswith(f'{city}.json') for c in d.get('cities', []))), (city, d.get('cities'), d.get('applies_to'))
if _raw_to != city:
    print('applies_to %r normalised to %r - the canonical form is the city name' % (_raw_to, city))
p=f'data/cities/{city}.json'
doc,rows,dump,shape=cityfile.load(p)
print('layout:',shape)
print('identity allowlist: %d entr%s' % (len(IDENTITY_ALLOWLIST), 'y' if len(IDENTITY_ALLOWLIST) == 1 else 'ies'))
# A row is placed by place id first and by link second. Both lanes ship a bare
# place_id now, and a link can be written three ways (/maps/search/?...query_place_id=,
# /maps/place/?q=place_id:, and the permalink's !19s form) - keying on the string is how
# a 68-row merge matched nothing on 30 Dec while reporting a clean zero.
_PID = re.compile(r'(?:place_id[=:]|!19s)([A-Za-z0-9_-]{10,})')
def _pid(s):
    m = _PID.search(s or '')
    return m.group(1) if m else None

def _ident(link):
    """The row's own place identity, whichever spelling the link uses.

    _pid reads only query_place_id and !19s. A feature-id place link carries its id after !1s as
    0x..:0x.., and a hold patch that names that id has to be able to reach the row - Goa's Colva
    Beach is two rows with one name, so the name cannot settle it and the id must.
    """
    m = _pid(link)
    if m:
        return m
    m = re.search(r'ChIJ[A-Za-z0-9_-]{10,}', link or '')
    if m:
        return m.group(0)
    m = re.search(r'1s0x[0-9a-f]+:0x[0-9a-f]+', link or '')
    return m.group(0) if m else ''
def _ids_of(link):
    """Every place identity a link spells, in one normalised form.

    31 Dec, Chennai: a patch named four rows by their ftid (?ftid=0x..:0x..) and carried
    resolved_place_id for each, while the file spells the same id inside a place link as
    !1s0x..%3A0x... The applier keyed on place_id and !19s only, so the patch could not reach
    its own rows and refused the batch as four unmatched. The ids were the same ids; the
    spellings were not, and only one of them was being read.
    """
    ids = set()
    m = _pid(link)
    if m:
        ids.add(m)
    for m in re.findall(r'ChIJ[A-Za-z0-9_-]{10,}', link or ''):
        ids.add(m)
    for a, b in re.findall(r'(0x[0-9a-f]+)(?::|%3A)(0x[0-9a-f]+)', link or ''):
        ids.add(a + ':' + b)
    return ids

# A link or a place id that names more than one row is not a key, it is a question. Both maps hold
# every candidate so the loop can refuse rather than pick. Before this, by_pid kept the first row
# with an id and by kept the last with a link, so the same patch could reach either end of a
# duplicate pair depending on which way it arrived.
by_link={}
by_pid={}
for r in rows:
    by_link.setdefault(r.get('link'), []).append(r)
    # A link can carry more than one identity - Goa's Colva Beach row carries its feature id after
    # !1s and a ChIJ after !19s - and a patch may name either. Index the row under both, once each.
    _ids = set()
    _l = r.get('link') or ''
    _p = _pid(_l)
    if _p:
        _ids.add(_p)
    for _m in re.findall(r'ChIJ[A-Za-z0-9_-]{10,}|1s0x[0-9a-f]+:0x[0-9a-f]+', _l):
        _ids.add(_m)
        # 2 Jan: Taipei's rows carry their id as a ChIJ token in the link's query_place_id, while a
        # browser read states the same place as an FTID (0x..:0x..). placeid.ftid_from_token decodes
        # one to the other - all 89 Taipei reads decoded to the row's own token, character for
        # character - so a row is indexed under both spellings. Without this a patch naming the read's
        # FTID matched no row at all, and every row was skipped as "missing" instead of refused.
        if _m.startswith('ChIJ'):
            try:
                _f = placeid.ftid_from_token(_m)
            except Exception:
                _f = None
            if _f:
                _ids.add(_f)
        # The link spells a feature id as !1s0x..:0x.. and a patch may name it as 0x..:0x..
        # without the !1s prefix. Both are the same identity, so index both spellings.
        if _m.startswith('1s0x'):
            _ids.add(_m[2:])
    # 31 Dec: a row is indexed once per id, never twice for the same id. Chennai's correction was
    # refused as "matches 2 rows on the same name" because a row's resolved_place_id is usually also
    # in its own link, so the same row object was appended under that id twice and the duplicate
    # looked like a second row. Identity, not equality: two rows with identical content are still
    # two rows and must still be refused.
    def _add_id(_i, _row):
        _lst = by_pid.setdefault(_i, [])
        if not any(_x is _row for _x in _lst):
            _lst.append(_row)
    for _i in _ids:
        _add_id(_i, r)
    # A row that already carries the id it was read from is reachable by that id too.
    _rp = (r.get('resolved_place_id') or '').strip().replace('%3A', ':')
    if _rp:
        _add_id(_rp, r)
named_empty_rows=0; cleared_holds_ne=0; applied=changed_days=closures=touched=0; closed_cleared=0; refused=[]; closure_claims=[]; missing=[]; renamed=[]; mism=[]; idx_notes=[]; kept=[]; kept_detail=[]; unanchored=[]; holds=[]; cleared_weeks=0; string_only=0
targets={}
_city_name = (rows[0].get('city') if rows and isinstance(rows[0], dict) else '') or city
_centre = locality_gate.centre(rows)
for pr in d['rows']:
    # Main, 29 Dec: an applier must be able to say which keys it consumed, and a
    # key it does not recognise is a failure rather than a skip. hours_note was
    # ignored for three Palermo batches before anyone noticed the rows were bare.
    unknown=[k for k in pr if k not in KNOWN_KEYS]
    if unknown:
        raise SystemExit('%s: patch carries keys this applier does not consume: %s - refusing rather than dropping them'
                         % (pr.get('name') or pr.get('link'), ', '.join(sorted(unknown))))

    # Every identity the patch states, in the order it states it: place_id, the id the patch was
    # read from, then whatever the link spells. A patch that names the row's id is anchored by it.
    _keys = []
    for _k in ((pr.get('place_id') or '').strip(),
               (pr.get('resolved_place_id') or '').strip().replace('%3A', ':')):
        if _k:
            _keys.append(_k)
    for _k in sorted(_ids_of(pr.get('link'))):
        if _k not in _keys:
            _keys.append(_k)
    cand = []
    for _key in _keys:
        cand = by_pid.get(_key, [])
        if not cand and _key.startswith('0x'):
            cand = by_pid.get('1s' + _key, [])
        if cand:
            break
    if not cand:
        cand = by_link.get(pr.get('link'), [])
    if not cand:
        cand = [x for x in rows if x.get('name')==pr['name']]
    if not cand:
        missing.append(pr.get('name') or pr['link']); continue
    # When a link names more than one row, the name is the only other fact that can settle which
    # one this is - but only when it settles it. Two rows that share a link and a name stay a
    # refusal, because then nothing on the patch distinguishes them.
    # Main's condition, 31 Dec: exact equality, character for character - not case-folded, not
    # normalised, not a prefix, and not whitespace-trimmed either. Anything softer is the name
    # matching that put 58 Surat weeks on the wrong rows, one layer down. A patch whose name does
    # not match exactly falls through to the refusal, which is a safe failure rather than a guess.
    if len(cand) > 1 and pr.get('name'):
        _byname = [x for x in cand if x.get('name') == pr.get('name')]
        if len(_byname) == 1:
            cand = _byname
    # One patch row, more than one possible target: the applier cannot know which row the week
    # belongs to, and picking one is a guess dressed as a write. Refuse and name them.
    if len(cand) > 1:
        # 31 Dec, Bengaluru: two rows in the file carry one venue's place id, so an id-keyed patch
        # row matched both. Refusing the row and naming the rows is the same answer as before; what
        # changed is that it no longer costs the other eighty-one rows in the batch.
        refused.append({'city': city, 'name': pr.get('name') or _snap.get('name') or '',
                        'link': pr.get('link') or _snap.get('link') or '',
                        'place_id': pr.get('resolved_place_id') or _snap.get('resolved_place_id') or '',
                        'reasons': ['matches %d rows in the file (%s) - the patch cannot say which'
                                    % (len(cand), '; '.join(str(x.get('name')) for x in cand[:4]))],
                        'date': TODAY,
                        'state': 'unchanged: refused because the patch row does not resolve to one row'})
        continue
    r = cand[0]
    # 2 Jan, main's guard: the row is reachable by the read's FTID only because the FTID decodes from
    # the row's own ChIJ token. That decode is asserted, not assumed - a row whose token decodes to a
    # different place than the read named is refused here, rather than passing on a match it earned
    # through the fallback to its link or its name.
    if (pr.get('place_id') or '').strip():
        _toks = re.findall(r'ChIJ[A-Za-z0-9_-]{10,}', r.get('link') or '')
        if _toks:
            try:
                _dec = placeid.ftid_from_token(_toks[0])
            except Exception:
                _dec = None
            if _dec and _dec != pr['place_id'].strip():
                refused.append({'city': city, 'name': pr.get('name') or r.get('name') or '',
                                'link': pr.get('link') or r.get('link') or '',
                                'place_id': pr.get('place_id') or '',
                                'reasons': ['the read place id %s is not the id the row carries (%s)'
                                            % (pr['place_id'].strip(), _dec)],
                                'date': TODAY,
                                'state': 'unchanged: the read place id is not the row\'s own'})
                continue
    # Two patch rows, one target: the second write lands on a row the first already wrote, and the
    # run still counts two changes. Mumbai's KidZania pair did exactly this and reported 51 changed
    # over 50 rows. The count was structurally incapable of being wrong, so the refusal lives here.
    if id(r) in targets:
        # The second patch row for one target would be an invisible write, so it is refused - but
        # only that row, and the first one still lands.
        refused.append({'city': city, 'name': pr.get('name') or r.get('name') or '',
                        'link': pr.get('link') or r.get('link') or '',
                        'place_id': pr.get('resolved_place_id') or r.get('resolved_place_id') or '',
                        'reasons': ['this patch row and %r resolve to the same row (%r) - one patch row per '
                                    'row, or the second write is invisible' % (targets[id(r)], r.get('name'))],
                        'date': TODAY,
                        'state': 'unchanged: refused because another patch row already wrote this row'})
        continue
    targets[id(r)] = pr.get('name') or pr['link']
    # A refused row must leave the file exactly as it was: the gate runs after the week, the
    # source and the notes have already been set on this dict, so the snapshot is what
    # gets put back when the row is refused.
    _snap = json.loads(json.dumps(r))
    # A conversion patch names the bad value it was cut against. A row whose week has
    # moved since then is refused rather than overwritten: the patch corrects one named
    # fault, it is not a general write.
    # prior_state is a description of the bad value, not a week table: compare it only
    # when it is a table, and otherwise trust the place-id match.
    # The precondition the fix patches carry: the row must still hold the week the patch was
    # cut against. The hours lane was writing to these same files while the patches were
    # built and four rows moved under them inside two minutes, so this is not decorative.
    if 'expected_hours_week' in pr and norm(r.get('hours_week')) != norm(pr['expected_hours_week']):
        raise SystemExit('%s: the row\'s week is not the expected_hours_week the patch was cut '
                         'against - refusing the batch' % (r.get('name') or pr.get('link')))
    if isinstance(pr.get('prior_state'), dict) and norm(r.get('hours_week')) != norm(pr['prior_state']):
        raise SystemExit('%s: the row\'s week is not the prior_state the patch was cut against - refusing'
                         % (r.get('name') or pr.get('link')))
    if isinstance(pr.get('replaces'), dict) and norm(r.get('hours_week')) != norm(pr['replaces']):
        raise SystemExit('%s: the row\'s week is not the week this patch says it replaces - refusing'
                         % (r.get('name') or pr.get('link')))
    # A patch that keys on the link need not repeat the name. When it does carry
    # one, the row takes it; when it does not, the row keeps the name it has.
    # 31 Dec: a patch's name is a label for the reader, not an instruction to rename. Chennai's
    # batch named five rows without the " | Chennai" the file carries, and the applier renamed
    # them - truncating the one piece of the name that tells two venues apart. When the file's
    # name carries the patch's name as its start, the extra text stays; a rename still happens
    # when the patch states a genuinely different name.
    if pr.get('name') and r.get('name')!=pr['name']:
        _cur=(r.get('name') or '').strip(); _new=str(pr['name']).strip()
        if _cur.lower().startswith(_new.lower()) and len(_cur)>len(_new):
            mism.append((_cur, _new))
        else:
            renamed.append(pr['name']); r['name']=pr['name']
    # A patch overwrites an existing week only when it says overwrite on it. A fill patch that
    # lands on a row which already has hours leaves those hours alone: otherwise a backfill
    # aimed at empty rows quietly rewrites every filled row it touches, and the gate is a
    # human reading it rather than a rule. Corrections declare themselves with overwrite:true
    # or mode correct/overwrite/fix. Notes and sources still land either way.
    # A fill must be anchored. A place-encoded link carries the row's identity; anything
    # else - district, zomato, another site, a plain Maps search query - has only a name,
    # and a name is how a week ends up on the wrong business. Such a row may still be filled
    # if the patch says which place page it was read from, and that id is written onto the
    # row so the next reader can check it.
    # A held row ships no week and says why. It is written before the anchor test, because a
    # hold is a statement about a row rather than a fill: refusing an unanchored hold would
    # turn the one outcome that needs no identity into the one that is silently skipped.
    # The closure flag, before anything else: a row that has shut does not need a week, and the
    # app takes it out of the list on this boolean alone.
    # 31 Dec, after Trapeze: this applier no longer writes the closure flag at all. A page that
    # says a venue has shut is evidence; the verdict belongs to the reopening watch, which is the
    # lane that looks at more than one source. A patch that carries the flag is refused by name
    # rather than silently ignored, and the closure tool is where the flag is written - it needs a
    # second source and it will clear the flag when a live listing contradicts the claim.
    if 'closed' in pr:
        r.clear(); r.update(_snap)
        refused.append({'city': city, 'name': pr.get('name') or _snap.get('name') or '',
                        'link': pr.get('link') or _snap.get('link') or '',
                        'place_id': pr.get('resolved_place_id') or _snap.get('resolved_place_id') or '',
                        'reasons': ['carries closed=%r: the closure flag is not this lane\'s to write. '
                                    'A closure phrase holds the row with the page\'s words; the reopening '
                                    'watch sets or clears the flag through tools/apply_closed_flag.py'
                                    % pr.get('closed')], 'date': TODAY,
                        'state': 'unread: refused because the patch carried a closure verdict'})
        continue
    _necls = str(pr.get('named_empty_class') or '').strip()
    if _necls:
        if _necls not in EMPTY_CLASSES:
            raise SystemExit('%s: named-empty class %r is not one this applier writes: %s'
                             % (pr.get('name') or pr.get('link'), _necls,
                                ', '.join(sorted(EMPTY_CLASSES))))
        if r.get('hours_week'):
            refused.append({'row': pr.get('name'), 'why': 'named-empty onto a row that already holds '
                            'a week - a row cannot be both'})
            continue
        if r.get('hours_hold'):
            r.pop('hours_hold', None)
            cleared_holds_ne += 1
        r['hours_empty_class'] = _necls
        _ne = str(pr.get('hours_note') or '').strip()
        if _ne:
            r['hours_note'] = _ne
        r['last_checked'] = TODAY
        write_evidence(r, pr)
        named_empty_rows += 1
        applied += 1
        touched += 1
        continue
    _hold = str(pr.get('hold') or pr.get('hold_kind') or '').strip()
    # 2 Jan: a patch row with no week and no class is not a hold, it is a row that says nothing -
    # and it used to clear a class that was already on the row, so a malformed row could demote a
    # classified hold to free text nobody can group. The lane's label is the authority because the
    # lane is the party that looked at the page; the applier carries it and refuses when it is
    # missing rather than writing a row whose state cannot be counted.
    if not _hold and 'hours_week' not in pr and not pr.get('hours_hold') and not r.get('hours_week'):
        raise SystemExit('%s: the patch row carries no hours_week and no hold class, so there is '
                         'nothing to fill and no class to group a hold by. A row with neither is a '
                         'row the applier would have to guess about, and a guessed class sends it '
                         'into the wrong bucket on the next read' % (pr.get('name') or pr.get('link')))
    if _hold:
        # 31 Dec, batch 29: the lane sent two kinds under names this side had not seen, and both are
        # kinds that already exist. 'holiday_override' is the window hold batch 27 used in full; five
        # Manchester rows arrived as 'needs_review' with the why saying panel status incomplete and zero
        # labels, which is incomplete_label_set. Aliased rather than added, because two names for one
        # state is how a hold stops being groupable.
        _hold = {'holiday_override': 'holiday_override_window',
                 'needs_review': 'incomplete_label_set'}.get(_hold, _hold)
        if _hold in ('closure_permanent', 'closure_temporary'):
            # 31 Dec, Bengaluru: a closure claim from a page is evidence, not a verdict. The flag is
            # the reopening watch's, written through tools/apply_closed_flag.py on a second source -
            # so the row is held with the page's own words rather than refused outright. Refusing
            # would leave it unread, which is the state this lane exists to remove.
            # A row already carrying the flag needs nothing: the watch has been here, and a page's
            # claim cannot demote a decided closure to a hold.
            if r.get('closed') is True:
                already += 1
                continue
            _claim = 'permanently' if _hold == 'closure_permanent' else 'temporarily'
            _why0 = str(pr.get('why') or '').strip()
            pr = dict(pr)
            pr['why'] = ('the page claims %s closed (%s); no closure verdict is written from a page alone - '
                         'the reopening watch checks the venue\'s own listing before the flag is set'
                         % (_claim, _why0))
            closure_claims.append((pr.get('name') or pr.get('link'), _claim))
            _hold = 'needs_human_read'
        if _hold not in HOLD_KINDS:
            raise SystemExit('%s: hold %r is not a kind this applier writes: %s'
                             % (r.get('name') or pr.get('link'), _hold, ', '.join(sorted(HOLD_KINDS))))
        # Every kind but reverify refuses to sit beside a week: a held row ships no week. reverify
        # is the exception because its whole point is a week that already shipped and could not be
        # confirmed, so it is allowed there and refused where there is no week to doubt.
        _ow = (d.get('overwrite') is True
               or str(d.get('mode') or '').strip().lower() in ('correct', 'overwrite', 'fix'))
        if ('hours_week' in pr or r.get('hours_week')) and _hold != 'reverify':
            # 31 Dec: the lane's holiday correction. A week that carries a holiday override is not a
            # regular week, so it comes off rather than sitting beside the hold that replaces it. Only
            # a patch that says overwrite: true may remove a week - the declaration is in the
            # artefact, and nothing here infers it from a hold's presence.
            if _ow and r.get('hours_week'):
                r.pop('hours_week', None)
                cleared_weeks += 1
            else:
                # 31 Dec: this refuses the row, not the batch - the same rule as the gate. Chennai's
                # identity hold named a row that already carried a week, and stopping the batch there
                # would have cost the other twelve holds for a conflict only the lane can settle. The
                # row goes back to exactly what it was and is named, with both claims on it.
                r.clear(); r.update(_snap)
                refused.append({'city': city, 'name': pr.get('name') or _snap.get('name') or '',
                                'link': pr.get('link') or _snap.get('link') or '',
                                'place_id': pr.get('resolved_place_id') or _snap.get('resolved_place_id') or '',
                                'reasons': ['held (%s) but the row already carries a week - a held row ships no '
                                            'week, and removing one needs the patch to declare overwrite: true'
                                            % _hold], 'date': TODAY,
                                'state': 'unchanged: refused because the hold conflicts with a week on the row'})
                continue
        if _hold == 'reverify' and not r.get('hours_week'):
            raise SystemExit('%s: reverify says a shipped week could not be confirmed, and this row '
                             'carries no week to doubt' % (r.get('name') or pr.get('link')))
        _why = str(pr.get('why') or '').strip()
        if not _why:
            raise SystemExit('%s: the row is held (%s) with no why - a hold without the reason is a '
                             'silence with a label on it'
                             % (r.get('name') or pr.get('link'), _hold))
        r['hours_hold'] = _hold
        # 31 Dec: a hold supersedes an empty class, exactly as a week does. Panaiyur Beach carried
        # open_access_land - "there is no venue here with hours" - and then a hold saying we could not
        # settle it, which is the opposite claim about the same fact.
        r.pop('hours_empty_class', None)
        r['hours_note'] = ('reverify: %s' % _why) if _hold == 'reverify' else ('held (%s): %s' % (_hold, _why))
        r['last_checked'] = TODAY
        write_evidence(r, pr)
        holds.append((r.get('name') or pr.get('link'), _hold))
        applied += 1
        # touched is what decides whether the file is written at all: a hold changes the row, so
        # a batch of holds with nothing else in it must still save. Without this the run printed
        # its hold line and then refused to write, which is this lane's oldest failure wearing a
        # new hat.
        touched += 1
        continue
    _l = str(pr.get('link') or '')
    _anchored = ('/maps/place/' in _l) or bool(re.search(r'ChIJ[A-Za-z0-9_-]{10,}', _l))
    _rid = str(pr.get('resolved_place_id') or '').strip()
    if str(d.get('mode') or '').strip().lower() == 'fill' and not _anchored and not _rid:
        unanchored.append((r.get('name') or pr.get('link'), _l[:60]))
        continue
    if _rid:
        r['resolved_place_id'] = _rid
    _existing = bool(r.get('hours_week'))
    _overwrite = (d.get('overwrite') is True
                  or str(d.get('mode') or '').strip().lower() in ('correct', 'overwrite', 'fix'))
    # A patch may carry no week at all. A flag-only row (needs_human_read with its panel
    # count and status) says something about the row and leaves its week exactly as it is:
    # that is not a missing week to be filled, and it must not blank one either. It counts
    # as a row this run wrote, because the file changes on account of it.
    _has_week = 'hours_week' in pr
    # Set when this row keeps the week it already had and the patch states a different one: the
    # patch's note and route describe a week the row is not taking, so they are not written.
    _kept_week_differs = False
    new=norm(pr.get('hours_week')) if _has_week else norm(r.get('hours_week'))
    # 31 Dec: the gate refuses the ROW, not the batch, and it runs before this row is counted as
    # applied or as already-correct - counting it first and refusing it after made a 51-row patch
    # account for 52. One row with a window that closes when it opens used to stop fifty good rows,
    # which meant every bad row cost a batch and the workaround was to cut the patch by hand.
    # Safety comes from the row being named and not written, not from the batch stopping: the
    # refused row goes back to exactly what it was, is reported, and is recorded as owed.
    if _has_week:
        # 31 Dec: the lane's identity gate falls back to the row's own landed_h1 and landed_address when
        # its ledger carries no h1. That chain ends at nothing - a fill carrying neither would be written
        # on no identity evidence at all - and nothing on this side read either field. Two refusals:
        # a fill with neither, and a fill whose h1 does not carry the row's name.
        _h1 = (pr.get('landed_h1') or '').strip()
        _ad = (pr.get('landed_address') or '').strip()
        _nm = (pr.get('name') or _snap.get('name') or '')
        if not _h1 and not _ad:
            r.clear(); r.update(_snap)
            refused.append({'city': city, 'name': _nm, 'link': pr.get('link') or _snap.get('link') or '',
                            'place_id': pr.get('resolved_place_id') or _snap.get('resolved_place_id') or '',
                            'reasons': ['a fill with no landed h1 and no landed address: the identity gate '
                                        'would have nothing to check it against'],
                            'date': TODAY,
                            'state': 'unread: the fill carried no identity evidence and nothing was written'})
            continue
        # 2 Jan: a pair on the identity allowlist passes the gate, and only that exact pair - the
        # row and the heading both have to match the entry, so an entry cannot be reused as a pass
        # for a neighbouring row or for a page that has since been renamed.
        if _h1 and _flat(_nm) and _flat(_nm) not in _flat(_h1):
            # 2 Jan, main's ruling after the allowlist was flagged: the entry's place id has to be
            # one the row states for itself, so the pass rests on the row's own identity rather than
            # on a sentence in a file.
            _al, _al_basis = identity_allowlist.allowlist_hit(
                IDENTITY_ALLOWLIST, _h1, identity_allowlist.row_place_ids(_snap),
                row_name=_nm, landed_address=_ad,
                landed_coords=(pr.get('landed_lat'), pr.get('landed_lng')))
            if _al is not None:
                allowlisted.append((_nm, _h1, _al.get('reason'), _al_basis))
            else:
                r.clear(); r.update(_snap)
                refused.append({'city': city, 'name': _nm, 'link': pr.get('link') or _snap.get('link') or '',
                                'place_id': pr.get('resolved_place_id') or _snap.get('resolved_place_id') or '',
                                'reasons': ['the landed h1 %r does not carry the row name %r' % (_h1[:60], _nm[:60])],
                                'date': TODAY,
                                'state': 'unread: the landed page is not this row and nothing was written'})
                continue
        # 2 January, main's ruling: a fill says where its page was, and the gate looks. Six rows in
        # Chandigarh shipped a week read in London, Milwaukee, Florida, New York, Noida and
        # Bhubaneswar because the name search resolved from a map view in Chicago and the heading
        # matched. The heading matching is not evidence about the place; the address is.
        # The gate is for a fill - a patch writing a week it says it read. A note-only patch carries
        # hours_week as a guard rather than as a read, and is not asked where its page was.
        if _has_week and not pr.get('hold') and \
                str(d.get('mode') or '').strip().lower() not in ('note',):
            _bad_loc = locality_gate.check(r, pr, _city_name, rows, _centre)
            if _bad_loc:
                r.clear(); r.update(_snap)
                refused.append({'city': city, 'name': pr.get('name') or _snap.get('name') or '',
                                'link': pr.get('link') or _snap.get('link') or '',
                                'place_id': pr.get('resolved_place_id') or _snap.get('resolved_place_id') or '',
                                'reasons': _bad_loc, 'date': TODAY,
                                'state': 'unread: the page it was read from is not in this city and '
                                         'nothing was written'})
                continue
        _bad = hours_gate.check_week(new)
        if _bad:
            r.clear(); r.update(_snap)
            refused.append({'city': city, 'name': pr.get('name') or _snap.get('name') or '',
                            'link': pr.get('link') or _snap.get('link') or '',
                            'place_id': pr.get('resolved_place_id') or _snap.get('resolved_place_id') or '',
                            'reasons': _bad, 'date': TODAY,
                            'state': 'unread: the week the patch carried was refused by the gate and nothing was written'})
            continue
    # 31 Dec: a named-empty arriving through the row list, with a note and no week, is the later
    # answer to a question a hold left open - the same rule the no_table path already applies. Left
    # alone, the row would carry the hold and the "we found out there is nothing" note together, which
    # is the contradiction this file keeps having to unpick.
    if not _has_week and r.get('hours_hold') and (pr.get('hours_note') or pr.get('why')):
        r.pop('hours_hold', None)
        # cleared_holds is declared in the no_table section, which runs after this loop, so this
        # line raised NameError and killed the run mid-batch on 31 Dec. The row-list counter is
        # cleared_holds_ne, declared at the top and reported with the other row-list counts.
        cleared_holds_ne += 1
    if not _has_week:
        # 2 Jan: a strings-only patch - mode note, no hours_week on any row - reaches this branch and
        # nowhere else. Without this call the string it exists to carry was written by no path at all,
        # which is the same accept-and-drop the KNOWN_KEYS check was added for, one layer up.
        write_hours_string(r, pr)
        applied+=1
        write_evidence(r, pr)
    elif _existing and not _overwrite:
        # 2 Jan: a row whose week already matches the patch's week is not an overwrite waiting to
        # happen, and the readable string on it is a different field. Writing that string where the
        # week is already identical changes no day, so it is not the thing the overwrite rule
        # protects against - and without this, a patch whose only new fact is the string could never
        # land it on a row that already had the week.
        if norm(r.get('hours_week')) == new:
            # The week is the one the row already holds, so the patch's note still describes the
            # week on the row and may land. The readable string lands too where the patch states one.
            if write_hours_string(r, pr):
                string_only += 1
        else:
            # 2 Jan, main's ruling: this row keeps the week it had, so it must not take the note
            # that describes the week the patch would have written. A note that disagrees with the
            # field beside it is worse than no note, and writing it here is how Chandigarh's Yazu
            # row came back saying a panel it had not been read from. The week's route fields go
            # with the note; the read's evidence (landed h1 and address, the place id, the source
            # and last_checked) still records that the attempt happened.
            _kept_week_differs = True
        # The read's evidence lands either way: the row keeps the week it had, and landed_h1,
        # landed_address, the place id and the source record what the attempt landed on without
        # claiming the week changed. 2 Jan, main's ruling after the Chandigarh refusal.
        write_evidence(r, pr)
        kept.append(r.get('name') or pr.get('link'))
        kept_detail.append((r.get('name') or pr.get('link'), norm(r.get('hours_week')), new))
    else:
        old=norm(r.get('hours_week'))
        changed_days+=sum(1 for k in set(old)|set(new) if old.get(k)!=new.get(k))
        if r.get('hours_source') and r.get('hours_week') and not r.get('google_hours_week') and pr.get('source')=='official':
            r['google_hours_week']=old
        r['hours_week']=new
        write_hours_string(r, pr)
        # A week lands, so a hold on this row is spent. Leaving hours_hold behind would mark a
        # filled row as held, and leaving a "held (...)" note behind would contradict the week
        # the row now carries. The patch's own note still wins where it states one.
        if r.pop('hours_hold', None):
            _n = str(r.get('hours_note') or '')
            if _n.startswith('held (') or _n.startswith('reverify:'):
                r.pop('hours_note', None)
        # 31 Dec: the same rule for the empty class. A week lands, so a class saying there is no
        # venue with hours to publish is spent - Chennai's three open-access rows came back with
        # full weeks and would otherwise have kept open_access_land beside one.
        if r.pop('hours_empty_class', None):
            _n = str(r.get('hours_note') or '')
            if not pr.get('hours_note') and not pr.get('why'):
                r.pop('hours_note', None)
        applied+=1
        write_evidence(r, pr)
    if pr.get('source'): r['hours_source']=pr['source']
    # A patch may name the source field directly. Frankfurt and Granada, 30 Dec,
    # rebuilt with a source on every row and used this key; the applier would have
    # refused the patch outright, which is the right failure but not the right end.
    if pr.get('hours_source'): r['hours_source']=pr['hours_source']
    if pr.get('source_url') and not _kept_week_differs:
        note=f"{pr['source_url']}: {pr.get('source_quote','')}".strip()
        if pr.get('why'): note+=f" ({pr['why']})"
        r['hours_note']=note
    elif pr.get('why') and not _kept_week_differs: r['hours_note']=pr['why']
    # A patch may carry the note it wants on the row directly. Palermo 18, 19 and
    # 20 all did, and this applier ignored the key for three batches: the lane's
    # notes existed in the patch and nowhere on the row. Main's rule is that a
    # note has to be in the patch to land - it also has to be read.
    if pr.get('hours_note') and not _kept_week_differs: r['hours_note']=pr['hours_note']
    # The route that produced the week, when the patch names it. Written only when it is there: a
    # patch from a harvester that does not report it leaves the field alone rather than blanking it.
    # A row that kept its own week keeps its own route with it.
    if not _kept_week_differs:
        for _k in ('hours_anchor','hours_anchor_text','hours_basis'):
            if pr.get(_k) is not None:
                r[_k]=pr[_k]
    if pr.get('hours_opened') is not None:
        r['hours_opened']=bool(pr['hours_opened'])
    # A row the parser could not decide says so on the row, and is not a row with a
    # missing week: it is a row that knows it cannot be decided. Written explicitly,
    # because a whitelisted key that nothing writes is accepted and then dropped - the
    # batch would report success with the flag nowhere on the row.
    for k in ('needs_human_read','panel_count','panel_status'):
        if k in pr and pr[k] is not None: r[k]=pr[k]
    und=pr.get('unknown_days')
    if und is not None: r['unknown_days']=und if und else None
    ud=r.get('unknown_days')
    if ud:
        for k in list(ud):
            if k in new and new[k]: del ud[k]
        if not ud: r.pop('unknown_days',None)
    elif 'unknown_days' in r and r['unknown_days'] is None: r.pop('unknown_days',None)
    # The gate is a gate here, not an audit later: a week that would read as a false closure,
    # or close when it opens, never reaches the file.
    if any(v==[] for v in new.values()): closures+=1
    r['last_checked']=TODAY
    touched+=1
# A batch carries its named-empty reasons in no_table, one line per row: "<name> - <reason>".
# Nothing read that list until 30 Dec, so patches 13, 15 and 16 landed their weeks and left sixteen
# rows blank with no note - the exact thing this lane is judged on. The reason goes on the row when
# the row has none of its own.
named_empty = 0; cleared_holds = 0
# 31 Dec: the plain-string form of a no_table line cannot carry a class, and a named-empty with no
# class is a row nobody can group. It is still accepted - refusing it would stop a lane mid-city over
# the shape of a line rather than the truth of a row - but every batch that lands one names the rows,
# so the class gap is a number in the run rather than an unknown nobody counted.
classless = []
for entry in d.get('no_table') or []:
    # A named-empty used to be addressable only by name, and a name is not an identity: goa holds
    # two rows called "Colva Beach", so a line naming that row addressed neither. An entry may now
    # be an object carrying place_id or link, and the id is preferred when it is there. A plain
    # string behaves exactly as before, so every patch already written stays valid.
    if isinstance(entry, dict):
        nm = (entry.get('name') or '').strip()
        reason = (entry.get('reason') or '').strip()
        _p = (entry.get('place_id') or '').strip()
        _l = (entry.get('link') or '').strip()
        # 31 Dec, slice 1 chunk 3: twenty-four named-empty entries arrived with place_id null and a
        # link built from it anyway - "...?q=place_id:None". The link is not an identity when the id
        # inside it is the string None, and preferring it matched no row and left every one of them
        # alone, so the class never reached the file. A link that names no place is no link; the
        # name fallback below is unique-match or nothing, so dropping it is the narrower reading.
        if _l and ('place_id:None' in _l or _l.endswith('None')):
            _l = ''
        if _p == 'None':
            _p = ''
        if not reason:
            print('no_table entry carries no reason, skipped: %r' % (nm or _p or _l)[:60])
            continue
        # 31 Dec, main's rule after Chennai: every named-empty carries a class. A named-empty with
        # no class is a row nobody can group a year from now, and one with the wrong class is worse
        # because it looks answerable - so the batch stops before writing rather than leaving the
        # row unclassed. A plain string entry cannot carry one, which is why this is the dict path.
        if not (entry.get('class') or entry.get('blank_class')):
            raise SystemExit('%s: a named-empty with no class. Every named-empty names its class - '
                             'no_week_published, open_access_land, or another from the list - because the '
                             'class is what lets a later pass act on the row instead of re-reading it'
                             % (nm or _p or _l))
        if _p:
            hits = [r for r in doc if _ident(r.get('link')) == _p
                    or (r.get('resolved_place_id') or '').strip() == _p]
        elif _l:
            hits = [r for r in doc if (r.get('link') or '').strip() == _l]
        elif nm:
            hits = [r for r in doc if (r.get('name') or '').strip() == nm]
        else:
            hits = []
        if len(hits) != 1:
            print('no_table entry for %r matches %d rows; left alone' % (nm or _p or _l, len(hits)))
            continue
        nm = (hits[0].get('name') or nm).strip()
    else:
        line = entry
        if ' - ' not in line:
            print('no_table line with no reason separator, skipped: %r' % line[:60])
            continue
        # A venue name can itself contain ' - ' ("Zoo - Park View City"), so splitting the line
        # on the first ' - ' names the wrong row and the reason is lost. Match the longest row
        # name that is a prefix of the line and is followed by the separator.
        cand = [(len((r.get('name') or '').strip()), r) for r in doc
                if (r.get('name') or '').strip() and line.startswith((r.get('name') or '').strip() + ' - ')]
        if not cand:
            print('no_table line names no row, skipped: %r' % line[:60])
            continue
        cand.sort(key=lambda t: -t[0])
        nm = cand[0][1].get('name').strip()
        reason = line[len(nm) + 3:]
        classless.append(nm)
        hits = [r for r in doc if (r.get('name') or '').strip() == nm]
        if len(hits) != 1:
            print('no_table names %r, which matches %d rows; left alone' % (nm, len(hits)))
            continue
    _row = hits[0]
    # A named-empty is the later answer to a question a hold left open: a hold says we could not
    # find out, a named-empty says we found out there is nothing. A row carrying both contradicts
    # itself, so the named-empty clears the hold and replaces the held note. A row that already
    # carries a note of its own keeps it - that note is somebody's reason and not a hold.
    _cls = (entry.get('class') or entry.get('blank_class') or '') if isinstance(entry, dict) else ''
    if _row.get('hours_hold'):
        _row.pop('hours_hold', None)
        cleared_holds += 1
    elif _row.get('hours_note'):
        # A row's own note is kept, but the class is still recorded: a row with a state nobody can
        # name is worse than a row whose note was replaced. Lisbon's River Steakhouse was this case.
        if _cls:
            _row['hours_empty_class'] = _cls
            named_empty += 1
        continue
    _row['hours_note'] = reason.strip()
    if _cls:
        _row['hours_empty_class'] = _cls
    _row['last_checked'] = TODAY
    # The no_table entry carries the same identity evidence a fill does, so it lands on the row here
    # too; a named-empty without its page is a claim nobody can re-check.
    write_evidence(_row, entry if isinstance(entry, dict) else {})
    named_empty += 1
if named_empty_rows:
    print('%d named-empty(s) written with their class%s'
          % (named_empty_rows, ('; %d hold(s) cleared by them' % cleared_holds_ne) if cleared_holds_ne else ''))
if named_empty:
    print('%d named-empty reason(s) written%s'
          % (named_empty, ('; %d hold(s) cleared by them' % cleared_holds) if cleared_holds else ''))
if classless:
    print('%s: %d string-form no_table line(s) carry no class, so any row they land has none: %s'
          % (city, len(classless), '; '.join(classless)))
if evidence_rows:
    print('%d row(s) now carry the read\'s evidence (landed_h1, landed_address)' % evidence_rows)
if evidence_replaced:
    print('%d row(s) already carried different evidence and were updated: %s'
          % (len(evidence_replaced),
             '; '.join('%s %s' % (n, f) for n, f in evidence_replaced[:6])))

if closed_cleared:
    print('%d hold(s) cleared by the closure flag: closed supersedes held' % closed_cleared)
summary = (f"{city}: applied {applied}/{len(d['rows'])} changed_days {changed_days} "
           f"rows_with_closed_day {closures} missing {missing} name_fixes {renamed}")
print(summary)
_mode = str(d.get('mode') or '').strip().lower()
if holds:
    _k={}
    for _n,_h in holds:
        _k[_h]=_k.get(_h,0)+1
    print('%s: %d row(s) held, not filled: %s'
          % (city, len(holds), ', '.join('%s %d' % (h,n) for h,n in sorted(_k.items()))))
    for _n,_h in holds[:6]:
        print('  HELD (%s): %s' % (_h, _n))
if unanchored:
    print('%s: %d fill row(s) refused - no place id in the link and no resolved_place_id:'
          % (city, len(unanchored)))
    for _n, _ln in unanchored[:10]:
        print('  REFUSED (unanchored fill): %s  link %s' % (_n, _ln))
if string_only:
    print('%s: %d row(s) already carried the same week and had the patch\'s readable week written onto them'
          % (city, string_only))
if kept:
    print('%s: %d row(s) already carried a week and this patch does not declare overwrite - week left alone: %s'
          % (city, len(kept), ', '.join(str(x)[:40] for x in kept[:4])))
    # A fill patch carries no replaces block, so there is nothing in it to check the row
    # against. For those, the row's own week is the only evidence, and a refusal is worth
    # nothing unless it says both weeks: what the row holds and what the patch would have
    # written over it.
    if _mode == 'fill':
        for _k in kept_detail:
            print('  REFUSED (fill onto a filled row): %s\n    row holds:   %s\n    patch would: %s'
                  % (_k[0], json.dumps(_k[1], sort_keys=True), json.dumps(_k[2], sort_keys=True)))
if applied == 0 and string_only == 0 and kept and _mode != 'note':
    raise SystemExit('%s: every row in this patch already carries a week and the patch does not declare '
                     'overwrite - refusing the batch. A correction says overwrite: true (or mode correct).' % city)
# A batch of nothing but named-empties changes rows, so it must save. touched counts the rows the
# patch's own row list wrote; a no_table line writes a row the row list never mentions, so it is
# counted here as well rather than folded into touched, which cityfile.write checks against the
# patch's row count.
if closure_claims:
    print('%s: %d closure claim(s) held rather than flagged: %s'
          % (city, len(closure_claims), '; '.join('%s (%s)' % c for c in closure_claims)))
if refused:
    print('%s: %d row(s) refused and left exactly as they were:' % (city, len(refused)))
    for _x in refused:
        print('  REFUSED %s (%s): %s' % (_x['name'] or _x['link'], _x['place_id'] or 'no id',
                                         '; '.join(_x['reasons'])))
    if not DRY:
        _rp = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hours-gate-refused.json')
        _rd = json.load(open(_rp)) if os.path.exists(_rp) else {'what': 'Rows a patch carried and the '
                          'applier refused, kept here so they are read again rather than lost.', 'rows': []}
        _have = {(x.get('city'), x.get('place_id') or x.get('link'), tuple(x.get('reasons') or []))
                 for x in _rd['rows']}
        for _x in refused:
            _k = (_x['city'], _x['place_id'] or _x['link'], tuple(_x['reasons']))
            if _k not in _have:
                _have.add(_k); _rd['rows'].append(_x)
        _rd['total'] = len(_rd['rows'])
        json.dump(_rd, open(_rp, 'w'), ensure_ascii=False, indent=1)
if touched == 0 and named_empty == 0:
    raise SystemExit('nothing changed - refusing to write, and refusing to call it a batch')
_rc = patch_counts.reconcile(city, len(d['rows']), applied, len(kept), len(missing), applying=not DRY,
                             refused=len(refused))
if _rc:
    raise SystemExit('refusing to write: the patch and the file disagree')
# Every row in the file, not just the patched ones: a file that leaves here with a bad table
# anywhere in it is the defect this batch exists to remove.
_fail = []
for _r in doc:
    if not isinstance(_r, dict):
        continue
    for _msg in hours_gate.check_week(_r.get('hours_week')):
        _fail.append('%s: %s' % (_r.get('name') or '?', _msg))
if _fail:
    for _f in _fail[:10]:
        print('  GATE %s' % _f, file=sys.stderr)
    raise SystemExit('%s: %d row(s) in the file fail the hours gate - refusing to write'
                     % (city, len(_fail)))
_advisory = sum(1 for _r in doc if isinstance(_r, dict) and hours_gate.advisories(_r.get('hours_week')))
if _advisory:
    print('%s: %d row(s) carry a long-day advisory (reported, not refused)' % (city, _advisory))
if allowlisted:
    print('%d fill(s) passed the identity gate through the allowlist (%s): %s'
          % (len(allowlisted), os.path.basename(_ALLOWLIST_PATH),
             '; '.join('%s -> %s' % (a, b) for a, b, _c, _d in allowlisted)))
    for _a, _b, _c, _d in allowlisted:
        print('  ALLOWLISTED %s\n    page heading: %s\n    place id on the row: %s\n    reason on file: %s'
              % (_a, _b, _d, _c))
if DRY:
    print('dry run; nothing written')
    raise SystemExit(0)
# A refused row is not a row this run changed, so it comes off the expected count: the write
# contract is "the rows this patch was going to change, and the rows it changed", and a refused
# row is in neither. It is named in the print above and recorded in hours-gate-refused.json.
cityfile.write(p,doc,dump,expected=len(d['rows'])-len(refused),changed=touched)
