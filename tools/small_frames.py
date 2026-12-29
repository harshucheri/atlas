#!/usr/bin/env python3
"""Measure the long edge of a harvest and name the frames under 1000.

29 Dec: the standard is the long edge, not the width. A frame whose source is
smaller than 1000 on the long edge ships at its own size and is reported rather
than enlarged, so this prints the ones to report.

Two harvests produce small frames and they are different problems:

  the 512 default   the image id was captured without a size suffix, so Google
                    served 512 px for every frame. Kochi's first build was this,
                    and re-fetching with =w1600-h1200-k-no got 1200 or 1600.
  a small native    the place page's own largest image is small. Nothing to
                    re-fetch; it ships at its size.

Usage:
  tools/small_frames.py /downloads/<city>-photos-<hash>.zip
  tools/small_frames.py /tmp/atlas-photos/photos/<city>
"""
import collections
import os
import sys
import zipfile

from PIL import Image

LIMIT = 1000


def walk(target):
    if os.path.isdir(target):
        for root, _, files in os.walk(target):
            for f in sorted(files):
                if f.lower().endswith(('.webp', '.jpg', '.jpeg', '.png', '.avif')):
                    yield os.path.join(root, f), None
    else:
        with zipfile.ZipFile(target) as zf:
            for name in sorted(zf.namelist()):
                if name.lower().endswith(('.webp', '.jpg', '.jpeg', '.png', '.avif')):
                    yield name, zf


def size_of(path, zf):
    if zf is None:
        with Image.open(path) as im:
            return im.size
    with zf.open(path) as fh:
        with Image.open(fh) as im:
            return im.size


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    target = sys.argv[1]
    small = []
    dist = collections.Counter()
    total = 0
    for path, zf in walk(target):
        try:
            w, h = size_of(path, zf)
        except Exception as exc:
            print('UNREADABLE %s - %s' % (path, exc), file=sys.stderr)
            continue
        total += 1
        long_edge = max(w, h)
        dist[long_edge] += 1
        if long_edge < LIMIT:
            small.append((os.path.basename(path), w, h, long_edge))
    print('%s: %d frames, %d under %d on the long edge' % (target, total, len(small), LIMIT))
    print('long edges: %s' % sorted(dist.items()))
    for name, w, h, le in sorted(small, key=lambda x: x[3]):
        print('  SMALL %s %dx%d long edge %d' % (name, w, h, le))
    return 0


if __name__ == '__main__':
    sys.exit(main())
