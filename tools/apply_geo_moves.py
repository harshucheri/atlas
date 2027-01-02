#!/usr/bin/env python3
"""Apply a geography move-or-delete patch: rows leave one city file and, where the
venue is not already there, arrive in another.

The first operation in this repo that deletes a row, so it refuses more than it accepts:
a row whose name is not what the patch says, a delete whose target city does not hold the
venue under the same name, a move into a city that already has it, a city whose row count
has changed since the patch was cut. Nothing is written unless every check passes, and the
deletes are applied in one pass from the highest index down so no delete invalidates an
index the pass has not reached yet.

Usage:
  tools/apply_geo_moves.py patch.json [patch.json ...] [--retired FILE] [--apply]

More than one patch is one pass: the moves and deletes are merged, every patch must name the same
sha, and the retired file must name every deleted row across all of them. A cluster cut as fourteen
files is one operation on the data, so it is checked and written as one.

Exit 2 on a bad argument, 3 when the patch is refused, 0 otherwise.
"""
import argparse
import hashlib
import json
import re
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# A hold is a row that leaves its city file with no destination, because the venue's own page is in
# a city the tree has no file for. It is still a delete, so it needs a record: this is the file the
# venue waits in until that city gets a pass of its own.
HOME_LIST = os.path.join('docs', 'notes', 'needs-a-home.md')
HOME_HEADER = ('# Venues with no home city file\n\n'
               'A row whose own place page is in a city the tree has no file for leaves its city file rather\n'
               'than sitting in the wrong one. Each entry records the venue, the address the page gave, the\n'
               'hours that were read and why it left, so it can be filed properly when that city gets a pass.\n')


def hold_problems(h, rows, home_text):
    """Everything wrong with one hold, as a list of sentences. Empty means the hold may be written.

    Pure so it can be tested without a repo: the caller passes the source city's rows and the
    current text of the home list.
    """
    out = []
    row = h.get('row')
    if not isinstance(row, int) or not (0 <= row < len(rows)):
        return ['%s row %s is out of range' % (h.get('from_city'), row)]
    if rows[row].get('name') != h.get('name'):
        out.append('%s row %d holds %r, not %r'
                   % (h.get('from_city'), row, rows[row].get('name'), h.get('name')))
    for key in ('address', 'hours', 'reason'):
        if not (h.get(key) or '').strip():
            out.append('hold of %r carries no %s - a row that leaves needs the record that says '
                       'where it belongs' % (h.get('name'), key))
    if ('## %s\n' % h.get('name')) in (home_text or ''):
        out.append('hold of %r is already on the home list' % h.get('name'))
    return out


def home_entry(h, date):
    """One venue's entry for the home list, as markdown."""
    lines = ['## %s' % h['name'], '',
             '- city it left: %s row %d, removed %s' % (h['from_city'], h['row'] + 1, date),
             '- address: %s' % h['address'].strip(),
             '- hours: %s' % h['hours'].strip(),
             '- reason: %s' % h['reason'].strip()]
    if (h.get('link') or '').strip():
        lines.append('- link: %s' % h['link'].strip())
    return '\n'.join(lines) + '\n'


SEPARATORS = re.compile(r'[|,\-\u2013\u2014]+')


def same_venue(a, b):
    """True when two rows are the same venue by address area, rating and review count."""
    if not isinstance(a, dict) or not isinstance(b, dict):
        return False
    for k in ('area', 'rating', 'review_count'):
        va, vb = a.get(k), b.get(k)
        if va in (None, '', 0) or vb in (None, '', 0) or va != vb:
            return False
    return True


def norm_name(n):
    """Fold a venue name for comparison: case, then pipe, dash, comma and spacing.

    Two rows can be the same venue and spell it differently - 'Bumble Tumble | Sector 83' against
    'Bumble Tumble, Sector 83', 'Tingaland - A Planet of Adventure' against 'Tingaland A planet of
    adventure'. Main's rule of 30 Dec: case folded and those four characters treated as separators,
    with the rule that matched recorded on the delete. A name that differs by a word is still a
    question and still refuses.
    """
    n = (n or '').lower()
    n = SEPARATORS.sub(' ', n)
    return ' '.join(n.split())


def rows_at(sha, city):
    """The city's rows as they were at the patch's cut.

    A patch may name either a commit or the blob sha of the city file itself, and the two
    need different reads. A blob sha is compared against the file's own bytes on disk: when
    they match, the file in front of us IS the file the patch was cut from, which is a
    stronger statement than a commit read. Anything else falls through to the commit read.
    """
    path = os.path.join(REPO, 'data', 'cities', city + '.json')
    kind = subprocess.check_output(['git', '-C', REPO, 'cat-file', '-t', sha]).decode().strip()
    if kind == 'blob':
        with open(path, 'rb') as fh:
            blob = b'blob %d\0' % os.path.getsize(path) + fh.read()
        got = hashlib.sha1(blob).hexdigest()
        if got != sha:
            raise RuntimeError('%s has moved since the patch was cut: sha %s, now %s'
                               % (city, sha[:9], got[:9]))
        doc = json.load(open(path, encoding='utf-8'))
        return doc['rows'] if isinstance(doc, dict) else doc
    doc = json.loads(subprocess.check_output(['git', '-C', REPO, 'show', '%s:data/cities/%s.json' % (sha, city)]))
    return doc['rows'] if isinstance(doc, dict) else doc


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('patch', nargs='+')
    ap.add_argument('--retired')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--allow', help='a JSON file of owner-decided near-name deletes: entries whose '
                                    'target row is the keeper even though the name differs by a word')
    ap.add_argument('--chain', action='store_true',
                    help='the patch was cut before an earlier file in the same chain moved these cities; '
                         'every city must then carry an explicit --expect, which replaces the sha count check')
    ap.add_argument('--expect', action='append', default=[],
                    help='city=rows the caller expects after the pass; a mismatch refuses')
    a = ap.parse_args(argv[1:])

    patches = [json.load(open(f, encoding='utf-8')) for f in a.patch]
    shas = {(p.get('sha') or '').strip() for p in patches}
    if '' in shas:
        print('REFUSING: a patch names no sha to check against', file=sys.stderr)
        return 3
    if len(shas) != 1:
        print('REFUSING: the patches were cut at different shas: %s' % sorted(shas), file=sys.stderr)
        return 3
    sha = shas.pop()
    moves = [m for p in patches for m in (p.get('moves') or [])]
    deletes = [d for p in patches for d in (p.get('deletes') or [])]
    holds = [h for p in patches for h in (p.get('holds') or [])]
    # A lane may send the index as a string. Coerce it once here rather than in every
    # comparison, so an index is an index everywhere below.
    for _m in moves + deletes + holds:
        for _k in ('row', 'target_row'):
            _v = _m.get(_k)
            if isinstance(_v, str) and _v.strip().isdigit():
                _m[_k] = int(_v.strip())
    print('%d patch file(s) at %s: %d move(s), %d delete(s), %d hold(s)'
          % (len(patches), sha[:9], len(moves), len(deletes), len(holds)))
    # the same row twice would drop one index and shift another, and the same venue twice would
    # write it into the target city two times
    seen_rows = {}
    for d in deletes + moves + holds:
        k = (d['from_city'], d['row'])
        if k in seen_rows:
            print('REFUSING: %s row %d is named twice (%r and %r)' % (k[0], k[1], seen_rows[k], d['name']), file=sys.stderr)
            return 3
        seen_rows[k] = d['name']
    seen_moves = [m['name'] for m in moves]
    if len(set(seen_moves)) != len(seen_moves):
        print('REFUSING: a venue is moved twice: %s' % sorted({n for n in seen_moves if seen_moves.count(n) > 1}), file=sys.stderr)
        return 3

    cities = sorted({m['from_city'] for m in moves} | {d['from_city'] for d in deletes} |
                    {h['from_city'] for h in holds} |
                    {m['to_city'] for m in moves} | {d['to_city'] for d in deletes})
    chained = a.chain
    want_all = {}
    for item in a.expect:
        if '=' in item:
            k, v = item.split('=', 1)
            want_all[k] = int(v)
    if chained:
        missing = [c for c in cities if c not in want_all]
        if missing:
            print('REFUSING: --chain needs an --expect for every city in the patch; missing %s' % missing, file=sys.stderr)
            return 2
    # The patch-level sha is the source city's cut; a destination has its own, carried as
    # to_sha on the move. Reading every city at the source's sha refused a correct patch on
    # the destination, which is a guard pointing at the wrong file.
    per_city_sha = {}
    for m in moves:
        if (m.get('to_sha') or '').strip():
            per_city_sha[m['to_city']] = m['to_sha'].strip()
    docs = {}
    for c in cities:
        doc, rows, dump, shape = cityfile.load(os.path.join(REPO, 'data', 'cities', c + '.json'))
        docs[c] = (doc, rows, dump, shape)
        old = rows_at(per_city_sha.get(c, sha), c)
        if chained:
            print('%s: %d rows now, cut at %s with %d - checked by --expect instead' % (c, len(rows), sha[:9], len(old)))
        elif len(old) != len(rows):
            print('REFUSING: %s had %d rows at %s and has %d now - re-cut the patch'
                  % (c, len(old), sha[:9], len(rows)), file=sys.stderr)
            return 3
        print('%s: %d rows, unchanged since %s' % (c, len(rows), sha[:9]))

    allowed = set()
    if a.allow:
        for r in json.load(open(a.allow, encoding='utf-8')).get('allowed') or []:
            allowed.add((r['from_city'], r['row'], r['name'], r['to_city'], r['target_row']))
        print('%d owner-decided near-name delete(s) allowed from %s' % (len(allowed), os.path.basename(a.allow)))

    problems = []
    # every referenced row still carries the name the patch expects
    for d in deletes:
        rows = docs[d['from_city']][1]
        if not (0 <= d['row'] < len(rows)):
            problems.append('%s row %d is out of range' % (d['from_city'], d['row']))
            continue
        if rows[d['row']].get('name') != d['name']:
            problems.append('%s row %d holds %r, not %r' % (d['from_city'], d['row'], rows[d['row']].get('name'), d['name']))
        trows = docs[d['to_city']][1]
        if d.get('target_row') is None and d.get('target_name'):
            # a patch may name the keeper without an index; the name must be unique in that city
            hits = [i for i, r in enumerate(trows) if r.get('name') == d['target_name']]
            if len(hits) == 1:
                d['target_row'] = hits[0]
                d['_match'] = 'name'
                print('  %s row %s: the keeper %r is at %s row %d, resolved by name'
                      % (d['from_city'], d['row'], d['target_name'][:44], d['to_city'], hits[0]))
            elif not hits:
                problems.append('delete of %r names a keeper %r that %s does not hold'
                                % (d['name'], d['target_name'], d['to_city']))
                continue
            else:
                problems.append('delete of %r names a keeper %r that %s holds %d times'
                                % (d['name'], d['target_name'], d['to_city'], len(hits)))
                continue
        if d.get('target_row') is None or not (0 <= d['target_row'] < len(trows)):
            problems.append('delete of %r names no valid target row' % d['name'])
        elif trows[d['target_row']].get('name') != d['name']:
            tname = trows[d['target_row']].get('name')
            if norm_name(tname) == norm_name(d['name']):
                d['_match'] = 'normalised'
            elif (d['from_city'], d['row'], d['name'], d['to_city'], d['target_row']) in allowed:
                d['_match'] = 'owner'
            elif d.get('intra_city_duplicate') and d['from_city'] == d['to_city'] and same_venue(rows[d['row']], trows[d['target_row']]):
                # Two rows for one venue, spelled differently ("SNOW CITY" and "Snow City |
                # Indore"). The names differ by a word, which is not enough on its own, so the
                # patch has to carry intra_city_duplicate and the rows themselves have to agree
                # on area, rating and review count before the weaker row may go.
                d['_match'] = 'duplicate-evidence'
            else:
                problems.append('target %s row %d holds %r, not %r - the delete would lose the venue'
                                % (d['to_city'], d['target_row'], tname, d['name']))
    home_path = os.path.join(REPO, HOME_LIST)
    home_text = ''
    if os.path.exists(home_path):
        with open(home_path, encoding='utf-8') as _fh:
            home_text = _fh.read()
    for h in holds:
        problems.extend(hold_problems(h, docs[h['from_city']][1], home_text))
    for m in moves:
        rows = docs[m['from_city']][1]
        if not (0 <= m['row'] < len(rows)):
            problems.append('%s row %d is out of range' % (m['from_city'], m['row']))
            continue
        if rows[m['row']].get('name') != m['name']:
            problems.append('%s row %d holds %r, not %r' % (m['from_city'], m['row'], rows[m['row']].get('name'), m['name']))
        trows = docs[m['to_city']][1]
        if any(r.get('name') == m['name'] for r in trows):
            problems.append('%s already holds %r - a move would duplicate it; that row is a delete'
                            % (m['to_city'], m['name']))
    # 30 Dec: a move has two files, and until now only the source was guarded. A destination
    # that has moved since the patch was cut is the same hazard as a source that has, and it
    # is worse in one way: the move lands a row in a file nobody checked. to_sha is the blob
    # sha of the destination at the cut, so the check is on the file's bytes, not on a count.
    import hashlib as _hash
    for m in moves:
        want_sha = (m.get('to_sha') or '').strip()
        if not want_sha:
            continue
        to_path = os.path.join(REPO, 'data', 'cities', m['to_city'] + '.json')
        with open(to_path, 'rb') as fh:
            blob = b'blob %d\0' % os.path.getsize(to_path) + fh.read()
        got = _hash.sha1(blob).hexdigest()
        if got != want_sha:
            problems.append('%s has moved since the patch was cut: to_sha %s, now %s'
                            % (m['to_city'], want_sha[:9], got[:9]))

    if problems:
        for pr in problems[:20]:
            print('REFUSING: %s' % pr, file=sys.stderr)
        print('REFUSING: %d problem(s); nothing was written' % len(problems), file=sys.stderr)
        return 3

    # the retired file must name the same deletes the patch makes
    if a.retired:
        ret = json.load(open(a.retired, encoding='utf-8'))
        named = {(r['city'], r['row'], r['name']) for r in ret.get('retired') or []}
        want = {(d['from_city'], d['row'], d['name']) for d in deletes}
        if named != want:
            print('REFUSING: the retired file names %d row(s) and the patch deletes %d; they must be the same rows'
                  % (len(named), len(want)), file=sys.stderr)
            print('  only in patch: %s' % sorted(want - named)[:5], file=sys.stderr)
            print('  only in retired: %s' % sorted(named - want)[:5], file=sys.stderr)
            return 3
        print('retired file names all %d deleted rows and nothing else' % len(named))

    drop_preview = {}
    for d in deletes:
        drop_preview.setdefault(d['from_city'], set()).add(d['row'])
    for h in holds:
        drop_preview.setdefault(h['from_city'], set()).add(h['row'])
    moved_preview = {}
    for m in moves:
        drop_preview.setdefault(m['from_city'], set()).add(m['row'])
        moved_preview.setdefault(m['to_city'], []).append(m['name'])

    before = {c: len(docs[c][1]) for c in cities}
    print('before:', before)
    print('deletes %d, moves %d' % (len(deletes), len(moves)))
    for d in sorted(deletes, key=lambda x: -x['row']):
        print('  delete %s %d %s (kept at %s %d)%s'
              % (d['from_city'], d['row'], d['name'][:44], d['to_city'], d['target_row'],
                 ' [name matched normalised]' if d.get('_match') == 'normalised'
                 else (' [owner-decided near-name]' if d.get('_match') == 'owner' else '')))
    for m in moves:
        print('  move   %s %d %s -> %s' % (m['from_city'], m['row'], m['name'][:44], m['to_city']))
    for h in holds:
        print('  hold   %s %d %s -> %s' % (h['from_city'], h['row'], h['name'][:44], HOME_LIST))
    # the counts the caller expects, computed before anything is written. Checking after the
    # write left a mismatch with the data already on disk and a failure exit - a refusal that
    # refuses nothing, which is the fault this pass exists to avoid.
    want = {}
    for p in patches:
        want.update(p.get('expected') or {})
    for item in a.expect:
        if '=' not in item:
            print('REFUSING: --expect needs city=rows, got %r' % item, file=sys.stderr)
            return 2
        k, v = item.split('=', 1)
        want[k] = int(v)
    projected = {c: len(docs[c][1]) for c in cities}
    for c, idxs in drop_preview.items():
        projected[c] -= len(idxs)
    for c, n in moved_preview.items():
        projected[c] += len(n)
    bad = {c: (want[c], projected.get(c)) for c in want if want.get(c) != projected.get(c)}
    if bad:
        print('REFUSING: the counts this pass would produce are not the ones expected: %s' % bad, file=sys.stderr)
        print('REFUSING: nothing was written', file=sys.stderr)
        return 3
    print('projected:', projected)
    if not a.apply:
        print('dry run; nothing written')
        return 0

    # one pass, highest index first, so no delete invalidates an index not yet reached
    drop = {}
    for d in deletes:
        drop.setdefault(d['from_city'], set()).add(d['row'])
    for h in holds:
        drop.setdefault(h['from_city'], set()).add(h['row'])
    moved = {}
    for m in moves:
        drop.setdefault(m['from_city'], set()).add(m['row'])
        # The row being moved is the row in the source file at the index the patch names, so a
        # patch need not carry it: full_row is accepted when it is there, and the file's own row
        # is used when it is not. The name at that index was checked above, which is what makes
        # reading it here safe.
        row = dict(m.get('full_row') or docs[m['from_city']][1][m['row']])
        # The destination file's own city value is the default, but a patch may state the
        # value outright (city_field_after): a row that arrives labelled with its source city
        # is a wrong-geography row created by a fix for a wrong-geography row.
        row['city'] = ((m.get('city_field_after') or '').strip()
                       or docs[m['to_city']][1][0].get('city') or row.get('city'))
        moved.setdefault(m['to_city'], []).append(row)

    for c, idxs in drop.items():
        doc, rows, dump, shape = docs[c]
        for i in sorted(idxs, reverse=True):
            rows.pop(i)
    for c, newrows in moved.items():
        docs[c][1].extend(newrows)

    for c in cities:
        doc, rows, dump, shape = docs[c]
        cityfile.write(os.path.join(REPO, 'data', 'cities', c + '.json'), doc, dump,
                       expected=len(rows), changed=len(rows))
    if holds:
        fresh = not os.path.exists(home_path)
        with open(home_path, 'a', encoding='utf-8') as _fh:
            if fresh:
                _fh.write(HOME_HEADER)
            for h in holds:
                _fh.write('\n' + home_entry(h, time.strftime('%Y-%m-%d')))
        print('%d venue(s) recorded on %s' % (len(holds), HOME_LIST))
    after = {c: len(docs[c][1]) for c in cities}
    print('after:', after)

    print('written')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
