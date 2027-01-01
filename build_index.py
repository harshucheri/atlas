#!/usr/bin/env python3
"""Build the Atlas search index from data/cities/*.json.

    python3 build_index.py

Writes data/cities/idx/: q/<key>.json, places/<slug>.json, areas/<letter>.json,
cats.json, manifest.json, and bumps the `generated` stamp in data/cities/index.json
so every client refetches the new shards. Excluded from the walk: index.json,
search.json (the retired flat index) and suggest.json.

Shard row is [name, area, id, kind, rating, reviews, category] and id is the row's
position in its city file, which is what the place page opens with. The category is
the row's own category, never a classifier index.
"""
import json, os, re, subprocess, sys, time, glob, collections, unicodedata

# One key function, shared with app.js: a menu file is named for the row's identity
# (place id, district slug, zomato slug, folded link), not its position.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))
from menukey import menu_key
import hours_gate  # the same gate the applier runs, so a bad table cannot reach a build

# --- hours parser gate ------------------------------------------------------
# The opening-hours parser decides what a page says a venue's week is. A change
# to it must not reach a build without the fixed regression set passing, so the
# build runs it first and stops on the first disagreement. The checker names the
# row, the raw text, what it wanted and what it got, and exits non-zero.
# The move pass deletes rows from two city files per row, and its transfer branch
# has no instance in the corpus to be checked against - so its fixtures run here,
# with the hours set, so the branch cannot rot silently.
_MOVE_GATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tests', 'transfer_check.py')
if os.path.exists(_MOVE_GATE):
    _m = subprocess.run([sys.executable, _MOVE_GATE], capture_output=True, text=True)
    sys.stderr.write(_m.stderr)
    if _m.stdout.strip():
        sys.stderr.write(_m.stdout)
    if _m.returncode != 0:
        sys.stderr.write('\nbuild stopped: the move-pass transfer check failed.\n')
        sys.exit(1)

# A place id is spelled two ways - the ChIJ token and the !1s feature pair - and comparing the two
# as strings refused fifteen real Bergamo rows and cost a lane three cities. The conversion is exact,
# so it is proven here on every build rather than discovered again.
_PLACEID_GATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tests', 'placeid_check.py')
if os.path.exists(_PLACEID_GATE):
    _p = subprocess.run([sys.executable, _PLACEID_GATE], capture_output=True, text=True)
    sys.stderr.write(_p.stdout)
    if _p.returncode != 0:
        sys.stderr.write('\nbuild stopped: the place-id conversion check failed.\n')
        sys.exit(1)

# A menu reissue rewrites whole rows; this proves a key the patch never mentions
# survives the rewrite, which is how the provenance notes were lost on 29 Dec.
_KEYS_GATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tests', 'venue_menu_keys_check.py')
if os.path.exists(_KEYS_GATE):
    _k = subprocess.run([sys.executable, _KEYS_GATE], capture_output=True, text=True)
    sys.stderr.write(_k.stdout)
    if _k.returncode != 0:
        sys.stderr.write('\nbuild stopped: the menu-row key check failed.\n')
        sys.exit(1)

# A menu file with no page_url and no page_id cannot be attributed, and on 29 Dec
# that was true of all 1,215 of them. The gate freezes that list and fails only on
# a new file that adds to it.
# The marks summary is derived from the rows, not stored beside them: a number
# that is computed cannot disagree with what it counts. This runs the derivation,
# then runs it again and fails if a second pass would change anything.
_MARKS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools', 'menu_marks.py')
if os.path.exists(_MARKS):
    _m1 = subprocess.run([sys.executable, _MARKS], capture_output=True, text=True)
    sys.stderr.write(_m1.stdout)
    _m2 = subprocess.run([sys.executable, _MARKS], capture_output=True, text=True)
    if ' 0 corrected' not in _m2.stdout:
        sys.stderr.write(_m2.stdout)
        sys.stderr.write('\nbuild stopped: a marks summary still disagrees with its own rows.\n')
        sys.exit(1)

_SRC_GATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools', 'menu_sources_gate.py')
if os.path.exists(_SRC_GATE):
    _s = subprocess.run([sys.executable, _SRC_GATE], capture_output=True, text=True)
    sys.stderr.write(_s.stdout)
    if _s.returncode != 0:
        sys.stderr.write('\nbuild stopped: a menu file was written with no page_url or page_id.\n')
        sys.exit(1)

_HOURS_GATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tests', 'hours_regression_check.py')
if os.path.exists(_HOURS_GATE):
    _r = subprocess.run([sys.executable, _HOURS_GATE], capture_output=True, text=True)
    sys.stderr.write(_r.stderr)
    if _r.stdout.strip():
        sys.stderr.write(_r.stdout)
    if _r.returncode != 0:
        sys.stderr.write('\nbuild stopped: the hours regression set failed. Fix the parser or the sample before building.\n')
        sys.exit(1)
    sys.stderr.write('hours regression set: passed\n')


# --- slug guard -------------------------------------------------------------
# The slug builder folds a city name to ascii and strips what is left, which
# silently drops letters it cannot fold (L with stroke, D with stroke, o with
# stroke, ae, eszett). Six cities already carry such a slug; they are kept as
# they are so live links keep working. Any NEW city whose slug loses letters
# fails the build instead of shipping a city nobody can reach.
SLUG_KNOWN = {'helsing-r','isafjor-ur','svolv-r','troms','wroc-aw','odz'}
_SLUG_EXTRA = {'\u0142':'l','\u0141':'L','\u0111':'d','\u0110':'D','\u00df':'ss',
               '\u00f8':'O','\u00d8':'O','\u00e6':'ae','\u00c6':'AE','\u00fe':'th',
               '\u00de':'TH','\u00f0':'d','\u0131':'i','\u0153':'oe','\u0152':'OE'}
def _fold_good(s):
    for k, v in _SLUG_EXTRA.items():
        s = s.replace(k, v)
    s = unicodedata.normalize('NFKD', s)
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]', '', s.lower())
def _fold_old(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]', '', s.lower())
def slug_guard(entries):
    bad = []
    for e in entries.values() if isinstance(entries, dict) else entries:
        slug = (e.get('file') or '')[:-5]
        name = e.get('city') or ''
        if not slug or not name or slug in SLUG_KNOWN:
            continue
        if _fold_old(name) != _fold_good(name):
            bad.append((slug, name, _fold_good(name)))
    if bad:
        for slug, name, want in bad:
            print('SLUG LOSES LETTERS: %s from %r (should fold to %r)' % (slug, name, want))
        raise SystemExit('refusing to build: %d new city slug(s) lose letters' % len(bad))

ROOT = os.path.dirname(os.path.abspath(__file__))
CITY_DIR = os.path.join(ROOT, 'data', 'cities')
IDX = os.path.join(CITY_DIR, 'idx')

STOP = {'the','a','an','le','la','les','el','il','los','las','de','der','die','das','al','un','une','of','and'}
AREA_WORDS = re.compile(r'\b(road|rd|street|st|avenue|ave|lane|ln|highway|nh|sh|block|sector|phase|floor|shop|mall|plot|near|opp|behind|building|complex|tower|nagar extension)\b', re.I)

def shard_keys(name):
    """Every key this name answers to.

    A name is filed under the first three letters of every word in it, not only
    the first: "Sierra Leone Peace Museum" is in sie, leo, pea and mus, so a
    search that starts at the second word still finds it, and one shard per
    query is still all the app fetches.

    A word shorter than three letters cannot be a key, so it is skipped rather
    than ending the name; "O Rueiro" files under rue. A name with no qualifying
    word at all - "B&B", "Ola" - files under the first three letters of its
    letters run together, so it is findable instead of vanishing. The app's
    shardKey does exactly the same, and the two must not drift.
    """
    # The fold has to be the app's fold, or the two disagree on accented names:
    # "DEPOR MUSEO" filed under "por" while the app asks for "dep", which made
    # every accented name unfindable. Diacritics come off first, then anything
    # that is not a letter or digit becomes a space.
    folded = unicodedata.normalize('NFD', str(name or ''))
    folded = ''.join(c for c in folded if not unicodedata.combining(c))
    folded = re.sub(r'[^a-z0-9\s]+', ' ', folded.lower())
    words = [w for w in folded.split() if w not in STOP]
    keys = []
    for w in words:
        if len(w) >= 3:
            k = w[:3]
            if k not in keys:
                keys.append(k)
    if not keys:
        joined = ''.join(folded.split())
        if joined:
            keys.append(joined[:3])
    return keys

def shard_letter(s):
    c = str(s or '').strip().lower()[:1]
    return c if 'a' <= c <= 'z' else '_'

def area_of(row):
    return str(row.get('area_clean') or row.get('area') or '').strip()

# A digit in an area name is not by itself a leak. "16th arrondissement" is how a
# person says the place, and refusing it kept every Paris chip out of the chip list.
# What the rule is actually protecting against is an address fragment: a bare
# postcode, a house number at the front, or a value that is mostly digits. Those
# are refused; a digit inside a word is not.
POSTCODE_TOKEN = re.compile(r'(?<![\w])\d{4,6}(?![\w])')
STREET_NUMBER = re.compile(r'^\s*\d{1,5}\s*(?:[/\-]|\s)\s*\S')


def plausible(name):
    s = str(name or '').strip()
    if not s or len(s) > 30 or ',' in s:
        return False
    if s.isdigit() or POSTCODE_TOKEN.search(s) or STREET_NUMBER.match(s):
        return False
    digits = sum(1 for ch in s if ch.isdigit())
    if digits and digits * 2 >= len(s.replace(' ', '')):
        return False
    return not AREA_WORDS.search(s)

# A contributor's profile picture is not a photograph of the place. Google's
# galleries sometimes lead with one, and a row carrying it counted as framed
# while the tile showed a stranger's face. The avatar test is applied wherever a
# frame is counted, so a city reads honestly and the gap stays visible.
AVATAR_URL = re.compile(r'googleusercontent\.com/(?:a-|a/ACg8oc)', re.I)


def framed_row(r):
    """True when the row carries a photograph of the place itself."""
    if (r.get('photo_file') or '') != '':
        return True
    for u in (r.get('imgs') or []):
        if u and not AVATAR_URL.search(str(u)):
            return True
    if (r.get('photo') or '') != '' and not AVATAR_URL.search(str(r.get('photo'))):
        return True
    for u in (r.get('photos') or []):
        if u and not AVATAR_URL.search(str(u)):
            return True
    return False


def _inputs_digest(root):
    """A digest of everything this build reads, so a second run with no changes
    rewrites nothing.

    30 Dec: the stamp moved on every run, so a build that ran twice - once before
    a refused apply, once before the commit - shipped v456 while the commit
    message said v455. The rule "one build, immediately before the commit" was
    already written down and was forgotten on a tired night, which is what rules
    do. A version that only moves when an input moved cannot double-count."""
    import hashlib
    h = hashlib.sha256()
    paths = []
    for f in sorted(glob.glob(os.path.join(CITY_DIR, '*.json'))):
        if os.path.basename(f) in ('index.json', 'search.json'):
            continue
        paths.append(f)
    # The build's own logic is an input. A build that decides it has nothing to do because
    # only its code changed will ship yesterday's answer under today's commit, and the
    # commit message will say the change is in - the same shape as a photo map that fetched
    # fine and versioned nothing.
    for name in ('app.js', 'styles.css', 'build_index.py',
                 'tools/hours_gate.py', 'tools/menukey.py'):
        f = os.path.join(root, name)
        if os.path.exists(f):
            paths.append(f)
    for f in paths:
        h.update(os.path.relpath(f, root).encode())
        with open(f, 'rb') as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b''):
                h.update(chunk)
    return h.hexdigest()

def bump_page_stamp():
    """The build stamp in the page names the state of the site. A data-only
    change used to leave it where it was, so nobody reading the page could tell
    which data it was serving. Every build bumps it now.

    A change to app.js also has to reach the reader. The page loads a versioned
    copy - app.v<stamp>.js - so editing app.js alone changes nothing on the
    site: the stamp moved while the browser kept running the old script. When
    app.js differs from the copy the page names, this writes the new copy and
    points index.html and the service worker at it."""
    root = os.path.dirname(os.path.abspath(__file__))
    ip = os.path.join(root, 'index.html')
    try:
        s = open(ip, encoding='utf-8').read()
    except OSError:
        return
    m = re.search(r'id="build">v(\d+)<', s)
    if not m:
        return
    cur = int(m.group(1))
    nxt = cur + 1
    src = re.search(r'<script src="\./app\.v(\d+)\.js">', s)
    shipped = ''
    try:
        appjs = open(os.path.join(root, 'app.js'), encoding='utf-8').read()
    except OSError:
        appjs = None
    if appjs is not None:
        # A script that does not parse takes every page down, and a stamp that
        # moved while the site was broken is worse than no build at all. This
        # check exists because that happened: one paren too many in the week
        # table shipped as a release on 29 Dec.
        try:
            import subprocess as _sp
            chk = _sp.run(['node', '--check', os.path.join(root, 'app.js')],
                          capture_output=True, text=True)
            if chk.returncode != 0:
                sys.stderr.write(chk.stderr)
                raise SystemExit('app.js does not parse: refusing to build')
        except FileNotFoundError:
            pass
    if src and appjs is not None:
        old = os.path.join(root, 'app.v%s.js' % src.group(1))
        try:
            same = open(old, encoding='utf-8').read() == appjs
        except OSError:
            same = False
        if not same:
            with open(os.path.join(root, 'app.v%d.js' % nxt), 'w', encoding='utf-8') as fh:
                fh.write(appjs)
            s = s.replace('./app.v%s.js' % src.group(1), './app.v%d.js' % nxt)
            shipped = 'app.v%d.js' % nxt
            sp = os.path.join(root, 'sw.js')
            try:
                w = open(sp, encoding='utf-8').read()
                w = w.replace("const VERSION = 'gp-v%s';" % src.group(1), "const VERSION = 'gp-v%d';" % nxt)
                w = w.replace("'./app.v%s.js'" % src.group(1), "'./app.v%d.js'" % nxt)
                open(sp, 'w', encoding='utf-8').write(w)
            except OSError:
                pass
    s = s[:m.start()] + 'id="build">v%d<' % nxt + s[m.end():]
    open(ip, 'w', encoding='utf-8').write(s)
    print('stamp v%d%s' % (nxt, (' with ' + shipped) if shipped else ''))


def report_dirty_outputs():
    """Say out loud when the build's own output is sitting uncommitted.

    The build writes hundreds of files that are not the ones a person thinks to
    `git add` - the per-city place files, the search shards, the area chips.
    Five cluster commits went out carrying the city files and the manifest while
    these stayed behind, so the live search index still described rows that had
    been deleted. This is a report, not a refusal: the build has to run before
    anything is committed, so a dirty tree here is normal until the commit lands.
    """
    # 1 Jan: the pathspec named data/ and index.html, so the build's own sw.js - rewritten on every version
    # bump - never appeared in this list, and glasgow part 8 committed the build without it. The worker and
    # the app bundles are build output too; anything the build writes is named here, and the pre-push check
    # (tools/check_build_outputs.py) holds the commit to it.
    try:
        out = subprocess.run(['git', 'status', '--porcelain', '--', 'data', 'index.html', 'sw.js',
                              'app.v*.js'],
                             capture_output=True, text=True, timeout=60, cwd=os.getcwd())
    except (OSError, subprocess.SubprocessError):
        return
    if out.returncode != 0:
        return
    rows = [l[3:].strip() for l in out.stdout.splitlines() if l.strip()]
    if not rows:
        print('build outputs: nothing the build wrote is uncommitted')
        return
    print('BUILD OUTPUTS UNCOMMITTED: %d file(s) the build wrote - commit them with the city files, '
          'not just the manifest:' % len(rows))
    # 1 Jan: the cap was six and a batch with seven outputs hid the seventh - which was sw.js, the
    # one file this report exists to stop being forgotten. A list that hides the last item is how the
    # item gets forgotten, so it prints them all; a batch is a handful of files, not a hundred.
    for r in rows:
        print('   ', r)


def _menu_style(old):
    """The style a fragment already uses, so a rewrite keeps its shape.

    Most of the tree is json.dumps(indent=0) and some is one long line. Neither
    parses differently, but rewriting 600 files from one style into the other
    buries the real change - which rows moved - in a diff of whitespace.
    """
    if old is None:
        return 'multi'
    return 'single' if '\n' not in old.strip() else 'multi'


def _menu_body(menu, style):
    if style == 'single':
        return json.dumps(menu, ensure_ascii=False)
    return json.dumps(menu, ensure_ascii=False, indent=0) + '\n'


def sync_menu_files(root, verbose=True):
    """Write every menu fragment from the row it belongs to, on every build.

    A fragment is fetched by position: loadMenu(slug, i) asks for
    data/menus/<slug>/<i>.json where i is the row's place in the city file. So a
    delete anywhere above a menu row shifts every later row one place and leaves
    the fragments naming the wrong venues. Mumbai lost one row to the geo pass
    after its fragments were written and 341 of 344 files ended up one place
    early, with nothing warning.

    The row is the truth and the fragment is derived from it, in the same run, so
    a file cannot lag its row. The row's own "i" field is not the key: it is a
    source index that already disagrees with the position on thousands of rows
    (all of bengaluru), and the loader does not read it - keying by it would 404
    on every fallback row.

    A row that carries has_menu but no array is served by whatever file sits at
    its position; nothing in the tree can rebuild those, so they are counted and
    left alone rather than guessed at.
    """
    wrote = added = removed = kept_files = 0
    for path in sorted(glob.glob(os.path.join(root, 'data', 'cities', '*.json'))):
        base = os.path.basename(path)
        if base in ('index.json', 'search.json', 'suggest.json', 'geo.json',
                    'url-only.json', 'url-only-sources.json'):
            continue
        slug = base[:-5]
        try:
            data = json.load(open(path))
        except (OSError, ValueError):
            continue
        rows = data.get('rows') if isinstance(data, dict) else data
        if not isinstance(rows, list):
            continue
        d = os.path.join(root, 'data', 'menus', slug)
        present = {}
        if os.path.isdir(d):
            for name in os.listdir(d):
                if name.endswith('.json'):
                    present[name] = os.path.join(d, name)
        keep = set()
        keyless = 0
        for pos, r in enumerate(rows):
            if not isinstance(r, dict):
                continue
            # The file is named for the row's key, not its position: a deletion must not move
            # a menu onto another venue. A row with no link has no key and gets no file; the
            # app cannot ask for it either, so writing one would be a file nothing reads.
            mk = menu_key(r)
            if not mk:
                if isinstance(r.get('menu'), list) and r.get('menu'):
                    keyless += 1
                continue
            name = mk + '.json'
            menu = r.get('menu')
            if isinstance(menu, list) and menu:
                keep.add(name)
                fp = present.get(name)
                old = None
                if fp:
                    with open(fp, encoding='utf-8') as fh:
                        old = fh.read()
                    try:
                        if json.loads(old) == menu:
                            continue
                    except ValueError:
                        pass
                body = _menu_body(menu, _menu_style(old))
                if fp:
                    with open(fp, 'w', encoding='utf-8') as fh:
                        fh.write(body)
                    wrote += 1
                else:
                    os.makedirs(d, exist_ok=True)
                    with open(os.path.join(d, name), 'w', encoding='utf-8') as fh:
                        fh.write(body)
                    added += 1
            elif r.get('has_menu'):
                # file-only: the row's only menu source, not rebuildable here
                if name in present:
                    keep.add(name)
                    kept_files += 1
        for name, fp in present.items():
            if name not in keep:
                os.remove(fp)
                removed += 1
    if verbose and (wrote or added or removed):
        print('menu fragments: %d rewritten from their rows, %d added, %d removed as stale, %d file-only left alone'
              % (wrote, added, removed, kept_files))
    return wrote, added, removed, kept_files


def _area_key(name):
    """An area name folded for comparison: case, accents, punctuation, spacing.

    Returns '' for anything this fold cannot compare, and a key of '' is never
    matched against another. The fold keeps only a-z0-9, so an Arabic, Hebrew,
    Cyrillic, Greek, Thai, Khmer, Bengali, Georgian or Japanese value folds to
    nothing and so does a blank - which made every such value in a city collide
    with every other one and with the blank. That produced 45 of the 119 pairs the
    area lane reviewed, all of them false, and the fault was here rather than in
    the data. A value with no Latin letters or digits at all is left out: it needs a
    transliteration, not a fold.
    """
    if not isinstance(name, str) or not re.search(r'[A-Za-z0-9]', name):
        return ''
    s = unicodedata.normalize('NFKD', name)
    s = ''.join(c for c in s if not unicodedata.combining(c)).casefold()
    return re.sub(r'[^a-z0-9]+', ' ', s).strip()


def area_name_dupes(root):
    """Cities where two chip values fold to the same key, as (city, key, names).

    The value folded is the one the app draws, not the one the row stores. app.js
    areaKey reads area_clean first, then area, then area_group, so a check that folds
    `area` alone can report a city clean while its chips still show two spellings of
    one quarter - which is what happened on 1 January: five rows moved `area` and left
    `area_clean` behind, and this gate went green over every one of them.
    """
    out = []
    for path in sorted(glob.glob(os.path.join(root, 'data', 'cities', '*.json'))):
        base = os.path.basename(path)
        if base in ('index.json', 'search.json', 'suggest.json', 'geo.json',
                    'url-only.json', 'url-only-sources.json'):
            continue
        try:
            doc = json.load(open(path, encoding='utf-8'))
        except (OSError, ValueError):
            continue
        rows = doc.get('rows') if isinstance(doc, dict) else doc
        if not isinstance(rows, list):
            continue
        groups = collections.defaultdict(set)
        for r in rows:
            if not isinstance(r, dict):
                continue
            label = r.get('area_clean') or r.get('area') or r.get('area_group')
            if not isinstance(label, str) or not label.strip():
                continue
            key = _area_key(label)
            if key:
                groups[key].add(label.strip())
        for key, names in groups.items():
            if len(names) > 1:
                out.append((base[:-5], key, sorted(names)))
    return out


def verify_district_slugs(root):
    """A District venue slug may appear once in a city, and the row must carry it.

    From 30 December the District lane writes district_slug, district_link and
    district_name on every row it sends, and for a venue that already exists under
    another source it sends those three as an attach patch rather than a row. The
    lane believes the build asserts the slug is unique inside a city; this is that
    assertion, and it was not there before.

    Only the duplicate fails. A District row written before the convention carries no
    slug - 782 of them link straight at district.in - and refusing those would fail
    the build over a backlog rather than over a mistake.
    """
    dupes, slugged, unslugged = [], 0, 0
    for path in sorted(glob.glob(os.path.join(root, 'data', 'cities', '*.json'))):
        base = os.path.basename(path)
        if base in ('index.json', 'search.json', 'suggest.json', 'geo.json',
                    'url-only.json', 'url-only-sources.json'):
            continue
        try:
            doc = json.load(open(path, encoding='utf-8'))
        except (OSError, ValueError):
            continue
        rows = doc.get('rows') if isinstance(doc, dict) else doc
        if not isinstance(rows, list):
            continue
        seen = collections.Counter()
        for r in rows:
            if not isinstance(r, dict):
                continue
            slug = (r.get('district_slug') or '').strip()
            if slug:
                seen[slug] += 1
                slugged += 1
            elif str(r.get('source') or '').strip().lower() == 'district':
                # 1 January: this compared against 'District' with a capital D while most of the
                # tree stores 'district', so it counted 861 of the 4,967 District rows that carry
                # no slug and reported the rest as if they did not exist. A check that reads a
                # value the data does not use is not a check.
                unslugged += 1
        for slug, n in seen.items():
            if n > 1:
                dupes.append('%s: %s on %d rows' % (base[:-5], slug, n))
    if dupes:
        print('district slugs repeated inside one city: %d' % len(dupes))
        for line in dupes[:20]:
            print(' ', line)
        return 1
    print('district slugs: %d rows carry one, none repeated inside a city (%d older District rows carry none)'
          % (slugged, unslugged))
    return 0


def verify_area_names(root):
    """Refuse a new near-duplicate area name inside one city.

    Two values in one city that differ only by case, accent, punctuation or
    spacing are one place with two spellings, and the city page then draws two
    chips for it. Rotterdam carried Centrum and Rotterdam Centrum; the patch wrote
    the longer form and seven hotel rows kept the shorter one.

    Today 95 cities already hold pairs of this shape - mostly address lines in
    non-Latin scripts that fold to the same key, and clearing those belongs to the
    area-cleaning pass rather than to this check. So the check freezes what exists
    in tools/area/dupe-baseline.json and fails on anything new, the same way the
    menu source gate treats its backlog.

    It does not catch every duplicate: Centrum and Rotterdam Centrum differ by a
    word, not by folding, and a rule for that (one name being a suffix of another)
    matches 246 pairs in the tree, most of them genuinely different places such as
    Watthana and Thawi Watthana in Bangkok. A build that refuses those would be
    wrong far more often than right, so the suffix class stays a reading, not a
    gate.
    """
    found = area_name_dupes(root)
    path = os.path.join(root, 'tools', 'area', 'dupe-baseline.json')
    try:
        base = json.load(open(path, encoding='utf-8'))
    except (OSError, ValueError):
        base = {'keys': []}
    known = set(base.get('keys') or [])
    new = ['%s: %s' % (c, ' / '.join(n)) for c, k, n in found
           if '%s\t%s' % (c, k) not in known]
    if new:
        print('new near-duplicate area names: %d' % len(new))
        for line in new[:20]:
            print(' ', line)
        return 1
    print('area names: %d existing folded duplicates, none new' % len(found))
    return 0


def verify_page_script(root):
    """The page must name an app file that exists and is in the repository.

    index.html loads ./app.v<stamp>.js, a copy the build writes whenever app.js
    changes. On 30 December the build wrote app.v502.js and the commit that
    carried index.html did not carry the copy, so the live page fetched a 404 and
    showed nothing for ten minutes while every build number read correctly. A
    build stamp that is right while the page cannot boot is the same shape as the
    stamp and precache bugs: two things that must agree with nobody checking.
    Existing in the working tree is not enough - an untracked copy never deploys.
    """
    html_path = os.path.join(root, 'index.html')
    try:
        html = open(html_path, encoding='utf-8').read()
    except OSError as e:
        print('index.html unreadable: %s' % e)
        return 1
    refs = re.findall(r'src="\./(app\.v\d+\.js)"', html)
    if not refs:
        print('index.html names no versioned app file')
        return 1
    name = refs[0]
    path = os.path.join(root, name)
    if not os.path.exists(path):
        print('index.html names %s and the file is not in the tree' % name)
        return 1
    chk = subprocess.run(['git', '-C', root, 'ls-files', '--error-unmatch', name],
                  stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if chk.returncode != 0:
        print('index.html names %s and the file is not tracked - it will not deploy' % name)
        return 1
    print('page script: %s exists and is tracked' % name)
    return 0


def verify_menu_files(root):
    """Fail when a fragment disagrees with the row it is served for."""
    bad = []
    for path in sorted(glob.glob(os.path.join(root, 'data', 'cities', '*.json'))):
        base = os.path.basename(path)
        if base in ('index.json', 'search.json', 'suggest.json', 'geo.json',
                    'url-only.json', 'url-only-sources.json'):
            continue
        slug = base[:-5]
        try:
            data = json.load(open(path))
        except (OSError, ValueError):
            continue
        rows = data.get('rows') if isinstance(data, dict) else data
        if not isinstance(rows, list):
            continue
        for pos, r in enumerate(rows):
            if not isinstance(r, dict):
                continue
            menu = r.get('menu')
            if not (isinstance(menu, list) and menu):
                continue
            mk = menu_key(r)
            if not mk:
                continue
            fp = os.path.join(root, 'data', 'menus', slug, mk + '.json')
            if not os.path.exists(fp):
                bad.append('%s/%s.json missing for row %s' % (slug, mk, (r.get('n') or r.get('name') or '?')))
                continue
            try:
                got = json.load(open(fp, encoding='utf-8'))
            except ValueError:
                bad.append('%s/%s.json unreadable' % (slug, mk))
                continue
            if got != menu:
                bad.append('%s/%s.json lags its row' % (slug, mk))
    if bad:
        print('menu fragments disagree with their rows: %d' % len(bad))
        for line in bad[:20]:
            print(' ', line)
        return 1
    print('menu fragments: every row\'s array is the file named for its key')
    return 0


def sync_service_worker(root):
    """Write the worker's shell from what the page actually references.

    A hand-maintained precache list beside a generated version string is the same
    fault as a hand-maintained stamp beside generated data: on 30 Dec the page
    loaded styles.v177.css while the worker still precached v171, so an installed
    copy that went offline got CSS three versions old and no error anywhere. The
    page is the source; the worker is derived from it.
    """
    ip = os.path.join(root, 'index.html')
    sp = os.path.join(root, 'sw.js')
    try:
        page = open(ip, encoding='utf-8').read()
        sw = open(sp, encoding='utf-8').read()
    except OSError:
        return
    m = re.search(r'id="build">v(\d+)<', page)
    if not m:
        return
    stamp = m.group(1)
    app = re.search(r'src="\./(app\.v\d+\.js)"', page)
    css = re.search(r'href="\./(styles\.v\d+\.css)"', page)
    hero = re.findall(r'\./(hero[a-z-]*\.webp)\?v=(\d+)', page)
    sw = re.sub(r"const VERSION = 'gp-v\d+';", "const VERSION = 'gp-v%s';" % stamp, sw)
    if app:
        sw = re.sub(r"'./app\.v\d+\.js'", "'./%s'" % app.group(1), sw)
    if css:
        sw = re.sub(r"'./styles\.v\d+\.css'", "'./%s'" % css.group(1), sw)
    for name, v in hero:
        sw = re.sub(r"'\./%s\?v=\d+'" % re.escape(name), "'./%s?v=%s'" % (name, v), sw)
    open(sp, 'w', encoding='utf-8').write(sw)
    print('worker shell: gp-v%s %s %s' % (stamp, app.group(1) if app else '?',
                                          css.group(1) if css else '?'))


def verify_service_worker(root):
    """The worker's shell must name the page's own assets. Returns a list of problems."""
    try:
        page = open(os.path.join(root, 'index.html'), encoding='utf-8').read()
        sw = open(os.path.join(root, 'sw.js'), encoding='utf-8').read()
    except OSError:
        return ['sw.js or index.html is missing']
    problems = []
    m = re.search(r'id="build">v(\d+)<', page)
    w = re.search(r"const VERSION = 'gp-v(\d+)';", sw)
    if m and w and m.group(1) != w.group(1):
        problems.append('sw.js is gp-v%s, the page is v%s' % (w.group(1), m.group(1)))
    app = re.search(r'src="\./(app\.v\d+\.js)"', page)
    if app and ("'./%s'" % app.group(1)) not in sw:
        problems.append('sw.js does not precache %s' % app.group(1))
    css = re.search(r'href="\./(styles\.v\d+\.css)"', page)
    if css and ("'./%s'" % css.group(1)) not in sw:
        problems.append('sw.js does not precache %s' % css.group(1))
    return problems


def write_stamp_record(manifest_cut, inputs_digest, root):
    """Tie the stamp a build wrote to the data it was built from.

    The failure this exists for: on 30 Dec the shards and city files were
    committed and the page stamp was not, so clients holding the old stamp kept
    the old shards against new data - a silent wrong app. A record that names
    both the stamp and the input digest is what --verify can check after a
    commit, and it is also the only place that says which commit a stamp belongs
    to.
    """
    page = 0
    try:
        m = re.search(r'id="build">v(\d+)<', open(os.path.join(root, 'index.html'), encoding='utf-8').read())
        page = int(m.group(1)) if m else 0
    except OSError:
        pass
    head = ''
    try:
        head = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], capture_output=True,
                              text=True, timeout=30, cwd=root).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    rec = {'cut': manifest_cut, 'page_stamp': page, 'inputs': inputs_digest,
           'head_at_build': head, 'built_at': time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime())}
    with open(os.path.join(IDX, 'build-stamp.json'), 'w') as fh:
        json.dump(rec, fh, ensure_ascii=False, indent=1)
    print('stamp record: %s page v%d inputs %s (head at build %s)'
          % (manifest_cut, page, inputs_digest[:12], head or 'unknown'))
    return rec


def verify_stamp(root):
    """Fail loudly when the page stamp does not name the data in the tree.

    Three ways it can disagree, each of which is a silent wrong app rather than an
    error a reader would notice:
      - the data changed since the last build, so the stamp names older data;
      - index.html's stamp is not the one the last build wrote;
      - the build's own outputs are sitting uncommitted, so the commit that carries
        the data does not carry the stamp that goes with it.
    """
    rp = os.path.join(IDX, 'build-stamp.json')
    try:
        rec = json.load(open(rp, encoding='utf-8'))
    except (OSError, ValueError):
        print('STAMP VERIFY FAILED: no build-stamp.json; run build_index.py first', file=sys.stderr)
        return 3
    now = _inputs_digest(root)
    if now != rec.get('inputs'):
        print('STAMP VERIFY FAILED: data changed since the build at %s; the stamp %s names older data'
              % (rec.get('built_at'), rec.get('cut')), file=sys.stderr)
        return 3
    try:
        m = re.search(r'id="build">v(\d+)<', open(os.path.join(root, 'index.html'), encoding='utf-8').read())
        page = int(m.group(1)) if m else 0
    except OSError:
        page = 0
    if page != rec.get('page_stamp'):
        print('STAMP VERIFY FAILED: index.html says v%s, the last build wrote v%s'
              % (page, rec.get('page_stamp')), file=sys.stderr)
        return 3
    try:
        out = subprocess.run(['git', 'status', '--porcelain', '--', 'data', 'index.html'],
                             capture_output=True, text=True, timeout=60, cwd=root)
        dirty = [l[3:].strip() for l in out.stdout.splitlines() if l.strip()]
    except (OSError, subprocess.SubprocessError):
        dirty = []
    if dirty:
        print('STAMP VERIFY FAILED: %d build output(s) uncommitted, so the commit carrying the data '
              'does not carry the stamp:' % len(dirty), file=sys.stderr)
        for d in dirty[:8]:
            print('   ', d, file=sys.stderr)
        return 3
    sw_problems = verify_service_worker(root)
    if sw_problems:
        for pr in sw_problems:
            print('STAMP VERIFY FAILED: %s' % pr, file=sys.stderr)
        return 3
    print('stamp verify ok: page v%s names inputs %s, all committed'
          % (rec.get('page_stamp'), (rec.get('inputs') or '')[:12]))
    return 0


def verify_hours(root):
    """Fail when any city file holds a week table the hours gate refuses.

    The gate arrived with the 30 December repair, where it is run by the applier on
    the value it is about to write. That is the right place to stop a bad patch, but
    it cannot see a table that was already in the tree or one written by another
    path. So the build runs it over every row in every city file: an empty-every-day
    table reads as Closed all week, a window that closes when it opens is a page with
    no length, and a 24:xx end is an overnight close written wrong.

    It deliberately says nothing about long days. A bar open 06:00 to 03:00 is a real
    week and a cap that throws it away is worse than no cap.
    """
    bad = []
    files = 0
    rows_seen = 0
    for path in sorted(glob.glob(os.path.join(root, 'data', 'cities', '*.json'))):
        base = os.path.basename(path)
        if base in ('index.json', 'search.json', 'suggest.json', 'geo.json',
                    'url-only.json', 'url-only-sources.json'):
            continue
        try:
            doc = json.load(open(path, encoding='utf-8'))
        except (OSError, ValueError):
            continue
        rows = doc.get('rows') if isinstance(doc, dict) else doc
        if not isinstance(rows, list):
            continue
        files += 1
        for r in rows:
            if not isinstance(r, dict):
                continue
            rows_seen += 1
            for msg in hours_gate.check_week(r.get('hours_week')):
                bad.append('%s: %s: %s' % (base[:-5], (r.get('name') or '?')[:40], msg))
    if bad:
        print('hours tables the gate refuses: %d' % len(bad))
        for line in bad[:20]:
            print(' ', line)
        return 1
    print('hours: %d week tables across %d city files pass the gate' % (rows_seen, files))
    return 0


PHOTOS_DEFAULT = '/tmp/atlas-photos'


def write_photo_versions(root, photos_root=None):
    """One small map per city: photo file name -> short content hash.

    A replaced frame keeps its path, so a URL without a version lets a browser that
    already holds the old bytes keep showing them - and a reader who knows the frame
    was fixed reads that as the fix not landing. The hash is the file's git blob id in
    the photo repository, which is a content hash and costs one ls-tree rather than a
    read of 2.6 GB. The app appends it as ?v= to every photo URL.
    """
    photos_root = photos_root or os.environ.get('ATLAS_PHOTOS') or PHOTOS_DEFAULT
    # Not under data/photos/: that tree is gitignored on purpose (photographs live in
    # their own repo), so a map written there is never committed and never served.
    out_dir = os.path.join(root, 'data', 'photov')
    try:
        listing = subprocess.run(['git', '-C', photos_root, 'ls-tree', '-r', 'HEAD'],
                                 capture_output=True, text=True, timeout=300).stdout
    except (OSError, subprocess.SubprocessError) as e:
        print('photo versions: cannot read %s (%s); nothing written' % (photos_root, e))
        return 0
    exts = ('.webp', '.jpg', '.jpeg', '.png')
    by_city = collections.defaultdict(dict)
    for line in listing.splitlines():
        parts = line.split('\t', 1)
        if len(parts) != 2:
            continue
        meta, path = parts
        if not path.startswith('photos/') or not path.lower().endswith(exts):
            continue
        rest = path[len('photos/'):]
        if '/' not in rest:
            continue
        city, name = rest.split('/', 1)
        if '/' in name:
            continue
        bits = meta.split()
        sha = bits[2][:8] if len(bits) >= 3 else ''
        if sha:
            by_city[city][name] = sha
    if not by_city:
        print('photo versions: no photo files found in %s; nothing written' % photos_root)
        return 0
    os.makedirs(out_dir, exist_ok=True)
    written = 0
    # Keyed by the PHOTO directory, not the city slug: a city's frames need not live in a
    # folder named after it (playa-del-carmen's are under photos/playa/, santa-cruz-de-
    # tenerife's under photos/tenerife/), and a map written only for folders that match a
    # city file left those two cities' frames unversioned.
    for city, files in sorted(by_city.items()):
        path = os.path.join(out_dir, city + '.json')
        body = json.dumps(dict(sorted(files.items())), ensure_ascii=False,
                          separators=(',', ':'))
        old = None
        try:
            old = open(path, encoding='utf-8').read()
        except OSError:
            pass
        if old != body:
            open(path, 'w', encoding='utf-8').write(body)
            written += 1
    print('photo versions: %d photo folders, %d rewritten' % (len(by_city), written))
    return written


def main():
    root_dir = os.path.dirname(os.path.abspath(__file__))
    if '--verify' in sys.argv[1:]:
        rc = verify_stamp(root_dir)
        rc = verify_menu_files(root_dir) or rc
        rc = verify_area_names(root_dir) or rc
        rc = verify_district_slugs(root_dir) or rc
        rc = verify_hours(root_dir) or rc
        return verify_page_script(root_dir) or rc
    # Photo versions run before the digest check: a replaced frame changes no data
    # input, and that is exactly the case the versions exist for.
    write_photo_versions(root_dir)
    try:
        _prev = json.load(open(os.path.join(IDX, 'manifest.json')))
    except (OSError, ValueError):
        _prev = {}
    _digest = _inputs_digest(root_dir)
    if _prev.get('inputs') == _digest:
        print('inputs unchanged since %s; nothing rewritten' % (_prev.get('cut') or 'the last build'))
        sync_menu_files(root_dir)
        sync_service_worker(root_dir)
        write_stamp_record(_prev.get('cut') or '', _digest, root_dir)
        report_dirty_outputs()
        return 0
    # Files on disk that the list leaves out, with the reason, so a later count of files
    # against listed entries has an answer instead of a mystery.
    _present = {os.path.basename(f) for f in glob.glob(os.path.join(CITY_DIR, '*.json'))}
    _listed = {e['file'] for e in (json.load(open(os.path.join(CITY_DIR, 'index.json'))).get('index') or [])}
    _excluded = []
    for f in sorted(_present - _listed):
        if f in ('index.json',):
            continue
        try:
            _d = json.load(open(os.path.join(CITY_DIR, f)))
            _r = _d.get('rows') if isinstance(_d, dict) else _d
            _n = len([r for r in (_r or []) if isinstance(r, dict)])
        except Exception:
            _n = 0
        _excluded.append({'file': f, 'rows': _n,
                          'reason': 'empty file: no rows, so the list does not show it'})
    try:
        open(os.path.join(IDX, 'excluded.json'), 'w', encoding='utf-8').write(
            json.dumps({'count': len(_excluded), 'files': _excluded}, ensure_ascii=False, indent=1))
    except OSError:
        pass
    index_path = os.path.join(CITY_DIR, 'index.json')
    index = json.load(open(index_path))
    entries = {e['file']: e for e in index['index']}

    q = collections.defaultdict(lambda: collections.defaultdict(list))
    places = {}
    areas = collections.defaultdict(lambda: collections.Counter())
    cats = set()
    rows_total = 0
    temp_closed_total = 0
    added_cities = []
    # A kind the app does not know used to fall through kindTab's default and join
    # the eat tab, which is a silent wrong tab rather than a visible failure. The
    # build stops instead: a new kind is a decision, not an accident.
    KNOWN_KINDS = {'eat', 'sight', 'activity', 'hotel'}
    unknown_kinds = []
    # Not city files, though they live beside them: geo is a lookup table and the
    # url-only pair are harvest ledgers. Counting them as cities put 1,589 on the
    # front of the app when there are 1,586.
    NOT_A_CITY = {'index.json', 'search.json', 'suggest.json',
                  'geo.json', 'url-only.json', 'url-only-sources.json'}
    files = sorted(f for f in glob.glob(os.path.join(CITY_DIR, '*.json'))
                   if os.path.basename(f) not in NOT_A_CITY)
    # A city whose file was removed - folded into another city, say - must leave
    # the list with it. The counts below are refreshed per file, so an entry with
    # no file would otherwise sit on the front page pointing at a 404.
    present = {os.path.basename(f) for f in files}
    gone = [e for e in index['index'] if e.get('file') not in present]
    if gone:
        # Say what left the list: a city vanishing from the front page should be
        # a line in the build log, not a silence.
        print('dropping %d entries with no file: %s' % (
            len(gone), ', '.join('%s (%s)' % (e.get('city'), e.get('file')) for e in gone)))
        index['index'] = [e for e in index['index'] if e.get('file') in present]
        entries = {e['file']: e for e in index['index']}
    for path in files:
        base = os.path.basename(path)
        data = json.load(open(path))
        rows = data.get('rows') if isinstance(data, dict) else data
        slug = base[:-5]
        city = (entries.get(base, {}).get('city') or
                (rows[0].get('city') if rows else slug))
        packed = []
        counts = collections.Counter()
        for i, r in enumerate(rows or []):
            name = str(r.get('name') or '').strip()
            kind = str(r.get('kind') or '').strip()
            if kind and kind not in KNOWN_KINDS:
                unknown_kinds.append((base, i, kind, name[:40]))
            cat = str(r.get('category') or '').strip()
            if cat:
                cats.add(cat)
            # A closed row keeps its place in the file and its page, and it is
            # packed into the shards so a name someone half-remembers still
            # answers - flagged, so the card can say Closed instead of sending
            # them to a door that has shut. It is not counted as a place to go.
            closed = r.get('closed') is True
            temp_closed = r.get('temp_closed') is True
            if closed and temp_closed:
                # 1 January: a venue cannot be shut for good and temporarily closed at once.
                # The two are separate facts and a row carrying both is a row nobody checked,
                # so the build stops rather than picking one for the reader.
                print('BUILD FAILED: %s row %d carries closed and temp_closed: %s'
                      % (base, i + 1, name[:40]), file=sys.stderr)
                return 3
            rec = [name, area_of(r), i, kind, r.get('rating'), r.get('review_count'), cat]
            if closed:
                # The eighth slot says why a row is not open: 1 has closed for good,
                # 2 is temporarily closed. A boolean could carry only one of those, and
                # telling a reader a place has shut when its page says it may reopen is
                # the wrong side of that line.
                rec.append(1)
            elif temp_closed:
                rec.append(2)
                temp_closed_total += 1
            packed.append(rec)
            if not closed and not temp_closed:
                counts[kind] += 1
            # A row that carries a Latin alias is filed under that too, so a
            # foreigner typing "Canton Tower" finds 广州塔. Nothing is
            # transliterated: if the data has no Latin form, the row keeps only
            # the keys its own name can make.
            keys = shard_keys(name)
            alias = r.get('alias')
            if isinstance(alias, str) and alias.strip():
                for k in shard_keys(alias):
                    if k not in keys:
                        keys.append(k)
            for k in keys:
                q[k][slug].append(rec)
            a = rec[1]
            if a and plausible(a):
                areas[shard_letter(a)][(a, slug)] += 1
        places[slug] = {'c': city, 'r': packed}
        # `rows` is a denominator, so it counts every row in the file. It used to count
        # only the rows that were not closed, which read as a stale file the moment a
        # closed row appeared: Bengaluru holds 862 and the index said 861. open and closed
        # are the split, for anything that needs them.
        _file_rows = len([r for r in (rows or []) if isinstance(r, dict)])
        if len(packed) != _file_rows:
            raise SystemExit('%s: %d rows packed against %d in the file - the index would '
                             'count a different population' % (base, len(packed), _file_rows))
        _open = sum(1 for rec in packed if len(rec) < 8)
        rows_total += _file_rows
        e = entries.get(base)
        if e is None and packed:
            # A city file with rows and no entry is a city the list has forgotten.
            # That happens when a file is emptied, leaves the list, and is filled
            # again later - the file is the truth, so the entry is rebuilt from its
            # own first row rather than the city staying invisible until somebody
            # remembers to add it back by hand.
            first = (rows or [{}])[0]
            e = {'city': (str(first.get('city') or '').strip() or
                          slug.replace('-', ' ').title()),
                 'country': str(first.get('country') or '').strip(),
                 'file': base, 'group': 'city',
                 'state': str(first.get('state') or '').strip()}
            index['index'].append(e)
            entries[base] = e
            added_cities.append(e['city'])
        if e:
            e['rows'] = _file_rows
            e['open'] = _open
            e['closed'] = _file_rows - _open
            for kind in ('eat', 'sight', 'activity'):
                e[kind] = counts.get(kind, 0)
            e['areas'] = len({a for a in (area_of(r) for r in rows or []) if a and plausible(a)})
            # photo is the number of rows carrying a frame: a pushed photo_file or
            # a remote imgs[0]. It used to be an ingest leftover that never moved.
            # A frame can arrive three ways: the pushed photo_file, imgs, or
            # the older photo/photos pair that Washington DC still carries. A
            # photo_file-only check reads a whole city as unframed.
            e['photo'] = sum(1 for r in rows or [] if framed_row(r))
            # hours is the number of rows carrying a week table, which is what the
            # city card and the hours census count. It was being carried over from
            # an older file and never recomputed, so Riga read 0 with 123 tables in
            # its rows and Zaragoza read 0 with 77.
            e['hours'] = sum(1 for r in rows or []
                             if isinstance(r.get('hours_week'), dict) and r['hours_week'])

    if added_cities:
        # Said out loud: a city coming back to the list is a change to the front
        # page, and a silent one would look like a bug the other way round.
        print('adding %d cities with rows and no entry: %s' % (
            len(added_cities), ', '.join(added_cities)))

    # A thin city is the same promise one step further on: a file that holds a
    # handful of rows which are not really its own reads as a place with a list
    # when it is a spillover from the metro next door. Main's ruling, 29 Dec:
    # if the app cannot show a thin city honestly, it comes out of the city list
    # and stays reachable by search only. The file stays and its rows stay in the
    # shards; only the list entry goes, and the build says which.
    # 30 Dec: main ruled mahbubnagar back in. Three rows with ratings and Maps links
    # (Pillalamarri, KCR ECO Urban Park, Srinivasa Colony) that nobody could reach is
    # worse than a thin city on the front page, so the entry stays and the rule keeps
    # only the cities it is told to hold.
    THIN = {}
    thin = [e for e in index['index'] if e.get('file') in THIN]
    if thin:
        print('dropping %d thin cities from the list, keeping the file and its rows: %s' % (
            len(thin), ', '.join('%s (%s)' % (e.get('city'), THIN[e.get('file')]) for e in thin)))
        index['index'] = [e for e in index['index'] if e.get('file') not in THIN]
        entries = {e['file']: e for e in index['index']}

    # A city with no rows is a promise the app cannot keep: it opens to an empty
    # page. Its file stays (the scan may fill it later, and it comes back then);
    # the entry leaves the list, and the build says which ones left.
    empty = [e for e in index['index'] if not (e.get('rows') or 0)]
    if empty:
        print('dropping %d empty cities: %s' % (
            len(empty), ', '.join('%s (%s)' % (e.get('city'), e.get('file')) for e in empty)))
        index['index'] = [e for e in index['index'] if (e.get('rows') or 0) > 0]
        entries = {e['file']: e for e in index['index']}

    # write the shards
    for d in ('q', 'places', 'areas', 'attr'):
        os.makedirs(os.path.join(IDX, d), exist_ok=True)
    # One file per first letter, keyed inside by the three-letter key, which is
    # what the app asks for: q/<letter>.json -> {k: {<key>: {slug: rows}}}.
    # v184 packed the shards this way and the app has read them this way since.
    # A build that wrote one file per key instead left q/s.json missing and the
    # app saying "the search index did not load" for every query.
    # One file per three-letter key: q/res.json -> {k: {res: {slug: rows}}},
    # and the app asks for exactly the key it needs. A letter file was one
    # download for every query in that letter - 623 KB for s - while the median
    # key is 0.3 KB and the worst, res, is 160 KB.
    old_q = set(os.listdir(os.path.join(IDX, 'q')))
    for k, by_city in q.items():
        with open(os.path.join(IDX, 'q', k + '.json'), 'w') as fh:
            json.dump({'k': {k: by_city}}, fh, ensure_ascii=False, separators=(',', ':'))
        old_q.discard(k + '.json')
    # The letter files the app used to ask for are dead weight now: 24 MB of
    # them. Only those 27 go; the key files stay put.
    for stale in sorted(old_q):
        if len(stale) == 6 and stale.endswith('.json'):
            os.remove(os.path.join(IDX, 'q', stale))
    if unknown_kinds:
        for base, i, kind, name in unknown_kinds[:10]:
            print('UNKNOWN KIND: %s row %d %r is kind %r; the app would file it under eat'
                  % (base, i, name, kind), file=sys.stderr)
        print('BUILD FAILED: %d row(s) carry a kind the app does not know (%s); '
              'add the kind to the app before building' % (len(unknown_kinds), sorted({k for _, _, k, _ in unknown_kinds})),
              file=sys.stderr)
        return 3
    # A city file with rows that the list has forgotten is invisible to every
    # surface: no tab, no search, no count. The loop above rebuilds an entry for
    # such a file, so anything still missing here is a fault in that path, and the
    # build stops rather than shipping a city nobody can reach.
    listed = {e.get('file') for e in index['index']}
    forgotten = sorted(b for b in (os.path.basename(f) for f in files)
                       if b not in listed and places.get(b[:-5], {}).get('r'))
    if forgotten:
        for b in forgotten[:10]:
            print('CITY NOT IN THE LIST: %s holds %d row(s) and index.json does not name it'
                  % (b, len(places[b[:-5]]['r'])), file=sys.stderr)
        print('BUILD FAILED: %d non-empty city file(s) missing from index.json' % len(forgotten),
              file=sys.stderr)
        return 3
    for slug, payload in places.items():
        with open(os.path.join(IDX, 'places', slug + '.json'), 'w') as fh:
            json.dump(payload, fh, ensure_ascii=False, separators=(',', ':'))
    old_a = set(os.listdir(os.path.join(IDX, 'areas')))
    for letter, counter in areas.items():
        items = [[name, slug, n] for (name, slug), n in counter.most_common() if n >= 2]
        with open(os.path.join(IDX, 'areas', letter + '.json'), 'w') as fh:
            json.dump({'a': items}, fh, ensure_ascii=False, separators=(',', ':'))
        old_a.discard(letter + '.json')
    for stale in old_a:
        os.remove(os.path.join(IDX, 'areas', stale))
    with open(os.path.join(IDX, 'cats.json'), 'w') as fh:
        json.dump(sorted(cats), fh, ensure_ascii=False, separators=(',', ':'))

    stamp = time.strftime('%Y%m%d-%H%M', time.gmtime())
    area_total = sum(1 for c in areas.values() for _k, n in c.items() if n >= 2)
    attrs = len(os.listdir(os.path.join(IDX, 'attr')))
    # The city count is the list the app draws, not the number of files on disk:
    # an empty file is not a city on the front page.
    # 31 Dec: rows counts every row in the files, closed ones included, because the index
    # exists to answer how big the atlas is and that does not change when a venue shuts. The
    # open count sits beside it under a name that says what it is, so nothing has to test the
    # packed record's length to find out - and rows minus open_rows is the closed count the
    # reopening watch otherwise derives by scanning every file.
    open_total = sum(e.get('open') or 0 for e in index['index'])
    # A temporarily closed row is not open and not closed: it is waiting. Counting it in
    # closed_rows would put it back in the field this state exists to keep it out of.
    closed_total = rows_total - open_total - temp_closed_total
    manifest = {'cut': stamp + ' / %d rows live' % rows_total, 'cities': len(index['index']),
                'rows': rows_total, 'open_rows': open_total, 'closed_rows': closed_total,
                'temp_closed_rows': temp_closed_total,
                'areas': area_total, 'attrs': attrs, 'cats': len(cats),
                'inputs': _digest}
    with open(os.path.join(IDX, 'manifest.json'), 'w') as fh:
        json.dump(manifest, fh, ensure_ascii=False, separators=(',', ':'))

    # the data stamp: every client refetches when this moves
    index['generated'] = time.strftime('%Y-%m-%dT%H%M', time.gmtime())
    index['cities'] = len(index['index'])
    index['rows'] = rows_total
    index['open_rows'] = open_total
    index['closed_rows'] = closed_total
    index['temp_closed_rows'] = temp_closed_total
    with open(index_path, 'w') as fh:
        json.dump(index, fh, ensure_ascii=False, indent=1)
    slug_guard(entries)
    sync_menu_files(root_dir)
    bump_page_stamp()
    sync_service_worker(root_dir)
    write_stamp_record(stamp, _digest, root_dir)
    print('built', manifest, 'generated', index['generated'])
    report_dirty_outputs()

if __name__ == '__main__':
    sys.exit(main())
