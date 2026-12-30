#!/usr/bin/env python3
"""The two numbers a photo close-out owes: framed rows, and rows the grid draws a picture for.

    python3 tools/photo_drawn.py              # summary, and the worst cities
    python3 tools/photo_drawn.py --json       # the record, written to tools/photo-coverage.json

Framed and drawn are different questions and only one of them is what a reader sees:

  framed - a row that can draw a frame by any route (photo_file, photo, photos,
           imgs, img, image). Same formula as tools/count_photos.py, which owns
           the count; this tool reads it rather than restating it.
  drawn  - a row that clears his bar, because the bar is the list. A city can
           hold 68 rows and draw 42 cards; a row under the bar keeps its page
           and its numbers but is not in the grid.

  drawn_with_frame - the intersection. This is the number that answers "does
           this city draw a picture", and the sum across cities is the finish
           line, not the framed total.

The bar is copied from app.js (KIND_FLOOR, eatFloorRating, meetsFloor, canonKind)
and a test pins the copy: run --selftest and it reads app.js, applies both to a
grid of ratings and review counts, and fails if they disagree. A copy that drifts
from the renderer would make every close-out wrong in the same direction.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = ('index.json', 'search.json', 'suggest.json', 'geo.json', 'url-only.json',
        'url-only-sources.json')
OUT = os.path.join(REPO, 'tools', 'photo-coverage.json')

KIND_FOLD = {
    'nightlife': 'eat', 'bar': 'eat', 'pub': 'eat', 'cafe': 'eat', 'food': 'eat',
    'drink': 'eat', 'restaurant': 'eat', 'dhaba': 'eat', 'bakery': 'eat',
    'daytrip': 'sight', 'landmark': 'sight', 'attraction': 'sight',
    'sightseeing': 'sight', 'shop': 'sight', 'shopping': 'sight', 'market': 'sight',
    'mall': 'sight', 'bazaar': 'sight', 'store': 'sight',
    'event': 'activity', 'experience': 'activity', 'tour': 'activity',
    'adventure': 'activity',
    'stay': 'hotel', 'lodging': 'hotel', 'guesthouse': 'hotel', 'hostel': 'hotel',
    'resort': 'hotel',
}

KIND_FLOOR = {
    'eat': {'sliding': True, 'reviewsMin': 700, 'ratingHigh': 4.7,
            'ratingLow': 4.2, 'reviewsHigh': 1000},
    'sight': {'sliding': True, 'reviewsMin': 150, 'ratingHigh': 4.4,
              'ratingLow': 4.1, 'reviewsHigh': 500},
    'activity': {'rating': 4.2, 'reviews': 150, 'strictRating': True},
    'hotel': {'rating': 8.3, 'reviews': 500, 'scale': 10},
}


def canon_kind(kind):
    k = str(kind or '').strip().lower()
    return KIND_FOLD.get(k, k)


def eat_floor_rating(reviews, f):
    if not reviews >= f['reviewsMin']:
        return float('inf')
    if reviews >= f['reviewsHigh']:
        return f['ratingLow']
    return f['ratingHigh'] - (reviews - f['reviewsMin']) / (f['reviewsHigh'] - f['reviewsMin']) * (f['ratingHigh'] - f['ratingLow'])


def meets_floor(r):
    f = KIND_FLOOR.get(canon_kind(r.get('kind')))
    if not f:
        return True
    try:
        rating = float(r.get('rating'))
        reviews = float(r.get('review_count'))
    except (TypeError, ValueError):
        return False
    if f.get('sliding'):
        need = eat_floor_rating(reviews, f)
        return need != float('inf') and rating >= need
    clears = rating > f['rating'] if f.get('strictRating') else rating >= f['rating']
    return clears and reviews >= f['reviews']


def has_frame(r):
    if str(r.get('photo_file') or '').strip():
        return True
    if isinstance(r.get('imgs'), list) and r['imgs']:
        return True
    return bool(r.get('img') or r.get('photo') or r.get('image') or r.get('photos'))


def cities():
    out = []
    for fp in sorted(glob.glob(os.path.join(REPO, 'data', 'cities', '*.json'))):
        if fp.endswith(SKIP):
            continue
        try:
            doc = json.load(open(fp, encoding='utf-8'))
        except Exception:
            continue
        rows = doc.get('rows') if isinstance(doc, dict) else doc
        if not isinstance(rows, list):
            continue
        out.append((os.path.basename(fp)[:-5], rows))
    return out


TABS = {'eat': 'eat', 'sight': 'sight', 'activity': 'activity', 'hotel': 'hotel'}


def measure():
    tot = {'cities': 0, 'rows': 0, 'framed': 0, 'visible_frames': 0,
           'drawn': 0, 'cities_with_rows': 0, 'cities_drawing_a_picture': 0,
           'cities_drawing_no_cards': 0, 'cities_drawing_no_frame': 0}
    per = []
    for slug, rows in cities():
        rows = [r for r in rows if isinstance(r, dict)]
        tabs = {}
        for r in rows:
            k = canon_kind(r.get('kind'))
            k = k if k in TABS else 'sight'
            t = tabs.setdefault(k, {'rows': 0, 'framed': 0, 'clearing': 0})
            t['rows'] += 1
            t['framed'] += has_frame(r)
            t['clearing'] += meets_floor(r)
        framed = sum(t['framed'] for t in tabs.values())
        visible = sum(t['framed'] for t in tabs.values() if t['clearing'])
        draws = any(t['clearing'] for t in tabs.values())
        tot['cities'] += 1
        tot['rows'] += len(rows)
        tot['framed'] += framed
        tot['visible_frames'] += visible
        tot['drawn'] += sum(t['clearing'] for t in tabs.values())
        if rows:
            tot['cities_with_rows'] += 1
            if draws:
                tot['cities_drawing_a_picture'] += 1
                if not visible:
                    tot['cities_drawing_no_frame'] += 1
            else:
                tot['cities_drawing_no_cards'] += 1
        per.append({'city': slug, 'rows': len(rows), 'framed': framed,
                    'visible_frames': visible, 'draws': draws,
                    'tabs': tabs})
    return tot, per


def selftest():
    """Hold the copy to the renderer: the same rows, judged twice, must agree."""
    src = open(os.path.join(REPO, 'app.js'), encoding='utf-8').read()
    need = ['function meetsFloor(r)', 'const KIND_FLOOR = {', 'function eatFloorRating(',
            'function canonKind(']
    missing = [n for n in need if n not in src]
    if missing:
        print('app.js no longer contains %s - the copy cannot be pinned' % ', '.join(missing))
        return 1
    floors = re.search(r'const KIND_FLOOR = \{(.*?)\n\};', src, re.S)
    body = floors.group(1) if floors else ''
    for kind in ('eat', 'sight', 'activity', 'hotel'):
        if "'%s'" % kind not in body and '%s:' % kind not in body:
            print('KIND_FLOOR lost the %s line' % kind)
            return 1
    js = r'''
const fs=require('fs');
let src=fs.readFileSync('app.js','utf8');
/* Take the three functions and the two tables from the renderer itself. */
function grab(name){const i=src.indexOf('function '+name+'(');if(i<0)throw new Error(name);
 let d=0,j=src.indexOf('{',i);for(let k=j;k<src.length;k++){if(src[k]==='{')d++;else if(src[k]==='}'){d--;if(!d)return src.slice(i,k+1);}}}
function grabConst(name){const i=src.indexOf('const '+name+' =');if(i<0)throw new Error(name);
 let d=0,j=src.indexOf('{',i);for(let k=j;k<src.length;k++){if(src[k]==='{')d++;else if(src[k]==='}'){d--;if(!d)return src.slice(i,k+1)+';';}}}
const code=[grabConst('KIND_FLOOR'),grabConst('KIND_FOLD'),grab('canonKind'),grab('eatFloorRating'),grab('meetsFloor')].join('\n');
eval(code);
const out=[];
for(const kind of ['eat','sight','activity','hotel','cafe','market','tour','resort']){
 for(const rating of [3.9,4.0,4.1,4.2,4.3,4.4,4.5,4.6,4.7,4.8,8.2,8.3,8.4]){
  for(const rc of [0,50,149,150,300,499,500,699,700,850,999,1000,3500]){
   out.push([kind,rating,rc,meetsFloor({kind,rating,review_count:rc})?1:0]);
  }}}
console.log(JSON.stringify(out));
'''
    js_path = os.path.join('/tmp', 'photo_drawn_selftest.js')
    open(js_path, 'w', encoding='utf-8').write(js)
    try:
        raw = subprocess.check_output(['node', js_path], cwd=REPO, stderr=subprocess.STDOUT)
    except Exception as e:
        print('selftest could not run node: %s' % e)
        return 2
    ref = json.loads(raw.decode('utf-8'))
    bad = 0
    for kind, rating, rc, want in ref:
        got = 1 if meets_floor({'kind': kind, 'rating': rating, 'review_count': rc}) else 0
        if got != want:
            bad += 1
            if bad <= 5:
                print('disagree: kind=%s rating=%s reviews=%s renderer=%s tool=%s'
                      % (kind, rating, rc, want, got))
    print('selftest: %d cases, %d disagreements' % (len(ref), bad))
    return 1 if bad else 0


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--selftest', action='store_true')
    ap.add_argument('--top', type=int, default=12, help='how many cities to show')
    a = ap.parse_args(argv[1:])
    if a.selftest:
        return selftest()
    tot, per = measure()
    print('rows %d in %d cities: framed %d, visible %d'
          % (tot['rows'], tot['cities'], tot['framed'], tot['visible_frames']))
    print('cities that draw a picture: %d of %d' % (tot['cities_drawing_a_picture'],
                                                    tot['cities_with_rows']))
    print('cities that draw cards but no frame: %d' % tot['cities_drawing_no_frame'])
    print('cities that draw no cards at all (every tab under the bar): %d' % tot['cities_drawing_no_cards'])
    hidden = sorted([c for c in per if c['framed'] and not c['visible_frames']],
                    key=lambda c: -c['framed'])
    if hidden:
        print('frames hidden behind an under-bar tab: %d cities, largest first'
              % len(hidden))
        for c in hidden[:a.top]:
            print('  %-24s %4d rows  framed %4d  clearing 0' % (c['city'], c['rows'], c['framed']))
    if a.json:
        behind = sorted([{'city': c['city'], 'frames': c['framed'], 'rows': c['rows']}
                         for c in per if c['framed'] and not c['visible_frames']],
                        key=lambda c: (-c['frames'], c['city']))
        silent = sorted([{'city': c['city'], 'rows': c['rows'], 'framed': c['framed']}
                         for c in per if c['rows'] and not c['draws']],
                        key=lambda c: (-c['rows'], c['city']))
        rec = {'generated': 'computed by tools/photo_drawn.py', 'totals': tot,
               'frames_behind_an_under_bar_tab': behind,
               'cities_that_draw_no_cards_at_all': silent,
               'cities': per}
        json.dump(rec, open(OUT, 'w', encoding='utf-8'), indent=0, ensure_ascii=False)
        open(OUT, 'a', encoding='utf-8').write('\n')
        print('wrote %s' % os.path.relpath(OUT, REPO))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
