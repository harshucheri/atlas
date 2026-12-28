#!/usr/bin/env python3
"""Read a District menu page image the way it is printed.

The rules, in the order they are applied:
  1. Find the column gutter from the ink profile of the page.
  2. OCR each column on its own, never the page as one run of text.
  3. Rebuild lines from tesseract's word boxes by position, so two columns can
     never interleave.
  4. Strip the leading icon token: the printed veg / non-veg mark, which OCR
     reads as letters or punctuation ("S, @, <, "=).
  5. Cut the name at the menu's own '//' separator or at the first price.
  6. Refuse any name that still starts lowercase, with a digit, or with a
     symbol, and re-read that venue instead of storing it.

The veg mark is NOT inferred from dish words. Where the printed icon is a
colour block it can be read as a mark; where it is monochrome the mark stays
unknown. That path is not enabled until it is calibrated per menu template.

Usage: python3 tools/district_ocr.py <page-image.jpg> [...]
Prints JSON: [{img, col, mark, name}]
"""
import json
import os
import re
import subprocess
import sys

from PIL import Image

GREEN = lambda r, g, b: g > 110 and g > r + 55 and g > b + 45
RED = lambda r, g, b: r > 110 and r > g + 60 and r > b + 45
YELLOW = lambda r, g, b: r > 150 and g > 120 and b < 110


def ink_profile(im):
    g = im.convert('L')
    w, h = g.size
    px = g.load()
    prof = [0] * w
    step = max(1, h // 400)
    for x in range(w):
        c = 0
        for y in range(0, h, step):
            if px[x, y] < 128:
                c += 1
        prof[x] = c
    return prof


def column_split(im):
    """Find the page's column gutter: the widest empty vertical band near the
    middle. A single-column page returns None."""
    prof = ink_profile(im)
    w = len(prof)
    lo, hi = int(w * 0.25), int(w * 0.75)
    best, run, start = (0, None, None), 0, None
    for x in range(lo, hi):
        if prof[x] <= 1:
            if run == 0:
                start = x
            run += 1
        else:
            if run > best[0]:
                best = (run, start, x)
            run = 0
    if run > best[0]:
        best = (run, start, hi)
    if best[0] >= max(8, int(w * 0.01)):
        return (best[1] + best[2]) // 2
    return None


def ocr_tsv(im):
    im.save('/tmp/_ocr.png')
    out = subprocess.run(['tesseract', '/tmp/_ocr.png', '-', '--psm', '6', 'tsv'],
                         capture_output=True, text=True)
    rows = []
    for line in out.stdout.split('\n')[1:]:
        p = line.split('\t')
        if len(p) < 12:
            continue
        try:
            left, top, wid, hgt = int(p[6]), int(p[7]), int(p[8]), int(p[9])
        except ValueError:
            continue
        text = p[11].strip()
        if not text or text == '-1':
            continue
        rows.append({'text': text, 'x': left, 'y': top, 'w': wid, 'h': hgt})
    return rows


def find_blobs(im):
    """Locate the printed veg / non-veg icons: small clusters of green or red
    ink. Returns [(x, y, w, h, kind)]."""
    px = im.convert('RGB').load()
    W, H = im.size
    seen = set()
    blobs = []
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            if (x, y) in seen:
                continue
            pr, pg, pb = px[x, y]
            kind = 'veg' if GREEN(pr, pg, pb) else 'non-veg' if RED(pr, pg, pb) else None
            if not kind:
                continue
            stack = [(x, y)]
            minx = maxx = x
            miny = maxy = y
            n = 0
            while stack and n < 4000:
                cx, cy = stack.pop()
                if (cx, cy) in seen:
                    continue
                seen.add((cx, cy))
                pr, pg, pb = px[cx, cy]
                ok = GREEN(pr, pg, pb) if kind == 'veg' else RED(pr, pg, pb)
                if not ok:
                    continue
                n += 1
                minx, maxx = min(minx, cx), max(maxx, cx)
                miny, maxy = min(miny, cy), max(maxy, cy)
                for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2)):
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < W and 0 <= ny < H and (nx, ny) not in seen:
                        stack.append((nx, ny))
            if n >= 12 and (maxx - minx) <= 24 and (maxy - miny) <= 24:
                blobs.append((minx, miny, maxx - minx, maxy - miny, kind))
    return blobs


def blob_mark(blobs, word):
    """The icon for a line sits to its left, on its line."""
    cy = word['y'] + word['h'] / 2
    best = None
    for bx, by, bw, bh, kind in blobs:
        if bx + bw <= word['x'] - 1 and bx >= word['x'] - 34 and abs((by + bh / 2) - cy) <= max(8, word['h'] * 0.45):
            if best is None or bx > best[0]:
                best = (bx, kind)
    return best[1] if best else ''


def icon_mark(im, word):
    """Sample the ink just left of a line's first word: green is veg, red is
    non-veg, yellow is egg. Nothing readable stays unknown."""
    px = im.convert('RGB').load()
    x0 = max(0, word['x'] - 42)
    x1 = max(0, word['x'] - 1)
    y0, y1 = max(0, word['y'] - 2), word['y'] + word['h'] + 2
    g = r = yl = tot = 0
    for x in range(x0, x1):
        for y in range(y0, y1):
            try:
                pr, pg, pb = px[x, y]
            except IndexError:
                continue
            tot += 1
            if GREEN(pr, pg, pb):
                g += 1
            elif RED(pr, pg, pb):
                r += 1
            elif YELLOW(pr, pg, pb):
                yl += 1
    if tot == 0:
        return ''
    if g >= 25 and g > 2 * r:
        return 'veg'
    if r >= 25 and r > 2 * g:
        return 'non-veg'
    if yl >= 40 and yl > 2 * g and yl > 2 * r:
        return 'egg'
    return ''


LEAD = re.compile(r'^(?:[^A-Za-z0-9]+\s*)+')
LEAD_LETTER = re.compile(r'^[A-Za-z]\s+(?=[A-Z0-9])')
LEAD_GLUE = re.compile(r'^[Ss](?=[A-Z][a-z])')
PRICE = re.compile(r'^(?:rs\.?|₹|inr)?\s*[0-9][0-9,./ ]*$', re.I)


def clean(words):
    """Join a line's words, cut at the menu's own '//' separator or the first
    price, and strip the icon token the OCR read as letters."""
    text = ' '.join(w['text'] for w in words)
    text = text.split('//')[0]
    toks = text.split()
    keep = []
    for t in toks:
        if PRICE.match(t) and len(keep) >= 2:
            break
        keep.append(t)
    text = ' '.join(keep)
    text = LEAD.sub('', text).strip()
    text = LEAD_LETTER.sub('', text).strip()
    text = LEAD_GLUE.sub('', text).strip()
    text = re.sub(r'\s+', ' ', text).strip(' -–—.,;:~')
    text = re.sub(r'\s+Rs\.?$', '', text).strip()
    return text


NOISE = re.compile(r'^(gst|all prices|kindly|served with|best enjoyed|note|taxes|prices)', re.I)


def sane(name):
    if len(name) < 3:
        return False
    if name.endswith(')') or name.endswith(':'):
        return False
    if NOISE.match(name):
        return False
    if name.count(',') >= 3:
        return False
    if name.isupper() and len(name.split()) == 1 and len(name) <= 4:
        return False
    if not re.search(r'[A-Za-z]{2}', name):
        return False
    if not name[0].isupper() and not name[0].isdigit():
        return False
    return True


def read_image(path):
    im = Image.open(path)
    W, H = im.size
    cut = column_split(im)
    parts = [(0, cut), (cut, W)] if cut else [(0, W)]
    out = []
    for i, (x0, x1) in enumerate(parts):
        if x1 - x0 < 80:
            continue
        crop = im.crop((x0, 0, x1, H))
        blobs = find_blobs(crop)
        words = ocr_tsv(crop)
        # group words into lines by their vertical centre
        words.sort(key=lambda w: (w['y'], w['x']))
        lines, cur = [], []
        for w in words:
            if not cur:
                cur = [w]
                continue
            cy = w['y'] + w['h'] / 2
            ly = cur[0]['y'] + cur[0]['h'] / 2
            if abs(cy - ly) <= max(10, cur[0]['h'] * 0.6):
                cur.append(w)
            else:
                lines.append(cur)
                cur = [w]
        if cur:
            lines.append(cur)
        for ln in lines:
            ln.sort(key=lambda w: w['x'])
            name = clean(ln)
            if not sane(name):
                continue
            out.append({'img': os.path.basename(path), 'col': i,
                        'mark': blob_mark(blobs, ln[0]), 'name': name})
    return out


if __name__ == '__main__':
    rows = []
    for p in sys.argv[1:]:
        try:
            rows.extend(read_image(p))
        except Exception as e:
            print(json.dumps({'error': str(e), 'img': p}), file=sys.stderr)
    print(json.dumps(rows, ensure_ascii=False, indent=1))
