#!/usr/bin/env python3
"""The move pass: what a misfiled row does to its target, and what it does not.

29 Dec: the pass deleted rows from two city files by hand three times before this
existed. The rule Main set is that the link a misfiled source carries has to land
on the target row before the source row is deleted, because a target whose link is
a bare search query is a row the resolver had not finished, and deleting the
source throws away the only good link in the pair.

So the order is fixed here, in one place, and tested in tests/transfer_check.py:

    1. if the target carries a bare maps search link and the source carries a
       real page link, the target takes the source's link
    2. only then is the source row removed
    3. a target that already carries a real link is left exactly as it is

Nothing in this module writes a file. It returns what should change; the caller
applies it through cityfile.write, which refuses on a count mismatch.
"""


def link_is_missing(link):
    return not (link or '').strip()


def link_is_bare(link):
    """A bare maps search query: no place page, no ftid, a query_place_id or nothing."""
    l = link or ''
    if '/maps/place/' in l:
        return False
    if '!1s0x' in l:
        return False
    return '/maps/search' in l or 'query_place_id=' in l


def plan(source_rows, target_rows, pairs):
    """Decide what happens to each (source_index, target_index) pair.

    Returns a list of decisions, one per pair:
      {'source': i, 'target': j, 'action': 'transferred'|'target_linked'|'moved', ...}

    'moved' is a row with no target at all: it is appended to the target file.
    """
    out = []
    for src_i, tgt_i in pairs:
        if tgt_i is None:
            out.append({'source': src_i, 'target': None, 'action': 'moved',
                        'row': source_rows[src_i]})
            continue
        s = source_rows[src_i]
        t = target_rows[tgt_i]
        target_needs = link_is_bare(t.get('link')) or link_is_missing(t.get('link'))
        if target_needs and not link_is_bare(s.get('link')) and not link_is_missing(s.get('link')):
            out.append({'source': src_i, 'target': tgt_i, 'action': 'transferred',
                        'from': t.get('link'), 'to': s.get('link')})
        else:
            out.append({'source': src_i, 'target': tgt_i, 'action': 'target_linked'})
    return out


def apply(source_rows, target_rows, decisions, target_city_name=None):
    """Apply decisions in memory: transfer links, append moves, then delete sources.

    Deletion is last and highest index first, so a decision never shifts another.
    """
    for d in decisions:
        if d['action'] == 'transferred':
            target_rows[d['target']]['link'] = d['to']
        elif d['action'] == 'moved':
            row = dict(d['row'])
            if target_city_name:
                row['city'] = target_city_name
            target_rows.append(row)
    for i in sorted([d['source'] for d in decisions], reverse=True):
        del source_rows[i]
    return source_rows, target_rows


def summarise(decisions):
    counts = {}
    for d in decisions:
        counts[d['action']] = counts.get(d['action'], 0) + 1
    return counts
