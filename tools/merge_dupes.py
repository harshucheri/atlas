"""Merge duplicate venue rows, with the one guard no judgement may override.

A merge is refused when both rows carry a real place_id and those ids differ.
Google assigns one id per place, so two different ids are two different places -
branches of a chain, or two shops in one mall. That is the line between a branch
and a duplicate, and it does not depend on how alike the names look or how close
the coordinates are.

The rest of the rules, from the 2026-12-29 pass:
- The survivor is the row with the place_id; if both have one, the row carrying
  more content (hours, photo, area, description) survives.
- The union is carried, never dropped: hours, photo and area move to the survivor
  when only the retired row had them, and what moved is recorded per merge.
- The better name wins, and where the stored name contradicts the place (a name
  saying Sector 67 over a place URL for Sector 83) the link is right and the name
  is corrected - a different repair from a wrong link with a right name.
- The retired row is stored in full in tools/merges.json so the merge can be undone.

Usage: from another script, merge(city, [(retire_index, keep_index), ...], why).
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from place_id import place_id          # noqa: E402
from write_city import read_rows, write_rows   # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LOG = os.path.join(HERE, 'merges.json')


class MergeRefused(Exception):
    pass


def merge(city, pairs, why, renames=None, log_path=LOG):
    path = os.path.join(ROOT, 'data', 'cities', f'{city}.json')
    rows = read_rows(path)
    with open(log_path, encoding='utf-8') as f:
        log = json.load(f)
    done = []
    for retire, keep in sorted(pairs, key=lambda p: -p[0]):
        rk, rr = rows[keep], rows[retire]
        pk = place_id(rk.get('link'), rk.get('image_source'))
        pr = place_id(rr.get('link'), rr.get('image_source'))
        if pk and pr and pk != pr:
            raise MergeRefused(f'{city}: rows {keep} and {retire} carry different place_ids '
                               f'({pk} vs {pr}); two ids are two places')
        preserved = {
            'hours': bool(rr.get('hours_week')) and not bool(rk.get('hours_week')),
            'photo': bool(rr.get('photo_file')) and not bool(rk.get('photo_file')),
            'area': bool(rr.get('area')) and not bool(rk.get('area')),
        }
        if preserved['hours']:
            rk['hours_week'] = rr['hours_week']
        if preserved['photo']:
            rk['photo_file'] = rr['photo_file']
            for k in ('photo_source', 'credit', 'image_license', 'image_source'):
                if rr.get(k):
                    rk[k] = rr[k]
        if preserved['area']:
            rk['area'] = rr['area']
        if renames and keep in renames:
            rk['name'] = renames[keep]
        log['merges'].append({
            'city': city, 'retired_row_index': retire, 'retired_place_id': pr,
            'kept_row_index': keep, 'kept_name': rk['name'], 'kept_place_id': pk,
            'why': why, 'preserved': preserved, 'retired_row': rr,
        })
        done.append((rr['name'], rk['name'], preserved))
        rows.pop(retire)
    write_rows(path, rows)
    with open(log_path, 'w', encoding='utf-8') as f:
        json.dump(log, f, ensure_ascii=False, indent=1)
    return done
