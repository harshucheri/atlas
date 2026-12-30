#!/usr/bin/env python3
"""Refuse a photo whose top edge is a baked-in annotation band.

30 Dec: the lane's review sheets carry a "BUILT <name> 750x1000" label strip across the
top, and one review copy measured 750x1022 - a 750x1000 frame with the strip baked on.
That defect passes every other check we run: the file exists, its bytes are healthy, the
photograph is the right venue. It survives photo_refs_gate, a contact sheet and a look at
full size, because the eye reads the photograph and not the twenty pixels above it.

The signature is not "dark pixels at the top". It is a strip that ends on a row which is
one flat colour from edge to edge, sitting directly above a photographic row, with the
same flat colour behind the text above it. A photograph almost never produces a perfectly
uniform full-width row at its top edge, and never one that is followed immediately by a
row with real detail.

Two signals, one failure:
  band    a flat full-width row at the top with flat rows above it and a photographic row
          below. This fails the file.
  height  a 4:3 or 3:4 frame whose height carries an extra 6 to 80 pixels over the exact
          ratio, which is what a strip adds. This is reported and does not fail the file,
          because a legitimate crop can land there.

Usage:
  tools/photo_band_gate.py --dir /tmp/atlas-photos/photos/toledo
  tools/photo_band_gate.py --files a.webp b.webp --json /tmp/band.json
  tools/photo_band_gate.py --dir DIR --quiet

Exit 1 if any file carries a band, 2 if a file cannot be read. The band test was checked
against a positive control (a frame with a label strip pasted on) and against every frame
already shipped in playa, malmo, cancun, sibiu, timisoara and gothenburg before it was
trusted; see the commit that added it.
"""
import argparse
import json
import os
import sys

import numpy as np
from PIL import Image

MIN_BAND_PX = 5
MAX_BAND_PX = 200
UNIFORM_TOLERANCE = 3
UNIFORM_FRACTION = 0.995
BAND_CONTRAST = 12.0
BAND_MAX_WIDTH_FRACTION = 0.06
BAND_REPORT_WIDTH_FRACTION = 0.15
BAND_BACKGROUND_FRACTION = 0.70


def analyse(path):
    im = Image.open(path).convert('L')
    w, h = im.size
    a = np.asarray(im, dtype=np.int16)
    row_std = a.std(axis=1)
    row_mean = a.mean(axis=1)
    limit = min(MAX_BAND_PX, max(MIN_BAND_PX + 1, h // 4))
    hit = None
    suspect = None
    for k in range(MIN_BAND_PX, limit):
        last = a[k - 1]
        med_last = np.median(last)
        if np.mean(np.abs(last - med_last) <= UNIFORM_TOLERANCE) < UNIFORM_FRACTION:
            continue          # the strip does not end on a flat edge, so it is not a band
        # A label band is a thin strip. Measured on the positives and on the first false
        # positive: the three label bands are 17, 18 and 18 px on 750-1000px frames, which is
        # 1.7-2.4% of the width; the frame that tripped it wrongly (a venue's own white awning)
        # is 125px, 12.5% of its width. Height separates them, and the numbers are measured
        # rather than assumed - a gate that fires on awnings, skies and white walls gets
        # overridden until the override means nothing.
        #
        # The band between the two is a report, not a failure. Four images is thin evidence, so
        # a strip that falls in the gap - tall for a label, short for an awning - is printed with
        # its measurements and allowed to ship. A real band there shows up in the log of every
        # delivery it passes through, which is where widening the rule would get its evidence.
        _frac = k / float(w)
        if _frac > BAND_REPORT_WIDTH_FRACTION:
            continue
        if _frac > BAND_MAX_WIDTH_FRACTION:
            _suspect = {'band_px': k, 'width_fraction': round(_frac, 4),
                        'band_colour': int(np.median(a[:k])),
                        'band_pixel_std': round(float(a[:k].std()), 1)}
            if suspect is None:
                suspect = _suspect
            continue
        below = a[k:k + 40]
        if abs(float(np.median(below)) - float(np.median(a[:k]))) < BAND_CONTRAST:
            continue          # the strip is the same tone as the photograph, so not a label
        band = a[:k]
        med = np.median(band)
        near = float(np.mean(np.abs(band - med) <= UNIFORM_TOLERANCE))
        if near < BAND_BACKGROUND_FRACTION:
            continue          # the background behind the text is not one flat colour
        if float(band.std()) < 5.0:
            continue          # a blank strip with nothing printed on it is not a label
        hit = {'band_px': k, 'band_colour': int(med),
               'band_background_fraction': round(near, 3),
               'band_pixel_std': round(float(band.std()), 1),
               'edge_row_uniform_fraction': round(float(np.mean(np.abs(last - med_last) <= UNIFORM_TOLERANCE)), 4),
               'contrast_below': round(abs(float(np.median(below)) - float(np.median(a[:k]))), 1)}
        break
    extra = None
    for ratio in (4 / 3, 3 / 4):
        exact = int(round(w * ratio))
        over = h - exact
        if 6 <= over <= 40 and (w in (750, 1000, 1500, 2000) or h in (750, 1000, 1500)):
            top = a[:over]
            med = np.median(top)
            if float(np.mean(np.abs(top - med) <= UNIFORM_TOLERANCE)) >= 0.97:
                extra = {'expected_h': exact, 'actual_h': h, 'extra_px': over}
            break
    return {'file': path, 'w': w, 'h': h, 'band': hit, 'suspect': suspect, 'height_suspect': extra}


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir')
    ap.add_argument('--files', nargs='*')
    ap.add_argument('--json')
    ap.add_argument('--quiet', action='store_true')
    a = ap.parse_args(argv[1:])
    files = list(a.files or [])
    if a.dir:
        for root, _, names in os.walk(a.dir):
            for n in sorted(names):
                if n.lower().endswith(('.webp', '.jpg', '.jpeg', '.png')):
                    files.append(os.path.join(root, n))
    if not files:
        print('REFUSING: no files to check', file=sys.stderr)
        return 2
    bands, heights, suspects = [], [], []
    for f in files:
        try:
            r = analyse(f)
        except Exception as exc:
            print('REFUSING: cannot read %s: %s' % (f, exc), file=sys.stderr)
            return 2
        if r['band']:
            bands.append(r)
        else:
            if r.get('suspect'):
                suspects.append(r)
            if r['height_suspect']:
                heights.append(r)
    if not a.quiet:
        print('%d file(s) checked, %d carry an annotation band, %d in the report zone, '
              '%d carry a height a strip would explain'
              % (len(files), len(bands), len(suspects), len(heights)))
        for r in bands:
            print('  BAND %s (%dx%d) %s' % (r['file'], r['w'], r['h'], json.dumps(r['band'])))
        for r in suspects:
            print('  SUSPECT %s (%dx%d) %s' % (r['file'], r['w'], r['h'], json.dumps(r['suspect'])))
        for r in heights:
            print('  HEIGHT %s (%dx%d) %s' % (r['file'], r['w'], r['h'], json.dumps(r['height_suspect'])))
    if a.json:
        open(a.json, 'w', encoding='utf-8').write(
            json.dumps({'checked': len(files), 'bands': bands, 'suspects': suspects, 'heights': heights},
                       indent=1) + '\n')
    return 1 if bands else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
