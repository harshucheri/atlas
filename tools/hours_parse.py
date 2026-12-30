"""Opening-hours parser for Google Maps place pages.

Pure functions only: no network, no browser, no `tools` CLI, standard library only.
The harvester (tools/hours_pull.py) imports this module, and tests/hours_regression_check.py
runs it against the fixed sample set. See docs/notes/hours_parser.md for the rules and why
each one exists.
"""
import re

FULL={'monday':'mon','tuesday':'tue','wednesday':'wed','thursday':'thu','friday':'fri','saturday':'sat','sunday':'sun'}


def t24(s):
    s=s.strip().upper().replace('.','')
    m=re.match(r'^(\d{1,2})(?::(\d{2}))?\s*(AM|PM)$',s)
    if not m: return None
    h=int(m.group(1)); mi=int(m.group(2) or 0); ap=m.group(3)
    if ap=='AM':
        if h==12: h=0
    else:
        if h!=12: h+=12
    return '%02d:%02d'%(h,mi)
def parse_day(t):
    """Parse a day's text into ordered ranges. Ambiguous starts (no AM/PM) are chosen
    so each range begins after the previous one ends - a second service is 17:30, not 05:30."""
    t=t.strip()
    if re.search(r'open\s*24\s*hours',t,re.I): return [['00:00','24:00']]  # one form for a whole day, as the atlas writes it
    if re.match(r'^closed\b',t,re.I): return []
    # split on every comma: a trailing annotation (", Holiday hours") is its own segment
    # and is dropped by the range match below instead of swallowing the day's ranges
    parts=[p.strip() for p in t.split(',')]
    rngs=[]; prev='00:00'
    for part in parts:
        m=re.match(r'^(\d{1,2}(?::\d{2})?\s*(?:AM|PM)?)\s*(?:to|–|-|—)\s*(\d{1,2}(?::\d{2})?\s*(?:AM|PM))$',part,re.I)
        if not m: continue
        s_raw=m.group(1).strip(); e_raw=m.group(2).strip()
        b=t24(e_raw)
        if not b: continue
        if re.search(r'(AM|PM)$',s_raw,re.I):
            a=t24(s_raw)
        else:
                # bare start: it shares the end's meridiem ("1 to 10:30 PM" is 13:00, not 01:00),
                # unless that puts it after the end, in which case flip 12h (overnight, "11 to 2 AM").
                end_ap=re.search(r'(AM|PM)$',e_raw,re.I).group(1).upper()
                a=t24(s_raw+' '+end_ap)
                if a is not None and a>b:
                    alt=t24(s_raw+' '+('AM' if end_ap=='PM' else 'PM'))
                    if alt is not None and alt<=b: a=alt
                if a is not None and a<prev:
                    alt=t24(s_raw+' '+('AM' if end_ap=='PM' else 'PM'))
                    if alt is not None and prev<=alt<=b: a=alt
        if a and b:
            rngs.append([a,b]); prev=b
    return rngs
def parse_labels(labels):
    week={}; raw={}
    for l in labels:
        txt=l.split(', Copy open hours')[0].strip()
        m=re.match(r'^(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\s*(?:\([^)]*\))?\s*,\s*(.+)$',txt)
        if not m: continue
        d=FULL[m.group(1).lower()]; rest=re.sub(r',?\s*Hours might differ.*$','',m.group(2).strip(),flags=re.I).strip()
        raw[d]=rest; week[d]=parse_day(rest)
    return week,raw
def parse_rows(rows):
    week={}; raw={}
    for r in rows:
        m=re.match(r'^(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\s*(?:\([^)]*\))?\s*(.+)$',r)
        if not m: continue
        d=FULL[m.group(1).lower()]; rest=re.sub(r'Hours might differ.*$','',m.group(2).strip(),flags=re.I).strip()
        if not rest: continue
        raw[d]=rest; week[d]=parse_day(rest.replace('–',' to ').replace('-',' to '))
    return week,raw


DAYW=('Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday')
def first_set(labels):
    """Return (labels_for_the_week, complete).

    Google place pages can carry more than one weekday block (opening hours plus, say,
    aarti or darshan timings). Take the FIRST complete set of seven distinct days and
    ignore later sets: merging them by day lets the second block overwrite the first.

    If no complete seven-day run exists, return the longest run found and complete=False.
    Callers must treat complete=False as a read failure to re-read, never as "no hours":
    a page that prints Mon-Thu in one block and Fri-Sun in another, or a single
    "Daily 9-5" line, must not silently become an empty row."""
    DAYW=('Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday')
    runs=[]; cur=[]; seen=set()
    for l in labels or []:
        d=next((w for w in DAYW if l.startswith(w)), None)
        if not d: continue
        if d in seen:
            if len(seen)==7:
                runs.append(cur); break
            runs.append(cur); cur=[]; seen=set()
            continue
        seen.add(d); cur.append(l)
        if len(seen)==7:
            return cur, True
    if cur: runs.append(cur)
    if not runs: return [], False
    best=max(runs, key=len)
    return best, False
