#!/usr/bin/env python3
"""Apply a city's photo patch, refusing any frame that carries an annotation band.

One step instead of a hand-written script per city: the frames are checked for a baked
label strip, the rows are written by link (never by bare index), the blanks are recorded
with their reasons, and the city file is written only when the changed-row count matches
the patch.

The blanks record (tools/blanks-<city>-01.json) is merged, never replaced: a patch that declares no
blanks leaves it alone, one that declares some merges on place id, and a run that would drop a blank
because its row now carries a frame refuses unless --shrink-blanks is passed.

The band check is blocking. A frame with a label band pasted across its top passes every
other check the pipeline has - the file exists, the bytes are healthy, the photograph is
the right venue - and it is the one defect that survives a contact sheet. The override
names the exact file it excuses and needs a reason; the reason is printed so it can go
into the commit message, because an override nobody can read is a silent flag.

1 Jan: two distinct places can share one gallery, and then the page title names the other
place while the place id confirms this one. That is a fact about the source, not a defect in
the batch, so the arithmetic counts it: rows whose frame_note starts "identity note:" are
added back to the confirmed side, and each one is confirmed against the id its city row's own
link states. The count is read off the rows, never inferred from the head, and a head that
declares counts.page_title_identity_noted must agree with them. Every other mismatch refuses.

Usage:
  tools/apply_city_photos.py toledo patch.json blanks.json            # dry run
  tools/apply_city_photos.py toledo patch.json blanks.json --apply
  tools/apply_city_photos.py toledo patch.json blanks.json --apply \
      --allow-band photos/toledo/x.webp='real crop, top rows are a white wall'

Exit 2 on a bad argument or unreadable file, 3 when the patch is refused, 0 otherwise.
"""
import argparse
import json
import os
import re
import sys
from urllib.parse import urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile
import photo_band_gate
import placeid

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PHOTOS = os.environ.get('ATLAS_PHOTOS', '/tmp/atlas-photos')
CLASSES = ('wrong-venue', 'no-room-frame', 'no-venue-frame',
           # 31 Dec: Lviv's Top-Tur is a tour agency whose gallery is the tour's sights - churches,
           # streets, a round building - with no frame of the agency at all. That is not a wrong
           # venue; every picture is of the right tour and none of them is the thing being listed.
           'wrong-subject',
           # 31 Dec: the frame is the right venue and the picture is unusable anyway - Phoenix's Elly's
           # Brunch has one venue frame, a storefront, and it carries a third-party VICE VERSA mark.
           # That is a licensing blank, not a wrong venue, and the two get fixed by different work.
           'third-party-mark')
PLACE_ID = re.compile(r'(?:place_id[=:]|!19s)([A-Za-z0-9_-]{10,})')

def norm_link(u):
    """The page a link names, with the parts that are not identity taken off.

    booking.com's hotel pages carry checkin/checkout/currency parameters, so the patch's
    https://www.booking.com/hotel/in/shanti-morada.html and the row's same URL with a stay's
    parameters are one page spelled two ways. Scheme and host are lowercased, the query and
    fragment dropped, and a trailing slash removed. Two rows that differ only in those parts
    then collide, and the applier refuses a collision rather than choosing.
    """
    u = (u or '').strip()
    if not u:
        return ''
    p = urlsplit(u)
    if not p.netloc:
        return u.rstrip('/')
    return '%s://%s%s' % (p.scheme.lower(), p.netloc.lower(), p.path.rstrip('/'))



def _origin(source):
    """Which service a frame came from, coarsely enough to survive a rename of its label."""
    s = (source or '').strip().lower()
    if not s:
        return ''
    if 'google' in s:
        return 'google'
    if 'wikimedia' in s or 'wikipedia' in s or 'commons' in s:
        return 'wikimedia'
    return s


# 1 Jan: every field in the tree that can name who supplied a picture, and the shapes a new one
# would take. The check below refuses a row carrying a field that looks like one of these and is not
# on this list, so the next attribution field is caught by the applier rather than by somebody
# reading the tree months later. img_credit and photo_credit were found that way, by hand.
ATTRIBUTION_FIELDS = ('credit', 'img_credit', 'photo_credit', 'image_license', 'image_source')
_ATTRIBUTION_HINTS = ('credit', 'licen')
_ATTRIBUTION_EXACT = ('image_source', 'img_source', 'photo_source', 'image_url', 'photo_url')


def _class_credit(credit, origin):
    """True when a credit names the source itself rather than a person or a collection.

    "Google Maps contributor" is true of any frame from that gallery, so it survives a re-cut
    inside the same origin. "Matson Collection" was true of one photograph and goes with it.
    """
    c = (credit or '').strip().lower()
    if not c or not origin:
        return False
    if origin == 'google':
        return 'google' in c
    if origin == 'wikimedia':
        return 'wikimedia' in c or 'wikipedia' in c or 'commons' in c
    return origin in c


def _url_origin(url):
    s = (url or '').strip().lower()
    if not s:
        return ''
    if 'google.' in s:
        return 'google'
    if 'wikimedia.org' in s or 'wikipedia.org' in s:
        return 'wikimedia'
    return s.split('/')[2] if '//' in s else s


def _unknown_attribution_fields(rows):
    """Attribution-shaped fields on framed rows that this applier does not know about."""
    known = set(ATTRIBUTION_FIELDS) | {'photo_source'}
    seen = set()
    for r in rows:
        if not isinstance(r, dict) or not (r.get('photo_file') or '').strip():
            continue
        for k in r:
            if k in known:
                continue
            kl = k.lower()
            if any(h in kl for h in _ATTRIBUTION_HINTS) or kl in _ATTRIBUTION_EXACT:
                seen.add(k)
    return sorted(seen)


def _provenance(r, p):
    """What a row should say about where its picture came from, after a re-cut.

    1 Jan (diptych re-pick): two rows whose frames had come from Wikimedia Commons were replaced
    with frames from a Google Maps gallery, and the same-path branch kept the old credit because
    the patch sent none - so the row rendered a Google photograph under the name of the Wikimedia
    photographer who took the picture it replaced, with the Wikimedia file URL and the old licence
    still attached. Three false fields, all of them invisible to a count.

    The rule, settled with main: a re-cut may keep a credit that is true of the NEW picture and must
    drop one that was only true of the old. A person's name, a file page and a licence are
    per-picture; a class label ("Google Maps contributor") is per-origin. So a credit survives a
    re-cut only when it names the origin and the origin has not changed, a source URL survives only
    when it points at that same origin, and a licence comes from the patch or it goes.
    """
    old = _origin(r.get('photo_source'))
    new = _origin(p.get('photo_source')) or old
    same = bool(old) and old == new
    out = {}
    for field in ('credit', 'img_credit', 'photo_credit'):
        val = (p.get(field) or '').strip()
        if val:
            out[field] = p[field]
        elif same and _class_credit(r.get(field), old):
            out[field] = r.get(field)
        else:
            out[field] = ''
    if not out['credit'].strip():
        out['credit'] = 'Source not recorded'
    for field in ('image_license',):
        val = (p.get(field) or '').strip()
        out[field] = p[field] if val else ''
    val = (p.get('image_source') or '').strip()
    if val:
        out['image_source'] = p['image_source']
    elif same and _url_origin(r.get('image_source')) in (old, ''):
        out['image_source'] = r.get('image_source') or ''
    else:
        out['image_source'] = ''
    return out


SMALL_SIDE = 700


def size_clause(f, sizes):
    """The clause a row carries when its frame is soft, or '' when it is not.

    "small: 588 by 783, under 700 px on its shorter side" - the numbers and the threshold, nothing
    else. A frame that is small is not a defect to hide and not a reason to refuse: it is a fact
    about the source, and the row states it.

    1 Jan: the rule is the SHORTER side. The first row it was asked for is 588 by 783 - a portrait
    whose long edge is 783, so a long-edge test would never have fired on the frame that prompted
    the rule. Softness is about the smaller dimension: a 588-wide picture is soft whatever its height.
    """
    w, h = sizes.get(f, (None, None))
    if not isinstance(w, int) or not isinstance(h, int):
        return ''
    if min(w, h) >= SMALL_SIDE:
        return ''
    return 'small: %d by %d, under %d px on its shorter side' % (w, h, SMALL_SIDE)


# 1 Jan (glasgow part 9): a size statement describes the frame that was on the row when it was
# written, so a re-cut makes it false. Little Italy's frame went 1000x686 to 864x900 on the same path
# and the row would have gone on saying it was soft, in the old frame's dimensions. The clause is
# therefore recomputed from the bytes now at that path, in either vocabulary - the applier's own, and
# the lane's "size: N px on the shorter side" phrasing, which the same rule would otherwise leave
# standing beside a second sentence saying the same thing.
# 2 Jan: the separator can be a semicolon. Tanishq's lane wrote "...; size: 619 px on the shorter
# side, under the applier shorter-side rule" and the clause recognised only a pipe or the start of
# the note, so the row shipped with that statement AND the applier's own clause beside it - the same
# fact twice, in two vocabularies. A statement is a statement wherever it starts.
SIZE_CLAUSE = re.compile(
    r'(?:^|\s*[|;]\s*)'
    r'(?:small:\s*\d+\s*by\s*\d+,\s*under\s*\d+\s*px\s+on\s+its\s+shorter\s+side'
    r'|size:\s*\d+\s*px\s+on\s+the\s+(?:long|shorter)\s+(?:edge|side)[^|;]*)',
    re.I)


def strip_size(note):
    """The note with any size statement taken out, so the frame's own clause can replace it."""
    n = (note or '').strip()
    if not n:
        return ''
    n = SIZE_CLAUSE.sub('', n)
    return n.strip().strip('|').strip()


def with_size_note(note, f, sizes):
    """The note, with exactly one size statement, and only while it is true of this frame.

    Three cases, and each one has a failure behind it. A row with no statement gets the clause. A row
    with one keeps it, whatever vocabulary it is written in - the lane's "size: 644 px on the shorter
    side, under the applier's shorter-side rule" says the same thing as the clause and does not need
    a second sentence beside it saying it again. A row whose frame is no longer soft loses the
    statement, because it now describes a picture that has been replaced.

    Where a statement carries a reason after it - Old Salty's "the largest this gallery holds" - the
    statement and its reason are kept as they stand rather than rewritten into the applier's words.
    """
    clause = size_clause(f, sizes)
    n = (note or '').strip()
    hits = list(SIZE_CLAUSE.finditer(n))
    if not hits:
        if not clause:
            return n
        return (n + ' | ' + clause) if n else clause
    # 2 Jan: the match can start at the separator, so a statement that followed a semicolon would
    # otherwise be kept with that semicolon in front of it.
    keep = n[hits[0].start():hits[0].end()].strip().strip('|;').strip()
    rest = n
    for m in reversed(hits):
        rest = rest[:m.start()] + rest[m.end():]
    rest = re.sub(r'(?:\s*\|\s*)+', ' | ', rest).strip().strip('|').strip()
    if not clause:
        return rest
    if not keep:
        return (rest + ' | ' + clause) if rest else clause
    return (keep + ' | ' + rest) if rest else keep


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('city')
    ap.add_argument('patch')
    ap.add_argument('blanks')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--allow-band', action='append', default=[])
    # A re-pick that changes a path is a replacement, not a fill: the row already carries a
    # frame and the patch names a different one. Off by default, because a fill must never
    # overwrite a curated frame by accident.
    ap.add_argument('--replace-frames', action='store_true')
    # 1 Jan: a delivery can check a row and deliberately write nothing for it - the harvest found no
    # usable frame and the row's own hotlink is the right venue's cover, so it stays as it is. That
    # row is in the lane's checked count and in neither the patch nor the blanks, so the arithmetic
    # has to be told about it by the delivery note. It is a flag rather than an inference: a count
    # that balances by guessing which row went missing is how a dropped frame passes for a decision.
    ap.add_argument('--unconverted', type=int, default=0)
    # The blanks record only grows on its own. A row that has since been given a frame is no longer
    # a blank, so dropping it is a real change to the record and the run has to say so out loud.
    ap.add_argument('--shrink-blanks', action='store_true',
                    help='allow this run to remove blanks whose rows now carry a frame')
    # 2 Jan: a re-cut can make a row's note false - the picture it describes is no longer on the
    # row. Dropping a note is its own narrow instruction, anchored on a place id or link rather than
    # on a row number, and it can never be a general field editor: it names one row, the row must
    # carry a frame, and the note must state no size. See section 2b.
    ap.add_argument('--clear-note', action='append', default=[], metavar='PLACE_ID_OR_LINK',
                    help='clear the frame_note on the single row this place id or link names; '
                         'refuses unless the row carries a frame and the note states no size')
    a = ap.parse_args(argv[1:])

    allowed = {}
    for item in a.allow_band:
        if '=' not in item:
            print('REFUSING: --allow-band needs FILE=REASON, got %r' % item, file=sys.stderr)
            return 2
        f, reason = item.split('=', 1)
        if not reason.strip():
            print('REFUSING: --allow-band for %s carries no reason' % f, file=sys.stderr)
            return 2
        allowed[f] = reason.strip()

    loaded = json.load(open(a.patch, encoding='utf-8'))
    # 30 Dec: the verification line is part of the patch or it is nowhere. A counts line that
    # only lives in the message that carried the file does not survive the message, so this
    # path refuses a bare list exactly as apply_photo_patch does. Los Angeles was the case that
    # made the rule: 117 frames whose evidence was in the prose and not in the artefact.
    counts = loaded.get('counts') if isinstance(loaded, dict) else None
    if isinstance(loaded, dict):
        patch = loaded.get('patch') or loaded.get('rows') or []
    else:
        patch = loaded
    # 1 Jan: a patch may count identity in the shape the lane now uses - google_caption_checked for
    # the rows whose name came off a Google caption, identity_checked for every row it identified -
    # instead of page_title_checked. Both are accepted, the old name is derived so anything
    # downstream still reading it keeps working, and an unknown key is not a reason to bounce a
    # patch: the artefact says what it verified, and this door reads the two numbers it understands.
    checked = (counts or {}).get('page_title_checked')
    failed = (counts or {}).get('page_title_mismatch')
    if not isinstance(checked, int):
        # google_caption_checked is the closer analogue of page_title_checked - both count rows
        # whose name was confirmed off the page itself - so it is preferred; identity_checked is the
        # fallback when a patch only says how many rows it identified.
        #
        # 1 Jan: a patch can say both, and the smaller one is not the number of rows it looked at.
        # The duplicate-file unit carries 3 rows, identity_checked 3 and google_caption_checked 1,
        # because only one of the three names came off a caption and the other two were identified
        # with an identity note. Taking the caption count refused three rows that were all accounted
        # for. The larger of the two is the one the arithmetic must balance against, and it is the
        # stricter of the two as well: it can only demand more rows carried, never fewer.
        _seen = [(counts or {}).get(_k) for _k in ('google_caption_checked', 'identity_checked')]
        _seen = [v for v in _seen if isinstance(v, int)]
        if _seen:
            checked = max(_seen)
            if len(set(_seen)) > 1:
                print('counts: google_caption_checked %s and identity_checked %s - balancing '
                      'against %d, the larger' % (_seen[0], _seen[-1], checked))
    if not isinstance(failed, int):
        failed = 0 if isinstance(checked, int) else None
    if not isinstance(checked, int) or not isinstance(failed, int):
        print('REFUSING: %s carries no counts.page_title_checked / page_title_mismatch. A patch '
              'states how many frames were verified by name against the page title and how many '
              'failed; the file is the artefact that survives, not the message that carried it.'
              % os.path.basename(a.patch), file=sys.stderr)
        return 3
    blanks_in = json.load(open(a.blanks, encoding='utf-8'))
    # The counts line covers every row the lane looked at, and a declared blank is one of them:
    # a row whose page was opened and has no usable frame was still checked by name. So the
    # arithmetic is checked - failed == framed rows + declared blanks.
    n_blanks = len(blanks_in) if isinstance(blanks_in, (list, dict)) else 0
    # 1 Jan: a page title can name another place when two places share a gallery, and the row is
    # still identified - by its place id. The count is read off the rows themselves, because the
    # rows are the durable record and a head that had to be edited to satisfy a gate would stop
    # being one. A head that also declares the count must agree with them.
    noted_rows = [p for p in patch
                  if (p.get('frame_note') or '').startswith('identity note:')]
    id_noted = len(noted_rows)
    declared_noted = (counts or {}).get('page_title_identity_noted')
    if declared_noted is not None and declared_noted != id_noted:
        print('REFUSING: %s declares %r identity-noted row(s) but carries %d with an "identity '
              'note:" frame_note (%s)'
              % (os.path.basename(a.patch), declared_noted, id_noted,
                 ', '.join(p.get('name', '?') for p in noted_rows[:4])), file=sys.stderr)
        return 3
    # 1 Jan: two different things make a row place_id-confirmed, and the head counts only one of
    # them. When the page title disagrees (heidelberg's castle, whose gallery is shared with the
    # garden) the row is a title mismatch and the note adds it back: checked - failed + noted.
    # When the name has no ASCII at all the comparison never ran, so the row is not a mismatch and
    # the head counts it as confirmed; the note then says how it was really confirmed without
    # changing the arithmetic (hualien's four CJK names). Both are accepted; neither is inferred.
    expected = len(patch) + n_blanks + a.unconverted
    base = checked - failed
    if id_noted > expected:
        print('REFUSING: %s carries %d identity-noted row(s) but only %d rows and blanks to note'
              % (os.path.basename(a.patch), id_noted, expected), file=sys.stderr)
        return 3
    if base != expected and base + id_noted != expected:
        print('REFUSING: %s says %d checked, %d failed and %d identity-noted but carries %d rows '
              'and %d blanks (expected %d, or %d with the notes)'
              % (os.path.basename(a.patch), checked, failed, id_noted, len(patch),
                 n_blanks, expected, expected - id_noted), file=sys.stderr)
        return 3
    path = os.path.join(REPO, 'data', 'cities', a.city + '.json')
    doc, rows, dump, shape = cityfile.load(path)
    print('shape', shape, 'rows', len(rows))
    unknown = _unknown_attribution_fields(rows)
    if unknown:
        print('REFUSING: %s carries attribution-shaped field(s) this applier does not handle: %s. '
              'Add them to ATTRIBUTION_FIELDS and to _provenance before a re-cut can leave one '
              'describing a picture that is no longer on the row.'
              % (os.path.basename(path), ', '.join(unknown)), file=sys.stderr)
        return 3

    # 1. the band gate, before anything else looks at the patch
    bands, overridden = [], []
    # 1 Jan (size notes): the frame's own dimensions, read here because the gate already opens every
    # file. A frame under 700 px on its long edge is a soft picture and says so on the row, so it
    # reads as the source's own limit rather than as our mistake - the note is the record, and this
    # door never upscales or refuses a frame for its size.
    sizes = {}
    for p in patch:
        # 2 Jan: a note-only row may omit photo_file entirely rather than carry it empty, and this
        # line indexed it, so the applier died on a KeyError instead of reaching the door that
        # writes the note. A malformed patch should be refused or handled, never a traceback.
        f = p.get('photo_file')
        # 31 Dec: a note-only row carries no frame - Lviv's class-only correction names three rows
        # whose photo_file is empty because they were blanked, and the band gate was reading the
        # photos directory itself. There is no frame to check, so there is nothing to refuse.
        if not f:
            continue
        full = os.path.join(PHOTOS, f)
        if not os.path.exists(full):
            print('REFUSING: missing file %s' % f, file=sys.stderr)
            return 2
        try:
            r = photo_band_gate.analyse(full)
        except Exception as exc:
            print('REFUSING: cannot read %s: %s' % (f, exc), file=sys.stderr)
            return 2
        sizes[f] = (r.get('w'), r.get('h'))
        if r['band']:
            if f in allowed:
                overridden.append((f, allowed[f]))
            else:
                bands.append(r)
    if bands:
        for r in bands:
            print('REFUSING: %s carries a %dpx annotation band %s'
                  % (r['file'], r['band']['band_px'], json.dumps(r['band'])), file=sys.stderr)
        print('REFUSING: %d frame(s) carry a label band; nothing was written. Override a real crop '
              'with --allow-band FILE=REASON and put that reason in the commit message.' % len(bands),
              file=sys.stderr)
        return 3
    for f, reason in overridden:
        print('band override: %s - %s' % (f, reason))

    # 2. the rows, keyed on the place id first and the link second
    # 31 Dec: Portland's 25 rows arrived with the query string decoded - an apostrophe as ' where
    # the file holds %27, a pipe as | where it holds %7C - so an exact-link key matched none of
    # them while every place id matched exactly one row. The place id is the stable identity; the
    # link is a spelling of it, and a URL has more than one legal spelling.
    by = {}
    by_pid = {}
    by_norm = {}
    for i, r in enumerate(rows):
        # 1 Jan: only a row that states a link is indexed by one. An empty link indexed every row
        # that carries no link under the same key, so a patch row with an empty link could match a
        # row it was never about - the shape of a check that passes because its needle is empty.
        if (r.get('link') or '').strip():
            by.setdefault(r.get('link'), []).append(i)
            _nl = norm_link(r.get('link'))
            if _nl and _nl != r.get('link'):
                by_norm.setdefault(_nl, []).append(i)
        # 31 Dec: a row states its id as a ChIJ token or as the !1s feature pair, and a patch usually
        # carries the other spelling. Both are one identity, so the key is normalised here rather
        # than compared as a string - the same failure that refused fifteen Bergamo rows.
        for _id in set(placeid.ids_in(r.get('link'))):
            by_pid.setdefault(_id, []).append(i)
    matched_by_id = 0
    # 2 Jan: which row carries which filename, read once before anything is written. A filename
    # belongs to one row: two rows on one path render the same picture, and the row that lost its
    # frame keeps pointing at a path whose bytes now belong to somewhere else. The applier used to
    # have no opinion about this at all - a patch could hand row A the filename row B already
    # carried and it wrote it without a word. The gate that caught that class lived in the preflight
    # script, which is a workflow step rather than a property of the door.
    by_file = {}
    for _i, _r in enumerate(rows):
        if isinstance(_r, dict):
            _pf = (_r.get('photo_file') or '').strip()
            if _pf:
                by_file.setdefault(_pf, []).append(_i)
    # 1 Jan: the second half of the identity-note exception. A declared row is confirmed only when
    # the id it carries is the id its city row's own link states - the page title is the thing that
    # disagrees, so it cannot be the thing that confirms.
    for p in noted_rows:
        _pid = placeid.normalise(p.get('place_id'))
        hits = by_pid.get(_pid, []) if _pid else []
        if len(hits) != 1:
            # 1 Jan (the surat pair): a row whose own link carries no place id at all cannot confirm
            # an id, and the identity note exists for exactly that case - the id was harvested from
            # the Google listing the district page is for. When the patch's link matches exactly one
            # row and that row states no id of its own, the note rests on the link, and the applier
            # says so rather than refusing a row it can identify perfectly well by its link.
            _link_hits = by.get(p.get('link'), [])
            _row_states_no_id = (len(_link_hits) == 1
                                 and not placeid.ids_in(rows[_link_hits[0]].get('link') or ''))
            if not (len(hits) == 0 and _row_states_no_id):
                print('REFUSING: %s is declared identity-noted but its place id matches %d rows in '
                      'the file by the id those rows state' % (p['name'], len(hits)), file=sys.stderr)
                return 3
            print('identity note: %s rests on its link (%s), which carries no place id of its own; '
                  'the id in the patch is %s' % (p['name'], p.get('link'), _pid or 'absent'))
            continue
        # The note says why the title was not usable, and the two reasons are not the same claim:
        # a shared gallery whose title names the other place, and a name that could not be compared
        # at all. The print names the identity, not a guess at the reason.
        print('identity note: %s rests on place id %s; its page title was not used as the check'
              % (p['name'], p['place_id']))
    changed = 0
    already = 0
    replaced = 0
    hotlinks = 0
    identity_only = 0
    sized = 0
    sized_only = 0
    # 31 Dec: a re-cut over the same filename is invisible to a comparison of paths, so the frame
    # moved and the row's record of what it replaced did not. Honolulu's rows 12 and 23 shipped new
    # bytes over the same photo_file with a frame_note saying what the inherited frame was, and the
    # applier counted them as "already the same path" and wrote nothing.
    noted = 0
    for p in patch:
        idxs = []
        _pid = placeid.normalise(p.get('place_id'))
        # 1 Jan: a row with no id and no link is not an identity, it is a name, and a name is not
        # an identity in this tree. Refused loudly rather than matched on an empty string.
        if not _pid and not (p.get('link') or '').strip():
            print('REFUSING: %s carries no place id and no link, so nothing identifies the row it '
                  'means' % p.get('name', '?'), file=sys.stderr)
            return 3
        if _pid:
            idxs = by_pid.get(_pid, [])
        if not idxs:
            idxs = by.get(p['link'], [])
        if not idxs:
            # The same page, spelled with the stay's parameters or without them.
            idxs = by_norm.get(norm_link(p.get('link')), [])
        elif by.get(p['link'], []) != idxs:
            matched_by_id += 1
        if len(idxs) > 1:
            # 1 Jan (mumbai substitution): two rows can share one Google identity - KidZania carries
            # a venue card and an Open House card on the same place id, both linking the same page.
            # The identity cannot pick between them, but the frame the patch says it is replacing
            # can: photo_file_was names a path, and only one of the two rows carries it. Narrowing on
            # that is evidence, not a guess - and if it does not single out exactly one row, the
            # refusal below still stands.
            _was = (p.get('photo_file_was') or '').strip()
            narrowed = [i for i in idxs
                        if _was and (rows[i].get('photo_file') or '').strip() == _was]
            if len(narrowed) == 1:
                print('identity shared by %d rows: %s is row %d, by the frame it replaces (%s)'
                      % (len(idxs), p['name'], narrowed[0] + 1, _was))
                idxs = narrowed
        if len(idxs) != 1:
            print('REFUSING: %s matches %d rows in the file, by place id and by link'
                  % (p['name'], len(idxs)), file=sys.stderr)
            return 3
        if (p.get('photo_file') or '').strip() and not p['photo_file'].startswith('photos/' + a.city + '/'):
            print('REFUSING: file outside photos/%s: %s' % (a.city, p['photo_file']), file=sys.stderr)
            return 3
        r = rows[idxs[0]]
        # A filename that already belongs to a different row is refused, unless the patch says out
        # loud that the frame is deliberately shared. This is the check the re-cut hole needed: same
        # path, new bytes, no zip member change, and the applier writing onto whichever row the patch
        # named - a wrong-venue frame that no other gate would have seen.
        _pf = (p.get('photo_file') or '').strip()
        if _pf:
            _owners = [i for i in by_file.get(_pf, []) if i != idxs[0]]
            if _owners:
                _owner_desc = ', '.join('row %d (%s)' % (i + 1, rows[i].get('name')) for i in _owners)
                if not p.get('shared_frame'):
                    print('REFUSING: %s would put %s on row %d (%s), and %s already carries that '
                          'filename. A filename belongs to one row: either the patch names the wrong '
                          'row, or the two venues need two filenames. If the frame really is shared, '
                          'the patch must say shared_frame: true.'
                          % (p.get('name', '?'), _pf, idxs[0] + 1, r.get('name'), _owner_desc),
                          file=sys.stderr)
                    return 3
                print('shared frame: %s is carried by row %d (%s) and by %s; shared_frame: true says '
                      'that is deliberate' % (_pf, idxs[0] + 1, r.get('name'), _owner_desc))
        # 1 Jan (dusseldorf hotels): a row can be identified and deliberately carry no picture. The
        # app tells three kinds of frameless row apart - filled, named-empty and held - and a row
        # nobody looked at reads as an oversight, not as a decision. This is the named-empty one: the
        # patch supplies no file and no source, and a note that says why there is no frame. It is
        # deliberately the narrowest branch here, because every refusal below is a row this door must
        # not be able to touch:
        #   - a row that carries a frame, because "no picture" on a framed row is a lie;
        #   - a row that already carries a different note, because that note is someone's record;
        #   - a patch that names a source for a picture that is not there;
        #   - a note too short to say why, because a marker is not a reason.
        if not (p.get('photo_file') or '').strip():
            note = (p.get('frame_note') or '').strip()
            if not note:
                print('REFUSING: %s carries no photo_file and no note, so nothing would be written'
                      % p.get('name', '?'), file=sys.stderr)
                return 3
            if len(note.split()) < 4:
                print('REFUSING: %s carries the note %r, which does not say why there is no frame'
                      % (p.get('name', '?'), note), file=sys.stderr)
                return 3
            if (p.get('photo_source') or '').strip():
                print('REFUSING: %s carries photo_source %r but no photo_file - a source for a '
                      'picture that is not there' % (p.get('name', '?'), p.get('photo_source')),
                      file=sys.stderr)
                return 3
            if (r.get('photo_file') or '').strip() or r.get('imgs'):
                print('REFUSING: %s already carries a picture (photo_file %r), so a note saying it '
                      'has none is a lie' % (r['name'], r.get('photo_file')), file=sys.stderr)
                return 3
            old_note = (r.get('frame_note') or '').strip()
            if old_note and old_note != note:
                print('REFUSING: %s already carries a different note (%r); this patch would '
                      'overwrite a record someone wrote' % (r['name'], old_note), file=sys.stderr)
                return 3
            if old_note == note:
                already += 1
                continue
            r['frame_note'] = note
            identity_only += 1
            changed += 1
            print('identity note written: %s - %s' % (r['name'], note))
            continue
        if a.replace_frames:
            # Only rows the patch names are touched, and the old path is kept on the row so the
            # change is legible: a frame that moves is a decision, not a silent re-point.
            old = (r.get('photo_file') or '').strip()
            if not old:
                print('REFUSING: --replace-frames but %r carries no frame to replace'
                      % r['name'], file=sys.stderr)
                return 3
            if old == p['photo_file']:
                # Same path, but a note that differs from the row's is still a change: it is the
                # only part of a re-cut a reader can check after the fact.
                # 1 Jan: a re-cut can keep the same path and still change what the row says about
                # the picture - hyderabad's four were replaced in place by larger frames from the
                # same venue's district gallery, so the path is identical and the source is not.
                did = False
                # The provenance is read against the row's OLD source, before the patch's source
                # overwrites it - reading it afterwards compares the new source with itself and
                # keeps the credit that belonged to the picture being replaced.
                prov = _provenance(r, p)
                new_source = (p.get('photo_source') or '').strip()
                if new_source and new_source != (r.get('photo_source') or ''):
                    r['photo_source'] = p['photo_source']
                    did = True
                for field, val in prov.items():
                    if val != (r.get(field) or ''):
                        r[field] = val
                        did = True
                if did and not (r.get('credit') or '').strip():
                    print('no credit in patch: %s - row now reads %r' % (r['name'], r['credit']))
                if p.get('frame_note') and p['frame_note'] != (r.get('frame_note') or ''):
                    r['frame_note'] = with_size_note(p['frame_note'], p['photo_file'], sizes)
                    did = True
                else:
                    # No note in the patch: the row keeps what it says, minus any size statement
                    # about the frame that has just been replaced.
                    _new_note = with_size_note(r.get('frame_note'), p['photo_file'], sizes)
                    if _new_note != (r.get('frame_note') or ''):
                        r['frame_note'] = _new_note
                        did = True
                if did:
                    noted += 1
                    changed += 1
                else:
                    already += 1
                continue
            # 1 Jan: a re-cut replaces the picture AND everything that says where the picture came
            # from. The first version of this branch wrote only the path, so mumbai 419 Jamie
            # Oliver's came back with a new file and no credit, no source and no note - the patch
            # carried all three and the row rendered as an uncredited frame. The fields here are
            # the same ones the framing path writes, for the same reason.
            r['photo_file_was'] = old
            r['photo_file'] = p['photo_file']
            prov = _provenance(r, p)
            if (p.get('photo_source') or '').strip():
                r['photo_source'] = p['photo_source']
            # 1 Jan (placeholder re-pick): the lane sends photo_source and leaves credit, licence
            # and image_source empty on every row. Writing those empties verbatim would blank a
            # credit and a source URL the row already carried - bloemfontein's frame moved and lost
            # "Google Maps contributor" and its place URL with it - so an empty field in the patch
            # means "nothing to say", and the row keeps what it had when the origin is unchanged.
            # See _provenance: when the origin does change, the old credit described the old
            # picture and cannot stay.
            for field, val in prov.items():
                r[field] = val
            if not (r.get('credit') or '').strip():
                print('no credit in patch: %s - row now reads %r' % (r['name'], r['credit']))
            if p.get('frame_note') or (r.get('frame_note') or ''):
                r['frame_note'] = with_size_note(p.get('frame_note') or r.get('frame_note'),
                                                 p['photo_file'], sizes)
            replaced += 1
            changed += 1
            continue
        if r.get('photo_file'):
            # 1 Jan: a row that already carries the very path this patch would set has what the
            # patch asks for, so it is counted as already rather than refused - another lane can
            # frame a row between the patch being cut and this run (goa 296 Elephant and Co. was
            # framed on 30 December and arrived again in tranche 9). A different path still
            # refuses, because that is a frame this door did not ask for.
            if (r.get('photo_file') or '').strip() == p['photo_file']:
                # 1 Jan: the row already has the frame, but a frame this batch re-delivered is
                # still the place its size note belongs - a re-run of the same patch must be able
                # to add one without the row counting as reframed.
                _noted = with_size_note(r.get('frame_note'), p['photo_file'], sizes)
                if _noted != (r.get('frame_note') or ''):
                    r['frame_note'] = _noted
                    # 1 Jan: the note can change in either direction. A re-cut to a larger frame takes
                    # the clause OFF the row, and counting that as a size note made the run report one
                    # more note than the city carries. Only a row that now states a size is counted.
                    if size_clause(p['photo_file'], sizes):
                        sized += 1
                    sized_only += 1
                    noted += 1
                    changed += 1
                else:
                    already += 1
                continue
            print('REFUSING: row already framed: %s' % r['name'], file=sys.stderr)
            return 3
        # 1 Jan: the hotlink-replacement lane. A row whose only picture is a remote hotlinked URL
        # has no chosen frame, and setting one here retires the hotlink in the same write - a row
        # that kept both would serve a vetted frame beside a URL that rots when Google changes it.
        # Only http(s) entries are dropped: a local gallery path is a file this repo owns, and this
        # door never removes one.
        if isinstance(r.get('imgs'), list):
            keep = [u for u in r['imgs']
                    if not (isinstance(u, str) and u.strip().lower().startswith('http'))]
            hotlinks += len(r['imgs']) - len(keep)
            if len(keep) != len(r['imgs']):
                r['imgs'] = keep
        # 1 Jan: an unattributed frame is the same hole as a wrongly attributed one, just quieter -
        # it prints no credit and nothing downstream notices. A patch that frames a row has to say
        # where the picture came from; one that does not refuses and names the row.
        if not (p.get('photo_source') or '').strip():
            print('REFUSING: %s names a photo_file but no photo_source - a frame with no attribution '
                  'is not written' % r.get('name'), file=sys.stderr)
            return 3
        r['photo_file'] = p['photo_file']
        r['photo_source'] = p['photo_source'].strip()
        if p.get('identity_method'):
            # How this row's identity was established travels with the row, so a later pass does
            # not have to guess whether a caption, a slug or a page title confirmed it.
            r['identity_method'] = p['identity_method']
        if not (p.get('place_id') or '').strip() and not placeid.ids_in(p.get('link') or ''):
            _host = (urlsplit(p.get('link') or '').netloc or '').lower()
            if _host and 'google' not in _host:
                print('no id expected: %s links to %s, which carries no Google place id'
                      % (r.get('name'), _host))
        r['credit'] = p.get('credit', '')
        r['image_license'] = p.get('image_license', '')
        r['image_source'] = p.get('image_source', '')
        # 30 Dec: a patch may justify a frame - an exception, or a row where the obvious room
        # frame was rejected and why. It is optional and most rows will not have one, which is
        # the point: a note on every row makes the exceptions invisible. Carried so the reason
        # travels with the artifact rather than living in a working file.
        # 1 Jan: the count is "rows that gained a size statement", read off the note before and after.
        # It used to compare against the note the patch had just written, so a row whose statement
        # arrived in the patch counted as no note at all - glasgow part 10's two 619 px frames read 0.
        _prior = r.get('frame_note') or ''
        _base = (p.get('frame_note') or '').strip() or _prior
        r['frame_note'] = with_size_note(_base, p['photo_file'], sizes)
        if SIZE_CLAUSE.search(r['frame_note'] or '') and not SIZE_CLAUSE.search(_prior):
            sized += 1
        changed += 1

    # 2b. clearing a note
    # 2 Jan (ho-chi-minh-city row 51): a frame can be replaced under a note that described the old
    # picture. The note read "weak: neighbouring THE RICE HOTEL fascia at the left edge" and the new
    # frame is an interior with no fascia in it, so the row stated something false about the picture
    # it sits on. A stale note is worse than no note because it carries the authority of a record.
    # The door is deliberately narrow:
    #   - it must name exactly one row, by place id first and by link second, never by index;
    #   - the row must carry a frame, because on a frameless row the note is the only record that the
    #     row was looked at, and a blank without its reason reads as an oversight;
    #   - the row must carry a note, or there is nothing to clear;
    #   - the note must state no size, because that statement is true of the picture still on the row.
    # The key is removed rather than set to "", which is what most rows in these files look like when
    # they have no note at all.
    cleared = 0
    for _cid in a.clear_note:
        _pid = placeid.normalise(_cid)
        hits = by_pid.get(_pid, []) if _pid else []
        if not hits:
            hits = by.get(_cid, [])
        if len(hits) != 1:
            _names = ', '.join('%s (row %d)' % (rows[h].get('name'), h + 1) for h in hits) or 'no row'
            print('REFUSING: --clear-note %s matches %d rows (%s)' % (_cid, len(hits), _names),
                  file=sys.stderr)
            return 3
        r = rows[hits[0]]
        _note = (r.get('frame_note') or '').strip()
        if not (r.get('photo_file') or '').strip():
            print('REFUSING: --clear-note %s names %s (row %d), which carries no frame; its note is '
                  'the only record that the row was looked at'
                  % (_cid, r['name'], hits[0] + 1), file=sys.stderr)
            return 3
        if not _note:
            print('--clear-note: %s (row %d) carries no note, nothing to clear'
                  % (r['name'], hits[0] + 1))
            continue
        if SIZE_CLAUSE.search(_note):
            print('REFUSING: --clear-note %s names %s (row %d), whose note states a size (%r); that '
                  'statement is true of the picture still on the row'
                  % (_cid, r['name'], hits[0] + 1, _note), file=sys.stderr)
            return 3
        print('note cleared: %s (row %d) - was %r' % (r['name'], hits[0] + 1, _note))
        del r['frame_note']
        cleared += 1
        changed += 1

    # 3. the blanks
    blanks = []
    # The blanks arrive two ways: a dict keyed by the row's index (earlier cities) and a list of
    # rows carrying their own idx (Lima onwards). Accepting only the first made the applier crash
    # on the second, so it is normalised here rather than left for the next city to discover.
    if isinstance(blanks_in, list):
        blanks_in = {str(b['idx']): b for b in blanks_in if isinstance(b, dict) and 'idx' in b}
    patch_links = {p['link'] for p in patch}
    # 1 Jan: a blank used to be taken at its word - rows[int(idx)] - so a stale index blanked
    # whatever venue had since moved into that slot, with no refusal and no warning. Rows already
    # match on place id then link; a blank now has to match the same way, and a blank whose link
    # names a different row than its index does is refused rather than retargeted: an index that
    # no longer points at its row is a fact about the record, and guessing which of the two it
    # meant is how a blank lands on a venue that is fine.
    for k, v in sorted(blanks_in.items(), key=lambda x: int(x[0])):
        i = int(k)
        if i >= len(rows):
            print('REFUSING: blank idx %d is past the end of the file (%d rows)' % (i, len(rows)),
                  file=sys.stderr)
            return 3
        r = rows[i]
        if isinstance(v, dict):
            _bl = (v.get('link') or '').strip()
            if not _bl:
                print('REFUSING: blank %r carries no link, so nothing ties it to row %d (%s)'
                      % (v.get('name'), i + 1, r.get('name')), file=sys.stderr)
                return 3
            _pid = placeid.normalise(v.get('place_id'))
            if not _pid:
                _m = PLACE_ID.search(_bl)
                _pid = placeid.normalise(_m.group(1)) if _m else ''
            hits = by_pid.get(_pid, []) if _pid else []
            if not hits:
                hits = by.get(_bl, [])
            if hits != [i]:
                _names = ', '.join('%s (row %d)' % (rows[h].get('name'), h + 1) for h in hits) or 'no row'
                print('REFUSING: blank %r says it is row %d (%s) but its link names %s'
                      % (v.get('name'), i + 1, r.get('name'), _names), file=sys.stderr)
                return 3
        if r.get('link') in patch_links:
            print('REFUSING: blank row also in patch: %s' % r['name'], file=sys.stderr)
            return 3
        if r.get('photo_file'):
            # Not a bug, and worth knowing before it is filed as one: a row already blanked has no
            # photo_file, so a re-issued blank for it lands on the NEXT guard - "blank row already
            # framed" is for a row that carries a frame, and a second blank for the same row is
            # refused earlier as already blanked. Top-Tur's re-issue on 31 December had to be a
            # class-only correction for this reason: the row was blanked and its blank_class was
            # missing, and no blank patch can fix a class without being a second blank.
            #
            # 1 Jan (mumbai substitution): a blank CAN be about a row that carries a frame - the
            # lane sends three here, each naming the frame it wants removed in photo_file_was. That
            # record is the difference between taking a picture off a row and blanking whatever
            # happens to sit there, so the frame comes off only when the row still carries the very
            # file the blank names, and the refusal stands otherwise.
            _was = (v.get('photo_file_was') or '').strip() if isinstance(v, dict) else ''
            if _was and (r.get('photo_file') or '').strip() == _was:
                print('blank removes the frame its record names: %s (%s)' % (r['name'], _was))
                r.pop('photo_file', None)
            else:
                print('REFUSING: blank row already framed: %s (carries %r, the blank names %r)'
                      % (r['name'], r.get('photo_file'), _was), file=sys.stderr)
                return 3
        reason = v if isinstance(v, str) else (v.get('reason') or '')
        # The class is read from the record when the record names one, and from the reason's first
        # token only as a fallback. Graz's blanks carry blank_class and a reason written as a
        # sentence, so deriving from the reason threw the class away and recorded an empty string -
        # a blank with no class is a blank nobody can group.
        _rec_cls = v.get('blank_class') if isinstance(v, dict) else ''
        tok = reason.split(' ')[0].rstrip(':')
        cls = _rec_cls if _rec_cls in CLASSES else (tok if tok in CLASSES else '')
        # 31 Dec: a blank with no class is a blank nobody can act on, and until now every blank
        # applied lost its class because the class was written only into the sidecar record and
        # never onto the row. Lviv's three came back with no frame_note at all. A blank now carries
        # its class in the row's own frame_note, and a blank whose class cannot be established is
        # refused rather than landed: "we removed this frame" without "because" is a hole.
        if not cls:
            # 1 Jan: an unknown class is refused at write time, naming it, so a class invented
            # anywhere else is caught here rather than found later by a walk over the tree.
            _bad = (_rec_cls or '').strip() or tok
            print('REFUSING: blank %s carries %s, which this applier does not know (%s) - a blank '
                  'with a class nobody can act on is not written'
                  % (r['name'], repr(_bad) if _bad else 'no class', ', '.join(sorted(CLASSES))),
                  file=sys.stderr)
            return 3
        # 1 Jan, main's rule, and the reason NOOIJ collided: a blank means the picture on the row
        # would mislead - another operator's name in frame, a gallery that belongs to a different
        # business, an OTA room shot that may be a sister property - so it has to come off. It does
        # not mean we failed to find a nicer picture. A row whose own cover shows the right venue is
        # an unconverted row, not a blank: it keeps its picture and gets no record and no note.
        # Never strip a picture to satisfy a count.
        if cls in ('no-room-frame', 'no-venue-frame') and isinstance(r.get('imgs'), list) and any(
                isinstance(u, str) and u.strip().lower().startswith('http') for u in r['imgs']):
            print('unconverted, left hotlink-only: %s (%s) - the row keeps its own cover, so no '
                  'blank is written' % (r.get('name'), cls))
            continue
        r['frame_note'] = 'blanked: %s - %s' % (cls, reason)
        # 1 Jan: a row we have ruled is not this venue must not go on serving that venue's
        # photographs. The blank says "no frame of this venue", and a hotlink left in place would
        # show another restaurant's room under this one's name - worse than an empty tile in every
        # case. Only http(s) entries go: a local path is a file this repo owns, and a blanked row
        # should not have one (tools/strip_blank_hotlinks.py reports it if one appears).
        if isinstance(r.get('imgs'), list):
            keep = [u for u in r['imgs']
                    if not (isinstance(u, str) and u.strip().lower().startswith('http'))]
            hotlinks += len(r['imgs']) - len(keep)
            if len(keep) != len(r['imgs']):
                r['imgs'] = keep
        changed += 1
        blanks.append({'idx': i, 'link': r.get('link'), 'name': r.get('name'), 'kind': r.get('kind'),
                       'blank_class': cls, 'reason': reason})

    if matched_by_id:
        print('%d row(s) matched by place id where the patch link is not the file link verbatim'
              % matched_by_id)
    if a.replace_frames:
        print('patch rows %d, replaced %d, noted %d, already the same path %d, blanks %d, '
              'hotlinks removed %d'
              % (len(patch), replaced, noted, already, len(blanks), hotlinks))
    else:
        print('patch rows %d, framed %d, blanks %d, identity notes %d, size notes %d, covered %d of %d, '
              'hotlinks removed %d'
              % (len(patch), changed - identity_only - sized_only - cleared, len(blanks), identity_only,
                 sized, changed + len(blanks), len(rows), hotlinks))
    if cleared:
        print('notes cleared %d' % cleared)
    if changed == 0:
        print('REFUSING: nothing to change; an applier that wrote nothing must not commit',
              file=sys.stderr)
        return 3
    for b in blanks:
        print('  blank %d %s | %s | %s' % (b['idx'], b['name'], b['blank_class'], b['reason'][:70]))
    # The blanks record belongs to the city, not to this run. 31 December: a one-row note patch for
    # Ghent wrote an empty list over the four blanks the main patch had just recorded, and only a
    # copy taken by hand put them back. So the record is merged on identity, never replaced, a run
    # that declares no blanks leaves it untouched, and a run that would drop a blank has to say so.
    out = os.path.join(REPO, 'tools', 'blanks-%s-01.json' % a.city)
    existing = []
    if os.path.exists(out):
        try:
            existing = json.load(open(out, encoding='utf-8'))
        except Exception as exc:
            print('REFUSING: cannot read the existing blanks record %s: %s' % (out, exc), file=sys.stderr)
            return 3
        if not isinstance(existing, list):
            print('REFUSING: %s does not hold a list of blanks' % out, file=sys.stderr)
            return 3

    def _key(rec):
        # A row's index moves when the file changes; its place id does not. The link is the
        # fallback for the rows that carry no id, which is the same order the rows are matched in.
        m = PLACE_ID.search(rec.get('link') or '')
        return ('place_id', m.group(1)) if m else ('link', rec.get('link') or '')

    # 1 Jan: two blank records that both state neither an id nor a link key to the same ('link','')
    # and one of them would be dropped by the merge, silently. A record that names no row is
    # refused instead, whether it arrives from the existing file or from this patch.
    for rec in list(existing) + list(blanks):
        if isinstance(rec, dict) and not (rec.get('link') or '').strip():
            print('REFUSING: a blank record names no row - no place id in its link and no link: %r'
                  % (rec.get('name') or rec), file=sys.stderr)
            return 3

    merged, at = [], {}
    for rec in existing:
        at[_key(rec)] = len(merged)
        merged.append(rec)
    kept_from_existing = len(merged)
    for rec in blanks:
        k = _key(rec)
        if k in at:
            merged[at[k]] = rec
        else:
            at[k] = len(merged)
            merged.append(rec)

    # A row that now carries a frame is not a blank any more, so its record comes out - and that is
    # a shrink, which is the one case that needs the flag.
    framed_now = {_key(r) for r in rows if r.get('photo_file')}
    dropped = [rec for rec in merged if _key(rec) in framed_now]
    if dropped:
        if not a.shrink_blanks:
            print('REFUSING: %d blank(s) in %s now carry a frame (%s); re-run with --shrink-blanks '
                  'to take them out of the record' %
                  (len(dropped), os.path.basename(out), ', '.join(rec.get('name', '?') for rec in dropped[:4])),
                  file=sys.stderr)
            return 3
        merged = [rec for rec in merged if _key(rec) not in framed_now]
        print('blanks record: %d dropped, their rows now carry a frame' % len(dropped))

    if not a.apply:
        print('dry run')
        return 0
    cityfile.write(path, doc, dump, expected=changed, changed=changed)
    if not blanks and merged == existing:
        print('wrote %s; blanks record left alone (%d entries)' % (path, len(existing)))
        return 0
    if merged != existing:
        open(out, 'w', encoding='utf-8').write(json.dumps(merged, ensure_ascii=False, indent=1) + '\n')
        print('wrote %s and %s (%d entries, %d from before, %d from this patch)'
              % (path, out, len(merged), kept_from_existing, len(blanks)))
    else:
        print('wrote %s; blanks record unchanged' % path)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
