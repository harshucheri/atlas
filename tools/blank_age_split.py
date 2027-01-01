#!/usr/bin/env python3
"""Split blanked rows that still carry a frame by which came later: the frame or the ruling.

1 Jan: 74 rows carry a blank record and a photo_file. Two different things look like this,
and the difference decides whether anything should be deleted:

  - the frame came AFTER the blank record: the blank is stale. Some later pass framed the row
    and nobody retired the ruling. The frame stays, the row is flagged blank-record-stale, and a
    human looks before the record is dropped.
  - the frame came BEFORE the blank record: the blank is the newer ruling, and the frame is a
    room we have since decided is not this venue's. It is stripped the way the hotlinks were.

Both dates come from the record and the tree, not from a timestamp anybody typed: the frame's
date is the commit that last changed that row's photo_file to its current value, and the
ruling's date is the commit that last changed that blank record. Rows are followed by place id,
not by index, because an index moves when a row above it is added.

Usage:
  tools/blank_age_split.py                 # dry run: the split, by city
  tools/blank_age_split.py --apply         # strip the frames whose blank is newer
  tools/blank_age_split.py --cities osaka  # one city
"""
import argparse
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile
from strip_blank_hotlinks import load_records, key

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# A blanks file's stem is not always the city slug: playa-01 is playa-del-carmen.
ALIAS = {'playa': 'playa-del-carmen'}
FLAG_KEYS = ('blank_state', 'blank_date', 'frame_date')


def git(*args):
    return subprocess.check_output(['git', '-C', REPO] + list(args)).decode('utf-8', 'replace')


def commits_for(path):
    out = git('log', '--format=%H\t%cI', '--', path).strip()
    rows = []
    for line in out.splitlines():
        if line.strip():
            sha, date = line.split('\t')
            rows.append((sha, date))
    return list(reversed(rows))          # oldest first


def blob(sha, path):
    try:
        return git('show', '%s:%s' % (sha, path))
    except subprocess.CalledProcessError:
        return None


def row_history(slug, wanted_keys):
    """For each wanted row key: the date its photo_file last changed to its current value."""
    path = 'data/cities/%s.json' % slug
    seen = {}          # key -> (date, photo_file)
    for sha, date in commits_for(path):
        raw = blob(sha, path)
        if raw is None:
            continue
        try:
            doc = json.loads(raw)
        except ValueError:
            continue
        rows = doc if isinstance(doc, list) else doc.get('rows') or []
        for r in rows:
            if not isinstance(r, dict):
                continue
            k = key(r)
            if k[1] not in wanted_keys:
                continue
            pf = (r.get('photo_file') or '').strip()
            prev = seen.get(k[1])
            if prev is None or prev[1] != pf:
                seen[k[1]] = (date, pf)
    return {k: v[0] for k, v in seen.items()}, {k: v[1] for k, v in seen.items()}


def record_history(slug):
    """For each blank record: (first appeared, last changed)."""
    cands = [p for p in sorted(os.listdir(os.path.join(REPO, 'tools')))
             if p.startswith('blanks-') and p.endswith('.json')]
    first, last, where = {}, {}, {}
    for base in cands:
        stem = re.sub(r'-\d+$', '', base[len('blanks-'):-5])
        if (ALIAS.get(stem) or cityfile.resolve_city(stem)) != slug:
            continue
        path = 'tools/' + base
        prev = {}
        for sha, date in commits_for(path):
            raw = blob(sha, path)
            if raw is None:
                continue
            try:
                recs = load_records_text(raw)
            except ValueError:
                continue
            cur = {}
            for rec in recs:
                k = key(rec)
                if not k[1]:
                    continue
                # The tool writes a verdict onto the record it judges; that verdict must not
                # count as the record changing, or the next run would date the ruling to today
                # and flip every stale blank into "strip the frame".
                body = {kk: vv for kk, vv in rec.items() if kk not in FLAG_KEYS}
                cur[k[1]] = json.dumps(body, sort_keys=True)
                where.setdefault(k[1], base)
            for k, body in cur.items():
                first.setdefault(k, date)
                if prev.get(k) != body:
                    last[k] = date
            prev = cur
    return first, last, where


def load_records_text(raw):
    d = json.loads(raw)
    if isinstance(d, list):
        return [r for r in d if isinstance(r, dict)]
    if isinstance(d, dict):
        for k in ('rows', 'blanks'):
            if isinstance(d.get(k), list):
                return [r for r in d[k] if isinstance(r, dict)]
        vals = list(d.values())
        if vals and all(isinstance(v, dict) for v in vals):
            return vals
    return []


def load_records_container(path, recs):
    """Put the edited records back in the shape the file already had."""
    raw = json.load(open(path, encoding='utf-8'))
    if isinstance(raw, list):
        return recs
    for k in ('rows', 'blanks'):
        if isinstance(raw.get(k), list):
            raw[k] = recs
            return raw
    return recs


def day(d):
    return (d or '')[:10]


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--cities', default=None)
    ap.add_argument('--retire', action='store_true',
                    help='delete the stale blank records (frame newer than the ruling) and write the log')
    ap.add_argument('--flag', action='store_true',
                    help='write blank_state/blank_date/frame_date onto each stale blank record')
    a = ap.parse_args(argv[1:])

    cities = {}
    for base in sorted(os.listdir(os.path.join(REPO, 'tools'))):
        if not (base.startswith('blanks-') and base.endswith('.json')):
            continue
        stem = re.sub(r'-\d+$', '', base[len('blanks-'):-5])
        slug = ALIAS.get(stem) or cityfile.resolve_city(stem)
        if slug and os.path.exists(os.path.join(REPO, 'data', 'cities', slug + '.json')):
            cities.setdefault(slug, []).append(base)
    if a.cities:
        want = {c.strip() for c in a.cities.split(',') if c.strip()}
        cities = {k: v for k, v in cities.items() if k in want}

    out, unsettled, nodate = [], [], []
    for slug in sorted(cities):
        path = os.path.join(REPO, 'data', 'cities', slug + '.json')
        doc, rows, dump, shape = cityfile.load(path)
        recs = []
        for base in cities[slug]:
            recs.extend(load_records(os.path.join(REPO, 'tools', base)) or [])
        by = {}
        for i, r in enumerate(rows):
            if isinstance(r, dict) and key(r)[1]:
                by.setdefault(key(r)[1], []).append(i)
        idxs = {h for rec in recs for h in by.get(key(rec)[1], [])
                if (rows[h].get('photo_file') or '').strip()}
        framed = [(i, rows[i]) for i in sorted(idxs)]
        if not framed:
            continue
        first, last, where = record_history(slug)
        fdate, fval = row_history(slug, {key(rows[i])[1] for i, _ in framed})
        stale = newer = 0
        strip_idx = []
        for i, r in framed:
            k = key(r)[1]
            bd, fd = last.get(k), fdate.get(k)
            if not bd or not fd:
                nodate.append((slug, i + 1, r.get('name'), bd, fd))
                continue
            if fd > bd:
                stale += 1
                out.append((slug, 'stale', i + 1, r.get('name'), day(bd), day(fd)))
            elif bd > fd:
                newer += 1
                strip_idx.append(i)
                out.append((slug, 'strip', i + 1, r.get('name'), day(bd), day(fd)))
            else:
                unsettled.append((slug, i + 1, r.get('name'), bd, fd))
        if strip_idx and a.apply:
            for i in strip_idx:
                rows[i]['photo_file'] = ''
            cityfile.write(path, doc, dump, expected=len(strip_idx), changed=len(strip_idx))

    print('%-14s %-6s %6s %-34s %-10s %-10s' % ('city', 'verdict', 'row', 'name', 'blank', 'frame'))
    for slug, verdict, idx, name, bd, fd in out:
        print('%-14s %-6s %6d %-34s %-10s %-10s' % (slug, verdict, idx, (name or '')[:34], bd, fd))
    for slug, idx, name, bd, fd in unsettled:
        print('UNSETTLED %s/%d %s blank=%s frame=%s' % (slug, idx, name, bd, fd))
    for slug, idx, name, bd, fd in nodate:
        print('NO DATE %s/%d %s blank=%s frame=%s' % (slug, idx, name, bd, fd))
    if a.flag:
        flagged = 0
        for slug in sorted(cities):
            doc, rows, dump, shape = cityfile.load(os.path.join(REPO, 'data', 'cities', slug + '.json'))
            recs_all = []
            for base in cities[slug]:
                recs_all.extend(load_records(os.path.join(REPO, 'tools', base)) or [])
            keys = {key(r)[1] for r in rows if isinstance(r, dict) and (r.get('photo_file') or '').strip()}
            if not keys:
                continue
            first, last, _w = record_history(slug)
            fdate, _v = row_history(slug, keys)
            for base in cities[slug]:
                path = os.path.join(REPO, 'tools', base)
                recs = load_records(path) or []
                touched = 0
                for rec in recs:
                    k = key(rec)[1]
                    bd, fd = last.get(k), fdate.get(k)
                    if not bd or not fd or not fd > bd:
                        continue
                    if rec.get('blank_state') == 'blank-record-stale':
                        continue
                    rec['blank_state'] = 'blank-record-stale'
                    rec['blank_date'] = bd
                    rec['frame_date'] = fd
                    touched += 1
                if touched:
                    json.dump(load_records_container(path, recs), open(path, 'w', encoding='utf-8'),
                              ensure_ascii=False, indent=1)
                    flagged += touched
        print('flagged %d stale blank record(s)' % flagged)
    if a.retire:
        log = []
        removed = 0
        for slug in sorted(cities):
            doc, rows, dump, shape = cityfile.load(os.path.join(REPO, 'data', 'cities', slug + '.json'))
            recs_all = []
            for base in cities[slug]:
                recs_all.extend(load_records(os.path.join(REPO, 'tools', base)) or [])
            keys = {key(r)[1] for r in rows if isinstance(r, dict) and (r.get('photo_file') or '').strip()}
            if not keys:
                continue
            first, last, _w = record_history(slug)
            fdate, _v = row_history(slug, keys)
            for base in cities[slug]:
                path = os.path.join(REPO, 'tools', base)
                recs = load_records(path) or []
                keep, drop = [], []
                for rec in recs:
                    k = key(rec)[1]
                    bd, fd = last.get(k), fdate.get(k)
                    if bd and fd and fd > bd:
                        drop.append(rec)
                    else:
                        keep.append(rec)
                if not drop:
                    continue
                json.dump(load_records_container(path, keep), open(path, 'w', encoding='utf-8'),
                          ensure_ascii=False, indent=1)
                for rec in drop:
                    k = key(rec)[1]
                    idx = next((i for i, r in enumerate(rows) if isinstance(r, dict) and key(r)[1] == k), None)
                    log.append((slug, (idx + 1) if idx is not None else '', rec.get('name') or '',
                                rec.get('blank_class') or '', rec.get('reason') or '',
                                last.get(k) or '', fdate.get(k) or ''))
                removed += len(drop)
        logpath = os.path.join(REPO, 'docs', 'notes', 'retired-blank-records.md')
        with open(logpath, 'w', encoding='utf-8') as f:
            f.write('# Retired blank records\n\n')
            f.write('One line per record retired on 1 January because a later commit framed the row it '
                    'had ruled out: the ruling was superseded, not the photograph. Every one of these '
                    'rows keeps its frame. The ones whose class was wrong-venue are the ones worth a '
                    'visual pass, because a wrong-venue ruling that outlived its row can hide a frame '
                    'of another venue.\n\n')
            f.write('| city | row | venue | class | record written | frame landed | reason |\n')
            f.write('| --- | --- | --- | --- | --- | --- | --- |\n')
            for slug, idx, name, cls, reason, bd, fd in log:
                f.write('| %s | %s | %s | %s | %s | %s | %s |\n'
                        % (slug, idx, name.replace('|', '/'), cls, bd[:19], fd[:19],
                           ' '.join((reason or '').split()).replace('|', '/')))
        print('retired %d record(s); log at docs/notes/retired-blank-records.md' % removed)
    print('stale blanks: %d, blanks newer (strip): %d, unsettled: %d, undated: %d'
          % (sum(1 for o in out if o[1] == 'stale'), sum(1 for o in out if o[1] == 'strip'),
             len(unsettled), len(nodate)))
    print('dry run' if not a.apply else 'written')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
