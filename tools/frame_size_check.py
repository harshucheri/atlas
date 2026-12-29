#!/usr/bin/env python3
"""The size rule for frames, checked the way it is actually meant.

    python3 tools/frame_size_check.py <city-slug> [<photo_file> ...]

The standard is a 1000 px LONG EDGE, not a 1000 px width. A portrait frame at
750x1000 is correct: forcing it to 1000 wide would upscale it or crop the place
out of the picture, and both are worse than the frame we have. So the check
looks at the long edge, and it never enlarges anything.

A frame whose source is smaller than 1000 on its long edge is REPORTED, not
resized. Upscaling invents pixels and makes a small photograph look like a bad
photograph, which is a worse lie than a smaller frame.

Exit code 1 when any frame is under 1000 on the long edge.
"""
import json, os, sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PHOTOS = os.path.join(os.path.dirname(ROOT), 'atlas-photos')


def paths_for(city):
    rows = json.load(open(os.path.join(ROOT, 'data', 'cities', f'{city}.json'), encoding='utf-8'))
    rows = rows['rows'] if isinstance(rows, dict) else rows
    return [str(r.get('photo_file') or '').strip() for r in rows if str(r.get('photo_file') or '').strip()]


def main():
    city = sys.argv[1]
    files = sys.argv[2:] or paths_for(city)
    under, missing, ok = [], [], 0
    for f in files:
        p = os.path.join(PHOTOS, f)
        if not os.path.exists(p):
            missing.append(f)
            continue
        im = Image.open(p)
        if max(im.size) < 1000:
            under.append((f, im.size))
        else:
            ok += 1
    print(f'{city}: {len(files)} frames, {ok} at a 1000 px long edge or better, '
          f'{len(under)} under it, {len(missing)} not on disk')
    for f, s in under:
        print(f'  under 1000 long edge: {f} {s[0]}x{s[1]}')
    for f in missing:
        print(f'  not on disk: {f}')
    return 1 if (under or missing) else 0


if __name__ == '__main__':
    sys.exit(main())
