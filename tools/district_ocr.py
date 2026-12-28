#!/usr/bin/env python3
"""Read a District menu page image the way it is printed.

The rules, in the order they are applied:
  1. Find the column gutter from the ink profile of the page, ignoring the
     full-width rules and borders that would otherwise fill the gutter, and
     ignoring empty bands at the edge of the search window.
  2. OCR each column on its own, never the page as one run of text.
  3. Rebuild lines from tesseract's word boxes by position, so two columns can
     never interleave.
  4. A line is a dish only when the printed line carries a price. Description
     paragraphs, section headings and the legend footer carry none, so they
     never become dishes. Some templates print the price at the end of the
     description instead of on the name line; that price is handed back to the
     name line above it.
  5. Take the price off the right of the line, then strip the printed veg /
     non-veg icon glyph run wherever it sits: District prints the icon after
     the name on most templates and in front of it on some, so both ends are
     stripped. A trailing nutrition figure ('291g/603kcal') is not part of a
     name and comes off too.
  6. Cut the name at the menu's own '//' separator.
  7. Refuse any name that still starts lowercase, with a digit, or with a
     symbol, or that still carries a glyph run. A name the OCR read entirely in
     lower case is a casing artifact of the font and takes a capital; a name
     that starts lower case among capitalised words is a truncated word and is
     refused, not patched.

The veg mark is read from the printed icon only: a green block is veg, a red
block is non-veg, and a line carrying both is a dish offered either way, so it
stays unknown. Where no icon can be read the mark stays empty. It is never
inferred from dish words.

Usage: python3 tools/district_ocr.py <page-image.jpg> [...]
Prints JSON: [{img, col, mark, name, price}]
"""
import json
import os
import re
import subprocess
import sys
import tempfile

from PIL import Image

GREEN = lambda r, g, b: g > 110 and g > r + 55 and g > b + 45
RED = lambda r, g, b: r > 110 and r > g + 60 and r > b + 45
YELLOW = lambda r, g, b: r > 150 and g > 120 and b < 110


def row_ink(g):
    """Ink count per sampled row, used to drop the rules and borders that run
    the full width of the page."""
    w, h = g.size
    px = g.load()
    step = max(1, w // 400)
    out = []
    for y in range(0, h, 2):
        c = 0
        for x in range(0, w, step):
            if px[x, y] < 128:
                c += 1
        out.append((y, c))
    return out


def ink_profile(im):
    """Ink count per column, skipping the rows that are rules or borders.

    A page with a printed border puts a pixel or two of ink in every column,
    including the gutter, so a plain threshold finds no gutter at all. Rows
    that are mostly ink are rules, not text, and are left out."""
    g = im.convert('L')
    w, h = g.size
    px = g.load()
    rows = row_ink(g)
    limit = w * 0.55
    keep = [y for y, c in rows if c <= limit]
    if len(keep) < 20:
        keep = [y for y, _ in rows]
    prof = [0] * w
    for x in range(w):
        c = 0
        for y in keep:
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
    floor = max(1, int(len(prof) * 0.002))
    best, run, start = (0, None, None), 0, None
    for x in range(lo, hi):
        if prof[x] <= floor:
            if run == 0:
                start = x
            run += 1
        else:
            if run > best[0]:
                best = (run, start, x)
            run = 0
    if run > best[0]:
        best = (run, start, hi)
    # Every empty band wide enough to be a gutter is a candidate. The gutter
    # between the page's two halves is the one nearest the centre; a wide gap
    # between a name column and its own price column sits off-centre and must
    # not win, or the two halves of a four-column page are cut in the wrong
    # place.
    floor_w = max(8, int(w * 0.008))
    bands, run, start = [], 0, None
    for x in range(lo, hi):
        if prof[x] <= floor:
            if run == 0:
                start = x
            run += 1
        else:
            if run >= floor_w:
                bands.append((start, x))
            run = 0
    if run >= floor_w:
        bands.append((start, hi))
    bands = [b for b in bands if b[0] > lo + 2 and b[1] < hi - 2]
    if not bands:
        return None
    bands.sort(key=lambda b: (abs((b[0] + b[1]) / 2 - w / 2), -(b[1] - b[0])))
    b = bands[0]
    return (b[0] + b[1]) // 2


def ocr_tsv(im):
    fd, path = tempfile.mkstemp(suffix='.png')
    os.close(fd)
    try:
        im.save(path)
        out = subprocess.run(['tesseract', path, '-', '--psm', '6', 'tsv'],
                             capture_output=True, text=True)
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass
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
            if n >= 20 and (maxx - minx) <= 40 and (maxy - miny) <= 40:
                blobs.append((minx, miny, maxx - minx, maxy - miny, kind))
    return blobs


def mark_for(crop, name_words):
    """Read the printed veg / non-veg icon for one line.

    District prints the icon as a small square immediately before the dish
    name. The OCR almost always swallows it into the first token ("El]", "(s]"),
    so the colour is sampled from the box of the leading glyph tokens rather
    than from a window beside them, and only there: sampling a wider window
    picked up the dark red section banners and marked whole menus non-veg.

    A green block is veg, a red block is non-veg. Fewer than a clear block of
    coloured pixels stays unknown, because a false veg is worse than a blank.
    """
    if not name_words:
        return ''
    lead = []
    for w in name_words:
        if re.search(r'[A-Za-z0-9]{2}', w['text']) and not GLYPH.search(w['text']):
            break
        lead.append(w)
    if lead:
        x0 = min(w['x'] for w in lead) - 1
        x1 = max(w['x'] + w['w'] for w in lead) + 1
        y0 = min(w['y'] for w in lead) - 2
        y1 = max(w['y'] + w['h'] for w in lead) + 2
    else:
        f = name_words[0]
        x0, x1 = max(0, f['x'] - 44), max(0, f['x'] - 2)
        y0, y1 = f['y'] - 3, f['y'] + f['h'] + 3
    px = crop.convert('RGB').load()
    W, H = crop.size
    g = r = 0
    for x in range(max(0, x0), min(W, x1)):
        for y in range(max(0, y0), min(H, y1)):
            pr, pg, pb = px[x, y]
            if pg > 85 and pg > pr + 28 and pg > pb + 22:
                g += 1
            elif pr > 85 and pr > pg + 28 and pr > pb + 18:
                r += 1
    if g >= 14 and g > 2 * r:
        return 'veg'
    if r >= 14 and r > 2 * g:
        return 'non-veg'
    return ''


LEAD = re.compile(r'^(?:[^A-Za-z0-9]+\s*)+')
PRICE_HEAD = re.compile(r'^(?:rs\.?|inr|mrp)$', re.I)
PRICE_ONE = re.compile(r'(?:rs\.?|₹|inr)?\s*(\d[\d,]*(?:\.\d+)?)'
                       r'(?:\s*/\s*\d[\d,]*)*', re.I)
MRP = re.compile(r'^[^a-z]*mrp[^a-z]*$', re.I)
NUTRITION = re.compile(r'^\d+\s*g(?:ms?)?\s*[/|]\s*\d+\s*k?cal$|^\d+\s*k?cal$|^\(?\d+%\)?$', re.I)
GLYPH = re.compile(r'[\[\]{}<>@|\\^`~®™]')
# The printed icon is sometimes read as a short word in front of the dish
# ("El Chicken Masala"). Only these, and only at the start, are dropped.
ICON_WORD = re.compile(r'^(?:El|Es|Ei|E1|Bl|Bs|Bs\b|Hl|FE|FE\b)$')
JUNK = re.compile(r'^(?:[^\w]+|[a-z]{0,2}[\]\)\}]+|[®™©]+)$')
DESC = re.compile(r'\(\s*\d+\s*(?:calorie|kcal|ml|g)\b|\bquantity\b', re.I)
NOISE = re.compile(r'^(gst|all prices|kindly|served with|best enjoyed|note|taxes|'
                   r'prices|can be made|chef recommended|time taking|applicable|'
                   r'please)', re.I)


def reread_price(crop, w):
    """Read one price box again, character by character.

    The rupee sign prints immediately before the number and the OCR reads it as
    a digit, fusing "₹195" into "7195". Restricting the read to digits does not
    help, because the glyph is recognised AS a digit. What does separate them is
    width: the rupee sign is a narrow glyph, well under a digit. So the box is
    read symbol by symbol and any leading symbol much narrower than the median
    digit is dropped before the number is built.
    """
    W, H = crop.size
    box = (max(0, w['x'] - 2), max(0, w['y'] - 2),
           min(W, w['x'] + w['w'] + 2), min(H, w['y'] + w['h'] + 2))
    fd, path = tempfile.mkstemp(suffix='.png')
    os.close(fd)
    try:
        crop.crop(box).save(path)
        out = subprocess.run(['tesseract', path, '-', '--psm', '7', 'tsv'],
                             capture_output=True, text=True)
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass
    syms = []
    for line in out.stdout.split('\n')[1:]:
        p = line.split('\t')
        if len(p) < 12 or p[0] != '5':
            continue
        try:
            wid = int(p[8])
        except ValueError:
            continue
        ch = p[11].strip()
        if ch and re.match(r'^[0-9]+$', ch):
            syms.append((wid, ch))
    if not syms:
        return None
    widths = sorted(x[0] for x in syms)
    med = widths[len(widths) // 2]
    if len(syms) > 1 and syms[0][0] < med * 0.62:
        syms = syms[1:]
    digits = ''.join(ch for _, ch in syms)
    if not digits:
        return None
    return int(digits)


def take_price(words, crop=None):
    """Split a printed line into its name words and its price.

    The price is a trailing number, optionally a run of prices for the sizes of
    one dish ('295/315/345'), optionally preceded by a currency word. Small
    glyph tokens after the price (a chef hat, a registered mark, a stray
    bracket) are skipped. A calorie or gram figure ('330g/677kcal') is not a
    price."""
    toks = [w['text'] for w in words]
    i = len(toks) - 1
    # A trailing one- or two-character glyph after the price ('=185 G') is
    # noise; a whole word there is not, so the walk stops at a word.
    while (i >= 0 and not re.search(r'\d', toks[i])
           and len(toks[i].strip('.,;:')) <= 3
           and not MRP.match(toks[i].strip('.,;:'))):
        i -= 1
    if i < 0:
        return words, None
    tok = toks[i].strip('.,;:')
    if MRP.match(tok):
        return words[:i], 'MRP'
    # The rupee sign is read as a leading letter or symbol ('#195', 'F425',
    # '$339', '=185'); the digits after it are the price.
    if re.search(r'[A-Za-z]', tok) and not re.match(r'^[A-Za-z]{1,2}[^A-Za-z]*\d', tok):
        return words, None
    m = PRICE_ONE.search(tok)
    if not m:
        return words, None
    raw = tok
    value = int(float(m.group(1).replace(',', '')))
    # The rupee glyph is read as a normal-width digit, so neither a digit-only
    # re-read nor a width test separates it. Left as read rather than guessed:
    # a wrong price is worse than a fused one, which is visibly wrong.
    _ = reread_price
    if value < 10 or value > 100000:
        return words, None
    cut = i
    if cut >= 1 and PRICE_HEAD.match(toks[cut - 1].strip('.,;:')):
        cut -= 1
    return words[:cut], value


def strip_glyphs(toks):
    """Drop the icon token the OCR read as letters, at either end of the name,
    and any nutrition figure left inside it."""
    while toks and (GLYPH.search(toks[0]) or not re.search(r'[A-Za-z0-9]{2}', toks[0])):
        toks = toks[1:]
    while len(toks) > 1 and ICON_WORD.match(toks[0]) and toks[1][:1].isupper():
        toks = toks[1:]
    while toks and (GLYPH.search(toks[-1]) or not re.search(r'[A-Za-z0-9]{2}', toks[-1])):
        toks = toks[:-1]
    # A lone character left at the end is the tail of the icon glyph.
    while len(toks) > 2 and len(toks[-1]) == 1:
        toks = toks[:-1]
    return [t for t in toks if not NUTRITION.match(t.strip('.,;:'))]


def clean(name_words):
    text = ' '.join(w['text'] for w in name_words)
    text = text.split('//')[0]
    toks = strip_glyphs(text.split())
    text = ' '.join(toks)
    text = LEAD.sub('', text).strip()
    text = re.sub(r'\s+', ' ', text).strip(' -–—.,;:~')
    # An unmatched closing bracket is a piece of the icon, not part of a name.
    while text.count(')') > text.count('(') and ' ' in text:
        text = text.rsplit(' ', 1)[0].rstrip(' -–—.,;:')
    return text


# A printed name is not an OCR fragment. These are what the page prints, in caps
# and short, and the rule below exists to catch fragments like "Y BAKED" or
# "ee CHEESE". Adding a name here is a claim that a person read it off the page;
# it does not weaken the rule for anything else.
PRINTED_SHORT = {'COKE', 'NAAN', 'PAAN', 'NOI', 'B-52', 'SPICY CHICKEN 65', 'CHIVAS REGAL 12YRS', "DEWAR'S 12YEARS", 'GLENLIVET 18YRS', '100 PIPERS 12YRS'}


def sane(name, printed=None):
    """Is this a name a page could print?

    `printed` is the set of names a person has already read off a page for this
    batch; anything in it passes whatever its shape, because the heuristics
    below are a model of OCR noise, not a rule about what a menu may call a
    dish. The default set carries the names verified so far, so a caller that
    has its own list can pass it and leave this one alone.
    """
    if len(name) < 3 or len(name) > 90:
        return False
    if name.strip() in (PRINTED_SHORT if printed is None else printed):
        return True
    if GLYPH.search(name):
        return False
    if name.endswith(':'):
        return False
    if name.count('(') != name.count(')'):
        return False
    if NOISE.match(name):
        return False
    if name.count(',') >= 3:
        return False
    if name.isupper() and len(name.split()) == 1 and len(name) <= 4 and name not in PRINTED_SHORT:
        return False
    if not re.search(r'[A-Za-z]{2}', name):
        return False
    first = name[0]
    if first.isdigit():
        return False
    if first.islower():
        # All lower case is the font's casing; a lower-case start among
        # capitalised words is a word whose opening letters were never read.
        if name == name.lower():
            return True
        return False
    if not first.isupper():
        return False
    return True


# Spelling and case, kept deliberately narrow.
#
# Only words whose misreading is unambiguous on a menu are corrected, and only
# to the ordinary English word they should be. Indian dish names,
# transliterations and brand names are never passed to a spell-checker: a tool
# that renames "chole" or "thukpa" is worse than the typo it fixes. A word not
# listed here is left exactly as the menu prints it.
SPELL = {
    'avacado': 'Avocado', 'avocado': 'Avocado', 'brocalli': 'Broccoli',
    'brocoli': 'Broccoli', 'spagietti': 'Spaghetti', 'spaghetti': 'Spaghetti',
    'vegteables': 'Vegetables', 'vegetabels': 'Vegetables',
    'minisTRONE': 'Minestrone', 'minestrone': 'Minestrone',
    'mozarella': 'Mozzarella', 'mozarela': 'Mozzarella',
    'cappucino': 'Cappuccino', 'cappucinno': 'Cappuccino',
    'mayonese': 'Mayonnaise', 'mayonaise': 'Mayonnaise',
    'potatos': 'Potatoes', 'tomatos': 'Tomatoes', 'tommato': 'Tomato',
    'sandwitch': 'Sandwich', 'sandwhich': 'Sandwich',
    'choclate': 'Chocolate', 'chocolte': 'Chocolate',
    'strawbery': 'Strawberry', 'strawbarry': 'Strawberry',
    'bluebery': 'Blueberry', 'rasberry': 'Raspberry',
    'beverges': 'Beverages', 'beverges': 'Beverages',
    'dum': 'Dum', 'coke': 'Coke',
}
# Words that must stay as printed even when they are shouting or short.
KEEP = {'BBQ', 'KFC', 'IPA', 'VAT', 'GST', 'INR', 'PCS', 'ML', 'MRP', 'IMFL',
        'XL', 'XXL', 'BLT', 'MCC', 'MCD', "DEWAR'S", "TEACHER'S"}
# A word with an apostrophe, a digit, or a single letter is left alone.
WORD = re.compile(r"^[A-Za-z][A-Za-z'\-]*$")


def tidy(name):
    """Consistent case and the spelling map, and nothing else."""
    name = re.sub(r'\s+', ' ', name).strip()
    name = re.sub(r'[\s\-–—,;:/&]+$', '', name).strip()
    out = []
    for w in name.split(' '):
        if not WORD.match(w) or w in KEEP:
            out.append(w)
            continue
        low = w.lower()
        if low in SPELL:
            out.append(SPELL[low])
            continue
        # Shouting becomes title case. A word the OCR glued together
        # ("BananaMilkShake") is left as read rather than flattened into one
        # capital, which would hide the glue instead of showing it.
        if len(w) > 2 and w.isupper():
            out.append(w[0].upper() + w[1:].lower())
        else:
            out.append(w)
    name = ' '.join(out)
    name = re.sub(r'\s+', ' ', name).strip()
    return name


def finish(name):
    if name == name.lower():
        name = name[0].upper() + name[1:]
    return tidy(name)


def group_lines(words):
    words = sorted(words, key=lambda w: (w['y'], w['x']))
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
    return [sorted(ln, key=lambda w: w['x']) for ln in lines]


def is_description(ln):
    # The icon in front of a name is often read as a bracket ("(s]", "(|"), so
    # the leading glyph tokens come off before the line is judged.
    toks = [w['text'] for w in ln]
    lead = 0
    while toks and (GLYPH.search(toks[0]) or not re.search(r'[A-Za-z0-9]{2}', toks[0])):
        toks = toks[1:]
        lead += 1
    if not toks:
        return True
    first = toks[0]
    if first.startswith('('):
        return True
    # A line with a printed icon in front of it is a dish line, however the
    # rest of it reads.
    if lead:
        return False
    letters = [c for c in first if c.isalpha()]
    return bool(letters) and letters[0].islower() and len(ln) > 3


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
        pending = None
        lines = group_lines(words)
        # Some templates print the price on a baseline a little above or below
        # the name, so the two never share a line, and the dotted leader
        # between them is the only thing joining them. On those pages the list
        # is printed in order: the k-th name in a column owns the k-th price.
        # A heading is a line set in a larger face than the dishes, so it is
        # not counted as a name.
        heights = [w['h'] for ln in lines for w in ln]
        med = sorted(heights)[len(heights) // 2] if heights else 0
        names, prices = [], []
        for ln in lines:
            nw, pr = take_price(ln, crop)
            if pr is not None and not clean(nw).strip():
                prices.append((ln, pr))
            elif pr is None:
                nm = clean(ln)
                if not sane(nm):
                    continue
                big = max(w['h'] for w in ln) > med * 1.35
                if big:
                    continue
                # A description line is set smaller than the dish names; it is
                # not a name and must never take a price.
                if med and max(w['h'] for w in ln) < med * 0.85:
                    continue
                names.append((ln, nm))
        paired = {}
        if prices and len(prices) == len(names):
            # The list is printed in order: the k-th name owns the k-th price.
            for (nln, nm), (pln, pv) in zip(names, prices):
                paired[id(nln)] = pv
        elif prices:
            # Prices on their own baseline: give each to the nearest name line
            # above or below it, and only when that name is unambiguous.
            used = {}
            for pln, pv in prices:
                pcy = (min(w['y'] for w in pln) + max(w['y'] + w['h'] for w in pln)) / 2
                px = min(w['x'] for w in pln)
                cand = []
                for nln, nm in names:
                    if id(nln) in used:
                        continue
                    right = max(w['x'] + w['w'] for w in nln)
                    if px < right - 10:
                        continue
                    ncy = (min(w['y'] for w in nln) + max(w['y'] + w['h'] for w in nln)) / 2
                    dy = abs(pcy - ncy)
                    if dy <= 60:
                        cand.append((dy, id(nln), nln, pv))
                cand.sort()
                if len(cand) == 1 or (len(cand) > 1 and cand[1][0] - cand[0][0] > 6):
                    used[cand[0][1]] = cand[0][3]
            paired = used
        last_bottom = None
        for ln in lines:
            name_words, price = take_price(ln, crop)
            if id(ln) in paired:
                name = clean(ln)
                if sane(name):
                    out.append({'img': os.path.basename(path), 'col': i,
                                'mark': mark_for(crop, ln),
                                'name': finish(name), 'price': paired[id(ln)]})
                    last_bottom = max(w['y'] + w['h'] for w in ln)
                continue
            if price is None:
                name = clean(ln)
                if not sane(name):
                    continue
                pending = (ln, name)
                continue
            if is_description(ln) or name_words is ln:
                # The price belongs to the name line printed above it.
                if pending and not is_description(pending[0]):
                    ln0, name0 = pending
                    out.append({'img': os.path.basename(path), 'col': i,
                                'mark': mark_for(crop, ln0),
                                'name': finish(name0), 'price': price})
                    pending = None
                continue
            name = clean(name_words)
            if not sane(name):
                pending = None
                continue
            # A line carrying a printed calorie or quantity parenthetical is
            # the dish's description, not another dish.
            if DESC.search(' '.join(w['text'] for w in ln)):
                continue
            out.append({'img': os.path.basename(path), 'col': i,
                        'mark': mark_for(crop, name_words),
                        'name': finish(name), 'price': price})
            last_bottom = max(w['y'] + w['h'] for w in ln)
            pending = None
    return out


if __name__ == '__main__':
    rows = []
    for p in sys.argv[1:]:
        try:
            rows.extend(read_image(p))
        except Exception as e:
            print(json.dumps({'error': str(e), 'img': p}), file=sys.stderr)
    print(json.dumps(rows, ensure_ascii=False, indent=1))
