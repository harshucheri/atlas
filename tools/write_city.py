"""Write a city file only when it really is a list of row objects.

A glob over data/cities/ picks up index.json and search.json, which live in the
same directory but are not row lists. An object written out as a list of its own
keys is still valid JSON, so nothing complains until the build fails - and by
then the bad file may already be committed. Every writer of a city file goes
through write_rows() so the shape is asserted before anything is written.

The file's own line layout is preserved: a city file stored one row per line
stays that way, a single-line file stays a single line.
"""
import json


def is_row_list(value):
    return isinstance(value, list) and all(isinstance(r, dict) for r in value)


def read_rows(path):
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    if not is_row_list(data):
        raise ValueError(f'{path}: not a list of row objects (got {type(data).__name__})')
    return data


def dump_rows(rows, one_per_line=False):
    body = (',\n' if one_per_line else ',').join(
        json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in rows)
    return '[' + body + ']' + ('\n' if one_per_line else '')


def write_rows(path, rows):
    """Write rows to path, refusing anything that is not a list of dicts."""
    if not is_row_list(rows):
        raise ValueError(f'{path}: refusing to write, rows are not a list of objects')
    with open(path, encoding='utf-8') as f:
        one_per_line = '\n' in f.read()
    with open(path, 'w', encoding='utf-8') as f:
        f.write(dump_rows(rows, one_per_line))
