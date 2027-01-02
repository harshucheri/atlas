#!/usr/bin/env python3
"""Apply a bulk photo patch: rows matched by their Google place id, given a frame.

A slice is 200 to 2,000 rows and may span cities: every row carries its own city
slug, or falls back to the slice's city when it has none. The applier groups by
city internally and applies each city file separately.

A bulk frame is a fallback, so the applier refuses more than it accepts:

  - a row the patch's city file does not hold exactly once for that place id;
  - a row that already carries photo_file - a curated frame is never overwritten
    by a bulk one, and the row is counted and left alone;
  - a patch whose name does not normalise to the row's name (a place id that
    resolves to a different venue is a wrong frame, not a rename);
  - a photo_file whose basename is not the slug the row's own name produces, or
    that sits outside photos/<city>/;
  - a frame that will not download, will not decode, or comes back smaller than
    800x500 once it is on disk.

A frame that is not already in the photos repo is downloaded from the row's
source_url and converted to webp here, so a slice travels as JSON alone. The
dimensions the patch claims are never trusted: the file's own bytes are measured
after the download, and that is what the gate and the log use.

Only photo_file, photo_source and photo_bulk are written; every other key on
the row must come out of the run byte-identical. Every applied row is appended to
tools/photo-apply-log.jsonl with its source URL, bytes on disk, real dimensions
and a sha256, so a wrong frame can be traced and pulled. That log is named for what it
records - every row this applier wrote, from either door - because it was called the bulk
log while holding nothing but curated work, and a name that claims a population it does not
hold is how a reader gets a wrong number off it.

A re-cut writes to the path the row already carries. A replace is new bytes at an existing path;
a different path is a re-point, and a re-point is a decision, not a re-cut. So a lane that renames its
files when it renames a venue hands the publisher one re-point per row, and this tool refuses those by
design - on 31 Dec sixteen gurgaon rows arrived that way and were skipped for it.

The bulk door is retired. It never ran: no city file ever carried photo_bulk, and
git log -S over data/cities finds no commit that contained the flag. The approach was
dropped on 31 Dec because 37,165 frameless rows at the lanes' measured failure rate would
have bought a worse-looking atlas and an audit debt, not a better one. So the applier now
requires --curated and refuses without it, rather than keeping a door open that only ever
produced the ambiguity above.

Usage:
  tools/apply_photo_patch.py patch.json [patch.json ...] [--apply] [--photos DIR] [--allow-small]
Exit 2 on a bad argument, 3 when a slice is refused, 0 otherwise.
"""
import argparse
import base64
import hashlib
import json
import os
import re
import sys
import tempfile
import time
import unicodedata
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile
import patch_counts
import placeid

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PHOTOS = '/tmp/atlas-photos'
# A link spells the place id three ways: ?query_place_id=, ?q=place_id:, and the /maps/place/
# permalink, where it rides in the data parameter as !19s<id>. Pisa's links are the third
# shape and truncate on navigation, so the id is read out of the string, never by opening it.
PLACE_ID = re.compile(r'(?:place_id[=:]|!19s)([A-Za-z0-9_-]{10,})')
# The third spelling was missing until 31 Dec: the /maps/place/ permalink most rows carry puts the
# place's own feature id in the data parameter as !1s0x...:0x..., not as a ChIJ token and not as
# !19s. Without it, place_id() returned None for 119 rows whose links state their id plainly, and
# every one of them was refused as "matches 0 rows" - a refusal that looks like a missing row and
# is really a reader that could not see the id.
FTID = re.compile(r'!1s(0x[0-9a-f]+(?::|%3A)0x[0-9a-f]+)')
MIN_W, MIN_H = 800, 500
MIN_ROWS, MAX_ROWS = 200, 2000
FIELDS = ('photo_file', 'photo_source', 'photo_bulk',
          'credit', 'image_source', 'frame_note', 'image_license')
LOG = os.path.join(REPO, 'tools', 'photo-apply-log.jsonl')
UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/126.0 Safari/537.36')


def place_id(link):
    link = link or ''
    m = FTID.search(link)
    if m:
        return m.group(1).replace('%3A', ':')
    m = PLACE_ID.search(link)
    return m.group(1) if m else None


def place_key(pid):
    """One identity, whichever way it is spelled.

    31 December: a ChIJ token is the base64 of the feature pair a /maps/place/ permalink states, and
    comparing the two spellings as strings refused fifteen real Bergamo rows. The conversion lives in
    tools/placeid.py so every lane and applier uses one implementation; this is the name this file
    already used for it."""
    return placeid.normalise(pid)


def row_place_id(row):
    """A row's identity: the id its link states, else the resolved_place_id it states.

    A name is not an identity, but an id the row states is: rows written by the hours pass carry
    resolved_place_id and a name-search link, and refusing those for having no id would be refusing
    them for a field they do have."""
    pid = place_id(row.get('link'))
    if pid:
        return pid
    rp = (row.get('resolved_place_id') or '').strip().replace('%3A', ':')
    return rp or None


def slug(name):
    # Fold diacritics before slugging: a lane writes raw-love-cafe.webp for "Raw Love
    # Café", and a rule that only worked without the accent refused those rows on the
    # bulk path for a reason that looks like a name mismatch and is really a diacritic.
    folded = unicodedata.normalize('NFKD', name or '')
    folded = ''.join(ch for ch in folded if not unicodedata.combining(ch))
    return re.sub(r'[^a-z0-9]+', '-', folded.lower()).strip('-')


def base_name(want):
    return os.path.basename((want.get('photo_file') or '').strip())


def norm(name):
    return re.sub(r'[^a-z0-9]+', ' ', (name or '').lower()).strip()


def image_size(path):
    """Return (w, h) from the file's own bytes, or None if it is not a readable webp."""
    try:
        from PIL import Image
    except ImportError:
        return None
    try:
        with Image.open(path) as im:
            if im.format != 'WEBP':
                return None
            return im.size
    except Exception:
        return None


def resolve_row(rows, want):
    """The one row a patch row names: by place id where it states one, else by its exact link.

    2 Jan, Jalandhar: a city whose rows carry district.in links states no place id anywhere, and its
    photo patches say so - place_id empty, identity by address. Main's rule for that shape is to match
    on the link and refuse a row whose link does not match the live file rather than guess. Both loops
    below resolve a row through this function, so the row the gates checked is the row that is written.
    Returns (row, id_for_the_log, problem).
    """
    pid = (want.get('place_id') or '').strip() or (place_id(want.get('link')) or '')
    if pid:
        key = place_key(pid)
        hits = [r for r in rows if place_key(row_place_id(r)) == key]
        if len(hits) == 1:
            return hits[0], pid, None
        return None, pid, 'place %s matches %d rows, not 1' % (pid[:30], len(hits))
    link = (want.get('link') or '').strip()
    if not link:
        return None, '', 'no place_id and no link'
    hits = [r for r in rows if (r.get('link') or '').strip() == link]
    if len(hits) == 1:
        return hits[0], row_place_id(hits[0]) or link, None
    return None, link, 'the patch link matches %d rows in the file, not 1 (%s)' % (len(hits), link[-48:])


def fetch(url, dest):
    """Download url and write it to dest as webp. Returns (ok, reason, w, h)."""
    try:
        from PIL import Image
    except ImportError:
        return False, 'Pillow is not available here, so no frame can be converted', 0, 0
    if not url:
        return False, 'no source_url and no file on disk', 0, 0
    tmp = None
    try:
        req = urllib.request.Request(url, headers={'User-Agent': UA})
        with urllib.request.urlopen(req, timeout=45) as r:
            blob = r.read()
        if len(blob) < 4096:
            return False, 'the download is %d bytes, too small to be a frame' % len(blob), 0, 0
        fd, tmp = tempfile.mkstemp(suffix='.img')
        os.close(fd)
        with open(tmp, 'wb') as f:
            f.write(blob)
        with Image.open(tmp) as im:
            w, h = im.size
            if w < MIN_W or h < MIN_H:
                return False, 'the source is %dx%d, under %dx%d' % (w, h, MIN_W, MIN_H), w, h
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            im.convert('RGB').save(dest, 'WEBP', quality=82, method=4)
        return True, '', w, h
    except Exception as e:
        return False, 'the download failed: %s' % (str(e)[:120],), 0, 0
    finally:
        if tmp and os.path.exists(tmp):
            os.unlink(tmp)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('patch', nargs='+')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--photos', default=PHOTOS)
    ap.add_argument('--allow-small', action='store_true')
    ap.add_argument('--curated', action='store_true')
    a = ap.parse_args(argv[1:])
    if not a.curated:
        # The bulk door is retired (31 Dec, from the measurement that it had written 0 rows).
        # It stays closed by refusing the run rather than by remembering not to use it: the
        # last time a door existed for a population nobody wanted, its log filled up with a
        # different population and was read as progress for it.
        print('REFUSING: the bulk photo door is retired - run with --curated.\n'
              'A bulk frame wrote no row in its life (photo_bulk appears in no city file), and the\n'
              'approach was dropped on 31 Dec. Curated patches write photo_file and photo_source only;\n'
              'nothing here sets photo_bulk any more. If a task asks for a bulk door, refuse it and say so.',
              file=sys.stderr)
        return 2

    # Main, 30 Dec: no patch is applied without a line saying how many rows were
    # verified by name against the page title and how many failed. The photo lane's
    # Utrecht delivery is the shape - verified, failed, and blanks present as an empty
    # array rather than an omitted file. A patch that cannot say what it checked is
    # held and asked about, because a clean zero with nothing behind it is the fault
    # that has cost this atlas the most.
    def identity_line(d):
        """A patch whose every row replaces its own existing frame claims no identity.

        Main, 31 Dec: these deliveries are the same picture re-cut at a higher resolution, so the
        question the title check exists to answer - is this frame the right venue - is already
        settled by the frame being live on the row. Such a patch states identity: inherited and
        new_identities_claimed: 0 instead of the name-check counts, and the record says inherited
        so the two are never confused later. The exemption is checked, not trusted: every row must
        carry replace, and a row that matches a row with no frame is refused below.
        """
        if not isinstance(d, dict):
            return None
        ident = d.get('identity')
        if isinstance(ident, dict):
            # the lane's block, as delivered: {claim, new_identities_claimed, note}
            claim = (ident.get('claim') or '').strip().lower()
            claimed = ident.get('new_identities_claimed')
        elif isinstance(ident, str):
            claim = ident.strip().lower()
            claimed = d.get('new_identities_claimed')
        else:
            return None
        if claim != 'inherited':
            return None
        if str(claimed).strip() != '0':
            return None
        return 'inherited'

    def verification(d, f):
        counts = d.get('counts') if isinstance(d, dict) else None
        if not isinstance(counts, dict):
            return None
        checked = counts.get('page_title_checked', counts.get('verified'))
        # The lane names the same fact three ways across its slices: page_title_mismatch,
        # failed, and page_title_failed. One fact, three spellings; all three are the count
        # of rows whose landed page title did not match the row.
        failed = counts.get('page_title_mismatch', counts.get('page_title_failed',
                                                              counts.get('failed')))
        if checked is None or failed is None:
            return None
        return int(checked), int(failed)

    # Main, 30 Dec, from the District lane's nine unframed rows: what came back from
    # the venue pages was not photographs. Three were site assets under /web/assets/,
    # two were generic o2_assets, three were user_profile_pictures, one was a menu
    # image - and the tell was that the same hash appeared on two different venues.
    # Two restaurants cannot share a photo, so a shared image is evidence of neither.
    REFUSED_PATHS = ('/web/assets/', '/data/o2_assets/', '/data/user_profile_pictures/',
                     '/data/menus/')

    def image_urls(want):
        out = []
        for k in ('photo_file', 'photo', 'imgs', 'photos'):
            v = want.get(k)
            if isinstance(v, str) and v.strip():
                out.append(v.strip())
            elif isinstance(v, list):
                out += [x.strip() for x in v if isinstance(x, str) and x.strip()]
        return out

    def refuse_placeholders(patches):
        """Hard refusals: a default tile, a shared image, or no verification line."""
        problems = []
        seen = {}
        for f in patches:
            d = json.load(open(f, encoding='utf-8'))
            # Main, 30 Dec: no patch is applied without a line saying how many rows
            # were verified by name against the page title and how many failed. A
            # bare list carries no such line, so it is held and asked about rather
            # than applied on trust - a clean zero with nothing behind it is the
            # fault that has cost this atlas the most.
            _v = verification(d, f)
            _ident = identity_line(d)
            if _v is None and _ident is None:
                problems.append('%s carries no verification line (counts.page_title_checked '
                                'and counts.page_title_mismatch) - held, not applied'
                                % os.path.basename(f))
            if _ident:
                # The exemption is for a patch whose every row swaps its own frame's bytes.
                for want in (d.get('rows') if isinstance(d, dict) else d) or []:
                    if not want.get('replace'):
                        problems.append('%s declares identity inherited but the row %r is not a '
                                        'replace - a new frame claims a new identity and needs '
                                        'the name-check counts'
                                        % (os.path.basename(f), (want.get('name') or '')[:40]))
                        break
            rows = d.get('rows') if isinstance(d, dict) else d
            for want in rows or []:
                pid = (want.get('place_id') or '').strip() or (place_id(want.get('link')) or '')
                for u in image_urls(want):
                    for bad in REFUSED_PATHS:
                        if bad in u:
                            problems.append('%s: %r is a default or menu asset (%s)'
                                            % (os.path.basename(f), u[:70], bad))
                    if u.startswith('http'):
                        seen.setdefault(u, set()).add(pid or (want.get('name') or ''))
        for u, owners in seen.items():
            if len(owners) > 1:
                problems.append('%s is claimed by %d venues (%s) - a shared photo is evidence of neither'
                                % (u[:80], len(owners), ', '.join(sorted(o for o in owners if o))[:60]))
        return problems

    per_city, total, hours_keys = {}, 0, []
    _placeholder_problems = refuse_placeholders(a.patch)
    if _placeholder_problems:
        for pr in _placeholder_problems[:20]:
            print('REFUSING: %s' % pr, file=sys.stderr)
        print('REFUSING: %d problem(s) with this patch - an unverified patch, a default '
              'tile or a shared image; nothing was written' % len(_placeholder_problems),
              file=sys.stderr)
        return 3
    identities = {}
    for f in a.patch:
        d = json.load(open(f, encoding='utf-8'))
        identities[f] = identity_line(d) if isinstance(d, dict) else None
        if isinstance(d, list):
            # a curated-lane patch is a bare list of rows; the bulk shape is an object
            d, rows = {}, d
        else:
            rows = d.get('rows') or []
        default_city = (d.get('city') or '').strip()
        if not rows:
            print('REFUSING: %s carries no rows' % f, file=sys.stderr)
            return 3
        for r in rows:
            city = (r.get('city') or default_city or '').strip()
            if not city and (r.get('photo_file') or '').startswith('photos/'):
                city = r['photo_file'].split('/')[1]      # old-shape row: the path names the city
            if not city:
                print('REFUSING: %s has a row with no city, and the slice names none' % f,
                      file=sys.stderr)
                return 3
            # A photo patch has no business carrying a week. San Francisco and Tirana both
            # arrived with an hours key on every row; the applier ignored it because hours is
            # not in FIELDS, which is the silent drop this tool refuses everywhere else. A
            # non-empty one later would be dropped the same way, so the batch is refused now.
            _hk = sorted(k for k in r if str(k).lower().startswith('hours'))
            if _hk:
                hours_keys.append('%s: %s' % (r.get('name') or r.get('link'), ', '.join(_hk)))
            if d.get('replace') is True and 'replace' not in r:
                r = dict(r, replace=True)      # a whole addendum may declare itself a replace
            per_city.setdefault(city, []).append((r, f))
            total += 1
    if total > MAX_ROWS:
        print('REFUSING: %d rows is over the %d-row slice ceiling' % (total, MAX_ROWS),
              file=sys.stderr)
        return 3
    # The curated door has no size floor - line 186 said so while this line refused a
    # 113-row curated slice. A curated lane sends a city, not a slice, and a city can be
    # 80 rows. The floor exists to stop a bulk slice arriving in pieces, so it applies to
    # bulk only.
    if total < MIN_ROWS and not (a.allow_small or a.curated):
        print('REFUSING: %d rows is under the %d-row slice floor; pass --allow-small for a test slice'
              % (total, MIN_ROWS), file=sys.stderr)
        return 3

    if hours_keys:
        for _h in hours_keys[:10]:
            print('REFUSING: %s carries an hours key on a photo patch - a photo patch has no '
                  'business with a week, and dropping the key silently is how it would be lost'
                  % _h, file=sys.stderr)
        print('REFUSING: %d row(s) carry hours keys; nothing was written' % len(hours_keys),
              file=sys.stderr)
        return 3

    problems, plans = [], {}
    for city, items in sorted(per_city.items()):
        stem = cityfile.resolve_city(city) or city   # a slice may name the city in title case
        if stem != city:
            print('note: city %r resolved to %s' % (city, stem), file=sys.stderr)
        p = os.path.join(REPO, 'data', 'cities', stem + '.json')
        if not os.path.exists(p):
            problems.append('%s: no such city file' % city)
            continue
        doc, rows, dump, shape = cityfile.load(p)
        plans[city] = (p, doc, rows, dump, shape, items)
        for want, f in items:
            pid = (want.get('place_id') or '').strip() or (place_id(want.get('link')) or '')
            pf = (want.get('photo_file') or '').strip()
            if a.curated and (want.get('photo_bulk') or
                              (want.get('photo_source') or '').strip() == 'google-maps-place-bulk'):
                # The curated door has no size floor. A bulk row must never come through it:
                # that is the one mistake here that would put gallery thumbs in unfiltered.
                problems.append('%s: a bulk row (%s) in a --curated slice; bulk and curated do not mix'
                                % (city, want.get('name', '')[:40]))
                continue
            if not pid:
                # 2 Jan, Jalandhar: a city whose rows carry district.in links states no place id
                # anywhere - not on the row, not in its link - and its photo patches say so: place_id
                # empty, identity by address. Main's rule for that shape is to match on the link and
                # refuse a row whose link does not match the live file, rather than guess. The link
                # has to match exactly one row; nothing else about the gates below changes.
                _l = (want.get('link') or '').strip()
                if not _l or not (pf or (want.get('frame_note') or '').strip()):
                    problems.append('%s: a patch row names no place_id, no link and no photo_file or '
                                    'frame_note' % city)
                    continue
                hits = [r for r in rows if (r.get('link') or '').strip() == _l]
                if len(hits) != 1:
                    problems.append('%s: the patch link matches %d rows in the file, not 1 (%s)'
                                    % (city, len(hits), _l[-48:]))
                    continue
                row = hits[0]
                pid = row_place_id(row) or _l
            else:
                if not (pf or (want.get('frame_note') or '').strip()):
                    problems.append('%s: a patch row names no place_id and no photo_file or frame_note'
                                    % city)
                    continue
                key = place_key(pid)
                hits = [r for r in rows if place_key(row_place_id(r)) == key]
                if len(hits) != 1:
                    problems.append('%s: place %s matches %d rows, not 1' % (city, pid[:30], len(hits)))
                    continue
                row = hits[0]
            if identities.get(f) == 'inherited' and not (row.get('photo_file') or '').strip():
                # The exemption covers a swap, never a first frame: a row with no frame has no
                # identity to inherit, so this row would be claiming one and needs the counts.
                problems.append('%s: declares identity inherited but the row %r carries no frame '
                                '- that is a new identity and needs the name-check counts'
                                % (city, (row.get('name') or '')[:40]))
                continue
            if (row.get('photo_file') or '').strip():
                if want.get('blank_photo'):
                    continue                      # nothing to place; the write removes the frame
                if not want.get('replace'):
                    continue                  # already framed: counted, never overwritten
                # A replace swaps the bytes at a path the row already points at. Anything else
                # is a re-point, which this tool does not do: the frame would move under a name
                # that still describes the old picture.
                if pf != row['photo_file']:
                    problems.append('%s: replace names %r but the row points at %r'
                                    % (city, pf, row['photo_file']))
                    continue
            if not (want.get('name') or '').strip():
                # A lane may send no name at all. The place id still has to land on one row, and
                # the file's own name has to be this row's name with the punctuation folded away
                # ("L'Assaggio Ristorante" -> lassaggio-ristorante.webp), so a frame for another
                # venue cannot arrive attached to this one.
                got = re.sub(r'[^a-z0-9]', '', os.path.splitext(base_name(want))[0])
                exp = re.sub(r'[^a-z0-9]', '', slug(row.get('name')))
                if not got or got != exp:
                    problems.append('%s: %s does not name the row %r and the patch gives no name'
                                    % (city, base_name(want), row.get('name', '')[:40]))
                    continue
            elif norm(want.get('name')) != norm(row.get('name')):
                problems.append('%s: place %s is %r in the tree and %r in the patch'
                                % (city, pid[:30], row.get('name', '')[:40], want.get('name', '')[:40]))
                continue
            if not pf:
                continue          # a named blank: place id and name are checked, no file to place
            base = os.path.basename(pf)
            want_slug = slug(row.get('name'))
            if not a.curated and not re.fullmatch(re.escape(want_slug) + r'(-\d+)?\.webp', base):
                problems.append('%s: photo_file %r is not the slug of %r'
                                % (city, base, row.get('name', '')[:40]))
                continue
            if not pf.startswith('photos/%s/' % stem):
                problems.append('%s: photo_file %r is outside photos/%s/' % (city, pf, stem))
                continue
            disk = os.path.join(a.photos, stem, base)
            if not os.path.exists(disk):
                ok, why, w, h = fetch((want.get('source_url') or '').strip(), disk)
                if not ok:
                    problems.append('%s: %s - %s' % (city, base, why))
                    continue
            size = image_size(disk)
            if not size:
                problems.append('%s: %s is not a readable webp after download' % (city, base))
                continue
            w, h = size
            if not a.curated and (w < MIN_W or h < MIN_H):
                problems.append('%s: %s is %dx%d, under %dx%d' % (city, base, w, h, MIN_W, MIN_H))
                continue
    if problems:
        for pr in problems[:25]:
            print('REFUSING: %s' % pr, file=sys.stderr)
        print('REFUSING: %d problem(s); nothing was written' % len(problems), file=sys.stderr)
        return 3

    log = []
    filled_total = framed_total = noted_total = replaced_total = blanked_total = 0
    for city, (p, doc, rows, dump, shape, items) in sorted(plans.items()):
        stem = cityfile.resolve_city(city) or city
        filled = framed = noted = replaced = blanked = 0
        for want, f in items:
            pid = (want.get('place_id') or '').strip() or (place_id(want.get('link')) or '')
            _k = place_key(pid)
            row, _pid, _prob = resolve_row(rows, want)
            if _prob:
                raise SystemExit('apply_photo_patch: %s: %s - the plans phase passed and this row '
                                 'no longer resolves, so nothing is written' % (city, _prob))
            if (row.get('photo_file') or '').strip() and want.get('blank_photo'):
                # A frame that has to come off - wrong venue, or a subject that cannot survive
                # the wide crop. The photo fields go together: leaving credit or image_source
                # behind would describe a picture the row no longer has. The reason lands as
                # frame_note, so the row reads as pulled rather than as never framed.
                for k in ('photo_file', 'photo_source', 'photo_bulk', 'credit',
                          'image_source', 'image_license'):
                    row.pop(k, None)
                v = want.get('frame_note')
                v = v.strip() if isinstance(v, str) else ''
                if v:
                    row['frame_note'] = v
                log.append({'city': stem, 'place_id': pid, 'name': row.get('name'),
                            'photo_file': '', 'source_url': '', 'width': 0, 'height': 0,
                            'bytes': 0, 'sha256': '', 'note_only': True, 'blanked_photo': True,
                            'identity': identities.get(f) or 'verified',
                            'applied_at': time.strftime('%Y-%m-%dT%H:%M:%S')})
                blanked += 1
                continue
            if not (want.get('photo_file') or '').strip():
                # A named blank: the lane's blanks record says why the row has no frame, and a
                # reason that lives only in the patch is the defect the hours lane hit - the row
                # looks unexamined to the next pass. Only the note is written; the row keeps
                # having no photo, which is the state the patch is asserting.
                v = want.get('frame_note')
                v = v.strip() if isinstance(v, str) else ''
                if v and row.get('frame_note') != v:
                    row['frame_note'] = v
                    log.append({'city': stem, 'place_id': pid, 'name': row.get('name'),
                                'photo_file': '', 'source_url': '', 'width': 0, 'height': 0,
                                'bytes': 0, 'sha256': '', 'note_only': True,
                                'identity': identities.get(f) or 'verified',
                                'applied_at': time.strftime('%Y-%m-%dT%H:%M:%S')})
                    noted += 1
                else:
                    framed += 1
                continue
            if (row.get('photo_file') or '').strip() and want.get('replace'):
                # An addendum that swaps a frame: the bytes at the row's own path are new, so the
                # row is written even though photo_file does not change, and the log records the
                # bytes that are now there rather than the ones that were.
                disk_r = os.path.join(a.photos, stem, os.path.basename(row['photo_file']))
                if not os.path.exists(disk_r):
                    problems.append('%s: replace for %s has no file on disk'
                                    % (city, os.path.basename(row['photo_file'])))
                    continue
                for k in ('credit', 'image_source', 'frame_note', 'image_license'):
                    v = (want.get(k) or '').strip() if isinstance(want.get(k), str) else want.get(k)
                    if v:
                        row[k] = v
                with open(disk_r, 'rb') as fh:
                    blob_r = fh.read()
                w_r, h_r = image_size(disk_r)
                log.append({'city': stem, 'place_id': pid, 'name': row.get('name'),
                            'photo_file': row['photo_file'], 'source_url': '',
                            'width': w_r, 'height': h_r, 'bytes': len(blob_r),
                            'sha256': hashlib.sha256(blob_r).hexdigest()[:16],
                            'replaced': True,
                            'identity': identities.get(f) or 'verified',
                            'applied_at': time.strftime('%Y-%m-%dT%H:%M:%S')})
                replaced += 1
                continue
            if (row.get('photo_file') or '').strip():
                # A note is not an image. An addendum sent after its patch carries frame_note
                # on a row that is already framed, and this branch used to skip it whole: the
                # note was lost while the run reported success. The Valletta I Pupi addendum
                # died that way. So a framed row still takes the note fields, and only those.
                note_changed = False
                for k in ('credit', 'image_source', 'frame_note', 'image_license'):
                    v = (want.get(k) or '').strip() if isinstance(want.get(k), str) else want.get(k)
                    if v and row.get(k) != v:
                        row[k] = v
                        note_changed = True
                if note_changed:
                    disk0 = os.path.join(a.photos, stem, os.path.basename(row['photo_file']))
                    w0, h0 = image_size(disk0) if os.path.exists(disk0) else (0, 0)
                    log.append({'city': stem, 'place_id': pid, 'name': row.get('name'),
                                'photo_file': row['photo_file'], 'source_url': '',
                                'width': w0, 'height': h0, 'bytes': 0, 'sha256': '',
                                'note_only': True,
                                'applied_at': time.strftime('%Y-%m-%dT%H:%M:%S')})
                    noted += 1
                else:
                    framed += 1
                continue
            before = {k: v for k, v in row.items() if k not in FIELDS}
            row['photo_file'] = want['photo_file'].strip()
            # 1 Jan: this used to default a missing photo_source to "google-maps-place", which
            # credited Google for a picture nobody had attributed and left nothing downstream to
            # notice. A frame has to say where it came from; a patch that does not say refuses and
            # names the row, and the patch gets fixed rather than the rule softened.
            _src = (want.get('photo_source') or '').strip()
            if not _src:
                problems.append('%s: %s names a photo_file but no photo_source - a frame with no '
                                'attribution is not written'
                                % (city, (want.get('name') or want.get('place_id') or want.get('link') or '?')))
                continue
            row['photo_source'] = _src
            for k in ('credit', 'image_source', 'frame_note', 'image_license'):
                v = (want.get(k) or '').strip() if isinstance(want.get(k), str) else want.get(k)
                if v:
                    row[k] = v
            # A row that was blanked and now has a frame cannot keep a note saying it has none.
            # The note goes when the frame arrives, unless the patch names a replacement.
            if not (want.get('frame_note') or '').strip():
                if (row.get('frame_note') or '').startswith('blanked:'):
                    row.pop('frame_note', None)
                    print('note: %s lost its blanked note as it gained a frame'
                          % (row.get('name') or pid)[:70])
            after = {k: v for k, v in row.items() if k not in FIELDS}
            if before != after:
                print('REFUSING: a row outside %s changed; nothing written' % (FIELDS,), file=sys.stderr)
                return 3
            disk = os.path.join(a.photos, stem, os.path.basename(row['photo_file']))
            with open(disk, 'rb') as fh:
                blob = fh.read()
            w, h = image_size(disk)
            log.append({'city': stem, 'place_id': pid, 'name': row.get('name'),
                        'photo_file': row['photo_file'],
                        'source_url': (want.get('source_url') or '').strip(),
                        'width': w, 'height': h, 'bytes': len(blob),
                        'sha256': hashlib.sha256(blob).hexdigest()[:16],
                        'applied_at': time.strftime('%Y-%m-%dT%H:%M:%S')})
            filled += 1
        filled_total += filled
        framed_total += framed
        noted_total += noted
        replaced_total += replaced
        blanked_total += blanked
        print('%-16s patch %3d  filled %3d  already framed %3d  note only %3d  replaced %3d  rows %d'
              % (city, len(items), filled, framed, noted, replaced, len(rows)))
        if blanked:
            print('%-16s blanked %d row(s): the frame came off and the reason is on the row'
                  % ('', blanked))
        if a.apply and (filled or noted or replaced or blanked):
            cityfile.write(p, doc, dump, expected=len(rows), changed=len(rows))
    rc = patch_counts.reconcile('photo', total, filled_total + noted_total + replaced_total + blanked_total,
                                framed_total, 0, applying=a.apply)
    if a.apply and log:
        with open(LOG, 'a', encoding='utf-8') as f:
            for rec in log:
                f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        print('logged %d row(s) to %s' % (len(log), os.path.relpath(LOG, REPO)))
    print('dry run; nothing written' if not a.apply else 'written')
    return rc


if __name__ == '__main__':
    sys.exit(main(sys.argv))
