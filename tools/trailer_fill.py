#!/usr/bin/env python3
"""Add the `kept` entries a commit message owes before it is committed.

The trailer rule is easy to state and easy to break: a commit names the venues it touches, and a row
named in the prose that the commit did not touch must be named with `kept`. Two Zagreb batches in a row
wrote a message that named an untouched row in prose and left it out of the trailer; the pre-push hook
refused both times, which is the right place to be caught but a late one.

So this fills the gap before the commit exists:

    python3 tools/trailer_fill.py /tmp/msg.txt zagreb [--write]

It reads the city file, takes every row name that appears verbatim in the message body, drops the ones
the trailer already names, and appends `venues: <city>/<row> <Name> kept` for the rest. Names are the
row's own, so a mention of "Stari Kotač" inside "Buffet Stari Kotač" does not count as naming the row -
only a name that stands in the prose as that exact string does. Prints what it added and exits 0; with
--write it rewrites the message file.
"""
import argparse
import json
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRAILER = re.compile(r'^[ \t]*venues:[ \t]*(\S.*?)[ \t]*$', re.I | re.M)


def rows_of(path):
    doc = json.load(open(path, encoding='utf-8'))
    rows = doc.get('rows') if isinstance(doc, dict) else doc
    return rows if isinstance(rows, list) else []


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('message')
    ap.add_argument('city')
    ap.add_argument('--write', action='store_true')
    # 1 Jan: a trailer list built from a patch's filenames misses every row whose name is not its
    # slug - glasgow part 7 lost five that way (Level X Glasgow, Madras Cafe Glasgow, Kinara Glasgow,
    # Bo'Vine Meats & Wines, Ka Pao Glasgow) and the pre-push hook refused the commit. The diff knows
    # the answer without being told: every row that differs from the parent is a row the commit
    # touched. --from-diff reads it there, so the trailer is derived rather than remembered.
    ap.add_argument('--from-diff', action='store_true',
                    help='append every row that differs from HEAD~1 in this city file')
    a = ap.parse_args(argv[1:])
    path = os.path.join(REPO, 'data', 'cities', a.city.lower() + '.json')
    rows = rows_of(path)
    text = open(a.message, encoding='utf-8').read()
    cut = TRAILER.search(text)
    body = text[:cut.start()] if cut else text
    named = set()
    for line in TRAILER.findall(text):
        for part in line.split(';'):
            m = re.match(r'^\s*[\w-]+/\S+\s+(.+?)(?:\s+(?:kept|retired))?\s*$', part, re.I)
            if m:
                named.add(m.group(1).strip())
    # 1 Jan (glasgow part 8): a row the diff touches is named by the diff pass and never as `kept`.
    # The prose pass used to run first, so a touched row whose name stood in the prose got a `kept`
    # line and then a plain one - the same row claimed as both touched and untouched. And because the
    # dedupe keyed on the name rather than on the row, the two other Maki & Ramen rows this batch
    # framed were left with only their `kept` line. The touched set is read first, and every skip
    # below is by row index.
    diff_idx = []
    if a.from_diff:
        import subprocess
        try:
            old_rows = json.loads(subprocess.check_output(
                ['git', '-C', REPO, 'show', 'HEAD~1:data/cities/%s.json' % a.city.lower()],
                stderr=subprocess.DEVNULL).decode('utf-8'))
        except Exception as exc:
            print('cannot read the parent commit\'s %s: %s' % (a.city, exc), file=sys.stderr)
            return 2
        old_rows = old_rows.get('rows') if isinstance(old_rows, dict) else old_rows
        if not isinstance(old_rows, list):
            print('%s at HEAD~1 carries no rows' % a.city, file=sys.stderr)
            return 2
        if len(old_rows) != len(rows):
            print('REFUSING: %s held %d rows at HEAD~1 and holds %d now, so an index does not name the '
                  'same row in both and the diff cannot be read by position'
                  % (a.city, len(old_rows), len(rows)), file=sys.stderr)
            return 2
        diff_idx = [i for i, (o, n) in enumerate(zip(old_rows, rows))
                    if isinstance(n, dict) and o != n]
    # Indices already named in the message's own trailer, so a hand-written entry is not doubled.
    named_idx = set()
    for line in TRAILER.findall(text):
        for part in line.split(';'):
            m = re.match(r'^\s*[\w-]+/(\d+)\s', part)
            if m:
                named_idx.add(int(m.group(1)))
    add = []
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            continue
        if i in diff_idx or (i + 1) in named_idx:
            continue
        name = (r.get('name') or '').strip()
        if not name or name in named:
            continue
        # A row name counts only when it stands in the prose on its own, not as a
        # fragment of a longer row name that the prose happens to contain.
        others = [o.get('name') or '' for o in rows
                  if isinstance(o, dict) and (o.get('name') or '') != name and name in (o.get('name') or '')]
        # A name can be split across a line break in the prose - "Jolie" ending one
        # line and "Petite Patisserie" starting the next - and the trailer check
        # reads the message with its whitespace collapsed, so this does too. Without
        # it the filler said "nothing to add" on a message the check then refused.
        hit = False
        flat_name = re.sub(r'\s+', ' ', name)
        if flat_name and re.search(r'(?<![\w])' + re.escape(flat_name) + r'(?![\w])',
                                   re.sub(r'\s+', ' ', body)):
            hit = True
        for m in re.finditer(re.escape(name), body):
            before = body[:m.start()]
            after = body[m.end():]
            inside_longer = any((after.startswith(o[len(name):]) or before.endswith(o[:o.index(name)]))
                                for o in others if o)
            if not inside_longer:
                hit = True
                break
        if hit:
            add.append('venues: %s/%d %s kept' % (a.city.lower(), i + 1, name))
            named_idx.add(i + 1)
    for i in diff_idx:
        if (i + 1) in named_idx:
            continue
        name = (rows[i].get('name') or '').strip()
        if not name:
            continue
        add.append('venues: %s/%d %s' % (a.city.lower(), i + 1, name))
        named_idx.add(i + 1)
    if not add:
        print('nothing to add: every row named in the prose is already in the trailer')
        return 0
    for line in add:
        print(line)
    if a.write:
        out = text.rstrip('\n') + '\n' + '\n'.join(add) + '\n'
        open(a.message, 'w', encoding='utf-8').write(out)
        print('wrote %s' % a.message)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
