#!/usr/bin/env python3
"""One layout detector for every city file, used by every applier.

29 Dec: each applier carried its own idea of what a city file looks like, and
each one knew four shapes when there are six. The has_menu pass silently skipped
every file it could not reproduce and reported ten changed rows instead of 693;
the only reason it wrote nothing is that it counts before it writes. Two rules
come out of that, and they live here so no applier can forget them:

  * an unrecognised layout is a refusal that names the city and the file, and it
    stops the run. It is never a skip and never a guess.
  * the number of rows the patch says it will change is compared to the number
    the applier actually changed before anything is written. A mismatch refuses.

Usage, from an applier:

    import cityfile
    doc, rows, dumper, shape = cityfile.load('data/cities/surat.json')
    ...
    cityfile.write('data/cities/surat.json', doc, dumper, expected=len(patch),
                   changed=changed_rows)

The six shapes:

    one compact row per line, with or without a trailing newline   (466 files have the newline)
    one compact line, with or without a trailing newline           (1,057 files)
    indent 1, with or without a trailing newline                   (Toronto and Mumbai no newline, Delhi with one)
    indent 2, with or without a trailing newline

Measured at 6fedb1f10: 1,589 city files, all six shapes reproduced, none unknown.
"""
import json
import os

ROWS_KEY = 'rows'


class LayoutError(RuntimeError):
    """A city file whose exact serialisation this module cannot reproduce."""


class CountError(RuntimeError):
    """The rows changed do not match the rows the patch said it would change."""


def _row_per_line(d):
    return '[' + ',\n'.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in d) + ']'


def candidates(doc):
    """(shape name, exact text) for every shape, so the caller can match by bytes."""
    out = []
    if isinstance(doc, list):
        body = _row_per_line(doc)
        for tail in ('', '\n'):
            out.append(('rowperline' + ('_nl' if tail else ''), body + tail))
    flat = json.dumps(doc, ensure_ascii=False, separators=(',', ':'))
    for tail in ('', '\n'):
        out.append(('compact' + ('_nl' if tail else ''), flat + tail))
    for ind in (1, 2):
        for tail in ('', '\n'):
            out.append(('indent%d%s' % (ind, '_nl' if tail else ''), json.dumps(doc, ensure_ascii=False, indent=ind) + tail))
    return out


def dumper_for(shape):
    tail = '\n' if shape.endswith('_nl') else ''
    if shape.startswith('rowperline'):
        return lambda d: _row_per_line(d) + tail
    if shape.startswith('compact'):
        return lambda d: json.dumps(d, ensure_ascii=False, separators=(',', ':')) + tail
    ind = int(shape[6])
    return lambda d: json.dumps(d, ensure_ascii=False, indent=ind) + tail


def load(path):
    """Return (doc, rows, dumper, shape) or raise LayoutError naming the file."""
    raw = open(path, encoding='utf-8').read()
    doc = json.loads(raw)
    for shape, text in candidates(doc):
        if text == raw:
            return doc, rows_of(doc), dumper_for(shape), shape
    city = os.path.basename(path)[:-5] if path.endswith('.json') else path
    raise LayoutError('%s: cannot reproduce the layout of %s - refusing rather than '
                      'rewriting the file in a shape it does not use' % (city, path))


def rows_of(doc):
    return doc[ROWS_KEY] if isinstance(doc, dict) else doc


def write(path, doc, dumper, expected=None, changed=None):
    """Serialise and write, after the count check. Nothing is written on a mismatch."""
    rows = rows_of(doc)
    if not isinstance(rows, list):
        raise CountError('%s: rows are not a list' % path)
    if expected is not None and changed is not None and expected != changed:
        raise CountError('%s: the patch says %d rows and the applier changed %d - refusing to write'
                         % (path, expected, changed))
    text = dumper(doc)
    if dumper(json.loads(text)) != text:
        raise LayoutError('%s: the round trip does not settle - refusing to write' % path)
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(text)
    return len(rows)


def check_all(city_dir):
    """Every file in the directory must reproduce. Returns (files, rows, shapes)."""
    shapes = {}
    files = rows_total = 0
    bad = []
    for fn in sorted(os.listdir(city_dir)):
        if not fn.endswith('.json') or fn in ('index.json', 'search.json', 'manifest.json'):
            continue
        files += 1
        try:
            doc, rows, _dump, shape = load(os.path.join(city_dir, fn))
        except LayoutError as exc:
            bad.append(str(exc))
            continue
        rows_total += len(rows)
        shapes[shape] = shapes.get(shape, 0) + 1
    return files, rows_total, shapes, bad


if __name__ == '__main__':
    import sys
    city_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'cities')
    files, rows_total, shapes, bad = check_all(city_dir)
    print('%d city files, %d rows' % (files, rows_total))
    for shape, n in sorted(shapes.items(), key=lambda x: -x[1]):
        print('  %-14s %d' % (shape, n))
    if bad:
        print('REFUSING: %d file(s) this detector cannot reproduce' % len(bad))
        for b in bad:
            print('  ' + b)
        raise SystemExit(1)
    print('every file reproduced')


# --- city name resolution -------------------------------------------------
# A lane names a city the way its source prints it - "Kraków", "Łódź", "Düsseldorf" - and
# the file stem is ASCII, or in two cases not: wroc-aw.json and odz.json were created with
# the L-stroke lost, and their index entries still carry the real names. So the name a lane
# sends is resolved against the index's own city names first, then against the stems, with
# accents folded on both sides. The stored city value on a row is never rewritten: only the
# comparison folds, because a row keeps the name its source printed.
_FOLD_MAP = str.maketrans({'ł': 'l', 'ø': 'o', 'đ': 'd', 'ð': 'd', 'þ': 'th',
                           'æ': 'ae', 'œ': 'oe', 'ß': 'ss', 'ı': 'i'})

CITY_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        'data', 'cities')


def fold_name(s):
    import unicodedata
    text = unicodedata.normalize('NFKD', str(s or '').lower().translate(_FOLD_MAP))
    text = ''.join(ch for ch in text if not unicodedata.combining(ch))
    return ''.join(ch for ch in text.lower() if ch.isalnum())


def city_names():
    """folded city name -> file stem, from data/cities/index.json."""
    out = {}
    try:
        doc = json.load(open(os.path.join(CITY_DIR, 'index.json'), encoding='utf-8'))
    except Exception:
        return out
    for it in doc.get('index') or []:
        if not isinstance(it, dict):
            continue
        stem = (it.get('file') or '').replace('.json', '')
        if stem:
            out.setdefault(fold_name(it.get('city')), stem)
    return out


def resolve_city(name):
    """Return the file stem for a city name or stem, or None when neither matches."""
    want = fold_name(name)
    if not want:
        return None
    names = city_names()
    if want in names:
        return names[want]
    try:
        stems = [f[:-5] for f in os.listdir(CITY_DIR) if f.endswith('.json')]
    except OSError:
        return None
    for s in stems:
        if fold_name(s) == want:
            return s
    return None
