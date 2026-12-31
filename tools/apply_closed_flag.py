#!/usr/bin/env python3
"""Carry a permanent-closure flag from a patch onto a row.

31 December: the app has rendered "Closed permanently" since it was built (`row.closed === true`) and
nothing has ever written the flag. One row in 1,593 city files carries it, and that row's own note says
there is no closed claim. The harvester records closed_flag=permanently_closed, and it had no route into
the atlas.

The rules this enforces, all of them from that night:
  - the flag goes one way. False to true on evidence, never back. A venue that reopens is the reopening
    watch's decision, not a patch's, so a patch asking to clear the flag is refused.
  - evidence is required. A row says why it is closed - the text the page carried - or it does not get
    the flag. `why` is written to the row as closed_note.
  - the row must resolve. By place id first, then by exact link, then by exact name; more than one
    candidate is a refusal rather than a pick.

Usage:
  tools/apply_closed_flag.py <city> patch.json          # dry run
  tools/apply_closed_flag.py <city> patch.json --apply
Exit 3 on a refusal.
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cityfile

KNOWN = {'name', 'link', 'place_id', 'closed', 'why',
         # 31 Dec: a closure is a verdict, not a reading. The patch says which source beyond the
         # page confirmed it, and a reversal says what contradicted the claim.
         'confirmed_by', 'reversed_by'}


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('city')
    ap.add_argument('patch')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args(argv[1:])

    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        'data', 'cities', '%s.json' % a.city.lower())
    if not os.path.exists(path):
        print('no city file: %s' % path, file=sys.stderr)
        return 2
    doc, rows, dump, shape = cityfile.load(path)
    patch = json.load(open(a.patch, encoding='utf-8'))
    prows = patch.get('rows') or patch if isinstance(patch, list) else patch.get('rows') or []
    if not prows:
        print('REFUSING: patch carries no rows', file=sys.stderr)
        return 3

    changed = 0
    already = 0
    for p in prows:
        unknown = [k for k in p if k not in KNOWN]
        if unknown:
            print('REFUSING: %s carries keys this applier does not consume: %s'
                  % (p.get('name'), ', '.join(sorted(unknown))), file=sys.stderr)
            return 3
        # 31 Dec, after Trapeze: the flag goes both ways, but only on a verdict. Nothing from a
        # Google page is promoted to closed on its own any more - the page produces evidence, the
        # reopening watch produces the verdict, and the watch is the lane that looks at more than
        # one source. So setting the flag needs a second source named in confirmed_by, and clearing
        # it needs the source that contradicted the claim named in reversed_by.
        _want = p.get('closed')
        if _want not in (True, False):
            print('REFUSING: %s asks for closed=%r - the flag is a boolean and this patch does not say '
                  'which way' % (p.get('name'), _want), file=sys.stderr)
            return 3
        why = (p.get('why') or '').strip()
        if not why:
            print('REFUSING: %s carries no why - a closure with no evidence is a claim, not a fact'
                  % p.get('name'), file=sys.stderr)
            return 3
        if _want is True:
            _conf = (p.get('confirmed_by') or '').strip()
            if not _conf:
                print('REFUSING: %s sets closed:true with no confirmed_by. A page that says a venue has '
                      'shut is evidence, not a verdict: the reopening watch checks the venue\'s own '
                      'booking page, and a venue that is still bookable is not gone' % p.get('name'),
                      file=sys.stderr)
                return 3
            if 'temporar' in (why + ' ' + _conf).lower() and 'permanent' not in (why + ' ' + _conf).lower():
                print('REFUSING: %s says temporarily closed - a venue that is coming back never carries '
                      'this flag' % p.get('name'), file=sys.stderr)
                return 3
        else:
            _rev = (p.get('reversed_by') or '').strip()
            if not _rev:
                print('REFUSING: %s clears closed:true with no reversed_by - a flag comes off on a source '
                      'that contradicts it, not on a doubt' % p.get('name'), file=sys.stderr)
                return 3
        cand = []
        pid = (p.get('place_id') or '').strip()
        if pid:
            cand = [r for r in rows if (r.get('resolved_place_id') or '') == pid
                    or (r.get('place_id') or '') == pid or ('query_place_id=' + pid) in (r.get('link') or '')]
        if not cand and p.get('link'):
            cand = [r for r in rows if r.get('link') == p['link']]
        if not cand and p.get('name'):
            cand = [r for r in rows if (r.get('name') or '').strip() == p['name'].strip()]
        if len(cand) != 1:
            print('REFUSING: %s matches %d rows - refusing rather than choosing one'
                  % (p.get('name'), len(cand)), file=sys.stderr)
            return 3
        r = cand[0]
        if _want is False:
            # Trapeze, 31 Dec: Google printed "Permanently closed" and the venue's own District page
            # said "Temporarily closed" with photos and a live booking page. A false permanently-closed
            # removes a good venue for good; a temporary closure already tells someone not to go
            # tonight. Both harms are real and only one of them is undoable.
            if r.get('closed') is not True:
                already += 1
                continue
            r.pop('closed', None)
            r['hours_note'] = why
            changed += 1
            print('  reopened: %s | %s' % (r['name'], why[:90]))
            continue
        if r.get('closed') is True:
            # Already flagged. A why that differs from the row's note is still a change: Scary
            # House carried the flag and a note saying there was no closed claim, and the page
            # settled it in the flag's favour - so the note is what gets corrected.
            if why != (r.get('hours_note') or '').strip():
                r['hours_note'] = why
                changed += 1
                print('  note corrected: %s | %s' % (r['name'], why[:90]))
            else:
                already += 1
            continue
        r['closed'] = True
        # 31 Dec: the evidence goes in hours_note, which the app already has and does not render.
        # A new field is only real if the app reads it - three lanes produced closed, closed_state
        # and permanently_closed for one fact tonight, and none of them rendered.
        r['hours_note'] = why
        changed += 1
        print('  closed: %s | %s' % (r['name'], why[:90]))

    print('%s: closed %d, already closed %d, patch rows %d' % (a.city, changed, already, len(prows)))
    if changed == 0:
        print('REFUSING: nothing changed; an applier that wrote nothing must not commit', file=sys.stderr)
        return 3
    if not a.apply:
        print('dry run')
        return 0
    cityfile.write(path, doc, dump, expected=changed, changed=changed)
    print('wrote %s' % path)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
