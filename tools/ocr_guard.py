#!/usr/bin/env python3
"""Run district_ocr on page images, then refuse what the page cannot support.

Two checks, both cheap, both from the failures of 29 December 2026:

1. A colour is never a mark on its own. If the page's own background is
   strongly coloured - a red or pink or green panel - then the mark sampler is
   reading the panel, not an icon, and every mark it returns is discarded. Cafe
   Delhi Heights is printed on red and pink panels and came back almost entirely
   non-veg that way.

2. A deck where the parser returns far fewer rows than the pages visibly hold is
   unread, not partially read. The judgement is made on density: a page whose
   OCR text is substantial should yield at least one row per 400 characters of
   text, and a page that falls well short of that is reported rather than
   returned. Cafe Delhi Heights page 3 carries 3,364 characters of text and came
   back with five rows.

Usage: python3 ocr_guard.py page.jpg [...]
Prints JSON: {pages:[{img, rows, marks_kept, marks_dropped, background, density_ok, refused}], refused:bool}
"""
import json, subprocess, sys, tempfile, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, 'tools', 'district_ocr.py')


def background_is_coloured(path, samples=4000):
    """True when most of the page's border and body is a saturated colour."""
    from PIL import Image
    im = Image.open(path).convert('RGB')
    w, h = im.size
    px = im.load()
    step = max(1, int((w * h / samples) ** 0.5))
    n = coloured = 0
    for y in range(0, h, step):
        for x in range(0, w, step):
            r, g, b = px[x, y]
            mx, mn = max(r, g, b), min(r, g, b)
            n += 1
            if mx - mn > 60 and mx > 120:  # saturated, not white/grey/black
                coloured += 1
    return n > 0 and coloured / n > 0.5


def ocr_text_chars(path):
    r = subprocess.run(['tesseract', path, '-', '--psm', '6'], capture_output=True, text=True)
    return len(''.join(r.stdout.split()))


def main(paths):
    out = {'pages': [], 'refused': False}
    for p in paths:
        rows = []
        try:
            env = dict(os.environ, OCR_GUARD='1')
            r = subprocess.run(['python3', TOOL, p], capture_output=True, text=True, env=env)
            rows = json.loads(r.stdout)
        except Exception:
            rows = []
        coloured = background_is_coloured(p)
        dropped = 0
        if coloured:
            for row in rows:
                if row.get('mark'):
                    dropped += 1
                row['mark'] = ''
        chars = ocr_text_chars(p)
        expected = max(3, chars // 400)
        density_ok = not (chars > 800 and len(rows) < expected)
        page = {'img': os.path.basename(p), 'rows': len(rows), 'marks_kept': sum(1 for x in rows if x.get('mark')),
                'marks_dropped': dropped, 'background': 'coloured' if coloured else 'plain',
                'ocr_chars': chars, 'density_ok': density_ok, 'refused': (not density_ok),
                'rows_out': rows}
        out['pages'].append(page)
        if not density_ok:
            out['refused'] = True
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == '__main__':
    main(sys.argv[1:])
