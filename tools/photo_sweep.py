#!/usr/bin/env python3
"""Delete photo-repo frames that nothing references - and only those.

Two guards, both learned the hard way:

  1. PATCH-AWARE. A frame referenced by any patch JSON sitting in the patches
     directory is referenced, whether or not that patch has been applied yet.
     On 2026-12-28 a sweep deleted 3,902 frames that 61 delivered-but-unapplied
     patches pointed at, because the sweep only looked at the city files.

  2. AGE GUARD. Nothing in the photo repo younger than 48 hours is deleted at
     all. A slow patch cannot lose its frames to a sweep that ran first.

Usage:
  python3 tools/photo_sweep.py --photos /tmp/atlas-photos --cities /tmp/atlas-local/data/cities \
      --patches /downloads [--apply]

Without --apply it prints what it would delete and deletes nothing.
"""
import argparse
import json
import os
import re
import sys
import time

PATH_RE = re.compile(r'photos/[A-Za-z0-9._/\-]+\.(?:webp|jpe?g|png|avif)', re.I)


def referenced_from_cities(cities_dir):
    refs = set()
    for name in os.listdir(cities_dir):
        if not name.endswith('.json'):
            continue
        try:
            rows = json.load(open(os.path.join(cities_dir, name)))
        except Exception:
            continue
        if not isinstance(rows, list):
            continue
        for r in rows:
            if not isinstance(r, dict):
                continue
            pf = r.get('photo_file')
            if pf:
                refs.add(str(pf))
            for u in (r.get('imgs') or []):
                if isinstance(u, str) and u.startswith('photos/'):
                    refs.add(u)
            for h in (r.get('photos') or []):
                if isinstance(h, str) and h.startswith('photos/'):
                    refs.add(h)
    return refs


def referenced_from_patches(patches_dir):
    """Any photos/... path appearing anywhere in a patch JSON counts. Applied or
    not, delivered means referenced."""
    refs = set()
    for name in os.listdir(patches_dir):
        if not name.endswith('.json'):
            continue
        p = os.path.join(patches_dir, name)
        try:
            text = open(p, encoding='utf-8', errors='replace').read()
        except Exception:
            continue
        if 'photos/' in text:
            refs.update(PATH_RE.findall(text))
    return refs


def sweep(photos_dir, refs, min_age_hours, apply):
    now = time.time()
    total = deleted = young = 0
    for root, _, files in os.walk(os.path.join(photos_dir, 'photos')):
        for f in files:
            if not f.lower().endswith(('.webp', '.jpg', '.jpeg', '.png', '.avif')):
                continue
            total += 1
            full = os.path.join(root, f)
            rel = os.path.relpath(full, photos_dir)
            if rel in refs:
                continue
            if now - os.path.getmtime(full) < min_age_hours * 3600:
                young += 1
                continue
            if apply:
                os.remove(full)
            deleted += 1
    return total, deleted, young


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--photos', required=True)
    ap.add_argument('--cities', required=True)
    ap.add_argument('--patches', required=True)
    ap.add_argument('--min-age-hours', type=float, default=48)
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()

    city_refs = referenced_from_cities(a.cities)
    patch_refs = referenced_from_patches(a.patches)
    refs = city_refs | patch_refs
    total, deleted, young = sweep(a.photos, refs, a.min_age_hours, a.apply)
    print(json.dumps({
        'frames_total': total,
        'referenced_by_cities': len(city_refs),
        'referenced_by_patches_only': len(patch_refs - city_refs),
        'skipped_younger_than_hours': a.min_age_hours,
        'skipped_young': young,
        'unreferenced': deleted,
        'applied': bool(a.apply),
    }, indent=1))
    if not a.apply:
        print('dry run: nothing deleted', file=sys.stderr)
