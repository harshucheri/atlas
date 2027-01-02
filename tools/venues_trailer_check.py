#!/usr/bin/env python3
"""Check a commit's `venues:` trailer against what the commit actually changed.

The tree is the record of what was done; the message is the record of why. A message
that claims work its diff does not contain makes every later pass read the tree wrong
in a way that leaves no trace - on 30 December one did exactly that, claiming a venue's
199 rows were retired and rebuilt when its diff never touched the row, and a wrong
price stayed live for twelve hours because everyone believed it was fixed.

So every commit names the venues it touches, one per line:

    venues: delhi/272 Tamra
    venues: delhi/273 Shang Palace

A name may contain a comma, so entries are separated by ';' and not by ','. A city created
whole names every row at once with `venues: sangli/* created`.

and this check holds the list to the diff, three ways:

  1. every venue in the trailer must have a row that differs between the parent and
     the commit, or be present in one and absent from the other;
  2. every row that changed in the commit's city files must be named in the trailer;
  3. a venue named in the message that is a row in the city files the commit touches,
     and that the trailer does not name, is a failure.

Check 3 is the one that catches the 30 December case, and it stays cheap by looking
only at the row names of the files the commit touched rather than at every name in the
tree.

Usage:
  python3 tools/venues_trailer_check.py                 # the last 20 commits
  python3 tools/venues_trailer_check.py --range A..B
  python3 tools/venues_trailer_check.py --since <rev>   # from <rev> to HEAD
Exit 1 when any commit fails. A commit with no trailer is reported and skipped, so
history written before this convention does not fail every push; the moment a commit
carries a trailer it is held to it.
"""
import argparse
import json
import os
import re
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = ('index.json', 'search.json', 'suggest.json', 'geo.json',
        'url-only.json', 'url-only-sources.json')
TRAILER = re.compile(r'^[ \t]*venues:[ \t]*(\S.*?)[ \t]*$', re.I | re.M)


def sh(*args):
    return subprocess.check_output(['git', '-C', REPO] + list(args),
                                    stderr=subprocess.DEVNULL).decode('utf-8', 'replace')


def _at(rows, num):
    """The row a trailer entry's number points at, 1-based, or None when it points at nothing."""
    if num is None or not str(num).strip().isdigit():
        return None
    i = int(str(num).strip()) - 1
    rows = rows or []
    if 0 <= i < len(rows) and isinstance(rows[i], dict):
        return rows[i]
    return None


def _key(row):
    """A row's stable identity: its place id where it states one, else its name.

    A rename keeps the place id and changes the name, which is the only way a rename can be seen at
    all: matched by name, the row before and the row after are two different rows that each look
    untouched.
    """
    if not isinstance(row, dict):
        return None
    pid = (row.get('resolved_place_id') or '').strip()
    if not pid:
        m = re.search(r'place_id[=:]([A-Za-z0-9_-]{10,})', row.get('link') or '')
        pid = m.group(1) if m else ''
    return pid or ('name:' + (row.get('name') or ''))


def rows_at(rev, path):
    try:
        doc = json.loads(sh('show', '%s:%s' % (rev, path)))
    except Exception:
        return None
    rows = doc.get('rows') if isinstance(doc, dict) else doc
    return rows if isinstance(rows, list) else None


def _unnamed_mentions(low, names, named_set, city):
    """Rows a message names without the trailer naming them.

    A name counts only where it stands in the message on its own. 1 Jan (glasgow part 13): "Bella Vita"
    contains "La Vita", so a message naming the first failed a commit that never touched the second -
    the same shape trailer_fill already handles when it fills the trailer. Every occurrence of a short
    name that sits entirely inside an occurrence of a longer row name's own name is not a mention of the
    short one, and a message that mentions it anywhere else still fails.
    """
    names = [n for n in names if n]
    spans = []
    for other in names:
        o = other.lower()
        at = low.find(o)
        while at != -1:
            spans.append((at, at + len(o), other))
            at = low.find(o, at + 1)
    out = []
    for k in names:
        if (city, k) in named_set or len(k) < 6:
            continue
        kl = k.lower()
        at = low.find(kl)
        while at != -1:
            end = at + len(kl)
            if not any(s0 <= at and end <= e0 and other != k for (s0, e0, other) in spans):
                out.append(k)
                break
            at = low.find(kl, at + 1)
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--range', default=None)
    ap.add_argument('--since', default=None)
    ap.add_argument('--count', type=int, default=20)
    a = ap.parse_args(argv[1:])
    if a.range:
        revs = [c for c in sh('rev-list', a.range).split() if c]
    elif a.since:
        revs = [c for c in sh('rev-list', '%s..HEAD' % a.since).split() if c]
    else:
        revs = [c for c in sh('rev-list', '-n', str(a.count), 'HEAD').split() if c]
    revs.reverse()
    failures, no_trailer, checked = [], 0, 0
    for c in revs:
        msg = sh('log', '-1', '--format=%s%n%n%b', c)
        named = []
        created = []
        for line in TRAILER.findall(msg):
            # 1 Jan: a row name can contain a semicolon - larnaca has 'PSINESAI;' - and the entries
            # are semicolon-separated, so splitting there cut the name in half and the trailer could
            # never name that row. The whole line is tried first as one entry: it is only taken when
            # the remainder matches a row that actually changed, so an ordinary multi-entry line is
            # still read as the entries it is.
            _parts = re.split(r';', line)
            _whole = line.strip()
            _m = re.match(r'^([\w-]+)/(\S+)\s+(.+)$', _whole)
            if _m and len(_parts) > 1:
                _c, _r, _v = _m.group(1), _m.group(2), _m.group(3).strip()
                # The retired/kept marker sits after the name, so it is stripped before the test:
                # "PSINESAI; retired" is the semicolon name with its marker, not a name of its own.
                _v = re.sub(r'\s+(retired|kept)$', '', _v, flags=re.I).strip()
                try:
                    _rows = rows_at(c, 'data/cities/%s.json' % _c) or []
                    _pro = rows_at(c + '^', 'data/cities/%s.json' % _c) or []
                except Exception:
                    _rows, _pro = [], []
                _oi = {(r.get('name') or ''): r for r in _pro}
                _ni = {(r.get('name') or ''): r for r in _rows}
                _changed = {k for k in set(_oi) | set(_ni) if _oi.get(k) != _ni.get(k)}
                if _v in _changed:
                    _parts = [_whole]
            for part in _parts:
                part = part.strip()
                if not part or part.lower() in ('none', 'no venue', '-'):
                    continue
                # A created city names every row in the file at once: `sangli/* created`.
                # It is allowed only when the file did not exist at the parent commit, so an
                # edit cannot hide behind a wildcard.
                if re.match(r'^([\w-]+)/\*\s+created$', part):
                    city = re.match(r'^([\w-]+)/\*', part).group(1)
                    created.append(city)
                    continue
                m = re.match(r'^([\w-]+)/(\S+)\s+(.+)$', part)
                if not m:
                    failures.append('%s: trailer entry %r is not "city/row Name"' % (c, part))
                    continue
                venue = m.group(3).strip()
                # A retirement names the row that is gone: `venues: amman/Sun Tours retired`.
                # The word is a marker, not part of the name, and the row must be absent from
                # the commit's file while present in the parent's.
                retired = bool(re.search(r'\s+retired$', venue, re.I))
                if retired:
                    venue = re.sub(r'\s+retired$', '', venue, flags=re.I).strip()
                # `venues: amman/24 Alwakeel Travel kept` names a row the commit looked at and
                # deliberately did not change - a close-out report mentions those, and check 3
                # would otherwise fail every commit that says why a row stays.
                kept = bool(re.search(r'\s+kept$', venue, re.I))
                if kept:
                    venue = re.sub(r'\s+kept$', '', venue, flags=re.I).strip()
                named.append((m.group(1), m.group(2), venue, retired, kept))
        if not named and not created:
            if TRAILER.search(msg) and re.search(r'venues:\s*(none|-)', msg, re.I):
                named = []
            else:
                no_trailer += 1
                continue
        checked += 1
        files = [f for f in sh('show', '--name-only', '--format=', c).split('\n')
                 if f.startswith('data/cities/') and f.endswith('.json') and '/idx/' not in f]
        old_rows, new_rows = {}, {}
        for f in files:
            old_rows[f] = rows_at(c + '^', f)
            new_rows[f] = rows_at(c, f)
        # 1. each named venue must differ
        for city, _row, venue, retired, kept in named:
            # 1 Jan: an entry whose venue name is empty - `venues: lyon/235 ` - used to be skipped
            # here, so a trailer line that named nothing counted as naming something. A name that
            # strips to nothing is the empty-needle shape and it fails instead of passing.
            if not venue.strip():
                failures.append('%s: trailer entry %r names no venue' % (c, '%s/%s' % (city, _row)))
                continue
            path = 'data/cities/%s.json' % city
            if path not in old_rows:
                failures.append('%s: trailer names %s/%s but the commit does not touch %s'
                                % (c, city, venue, path))
                continue
            o = [r for r in (old_rows[path] or []) if isinstance(r, dict) and (r.get('name') or '') == venue]
            n = [r for r in (new_rows[path] or []) if isinstance(r, dict) and (r.get('name') or '') == venue]
            # 2 Jan: a trailer entry can name nothing. "venues: chandigarh/134 The Coffee Bean & Tea Leaf
            # area corrected" was read with the whole tail as the venue, matched no row on either side,
            # and was reported as "its row is unchanged" - a true statement about a row that does not
            # exist, which sent the reader looking for a diff bug that was not there. An entry that
            # matches no row by name and no row by number is its own failure, and it is reported as one.
            if not o and not n and _at(old_rows.get(path), _row) is None \
                    and _at(new_rows.get(path), _row) is None:
                failures.append('%s: trailer names %s/%s but no row by that name in %s'
                                % (c, city, venue, city))
                continue
            if kept:
                continue
            if retired:
                if n:
                    failures.append('%s: trailer says %s in %s is retired but the row is still there'
                                    % (c, venue, city))
                continue
            if len(o) == len(n) and all(x == y for x, y in zip(o, n)):
                # The name-keyed comparison above cannot see a rename: the old name is a row that
                # vanished and the new name is a row that appeared, and both read as unchanged
                # against their own names. The entry's row number can, so where it points at a row
                # on both sides that row decides, and a rename passes here only because it differs.
                onum = _at(old_rows.get(path), _row)
                nnum = _at(new_rows.get(path), _row)
                if onum is not None and nnum is not None and onum != nnum:
                    continue
                failures.append('%s: trailer names %s in %s but its row is unchanged'
                                % (c, venue, city))
        for city in created:
            path = 'data/cities/%s.json' % city
            if old_rows.get(path) is not None:
                failures.append('%s: trailer says %s/* created but the file existed at the parent' % (c, city))
                continue
            for r in (new_rows.get(path) or []):
                if isinstance(r, dict):
                    named.append((city, '', r.get('name') or '', False, False))
        # 2. every changed row must be named
        named_set = {(city, venue) for city, _r, venue, _x, _y in named}
        for f in files:
            o, n = old_rows.get(f), new_rows.get(f)
            if o is None or n is None:
                continue
            city = os.path.basename(f)[:-5]
            on = [r for r in o if isinstance(r, dict)]
            nn = [r for r in n if isinstance(r, dict)]
            changed = set()
            oi = {(r.get('name') or ''): r for r in on}
            ni = {(r.get('name') or ''): r for r in nn}
            for k in set(oi) | set(ni):
                if oi.get(k) != ni.get(k):
                    changed.add(k)
            # 2 Jan: a rename is the shape that put a week on the wrong row today. Every name-keyed
            # comparison below calls it two untouched rows - the old name is gone and the new name
            # arrived, and each is only ever compared with itself - so the diff shows nothing at all.
            # A row keeps its place id when its name changes, so matching on that sees the rename.
            # Position is NOT the key: a merge that drops a row shifts every later row, and a
            # position-by-position read calls the whole file renamed. This runs before the name-keyed
            # loop so that the old side of a named rename is not then reported as an unnamed change.
            old_by_key, new_by_key = {}, {}
            for r in on:
                old_by_key.setdefault(_key(r), r)
            for r in nn:
                new_by_key.setdefault(_key(r), r)
            named_keys = set()
            for _c, _num, _v, _x, _y in named:
                hit = _at(n, _num)
                if hit is not None:
                    named_keys.add(_key(hit))
            renamed_old_named = set()
            for k in set(old_by_key) & set(new_by_key):
                a, b = old_by_key[k], new_by_key[k]
                an, bn = (a.get('name') or ''), (b.get('name') or '')
                if an == bn:
                    continue
                if (city, an) in named_set or (city, bn) in named_set or k in named_keys:
                    renamed_old_named.add(an)
                    continue
                failures.append('%s: a row in %s was renamed (%s -> %s) but the trailer does not name it'
                                % (c, city, an or '(unnamed row)', bn or '(unnamed row)'))
            for k in changed:
                if (city, k) not in named_set and k not in renamed_old_named:
                    failures.append('%s: %s in %s changed but the trailer does not name it'
                                    % (c, k or '(unnamed row)', city))
            # 3. a venue the message names, present in these files, absent from the trailer.
            # The trailer lines are removed before the scan: they contain every name the
            # commit touches, so a name that is a substring of another name in the trailer
            # (a row called "Amman Citadel" inside "Dar Ne'meh, Amman Citadel") would fail
            # every commit that names the longer one.
            body = TRAILER.sub('', msg)
            low = re.sub(r'\s+', ' ', body.lower())
            for k in _unnamed_mentions(low, set(oi) | set(ni), named_set, city):
                failures.append('%s: the message names %r in %s but the trailer does not'
                                % (c, k, city))
    if failures:
        print('venues trailer: %d problem(s) across %d commit(s) with a trailer' % (len(failures), checked))
        for f in failures[:40]:
            print('  ' + f)
        if no_trailer:
            print('  (%d commit(s) without a trailer were skipped)' % no_trailer)
        return 1
    print('venues trailer: %d commit(s) with a trailer, every one matches its diff'
          % checked + (' (%d without a trailer skipped)' % no_trailer if no_trailer else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
