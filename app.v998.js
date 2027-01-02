'use strict';

const DATA_DIR = 'data/cities/';
/* The city positions are their own file, so they carry their own stamp: a
   phone that asked for it while it was missing must not keep the miss. It
   moves with every build, which is at least as often as the file does. */
const GEO_V = '144';
/* Data changes without the shell changing, so every data URL carries the cut
   it was built against. A push is a new URL, which no cache can answer from
   the old one, and the previous copy simply stops being asked for.
   Set by stampdata.sh at build time. */
let DATA_V = '20261226-1605-88705';   /* replaced at boot from the live index */
const PHOTO_DIR = 'data/photos/';
/* Photographs live in their own repository, served from raw GitHub, so this
   repo stays inside GitHub Pages' 1 GB and the photo repo stays free of
   jsDelivr's 50 MB package cap. One constant: moving the store again, to a
   second Pages repo or anywhere else, is this line and nothing else. */
const PHOTO_BASE = 'https://raw.githubusercontent.com/harshucheri/atlas-photos/main/';
/* A file that is still only in this repo answers from here, so the move can be
   partial without a single card losing its photograph. */
/* The card is a thumbnail and takes the w400 image the data now carries. The
   place page draws the same photograph across the whole screen and opens it in
   the viewer, so there it asks the same URL for the large frame. One field, two
   sizes, no second copy to keep in step. */
function heroURL(u) {
  const s = String(u || '');
  return /[?&=]w\d+$/.test(s) ? s.replace(/=w\d+$/, '=w1200') : s;
}
/* A replaced frame keeps its path, so the URL carries the file's own content hash:
   without it a browser that already holds the old bytes keeps showing them, and a
   reader who knows the frame was fixed reads that as the fix not landing. The build
   writes one small map per city; until it arrives a URL simply has no version. */
const PHOTO_V = Object.create(null);
const PHOTO_V_LOADING = new Map();
function loadPhotoVersions(dir) {
  if (PHOTO_V_LOADING.has(dir)) return PHOTO_V_LOADING.get(dir);
  const p = fetch(dq('data/photov/' + dir + '.json'), { cache: 'default' })
    .then(res => (res.ok ? res.json() : {}))
    .then(d => { for (const k in d) PHOTO_V[k] = d[k]; return d; })
    .catch(() => ({}))
    .finally(() => PHOTO_V_LOADING.delete(dir));
  PHOTO_V_LOADING.set(dir, p);
  return p;
}
function photoURL(own) {
  const p = String(own || '').trim().replace(/^\/+/, '');
  if (!p) return '';
  /* The map is keyed by file name and fetched per city, which is the same directory
     the path names: photos/<city>/<file>. */
  const v = PHOTO_V[p.slice(p.lastIndexOf('/') + 1)];
  /* No map for this folder means no per-file hash. Fall back to the data version rather
     than to nothing: an unversioned URL is the one that can serve a replaced frame for
     ever, and a version that changes with the build is still a version. */
  const fallback = (typeof DATA_V === 'string' && DATA_V && DATA_V !== 'dev') ? DATA_V : '';
  const tag = v || fallback;
  return PHOTO_BASE + p + (tag ? '?v=' + tag : '');
}
function photoLocal(own) {
  const p = String(own || '').trim().replace(/^\/+/, '');
  return p ? dq('data/' + p) : '';
}
/* A throttled image is not a missing image. jsDelivr answers a burst with an
   error status now and then; one quiet retry turns that into a slow picture
   instead of a hole. Capture phase, so the per-element handlers only see a
   real failure. */
document.addEventListener('error', e => {
  const img = e.target;
  if (!img || img.tagName !== 'IMG') return;
  const src = img.currentSrc || img.src || '';
  if (!src || src.indexOf(PHOTO_BASE) !== 0) return;
  const n = Number(img.dataset.retries || 0);
  if (n >= 2) return;
  img.dataset.retries = String(n + 1);
  e.stopImmediatePropagation();
  setTimeout(() => { img.src = src + (src.indexOf('?') < 0 ? '?' : '&') + 'r=' + (n + 1); }, 700 * (n + 1));
}, true);
/* Two cover files, one job each. The slim map is slug to file, which is all a
   card needs; the full index also carries the photographer, the licence and the
   source page, and is only fetched by a page that prints a credit. */
const COVER_SLIM = 'data/covers/slim.json';
const COVER_INDEX = 'data/covers/index.json';
const LS_ADDED = 'gp.added.v1';
const LS_SAVED = 'gp.saved.v1';
const LS_RECENT = 'gp.recent.v1';
const LS_LAST = 'gp.last.v1';
const SESSION_KEY = 'gp.session.v1';
/* Four tabs, fixed. Anything a row calls nightlife or a day trip is folded into
   the tab it belongs to, and nothing else ever adds a fifth. */
const KIND_META = {
  eat: { label: 'Dining', tab: 'eat', count: 'to eat', plural: 'places to dine' },
  sight: { label: 'Sights', tab: 'sights', count: 'to see', plural: 'sights' },
  activity: { label: 'Activities', tab: 'activities', count: 'to do', plural: 'activities' },
  hotel: { label: 'Hotels', tab: 'hotels', count: 'to stay', plural: 'hotels' }
};
const KIND_ORDER = ['eat', 'sight', 'activity', 'hotel'];
const KIND_FOLD = {
  nightlife: 'eat', bar: 'eat', pub: 'eat', cafe: 'eat', food: 'eat', drink: 'eat',
  restaurant: 'eat', dhaba: 'eat', bakery: 'eat',
  daytrip: 'sight', landmark: 'sight', attraction: 'sight', sightseeing: 'sight',
  shop: 'sight', shopping: 'sight', market: 'sight', mall: 'sight', bazaar: 'sight', store: 'sight',
  event: 'activity', experience: 'activity', tour: 'activity', adventure: 'activity',
  stay: 'hotel', lodging: 'hotel', guesthouse: 'hotel', hostel: 'hotel', resort: 'hotel'
};

/* The same hotel can arrive from the city file and from the hotels layer with
   booking parameters on one link and not the other, so compare the link
   itself with its query and fragment stripped, and use the place id when the
   link carries one. */
function rowLinkKey(row) {
  const link = String((row && row.link) || '').trim();
  const pid = /(?:query_)?place_id[:=]([A-Za-z0-9_-]+)/.exec(link);
  if (pid) return 'p:' + pid[1];
  if (!link) return '';
  return 'l:' + link.split('#')[0].split('?')[0].replace(/\/+$/, '').toLowerCase();
}

function canonKind(kind) {
  const k = String(kind || '').toLowerCase().trim();
  return KIND_FOLD[k] || k;
}
function kindMeta(kind) {
  const k = canonKind(kind);
  if (KIND_META[k]) return KIND_META[k];
  return { label: k ? k.charAt(0).toUpperCase() + k.slice(1) : 'Sights', tab: '', count: 'to see', plural: 'places' };
}
function kindTab(kind) { return kindMeta(kind).tab || 'eat'; }
function tabToKind(tab) {
  for (const k in KIND_META) if (KIND_META[k].tab === tab) return k;
  return 'eat';
}
function cityKinds(all) {
  const present = new Set(all.map(r => canonKind(r.kind)));
  return KIND_ORDER.filter(k => present.has(k));
}

const state = {
  entries: [],
  countries: [],
  browseCountry: null,
  browseMore: false,
  index: null,
  rows: new Map(),
  loading: new Map(),
  added: readAdded(),
  saved: readSaved(),
  recent: readRecent(),
  covers: {},
  coversReady: false,
  coversFull: false,
  coverWaiters: [],
  credits: null,
  hotels: new Map(),
  geo: null,
  photoCache: new Map(),
  photoLoading: new Map(),
  menus: new Map(),
  menuLoading: new Map(),
  filters: { minRating: 4, minReviews: 0, priceBand: 'any', diet: 'all', menuDiet: readMenuDiet(), cats: new Set(), serves: new Set(), openNow: false },
  search: { q: '', rows: null, loading: false, error: null, areaIndex: null,
            attr: null, attrId: null, attrRows: null, attrSet: null, attrLoading: null },
  suggest: { list: null, started: false, rows: null, rowsLoading: null },
  currencyPick: null,
  rates: null,
  current: null,
  lastTab: null,
  repaint: null,
  /* The order he chose. Recommended is the page as it was. */
  sort: 'rec',
  /* The area the reader picked on a city page, and the city it belongs to, so
     the choice survives a tab change and does not follow them to another city. */
  areaPick: null,
  pickSlug: null
};
let routeToken = 0;
let lastRoute = '';

/* Back should land where the reader left off, not at the top. Each list screen
   keeps its own offset: the browse, every city tab, and every search. */
const scrollMemo = new Map();
let screen = 'home';
let restoring = false;
let restoreSeq = 0;
let restoreTimer = 0;
let pendingRestore = 0;
let restoreCancel = false;

/* If the reader starts scrolling themselves, stop putting them back. */
for (const ev of ['pointerdown', 'wheel', 'touchstart', 'keydown']) {
  window.addEventListener(ev, () => {
    if (!restoring) return;
    restoreCancel = true;
    pendingRestore = 0;
    restoring = false;
  }, { passive: true });
}

function screenKey() {
  const parts = (location.hash.replace(/^#/, '') || '/').split('/').filter(Boolean);
  if (parts[0] === 'city' && parts[1]) return 'city:' + parts[1] + ':' + (parts[2] || '');
  if (parts[0] === 'p') return 'place:' + (parts[1] || '') + ':' + (parts[2] || '');
  if (parts[0] === 'h') return 'hotel:' + (parts[1] || '') + ':' + (parts[2] || '');
  if (parts[0] === 'near') return 'near:' + (parts[1] || '');
  if (parts[0] === 's') return 'search:' + decodeURIComponent(parts.slice(1).join('/') || '').toLowerCase();
  if (parts[0] === 'saved') return 'saved';
  if (parts[0] === 'add') return 'add';
  return 'home';
}

function rememberScroll() {
  if (!restoring) scrollMemo.set(screen, window.scrollY);
}

/* Put the reader back on an offset and keep them there for a moment. The browse
   grid builds itself as you scroll and covers arrive after the paint, so one
   scrollTo is not enough on a phone: the page can shrink under it a frame
   later and clamp to the top. Grow what can grow, re-apply every frame until
   the offset sticks, then stop. */
/* The shell asks for smooth scrolling so in-page jumps glide, but a restore
   must be instant: a smooth one is an animation that any tap or repaint
   cancels, and then the reader is left at the top. */
function jumpTo(y) {
  const root = document.documentElement;
  const prev = root.style.scrollBehavior;
  root.style.scrollBehavior = 'auto';
  window.scrollTo(0, y);
  root.style.scrollBehavior = prev;
}

function applyScroll(y, tries) {
  if (restoreCancel) { restoring = false; return; }
  let guard = 0;
  while (document.documentElement.scrollHeight < y + window.innerHeight && guard++ < 140) {
    if (typeof state.growList === 'function') state.growList();
    else if (typeof state.growBrowse === 'function') state.growBrowse();
    else break;
  }
  jumpTo(y);
  if (Math.abs(window.scrollY - y) <= 1) { pendingRestore = 0; restoring = false; return; }
  if (tries <= 0) { pendingRestore = y; restoring = false; return; }
  requestAnimationFrame(() => applyScroll(y, tries - 1));
}

function restoreScroll(key) {
  const y = scrollMemo.get(key) || 0;
  restoreSeq++;
  clearTimeout(restoreTimer);
  pendingRestore = 0;
  restoreCancel = false;
  if (!y) { jumpTo(0); restoring = false; return; }
  restoring = true;
  applyScroll(y, 40);
}

/* A list that paints after the route runs (search results) asks for the offset
   again once it is there. */
function settleRestore() {
  if (!pendingRestore || restoreCancel) return;
  const y = pendingRestore;
  restoring = true;
  applyScroll(y, 24);
}

/* ---------- DOM ---------- */

function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  if (attrs) {
    for (const k in attrs) {
      const v = attrs[k];
      if (v === null || v === undefined || v === false) continue;
      if (k === 'class') el.className = v;
      else if (k === 'text') el.textContent = v;
      else if (k === 'html') el.innerHTML = v;
      else if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2), v);
      else if (k === 'dataset') Object.assign(el.dataset, v);
      else el.setAttribute(k, v === true ? '' : v);
    }
  }
  for (const kid of kids.flat()) {
    if (kid === null || kid === undefined || kid === false) continue;
    el.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  }
  return el;
}
const $ = (sel, root = document) => root.querySelector(sel);
const num = n => (n == null ? '' : Number(n).toLocaleString());

const SVGNS = 'http://www.w3.org/2000/svg';
const ICON = {
  search: '<circle cx="11" cy="11" r="6.6"/><path d="M16.1 16.1l4.4 4.4"/>',
  heart: '<path d="M12 20.2C9.2 17.9 4.2 14.2 4.2 10.3A4.3 4.3 0 0 1 12 7.3a4.3 4.3 0 0 1 7.8 3c0 3.9-5 7.6-7.8 9.9z"/>',
  plus: '<path d="M12 5.5v13M5.5 12h13"/>',
  back: '<path d="M14.5 5.5L8 12l6.5 6.5"/>',
  go: '<path d="M9 5.5l6.5 6.5L9 18.5"/>',
  star: '<path d="M12 3.4l2.7 5.5 6.05.88-4.38 4.27 1.04 6.02L12 17.22l-5.41 2.85 1.04-6.02L3.25 9.78l6.05-.88z"/>',
  share: '<path d="M12 15.2V3.8M8.6 7.2L12 3.8l3.4 3.4"/><path d="M5 13.4v5.4a1.4 1.4 0 0 0 1.4 1.4h11.2a1.4 1.4 0 0 0 1.4-1.4v-5.4"/>',
  near: '<circle cx="12" cy="12" r="3.2"/><circle cx="12" cy="12" r="8"/><path d="M12 1v2.4M12 20.6V23M1 12h2.4M20.6 12H23"/>',
  pin: '<path d="M12 20.6c3.9-4.1 6.4-7.4 6.4-10.4a6.4 6.4 0 1 0-12.8 0c0 3 2.5 6.3 6.4 10.4z"/><circle cx="12" cy="10" r="2.3"/>',
  out: '<path d="M14.6 4.2h5.2v5.2M19.8 4.2l-7.9 7.9"/><path d="M18 13.7v5a1.3 1.3 0 0 1-1.3 1.3H5.3A1.3 1.3 0 0 1 4 18.7V7.3A1.3 1.3 0 0 1 5.3 6h5"/>',
  close: '<path d="M6.6 6.6l10.8 10.8M17.4 6.6L6.6 17.4"/>',
  filter: '<path d="M4 7.2h16M7.2 12h9.6M10.4 16.8h3.2"/>',
  copy: '<rect x="8.8" y="8.8" width="10.8" height="10.8" rx="2.2"/><path d="M15.2 5.4H6.6A2.2 2.2 0 0 0 4.4 7.6v8.6"/>',
  /* The marks a card without a photograph carries. Drawn, not lettered: a
     single initial reads as a picture that failed to load. */
  eat: '<path d="M7 3.5v7.2a2 2 0 0 0 4 0V3.5M9 10.7V20.5"/><path d="M16.6 3.5c-1.5 1.6-2 3.4-2 5.4 0 1.7.7 2.8 2 3.1V20.5"/>',
  sight: '<rect x="3.2" y="7" width="17.6" height="12.4" rx="2.6"/><path d="M8.4 7l1.5-2.4h4.2L15.6 7"/><circle cx="12" cy="13.1" r="3.4"/>',
  do: '<path d="M4 9.2a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v1.4a1.7 1.7 0 0 0 0 3.4v1.4a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-1.4a1.7 1.7 0 0 0 0-3.4z"/><path d="M13.4 7.2v9.6"/>',
  stay: '<path d="M3.4 18.4v-8M3.4 13.6h17.2v4.8M20.6 18.4v-3.2a2.4 2.4 0 0 0-2.4-2.4H9.6v3.2"/><circle cx="6.6" cy="11.2" r="1.7"/>'
};
/* One glyph per kind of place, so a card with no photograph still says what it
   is without shouting a letter. */
function glyphFor(row) {
  const k = canonKind(row.kind);
  return k === 'sight' ? 'sight' : k === 'activity' ? 'do' : k === 'hotel' ? 'stay' : 'eat';
}
function icon(name, cls) {
  const el = document.createElementNS(SVGNS, 'svg');
  el.setAttribute('viewBox', '0 0 24 24');
  el.setAttribute('class', 'ic' + (cls ? ' ' + cls : ''));
  el.setAttribute('aria-hidden', 'true');
  el.innerHTML = ICON[name] || '';
  return el;
}

/* ---------- the stall recorder ----------
   If the page ever stops responding, this is what it was doing when it
   stopped. It is cheap: a step name, a clock, and how many images are in
   flight. #/diag shows it, and window.atlasDiag() returns it, so a phone that
   freezes can be asked a question instead of guessed at. */
const DIAG = { step: 'boot', since: Date.now(), steps: [], images: 0, peak: 0, errors: [] };
function diagStep(name) {
  DIAG.step = name;
  DIAG.since = Date.now();
  DIAG.steps.push(name + ' @' + new Date().toISOString().slice(11, 19));
  if (DIAG.steps.length > 40) DIAG.steps.shift();
}
function diagImage(delta) {
  DIAG.images = Math.max(0, DIAG.images + delta);
  if (DIAG.images > DIAG.peak) DIAG.peak = DIAG.images;
}
function diagReport() {
  const build = document.getElementById('build');
  return {
    build: build ? build.textContent.trim() : '?',
    step: DIAG.step,
    forMs: Date.now() - DIAG.since,
    imagesInFlight: DIAG.images,
    imagesPeak: DIAG.peak,
    cards: document.querySelectorAll('.place, .hotelcard').length,
    scrollY: window.scrollY,
    docHeight: document.documentElement.scrollHeight,
    viewport: window.innerWidth + 'x' + window.innerHeight,
    steps: DIAG.steps.slice(-12),
    errors: DIAG.errors.slice(-5)
  };
}
window.atlasDiag = diagReport;

/* "It paints but it will not move" has only a few possible causes, and these
   two rows tell them apart without asking anyone to guess: whether the page is
   allowed to scroll at all, and whether a scroll this page performs itself
   actually moves it. */
function diagScroll() {
  const max = document.documentElement.scrollHeight - window.innerHeight;
  if (max < 4) return 'nothing below the fold (page is one screen)';
  const before = window.scrollY;
  try { window.scrollTo({ top: Math.min(max, before + 300), behavior: 'instant' }); } catch (e) { window.scrollTo(0, Math.min(max, before + 300)); }
  const after = window.scrollY;
  if (before !== after) { try { window.scrollTo({ top: before, behavior: 'instant' }); } catch (e) { window.scrollTo(0, before); } }
  return after > before ? 'moved to ' + after + ' (of ' + max + ')' : 'did not move (max ' + max + ')';
}
function diagBox() {
  const cs = getComputedStyle(document.documentElement);
  const bs = getComputedStyle(document.body);
  const se = document.scrollingElement || document.documentElement;
  return {
    htmlOverflow: cs.overflowX + ' / ' + cs.overflowY,
    bodyOverflow: bs.overflowX + ' / ' + bs.overflowY,
    htmlHeight: cs.height,
    bodyHeight: bs.height,
    bodyPosition: bs.position,
    touchAction: bs.touchAction,
    scroller: (se.tagName || '?').toLowerCase(),
    scrollerHeight: se.scrollHeight + ' of ' + window.innerHeight
  };
}
window.addEventListener('error', e => {
  if (DIAG.errors.length < 20) DIAG.errors.push(String(e.message || 'error') + ' @' + DIAG.step);
});

/* ---------- money ----------
   Prices are stored as text in the currency the source quoted (rupees for the
   Indian data, the local currency elsewhere). The reader can switch the display
   currency; conversion uses one rate set, fetched daily from a keyless feed and
   cached, with the bundled file as the fallback. Converted prices are marked
   approximate and the rate date is always shown. */

const CURRENCIES = [
  ['INR', '₹', 'Indian rupee'], ['USD', '$', 'US dollar'], ['GBP', '£', 'Pound sterling'],
  ['EUR', '€', 'Euro'], ['AED', 'AED', 'UAE dirham'], ['SGD', 'S$', 'Singapore dollar'],
  ['THB', '฿', 'Thai baht'], ['IDR', 'Rp', 'Indonesian rupiah']
];
const SYMBOL_TO_CODE = { '₹': 'INR', '$': 'USD', '£': 'GBP', '€': 'EUR', '฿': 'THB', 'Rp': 'IDR' };
const RATES_URL = 'https://open.er-api.com/v6/latest/INR';
const RATES_TTL = 24 * 60 * 60 * 1000;

/* The currency follows the place in front of you, not the last thing picked
   somewhere else: a Delhi page reads in rupees because Delhi is in India, not
   because a reader once chose dollars in Lisbon. A pick on a page holds for
   that country while the app is open and is never carried across borders. */
const COUNTRY_CURRENCY = {
  'india': 'INR', 'pakistan': 'PKR', 'bangladesh': 'BDT', 'sri lanka': 'LKR', 'nepal': 'NPR',
  'maldives': 'MVR', 'united states': 'USD', 'canada': 'CAD', 'mexico': 'MXN', 'brazil': 'BRL',
  'argentina': 'ARS', 'chile': 'CLP', 'colombia': 'COP', 'peru': 'PEN', 'bolivia': 'BOB',
  'ecuador': 'USD', 'uruguay': 'UYU', 'paraguay': 'PYG', 'costa rica': 'CRC', 'panama': 'USD',
  'guatemala': 'GTQ', 'honduras': 'HNL', 'nicaragua': 'NIO', 'el salvador': 'USD',
  'dominican republic': 'DOP', 'cuba': 'CUP', 'venezuela': 'VES', 'jamaica': 'JMD',
  'trinidad and tobago': 'TTD', 'bahamas': 'BSD', 'barbados': 'BBD',
  'united kingdom': 'GBP', 'ireland': 'EUR', 'france': 'EUR', 'germany': 'EUR', 'italy': 'EUR',
  'spain': 'EUR', 'portugal': 'EUR', 'netherlands': 'EUR', 'belgium': 'EUR', 'austria': 'EUR',
  'greece': 'EUR', 'finland': 'EUR', 'slovenia': 'EUR', 'malta': 'EUR', 'cyprus': 'EUR',
  'croatia': 'EUR', 'slovakia': 'EUR', 'estonia': 'EUR', 'latvia': 'EUR', 'lithuania': 'EUR',
  'luxembourg': 'EUR', 'montenegro': 'EUR', 'switzerland': 'CHF', 'norway': 'NOK',
  'sweden': 'SEK', 'denmark': 'DKK', 'iceland': 'ISK', 'poland': 'PLN', 'czechia': 'CZK',
  'czech republic': 'CZK', 'hungary': 'HUF', 'romania': 'RON', 'bulgaria': 'BGN',
  'serbia': 'RSD', 'albania': 'ALL', 'bosnia and herzegovina': 'BAM',
  'north macedonia': 'MKD', 'turkey': 'TRY', 'russia': 'RUB', 'ukraine': 'UAH',
  'georgia': 'GEL', 'armenia': 'AMD', 'azerbaijan': 'AZN', 'kazakhstan': 'KZT',
  'uzbekistan': 'UZS', 'mongolia': 'MNT', 'china': 'CNY', 'japan': 'JPY', 'south korea': 'KRW',
  'taiwan': 'TWD', 'hong kong': 'HKD', 'macau': 'MOP', 'thailand': 'THB', 'vietnam': 'VND',
  'indonesia': 'IDR', 'malaysia': 'MYR', 'singapore': 'SGD', 'philippines': 'PHP',
  'brunei': 'BND', 'cambodia': 'KHR', 'laos': 'LAK', 'myanmar': 'MMK',
  'united arab emirates': 'AED', 'saudi arabia': 'SAR', 'qatar': 'QAR', 'kuwait': 'KWD',
  'bahrain': 'BHD', 'oman': 'OMR', 'jordan': 'JOD', 'lebanon': 'LBP', 'israel': 'ILS',
  'egypt': 'EGP', 'morocco': 'MAD', 'tunisia': 'TND', 'iran': 'IRR', 'iraq': 'IQD',
  'south africa': 'ZAR', 'kenya': 'KES', 'tanzania': 'TZS', 'ethiopia': 'ETB',
  'nigeria': 'NGN', 'ghana': 'GHS', 'uganda': 'UGX', 'rwanda': 'RWF', 'mozambique': 'MZN',
  'angola': 'AOA', 'zambia': 'ZMW', 'botswana': 'BWP', 'namibia': 'NAD', 'zimbabwe': 'ZWL',
  'mauritius': 'MUR', 'seychelles': 'SCR', 'australia': 'AUD', 'new zealand': 'NZD',
  'fiji': 'FJD'
};

/* Every currency the app may have to read or convert: the ones a reader can
   pick, plus every local currency a source can quote. */
const RATE_CODES = new Set([...CURRENCIES.map(c => c[0]), ...Object.values(COUNTRY_CURRENCY)]);
const KNOWN_CODES = RATE_CODES;
function currentCountry() {
  const c = state.current || {};
  const e = c.slug ? findEntry(c.slug) : null;
  return e ? String(e.country || '').trim() : '';
}
function localCurrency() {
  return COUNTRY_CURRENCY[currentCountry().toLowerCase()] || 'INR';
}
function displayCurrency() {
  /* The pick wins everywhere, not only in the country it was made in. A reader
     who set INR sees INR on a Paris page, and the chip reads this same function,
     so the label and the cards cannot disagree. Main's ruling, 29 Dec: the pick
     winning only at home was the option that was ruled out. */
  const pick = state.currencyPick;
  if (pick && pick.code) return pick.code;
  return localCurrency();
}
function ratesUsable(r) {
  return r && r.rates && r.rates.INR && r.base === 'INR';
}
function loadBundledRates() {
  fetch('./data/rates.json', { cache: 'default' })
    .then(res => (res.ok ? res.json() : null))
    .then(d => { if (ratesUsable(d) && !state.rates) { state.rates = d; paintCurrency(); } })
    .catch(() => { });
}
function refreshRates() {
  let cached = null;
  try { cached = JSON.parse(localStorage.getItem('gp.rates') || 'null'); } catch (e) { }
  if (ratesUsable(cached)) {
    state.rates = cached;
    if (Date.now() - (cached.savedAt || 0) < RATES_TTL) return;
  }
  fetch(RATES_URL)
    .then(res => (res.ok ? res.json() : null))
    .then(d => {
      if (!d || d.result !== 'success' || !d.rates) return;
      const slim = {
        base: 'INR', date: String(d.time_last_update_utc || '').slice(0, 16),
        source: 'open.er-api.com', savedAt: Date.now(),
        rates: {}
      };
      for (const code of RATE_CODES) if (d.rates[code]) slim.rates[code] = d.rates[code];
      if (!ratesUsable(slim)) return;
      state.rates = slim;
      try { localStorage.setItem('gp.rates', JSON.stringify(slim)); } catch (e) { }
      paintCurrency();
      if (state.repaint) state.repaint();
    })
    .catch(() => { });
}

/* Pull an amount and its currency out of the price text the data carries. */
function parsePrice(text) {
  const s = (text || '').trim();
  if (!s) return null;
  /* A booking site writes "EUR 154"; a menu writes "₹625". Both are a currency
     and an amount, and both must be read, or a foreign figure is printed raw
     under the reader's own currency chip. */
  const sym = s.match(/(₹|Rs\.?|\$|£|€|฿|Rp|AED|S\$)\s?([\d][\d,]*(?:\.\d+)?)/i);
  if (sym) {
    const amount = parseFloat(sym[2].replace(/,/g, ''));
    if (!isFinite(amount) || amount <= 0) return null;
    const raw = sym[1].toUpperCase().replace('.', '');
    let code = SYMBOL_TO_CODE[sym[1]] || null;
    if (!code) {
      if (raw === 'RS') code = 'INR';
      else if (raw === 'AED') code = 'AED';
      else if (raw === 'S$') code = 'SGD';
    }
    if (!code) return null;
    const numStart = sym.index + sym[0].lastIndexOf(sym[2]);
    return { amount, code, numStart, numEnd: numStart + sym[2].length, tokStart: sym.index, tokEnd: sym.index + sym[0].length };
  }
  const iso = s.match(/\b([A-Z]{3})\b\s?([\d][\d,]*(?:\.\d+)?)/) ||
              s.match(/([\d][\d,]*(?:\.\d+)?)\s?\b([A-Z]{3})\b/);
  if (iso) {
    const codeFirst = /^[A-Z]{3}$/.test(iso[1]);
    const code = codeFirst ? iso[1] : iso[2];
    const num = codeFirst ? iso[2] : iso[1];
    if (!KNOWN_CODES.has(code)) return null;
    const amount = parseFloat(num.replace(/,/g, ''));
    if (!isFinite(amount) || amount <= 0) return null;
    return { amount, code, numStart: iso.index, numEnd: iso.index + iso[0].length, tokStart: iso.index, tokEnd: iso.index + iso[0].length };
  }
  return null;
}

function money(amount, code) {
  const n = code === 'IDR' ? Math.round(amount) : Math.round(amount * 100) / 100;
  const opts = (code === 'IDR' || code === 'INR') ? { maximumFractionDigits: 0 } : { maximumFractionDigits: 0 };
  try {
    return new Intl.NumberFormat(undefined, Object.assign({ style: 'currency', currency: code }, opts)).format(n);
  } catch (e) {
    const sym = (CURRENCIES.find(c => c[0] === code) || ['', code])[1];
    return sym + n;
  }
}

/* Rewrite a price string into the reader's currency, keeping the rest of the
   text ("for two", "a night, taxes in") exactly as the data said it. */

/* Every price on a detail screen carries the text it was built from, so a
   currency change repaints it in place instead of waiting for a navigation. */
function repaintPrices() {
  document.querySelectorAll('[data-price]').forEach(el => {
    const src = el.getAttribute('data-price');
    if (src) el.textContent = priceText(src);
  });
}


/* A source name is a proper noun wherever it is printed. */
function proper(name) {
  const n = String(name || '').trim();
  if (!n) return n;
  const known = { district: 'District', google: 'Google', zomato: 'Zomato', swiggy: 'Swiggy',
                  booking: 'Booking.com', 'booking.com': 'Booking.com', tripadvisor: 'Tripadvisor',
                  opentable: 'OpenTable', thefork: 'TheFork', expedia: 'Expedia', agoda: 'Agoda' };
  const k = n.toLowerCase();
  if (known[k]) return known[k];
  return n.charAt(0).toUpperCase() + n.slice(1);
}

function grouped(n) {
  try { return new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 }).format(n); }
  catch (e) { return String(Math.round(n)); }
}
function priceText(text) {
  const s = (text || '').trim();
  if (!s) return s;
  const target = displayCurrency();
  const p = parsePrice(s);
  if (!p) return s;
  /* Same currency: tidy the number and leave the words around it alone. */
  if (p.code === target) {
    return s.slice(0, p.numStart) + grouped(p.amount) + s.slice(p.numEnd);
  }
  const shown = convertMoney(p.amount, p.code, target);
  if (shown == null) return s;
  /* A converted figure replaces the currency and the number together, so the
     words around it cannot disagree with the number. */
  return s.slice(0, p.tokStart) + shown + ' approx' + s.slice(p.tokEnd);
}

/* One conversion, used by every money path in the app. Null when the rate set
   cannot answer, so nothing is ever guessed. */
function convertMoney(amount, from, to) {
  if (from === to) return money(amount, to);
  const rates = state.rates && state.rates.rates;
  if (!rates || !rates[from] || !rates[to]) return null;
  return money(amount / rates[from] * rates[to], to);
}

function currencyLabel() {
  const code = displayCurrency();
  const c = CURRENCIES.find(x => x[0] === code);
  return c ? c[1] : code;
}

function paintCurrency() {
  const btn = $('#curbtn');
  if (btn) btn.textContent = displayCurrency();
  const note = $('#ratenote');
  if (note) {
    const d = state.rates && state.rates.date;
    note.textContent = d ? `Rates ${d}` : 'Rates unavailable';
  }
  for (const el of document.querySelectorAll('[data-currency-pick]')) {
    el.setAttribute('aria-pressed', String(el.dataset.currencyPick === displayCurrency()));
  }
}

function openCurrencySheet() {
  const rows = CURRENCIES.map(([code, sym, name]) =>
    h('button', {
      class: 'currow', type: 'button', 'data-currency-pick': code,
      'aria-pressed': String(displayCurrency() === code),
      onclick: () => { state.currencyPick = { country: currentCountry(), code }; closeSheet(true); paintCurrency(); if (state.repaint) state.repaint(); }
    }, h('span', { class: 'curcode' }, code), h('span', { class: 'curname' }, name), h('span', { class: 'cursym' }, sym)));
  const backdrop = h('div', { class: 'sheet-backdrop', onclick: () => closeSheet() });
  const sheet = h('div', { class: 'sheet', role: 'dialog', 'aria-modal': 'true', 'aria-label': 'Currency' },
    h('div', { class: 'sheet-head' }, h('h2', null, 'Currency')),
    h('div', { class: 'sheet-body' }, ...rows,
      h('p', { class: 'fhint', id: 'ratenote' }, '')),
    h('button', { class: 'sheet-close', type: 'button', onclick: () => closeSheet() }, 'Done'));
  $('#sheet-root').append(backdrop, sheet);
  document.body.dataset.sheet = '1';
  requestAnimationFrame(() => { backdrop.dataset.open = '1'; sheet.dataset.open = '1'; });
  paintCurrency();
}

/* ---------- storage ---------- */

function readJSON(key, fallback) {
  try { const v = JSON.parse(localStorage.getItem(key) || 'null'); return v == null ? fallback : v; }
  catch (e) { return fallback; }
}
function writeJSON(key, value) {
  try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) { /* private mode */ }
}
function readAdded() { const v = readJSON(LS_ADDED, {}); return v && typeof v === 'object' ? v : {}; }
function readSaved() { const v = readJSON(LS_SAVED, {}); return v && typeof v === 'object' ? v : {}; }
function readRecent() { const v = readJSON(LS_RECENT, []); return Array.isArray(v) ? v : []; }
function writeAdded() { writeJSON(LS_ADDED, state.added); }
function writeSaved() { writeJSON(LS_SAVED, state.saved); }
function writeRecent() { writeJSON(LS_RECENT, state.recent); }
function addedFor(slug) { return state.added[slug] || []; }

function savedKey(slug, i) { return slug + ':' + i; }
function isSaved(slug, i) { return !!state.saved[savedKey(slug, i)]; }

function snapshot(entry, row, i) {
  return {
    key: savedKey(entry.slug, i), slug: entry.slug, idx: i,
    name: row.name, area: row.area || '', city: entry.city, country: entry.country,
    kind: row.kind, category: row.category || '', rating: row.rating,
    review_count: row.review_count, price_note: row.price_note || '', at: Date.now()
  };
}
function toggleSave(snap) {
  if (state.saved[snap.key]) delete state.saved[snap.key];
  else state.saved[snap.key] = snap;
  writeSaved();
  paintNav();
  return !!state.saved[snap.key];
}
function savedCount() { return Object.keys(state.saved).length; }
function paintNav() {
  const el = $('#navcount');
  if (!el) return;
  const n = savedCount();
  el.textContent = String(n);
  el.hidden = n === 0;
  document.querySelectorAll('.save').forEach(b => {
    const on = !!state.saved[b.dataset.key];
    b.setAttribute('aria-pressed', String(on));
    b.setAttribute('aria-label', (on ? 'Saved: ' : 'Save ') + (b.dataset.name || 'place'));
  });
}

function pushRecent(entry, row, i) {
  const item = { slug: entry.slug, city: entry.city, idx: i, name: row.name, area: row.area || '', kind: row.kind, rating: row.rating };
  state.recent = [item].concat(state.recent.filter(x => !(x.slug === item.slug && x.idx === item.idx))).slice(0, 10);
  writeRecent();
}

let toastTimer = null;
function toast(msg) {
  const el = $('#toast');
  if (!el) return;
  el.textContent = msg;
  el.dataset.open = '1';
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.dataset.open = '0'; }, 2400);
}

/* ---------- cover art ----------
   No photographs ship with the data, so each city gets a drawn cover:
   three soft hills and a sun, seeded from its name so it never changes. */

const COVERS = [
  ['#efe4d0', '#e2cdaa', '#c9ad86', '#c0602f'],
  ['#e6e9df', '#cdd6c4', '#aebaa4', '#7a8a5e'],
  ['#f0ddd6', '#e3c3b8', '#c99e90', '#b8503a'],
  ['#e2e6ea', '#c6cdd6', '#a3aeba', '#5f7a94'],
  ['#f2e8cd', '#e4d3a4', '#cdb57f', '#bf8a2e'],
  ['#e9e4ef', '#d2c9e0', '#b3a6c8', '#7a6298'],
  ['#dfeae7', '#c1d7d1', '#9ab8b0', '#3d7d70'],
  ['#efe6df', '#dccabf', '#c3a89a', '#9a6a48']
];

function hash32(s) {
  let x = 2166136261;
  for (let i = 0; i < s.length; i++) { x ^= s.charCodeAt(i); x = Math.imul(x, 16777619); }
  return x >>> 0;
}
function svgEl(tag, attrs) {
  const e = document.createElementNS(SVGNS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  return e;
}
function coverArt(seed) {
  const p = hash32(String(seed));
  const pal = COVERS[p % COVERS.length];
  const svg = svgEl('svg', { viewBox: '0 0 320 160', preserveAspectRatio: 'xMidYMid slice' });
  svg.append(svgEl('rect', { x: 0, y: 0, width: 320, height: 160, fill: pal[0] }));
  const sunX = 152 + ((p >>> 4) % 128);
  const sunY = 50 + ((p >>> 11) % 14);
  const sunR = 14 + ((p >>> 17) % 8);
  svg.append(svgEl('circle', { cx: sunX, cy: sunY, r: sunR, fill: pal[3], opacity: '0.9' }));
  const y1 = 96 + ((p >>> 5) % 16);
  const y2 = 110 + ((p >>> 9) % 16);
  svg.append(svgEl('path', {
    d: 'M0 ' + y1 + ' C 66 ' + (y1 - 20) + ', 126 ' + (y1 + 14) + ', 188 ' + (y1 - 4) +
       ' S 266 ' + (y1 + 10) + ', 320 ' + (y1 - 6) + ' L320 160 L0 160 Z',
    fill: pal[2], opacity: '0.9'
  }));
  svg.append(svgEl('path', {
    d: 'M0 ' + y2 + ' C 74 ' + (y2 - 14) + ', 148 ' + (y2 + 18) + ', 224 ' + (y2 - 2) +
       ' S 286 ' + (y2 + 6) + ', 320 ' + (y2 + 2) + ' L320 160 L0 160 Z',
    fill: pal[1]
  }));
  return svg;
}

/* ---------- photos ----------
   Freely licensed photographs are optional per place. When none exists the
   drawn cover stands in, so a missing photo is never a hole in the layout. */

/* A photograph belongs to a row, not to a position. Keying by position meant
   one inserted row put every photograph below it on the wrong venue, and it
   would have looked like bad data rather than a bad lookup. A photo file may
   now key by the row's link, or by its name and area when it has no link, and
   an older file keyed by position still reads. */
function photoKeys(row) {
  const out = [];
  if (!row) return out;
  const link = String(row.link || row.url || '').trim();
  if (link) out.push('u:' + link.toLowerCase());
  const name = fold(row.name);
  if (name) out.push('n:' + name + '|' + fold(areaKey(row)));
  return out;
}

/* A photo entry has been written three ways over time: a url under "u", a path
   under "file", and a photographer under "credit" or "c". One shape from here
   on, so nothing downstream has to guess which one it got. */
function normShot(e) {
  if (!e || typeof e !== 'object') return null;
  const u = String(e.u || e.url || e.file || '').trim();
  if (!u) return null;
  return {
    u,
    credit: String(e.credit || e.image_credit || e.c || '').trim(),
    license: String(e.license || e.licence || e.l || '').trim(),
    source: String(e.source || e.s || '').trim()
  };
}

function photoIndex(d) {
  const byKey = new Map();
  const byPos = new Map();
  for (const k in d || {}) {
    const raw = d[k];
    if (!Array.isArray(raw) || !raw.length) continue;
    const list = raw.map(normShot).filter(Boolean);
    if (!list.length) continue;
    if (/^\d+$/.test(k)) byPos.set(k, list);
    else byKey.set(String(k).trim().toLowerCase(), list);
  }
  return { byKey, byPos };
}

async function loadPhotos(slug) {
  if (state.photoCache.has(slug)) return state.photoCache.get(slug);
  if (state.photoLoading.has(slug)) return state.photoLoading.get(slug);
  const p = fetch(dq(PHOTO_DIR + slug + '.json'))
    .then(res => (res.ok ? res.json() : {}))
    .catch(() => ({}))
    .then(d => { const idx = photoIndex(d); state.photoCache.set(slug, idx); return idx; })
    .finally(() => state.photoLoading.delete(slug));
  state.photoLoading.set(slug, p);
  return p;
}

/* A menu is its own small file, one per place, fetched only when the place
   page opens. Menus were 85% of a city file's weight (Bengaluru 641 KB gzipped
   against 84 KB without them) and the list never needs them. */
/* The menu key, JavaScript half. Same function as tools/menukey.py, and the two
   are checked against each other over every row by tests/menu_key_check.py.

   A menu file is named for the row's identity, not its position, so deleting a
   row cannot move a menu onto another venue. The row carries no place_id field;
   what it carries is a link, which is what the app already uses as a row's
   identity elsewhere (rowLinkKey, photoKeys). The key comes off the link:

     p-<google place id>   query_place_id= / place_id:
     d-<district slug>     district.in/dining/<city>/<venue>
     z-<zomato slug>       zomato.com/<city>/<venue>
     o-<fold>-<hash8>      anything else, hash over the whole fold

   If this and the Python side drift by one character the app 404s on every
   menu, which is why the check exists. */

const MENU_PID = /(?:query_)?place_id[:=]([A-Za-z0-9_-]+)/;
const MENU_DISTRICT = /district\.in\/dining\/[^/?#]+\/([^/?#]+)/i;
const MENU_ZOMATO = /zomato\.com\/[^/?#]+\/([^/?#]+)/i;

function menuFold(s) {
  return String(s == null ? '' : s).trim()
    .replace(/^https?:\/\//i, '')
    .split('#')[0].split('?')[0]
    .replace(/\/+$/, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

function menuHash8(s) {
  let x = 2166136261;
  for (let i = 0; i < s.length; i++) { x ^= s.charCodeAt(i); x = Math.imul(x, 16777619); }
  return (x >>> 0).toString(16).padStart(8, '0');
}

function menuKey(row) {
  const link = String((row && row.link) || '').trim();
  if (!link) return '';
  let m = MENU_PID.exec(link);
  if (m) return 'p-' + m[1].toLowerCase();
  m = MENU_DISTRICT.exec(link);
  if (m) return 'd-' + menuFold(m[1]);
  m = MENU_ZOMATO.exec(link);
  if (m) return 'z-' + menuFold(m[1]);
  const f = menuFold(link);
  if (!f) return '';
  if (f.length <= 60) return 'o-' + f;
  return 'o-' + f.slice(0, 60) + '-' + menuHash8(f);
}

/* A menu file is named for the row's identity, not its position in the city
   file, so deleting a row cannot move a menu onto another venue. No positional
   fallback: a fallback would re-open exactly the bug this replaced. */
async function loadMenu(slug, row) {
  const mk = menuKey(row);
  if (!mk) return null;
  const key = slug + ':' + mk;
  if (state.menus.has(key)) return state.menus.get(key);
  if (state.menuLoading.has(key)) return state.menuLoading.get(key);
  const p = fetch(dq('data/menus/' + slug + '/' + mk + '.json'))
    .then(res => (res.ok ? res.json() : null))
    .catch(() => null)
    .then(d => { state.menus.set(key, d); return d; })
    .finally(() => state.menuLoading.delete(key));
  state.menuLoading.set(key, p);
  return p;
}

/* The row is asked first, by its link and then by its name and area. A file
   written before either of those still answers by position, but only after no
   key matched, so a keyed file can never be overridden by a stale index. */
function photoFor(slug, i, row) {
  const m = state.photoCache.get(slug);
  if (!m) return null;
  for (const k of photoKeys(row)) {
    const hit = m.byKey.get(k);
    if (hit && hit.length) return hit;
  }
  const list = m.byPos.get(String(i));
  return list && list.length ? list : null;
}
/* The cover list is a separate file from the city list, and it is big enough
   that a card must never wait for it. So a card is drawn at once with the drawn
   art, and the photograph takes its place when the list arrives. Nothing is
   rebuilt and no list is repainted: one node is swapped for another. */
function cityCover(entry) {
  const art = coverArt(entry.city);
  /* The drawn art is built before it is placed on the page, so when the covers
     are already in hand the swap has to wait for the next frame. Without that
     wait a card or a hero drawn after the covers arrive keeps its drawing and
     never shows its photograph. */
  const put = tries => {
    const c = state.covers[entry.slug];
    if (!c || !c.f) return;
    if (!art.parentNode) {
      if (tries > 0) requestAnimationFrame(() => put(tries - 1));
      return;
    }
    const img = h('img', { class: 'cover-img', src: c.f, alt: entry.city, loading: 'lazy', decoding: 'async' });
    /* A file that will not load leaves the drawn art rather than a hole. */
    img.addEventListener('error', () => {
      if (img.parentNode) img.parentNode.replaceChild(coverArt(entry.city), img);
    });
    art.parentNode.replaceChild(img, art);
  };
  onCovers(() => put(3));
  return art;
}

/* Runs now when the covers are already in hand, later when they are not. */
function onCovers(fn) {
  if (state.coversReady) { fn(); return; }
  state.coverWaiters.push(fn);
}

function coverEntry(v) {
  /* The slim map is slug to file name; the full index is slug to an object.
     Both spellings are read the same way so either file can be served. */
  return typeof v === 'string' ? { f: v } : (v || null);
}

function setCovers(map, full) {
  const out = Object.create(null);
  for (const k in map) {
    const c = coverEntry(map[k]);
    if (c && c.f) out[k] = c;
  }
  state.covers = out;
  state.coversFull = !!full;
  if (full) state.credits = map;
}

function releaseCovers() {
  state.coversReady = true;
  diagStep('covers:' + Object.keys(state.covers).length);
  const list = state.coverWaiters;
  state.coverWaiters = [];
  for (const fn of list) { try { fn(); } catch (e) { /* one bad card is not the page */ } }
}

let coversPromise = null;
function loadCovers() {
  if (coversPromise) return coversPromise;
  coversPromise = fetch(dq(COVER_SLIM))
    .then(r => (r.ok ? r.json() : null))
    .then(d => {
      if (d && typeof d === 'object') { setCovers(d, false); return null; }
      /* No slim map on the host yet: the full index answers instead, and it
         already carries the credits, so nothing is asked for twice. */
      return fetch(dq(COVER_INDEX))
        .then(r => (r.ok ? r.json() : null))
        .then(full => { if (full) setCovers(full, true); });
    })
    .catch(() => { /* cards keep their drawn art */ })
    .then(() => releaseCovers());
  return coversPromise;
}

/* Only a page that prints a credit asks for this, and only once. */
let creditsPromise = null;
function loadCoverCredits() {
  if (state.coversFull) return Promise.resolve(state.credits || {});
  if (creditsPromise) return creditsPromise;
  creditsPromise = fetch(dq(COVER_INDEX))
    .then(r => (r.ok ? r.json() : null))
    .then(d => { state.credits = d || {}; return state.credits; })
    .catch(() => ({}));
  return creditsPromise;
}

/* The credit line fills in on its own. A city page paints its photograph from
   the slim map and names the photographer a moment later. */
function fillCredit(node, entry, c) {
  const put = src => {
    const who = ((src && src.c) || '').trim();
    const lic = ((src && src.l) || '').trim();
    if (!who && !lic) { node.hidden = true; return; }
    node.textContent = [who ? 'Cover photo ' + who : 'Cover photo', lic].filter(Boolean).join(' · ');
    node.hidden = false;
  };
  if (state.coversFull || (c && (c.c || c.l))) { put(c); return; }
  loadCoverCredits().then(d => put((d && d[entry.slug]) || c));
}

/* ---------- data ---------- */

/* A city file can arrive from another pipeline with the older field names.
   One renamed field must not blank a whole tab, so every row is read through
   here and both spellings work. */
const KIND_ALIAS = {
  restaurant: 'eat', restaurants: 'eat', cafe: 'eat', cafes: 'eat', food: 'eat', dining: 'eat',
  attraction: 'sight', attractions: 'sight', sightseeing: 'sight', landmark: 'sight',
  activity: 'activity', experience: 'activity', tour: 'activity',
  stay: 'hotel', stays: 'hotel', accommodation: 'hotel'
};

/* "about ₹1,200 for two" is a sentence, not a number. Read once here, at
   load, rather than on every sort. A row with no figure is not a row with a
   price of zero: it comes back null and sorts to the end. "Free" is a price,
   and it is nought. */
function priceNumber(v) {
  const s = txt(v).trim();
  if (!s) return null;
  if (/^free\b/i.test(s)) return 0;
  const m = s.match(/(\d[\d,]*(?:\.\d+)?)/);
  if (!m) return null;
  const n = parseFloat(m[1].replace(/,/g, ''));
  return isFinite(n) ? n : null;
}

function normalizeRow(r) {
  if (!r || typeof r !== 'object') return r;
  if (r.review_count == null && r.count != null) r.review_count = r.count;
  if (r.hours_week == null && r.hours != null) r.hours_week = r.hours;
  if (r.link == null && r.url != null) r.link = r.url;
  if (r.category == null && r.type != null) r.category = r.type;
  if (r.area == null && r.area_clean != null) r.area = r.area_clean;
  if (r.kind) {
    const k = String(r.kind).trim().toLowerCase();
    if (KIND_ALIAS[k]) r.kind = KIND_ALIAS[k];
  }
  /* A rating above five comes from a ten-point source, so it is halved to sit
     on the same scale as the rest instead of beating a five-point 4.6 by
     accident. A row with no rating comes back null. */
  r.priceNum = priceNumber(r.price_note);
  const rt = Number(r.rating);
  r.ratingNum = isFinite(rt) && rt > 0 ? (rt > 5 ? rt / 2 : rt) : null;
  return r;
}

async function loadCity(file) {
  if (state.rows.has(file)) return state.rows.get(file);
  if (state.loading.has(file)) return state.loading.get(file);
  const p = fetch(dq(DATA_DIR + file), { cache: 'default' })
    .then(res => { if (!res.ok) throw new Error('HTTP ' + res.status); return res.json(); })
    .then(async rows => {
      const list = (Array.isArray(rows) ? rows : []).map(normalizeRow);
      state.rows.set(file, list);
      /* The photo versions are waited for, not raced: a frame rendered before the
         map arrives would go out without its version and be cached that way. The map is
         keyed by photo folder, and a city's frames may sit in a folder not named after it,
         so every folder its rows point at is loaded. */
      const dirs = new Set();
      for (const r of list) {
        const own = String((r && r.photo_file) || '').trim().replace(/^\/+/, '');
        const parts = own.split('/');
        if (parts.length > 2 && parts[0] === 'photos') dirs.add(parts[1]);
      }
      await Promise.all([...dirs].map(d => loadPhotoVersions(d)));
      return state.rows.get(file);
    })
    .finally(() => state.loading.delete(file));
  state.loading.set(file, p);
  return p;
}
const HOTELS = 'data/hotels/';
/* A city's hotels can live in a file named after a wider place: Goa's two rows
   sit in goa.json, filed under the cities Calangute and Panaji. The hotels index
   says which file a city's rows are in, so the city still opens them, and only
   the rows that name that city are kept. */
let hotelIndex = null;
function loadHotelIndex() {
  if (!hotelIndex) {
    hotelIndex = fetch(dq(HOTELS + 'index.json'), { cache: 'default' })
      .then(res => (res.ok ? res.json() : null))
      .then(d => (d && d.index) || [])
      .catch(() => []);
  }
  return hotelIndex;
}

function slugOfName(s) {
  return String(s || '').trim().toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
}

/* City slugs and hotel-city slugs are the same namespace, and two places can
   share a name: Granada in Nicaragua and Granada in Spain. So a city's hotels
   are resolved through the hotels index by the city's own name and country,
   never by assuming a file that happens to be called after the slug. */
async function hotelsViaIndex(slug, entry) {
  const list = await loadHotelIndex();
  if (!list.length) return null;          /* no index: let the caller try the file */
  /* cityKey, not slugOfName: slugOfName turns each accented character into a
     hyphen, so "São Paulo" became "s-o-paulo" and stopped matching "Sao Paulo".
     The city comparison folds the raw names instead. */
  const wantCity = cityKey((entry && entry.city) || slug);
  const wantCountry = slugOfName((entry && entry.country) || '');
  let cands = list.filter(e => slugOfName(e.city) === wantCity);
  if (cands.length > 1 && wantCountry) {
    const exact = cands.filter(e => slugOfName(e.country) === wantCountry);
    if (exact.length) cands = exact;
  }
  const pick = cands[0];
  if (!pick || !pick.file) return [];      /* the index knows this city has none */
  const rows = await fetch(dq(HOTELS + pick.file), { cache: 'default' })
    .then(res => (res.ok ? res.json() : []))
    .catch(() => []);
  const out = [];
  (Array.isArray(rows) ? rows : []).forEach((r, i) => {
    if (slugOfName(r && r.city) !== wantCity) return;
    if (wantCountry && r.country && slugOfName(r.country) !== wantCountry) return;
    const row = normalizeRow(r);
    row._i = 'h' + i;          /* the id is the row's place in its own file */
    out.push(row);
  });
  return out;
}

/* Booking writes the same city three ways - "New York", "NewYork", "New York
   City" - and an exact slug comparison drops rows for it. Fold both sides the
   same way, drop a trailing "City", then require equality. A prefix rule would
   be wrong here: San Jose is a prefix of San Jose del Cabo. */
function cityKey(s) {
  return String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .toLowerCase().replace(/[^a-z0-9]+/g, '').replace(/city$/, '');
}
function sameCity(a, b) {
  const x = cityKey(a), y = cityKey(b);
  return !!x && x === y;
}

async function resolveHotels(slug, entry) {
  /* cityKey, not slugOfName: slugOfName turns each accented character into a
     hyphen, so "São Paulo" became "s-o-paulo" and stopped matching "Sao Paulo".
     The city comparison folds the raw names instead. */
  const wantCity = cityKey((entry && entry.city) || slug);
  const wantCountry = slugOfName((entry && entry.country) || '');
  /* The city's own file is the first authority: a file called after the city,
     whose rows name that city and country, is that city's list, whatever the
     index says about it. This is what keeps a stale index from halving a city's
     hotels or hiding a city it forgot to list. */
  const rows = await fetch(dq(HOTELS + slug + '.json'), { cache: 'default' })
    .then(res => (res.ok ? res.json() : null))
    .catch(() => null);
  if (Array.isArray(rows) && rows.length) {
    const marked = rows.map((r, i) => {
      const row = normalizeRow(r);
      row._i = 'h' + i;      /* the id is the row's place in its own file */
      return row;
    });
    const agree = marked.filter(r => {
      const c = cityKey(r && r.city);
      const co = slugOfName(r && r.country);
      if (c && !sameCity(c, wantCity)) return false;
      if (wantCountry && co && co !== wantCountry) return false;
      return true;
    });
    if (agree.length) return agree;
  }
  /* No file of its own, or a file that belongs to a same-named place: the
     hotels index says which file carries this city's rows. */
  const viaIndex = await hotelsViaIndex(slug, entry);
  return viaIndex || [];
}

function loadHotels(slug, entry) {
  const key = slug + '|' + ((entry && entry.country) || '');
  if (!state.hotels.has(key)) state.hotels.set(key, resolveHotels(slug, entry));
  return state.hotels.get(key);
}

function allRows(entry) {
  const base = state.rows.get(entry.file) || [];
  const added = addedFor(entry.slug);
  const out = [];
  for (let i = 0; i < base.length; i++) { base[i]._i = i; out.push(base[i]); }
  for (let j = 0; j < added.length; j++) { added[j]._i = 'a' + j; out.push(added[j]); }
  return out;
}
function findEntry(slug) { return state.entries.find(e => e.slug === slug); }

/* ---------- scoring ----------
   Strength of a row: its rating, nudged by how many reviews stand behind it.
   One point of rating is worth far more than any amount of volume, so a 4.9
   with 200 reviews still sits above a 4.3 with 40,000. The nudge is zero at
   100 reviews (the floor in the data) and grows slowly: +0.25 at 1,000,
   +0.5 at 10,000, +0.75 at 100,000. */

function strength(r) {
  const rating = r.rating == null ? 0 : r.rating;
  const rc = Math.max(r.review_count || 0, 100);
  return rating + 0.25 * Math.log10(rc / 100);
}
function sortRows(list) {
  return list.sort((a, b) =>
    floorTier(a) - floorTier(b) ||
    strength(b) - strength(a) ||
    (b.review_count || 0) - (a.review_count || 0) ||
    String(a.name).localeCompare(String(b.name)));
}
function groupRows(entry, rows, opts) {
  opts = opts || {};
  const byTown = entry.group === 'other';
  /* A sight with no rating is not a worse sight. It came from an encyclopaedia
     rather than a listing, and sorted by strength it lands under every rated
     cafe view, which for a city's most famous monument is worse than useless.
     The unrated sights lead their tab under one heading, with no number
     printed. Nothing is invented to fill the gap. */
  let landmarks = [];
  if (!opts.order && !opts.area && rows.length > 1 && rows.every(r => canonKind(r.kind) === 'sight')) {
    const un = rows.filter(r => r.rating == null);
    if (un.length >= 2) landmarks = un;
  }
  /* His own list leads the Eat tab, above everything rated. */
  const picks = (!opts.area && rows.some(r => r.pick === true)) ? rows.filter(r => r.pick === true) : [];
  const picked = new Set(picks);
  const body = (landmarks.length || picks.length)
    ? rows.filter(r => !picked.has(r) && !landmarks.includes(r))
    : rows;
  const withArea = rows.filter(r => areaKey(r)).length;
  /* Activities now carry a real category - Escape rooms, Turf and nets - rather
     than the word Activity, so that tab reads as sections. Where they do not,
     the list stays flat, which is what it was. */
  const isActivity = rows.length > 0 && rows.every(r => canonKind(r.kind) === 'activity');
  const actCats = new Set();
  for (const r of rows) {
    const c = catLabelFor(r);
    if (c && !/^activit(y|ies)$/i.test(c.trim())) actCats.add(c);
  }
  /* When a town has no real localities in the data, fall back to a few broad
     brackets by category instead of one long ungrouped list. */
  const useCat = (!byTown && withArea < rows.length * 0.4) || (isActivity && actCats.size >= 2);
  const map = new Map();
  for (const r of body) {
    const key = opts.flat
      ? ''
      : (useCat
        ? (catLabelFor(r) || (isActivity ? '' : 'Other'))
        : (byTown ? (r.city || '') : areaKey(r)));
    if (!map.has(key)) map.set(key, []);
    map.get(key).push(r);
  }
  /* A row with no neighbourhood is not put into a bucket of its own; it trails
     the list under no heading at all. */
  const groups = [];
  for (const [name, list] of map) {
    /* An order he asked for replaces the house order inside every group, so a
       neighbourhood's strip is sorted like the rest of the page. */
    if (opts.order) opts.order(list); else sortRows(list);
    const score = list.slice(0, 3).reduce((s, r) => s + strength(r), 0);
    const reviews = list.reduce((s, r) => s + (r.review_count || 0), 0);
    groups.push({ name, list, score, reviews });
  }
  /* biggest first, the same order as the neighbourhood rail above the list */
  groups.sort((a, b) => b.list.length - a.list.length || b.score - a.score || a.name.localeCompare(b.name));
  if (landmarks.length) {
    landmarks.sort((a, b) => String(a.name).localeCompare(String(b.name)));
    groups.unshift({ name: 'Landmarks', list: landmarks, score: 0, reviews: 0 });
  }
  /* No separate Picks group: the eat tab is one list, ordered by the same
     rule as everything else. The flag stays in the data, unused here. */
  void picks;
  return groups;
}

/* ---------- filters ---------- */

function catKey(r) { return (r.category || '').toLowerCase().trim(); }
function catLabel(k) { return k ? k.charAt(0).toUpperCase() + k.slice(1) : ''; }

/* The categories this guide prints. Anything else in the data - a stray
   "attraction" from a foreign sweep - is mapped to the nearest of these and
   never shown as the raw word. A generic word that only repeats the tab's own
   name is dropped, because the reader already knows they are looking at
   sights. */
const CAT_DEFINED = {
  eat: ['Restaurant', 'Cafe', 'Bar', 'Bakery', 'Dessert', 'Street food', 'Fast food', 'Pub'],
  sight: ['Museum', 'Park', 'Church', 'Other place of worship', 'Monument', 'Temple', 'Mosque',
          'Art gallery', 'Beach', 'Garden', 'Zoo', 'Lake', 'Peak and viewpoint', 'Market',
          'Bridge', 'Harbour and waterfront', 'Aquarium', 'Fort', 'Square', 'Memorial',
          'Amusement park', 'Street and neighbourhood', 'Palace', 'Ruins', 'Fountain', 'Statue'],
  activity: ['Boat tour', 'Tour', 'Amusement park', 'Shopping mall', 'Outdoors', 'Gaming', 'Wildlife',
             'Bowling', 'Sports', 'Kids activity', 'Winery', 'Cooking class', 'Adventure', 'Spa',
             'Karting', 'Cinema', 'Water park', 'Arcade', 'Theatre'],
  hotel: ['Hotel', 'Hostel', 'Guesthouse', 'Apartment', 'Resort', 'Villa', 'Homestay', 'Inn']
};
function catLabelFor(row) {
  const raw = String(row.category || '').replace(/\s+/g, ' ').trim();
  if (!raw) return '';
  const kind = canonKind(row.kind);
  const defined = CAT_DEFINED[kind] || [];
  const exact = defined.find(c => c.toLowerCase() === raw.toLowerCase());
  if (exact) return exact;
  const low = raw.toLowerCase();
  /* Nearest defined category the words point at, if any. */
  const near = defined.find(c => {
    const lc = c.toLowerCase();
    return low.indexOf(lc) >= 0 || lc.indexOf(low) >= 0;
  });
  if (near) return near;
  /* Nothing in the defined list answers to it: print the plain name for what
     kind of place it is, and never the raw word. */
  return CAT_FALLBACK[kind] || '';
}
const CAT_FALLBACK = { eat: 'Restaurant', sight: 'Sight', activity: 'Activity', hotel: 'Hotel' };

/* What a place serves, read from the flag the data actually carries. Zomato and
   District send pure_veg and veg_available; older rows say it in words. A note
   that a menu was never read ("inferred - ...") is not a flag: it is a gap, and
   a gap is never treated as evidence either way. */
function vegClass(r) {
  const raw = String(r.veg_flag || r.veg_level || '').toLowerCase().trim();
  const words = String(r.veg || '').toLowerCase().trim();
  if (!raw && !words) return '';
  if (/^inferred|not checked|not_checked/.test(raw) || /^inferred|not checked/.test(words)) return '';
  const flag = raw.replace(/[\s-]+/g, '_');
  const w = words.replace(/[\s-]+/g, '_');
  if (/veg_and_non|both_veg/.test(w) || /veg_and_non/.test(flag)) return 'options';
  if (/non_?veg|meat_only/.test(flag) || /non_?veg|meat_only|only_non/.test(w)) return 'nonveg';
  /* The newest rows say it plainly: veg_flag "veg" and veg "veg". */
  if (/pure_?veg|stated_vegetarian|^veg$|vegetarian$/.test(flag) ||
      /^veg$|^pure_?veg|^pure_vegetarian|vegetarian_kitchen|vegan_kitchen|^stated_vegetarian|^yes$/.test(w)) return 'veg';
  if (/veg_available|veg_options/.test(flag) || /veg_available|vegetarian_options|^veg_options|^likely$/.test(w)) return 'options';
  return '';
}
function vegState(r) {
  const c = vegClass(r);
  return c === 'veg' ? 'veg' : c === 'options' ? 'options' : '';
}
/* Read during the first tick, before this file's own consts are initialised,
   so the key is written out rather than referenced. */
function readMenuDiet() {
  try {
    const v = localStorage.getItem('atlas.menudiet');
    return ['veg', 'egg', 'non', 'unknown'].indexOf(v) >= 0 ? v : 'all';
  } catch (e) { return 'all'; }
}
function writeMenuDiet(v) { try { localStorage.setItem('atlas.menudiet', v); } catch (e) { } }
function readMenuVeg() {
  try { return localStorage.getItem('atlas.menuveg') === '1'; } catch (e) { return false; }
}
function writeMenuVeg(on) {
  try { localStorage.setItem('atlas.menuveg', on ? '1' : '0'); } catch (e) {}
}

/* What a dish is, from the mark a menu puts beside it. Egg is kept apart from
   both, because a vegetarian who eats eggs is choosing between three things,
   not two. */
function dishVeg(m) {
  const v = String((m && m.veg) || '').trim().toLowerCase();
  const src = String((m && m.veg_source) || '').trim().toLowerCase();
  /* A mark is a fact when the restaurant said it - a square printed beside the
     dish, or the menu's own section heading over the block - and a reading when
     we made it from the name or the heading. Both are shown, because a menu a
     vegetarian cannot use is the failure the marks exist to prevent; but the
     reading is drawn lighter and the line above the dishes says it is ours, so
     nobody mistakes our inference for the kitchen's claim. His ruling, 29 Dec,
     revised the same day: the inference was hidden, and hiding it left a page of
     question marks. */
  if (src !== 'printed' && src !== 'section' && src !== 'inferred' && src !== 'guessed') return '';
  if (!v) return '';
  if (/egg/.test(v)) return 'egg';
  if (/non|no[n-]?veg|chicken|mutton|fish|prawn|meat/.test(v)) return 'non';
  if (/veg|vegetarian|vegan/.test(v)) return 'veg';
  return '';
}

/* What a kitchen can put in front of you is a question about its menu, not
   about what kind of restaurant it is. Three fields come with every row that
   has a menu: veg_dishes, nonveg_dishes and has_veg (with has_nonveg). A row
   with no menu read carries null, which is a gap and never a no. */
function triBool(v) {
  if (v === true || v === 'true') return true;
  if (v === false || v === 'false') return false;
  return null;
}
/* The patch writes has_veg; the dish counts are the same answer in numbers, so
   a row that carries only the counts still counts. Nothing is inferred past
   what the menu said. */
function hasVeg(r) {
  const v = triBool(r.has_veg);
  if (v !== null) return v;
  return typeof r.veg_dishes === 'number' ? r.veg_dishes > 0 : null;
}
function hasNonVeg(r) {
  const v = triBool(r.has_nonveg);
  if (v !== null) return v;
  return typeof r.nonveg_dishes === 'number' ? r.nonveg_dishes > 0 : null;
}
/* His three marks, read from the menu itself: veg, egg, non-veg. Unknown dishes
   say nothing either way. A row with no menu has no marks and is kept, so a
   city nobody has read yet behaves as it always did. */
function menuMarks(r) {
  const m = Array.isArray(r && r.menu) ? r.menu : null;
  if (!m || !m.length) return null;
  let veg = false, egg = false, nonveg = false;
  for (const d of m) {
    /* Only a mark the restaurant stated counts here. A guessed one would keep a
       place in the city's Veg filter on the strength of a dish name, which is
       how the filter came to answer entirely from inference. */
    const src = String((d && d.veg_source) || '').toLowerCase();
    if (src !== 'printed' && src !== 'section') continue;
    const v = String((d && d.veg) || '').toLowerCase();
    if (v === 'veg') veg = true;
    else if (v === 'egg') egg = true;
    else if (v === 'non-veg' || v === 'nonveg') nonveg = true;
  }
  if (!veg && !egg && !nonveg) return null;
  return { veg, egg, nonveg };
}
function dietDataPresent(rows) {
  return rows.some(r => menuMarks(r) || hasVeg(r) !== null || hasNonVeg(r) !== null);
}

/* Veg keeps a place when its menu has a veg dish, and keeps every place whose
   menu nobody has read. Non-veg asks the other question and keeps the same
   unread rows, so the two overlap there: they are different questions, not
   opposites. Where the menu fields have not arrived yet, the older veg flag
   still answers, so a city that has not been patched behaves as it did. */
function dietKeep(r, diet) {
  if (diet === 'all') return true;
  const marks = menuMarks(r);
  /* Unknown is not non-veg. A row whose menu nobody has read stays in every
     diet, so an unread city behaves as it always did and an older count of
     zero never stands in for evidence. Only a menu that was read and shows
     no veg dish takes a place out of the veg filter. */
  if (!marks) return true;
  /* Veg shows veg. Veg + egg shows both, which is what he eats. Non-veg
     shows everything, so it keeps every row. */
  if (diet === 'veg') return marks.veg;
  if (diet === 'egg') return marks.veg || marks.egg;
  return true;
}
function dietMatches(r) { return dietKeep(r, state.filters.diet); }

/* A field that should be text but arrived as a structure must not throw. Hours
   come as a week map on every row that carries a menu, so "(row.hours || '')"
   followed by .trim() killed the whole place page for 257 Bengaluru rows. */
function txt(v) { return typeof v === 'string' ? v : ''; }

function priceBand(r) {
  const s = (r.price_note || '').trim();
  if (!s) return 'none';
  if (/^free/i.test(s)) return 'free';
  const m = s.match(/(\d[\d,]*(?:\.\d+)?)/);
  if (!m) return 'ticketed';
  const inr = /₹|\brs\b/i.test(s);
  if (!inr) return 'stated';
  const n = parseFloat(m[1].replace(/,/g, ''));
  if (n < 1000) return 'inr1';
  if (n < 2000) return 'inr2';
  if (n < 3000) return 'inr3';
  return 'inr4';
}
const BAND_LABEL = {
  free: 'Free', inr1: 'Under ₹1,000', inr2: '₹1,000–2,000', inr3: '₹2,000–3,000',
  inr4: '₹3,000 and up', stated: 'Price stated', ticketed: 'Ticketed', none: 'Not stated'
};
const BAND_ORDER = ['free', 'inr1', 'inr2', 'inr3', 'inr4', 'stated', 'ticketed', 'none'];

/* His bars, each one traced to what he actually said. The rows stay in the data;
   this decides only what is drawn, and no filter setting can drop below it.

   Dining - 28 Dec 10:16:35, "it was 4.2 and 1000+ reviews else 700+ ratings
   tleast but 4.7+ rating for that", restated 11:34:55 as "a range 4.2 min rating
   when 1000+ reviews otherwise if less than 1000 reviews atleast 4.7 rating but
   7000+ reveiws" (700 for 7000). A sliding line: 4.7 at 700 reviews falling to
   4.2 at 1,000, then 4.2. He approved the line shape in the same exchange.

   Sights - 28 Dec 10:18:50, "no atleast 500 visits to that site", and 10:19:04,
   "and 4.1+ rating". Five hundred reviews and a 4.1 rating, with no sliding.

   Activities - 28 Dec 10:19:23, "activities also atleast 150 people have reviewed
   it and above 4.2". One hundred and fifty reviews and a rating strictly above 4.2.

   Hotels - 26 Dec, "hotels at 8.3 or above on the 10-point Booking scale, at least
   500 reviews, and they have to look good."

   The sight line was a sliding 4.4-to-4.1 from 150 reviews between 29 Dec and
   2 Jan. It was added in commit 7ed006145, a day after he gave the numbers above,
   and the comment here claimed it as his; it was not, and it has been replaced
   with the two figures he did give. Nothing about it was ever his design choice.

   Dining is a sliding line, in his words a "number line range": below 700
   ratings nothing gets in; at 700 it needs 4.7; the requirement falls in a
   straight line to 4.2 at 1,000 ratings; above 1,000 it stays at 4.2. So 850
   ratings needs 4.45. The formula is written out in eatFloorRating below and
   nothing rounds it. */
const KIND_FLOOR = {
  eat: { sliding: true, reviewsMin: 700, ratingHigh: 4.7, ratingLow: 4.2, reviewsHigh: 1000 },
  sight: { rating: 4.1, reviews: 500 },
  activity: { rating: 4.2, reviews: 150, strictRating: true },
  /* His words, 26 Dec: "hotels at 8.3 or above on the 10-point Booking scale,
     at least 500 reviews, and they have to look good." The scale is stated on
     the row itself (rating_scale "10", source Booking.com), so 8.3 is 8.3 and
     nothing is converted. needsShot is the beauty half: a hotel with no
     photograph of itself does not render. */
  hotel: { rating: 8.3, reviews: 500, scale: 10 }
};

/* The one sliding line, his, for dining:
     reviews < 700                  -> no entry
     700 <= reviews <= 1000         -> 4.7 - (reviews - 700) / 300 * 0.5
     reviews > 1000                 -> 4.2
   A rating exactly on the line clears it. Sights used to run the same shape from
   150 reviews; that was never his and it is gone, so eating is the only kind that
   interpolates. */
function eatFloorRating(reviews, f) {
  f = f || KIND_FLOOR.eat;
  if (!(reviews >= f.reviewsMin)) return Infinity;
  if (reviews >= f.reviewsHigh) return f.ratingLow;
  return f.ratingHigh - (reviews - f.reviewsMin) / (f.reviewsHigh - f.reviewsMin) * (f.ratingHigh - f.ratingLow);
}
function meetsFloor(r) {
  const f = KIND_FLOOR[canonKind(r && r.kind)];
  if (!f) return true;
  const rating = Number(r && r.rating);
  const reviews = Number(r && r.review_count);
  if (!Number.isFinite(rating) || !Number.isFinite(reviews)) return false;
  if (f.sliding) {
    const need = eatFloorRating(reviews, f);
    return Number.isFinite(need) && rating >= need;
  }
  /* No photo test here, on hotels or anywhere else: his rule, 28 Dec - "even
     if you cant fetch photos in app due to licensing but place is good based
     on google photos never dare to remove it". A place with no picture stays
     and renders as a card without one; beauty is judged from its Google
     gallery, which decides whether it is good, never whether the row exists. */
  const clearsRating = f.strictRating ? rating > f.rating : rating >= f.rating;
  return clearsRating && reviews >= f.reviews;
}

/* The floor is an order, not an existence test. A row under the line is still
   a place in this city, and the atlas exists so a visitor finds what is there:
   it keeps its card and its numbers, and sits below the rows that clear the
   line. His ruling, 29 Dec: "a place with its own page and a real address that
   does not appear in its own city's list is, from his side, a place the app
   does not have." */
function floorTier(r) { return meetsFloor(r) ? 0 : 1; }

/* A temporary closure is its own state, not a shade of closed. closed means the venue has
   shut for good; a page that says "temporarily closed" says the opposite of permanent, and
   folding the two into one boolean told him a place was gone when it may reopen next week.
   The row carries the flag and its evidence - the date it was checked and the page that said
   so - and this reads either the full city row or the row a shard hands back. */
function isTempClosed(row) {
  return !!(row && (row.temp_closed === true || row.tempClosed === true));
}

function passes(r) {
  /* A place that has closed is kept in the file, keeps its page and its link,
     and leaves the list. Hiding beats greying: a list of places to go should
     not spend a reader's attention on a place that has shut. Deleting the field
     reopens the place. */
  if (r && r.closed === true) return false;
  /* A temporary closure is not that, so the row keeps its place in the list: it may reopen,
     and the instruction was to leave no outlet unturned. It must never read as open either -
     the card carries its own badge and the page its own status line. */
  /* His ruling, 30 Dec: "no 700 and 1000 is strict", "if it will cross such
     reviews then only tell me", "i am fine avoiding it". So the bar is not an
     order any more, it is the list: a place that does not clear it is not drawn,
     and a row with no review count goes with the rest because meetsFloor is
     already false for it. The row keeps its page and search still finds it - this
     decides what the list draws, nothing else. */
  if (!meetsFloor(r)) return false;
  const f = state.filters;
  /* The rating floor is for rated places. A sight with no rating did not fail
     it: it has no number at all, because it came from an encyclopaedia rather
     than a listing, and dropping it hides the very monuments a city is known
     for. Everything else still has to clear the floor. */
  if (r.rating != null) { if (r.rating < f.minRating) return false; }
  /* A place with no rating is still a place: it has a name, an area, a link and
     often a price. It used to be dropped unless it was a sight or one of his
     picks, which is why Bengaluru Activities claimed 105 and drew 116 rows'
     worth of nothing, and every city was short by its unrated rows. It is
     listed now and ranked under the rated ones; the card leaves the rating line
     off instead of the row leaving the page. */
  if ((r.review_count || 0) < f.minReviews) return false;
  if (f.cats.size && !f.cats.has(catLabelFor(r))) return false;
  if (!dietMatches(r)) return false;
  if (f.priceBand !== 'any' && priceBand(r) !== f.priceBand) return false;
  if (f.serves && f.serves.size) {
    /* The city list carries three flags per row, worked out from the menu when
       the data was cut, so the list can answer this without the menu itself. */
    const flags = String(r.serves || '') || (r.menu ? menuSections(r) : '');
    for (const t of f.serves) {
      if (r.menu && !r.serves) { if (!SERVES[t] || !SERVES[t].test(flags)) return false; }
      else if (flags.indexOf(SERVE_LETTER[t]) < 0) return false;
    }
  }
  /* Open now is only ever offered where the hours are good enough to answer it
     (see drawToggles), so a row that cannot say is a row with nothing to hide
     here: it stays. */
  if (f.openNow) { const o = openState(r); if (o && !o.open) return false; }
  return true;
}

/* What a place's own menu says it serves. The section headings of a published
   menu are the only evidence used: a place with no menu read answers nothing,
   and nothing is inferred from the kind of place it is. */
const SERVE_LETTER = { drinks: 'd', alcohol: 'a', dessert: 's' };
const SERVES = {
  drinks: /beverage|drink|shake|juice|coffee|tea\b|mocktail|smoothie|lassi|soda|cooler/,
  alcohol: /cocktail|wine|beer|whisk|whisky|liquor|spirit|alcohol|sangria|margarita|\brum\b|vodka|\bgin\b|tequila/,
  dessert: /dessert|ice ?cream|cake|pastry|sweet|gelato|brownie|pudding/
};
function menuSections(r) {
  const out = [];
  const m = r && r.menu;
  if (Array.isArray(m)) {
    for (const it of m) { if (it && it.sec) out.push(String(it.sec).toLowerCase()); }
  }
  return out.join(' | ');
}
function activeFilterCount() {
  const f = state.filters;
  let n = 0;
  if (f.minRating > 4) n++;
  if (f.minReviews > 0) n++;
  if (f.diet !== 'all') n++;
  if (f.priceBand !== 'any') n++;
  if (f.openNow) n++;
  n += f.cats.size;
  return n;
}
function anyFilter() { return activeFilterCount() > 0; }

/* The veg choice is remembered between visits, like the other filters. */
function readDiet() {
  try {
    const v = localStorage.getItem('atlas.diet');
    if (v === 'veg' || v === 'egg' || v === 'nonveg' || v === 'all') return v;
    return localStorage.getItem('gp.vegonly') === '1' ? 'veg' : 'all';
  } catch (e) { return 'all'; }
}
function writeDiet(v) {
  try { localStorage.setItem('atlas.diet', v); } catch (e) { }
}

function resetFilters() {
  state.filters = { minRating: 4, minReviews: 0, priceBand: 'any', diet: 'all', menuDiet: state.filters.menuDiet, cats: new Set(), serves: new Set(), openNow: false };
}

/* The page a stalled phone can be asked to open: what the app was doing, how
   many images were in flight, and the last twelve steps it reached. */
function renderDiag() {
  const view = $('#view');
  view.innerHTML = '';
  const d = diagReport();
  const cells = {};
  const row = (k, v) => {
    const val = h('span', null, String(v));
    cells[k] = val;
    return h('div', { class: 'diagrow' }, h('span', null, k), val);
  };
  view.append(h('div', { class: 'pad' },
    h('a', { class: 'backbtn', href: '#/' }, icon('back'), 'Cities'),
    h('h1', { style: 'margin-top:14px' }, 'What the app is doing'),
    h('div', { class: 'diaglist' },
      row('build', d.build), row('last step', d.step), row('for', d.forMs + ' ms'),
      row('images in flight', d.imagesInFlight), row('images peak', d.imagesPeak),
      row('cards on page', d.cards), row('scroll', d.scrollY + ' of ' + d.docHeight),
      row('scroll test', 'measuring'), row('element at centre', 'measuring'),
      row('viewport', d.viewport),
      row('page overflow', ''), row('body overflow', ''),
      row('page height', ''), row('body height', ''),
      row('body position', ''), row('touch action', ''),
      row('scrolling element', '')),
    h('p', { class: 'fnote' }, 'Recent steps: ' + (d.steps.join(' \u00b7 ') || 'none')),
    d.errors.length ? h('p', { class: 'fnote' }, 'Errors: ' + d.errors.join(' \u00b7 ')) : null,
    /* The page has to be taller than the screen for the scroll test to mean
       anything, so the measurements below run after this spacer is in. */
    h('div', { style: 'height:340px' })));

  requestAnimationFrame(() => {
    const box = diagBox();
    cells['page overflow'].textContent = box.htmlOverflow;
    cells['body overflow'].textContent = box.bodyOverflow;
    cells['page height'].textContent = box.htmlHeight;
    cells['body height'].textContent = box.bodyHeight;
    cells['body position'].textContent = box.bodyPosition;
    cells['touch action'].textContent = box.touchAction;
    cells['scrolling element'].textContent = box.scroller + ', ' + box.scrollerHeight;
    cells['element at centre'].textContent = diagUnder();
    cells['scroll test'].textContent = diagScroll();
    cells['scroll'].textContent = window.scrollY + ' of ' + document.documentElement.scrollHeight;
  });
}

/* What is actually on top at the middle of the screen. An invisible overlay
   lying over the page would paint fine and eat every gesture, and this names it
   without anybody having to guess. */
function diagUnder() {
  const x = Math.round(window.innerWidth / 2);
  const y = Math.round(window.innerHeight / 2);
  const el = document.elementFromPoint(x, y);
  if (!el) return 'nothing';
  const cls = el.className && el.className.toString ? el.className.toString().split(' ')[0] : '';
  const chain = [];
  let n = el;
  for (let i = 0; i < 3 && n; i++) { chain.push(n.tagName.toLowerCase() + (n.className && n.className.toString ? '.' + n.className.toString().split(' ')[0] : '')); n = n.parentElement; }
  return chain.join(' < ');
}

/* The licences page: what each source of a photograph allows, once, so a card
   does not have to carry a paragraph. It names only sources the guide uses. */
function renderLicences() {
  const view = $('#view');
  view.innerHTML = '';
  const entry = (name, body) => h('div', { class: 'licence-entry' },
    h('h2', { style: 'font-size:15px;margin:16px 0 4px' }, name),
    h('p', { class: 'fnote', style: 'margin:0' }, body));
  view.append(h('div', { class: 'pad' },
    h('a', { class: 'backbtn', href: '#/' }, icon('back'), 'Cities'),
    h('h1', { style: 'margin-top:14px' }, 'Photo credits and licences'),
    h('p', { class: 'fnote' },
      'A photograph from a free library carries its licence under the picture. This page says what each source allows, once, so the card only has to print the credit.'),
    entry('Wikimedia Commons',
      'The free library. A photograph comes under the licence printed beside it: CC BY and CC BY-SA allow reuse and modification as long as the credit and the licence travel with the picture; CC0, public domain and no-known-restrictions place no conditions on reuse.'),
    entry('Google Maps place galleries',
      'Most cards are illustrated from the place\u2019s own Google Maps gallery. Those pictures identify the place and are not licensed to the guide for reuse. That covers the pictures we host as well as the ones a card falls back to when no frame has been curated for that venue: those are hotlinked from the gallery, so they can change or vanish, and they carry the same rights position as the rest.'),
    entry('Booking.com',
      'Hotel photographs come from the property\u2019s Booking.com listing. They are the property\u2019s own pictures, shown to identify the hotel, not licensed for reuse.'),
    entry('Venue websites',
      'Some photographs come from the venue\u2019s own site. They are the venue\u2019s picture, used here to identify the place; the rights stay with the venue, and nothing is claimed over them.'),
    entry('District and Swiggy listings',
      'Venue photographs from a District or Swiggy listing are the listing\u2019s own images, shown to identify the venue, not licensed for reuse.'),
    h('p', { class: 'fnote', style: 'margin-top:22px' },
      'City covers are credited on the city page itself.')));
}

/* ---------- routing ---------- */

/* A screen that fails still has to be a screen. Whatever goes wrong inside a
   render, the reader gets a way out instead of the skeleton cards forever. */
function routeFailed(e) {
  try { console.error(e); } catch (x) { /* nothing to do */ }
  const view = $('#view');
  if (!view) return;
  view.innerHTML = '';
  view.append(h('div', { class: 'pad' },
    h('a', { class: 'backbtn', href: '#/' }, icon('back'), 'Cities'),
    h('div', { class: 'empty' },
      h('h2', null, 'That screen could not be drawn'),
      /* A caught error that reads like a network blip is a hazard: on 30 December a
         ReferenceError showed this sentence for fifty minutes on every city page and
         read like a temporary glitch. So the words say it is the app's fault, and the
         message itself is on screen where it can be quoted back. */
      h('p', null, 'This is a fault in the app itself, not your connection. Everything else still works.'),
      h('p', null, 'If you report it, this is the error: ' + String((e && e.message) || e || 'unknown')),
      h('p', null, h('button', { class: 'btn btn-primary', type: 'button', onclick: () => route() }, 'Try again')))));
}

function route() {
  try {
    const out = routeInner();
    if (out && typeof out.catch === 'function') out.catch(routeFailed);
    return out;
  } catch (e) { routeFailed(e); }
}

function routeInner() {
  const raw = location.hash.replace(/^#/, '') || '/';
  const parts = raw.split('/').filter(Boolean);
  /* Memo the screen being left, then stop auto-memos until the new screen has
     painted and restored: clearing the DOM clamps the page to the top and that
     scroll event would otherwise overwrite the offset we are about to restore. */
  scrollMemo.set(screen, window.scrollY);
  restoring = true;
  const seq = ++restoreSeq;
  clearTimeout(restoreTimer);
  restoreTimer = setTimeout(() => { if (seq === restoreSeq) restoring = false; }, 700);
  screen = screenKey();
  lastRoute = raw;
  document.body.dataset.screen = parts[0] || 'home';
  if (parts[0] === 'city' && parts[1]) return renderCity(decodeURIComponent(parts[1]), parts[2] || null);
  if (parts[0] === 'area' && parts[1] && parts[2]) {
    return renderCity(decodeURIComponent(parts[1]), parts[3] || null, decodeURIComponent(parts[2]));
  }
  if (parts[0] === 'p' && parts[1] && parts[2] != null) return renderPlace(decodeURIComponent(parts[1]), parts[2]);
  if (parts[0] === 'h' && parts[1] && parts[2] != null) return renderHotel(decodeURIComponent(parts[1]), parts[2]);
  if (parts[0] === 'diag') return renderDiag();
  if (parts[0] === 'licences') return renderLicences();
  if (parts[0] === 'near' && parts[1]) return renderNear(parts[1]);
  if (parts[0] === 'add') return renderAdd();
  if (parts[0] === 'saved') return renderSaved();
  if (parts[0] === 's') return renderHome(decodeURIComponent(parts.slice(1).join('/') || ''));
  return renderHome();
}
function go(hash) { state.canGoBack = true; location.hash = hash; }

/* The back arrow returns to where he came from. A page opened cold, from a
   link, still falls through to the link's own href: there is no history to
   return to, and going nowhere is worse than going home. */
document.addEventListener('click', (e) => {
  const b = e.target && e.target.closest ? e.target.closest('.backbtn') : null;
  if (!b || !state.canGoBack) return;
  e.preventDefault();
  history.back();
}, true);

/* Sorted for a reader, not for a machine: a row with no price, or no rating,
   goes to the end whichever way the order runs. Ties keep the order they came
   in, so nothing shuffles for no reason. */
function orderRows(list, key) {
  const get = key === 'price' ? (r => r.priceNum) : (r => r.ratingNum);
  const has = v => typeof v === 'number' && isFinite(v);
  list.sort((a, b) => {
    const tier = floorTier(a) - floorTier(b);
    if (tier) return tier;
    const x = get(a), y = get(b);
    if (!has(x) && !has(y)) return 0;
    if (!has(x)) return 1;
    if (!has(y)) return -1;
    return key === 'price' ? x - y : y - x;
  });
  return list;
}

/* A strip is dragged on a phone and needs handles on a page, and the same
   handles help a thumb that does not want to drag at all. Each arrow appears
   only when there is somewhere to go in that direction, and both sit at the
   vertical middle so they never fight the heart in the photograph's own
   corner. */
function stripArrows(strip) {
  const prev = h('button', { class: 'stripbtn prev', type: 'button', 'aria-label': 'Earlier places' }, icon('back'));
  const next = h('button', { class: 'stripbtn next', type: 'button', 'aria-label': 'More places' }, icon('go'));
  const room = () => Math.max(0, strip.scrollWidth - strip.clientWidth);
  const sync = () => {
    const m = room();
    prev.hidden = strip.scrollLeft <= 2;
    next.hidden = m <= 2 || strip.scrollLeft >= m - 2;
  };
  const step = dir => () => {
    const card = strip.querySelector('.place-wrap, .hotelcard');
    const w = card ? card.getBoundingClientRect().width + 10 : strip.clientWidth * 0.8;
    strip.scrollBy({ left: dir * Math.max(w, strip.clientWidth * 0.55), behavior: 'smooth' });
  };
  prev.addEventListener('click', step(-1));
  next.addEventListener('click', step(1));
  strip.addEventListener('scroll', sync, { passive: true });
  window.addEventListener('resize', sync);
  requestAnimationFrame(sync);
  return { prev, next, sync };
}

/* Every row that can run off the edge gets the same handles as the strip, so a
   reader who does not want to drag is never stuck. Applied after the row is in
   the page, because a row only knows whether it overflows once it is laid out. */
const ARROW_ROWS = '.cards.areastrip, .areapick, .arearail, .tabs, .gallery, .detail-strip';

/* Nothing is drawn larger than its source. A photograph smaller than the box it
   fills is marked soft and drawn at its own size, so the frame crops it instead
   of blowing it up: a small file reads as a tight crop, never as a blur. The
   mark is also what the data audit counts. */
function guardUpscale(img) {
  const check = () => {
    if (!img.naturalWidth || !img.isConnected) return;
    const box = img.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    const want = Math.max(box.width, box.height) * dpr;
    if (want > 0 && img.naturalWidth < want * 0.92) {
      img.dataset.soft = '1';
      img.classList.add('no-upscale');
    }
  };
  if (img.complete) check(); else img.addEventListener('load', check, { once: true });
}
function guardRow(root) {
  if (!root || !root.querySelectorAll) return;
  for (const img of root.querySelectorAll('.place-art img, .hotel-art img, .cityhero img, .cover-art img')) guardUpscale(img);
}
function attachRowArrows(root) {
  /* A handle is a convenience and must never be the reason a page fails to
     draw. Every row is wrapped in its own guard: one that cannot take handles
     is skipped and the rest still get theirs. */
  if (!root || !root.querySelectorAll) return;
  let rows;
  try { rows = [...root.querySelectorAll(ARROW_ROWS)]; } catch (e) { return; }
  for (const row of rows) {
    try {
      if (row.closest('.stripwrap') || row.dataset.arrows === '1') continue;
      if (!row.parentNode) continue;
      row.dataset.arrows = '1';
      const nav = stripArrows(row);
      const wrap = h('div', { class: 'stripwrap rows' }, row, nav.prev, nav.next);
      row.parentNode.insertBefore(wrap, row);
      nav.sync();
    } catch (e) {
      /* a row that cannot take handles keeps working as a plain scroller */
    }
  }
}

/* The area chips row sits in the sticky bar, and re-parenting it there is what
   took the tabs and the chips off the page twice. So its handles are added
   beside it, not around it: two buttons appended to the bar and positioned over
   the row's own padding. The row itself is never moved. */
function chipsArrows(row) {
  if (!row || row.dataset.arrows === '1') return;
  const bar = row.parentElement;
  if (!bar) return;
  /* The buttons are positioned against the row's own container, so that
     container has to be a containing block. On the sticky bar it already is. */
  try { if (getComputedStyle(bar).position === 'static') bar.style.position = 'relative'; } catch (e) { /* leave it */ }
  row.dataset.arrows = '1';
  const prev = h('button', { class: 'stripbtn inbar prev', type: 'button', 'aria-label': 'Earlier areas' }, icon('back'));
  const next = h('button', { class: 'stripbtn inbar next', type: 'button', 'aria-label': 'More areas' }, icon('go'));
  const place = () => {
    try {
      const rb = row.getBoundingClientRect(), bb = bar.getBoundingClientRect();
      const top = rb.top - bb.top + rb.height / 2 - 15;
      prev.style.top = next.style.top = Math.max(0, Math.round(top)) + 'px';
      const room = row.scrollWidth - row.clientWidth;
      prev.hidden = row.scrollLeft <= 2;
      next.hidden = room <= 2 || row.scrollLeft >= room - 2;
    } catch (e) { /* a bar that is not laid out yet simply waits for the next pass */ }
  };
  const step = dir => () => row.scrollBy({ left: dir * Math.max(220, row.clientWidth * 0.7), behavior: 'smooth' });
  prev.addEventListener('click', step(-1));
  next.addEventListener('click', step(1));
  row.addEventListener('scroll', place, { passive: true });
  window.addEventListener('resize', place);
  row._arrowsSync = place;
  bar.append(prev, next);
  requestAnimationFrame(place);
}

/* ---------- shared pieces ---------- */

function ratingBadge(row) {
  const side = h('div', { class: 'place-side' });
  if (row.rating != null) {
    side.append(h('span', { class: 'rating' }, icon('star', 'fill'), Number(row.rating).toFixed(1)));
  }
  if (row.review_count != null) side.append(h('span', { class: 'reviews' }, num(row.review_count)));
  return side;
}

function saveButton(entry, row, i) {
  const key = savedKey(entry.slug, i);
  const btn = h('button', {
    class: 'save', type: 'button',
    'aria-pressed': String(isSaved(entry.slug, i)),
    'aria-label': (isSaved(entry.slug, i) ? 'Saved: ' : 'Save ') + row.name,
    dataset: { key, name: row.name },
    onclick: e => {
      e.preventDefault();
      e.stopPropagation();
      const now = toggleSave(snapshot(entry, row, i));
      toast(now ? 'Saved' : 'Removed from saved');
    }
  }, icon('heart'));
  return btn;
}

/* One card, used on city pages, search results and the saved list. */

/* Photos that come with the data: a single image, or up to five for the strip.
   Anything that fails to load falls back to the cover block, never a broken
   image and never a shifted layout. */
/* A contributor's profile picture is not a photograph of the place. Google's
   galleries sometimes lead with one, and a face in the hero is worse than no
   picture at all: the row falls back to the drawn state rather than showing a
   stranger as the venue. */
const AVATAR_URL = /googleusercontent\.com\/(?:a-|a\/ACg8oc)/i;

function rowImages(row) {
  const out = [];
  const push = u => {
    u = (u || '').trim();
    if (u && !AVATAR_URL.test(u) && out.indexOf(u) < 0) out.push(u);
  };
  /* The curated frame first. A photo_file is a picture someone chose for this
     venue under the venue-as-subject rule, served from a repo we control; the
     remote imgs/img/photo are the base ingest, unvetted and hotlinked, and they
     rot when Google changes a URL. Where a row carries both, the chosen one is
     what a reader should see. */
  const own = String(row.photo_file || '').trim().replace(/^\/+/, '');
  if (own) push(photoURL(own));
  if (Array.isArray(row.imgs)) row.imgs.forEach(push);
  push(row.img);
  push(row.photo);
  return out;
}

/* The drawn mark a card carries when it has no photograph at all. */
function glyphNode(row) {
  return h('span', { class: 'place-glyph', 'aria-hidden': 'true' }, icon(glyphFor(row), 'glyphic'));
}

/* A thumbnail in the search dropdown: the frame stays, the picture only shows
   itself once it has pixels, so a dead URL leaves an empty slot and never a
   broken icon. */
function sugThumb(url) {
  const img = h('img', { class: 'sugitem-thumb pending', src: url, alt: '', loading: 'lazy', decoding: 'async' });
  const none = () => {
    if (img.parentNode) img.parentNode.replaceChild(h('span', { class: 'sugitem-thumb none' }), img);
  };
  img.addEventListener('load', () => {
    if (img.naturalWidth > 0) img.classList.remove('pending'); else none();
  }, { once: true });
  img.addEventListener('error', none, { once: true });
  return img;
}

function photoArt(url, href, tile, frameClass, fallbacks) {
  /* The card's own drawn tile goes down first and the photograph is laid over
     it, hidden, until it has pixels to show. An <img> that has no pixels is
     exactly what draws the browser's torn-image icon, and a card whose picture
     fails must never show one: the tile is already underneath, so a failure
     costs the card nothing and moves nothing in the grid.
     A file we hold in this repo is the second try after the CDN, and the tile is
     the third. */
  const art = h('div', { class: frameClass || 'place-art' });
  art.append(tile());
  const src = String(url || '').trim();
  if (!src) return art;
  const img = h('img', {
    class: 'place-thumb pending', src, alt: '', loading: 'lazy', decoding: 'async',
    referrerpolicy: 'no-referrer'
  });
  diagImage(1);
  let triedLocal = false;
  /* The curated frame is the first try, the hotlinked listing image is the
     second, a file held in this repo is the third and the drawn tile is the
     last. A curated frame that cannot load is not a reason for a page to lose
     its photograph. */
  const alts = Array.isArray(fallbacks) ? fallbacks.filter(u => u && u !== src).slice() : [];
  const settle = okay => {
    diagImage(-1);
    img.removeEventListener('load', onLoad);
    img.removeEventListener('error', onError);
    if (okay) {
      img.classList.remove('pending');
      const t = art.querySelector('.tn');
      if (t) t.remove();
      return;
    }
    /* the tile stays exactly where it is */
    if (img.parentNode) img.remove();
  };
  /* A load that resolves to zero natural width is a failure the error event
     does not always announce, so the load handler checks the pixels too. */
  const onLoad = () => settle(img.naturalWidth > 0);
  const onError = () => {
    /* The throttled-CDN retries live in the capture handler above; this runs
       once they have given up. Then the local copy gets one turn. */
    const local = img.dataset.local;
    if (local && !triedLocal) { triedLocal = true; img.src = local; return; }
    if (alts.length) { img.src = alts.shift(); return; }
    settle(false);
  };
  img.addEventListener('load', onLoad);
  img.addEventListener('error', onError);
  /* the photograph is part of the card's target: a tap on it opens the place */
  if (href) img.addEventListener('click', () => { if (location.hash !== href) location.hash = href; });
  art.append(img);
  return art;
}


/* Name the place a link goes to, the way the hotel page names Booking.com. */
function linkLabel(url) {
  const u = (url || '').trim();
  if (!u) return 'Open';
  let host = '';
  try { host = new URL(u).hostname.replace(/^www\./, ''); } catch (e) { return 'Open'; }
  if (/google\./.test(host) && /\/maps/.test(u)) return 'Open in Google Maps';
  if (/district\./.test(host)) return 'Open on District';
  if (/zomato\./.test(host)) return 'Open on Zomato';
  if (/swiggy\./.test(host)) return 'Open on Swiggy';
  if (/booking\./.test(host)) return 'Open on Booking.com';
  if (/tripadvisor\./.test(host)) return 'Open on Tripadvisor';
  if (/opentable\./.test(host)) return 'Open on OpenTable';
  if (/thefork\./.test(host)) return 'Open on TheFork';
  const bare = host.split('.').slice(-2).join('.');
  return bare.replace(/\.(com|in|org|net|co\.uk|ae|sg|th|id)$/, '').replace(/^./, c => c.toUpperCase()) || 'Open';
}

/* The two facts a card can carry: how it is rated, and what it costs. Both are
   written from the fields rather than printed from price_note, because that
   string sometimes carries the name of the site it came from, and because the
   card has no room for a sentence. */
function ratingFacts(row) {
  const n = parseFloat(String(row.rating == null ? '' : row.rating).replace(',', '.'));
  if (!isFinite(n) || n <= 0) return null;
  const scale = Number(row.rating_scale) > 0 ? Number(row.rating_scale) : 5;
  const shown = (Math.round(n * 10) / 10).toFixed(1).replace(/\.0$/, '');
  const head = shown + '/' + scale;
  const cnt = parseInt(String(row.review_count == null ? '' : row.review_count).replace(/[^0-9]/g, ''), 10);
  /* A rating without a count says only the rating: a zero would read as nobody
     having rated it, which is not what a missing count means. */
  /* A score with no volume behind it looks earned when it is not. On a card it is
     the one presentation that cannot stand alone: it says where the number came
     from and that the count is not published, in the same breath. A rating with no
     count is the District case - a listing score, not a crowd. */
  if (!isFinite(cnt) || cnt <= 0) {
    const src = listingSource(row);
    return head + (src ? ' on ' + src : '') + ', no review count published';
  }
  return head + ' \u00b7 ' + num(cnt) + (cnt === 1 ? ' rating' : ' ratings');
}

function costFacts(row) {
  const note = txt(row.price_note).trim();
  if (!note) return null;
  const low = note.toLowerCase();
  if (low.indexOf('free') === 0) return 'free';
  if (low.indexOf('ticketed') >= 0) return 'ticketed';
  const p = parsePrice(note);
  if (!p) return null;
  const shown = convertMoney(p.amount, p.code, displayCurrency()) || money(p.amount, p.code);
  const kind = canonKind(row.kind);
  if (kind === 'eat') return low.indexOf('for two') >= 0 ? 'about ' + shown + ' for two' : 'about ' + shown;
  if (kind === 'activity') return low.indexOf('per person') >= 0 ? 'from ' + shown + ' per person' : 'from ' + shown;
  if (kind === 'sight') return shown + ' entry';
  return null;
}

function placeFacts(row) {
  const kids = [];
  const r = ratingFacts(row);
  if (r) kids.push(h('span', { class: 'pf-r' }, r));
  const c = costFacts(row);
  if (c) kids.push(h('span', { class: 'pf-c' }, c));
  return kids.length ? h('p', { class: 'place-facts' }, kids) : null;
}

/* A place with no photograph gets a made thing, not a hole: its own name,
   its category and its area set on the card's surface, in the card's own
   shape. The mark says what kind of place it is at a glance. */
/* A card with no photograph is still a card. The tile carries what the eye
   would otherwise hunt for: what kind of place it is, its own line about
   itself, and the two numbers a reader compares with. The card body drops its
   facts line under a tile, because they are already here. */
function emptyArt(row, entry) {
  /* The frame of a photograph, in a photograph's proportion, with the kind of
     place drawn as its own mark and the category named under it. It is the same
     tile on every tab and in every view, so a grid of them reads as a grid and
     never as a hole. No name, area, rating or price: those are already printed
     under the card. */
  const kind = canonKind(row.kind);
  const cat = String(row.category || '').trim() || kindMeta(kind).label;
  /* 2 Jan: the tile carries the mark and the category word, not the venue's name.
     The name is printed under every card the tile sits on, so on a pictureless card
     it was printed twice - a stutter, not a help. A photographed card covers the
     tile's name anyway, so nobody ever saw it there. What the tile has to say is
     what kind of place this is; the name is already said below it. */
  return h('div', { class: 'tn tn-' + kind },
    h('span', { class: 'tn-top' },
      h('span', { class: 'tn-mark' }, icon(glyphFor(row))),
      cat ? h('span', { class: 'tn-cat' }, cat) : null));
}

/* The first clause of a row's recorded reason, with the tree's own marker taken
   off: "identity note:" and "blanked: <class> - " are labels for the record, not
   words for a reader. The whole note stays in the title attribute. */
function noteClause(note) {
  const full = String(note || '').trim();
  const first = (full.split(';')[0] || full).trim();
  const bare = first
    .replace(/^identity note:\s*/i, '')
    .replace(/^blanked:\s*[a-z-]+\s*[-\u2013]\s*/i, '')
    .trim();
  return bare || first;
}

function placeCard(entry, row, i, opts) {
  opts = opts || {};
  const href = i == null ? `#/city/${entry.slug}` : (opts.hotel ? `#/h/${entry.slug}/${i}` : `#/p/${entry.slug}/${i}`);
  const room = String(row.room || '').trim();
  const line = opts.noLine ? ''
    : (opts.showCity ? entry.city : (room && canonKind(row.kind) === 'eat' ? room : areaKey(row)));
  const open = openState(row);

  /* The photograph is the card. Everything a guest might want to compare -
     the rating, the price, what kind of place it is - is read on the place
     page, where there is room to say it properly. */
  const shots = rowImages(row);
  const shot = opts.photo || photoFor(entry.slug, i, row);
  const url = shots.length ? shots[0] : (shot ? shot[0].u : '');
  const art = photoArt(url, href, () => emptyArt(row, entry), null, shots.length ? shots.slice(1) : (shot ? shot.slice(1).map(s => s.u) : []));
  /* The photograph may be on the CDN or still in this repo while the move is
     part-finished; either is fine, and only a file that is in neither falls back
     to the tile. */
  const localShot = photoLocal(String(row.photo_file || '').trim().replace(/^\/+/, ''));
  if (localShot) {
    const img = art.querySelector('img.pending');
    if (img) img.dataset.local = localShot;
  }

  /* A row can be identified and deliberately carry no picture - the venue's own
     site offered no usable frame, or the only frames were of another business.
     Until now such a row rendered as a tile and said nothing about why, which
     reads as an oversight rather than as a decision. The reason the tree
     recorded (frame_note) is shown as the row's first secondary line, in the
     same muted style every other secondary line uses: no new style, no box, no
     placeholder image. The first clause keeps the row to one line; the whole
     note is the title, so nothing is lost and nothing is truncated without a
     way to read it. A row with a picture gets nothing extra. */
  const noteText = url ? '' : String(row.frame_note || '').trim();
  const noteLine = noteText
    ? h('p', { class: 'place-line', title: noteText }, noteClause(noteText))
    : null;

  const link = h('a', { class: 'place', href },
    art,
    h('div', { class: 'place-main' },
      h('h3', { class: 'place-name' }, row.name,
        vegClass(row) === 'veg' ? h('span', { class: 'pureveg' }, 'Pure veg') : null),
      noteLine,
      line ? h('p', { class: 'place-line' }, line) : null,
      placeFacts(row),
      row.closed === true ? h('p', { class: 'place-open is-closedperm' },
        h('span', { class: 'open-dot' }), 'Closed permanently') :
        isTempClosed(row) ? h('p', { class: 'place-open is-closedtemp' },
          h('span', { class: 'open-dot' }), 'Temporarily closed') :
        (open ? h('p', { class: 'place-open' + (open.open ? ' is-open' : '') },
          h('span', { class: 'open-dot' }), open.open ? 'Open now' : 'Closed') : null)));

  const wrap = h('div', { class: 'place-wrap' }, link);
  if (i != null) wrap.append(saveButton(entry, row, i));
  return wrap;
}

function hotelCard(entry, row) {
  /* The same chain as every other card, so a hotel that arrives with img
     instead of photo is not shown as "No photo". */
  const photo = (rowImages(row)[0] || '').trim();
  const art = photoArt(photo, null, () => emptyArt(row, entry), 'hotel-art');
  const score = row.rating == null ? null : Number(row.rating);
  const scale = row.rating_scale || 10;
  const src = sourceName(row.review_count_source);
  const meta = h('div', { class: 'hotel-meta' },
    score != null ? h('span', { class: 'hotel-score' }, score.toFixed(1), h('span', { class: 'hotel-of' }, '/' + scale)) : null,
    src ? h('span', { class: 'hotel-src' }, src) : null,
    row.review_count != null ? h('span', { class: 'hotel-reviews' }, num(row.review_count) + ' reviews') : null);
  const bits = [];
  if (row.area) bits.push(h('span', { class: 'area-name' }, row.area));
  if (row.category) bits.push(h('span', { class: 'cat' }, row.category));
  const metaKids = [];
  bits.forEach((b, n) => { if (n) metaKids.push(h('span', { class: 'sep' }, '·')); metaKids.push(b); });

  /* Same rule as a place card: a hotel with no picture says why it has none, in
     the secondary line the card already uses. A row with a picture gets nothing. */
  const noteText = photo ? '' : String(row.frame_note || '').trim();
  const noteLine = noteText
    ? h('p', { class: 'hotel-line', title: noteText }, noteClause(noteText))
    : null;

  const href = `#/h/${entry.slug}/${row._i}`;
  const inner = [
    art,
    h('div', { class: 'hotel-body' },
      /* Two lines, with the whole name in the title attribute: a three-line name
         pushed its rating below the fold and gave the row uneven baselines. */
      h('h3', { class: 'hotel-name', title: row.name }, row.name),
      noteLine,
      metaKids.length ? h('p', { class: 'hotel-line' }, metaKids) : null,
      meta,
      txt(row.price_note).trim() ? h('p', { class: 'hotel-price' }, priceText(row.price_note)) : null)
  ];
  return h('a', { class: 'hotelcard', href }, inner);
}

function skeletonCards(n) {
  const box = h('div', { class: 'cards' });
  for (let i = 0; i < n; i++) box.append(h('div', { class: 'skel skel-card' }));
  return box;
}

/* The wordmark is drawn, not set: one monoline stroke, the compass point at the
   apex of the first A, and a horizon with a latitude tick at each end. It comes
   from the design file as a path set, so nothing here re-draws it. Below 22px
   the compass point turns to a smudge and is dropped; the horizon and its ticks
   stay at every size. */
function wordmark(cls, opts) {
  opts = opts || {};
  const NS = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('viewBox', '0 0 560 132');
  svg.setAttribute('role', 'img');
  svg.setAttribute('aria-label', 'Atlas');
  svg.setAttribute('class', cls || 'wordmark');
  if (opts.height) svg.setAttribute('height', opts.height);
  const ink = 'currentColor';
  const g = document.createElementNS(NS, 'g');
  g.setAttribute('fill', 'none'); g.setAttribute('stroke', ink);
  g.setAttribute('stroke-width', '7'); g.setAttribute('stroke-linecap', 'square');
  g.setAttribute('stroke-linejoin', 'miter');
  for (const d of ['M14 104 L48 24 L82 104','M29 76 L67 76','M110 24 L162 24','M136 24 L136 104',
                   'M190 24 L190 104','M190 104 L234 104','M262 104 L296 24 L330 104','M277 76 L315 76',
                   'M404 36 C 396 22 366 20 358 36 C 350 52 372 58 384 64 C 398 71 404 78 398 90 C 391 104 360 106 352 92']) {
    const p = document.createElementNS(NS, 'path');
    p.setAttribute('d', d);
    g.append(p);
  }
  svg.append(g);
  if (!opts.noApex) {
    const apex = document.createElementNS(NS, 'path');
    apex.setAttribute('d', 'M48 12 L56 24 L48 36 L40 24 Z');
    apex.setAttribute('fill', ink);
    apex.setAttribute('class', 'apex');
    svg.append(apex);
  }
  const hz = document.createElementNS(NS, 'g');
  hz.setAttribute('stroke', ink); hz.setAttribute('stroke-width', '1.5'); hz.setAttribute('opacity', '.55');
  for (const d of ['M0 104 L560 104','M6 96 L6 112','M554 96 L554 112']) {
    const p = document.createElementNS(NS, 'path');
    p.setAttribute('d', d);
    hz.append(p);
  }
  svg.append(hz);
  return svg;
}

/* ---------- home ---------- */

/* One cover, full bleed: the home screen is already a grid of photo cards
   below, so the hero has to read as the cover, not as more cards. */
function heroTiles() {
  /* One file, 2400px on its long edge: a 1000px source stretched across the
     full width was soft everywhere, and softest on the widest screen. The
     intrinsic size is the real one, so the browser reserves the right box and
     never scales a thumbnail up. */
  /* Three widths of one 2400x1160 frame: Hagia Sophia and the Blue Mosque
     across the water at golden hour. CC0, so no credit line is owed. */
  return h('img', {
    src: './hero.webp?v=186',
    srcset: './hero-sm.webp?v=186 700w, ./hero-mid.webp?v=186 1400w, ./hero.webp?v=186 2400w',
    sizes: '100vw',
    alt: '', width: 2400, height: 1160,
    decoding: 'async', fetchpriority: 'high'
  });
}

/* ---------- the day's pick ----------
   One place, chosen for how it looks and how it reads, rotating across the
   cities in the guide so the front page keeps opening somewhere new. It only
   ever draws from places that carry a photograph and a line worth reading: a
   day with nothing good to show shows nothing. */

const DAILY_PICK_ENABLED = false;

function dayNumber() {
  const d = new Date();
  return Math.floor(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) / 86400000);
}

async function dailyPick() {
  const pool = state.entries.filter(e => (e.rows || 0) >= 30).sort((x, y) => (y.rows || 0) - (x.rows || 0));
  if (!pool.length) return null;
  const day = dayNumber();
  const ring = pool.slice(0, 60);
  let entry = null;
  let good = [];
  /* Walk on through the rotation until a city has something worth showing, so
     one thin city does not cost the whole day its pick. */
  for (let k = 0; k < 6 && !good.length; k++) {
    const cand = ring[(day + k) % Math.min(pool.length, 60)];
    if (!cand) continue;
    let rows;
    try { rows = await loadCity(cand.file); } catch (e) { continue; }
    const ok = [];
    for (let i = 0; i < rows.length; i++) {
      const r = rows[i];
      if (!(r.img || '').trim()) continue;
      if (canonKind(r.kind) === 'hotel') continue;
      if (r.rating == null || (r.review_count || 0) < 40) continue;
      if (!meetsFloor(r)) continue;
      const line = usefulDesc(r);
      if (!line || line.length < 40) continue;
      ok.push({ row: r, i, line });
    }
    if (ok.length) { entry = cand; good = ok; }
  }
  if (!entry || !good.length) return null;
  good.sort((x, y) => (y.row.rating || 0) - (x.row.rating || 0) || (y.row.review_count || 0) - (x.row.review_count || 0));
  const top = good.slice(0, 6);
  const p = top[Math.floor(day / 60) % top.length] || top[0];
  const where = [areaKey(p.row), entry.city].filter(Boolean).join(' \u00b7 ');
  return h('section', { class: 'daily' },
    h('p', { class: 'daily-eyebrow' }, "Today's pick"),
    h('a', { class: 'daily-card', href: `#/p/${entry.slug}/${p.i}` },
      h('div', { class: 'daily-art' },
        h('img', { src: p.row.img.trim(), alt: '', loading: 'lazy', decoding: 'async', referrerpolicy: 'no-referrer' })),
      h('div', { class: 'daily-body' },
        h('h2', { class: 'daily-name' }, p.row.name),
        where ? h('p', { class: 'daily-where' }, where) : null,
        h('p', { class: 'daily-line' }, p.line))));
}

function renderHome(prefill) {
  const boot = document.getElementById('boothero');
  if (boot) boot.remove();
  closeSheet(true);
  state.repaint = null;
  state.current = null;
  document.body.dataset.searching = '0';
  const view = $('#view');
  view.innerHTML = '';
  view.classList.remove('is-entering');
  void view.offsetWidth;
  view.classList.add('is-entering');

  const input = h('input', {
    type: 'search', id: 'q', placeholder: 'Search a place, an area or a city',
    autocomplete: 'off', autocapitalize: 'none', spellcheck: 'false',
    'aria-label': 'Search places, areas and cities'
  });
  const clear = h('button', { class: 'searchclear', type: 'button', hidden: true, 'aria-label': 'Clear search' }, icon('close'));
  const results = h('div', { id: 'results' });
  const daily = h('div', { id: 'daily' });
  const browse = h('div', { id: 'browse' });
  const idx = state.index || { rows: 0, cities: 0 };

  view.append(
    h('section', { class: 'cover' },
      h('div', { class: 'cover-art' }, heroTiles()),
      h('div', { class: 'cover-copy' },
        h('h1', { class: 'cover-name cover-wordmark' }, wordmark('wordmark-hero')),
        h('p', { class: 'cover-line' }, 'A field guide to dining, seeing, staying.'),)),
    h('div', { class: 'enter' },
      h('div', { class: 'searchwrap quiet' },
        h('div', { class: 'searchbar' }, icon('search'), input, clear),
        h('div', { class: 'sugpanel', id: 'sugpanel', role: 'listbox', 'aria-label': 'Suggestions', hidden: true }),
        h('div', { class: 'sugrow', id: 'suggest', hidden: true })),
      h('div', { class: 'findrow' },
        h('button', { class: 'findbtn findbtn-near', type: 'button', onclick: e => nearMe(e.currentTarget) }, icon('near'), 'Near me'),
        h('button', { class: 'findbtn-text', type: 'button', onclick: () => openCityPicker() }, 'Pick a city', icon('go')))),
    results,
    daily,
    browse
  );

  /* The day's pick ships in the next build; the code is here and off. */
  if (DAILY_PICK_ENABLED) dailyPick().then(sec => { if (sec && daily.isConnected) daily.append(sec); }).catch(() => {});
  paintBrowse(browse);
  restoreScroll(screen);
  ensureSuggest();

  let timer = null;
  const kick = () => {
    clear.hidden = !input.value;
    paintSugPanel(input.value);
    clearTimeout(timer);
    timer = setTimeout(() => runSearch(input.value, results, browse), 45);
  };
  input.addEventListener('input', kick);
  /* He types rather than taps on a laptop: arrows and enter pick, escape puts
     the list away. */
  input.addEventListener('keydown', e => {
    const items = state.sugItems || [];
    if (!items.length || !panelOpen()) return;
    if (e.key === 'ArrowDown') { e.preventDefault(); state.sugSel = Math.min(items.length - 1, state.sugSel + 1); markSug(); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); state.sugSel = Math.max(0, state.sugSel - 1); markSug(); }
    else if (e.key === 'Enter') {
      const pick = items[state.sugSel];
      if (pick) { e.preventDefault(); hideSugPanel(); go(pick.href); }
    } else if (e.key === 'Escape') { e.preventDefault(); hideSugPanel(); }
  });
  input.addEventListener('focus', () => { ensureSuggest(); paintSuggest(); });
  /* A tap on a chip blurs the box first, so give the tap time to land before
     the row is put away. */
  input.addEventListener('blur', () => { setTimeout(paintSuggest, 180); setTimeout(hideSugPanel, 180); });
  clear.addEventListener('click', () => { input.value = ''; kick(); input.focus(); });

  if (prefill) {
    input.value = prefill;
    clear.hidden = false;
    runSearch(prefill, results, browse);
  }
}

/* ---------- find your city ---------- */

function nearestCity(lat, lon) {
  if (!state.geo) return null;
  let best = null;
  let bestD = Infinity;
  for (const slug in state.geo) {
    const p = state.geo[slug];
    if (!p) continue;
    const dLat = (p[0] - lat) * 111.32;
    const dLon = (p[1] - lon) * 111.32 * Math.cos(lat * Math.PI / 180);
    const d = dLat * dLat + dLon * dLon;
    if (d < bestD) { bestD = d; best = slug; }
  }
  return best;
}

function locateMe(btn) {
  if (!navigator.geolocation) { toast('This browser cannot share a location'); return; }
  const label = btn.lastChild;
  const original = label.nodeValue;
  btn.disabled = true;
  label.nodeValue = 'Finding you…';
  const done = () => { btn.disabled = false; label.nodeValue = original; };
  navigator.geolocation.getCurrentPosition(
    pos => {
      done();
      const slug = nearestCity(pos.coords.latitude, pos.coords.longitude);
      const entry = slug ? findEntry(slug) : null;
      if (entry) { toast(`Nearest city in the guide: ${entry.city}`); go(`#/city/${slug}`); }
      else toast('No city in the guide near you. Pick one instead.');
    },
    () => { done(); toast('Location is off. Pick a city instead.'); },
    { timeout: 9000, maximumAge: 600000, enableHighAccuracy: false }
  );
}

function openCityPicker() {
  const root = $('#sheet-root');
  root.innerHTML = '';
  const backdrop = h('div', { class: 'sheet-backdrop', onclick: () => closeSheet() });
  const sheet = h('div', { class: 'sheet', role: 'dialog', 'aria-modal': 'true', 'aria-label': 'Pick a city' });
  const list = h('div', { class: 'pickerlist' });
  const input = h('input', { type: 'search', placeholder: 'City name', autocomplete: 'off', 'aria-label': 'Search cities' });

  const all = state.entries.slice().sort((a, b) => (b.rows || 0) - (a.rows || 0) || a.city.localeCompare(b.city));
  /* Inside a group the heading has already said where these cities are, so the
     row carries the name and the count alone. On its own, a row says where the
     city is once, on the right, where it answers "do I know this place?". */
  const rowFor = (e, inGroup) => {
    const n = `${num(e.rows)} place${e.rows === 1 ? '' : 's'}`;
    const where = inGroup ? n : `${[e.state, e.country].filter(Boolean).join(', ')} · ${n}`;
    return h('a', {
      class: 'pickerrow', href: `#/city/${e.slug}`,
      'aria-label': `${e.city}${e.state ? ', ' + e.state : ''}, ${e.country} \u2014 ${n}`,
      onclick: () => closeSheet(true)
    },
      h('span', { class: 'pickername' }, e.city),
      h('span', { class: 'pickercountry' }, where));
  };

  function paint() {
    const q = input.value.trim().toLowerCase();
    list.innerHTML = '';
    if (!q) {
      all.slice(0, 60).forEach(e => list.append(rowFor(e)));
      return;
    }
    const g = groupIndex();
    const seen = new Set();

    /* a short form we know about goes straight to its city */
    const aliasSlug = CITY_ALIASES[q];
    if (aliasSlug) {
      const hit = all.find(e => e.slug === aliasSlug || String(e.city).toLowerCase() === aliasSlug);
      if (hit) { seen.add(hit.slug); list.append(rowFor(hit)); }
    }

    /* 1. a city whose name is the query, or starts with it */
    const named = [];
    for (const e of all) {
      if (seen.has(e.slug)) continue;
      const sc = cityScore(e.city, q);
      if (sc >= 80) named.push([sc, e]);
    }
    named.sort((a, b) => b[0] - a[0] || (b[1].rows || 0) - (a[1].rows || 0));
    named.slice(0, 8).forEach(([, e]) => { seen.add(e.slug); list.append(rowFor(e)); });

    /* 2. a state, region or country that matches, with its cities */
    const groups = [];
    for (const grp of g.byState.values()) {
      const sc = groupScore(grp.name, q);
      if (sc) groups.push([sc + 10, grp, 'state']);
    }
    for (const grp of g.byCountry.values()) {
      const sc = groupScore(grp.name, q);
      if (sc) groups.push([sc, grp, 'country']);
    }
    groups.sort((a, b) => b[0] - a[0] || b[1].cities.length - a[1].cities.length);
    for (const [, grp, kind] of groups.slice(0, 3)) {
      const rows = grp.cities.filter(e => !seen.has(e.slug));
      if (!rows.length) continue;
      const label = kind === 'country' ? grp.name : `${grp.name}${grp.country ? ' · ' + grp.country : ''}`;
      list.append(h('p', { class: 'pickergroup' }, `${label} · ${rows.length} ${rows.length === 1 ? 'city' : 'cities'}`));
      rows.slice(0, 40).forEach(e => { seen.add(e.slug); list.append(rowFor(e, true)); });
    }

    /* 3. anything else that contains the query */
    const rest = [];
    for (const e of all) {
      if (seen.has(e.slug)) continue;
      const sc = cityScore(e.city, q);
      if (sc > 0) rest.push([sc, e]);
    }
    rest.sort((a, b) => b[0] - a[0] || (b[1].rows || 0) - (a[1].rows || 0));
    if (rest.length) {
      if (list.childElementCount) list.append(h('p', { class: 'pickergroup' }, 'Also matches'));
      rest.slice(0, 40).forEach(([, e]) => list.append(rowFor(e)));
    }
    if (!list.childElementCount) list.append(h('p', { class: 'fhint' }, 'No city by that name in the guide.'));
  }
  input.addEventListener('input', paint);
  paint();

  sheet.append(
    h('div', { class: 'sheet-grab' }),
    h('div', { class: 'sheet-head' },
      h('span', { class: 'sheet-title' }, 'Pick a city'),
      h('button', { class: 'sheet-close', type: 'button', onclick: () => closeSheet(), 'aria-label': 'Close' }, 'Close')),
    h('div', { class: 'picker-search' }, input),
    list
  );
  root.append(backdrop, sheet);
  document.body.style.overflow = 'hidden';
  document.body.dataset.sheet = '1';
  requestAnimationFrame(() => { backdrop.dataset.open = '1'; sheet.dataset.open = '1'; });
  setTimeout(() => input.focus(), 120);
}

function cityCard(e) {
  const bits = [];
  for (const k of KIND_ORDER) {
    const n = e[k];
    if (!n) continue;
    bits.push(`${num(n)} ${kindMeta(k).count}`);
  }
  return h('a', { class: 'citycard', href: `#/city/${e.slug}` },
    h('div', { class: 'citycard-art' }, cityCover(e)),
    h('div', { class: 'citycard-body' },
      h('div', { class: 'citycard-name' }, e.city),
      h('div', { class: 'citycard-meta' }, e.country || '')));
}

/* Countries worth a chip before "More": the one this guide is mostly about,
   then the countries with the most cities in it. The order is by how much there
   is, not alphabetically, because a country with three cities is not what a
   reader is looking for. */
const COUNTRY_TOP = 8;
const COUNTRY_SHORT = { 'United States': 'USA', 'United Kingdom': 'UK', 'United Arab Emirates': 'UAE' };

/* More is not a longer rail. It opens a sheet over the screen that takes
   typing, so a country can be found by name instead of scrolled for, and it
   shows how many places each country holds. It closes back where he was. */
function openCountrySheet(all, pick) {
  const y = window.scrollY;
  const wrap = h('div', { class: 'crsheet', role: 'dialog', 'aria-modal': 'true', 'aria-label': 'All countries' });
  const input = h('input', { class: 'crsheet-in', type: 'search', placeholder: 'Search countries', 'aria-label': 'Search countries', autocomplete: 'off' });
  const list = h('div', { class: 'crsheet-list' });
  const close = () => {
    wrap.remove();
    document.body.classList.remove('crsheet-open');
    window.scrollTo(0, y);
  };
  const draw = () => {
    const q = input.value.trim().toLowerCase();
    list.innerHTML = '';
    let n = 0;
    for (const g of all) {
      if (q && g.country.toLowerCase().indexOf(q) < 0) continue;
      n++;
      list.append(h('button', {
        class: 'crsheet-row', type: 'button',
        onclick: () => { close(); pick(g.country); }
      }, h('span', { class: 'crsheet-name' }, g.country),
         h('span', { class: 'crsheet-n' }, num(g.total) + (g.total === 1 ? ' place' : ' places'))));
    }
    if (!n) list.append(h('div', { class: 'crsheet-none' }, 'No country matches that.'));
  };
  input.addEventListener('input', draw);
  wrap.append(h('div', { class: 'crsheet-top' }, input,
    h('button', { class: 'crsheet-x', type: 'button', onclick: close }, 'Close')), list);
  wrap.addEventListener('keydown', (e) => { if (e.key === 'Escape') close(); });
  document.body.classList.add('crsheet-open');
  document.body.append(wrap);
  draw();
  input.focus();
}

function paintBrowse(browse) {
  browse.innerHTML = '';
  const groups = [];
  for (const country of state.countries) {
    const cities = state.entries.filter(e => e.country === country);
    if (!cities.length) continue;
    cities.sort((a, b) => (b.rows || 0) - (a.rows || 0) || a.city.localeCompare(b.city));
    groups.push({ country, cities, total: cities.reduce((n, e) => n + (e.rows || 0), 0) });
  }
  if (!groups.length) return;
  groups.sort((a, b) => b.cities.length - a.cities.length || a.country.localeCompare(b.country));
  const byName = new Map(groups.map(g => [g.country, g]));

  /* One country at a time. The chips are the way across, and a country with a
     single city keeps its heading rather than being folded into another. */
  /* Counted in places, not cities: a country with three cities and two
     thousand places is what a reader is looking for, and a country with forty
     cities and forty places is not. */
  const ranked = groups.slice().sort((a, b) => b.total - a.total || a.country.localeCompare(b.country));
  const lead = ranked.slice(0, COUNTRY_TOP);
  const leadSet = new Set(lead.map(g => g.country));
  const rest = ranked.filter(g => !leadSet.has(g.country));
  const all = ranked;
  if (state.browseCountry == null) state.browseCountry = byName.has('India') ? 'India' : all[0].country;

  const rail = h('div', { class: 'arearail countryrail', role: 'tablist', 'aria-label': 'Country' });
  const moreBtn = h('button', { class: 'areachip countrychip more', type: 'button' }, '');
  const pickCountry = (name) => { state.browseCountry = name; drawRail(); renderCountry(); };
  moreBtn.addEventListener('click', () => openCountrySheet(all, pickCountry));

  const drawRail = () => {
    rail.innerHTML = '';
    let shown = lead.slice();
    /* A country chosen from the sheet stays in the row after it closes, so the
       context he chose is visible without opening anything again. */
    if (!shown.some(g => g.country === state.browseCountry)) {
      const sel = byName.get(state.browseCountry);
      if (sel) shown = shown.concat([sel]);
    }
    for (const g of shown) {
      rail.append(h('button', {
        class: 'areachip countrychip', type: 'button', role: 'tab',
        'aria-selected': String(g.country === state.browseCountry),
        /* The same toggle the area chips have: a second tap on the chosen
           country puts the whole guide back. */
        onclick: () => {
          state.browseCountry = g.country === state.browseCountry ? '' : g.country;
          drawRail(); renderCountry();
        }
      }, h('span', null, COUNTRY_SHORT[g.country] || g.country),
         h('span', { class: 'areachip-n' }, num(g.total))));
    }
    if (rest.length) {
      moreBtn.textContent = `More (${num(rest.length)})`;
      moreBtn.setAttribute('aria-expanded', 'false');
      rail.append(moreBtn);
    if (rail._arrowsSync) requestAnimationFrame(rail._arrowsSync);
    }
  };

  const listWrap = h('div', { class: 'browselist' });
  let io = null;
  /* Cities arrive as the reader scrolls, so a country with hundreds of them
     paints its first screen at once and the rest follows. */
  const renderCountry = () => {
    if (io) { io.disconnect(); io = null; }
    listWrap.innerHTML = '';
    const g = byName.get(state.browseCountry);
    /* No country chosen is a state of its own: the whole guide, every country
       under its own heading. The chips are how a reader narrows it and the same
       chips are how they get back out. */
    const flat = [];
    if (g) { for (const c of g.cities) flat.push({ g, c }); }
    else { for (const grp of all) for (const c of grp.cities) flat.push({ g: grp, c }); }
    if (!flat.length) return;
    const grid = h('div', { class: 'citygrid' });
    const sentinel = h('div', { class: 'sentinel' });
    listWrap.append(grid, sentinel);
    let i = 0;
    let head = null;
    const addChunk = () => {
      const end = Math.min(i + 24, flat.length);
      for (; i < end; i++) {
        const it = flat[i];
        if (it.g !== head) {
          head = it.g;
          const hd = h('h2', { class: 'countryhead' }, it.g.country);
          hd.style.gridColumn = '1 / -1';
          grid.append(hd);
        }
        grid.append(cityCard(it.c));
      }
      if (i >= flat.length) {
        if (io) { io.disconnect(); io = null; }
        if (sentinel.parentNode) sentinel.remove();
      }
    };
    state.growBrowse = addChunk;
    addChunk();
    if (i < flat.length && 'IntersectionObserver' in window) {
      io = new IntersectionObserver(es => { if (es[0].isIntersecting) addChunk(); }, { rootMargin: '900px' });
      io.observe(sentinel);
    } else {
      while (i < flat.length) addChunk();
    }
  };

  browse.append(rail, listWrap);
  /* The country row scrolls sideways on a phone - nine chips, 926px of content
     in a 390px row - so it gets the same handles as the area chips. */
  try { chipsArrows(rail); } catch (e) { /* the row still scrolls by hand */ }
  drawRail();
  renderCountry();
}

/* ---------- search ---------- */

/* ---------- the index ----------
   The search index is not one file any more. A 5.8 MB download before the
   first keystroke is a wait on a phone, and a stranger on a street pays it
   standing up. It ships as small pieces instead:

     idx/areas/<letter>.json   the neighbourhoods worth offering, one letter at a time
     idx/q/<key>.json          place names by the first three letters of their first word
     idx/places/<slug>.json    one city's places, pulled when a query names that city
     idx/attr/<id>.json        the shortlist behind one suggestion chip
     idx/cats.json             the category vocabulary the cards print

   A query fetches the pieces it needs and nothing else, so a name-to-city
   search costs a few tens of kilobytes. Ids are the row's position in its
   city file, which is what the place page opens with. */

const IDX_DIR = DATA_DIR + 'idx/';
const IDX_STOP = new Set(['the', 'a', 'an', 'le', 'la', 'les', 'el', 'il', 'los', 'las',
  'de', 'der', 'die', 'das', 'al', 'un', 'une', 'of', 'and']);
const idxCache = { areas: new Map(), q: new Map(), cities: new Map(), attr: new Map(), letters: new Map() };
let searchSeq = 0;

function cityNameOf(slug) {
  const e = findEntry(slug);
  return (e && e.city) || slug;
}

function shardLetter(s) {
  const c = String(s || '').trim().toLowerCase().charAt(0);
  return /[a-z]/.test(c) ? c : '_';
}

/* The same key the builder used: the first three letters of the first word
   that is not an article, so 'The Bukhara' answers a search for 'buk'. */
/* The same key the builder used. A name is filed under every word in it, so
   the query only needs the first word that can make a key: "Peace Museum" asks
   for pea, and the museum is there because it is filed under peace too. A word
   under three letters is skipped rather than ending the query, and a query with
   no qualifying word at all - "B&B" - uses the letters run together, which is
   where the builder put it. */
function shardKey(s) {
  const words = String(s || '').trim().toLowerCase().match(/[a-z0-9]+/g) || [];
  for (const w of words) {
    if (IDX_STOP.has(w)) continue;
    if (w.length >= 3) return w.slice(0, 3);
  }
  const joined = words.join('');
  return joined ? joined.slice(0, 3) : null;
}

function dq(u) {
  if (!DATA_V || DATA_V === 'dev') return u;
  return u + (u.indexOf('?') < 0 ? '?' : '&') + 'd=' + encodeURIComponent(DATA_V);
}

function idxFetch(path) {
  return fetch(dq(IDX_DIR + path), { cache: 'default' })
    .then(res => { if (!res.ok) throw new Error('HTTP ' + res.status); return res.json(); });
}

/* Every shard row is [name, area, id, kind, rating, reviews, cat]; the city a
   row belongs to comes from the file it was read out of. */
function idxRow(r, slug, cityName) {
  return {
    name: String(r[0] || ''), area: String(r[1] || ''), slug, id: r[2],
    kind: r[3] || '', rating: r[4], reviews: r[5], cat: r[6] || '',
    cityName: cityName || '',
    /* The eighth slot is written only for a place that is not open: 1 has closed for good,
       2 is temporarily closed. Two facts, two codes - a single boolean could carry only one. */
    closed: r[7] === 1,
    tempClosed: r[7] === 2
  };
}

function idxRowsByCity(byCity) {
  const out = [];
  for (const slug in byCity || {}) {
    for (const r of byCity[slug]) out.push(idxRow(r, slug, cityNameOf(slug)));
  }
  return out;
}

/* The areas the query could mean, out of the letter shard already in hand. */
function areaCandidates(needle) {
  const list = idxCache.areas.get(shardLetter(needle)) || [];
  const out = [];
  for (const a of list) {
    const name = a[0];
    if (areaScore(name, needle) >= 40) out.push({ name, slug: a[1], n: a[2], city: cityNameOf(a[1]) });
  }
  return out;
}

/* The cities a query names, either by their own name or through an area. */
function citiesForQuery(needle) {
  const words = foldWords(needle);
  const out = [];
  const seen = new Set();
  const add = slug => { if (slug && !seen.has(slug)) { seen.add(slug); out.push(slug); } };
  if (words.length) {
    const hit = [];
    for (const e of state.entries || []) {
      const s = entryScore(e, words);
      if (s >= 40) hit.push({ e, s });
    }
    /* the closest name first, then the city with the most to show */
    hit.sort((a, b) => b.s - a.s || (b.e.rows || 0) - (a.e.rows || 0));
    for (const h of hit) add(h.e.slug);
  }
  for (const a of areaCandidates(needle)) add(a.slug);
  return out;
}

function mergeSearchRows(needle) {
  const seen = new Set();
  const out = [];
  const add = rows => {
    for (const r of rows) {
      const k = r.slug + '|' + r.id;
      if (seen.has(k)) continue;
      seen.add(k);
      out.push(r);
    }
  };
  const key = shardKey(needle);
  if (key) add(idxRowsByCity(idxCache.q.get(key)));
  for (const slug of citiesForQuery(needle)) add(idxCache.cities.get(slug) || []);
  state.search.rows = out;
}

function repaintSearch() {
  if (state.search.q.length < 2) return;
  mergeSearchRows(state.search.q);
  paintResults(state.search.q);
  paintSugPanel(state.search.q);
}

/* Load what this query needs, in the order that gets a result on screen
   soonest: names first, then the places whose names start with what he has
   typed, then the city files behind the areas and cities he named. */
async function requestSearchData(q) {
  const needle = String(q || '').trim().toLowerCase();
  if (needle.length < 2) return;
  const seq = ++searchSeq;
  state.search.loading = true;
  state.search.error = null;

  const L = shardLetter(needle);
  const K = shardKey(needle);
  const jobs = [];
  if (!idxCache.areas.has(L)) {
    jobs.push(idxFetch('areas/' + L + '.json')
      .then(d => idxCache.areas.set(L, (d && d.a) || []))
      .catch(() => idxCache.areas.set(L, []))
      .then(() => { if (seq === searchSeq) repaintSearch(); }));
  }
  if (K && !idxCache.q.has(K)) {
    /* One file per three-letter key, holding every name that answers to it: the
       median file is 0.3 KB and the worst, res, is 160 KB, against 623 KB for a
       whole letter. The cache is keyed the same way, so a repeat query in the
       same key costs nothing. */
    jobs.push(idxFetch('q/' + encodeURIComponent(K) + '.json')
      .then(d => { state.search.error = null; idxCache.q.set(K, ((d && d.k) || {})[K] || {}); })
      .catch(() => { idxCache.q.set(K, {}); state.search.error = 'the search index did not load'; })
      .then(() => { if (seq === searchSeq) repaintSearch(); }));
  }
  try {
    await Promise.all(jobs);
    if (seq !== searchSeq) return;
    const want = citiesForQuery(needle).filter(s => !idxCache.cities.has(s)).slice(0, 3);
    if (want.length) {
      await Promise.all(want.map(slug => idxFetch('places/' + slug + '.json')
        .then(d => idxCache.cities.set(slug, (d.r || []).map(r => idxRow(r, slug, d.c))))
        .catch(() => idxCache.cities.set(slug, []))));
      if (seq !== searchSeq) return;
    }
  } finally {
    if (seq === searchSeq) {
      state.search.loading = false;
      repaintSearch();
    }
  }
}

/* ---------- suggestions ---------- */

/* Chips come from a small vocabulary of things people actually search for in
   Indian cities and Dubai, but a chip only exists if our own rows can answer
   it, so tapping one can never land on an empty screen. */
function ensureSuggest() {
  if (state.suggest.started) return;
  state.suggest.started = true;
  fetch(dq(DATA_DIR + 'suggest.json'), { cache: 'default' })
    .then(res => (res.ok ? res.json() : null))
    .then(d => { state.suggest.list = (d && d.attrs) || []; state.suggest.home = (d && d.home) || []; paintSuggest(); })
    .catch(e => { console.error('suggest failed', e); state.suggest.list = []; });
}

function attrMatch(q) {
  const s = (q || '').trim().toLowerCase();
  if (!s) return null;
  for (const a of state.suggest.list || []) {
    if (a.label.toLowerCase() === s || a.q === s || a.id === s) return a;
    const syn = (a.syn || '').split('|');
    for (const t of syn) if (t && t.trim() === s) return a;
  }
  return null;
}

function attrCandidates(q) {
  const list = state.suggest.list || [];
  const s = (q || '').trim().toLowerCase();
  if (!s) {
    const home = state.suggest.home || [];
    const out = [];
    for (const id of home) {
      const a = list.find(x => x.id === id);
      if (a) out.push(a);
      if (out.length >= 6) break;
    }
    return out;
  }
  const out = [];
  for (const a of list) {
    const hay = (a.label + ' ' + a.q + ' ' + (a.syn || '')).toLowerCase();
    if (hay.includes(s)) out.push(a);
    if (out.length >= 6) break;
  }
  return out;
}

/* ---------- suggestions as he types ----------
   Everything here comes from the index already in memory: a keystroke never
   waits on a request. Areas first, because an area is a place you can open,
   then the places themselves, then cities. */

function buildAreaIndex() {
  const out = [];
  for (const list of idxCache.areas.values()) {
    for (const a of list) out.push({ name: a[0], slug: a[1], city: cityNameOf(a[1]), n: a[2] });
  }
  state.search.areaIndex = out;
}

function panelOpen() {
  const p = $('#sugpanel');
  return !!(p && !p.hidden);
}

function hideSugPanel() {
  const p = $('#sugpanel');
  if (p) { p.hidden = true; p.innerHTML = ''; }
  state.sugItems = [];
  state.sugSel = -1;
}

function markSug() {
  const items = state.sugItems || [];
  items.forEach((it, n) => {
    if (!it.el) return;
    it.el.dataset.sel = n === state.sugSel ? '1' : '0';
    if (n === state.sugSel && it.el.scrollIntoView) it.el.scrollIntoView({ block: 'nearest' });
  });
}

function paintSugPanel(raw) {
  const panel = $('#sugpanel');
  if (!panel) return;
  const q = String(raw == null ? (state.search.q || '') : raw).trim().toLowerCase();
  state.sugItems = [];
  state.sugSel = -1;
  if (q.length < 2 || (!state.search.rows && !idxCache.areas.size)) { hideSugPanel(); return; }
  buildAreaIndex();

  /* A name he is part-way through typing should reach the city he is most
     likely to mean, so the size of the city the area sits in breaks the tie
     before the area's own size does. */
  const cityRows = slug => (findEntry(slug) || {}).rows || 0;
  /* The city he is typing comes first, always. Typing "pune" used to lead with
     three areas called Pune in Lonavala, Navi Mumbai and Nanded, and put the
     city ninth. An exact name match leads, then other cities that begin with
     what was typed, then the areas of those cities, then places. An area in a
     different city never outranks the city itself, and when no city matched,
     no area row is offered at all. */
  const cities = state.entries
    .filter(e => cityScore(e.city, q) >= 40)
    .sort((x, y) => {
      const ax = (x.city || '').toLowerCase() === q ? 0 : ((x.city || '').toLowerCase().startsWith(q) ? 1 : 2);
      const ay = (y.city || '').toLowerCase() === q ? 0 : ((y.city || '').toLowerCase().startsWith(q) ? 1 : 2);
      return ax - ay || cityScore(y.city, q) - cityScore(x.city, q) || (y.rows || 0) - (x.rows || 0);
    })
    .slice(0, 3);
  const citySlugs = new Set(cities.map(c => c.slug));
  /* An area is a thing he can type on its own. "Chandni Chowk" names no city,
     so the city-first rule used to leave the panel with places only - the
     neighbourhood he typed was unreachable even though its rows were right
     there. An area whose own name matches strongly is offered whatever city it
     sits in, labelled with that city; an area that only matches weakly still
     needs its city to have matched, so "old" cannot drag in every Old
     Something in the tree. */
  const areas = (state.search.areaIndex || [])
    .filter(x => {
      const sc = areaScore(x.name, q);
      if (sc < 40) return false;
      return citySlugs.has(x.slug) || sc >= 70;
    })
    .sort((x, y) => areaScore(y.name, q) - areaScore(x.name, q) || cityRows(y.slug) - cityRows(x.slug) || y.n - x.n)
    .slice(0, 3);

  /* One venue, one row. The same place is carried in two city files - PUNO
     Advance appears under both Kanpur and Lucknow - so the signature is the
     name, not the name plus the city it was filed under. */
  const seen = new Set();
  const places = [];
  for (const row of state.search.rows || []) {
    if (cityScore(row.name, q) < 40) continue;
    if (row.id == null) continue;
    const sig = String(row.name || '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
    if (seen.has(sig)) continue;
    seen.add(sig);
    places.push(row);
    if (places.length >= 40) break;
  }
  places.sort((x, y) => (y.rating || 0) - (x.rating || 0) || (y.reviews || 0) - (x.reviews || 0));
  const topPlaces = places.slice(0, 5);

  if (!areas.length && !topPlaces.length && !cities.length) { hideSugPanel(); return; }

  panel.innerHTML = '';
  panel.hidden = false;
  const addGroup = (title, rows) => {
    if (!rows.length) return;
    panel.append(h('p', { class: 'suggroup' }, title));
    for (const r of rows) {
      const el = h('a', { class: 'sugitem', href: r.href, role: 'option', 'aria-selected': 'false' },
        r.thumb ? sugThumb(r.thumb) : h('span', { class: 'sugitem-thumb none' }),
        h('span', { class: 'sugitem-label' }, r.label),
        r.sub ? h('span', { class: 'sugitem-sub' }, r.sub) : null);
      el.addEventListener('click', () => hideSugPanel());
      panel.append(el);
      state.sugItems.push({ href: r.href, el });
    }
  };
  addGroup('Cities', cities.map(e => ({
    label: e.city,
    sub: [e.state, e.country].filter(Boolean).join(', '),
    href: `#/city/${e.slug}`,
    thumb: (state.covers[e.slug] || {}).f || null
  })));
  addGroup('Areas', areas.map(x => ({
    label: x.name,
    sub: [x.city, `${num(x.n)} place${x.n === 1 ? '' : 's'}`].filter(Boolean).join(' · '),
    href: `#/area/${x.slug}/${encodeURIComponent(x.name)}`
  })));
  addGroup('Places', topPlaces.map(p => {
    const shot = (rowImages(p)[0] || (photoFor(p.slug, p.id, p) || [''])[0] || '').trim();
    return {
      label: p.name,
      sub: [p.cityName || p.slug, kindMeta(p.kind).label].filter(Boolean).join(' · '),
      href: (canonKind(p.kind) === 'hotel' ? `#/h/${p.slug}/` : `#/p/${p.slug}/`) + p.id,
      thumb: shot || null
    };
  }));
}

function paintSuggest() {
  const box = $('#suggest');
  if (!box) return;
  const input = $('#q');
  const active = state.search.attr;
  const focused = input && document.activeElement === input;
  if (!state.suggest.list || (!focused && !active)) { box.hidden = true; box.innerHTML = ''; return; }
  const cands = attrCandidates(input ? input.value : '');
  if (!cands.length) { box.hidden = true; box.innerHTML = ''; return; }
  box.innerHTML = '';
  box.hidden = false;
  for (const a of cands) {
    box.append(h('button', {
      class: 'sug', type: 'button',
      'aria-pressed': String(!!active && active.id === a.id),
      onclick: () => {
        if (!input) return;
        input.value = a.label;
        input.dispatchEvent(new Event('input', { bubbles: true }));
        paintSuggest();
      }
    }, h('span', null, a.label), h('span', { class: 'sug-n' }, num(a.n))));
  }
}

/* Which rows answer an attribute is decided at build time from the full rows
   (name, category, description, hours), so the match is exact and instant. */
async function ensureAttrRows(id) {
  if (idxCache.attr.has(id)) return idxCache.attr.get(id);
  const d = await idxFetch('attr/' + id + '.json').catch(() => null);
  const rows = idxRowsByCity((d && d.s) || {});
  idxCache.attr.set(id, rows);
  return rows;
}

function syncSearchUrl(q) {
  if (!location.hash.startsWith('#/')) return;
  const have = location.hash;
  let next = '';
  if (q.length > 1) {
    const want = '#/s/' + encodeURIComponent(q);
    if (have !== want && (have === '#/' || have.startsWith('#/s/'))) next = want;
  } else if (have.startsWith('#/s/')) {
    next = '#/';
  }
  if (!next) return;
  history.replaceState(null, '', next);
  /* replaceState does not fire hashchange, so the route never runs and the
     screen key would stay on the old one. Point it at the search screen here,
     otherwise the offset is filed under home and back lands at the top. */
  screen = screenKey();
}

function runSearch(q, results, browse) {
  state.search.q = (q || '').trim();
  /* A town that is now folded into a bigger city searches as that city, so a
     name that has left the index still lands somewhere instead of nowhere. The
     box keeps what was typed; the results are the city it belongs to. */
  const aliasSlug = CITY_ALIASES[state.search.q.toLowerCase()];
  const aliasEntry = aliasSlug ? findEntry(aliasSlug) : null;
  if (aliasEntry) state.search.q = aliasEntry.city;
  syncSearchUrl(state.search.q);
  ensureSuggest();
  state.search.attr = attrMatch(state.search.q);
  document.body.dataset.searching = state.search.q.length ? '1' : '0';
  if (state.search.q.length < 3) {
    state.search.attr = null;
    state.search.attrId = null;
    state.search.attrSet = null;
    if (state.search.q.length) paintLocalCities(state.search.q, results, browse);
    else { results.innerHTML = ''; if (browse) browse.hidden = false; }
    paintSuggest();
    return;
  }
  paintSuggest();
  if (browse) browse.hidden = true;
  paintResults(state.search.q);
  requestSearchData(state.search.q);
}

/* Under three characters the shard is not asked for at all: the cities already
   in hand are filtered here, on the device, so the first two keystrokes answer
   instantly and the network is only asked once there is a key to ask for. */
function paintLocalCities(q, results, browse) {
  const words = foldWords(q);
  const q0 = String(q || '').trim().toLowerCase();
  const hits = (state.entries || [])
    .map(e => ({ e, s: wordsScore(foldWords([e.city, e.state, e.country].filter(Boolean).join(' ')), words) }))
    .filter(x => x.s >= 60)
    .sort((a, b) => {
      /* A name that starts with what he typed comes first: "ta" is Taipei
         before Chennai, whatever the size of the city. */
      const pa = String(a.e.city || '').toLowerCase().startsWith(q0) ? 0 : 1;
      const pb = String(b.e.city || '').toLowerCase().startsWith(q0) ? 0 : 1;
      return pa - pb || b.s - a.s || (b.e.rows || 0) - (a.e.rows || 0);
    })
    .slice(0, 12);
  results.innerHTML = '';
  if (!hits.length) { if (browse) browse.hidden = false; return; }
  const wrap = h('div', { class: 'results' });
  wrap.append(h('p', { class: 'note' },
    `${hits.length} ${hits.length === 1 ? 'city' : 'cities'} as you type`));
  for (const { e } of hits) {
    const n = `${num(e.rows)} place${e.rows === 1 ? '' : 's'}`;
    wrap.append(h('a', {
      class: 'pickerrow', href: `#/city/${e.slug}`,
      'aria-label': `${e.city}, ${e.country} \u2014 ${n}`
    },
      h('span', { class: 'pickername' }, e.city),
      h('span', { class: 'pickercountry' }, `${[e.state, e.country].filter(Boolean).join(', ')} · ${n}`)));
  }
  results.append(wrap);
  if (browse) browse.hidden = true;
}

/* The neighbourhood a place sits in. The source hands us street addresses as
   areas, so a clean field arrives separately; until it does, the raw one
   stands in and nothing breaks. */
const DAY_KEYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'];
const DAY_NAME = { mon: 'Monday', tue: 'Tuesday', wed: 'Wednesday', thu: 'Thursday', fri: 'Friday', sat: 'Saturday', sun: 'Sunday' };

/* A week of windows, or nothing at all. A day that is null was not printed;
   an empty list means closed that day. */
function hoursWeek(row) {
  /* Hours arrive under two names across the data: hours_week, which is the
     weekday table, and hours, which is sometimes that same table and sometimes
     a plain string. A badge can only be read from the table, so a row that
     carries it under the other name is read here too. Where both exist
     hours_week wins, because that is what this has always read and a row that
     works must not start behaving differently. */
  let w = row && row.hours_week;
  if (!w || typeof w !== 'object' || Array.isArray(w)) w = row && row.hours;
  /* An empty object is not a week. It passes the object test and it is truthy, so a row carrying
     hours_week: {} used to return an empty week rather than null - which showed an hours section
     with nothing in it instead of "Hours not printed for this place", and fed the same empty week
     into openState. Empty is a value, absent is not: 124 rows carried {} and 43 of them also hold a
     legacy hours string that was never reached. */
  if (!w || typeof w !== 'object' || Array.isArray(w) || !Object.keys(w).length) return null;
  const out = {};
  let any = false;
  for (const k of DAY_KEYS) {
    const v = w[k];
    if (!Array.isArray(v)) { out[k] = null; continue; }
    out[k] = v.filter(p => Array.isArray(p) && p.length >= 2)
      .map(p => [String(p[0]).slice(0, 5), String(p[1]).slice(0, 5)]);
    any = true;
  }
  return any ? out : null;
}

function clockMins(hm) {
  const m = /^(\d{1,2}):(\d{2})$/.exec(hm || '');
  return m ? (+m[1]) * 60 + (+m[2]) : null;
}

/* His clock, not the device's: the guide is read in one place. */
function hisClock(now) {
  try {
    const parts = new Intl.DateTimeFormat('en-GB', {
      timeZone: 'Asia/Kolkata', weekday: 'short', hour: '2-digit', minute: '2-digit', hour12: false
    }).formatToParts(now || new Date());
    const get = t => (parts.find(p => p.type === t) || {}).value;
    return { day: String(get('weekday') || '').toLowerCase().slice(0, 3), mins: (+get('hour')) * 60 + (+get('minute')) };
  } catch (e) {
    const d = now || new Date();
    return { day: DAY_KEYS[(d.getDay() + 6) % 7], mins: d.getHours() * 60 + d.getMinutes() };
  }
}

/* Open now, including the small hours: a place that closes at 1am is open at
   1am, and yesterday's window is what says so. */
function openState(row, now) {
  const w = hoursWeek(row);
  if (!w) return null;
  const t = hisClock(now);
  const i = Math.max(0, DAY_KEYS.indexOf(t.day));
  /* A weekday the source never printed is unknown, not closed. Saying
     "Closed now" on a day nobody reported is the same falsehood the hours
     passes were written to avoid, so an absent day gets no badge at all.
     An empty list is a printed closure and still reads closed. */
  const todayRaw = w[DAY_KEYS[i]];
  if (todayRaw == null) return null;
  const today = todayRaw;
  const yRaw = w[DAY_KEYS[(i + 6) % 7]];
  const yesterday = Array.isArray(yRaw) ? yRaw : [];
  let open = false;
  let until = '';
  for (const [o, cl] of today) {
    const s = clockMins(o), e = clockMins(cl);
    if (s == null || e == null) continue;
    if (e > s ? (t.mins >= s && t.mins < e) : (t.mins >= s)) { open = true; until = cl; }
  }
  if (!open) {
    for (const [o, cl] of yesterday) {
      const s = clockMins(o), e = clockMins(cl);
      if (s == null || e == null) continue;
      if (e <= s && t.mins < e) { open = true; until = cl; }
    }
  }
  return { open, until };
}

/* A day whose whole span is midnight to midnight. */
function isAllDay(list) {
  const w = (list || []).filter(p => Array.isArray(p) && p.length >= 2);
  return w.length === 1 && clockMins(w[0][0]) === 0 && clockMins(w[0][1]) === 1440;
}

/* A day the page marks Closed but the venue plausibly trades is doubt, not a
   claim, so the row keeps it out of the week and records why. The day then says
   "Not confirmed" rather than "Not printed", and the page's own words sit
   behind a tap: a reason nobody can read is a reason that does not exist.
   His ruling, 29 Dec. */
function unknownDayNote(row, k) {
  const u = row && row.unknown_days;
  if (!u || typeof u !== 'object') return '';
  return String(u[k] || '').trim();
}
function dayCell(row, week, k) {
  const spans = week ? week[k] : null;
  if (spans != null) {
    return h('span', { class: 'wh-h' }, spans.length
      ? sortedWindows(spans).map(prettyWindow).join(', ') : 'Closed');
  }
  const why = unknownDayNote(row, k);
  if (!why) return h('span', { class: 'wh-h' }, 'Not printed');
  const out = h('span', { class: 'wh-h wh-unknown', title: why }, 'Not confirmed');
  out.setAttribute('role', 'button');
  out.setAttribute('tabindex', '0');
  out.setAttribute('aria-label', 'Not confirmed: ' + why);
  let note = null;
  const toggle = e => {
    if (e) { e.preventDefault(); e.stopPropagation(); }
    if (note) { note.remove(); note = null; return; }
    note = h('span', { class: 'wh-why' }, ' ' + why);
    out.after(note);
  };
  out.addEventListener('click', toggle);
  out.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') toggle(e); });
  return out;
}

function prettyWindow(pair) {
  const [o, cl] = pair;
  /* A window that runs from midnight to midnight is the whole day, and nobody
     reads a day as "00:00 - 24:00". The rule lives here so every 24-hour row,
     on every day of every week, speaks the same way. */
  if (clockMins(o) === 0 && clockMins(cl) === 1440) return 'Open 24 hours';
  return `${o} \u2013 ${cl}`;
}

/* The tail of a span that runs past midnight is stored as its own window and
   sits first in the array. A reader takes the first thing on the line as the
   opening, so the line is ordered for reading. Display only: the stored array
   and the open/closed maths are untouched. */
function sortedWindows(list) {
  /* A window that opens before six in the morning is the tail of the previous
     evening's span, so it belongs after the day's real windows, not before
     them: noon to 00:30 reads "12:00 - 23:59, 00:00 - 00:30". */
  const order = p => {
    const m = clockMins(p && p[0]);
    if (m == null) return 1e9;
    return m < 360 ? m + 1440 : m;
  };
  const sorted = (list || []).slice().sort((a, b) => order(a) - order(b));
  /* The tail of a span that runs past midnight is stored as its own window, and
     printing it as one gives "12:00 - 23:59, 00:00 - 01:00", which nobody reads
     as open until one. The two halves join back into one line here. A day with
     two real services keeps them: lunch still ends at 15:00 and only the late
     span is joined. Display only - the stored array and the open/closed maths
     are untouched. */
  const out = [];
  for (const p of sorted) {
    const last = out[out.length - 1];
    const endsLate = last && /^(23:59|24:00)$/.test(String(last[1]));
    const startsAtMidnight = /^00:00$/.test(String(p[0]));
    const allDay = last && /^00:00$/.test(String(last[0]));
    if (endsLate && startsAtMidnight && !allDay) out[out.length - 1] = [last[0], p[1]];
    else out.push(p);
  }
  return out;
}

/* A row's area, best source first: the cleaned area, then the area, then the
   area_group the source also carries. Reading only the first two put every row
   whose area field was blank into an "Other" bucket even when the row knew its
   locality in area_group - which is what Harsh saw on the Delhi tab. */
function areaKey(r) { return String((r && (r.area_clean || r.area || r.area_group)) || '').trim(); }

/* The source gives some hotels a district that is only the city again (Sofia,
   Catania), so the page can end up saying it twice. Say it once. */
function placeArea(row, entry) {
  const a = areaKey(row);
  if (!a) return '';
  const c = (entry && entry.city) || '';
  if (c && fold(a) === fold(c)) return '';
  return a;
}

/* 'Sofia · Sofia' and '3-star hotel in Sofia, Sofia' both become one Sofia. */
function onceList(s) {
  const parts = String(s || '').split(/\s*[,\u00b7]\s*/);
  const out = [];
  for (const p of parts) {
    const k = fold(p);
    if (!k) continue;
    if (out.length) {
      const prev = fold(out[out.length - 1]);
      if (prev === k || prev.endsWith(' ' + k)) continue;
    }
    out.push(p.trim());
  }
  return out.join(', ');
}

function citySlugOf(row) {
  return state.search.cities ? state.search.cities[row[2]] : row[2];
}

/* A dead end should still leave somewhere to go: offer the closest chip that
   is backed by rows, preferring one whose words overlap the query. */
function noResultSuggestion(q) {
  const list = state.suggest.list || [];
  if (!list.length) return null;
  const words = (q || '').toLowerCase().split(/\s+/).filter(w => w.length > 2);
  let best = null;
  let bestScore = -1;
  /* A city one keystroke away is a better answer than a chip that happens to
     share a word, so it is weighed first. */
  const wordsQ = foldWords(q);
  let bestCity = null;
  let bestCityScore = 0;
  for (const e of state.entries || []) {
    const s = entryScore(e, wordsQ);
    if (s >= 55 && s > bestCityScore) { bestCityScore = s; bestCity = { label: e.city, q: e.city, n: e.rows || 0 }; }
  }
  for (const a of list) {
    const hay = (a.label + ' ' + a.q + ' ' + (a.syn || '')).toLowerCase();
    let score = 0;
    for (const w of words) if (hay.includes(w)) score += 2;
    for (const w of words) if (w.length > 3 && hay.includes(w.slice(0, 4))) score += 1;
    if (!score) continue;          /* no shared words, so nothing to offer */
    score += Math.min(a.n, 5000) / 100000;
    if (score > bestScore) { bestScore = score; best = a; }
  }
  if (bestCity && (!best || bestScore < 4)) return bestCity;
  return best;
}

/* How well a place answers what was typed, and how much a reader would trust
   it. Order: the name is the query, the name starts with it, a whole word in
   the name matches, the query appears anywhere. Ties go to the place with a
   strong score AND a crowd behind it, so 5.0 on twelve reviews never outranks
   4.7 on three thousand. */
function nameMatchRank(name, needle) {
  const n = String(name || '').toLowerCase().trim();
  const q = String(needle || '').toLowerCase().trim();
  if (!q || !n) return 0;
  if (n === q) return 4;
  if (n.startsWith(q)) return 3;
  const esc = q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  if (new RegExp('(^|[^a-z0-9])' + esc, 'i').test(n)) return 2;
  if (n.includes(q)) return 1;
  return 0;
}
function trustScore(row) {
  const r = Number(row && row.rating) || 0;
  const c = Number(row && row.review_count) || 0;
  return r * Math.log10(11 + c);
}
function searchRank(a, b, needle) {
  return floorTier(b.row) - floorTier(a.row)
    || nameMatchRank(b.row.name, needle) - nameMatchRank(a.row.name, needle)
    || trustScore(b.row) - trustScore(a.row)
    || (Number(b.row.review_count) || 0) - (Number(a.row.review_count) || 0);
}

function paintResults(q) {
  const box = $('#results');
  if (!box) return;
  const needle = q.toLowerCase();
  const attr = state.search.attr;

  /* An attribute search needs its row list, which is fetched once and kept. */
  if (attr && state.search.attrId !== attr.id) {
    state.search.attrId = attr.id;
    state.search.attrRows = null;
    box.innerHTML = '';
    box.append(h('div', { class: 'results' }, h('p', { class: 'note' }, 'Searching every city…'), skeletonCards(4)));
    ensureAttrRows(attr.id).then(rows => {
      if (state.search.attrId !== attr.id) return;
      state.search.attrRows = rows;
      paintResults(state.search.q);
    });
    return;
  }
  if (!attr) { state.search.attrId = null; state.search.attrRows = null; }

  box.innerHTML = '';
  box.append(h('div', { class: 'results' }, h('p', { class: 'note' }, 'Searching every city…'), skeletonCards(4)));

  if (!state.search.rows) return;
  /* still fetching, and nothing to show yet: the skeleton stays up */
  if (!state.search.rows.length && state.search.loading) return;
  box.innerHTML = '';

  const wrap = h('div', { class: 'results' });
  box.append(wrap);

  if (state.search.error) {
    wrap.append(h('p', { class: 'note' }, `Search is not available right now (${state.search.error}).`));
    return;
  }

  const LIMIT = 60;
  const hits = [];
  const groups = new Map();
  const addTo = (key, label, entry, item) => {
    if (!groups.has(key)) groups.set(key, { label, entry, items: [], seen: new Set() });
    const g = groups.get(key);
    const sig = [item.row.name, item.row.area, item.kind].join('|');
    if (g.seen.has(sig)) return;      /* the data holds a few exact repeats */
    g.seen.add(sig);
    g.items.push(item);
  };

  const words = foldWords(q);
  const rows = attr ? (state.search.attrRows || []) : state.search.rows;
  for (const row of rows) {
    /* The floor does not hide a result. A place that is on its city page is a
       place search has to answer with; the line only puts it under the rows
       that clear it. */
    const cityName = row.cityName;
    if (!attr && words.length && !wordsScore(foldWords(row.name + ' ' + row.area + ' ' + cityName), words)) continue;
    if (row.id == null) continue;
    const entry = findEntry(row.slug) || { city: row.slug, slug: row.slug };
    const key = entry.group === 'other' ? row.slug + '#' + cityName : row.slug;
    hits.push({
      key, entry, label: entry.group === 'other' ? cityName || entry.city : entry.city,
      item: {
        idx: row.id,
        kind: row.kind,
        row: {
          name: row.name, area: row.area, kind: row.kind, rating: row.rating,
          review_count: row.reviews, category: row.cat, closed: row.closed === true,
          temp_closed: row.temp_closed === true
        }
      }
    });
  }

  for (const slug in state.added) {
    const entry = findEntry(slug) || { city: slug, slug };
    const list = state.added[slug];
    for (let j = 0; j < list.length; j++) {
      const r = list[j];
      const hay = [r.name, r.area, r.city].join(' ').toLowerCase();
      if (!hay.includes(needle)) continue;
      hits.push({ key: slug, entry, label: entry.city, item: { idx: 'a' + j, kind: r.kind, row: r } });
    }
  }

  /* An area is a place you can walk into: a heading you can open, then the
     places inside it. Typing a neighbourhood should never leave you with a
     flat list of streets. */
  const areas = new Map();
  for (const hit of hits) {
    const name = String(hit.item.row.area || '').trim();
    if (!name || !plausibleArea(name) || areaScore(name, needle) < 40) { addTo(hit.key, hit.label, hit.entry, hit.item); continue; }
    const akey = hit.entry.slug + '|' + name.toLowerCase();
    if (!areas.has(akey)) areas.set(akey, { name, entry: hit.entry, items: [], seen: new Set() });
    const g = areas.get(akey);
    const sig = [hit.item.row.name, hit.item.kind].join('|');
    if (g.seen.has(sig)) continue;
    g.seen.add(sig);
    g.items.push(hit.item);
  }
  const areaList = [...areas.values()].sort((x, y) => y.items.length - x.items.length || x.name.localeCompare(y.name)).slice(0, 3);

  /* A city that matches belongs at the top as its own header, even when the
     query was misspelt and none of its places answer to it by name. This is
     what makes 'san fransico' land on San Francisco rather than on nothing. */
  if (!attr) {
    for (const slug of citiesForQuery(needle).slice(0, 6)) {
      const entry = findEntry(slug);
      /* a header with nothing under it is worse than no header: only a city
         whose places are already in hand gets one */
      if (!entry || !idxCache.cities.has(slug)) continue;
      const key = entry.group === 'other' ? slug + '#' + entry.city : slug;
      let g = groups.get(key);
      if (!g) { g = { label: entry.city, entry, items: [], seen: new Set() }; groups.set(key, g); }
      g.head = true;
      if (g.items.length) continue;
      for (const row of idxCache.cities.get(slug) || []) {
        if (row.id == null) continue;
        const sig = [row.name, row.area, row.kind].join('|');
        if (g.seen.has(sig)) continue;
        g.seen.add(sig);
        g.items.push({
          idx: row.id, kind: row.kind,
          row: { name: row.name, area: row.area, kind: row.kind, rating: row.rating, review_count: row.reviews, category: row.cat, closed: row.closed === true, temp_closed: row.temp_closed === true }
        });
      }
    }
  }

  if (!groups.size && !areaList.length) {
    /* Still fetching: an empty answer now is not "nothing matches", it is "not
       yet", and flashing it at him while the shard lands reads as a miss. */
    if (state.search.loading) return;
    const fallback = noResultSuggestion(q);
    wrap.append(h('div', { class: 'empty' },
      h('h2', null, 'Nothing for that'),
      h('p', null, attr
        ? `No place in the guide matches ${attr.label.toLowerCase()} yet.`
        : `No place, area or city matches “${q}”. Try a shorter word, or browse below.`),
      fallback ? h('p', null,
        h('button', {
          class: 'sug', type: 'button',
          onclick: () => { const i = $('#q'); if (i) { i.value = fallback.label; i.dispatchEvent(new Event('input', { bubbles: true })); } }
        }, h('span', null, fallback.label), h('span', { class: 'sug-n' }, num(fallback.n)))) : null,
      h('p', null, h('a', { class: 'morelink', href: '#/' }, 'Back to the cities'))));
    return;
  }

  const all = [...groups.values()];
  /* The city he typed comes first, even when a place name merely contains the
     word: typing "barcelona" must not bury Barcelona under Excursions
     Barcelona. After it, a list whose best card matches the name more exactly
     leads, and only then does size decide. */
  const isExactCity = g => String((g.entry && g.entry.city) || g.label || '').toLowerCase().trim() === needle ? 0 : 1;
  const bestNameRank = g => g.items.reduce((n, it) => Math.max(n, nameMatchRank(it.row.name, needle)), 0);
  const heads = all.filter(g => g.head).sort((a, b) => isExactCity(a) - isExactCity(b) || b.items.length - a.items.length || a.label.localeCompare(b.label));
  const rest = all.filter(g => !g.head).sort((a, b) => bestNameRank(b) - bestNameRank(a) || b.items.length - a.items.length || a.label.localeCompare(b.label));
  const strongAreas = areaList.filter(g => areaScore(g.name, needle) >= 80);
  const weakAreas = areaList.filter(g => areaScore(g.name, needle) < 80)
    .sort((a, b) => areaScore(b.name, needle) - areaScore(a.name, needle) || b.items.length - a.items.length);
  const lists = all.length + areaList.length;
  const total = all.reduce((n, g) => n + g.items.length, 0) + areaList.reduce((n, g) => n + g.items.length, 0);

  wrap.append(h('div', { class: 'results-head' },
    h('h2', null, attr ? attr.label : areaList.length && !all.length ? 'Areas' : 'Results'),
    h('span', { class: 'n' }, `${num(total)} places${lists > 1 ? ' in ' + num(lists) + ' lists' : ''}`)));

  let shown = 0;

  /* the area he typed, as a heading you can open */
  const renderArea = g => {
    const href = `#/area/${g.entry.slug}/${encodeURIComponent(g.name)}`;
    g.items.sort((x, y) => searchRank(x, y, needle));
    const sec = h('section', { class: 'resultarea' },
      h('a', { class: 'resultarea-head', href },
        h('span', { class: 'resultarea-name' }, g.name),
        h('span', { class: 'resultarea-sub' }, [g.entry.city, g.entry.country, `${num(g.items.length)} place${g.items.length === 1 ? '' : 's'}`].filter(Boolean).join(' · ')),
        icon('go')),
      h('div', { class: 'cards' }, g.items.slice(0, 6).map(it => placeCard(g.entry, it.row, it.idx,
        canonKind(it.kind) === 'hotel' ? { noLine: true, hotel: true } : { noLine: true }))));
    if (g.items.length > 6) {
      sec.append(h('a', { class: 'morelink', href }, `All ${num(g.items.length)} in ${g.name}`, icon('go')));
    }
    wrap.append(sec);
  };

  const renderCity = g => {
    g.items.sort((a, b) => searchRank(a, b, needle));
    const take = g.items.slice(0, Math.min(6, LIMIT - shown));
    const sec = h('section', { class: 'resultcity' });
    sec.append(h('div', { class: 'resultcity-head' },
      h('span', { class: 'resultcity-name' }, h('a', { href: `#/city/${g.entry.slug}` }, g.label),
        g.entry.state ? h('span', { class: 'city-state' }, g.entry.state) : null),
      h('span', { class: 'resultcity-name' }, g.head
        ? `${num(g.entry.rows || g.items.length)} places`
        : `${g.items.length} match${g.items.length === 1 ? '' : 'es'}`)));
    const cards = h('div', { class: 'cards' });
    for (const it of take) {
      const isHotel = canonKind(it.kind) === 'hotel';
      cards.append(placeCard(g.entry, it.row, it.idx, isHotel ? { hotel: true, noLine: false } : { kindLabel: kindMeta(it.kind).label }));
      shown++;
    }
    sec.append(cards);
    if (g.items.length > take.length) {
      sec.append(h('a', { class: 'morelink', href: g.head ? `#/city/${g.entry.slug}` : `#/city/${g.entry.slug}/${kindTab(g.items[0].kind)}` },
        g.entry.group === 'other' ? 'See the full list' : `Open ${g.label}`, icon('go')));
    }
    wrap.append(sec);
  };

  for (const g of strongAreas) renderArea(g);
  for (const g of heads) renderCity(g);
  for (const g of weakAreas) renderArea(g);
  for (const g of rest) {
    if (shown >= LIMIT) break;
    renderCity(g);
  }
  settleRestore();
}

/* ---------- city ---------- */

/* A city opens on its own photograph, the way the home screen does. Where we
   hold no cover, the page is still the city: a quiet typographic block, never
   a grey rectangle and never another city's picture. */
function cityHero(entry, all, area) {
  const title = area || entry.city;
  const sub = area
    ? [entry.city, entry.country].filter(Boolean).join(', ')
    : [entry.state && entry.state !== entry.city ? entry.state : '', entry.country].filter(Boolean).join(', ');
  const back = h('a', { class: 'backbtn', href: area ? `#/city/${entry.slug}` : '#/' }, icon('back'), area ? entry.city : 'Cities');
  const c = state.covers[entry.slug];

  /* The covers can still be in flight when a city opens, so the page paints as
     a typographic block at once. If a photograph turns up for this city, the
     hero is drawn again with it: one page, one swap, nothing waited for. */
  if (!area && !state.coversReady) {
    onCovers(() => {
      const cur = state.current;
      const host = document.querySelector('#view .cityhero.typeonly');
      if (!host || !cur || cur.slug !== entry.slug) return;
      const fresh = cityHero(entry, all, area);
      if (fresh && fresh.parentNode == null) host.replaceWith(fresh);
    });
  }

  if (area || !c || !c.f) {
    return h('section', { class: 'cityhero typeonly' },
      back,
      h('div', { class: 'citytype' },
        h('h1', null, title),
        sub ? h('p', { class: 'citytype-sub' }, sub) : null));
  }

  const credit = h('p', { class: 'cover-credit', hidden: 'hidden' });
  fillCredit(credit, entry, c);
  return h('section', { class: 'cityhero' },
    h('div', { class: 'cityart' }, cityCover(entry)),
    back,
    h('div', { class: 'cityhero-in' },
      h('h1', null, title),
      sub ? h('p', { class: 'cityhero-sub' }, sub) : null),
    credit);
}

async function renderCity(slug, tab, area) {
  const entry = findEntry(slug);
  if (!entry) { go('#/'); return; }
  const token = ++routeToken;
  closeSheet(true);
  state.repaint = null;
  state.current = { slug, tab };
  const view = $('#view');
  view.innerHTML = '';
  /* One back-to-top button at a time, and on the body: a fixed element inside
     a view that animates is positioned against the view, which put the button
     at the bottom of the document instead of the bottom of the screen. */
  for (const n of document.querySelectorAll('.totop')) n.remove();
  view.classList.remove('is-entering');
  void view.offsetWidth;
  view.classList.add('is-entering');

  view.append(h('div', { class: 'pad' },
    h('a', { class: 'backbtn', href: '#/' }, icon('back'), 'Cities'),
    h('div', { style: 'margin-top:20px' }, skeletonCards(5))));

  let rows;
  try {
    rows = await loadCity(entry.file);
  } catch (e) {
    if (token !== routeToken) return;
    const offline = /504|fetch|network|Failed/i.test(String(e.message));
    view.innerHTML = '';
    view.append(h('div', { class: 'pad' },
      h('a', { class: 'backbtn', href: '#/' }, icon('back'), 'Cities'),
      h('div', { class: 'empty' },
        h('h2', null, entry.city),
        h('p', null, offline
          ? `${entry.city} is not saved on this device yet. Open it once with a connection and it will stay available offline.`
          : `Could not load ${entry.city}. ${e.message}`))));
    return;
  }
  if (token !== routeToken) return;

  /* Hotels come from their own layer and are only fetched for cities that have
     them, so the tab appears where there is something behind it and nowhere
     else. */
  const hotels = await loadHotels(entry.slug, entry);
  if (token !== routeToken) return;

  let all = allRows(entry);
  /* A city can keep its hotels in its own file and in the hotels layer at the
     same time (Granada, Spain is both). Both lists are wanted, but one hotel
     must not be drawn twice, so a layer row is skipped when the city file
     already holds the same link. Duplicates inside one source are left alone. */
  const cityLinks = new Set();
  for (let i = 0; i < all.length; i++) { const k = rowLinkKey(all[i]); if (k) cityLinks.add(k); }
  for (let j = 0; j < hotels.length; j++) {
    const k = rowLinkKey(hotels[j]);
    if (k && cityLinks.has(k)) continue;
    if (!hotels[j]._i) hotels[j]._i = 'h' + j;
    if (k) cityLinks.add(k);
    all.push(hotels[j]);
  }
  /* An area is the same screen with the list narrowed to one neighbourhood. */
  if (area) all = all.filter(r => areaKey(r).toLowerCase() === area.toLowerCase());
  /* Whether this city's menus say anything about veg at all. Where they do
     not, the veg question is not offered rather than answered with a guess. */
  state.dietData = dietDataPresent(all);
  if (state.pickSlug !== slug) {
    /* The chosen area lives in ?a=, and a query string survives a hash change.
       It was therefore being carried from one city to the next: a Chennai
       neighbourhood filtered Barcelona and left the page empty under a
       breadcrumb naming Mylapore. The parameter is honoured only on a fresh
       load of the city it belongs to; changing city clears the area and drops
       it from the URL. */
    const freshLoad = !state.pickSlug;
    state.pickSlug = slug;
    if (freshLoad) {
      let q = null;
      try { q = new URLSearchParams(location.search).get('a'); } catch (e) { q = null; }
      state.areaPick = q || null;
    } else {
      state.areaPick = null;
      try {
        const u = new URL(location.href);
        if (u.searchParams.has('a')) {
          u.searchParams.delete('a');
          history.replaceState(null, '', u.pathname + (u.search ? u.search : '') + u.hash);
        }
      } catch (e) { /* the filter is cleared even when the URL cannot be rewritten */ }
    }
  }
  const kinds = cityKinds(all);
  /* A tab's number is what the page can draw, not how many rows the file holds.
     The default filter drops a row with no rating unless it is a sight or one of
     his picks, so counting those rows printed "66 of 68" on a page that could
     never show 68 and made the whole list look like it was losing rows. */
  /* Every row in the file is drawable, so the tab's number is the file's
     number. */
  /* A tab's number follows the same floor as the list under it, so the count
     never promises rows the page will not draw. Only dining has a floor. */
  /* Every row of the tab is drawn now: the floor orders the list instead of
     hiding rows, so a tab's number is the number of places it really holds. */
  const drawable = () => true;
  const countOf = kind => all.filter(r => canonKind(r.kind) === kind && drawable(r)).length;
  let kind = tabToKind(tab);
  if (!kinds.includes(kind) || !countOf(kind)) {
    kind = kinds.find(k => countOf(k) > 0) || kinds[0] || 'eat';
  }
  const activeTab = kindMeta(kind).tab;
  state.current = { slug, tab: activeTab };
  state.lastTab = activeTab;

  view.innerHTML = '';
  view.append(cityHero(entry, all, area));
  if (area) view.append(h('p', { class: 'areanote' }, 'Some places in this area are not listed here yet.'));

  const tabs = h('div', { class: 'tabs', role: 'tablist' });
  for (const k of kinds) {
    const m = kindMeta(k);
    tabs.append(h('button', {
      class: 'tab', role: 'tab', type: 'button', 'aria-selected': String(k === kind),
      onclick: () => {
        resetCategoriesFor(m.tab);
        go(area ? `#/area/${entry.slug}/${encodeURIComponent(area)}/${m.tab}` : `#/city/${entry.slug}/${m.tab}`);
      }
    }, m.label, h('span', { class: 'tab-n' }, num(countOf(k)))));
  }

  const chip = h('button', { class: 'chipbtn', type: 'button', onclick: () => openSheet(entry, kind) },
    icon('filter'), 'Filters', h('span', { class: 'count' }, ''));
  const reset = h('button', { class: 'resetbtn', type: 'button', onclick: () => { resetFilters(); paint(); } }, 'Reset');
  const match = h('span', { class: 'matchline' }, '');
  const toggles = h('div', { class: 'togglerow' });

  /* A second way to see the same city, never a replacement for the grid. The
     tabs, the chips, the search and the back arrow are untouched: this only
     swaps what the list below them draws. A city whose rows carry photographs
     opens by area, one whose rows do not opens on the grid, and the pick is
     remembered per city. */
  const viewKey = 'gp:view:' + entry.slug;
  let storedView = null;
  try { storedView = localStorage.getItem(viewKey); } catch (e) { storedView = null; }
  if (storedView !== 'grid' && storedView !== 'area') storedView = null;
  const viewSwitch = h('div', { class: 'viewswitch', role: 'group', 'aria-label': 'How to show this city' });
  function paintViewSwitch() {
    viewSwitch.hidden = kind === 'hotel';
    viewSwitch.innerHTML = '';
    for (const [v, label] of [['grid', 'Grid'], ['area', 'By area']]) {
      viewSwitch.append(h('button', {
        class: 'vsbtn', type: 'button', 'aria-pressed': String(state.cityView === v),
        onclick: () => { if (state.cityView !== v) setView(v); }
      }, label));
    }
  }
  function setView(v) {
    state.cityView = v;
    try { localStorage.setItem(viewKey, v); } catch (e) { /* a private window still switches */ }
    paintViewSwitch();
    paint();
  }
  /* Filters leads the row: a button at the end of a scrolling row is the one
     that gets cut in half, and he should never see a half button. */
  const bar = h('div', { class: 'filterbar' }, chip, toggles, reset, match);
  const picker = h('div', { class: 'areapick', role: 'group', 'aria-label': 'Choose an area' });
  /* The picker keeps a line of its own: nothing sits on top of a chip, and the
     row scrolls edge to edge however long the area names are. */
  const list = h('div', { id: 'list', class: 'list' });

  const toTop = h('button', {
    class: 'totop', type: 'button', 'aria-label': 'Back to the top',
    onclick: () => window.scrollTo({ top: 0, behavior: 'smooth' })
  }, '\u2191');
  /* The country he is inside, and the area if one is on, sits as a small
     crumb by the tabs: the context is always visible without a list of chips. */
  const crumb = h('div', { class: 'crumb' });
  const paintCrumb = () => {
    /* A name that is not an area of this city is not a filter, it is a stale
       link. Dropping it here - before the breadcrumb and the chips are drawn -
       means the page can never be left blank under a crumb naming another
       city's neighbourhood, and the chips always offer the way back. */
    if (state.areaPick) {
      const here = new Set(all.map(r => areaLabel(r)).filter(Boolean));
      if (!here.has(state.areaPick)) {
        const was = state.areaPick;
        state.areaPick = null;
        try {
          const u = new URL(location.href);
          if (u.searchParams.has('a')) {
            u.searchParams.delete('a');
            history.replaceState(null, '', u.pathname + (u.search ? u.search : '') + u.hash);
          }
        } catch (e) { /* nothing to rewrite */ }
        setTimeout(() => toast('"' + was + '" is not an area of ' + entry.city + ' - showing all areas'), 60);
      }
    }
    const parts = [(entry.country || '').trim(), state.areaPick || ''].filter(Boolean);
    crumb.textContent = parts.join(' / ');
    crumb.hidden = !parts.length;
  };
  paintCrumb();
  /* His bars, said plainly under the tabs: a thin tab is a bar being applied,
     not rows going missing. The line only appears where the numbers differ. */
  const floorLine = () => {
    const f = KIND_FLOOR[canonKind(kind)];
    if (!f) return '';
    const total = all.filter(r => canonKind(r.kind) === kind).length;
    const kept = all.filter(r => canonKind(r.kind) === kind && meetsFloor(r)).length;
    if (!total || total === kept) return '';
    /* The dining line is a range, so it is said as one: the requirement at the
       bottom of the range, sliding to the requirement at the top. */
    const bar = f.sliding
      ? `${f.ratingHigh} at ${num(f.reviewsMin)} ratings, sliding to ${f.ratingLow} at ${num(f.reviewsHigh)}`
      : f.scale === 10
        ? `${f.rating} on the 10-point scale with ${num(f.reviews)} reviews`
        : f.strictRating
        ? `above ${f.rating} with ${num(f.reviews)} ratings`
        : `${f.rating} with ${num(f.reviews)} ratings`;
    /* Rows that carry a listing rating and no review count are named as their
       own group: they sit below the line like the rest, but they are not
       failures and the line does not say they are. */
    const tierRows = all.filter(r => canonKind(r.kind) === kind && noCountTier(r));
    const tier = tierRows.length;
    const names = Array.from(new Set(tierRows.map(listingSource)));
    const rest = total - kept - tier;
    /* A row with no review count is unknown, not unqualified. Counting it in the
       denominator says "0 of 76 clear the bar" about a tab where 76 rows were
       never tested, which is true and reads as a failure. The denominator is the
       rows that carry a count; the untested ones are named separately below it. */
    const tested = total - tier;
    let line = tested
      ? `${num(kept)} of ${num(tested)} with a review count clear ${bar}.`
      : `None of the ${num(total)} here carries a review count to test against ${bar}.`;
    if (tier) line += ` ${num(tier)} from ${names.join(' and ')} listings with no review counts yet, shown under All areas and out of the rating filters.`;
    if (rest > 0) line += ' The rest sit below the line.';
    return line;
  };
  /* The line explained rows drawn under the bar. Nothing is drawn under the bar
     now, so it is gone rather than left saying "0 of 76 clear" over an empty
     tab; the empty state below says what is being held back and why. */
  const floorNote = null;
  view.append(h('div', { class: 'stickybar' }, viewSwitch, crumb, tabs, picker, bar, floorNote), list);
  document.body.append(toTop);

  /* Every area in this city as a picker that stays on screen. The counts come
     from the same rows the grid draws on the tab he is on, so the chip and the
     list can never disagree. */
  /* A row with no locality anywhere gets no chip and no heading: it is not a
     category, it is a row with nothing to say about where it is. It shows
     under All areas and nowhere else, and no placeholder stands in for it. */
  function areaLabel(r) { return areaKey(r); }

  /* Past twelve areas the row stops being a menu and becomes a drag: the
     twelve biggest stay and one last chip says how many there really are and
     opens the rest in place. A city with twelve or fewer draws exactly as it
     always did, with no extra chip. */
  const AREA_ROW_CAP = 12;
  let areaRowOpen = false;
  let pickerItems = [];
  let pickerTotal = 0;

  function drawPicker(items, total) {
    /* Hotels carry no area of their own, so an area picker over them is a row of
       chips that cannot narrow anything. */
    if (kind === 'hotel') { picker.hidden = true; picker.innerHTML = ''; return; }
    /* A rail needs three names AND at least three rows outside the largest one.
       The count of names alone is not enough, and neither is a share: Utrecht's
       Dining tab is 58 rows across 8 areas with Binnenstad holding 79 per cent,
       which leaves 12 places in the other 7 chips - a rail worth drawing.
       Regensburg's is 33 rows with one Altstadt name and almost nothing outside
       it, which is a rail offering "all of it" and reading as a city with no
       areas. Both fail a "largest over half" test; only Regensburg deserves to.
       How lopsided a city is stays worth reporting, it just does not decide this.
       The rows keep their area and their note either way - the evidence is never
       damaged to tidy a rail. */
    const biggest = items.reduce((m, it) => Math.max(m, it[1].length), 0);
    const outside = Math.max(0, total - biggest);
    if (items.length < 3 || outside < 3) {
      picker.hidden = true;
      picker.innerHTML = '';
      return;
    }
    picker.hidden = false;
    const keep = picker.scrollLeft;
    picker.innerHTML = '';
    pickerItems = items;
    pickerTotal = total;
    /* A second tap on the chosen chip clears it, the same state as All areas:
       the way out of a filter is the thing that put it there. Clearing drops
       ?a= from the URL too, so back and forward cannot land on an area the
       reader has already left and a copied link carries no stale filter. */
    const pick = (name, n, on) => h('button', {
      class: 'pickchip', type: 'button', 'aria-pressed': String(on),
      onclick: () => setAreaPick(on || name === 'All areas' ? null : name)
    }, name, h('span', { class: 'pickchip-n' }, num(n)));
    picker.append(pick('All areas', total, !state.areaPick));
    const capped = !areaRowOpen && items.length > AREA_ROW_CAP;
    let shown = capped ? items.slice(0, AREA_ROW_CAP) : items;
    /* The picked area is never one of the hidden ones: a chip the reader
       cannot see is a filter he cannot clear. */
    if (state.areaPick && !shown.some(([n]) => n === state.areaPick)) {
      const picked = items.find(([n]) => n === state.areaPick);
      if (picked) shown = shown.concat([picked]);
    }
    for (const [name, list] of shown) picker.append(pick(name, list.length, state.areaPick === name));
    if (capped) {
      /* The count is the real number of areas, not the number on screen: the
         chip is a door, and the door should say how big the room is. */
      picker.append(h('button', {
        class: 'pickchip pickchip-more', type: 'button',
        'aria-label': `Show all ${items.length} areas`,
        onclick: () => { areaRowOpen = true; drawPicker(pickerItems, pickerTotal); }
      }, `All ${items.length} areas`, h('span', { class: 'pickchip-n' }, '\u203A')));
    }
    picker.scrollLeft = keep;
    /* A page opened on a chosen area has to show which one it is, not leave the
       answer off the right-hand edge. */
    if (state.areaPick) {
      const el = picker.querySelector('.pickchip[aria-pressed="true"]');
      if (el) {
        const pr = picker.getBoundingClientRect(), er = el.getBoundingClientRect();
        picker.scrollLeft += (er.left - pr.left) - Math.max(0, (pr.width - er.width) / 2);
      }
    }
  }

  function setAreaPick(name) {
    state.areaPick = name || null;
    try {
      const qs = new URLSearchParams(location.search);
      if (state.areaPick) qs.set('a', state.areaPick); else qs.delete('a');
      const q = qs.toString();
      history.replaceState(null, '', location.pathname + (q ? '?' + q : '') + location.hash);
    } catch (e) { /* a page opened from a file has no history to rewrite */ }
    paint();
  }

  /* The questions he asks before choosing a place, on the page rather than
     behind the Filters button. Each one appears only where the data can answer
     it, so no chip offers a filter that would empty the screen. */
  function drawToggles(tabRows) {
    const f = state.filters;
    toggles.innerHTML = '';
    /* No number on a toggle: the labels are the useful part, and three of them
       with counts do not fit one row of a phone. */
    const tog = (label, on, fn) => h('button', {
      class: 'togchip', type: 'button', 'aria-pressed': String(on),
      onclick: () => { fn(); paint(); }
    }, label);

    /* Open now appears only when the hours are complete enough to be honest:
       four rows in five have to say something before the switch is offered at
       all. Where the hours are missing it stays hidden rather than guessing. */
    const timed = tabRows.filter(r => openState(r) !== null).length;
    if (tabRows.length && timed / tabRows.length >= 0.8) {
      toggles.append(tog('Open now', f.openNow, () => { f.openNow = !f.openNow; }));
    }

    /* No diet chip here: he filters veg at the menu of the place he is
       reading, not across a city list. Nothing leaves a list for diet. */
    const secs = tabRows.map(r => (r.menu ? menuSections(r) : String(r.serves || '')));
    for (const [key, label] of [['drinks', 'Drinks'], ['alcohol', 'Alcohol'], ['dessert', 'Desserts']]) {
      const n = tabRows.filter((r, j) => (r.serves ? String(r.serves).indexOf(SERVE_LETTER[key]) >= 0 : (secs[j] && SERVES[key].test(secs[j])))).length;
      if (!n) continue;
      toggles.append(tog(label, f.serves.has(key), () => {
        if (f.serves.has(key)) f.serves.delete(key); else f.serves.add(key);
      }));
    }
    /* One chip that steps through the orders, so it reads as the same kind of
       thing as the chips beside it rather than a menu in disguise. The label
       says the order in force, the way Open now says its state. */
    const SORT_LABEL = { rec: 'Recommended', price: 'Price: low', rating: 'Rating: high' };
    const sortChip = h('button', {
      class: 'togchip sortchip', type: 'button',
      'aria-pressed': String(state.sort !== 'rec'),
      'aria-label': 'Order: ' + SORT_LABEL[state.sort] + '. Tap to change it.',
      onclick: () => {
        state.sort = state.sort === 'rec' ? 'price' : (state.sort === 'price' ? 'rating' : 'rec');
        paint();
      }
    }, SORT_LABEL[state.sort]);
    toggles.append(sortChip);
  }

  function paint() {
    const tabRows = all.filter(r => canonKind(r.kind) === kind);
    /* A hotel is not found by walking a district; it is booked before the trip.
       With most hotel rows carrying no area, the grouped view falls back to
       star-rating brackets, which say nothing about where anything is. */
    if (kind === 'hotel') state.cityView = 'grid';
    if (!state.cityView) {
      const withPhoto = tabRows.filter(r => rowImages(r).length).length;
      state.cityView = storedView || (tabRows.length && withPhoto / tabRows.length >= 0.6 ? 'area' : 'grid');
    }
    /* Drawn on every paint, not only the first: a repaint after the photographs
       land must not leave the switch behind. */
    paintViewSwitch();
    paintCrumb();
    let shown = tabRows.filter(r => passes(r));
    /* A veg choice never empties the screen. If every flagged place here says
       the other thing, the choice yields and the list stands: a blank page
       teaches nothing, and a flag is not a reason to hide a whole city. */

    const nActive = activeFilterCount();
    chip.dataset.active = nActive ? '1' : '0';
    chip.querySelector('.count').textContent = nActive ? String(nActive) : '';
    reset.hidden = !nActive;

    /* The denominator is the drawable count, the same number the tab prints. */
    const tabTotal = tabRows.filter(drawable).length;
    match.textContent = shown.length === tabTotal
      ? ''
      : `${num(shown.length)} of ${num(tabTotal)}`;
    list.innerHTML = '';

    if (!tabRows.length) {
      const label = kindMeta(kind).plural;
      picker.innerHTML = ''; picker.hidden = true;
      list.append(h('div', { class: 'empty' },
        h('h2', null, `No ${label} here yet`),
        h('p', null, `Nothing in ${entry.city} is filed under ${label} yet.`)));
      return;
    }
    if (!shown.length) {
      picker.innerHTML = ''; picker.hidden = true;
      /* The bar is the list now, so a city can hold rows and draw none. That is
         not an empty tab and must not read as one: say how many places are being
         held back and why, in plain words, because a blank page looks like a bug
         and this is a decision. */
      const heldByBar = tabRows.filter(r => !meetsFloor(r)).length;
      if (heldByBar === tabRows.length) {
        list.append(h('div', { class: 'empty' },
          h('h2', null, 'No place here clears the bar yet'),
          h('p', null, `${num(heldByBar)} ${heldByBar === 1 ? 'place is' : 'places are'} held back: ${heldByBar === 1 ? 'it does' : 'they do'} not carry a rating and review count that clear the line. ${heldByBar === 1 ? 'It keeps its page' : 'They keep their pages'}, and search still finds ${heldByBar === 1 ? 'it' : 'them'}.`)));
        return;
      }
      /* The veg filter is driven by printed marks. Where no menu in this city
         carries one, the filter has nothing to answer from, and an empty list
         would read as a bug rather than as the data being thin. Say which it is,
         and say it only in that case: the line appears where the list would
         otherwise be blank. */
      const dietNow = state.filters.diet;
      const anyPrintedMark = all.some(r => menuMarks(r));
      if ((dietNow === 'veg' || dietNow === 'egg') && !anyPrintedMark) {
        list.append(h('div', { class: 'empty' },
          h('h2', null, 'No printed veg marks yet'),
          h('p', null, 'No menu here carries a veg mark the restaurant printed, so this filter has nothing to answer from. The marks that exist are read from dish names, and those are not shown.'),
          h('p', null, h('button', { class: 'resetbtn', type: 'button', onclick: () => { resetFilters(); paint(); } }, 'Clear all filters'))));
        return;
      }
      list.append(h('div', { class: 'empty' },
        h('h2', null, 'Nothing matches'),
        h('p', null, 'Loosen a filter and the list fills back up.'),
        h('p', null, h('button', { class: 'resetbtn', type: 'button', onclick: () => { resetFilters(); paint(); } }, 'Clear all filters'))));
      return;
    }
    /* One list, narrowed by the picker above it. The areas are no longer
       repeated as headings down the page: that is the block he was scrolling
       past to find anything. */
    const byArea = new Map();
    for (const r of shown) {
      const k = areaLabel(r);
      if (!byArea.has(k)) byArea.set(k, []);
      byArea.get(k).push(r);
    }
    const areaItems = [...byArea.entries()]
      .filter(([name]) => name)
      .sort((a, b) => b[1].length - a[1].length || a[0].localeCompare(b[0]));
    if (state.areaPick && !byArea.has(state.areaPick)) state.areaPick = null;
    const byAreaView = state.cityView === 'area';
    list.classList.toggle('byarea', byAreaView);
    drawPicker(areaItems, shown.length);
    drawToggles(tabRows);
    /* The area heading sticks under the sticky bar, so it has to know how tall
       that bar is on this screen. Measured, not guessed. */
    const sb = document.querySelector('.stickybar');
    if (sb) document.documentElement.style.setProperty('--sbh', sb.offsetHeight + 'px');
    const picked = state.areaPick ? (byArea.get(state.areaPick) || []) : shown;
    const groups = groupRows(entry, picked, {
      area: !!area, flat: !byAreaView,
      /* Recommended is the page exactly as it was; the other two are his. */
      order: state.sort === 'rec' ? null : (l => orderRows(l, state.sort))
    });
    const single = groups.length === 1;
    /* The cards arrive in chunks as the reader scrolls. A tab can hold three
       hundred places, and building every card at once means every photograph
       on the tab is asked for at the same moment: on a phone that is hundreds
       of images at once, which is enough to stall the page. */
    const slots = [];
    for (const g of groups) {
      const box = h('section', { class: 'area' });
      /* Rows with no area of their own used to render as a nameless tail: a
         strip of cards with no heading and no count, after the last named
         section. In by-area view they get the city's own name so the page
         accounts for every card it draws. */
      const gname = g.name || '';
      if ((!single || byAreaView) && gname) {
        const noun = kind === 'hotel' ? 'hotel' : 'place';
        box.append(h('div', { class: 'areahead' },
          h('span', { class: 'areaname' }, gname),
          h('span', { class: 'areacount' }, `${g.list.length} of ${shown.length} ${noun}${shown.length === 1 ? '' : 's'}`)));
      }
      const cards = h('div', { class: (kind === 'hotel' ? 'cards hotelcards' : 'cards') + (byAreaView ? ' areastrip' : '') });
      let nav = null;
      if (byAreaView) {
        nav = stripArrows(cards);
        /* A strip starts with its first card whole, on the page's own gutter,
           and the left handle waits until it has been scrolled. */
        cards.scrollLeft = 0;
        box.append(h('div', { class: 'stripwrap' }, cards, nav.prev, nav.next));
      } else {
        box.append(cards);
      }
      list.append(box);
      slots.push({ cards, rows: g.list, at: 0, nav });
    }
    const sentinel = h('div', { class: 'sentinel' });
    list.append(sentinel);
    let si = 0;
    let io = null;
    let byAreaGuard = 0;
    /* A budget shared across sections starved every section after the first:
       in by-area view the first strip took all 24 cards and every later section
       drew its heading and nothing under it. Each section now fills its own
       strip first - three cards, more than a phone shows - and only then does
       the rest of the budget top the sections up in turn. */
    /* A strip is filled with a screen's worth before it waits for a scroll.
       Three cards filled a phone and left two thirds of a 1,425px row empty,
       which read as three places in a section of six. The number comes from the
       width of the strip and the width of a card, so a phone still gets three
       and a desktop gets the six or seven it can show. */
    const stripWidth = list.clientWidth || window.innerWidth || 390;
    const cardWidth = stripWidth >= 900 ? Math.round(stripWidth * 0.22) : Math.round(stripWidth * 0.62);
    const FIRST_FILL = Math.max(3, Math.ceil(stripWidth / Math.max(120, cardWidth)) + 1);
    const addChunk = () => {
      let budget = 24;
      if (byAreaView) {
        for (const slot of slots) {
          while (budget > 0 && slot.at < slot.rows.length && slot.at < FIRST_FILL) {
            const r = slot.rows[slot.at];
            slot.cards.append(kind === 'hotel' ? hotelCard(entry, r) : placeCard(entry, r, r._i, { noLine: true }));
            slot.at++; budget--;
          }
        }
        let grew = true;
        while (budget > 0 && grew) {
          grew = false;
          for (const slot of slots) {
            if (budget <= 0) break;
            if (slot.at < slot.rows.length) {
              const r = slot.rows[slot.at];
              slot.cards.append(kind === 'hotel' ? hotelCard(entry, r) : placeCard(entry, r, r._i, { noLine: true }));
              slot.at++; budget--; grew = true;
            }
          }
        }
        if (state.stripSync) state.stripSync();
        attachRowArrows(list);
      try { chipsArrows(document.querySelector('.areapick')); } catch (e) { /* the row keeps scrolling by hand */ }
      guardRow(list);
        guardRow(list);
        /* A section that has not been filled has no height, so filling the
           sections above the sentinel never moves it out of view. The observer
           therefore fires once, spends its 24 cards and never comes back -
           which is why six sections drew and a hundred and twenty-nine stayed
           blank under their counts. Keep filling while the sentinel is still
           within the margin. */
        /* Finish the fill regardless of how fast the reader scrolls: a flick
           moved the sentinel out of range and left the rest of the page blank.
           Chunked through setTimeout so the page still paints between passes. */
        if (slots.some(sl => sl.at < sl.rows.length) && byAreaGuard < 600) {
          byAreaGuard++;
          setTimeout(addChunk, 0);
        }
        return;
      }
      while (si < slots.length && budget > 0) {
        const slot = slots[si];
        const end = Math.min(slot.at + budget, slot.rows.length);
        for (; slot.at < end; slot.at++) {
          const r = slot.rows[slot.at];
          slot.cards.append(kind === 'hotel' ? hotelCard(entry, r) : placeCard(entry, r, r._i, (area || state.areaPick || byAreaView) ? { noLine: true } : {}));
          budget--;
        }
        if (slot.at >= slot.rows.length) si++;
        else break;
      }
      if (state.stripSync) state.stripSync();
      attachRowArrows(list);
      if (si >= slots.length) {
        if (io) { io.disconnect(); io = null; }
        if (sentinel.parentNode) sentinel.remove();
      } else if (io && guard < 400) {
        /* An unfilled strip has no height, so filling the strips above the
           sentinel does not move it out of view - the observer never fires
           again and every strip below stays blank under a live count. Keep
           going while it is still in range. */
        const box = sentinel.getBoundingClientRect();
        if (box.top < (window.innerHeight || 800) + 1200) { guard++; setTimeout(addChunk, 0); }
      }
    };
    state.growList = addChunk;
    let guard = 0;
    /* One pass over the strips whose cards have just been appended. */
    state.stripSync = () => { for (const slot of slots) if (slot.nav) slot.nav.sync(); };
    diagStep('city:cards');
    addChunk();
    diagStep('city:cards:' + document.querySelectorAll('.place, .hotelcard').length);
    if (si < slots.length && 'IntersectionObserver' in window) {
      io = new IntersectionObserver(es => { if (es[0].isIntersecting) addChunk(); }, { rootMargin: '1200px' });
      io.observe(sentinel);
    } else {
      while (si < slots.length) addChunk();
    }
  }

  /* The credit belongs at the foot of the page, not in the most valuable space
     on it. It fills in the same way the hero's line did. */
  const footCredit = h('p', { class: 'cover-credit', hidden: 'hidden' });
  view.append(footCredit);
  fillCredit(footCredit, entry, null);

  state.repaint = paint;
  diagStep('city:paint');
  paint();
  restoreScroll(screen);
  diagStep('city:restored');
  loadPhotos(entry.slug).then(() => { if (token === routeToken) { diagStep('city:photos'); paint(); diagStep('city:ready'); } });
}

function resetCategoriesFor(tab) {
  if (tab !== state.lastTab) {
    state.filters.cats = new Set();
    state.lastTab = tab;
  }
}



/* ---------- finding a city ----------
   The index carries each city's state or region and its country, so a query can
   answer with a whole group: "goa" offers Goa's towns, "japan" offers Japan's
   cities, and a plain city name still comes first. */


/* What people actually type, when it is not the name we hold. */
const CITY_ALIASES = {
  bang: 'bengaluru', blr: 'bengaluru', bengalooru: 'bengaluru',
  mum: 'mumbai', bombay: 'mumbai', del: 'delhi', ncr: 'delhi'
};

/* ---------- matching ----------
   People type on a phone, in a hurry, with one thumb. One wrong letter must
   not lose the city they mean, so a word of four letters gets one edit and a
   word of eight gets two, and every word of the query has to land somewhere
   in the name, in any order. */

let FOLD_RX;
try { FOLD_RX = new RegExp('[^\\p{L}\\p{N}\\s]+', 'gu'); }
catch (e) { FOLD_RX = /[^a-z0-9\s]+/g; }

/* Lowercase, no accents, no punctuation: one spelling to compare. */
function fold(s) {
  return String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .toLowerCase().replace(FOLD_RX, ' ').replace(/\s+/g, ' ').trim();
}

function foldWords(s) {
  const f = fold(s);
  return f ? f.split(' ') : [];
}

function editBudget(w) { return w.length >= 8 ? 2 : w.length >= 4 ? 1 : 0; }

/* Levenshtein with a ceiling and adjacent swaps counted as one, which is the
   mistake a thumb actually makes. Returns the distance, or -1 when it is over
   the ceiling. */
function editDist(a, b, max) {
  const la = a.length, lb = b.length;
  if (a === b) return 0;
  if (Math.abs(la - lb) > max) return -1;
  if (!max) return -1;
  let prev2 = null;
  let prev = new Array(lb + 1);
  let cur = new Array(lb + 1);
  for (let j = 0; j <= lb; j++) prev[j] = j;
  for (let i = 1; i <= la; i++) {
    cur[0] = i;
    let best = i;
    for (let j = 1; j <= lb; j++) {
      const cost = a.charCodeAt(i - 1) === b.charCodeAt(j - 1) ? 0 : 1;
      let v = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost);
      if (prev2 && i > 1 && j > 1 && a.charCodeAt(i - 1) === b.charCodeAt(j - 2) && a.charCodeAt(i - 2) === b.charCodeAt(j - 1)) {
        v = Math.min(v, prev2[j - 2] + 1);
      }
      cur[j] = v;
      if (v < best) best = v;
    }
    if (best > max) return -1;
    const t = prev2; prev2 = prev; prev = cur; cur = t || new Array(lb + 1);
  }
  return prev[lb] <= max ? prev[lb] : -1;
}

/* How far two words share a beginning. 'bangaluru' and 'bengaluru' start
   alike, which is what separates the city he means from the one next door. */
function sharedStart(a, b) {
  let i = 0;
  while (i < a.length && i < b.length && a.charAt(i) === b.charAt(i)) i++;
  return i;
}

function tokenScore(token, word) {
  if (!token || !word) return 0;
  if (token === word) return 100;
  if (token.startsWith(word)) return 85;
  const b = editBudget(word);
  if (!b || token.length < 3) return 0;
  const d = editDist(token, word, b);
  if (d < 0) return 0;
  return 70 - 5 * d + Math.min(6, sharedStart(token, word));
}

function wordsScore(tokens, words) {
  if (!tokens.length || !words.length) return 0;
  let total = 0;
  for (const w of words) {
    let best = 0;
    for (const t of tokens) {
      const s = tokenScore(t, w);
      if (s > best) best = s;
      if (best === 100) break;
    }
    if (!best) return 0;
    total += best;
  }
  return total / words.length;
}

function nameScore(name, q) {
  const words = typeof q === 'string' ? foldWords(q) : q;
  return wordsScore(foldWords(name), words);
}

/* A city answers to its own name, its state and its country, so 'italy' and
   'japan' find the places inside them. */
function entryScore(e, words) {
  if (!e._t) e._t = foldWords([e.city, e.state, e.country].filter(Boolean).join(' '));
  return wordsScore(e._t, words);
}

function cityScore(city, q) {
  return nameScore(city, q);
}

/* A neighbourhood is a short name, not a street address. The old index has
   shop addresses sitting in its area field, and offering one as a place you can
   open is worse than offering nothing. */
const AREA_WORDS = /\b(shop|shoppe|plot|floor|no\.?|nos\.?|rd|road|marg|street|st|lane|block|sector|opp\.?|near|above|below|building|bldg|complex|mall|tower|arcade|plaza)\b/i;
function plausibleArea(name) {
  const s = String(name || '').trim();
  if (!s) return false;
  if (s.length > 30) return false;
  if (/\d/.test(s)) return false;
  if (s.indexOf(',') >= 0) return false;
  if (AREA_WORDS.test(s)) return false;
  return true;
}

/* An area matches the way a city does: the query has to start a word. */
function areaScore(name, q) {
  return nameScore(name, q);
}

function groupScore(name, q) {
  const n = String(name || '').toLowerCase().trim();
  const s = String(q || '').toLowerCase().trim();
  if (!s || !n) return 0;
  if (n === s) return 100;
  if (n.startsWith(s)) return 70;
  /* "old" is not a way to find Moldova: a match has to start a word. */
  const at = n.indexOf(s);
  if (at > 0 && /[\s\-(,]/.test(n.charAt(at - 1))) return 40;
  return 0;
}

/* every state, region and country in the index, with the cities we hold */
function groupIndex() {
  if (state.groupCache) return state.groupCache;
  const byState = new Map();
  const byCountry = new Map();
  for (const e of state.entries) {
    const st = String(e.state || '').trim();
    if (st) {
      if (!byState.has(st)) byState.set(st, { name: st, country: e.country, cities: [] });
      byState.get(st).cities.push(e);
    }
    const co = String(e.country || '').trim();
    if (co) {
      if (!byCountry.has(co)) byCountry.set(co, { name: co, cities: [] });
      byCountry.get(co).cities.push(e);
    }
  }
  for (const g of byState.values()) g.cities.sort((a, b) => (b.rows || 0) - (a.rows || 0));
  for (const g of byCountry.values()) g.cities.sort((a, b) => (b.rows || 0) - (a.rows || 0));
  state.groupCache = { byState, byCountry };
  return state.groupCache;
}

/* ---------- near me now ---------- */

function citiesNear(lat, lon, limitKm) {
  if (!state.geo) return [];
  const out = [];
  for (const slug in state.geo) {
    const p = state.geo[slug];
    if (!p) continue;
    const dLat = (p[0] - lat) * 111.32;
    const dLon = (p[1] - lon) * 111.32 * Math.cos(lat * Math.PI / 180);
    const km = Math.sqrt(dLat * dLat + dLon * dLon);
    if (km <= limitKm) out.push({ slug, km });
  }
  out.sort((a, b) => a.km - b.km);
  return out;
}

/* City positions arrive in their own small file. A page that needs them waits
   for that file rather than telling the reader to come back later. */
let geoPromise = null;
function loadGeo() {
  if (!geoPromise) {
    geoPromise = fetch('data/geo.json?v=' + GEO_V)
      .then(r => (r.ok ? r.json() : null))
      .then(d => { if (d) state.geo = d; return state.geo; })
      .catch(() => state.geo);
  }
  return geoPromise;
}

function nearMe(btn) {
  if (!navigator.geolocation) { toast('This browser cannot share a location'); return; }
  if (!state.geo) {
    loadGeo().then(() => { if (state.geo) nearMe(btn); else toast('City positions are not available right now.'); });
    return;
  }
  const label = btn.lastChild;
  const original = label.nodeValue;
  btn.disabled = true;
  label.nodeValue = 'Finding you…';
  navigator.geolocation.getCurrentPosition(
    pos => {
      btn.disabled = false;
      label.nodeValue = original;
      go(`#/near/${pos.coords.latitude.toFixed(4)},${pos.coords.longitude.toFixed(4)}`);
    },
    () => { btn.disabled = false; label.nodeValue = original; toast('Location is off. Pick a city instead.'); },
    { timeout: 9000, maximumAge: 600000, enableHighAccuracy: false }
  );
}

async function renderNear(arg) {
  await loadGeo();
  const [lat, lon] = String(arg).split(',').map(Number);
  const token = ++routeToken;
  closeSheet(true);
  state.repaint = null;
  state.current = null;
  const view = $('#view');
  view.innerHTML = '';
  view.classList.remove('is-entering');
  void view.offsetWidth;
  view.classList.add('is-entering');

  const near = citiesNear(lat, lon, 120).filter(c => findEntry(c.slug)).slice(0, 8);
  if (!near.length) {
    view.append(h('div', { class: 'pad' },
      h('a', { class: 'backbtn', href: '#/' }, icon('back'), 'Cities'),
      h('div', { class: 'empty' },
        h('h2', null, 'No city in the guide near you'),
        h('p', null, 'The nearest cities in this guide are further than 120 km away. Search for one instead.'),
        h('p', null, h('a', { class: 'morelink', href: '#/' }, 'Back to the cities', icon('go'))))));
    restoreScroll(screen);
    return;
  }

  view.append(h('div', { class: 'pagehead' },
    h('a', { class: 'backbtn', href: '#/', style: 'margin-left:0' }, icon('back'), 'Cities'),
    h('h1', { style: 'margin-top:14px' }, 'Near you'),
    h('p', null, `${near.length === 1 ? 'One city' : near.length + ' cities'} within ${Math.ceil(near[near.length - 1].km)} km, nearest first.`)));

  for (const c of near) {
    const entry = findEntry(c.slug);
    if (!entry) continue;
    let rows;
    try { rows = await loadCity(entry.file); } catch (e) { continue; }
    if (token !== routeToken) return;
    rows = rows.filter(r => !r.hidden);
    if (!rows.length) continue;
    const sec = h('section', { class: 'area' });
    sec.append(h('div', { class: 'areahead' },
      h('span', { class: 'areaname' }, entry.city),
      h('span', { class: 'areacount' }, `${c.km < 1 ? 'here' : Math.round(c.km) + ' km'} · ${rows.length}`)));
    const list = h('div', { class: 'cards' });
    const shown = rows.slice().sort((a, b) => (b.rating || 0) - (a.rating || 0)).slice(0, 6);
    shown.forEach(r => list.append(placeCard(entry, r, r._i)));
    sec.append(list);
    sec.append(h('p', { class: 'addlink-row' },
      h('a', { class: 'addlink', href: `#/city/${entry.slug}` }, `All ${rows.length} in ${entry.city}`, icon('go'))));
    view.append(sec);
  }
  restoreScroll(screen);
}


/* ---------- price comparison ----------
   Only links we have verified are shown, and a number only where we actually
   read one. A source without a number is never a claim that it is dearer. */


/* Which trusted apps to show, by the hotel's country. A row renders only when we
   hold a link we opened and saw this hotel on, so a country without one gets no
   row rather than a dead link. */
const COMPARE_BY_COUNTRY = {
  India: ['booking', 'mmt', 'agoda', 'google'],
  europe: ['booking', 'agoda', 'expedia', 'hotels'],
  north_america: ['booking', 'expedia', 'hotels', 'kayak'],
  asia_pacific: ['booking', 'agoda', 'expedia', 'hotels', 'kayak', 'trip', 'google']
};
const EUROPE = new Set(['United Kingdom', 'Ireland', 'France', 'Germany', 'Italy', 'Spain', 'Portugal', 'Netherlands', 'Belgium', 'Austria', 'Switzerland', 'Greece', 'Turkey', 'Sweden', 'Norway', 'Denmark', 'Finland', 'Poland', 'Czechia', 'Czech Republic', 'Hungary', 'Croatia', 'Iceland']);
const NORTH_AMERICA = new Set(['United States', 'Canada', 'Mexico']);
const ASIA_PACIFIC = new Set(['Japan', 'Singapore', 'Thailand', 'Indonesia', 'Malaysia', 'Vietnam', 'Philippines', 'South Korea', 'Australia', 'New Zealand', 'Sri Lanka', 'Nepal', 'United Arab Emirates', 'Qatar', 'Saudi Arabia', 'Hong Kong', 'Taiwan']);
function compareAppsFor(country) {
  const c = (country || '').trim();
  if (c === 'India') return COMPARE_BY_COUNTRY.India;
  if (EUROPE.has(c)) return COMPARE_BY_COUNTRY.europe;
  if (NORTH_AMERICA.has(c)) return COMPARE_BY_COUNTRY.north_america;
  if (ASIA_PACIFIC.has(c)) return COMPARE_BY_COUNTRY.asia_pacific;
  return ['booking'];
}
const APP_LABEL = { booking: 'Booking.com', mmt: 'MakeMyTrip', agoda: 'Agoda', google: 'Google Hotels',
                    expedia: 'Expedia', hotels: 'Hotels.com', kayak: 'Kayak', trip: 'Trip.com' };

/* The data writes some of these keys with a suffix and some without, so both
   spellings mean the same site and either one is enough to show the row. */
const CMP_ALIAS = {
  booking: ['booking'], mmt: ['mmt'], agoda: ['agoda'], expedia: ['expedia'],
  hotels: ['hotels', 'hotels_com'], kayak: ['kayak'], trip: ['trip', 'trip_com'],
  google: ['google', 'google_hotels']
};
function cmpEntry(cmp, app) {
  for (const k of (CMP_ALIAS[app] || [app])) {
    if (cmp[k]) return { href: cmp[k], price: cmp[k + '_price'] || '', read: cmp[k + '_read'] || '' };
  }
  return null;
}

const MONTHS = { jan: 1, feb: 2, mar: 3, apr: 4, may: 5, jun: 6, jul: 7, aug: 8, sep: 9, oct: 10, nov: 11, dec: 12 };

function hotelStay(row) {
  const m = (row.price_note || '').match(/(\d{1,2})\s+([A-Za-z]{3,9})\s+(\d{4})/);
  if (!m) return null;
  const mo = MONTHS[m[2].slice(0, 3).toLowerCase()];
  if (!mo) return null;
  const d = new Date(Date.UTC(+m[3], mo - 1, +m[1]));
  if (isNaN(d)) return null;
  const iso = x => x.toISOString().slice(0, 10);
  return { in: iso(d), out: iso(new Date(d.getTime() + 86400000)) };
}

/* A link that opens a search is not the hotel's page, and a button that says
   "Agoda" over a search is a promise the link cannot keep. */
function linkKind(href, flag) {
  if (flag === 'search' || flag === true) return 'search';
  if (flag === 'page') return 'page';
  const u = String(href || '');
  /* A property page carries its dates in the query, so dates prove nothing.
     What proves a search is a search path or a search parameter. */
  if (/\/(hotel-search|hotels\/list|search|sr)\b/i.test(u)) return 'search';
  if (/[?&](ss|destination|keyword|q|query|searchText|searchtext)=/i.test(u)) return 'search';
  return 'page';
}

function compareRows(row, entry, stay) {
  const out = [];
  const cmp = row.compare || {};
  const order = compareAppsFor(row.country || entry.country);
  const booking = (row.link || '').trim();
  for (const app of order) {
    if (app === 'booking') {
      if (!booking) continue;
      const kind = linkKind(booking, cmp.booking_kind);
      out.push({
        app: APP_LABEL.booking,
        href: booking,
        kind,
        price: kind === 'page' && txt(row.price_note).trim() ? (row.price_note || '').replace(/\s*\(.*$/, '').trim() : '',
        note: kind === 'search' ? 'opens a search, not this hotel' : "Booking's price, for the stated night",
        anchor: true
      });
    } else if (app === 'google') {
      /* A link we read from the row wins; the generated one is only a stand-in
         for a hotel we hold no link for. Either way it renders once. */
      const g = cmpEntry(cmp, 'google');
      if (g) {
        const kind = linkKind(g.href, cmp.google_kind);
        out.push({
          app: APP_LABEL.google, href: g.href, kind,
          price: kind === 'page' ? g.price : '',
          note: kind === 'search' ? 'opens a search, not this hotel' : (g.price ? 'read ' + g.read : 'no price read yet \u00b7 opens the app')
        });
        continue;
      }
      if (!stay) continue;
      const nm = row.name || '';
      const q = encodeURIComponent(nm.toLowerCase().includes((entry.city || '').toLowerCase()) ? nm : `${nm} ${entry.city}`);
      out.push({
        app: APP_LABEL.google,
        href: `https://www.google.com/travel/search?q=${q}&checkin=${stay.in}&checkout=${stay.out}&adults=2&hl=en&gl=in`,
        price: '', kind: 'search', note: 'opens a search \u00b7 no price shown'
      });
    } else {
      const e = cmpEntry(cmp, app);
      if (!e) continue;
      const kind = linkKind(e.href, cmp[app + '_kind'] || cmp[app + '_search']);
      out.push({
        app: APP_LABEL[app] || app,
        href: e.href,
        kind,
        price: kind === 'page' ? e.price : '',
        note: kind === 'search' ? 'opens a search, not this hotel'
          : (e.price ? 'read ' + e.read : 'no price read yet \u00b7 opens the app')
      });
    }
  }
  return out;
}

function compareBlock(rows) {
  if (!rows.length) return null;
  const box = h('div', { class: 'compare' },
    h('p', { class: 'compare-head' }, 'Compare this room'),
    h('p', { class: 'compare-sub' }, 'Same hotel, same night, same two adults. Each opens the app and leaves Atlas.'));
  const list = h('div', { class: 'compare-list' });
  rows.forEach(r => {
    list.append(h('a', { class: 'compare-row', href: r.href, target: '_blank', rel: 'noopener noreferrer' },
      h('span', { class: 'cr-app' }, r.kind === 'search' ? r.app + ' search' : r.app),
      h('span', { class: 'cr-price', 'data-price': r.price || '' }, r.price ? priceText(r.price) : ''),
      h('span', { class: 'cr-note' }, r.note),
      h('span', { class: 'cr-go' }, icon('out'))));
  });
  box.append(list);
  return box;
}



/* No photo is not a hole in the page: the city's own cover sits behind the
   place's name, quietly, so the page still reads as finished. */
function noPhotoArt(row, entry, compact) {
  /* No photograph is no photograph. The city's cover belongs to the city page
     and standing it in here would pass it off as this place's picture, so the
     place gets its own name set quietly instead. */
  const cat = String(row.category || '').trim();
  return h('div', { class: 'nophoto' + (compact ? ' compact' : '') },
    h('div', { class: 'nophoto-copy' },
      cat ? h('span', { class: 'nophoto-kicker' }, cat) : null,
      h('h1', { class: 'nophoto-name' }, row.name || ''),
      h('span', { class: 'nophoto-area' }, [placeArea(row, entry) || entry.city].filter(Boolean).join(' \u00b7 '))));
}


/* ---------- photo viewer ----------
   A photo is a thing you tap. It opens full screen at the one you touched,
   swipes sideways through the rest, and closes with the button or Escape. */

/* A photograph from a free library asks to be credited, and the honest place is
   beside the photograph itself, not behind another tap. The credit comes from
   the photograph when the bundle carries one, otherwise from the row. No
   credit in the data means no line: nothing is invented. */
function viewerCredit(shot, row) {
  const who = String(
    (shot && (shot.credit || shot.image_credit)) ||
    (row && (row.image_credit || row.credit || row.photo_credit)) || ''
  ).trim();
  const lic = String((shot && shot.license) || (row && row.image_license) || '').trim();
  if (!who) {
    /* Rows photographed from a free library record the licence inside
       photo_source - "Wikimedia Commons (CC BY-SA 4.0)" - and no photographer.
       The licence is the part the reader is owed, so the line prints from what
       the row does say; a source that names no licence prints its name alone. */
    const free = /^Wikimedia Commons(?:\s*\(([^)]+)\))?$/i.exec(String((row && row.photo_source) || '').trim());
    if (!free) return '';
    return free[1] ? 'Photo: Wikimedia Commons \u00b7 ' + free[1].trim() : 'Photo: Wikimedia Commons';
  }
  const src = String((shot && shot.source) || (row && row.image_source) || '').trim().toLowerCase();
  /* The licence is the part a reader is owed, and the library is named beside
     it: a reader who lands on the page cold should not have to find the
     licences page to know where the picture came from and what it allows. */
  const source = String((row && row.photo_source) || '').trim();
  const commons = src === 'wikimedia-commons' || /^wikimedia-commons$/i.test(source) || /^Wikimedia Commons/i.test(source);
  /* A photograph from the venue's own site is a different rights position from
     a contributor's gallery picture, and the line says which it is. */
  const ownSite = /^venue[- ]?website$/i.test(source) || /venue'?s? own (site|website)/i.test(source);
  const where = commons ? ['Wikimedia Commons', lic].filter(Boolean).join(' \u00b7 ')
    : ownSite ? ["the venue's own site", lic].filter(Boolean).join(' \u00b7 ')
    : lic;
  return 'Photo: ' + [who, where].filter(Boolean).join(' \u00b7 ');
}

function openViewer(urls, start, credit) {
  if (!urls || !urls.length) return;
  const idx = Math.max(0, Math.min(urls.length - 1, start || 0));
  const root = h('div', { class: 'viewer', role: 'dialog', 'aria-modal': 'true', 'aria-label': 'Photo' });
  const track = h('div', { class: 'viewer-track' });
  urls.forEach((u, n) => {
    track.append(h('img', {
      class: 'viewer-img', src: u, alt: '', decoding: 'async',
      loading: Math.abs(n - idx) < 2 ? 'eager' : 'lazy'
    }));
  });
  const count = h('span', { class: 'viewer-count' }, `${idx + 1} / ${urls.length}`);
  const close = h('button', { class: 'viewer-close', type: 'button', 'aria-label': 'Close photo' }, icon('close'));

  /* Left and right controls, the same shape as the close button: a thumb on a
     phone has no other way to learn the gallery has more than one picture.
     Swipe and the arrow keys still work; these are the visible handles. */
  const go = dir => () => {
    const w = Math.max(1, track.clientWidth);
    track.scrollBy({ left: dir * w, behavior: 'smooth' });
  };
  const prevBtn = h('button', { class: 'viewer-nav prev', type: 'button', 'aria-label': 'Previous photo', onclick: go(-1) }, icon('back'));
  const nextBtn = h('button', { class: 'viewer-nav next', type: 'button', 'aria-label': 'Next photo', onclick: go(1) }, icon('go'));
  const syncNav = n => {
    const at = Math.min(urls.length - 1, Math.max(0, n == null ? Math.round(track.scrollLeft / Math.max(1, track.clientWidth)) : n));
    prevBtn.hidden = at <= 0;
    nextBtn.hidden = at >= urls.length - 1;
  };

  const shut = () => {
    document.removeEventListener('keydown', onKey);
    root.remove();
    document.body.style.overflow = '';
  };
  const onKey = e => {
    if (e.key === 'Escape') { e.preventDefault(); shut(); }
    if (e.key === 'ArrowRight') track.scrollBy({ left: track.clientWidth, behavior: 'smooth' });
    if (e.key === 'ArrowLeft') track.scrollBy({ left: -track.clientWidth, behavior: 'smooth' });
  };
  close.addEventListener('click', shut);
  root.addEventListener('click', e => { if (e.target === root || e.target === track) shut(); });
  track.addEventListener('scroll', () => {
    const n = Math.round(track.scrollLeft / Math.max(1, track.clientWidth));
    count.textContent = `${Math.min(urls.length, n + 1)} / ${urls.length}`;
    syncNav(n);
    if (creditEl && Array.isArray(credit)) creditEl.textContent = creditAt(n);
  }, { passive: true });

  /* credits may be one line for the whole row or one per image */
  const creditAt = n => (Array.isArray(credit) ? (credit[n] || '') : (credit || ''));
  const creditEl = creditAt(idx) ? h('p', { class: 'viewer-credit' }, creditAt(idx)) : null;
  if (creditEl) root.append(track, prevBtn, nextBtn, creditEl, h('div', { class: 'viewer-bar' }, count, close));
  else root.append(track, prevBtn, nextBtn, h('div', { class: 'viewer-bar' }, count, close));
  syncNav(idx);
  document.body.append(root);
  document.body.style.overflow = 'hidden';
  document.addEventListener('keydown', onKey);
  requestAnimationFrame(() => {
    track.scrollLeft = idx * track.clientWidth;
    close.focus({ preventScroll: true });
  });
}


/* Diet, only where the data says so. Empty means no badge at all. */
function vegBadge(row) {
  if (canonKind(row.kind) !== 'eat') return null;
  const c = vegClass(row);
  if (!c) return null;
  const said = String(row.veg_flag || row.veg || '').toLowerCase();
  if (c === 'veg') {
    return h('span', { class: 'veg-badge pure' }, h('span', { class: 'veg-mark' }),
      /pure/.test(said) ? 'Pure veg' : 'Vegetarian');
  }
  if (c === 'options') return h('span', { class: 'veg-badge avail' }, h('span', { class: 'veg-mark' }), 'Veg available');
  return null;
}

/* ---------- the menu ----------
   A menu is shown only where we hold one. Otherwise the place gets a single
   button to the app that carries its menu, and where we know of no such app,
   one plain line. Nothing is ever guessed. */

function menuFor(row) {
  const m = row.menu;
  if (m && m.url) return { app: m.app || 'their site', href: m.url, note: m.note || 'menu on their own site \u00b7 leaves the app' };
  const link = (row.link || '').trim();
  if (/zomato\.com/i.test(link)) return { app: 'Zomato', href: link, note: 'menu on Zomato \u00b7 leaves the app' };
  if (/swiggy\.com/i.test(link)) return { app: 'Swiggy', href: link, note: 'menu on Swiggy \u00b7 leaves the app' };
  return null;
}

/* A dish name that survived the District OCR is not always a dish name. The
   same check the repair agent uses, applied here so the page never prints it:
   a name that starts lowercase (it began mid-word), starts with a digit or a
   symbol, is under three characters, or carries a glyph run, is not a name.
   A bullet, a middot or a dish code in front of a name is list furniture and
   is taken off before the name is judged; a pipe inside a bilingual name is
   the separator between the two, not a glyph run. Footnote markers - *,
   dagger, double dagger - are menu text, not damage,
   so they are allowed inside a name and two in a row is not a glyph run.
   Letters from other scripts are names too: Chinese, Japanese, Korean, Arabic,
   Cyrillic and Devanagari are how the dish is written, not damage, so a name
   may start with one and a run of them is text. The glyph-run check stays for
   what is genuinely garbage - repeated symbols, box drawing, maths. A lone
   pictograph is decoration a menu puts after a dish, not damage, and a name
   that is nothing but symbols still fails the start check.
   Nothing is repaired here - the menu is either shown without those lines or,
   where too much of it is unreadable, not shown at all. */
function dishNameOk(name) {
  let n = String(name || '').trim().replace(/[\s~/\\\-–—.,;:·|]+$/, '');
  /* List furniture in front of a dish is not part of its name: a bullet, a
     middot, or the kitchen's own dish code. A code counts only when a
     separator follows it, or a space and then a letter - "1001 | 冰菜" and
     "1005 潮式卤蛤" are dishes, while "295s CREAM" is a price that leaked into
     the name and stays out. */
  n = n.replace(/^[•·]\s*/, '');
  const code = n.match(/^[0-9]{1,5}\s*[|·\-–—:.)]\s*/) || n.match(/^[0-9]{1,5}\s+(?=[\p{L}])/u);
  if (code) n = n.slice(code[0].length);
  if (n.length < 3) return false;
  if (!/^[\p{L}\p{N}]/u.test(n)) return false;
  if (/^[a-z]/.test(n)) return false;
  /* A leading number is usually a price that leaked into the name, so it is
     refused - but a percentage is part of the dish: "70% Dark Chocolate" is a
     dessert, not a price. His ruling, 29 Dec: a real dish dropped by the guard
     is the same harm as a fold, so the percent shape is let through. */
  if (/^[0-9]/.test(n) && !/^[0-9]{1,3}\s*%\s*\p{L}/u.test(n)) return false;
  if (/^[A-Za-z]\s+[A-Z0-9]/.test(n)) return false;
  if (/[§©®=<>\[\]{}^`_]/.test(n)) return false;
  if (/[^\p{L}\p{N}\s'&().,\-/*\u2020\u2021]{2,}/u.test(n)) return false;
  return true;
}

/* How much of this menu is unreadable decides what to do with it: a fifth or
   more of the names bad hides the whole menu, because a list that is one part
   garbage cannot be read with confidence; fewer than that drops just the bad
   lines. Under three clean dishes is not a menu either. */
function menuGate(raw) {
  const total = raw.length;
  if (!total) return { show: false, keep: [] };
  const keep = raw.filter(m => dishNameOk(m && m.item));
  const bad = total - keep.length;
  if (bad / total >= 0.2 || keep.length < 5) return { show: false, keep: [], bad, total };
  return { show: true, keep, bad, total };
}

/* How much of a menu was actually read off the page. The record lives on the
   row as menu_verified {covered, total}; absent means nothing is claimed. */
function menuCoverage(row) {
  const v = row && row.menu_verified;
  if (!v || typeof v !== 'object') return '';
  const covered = Number(v.covered), total = Number(v.total);
  if (!(covered >= 0) || !(total > 0)) return '';
  if (covered >= total) return '';
  return 'Dishes checked against the menu pages: ' + covered + ' of ' + total + '. The rest are listed as the menu was stored and have not been read yet.';
}

function menuBlock(row) {
  const rawAll = Array.isArray(row.menu) ? row.menu.filter(m => m && m.item) : [];
  const gate = menuGate(rawAll);
  if (rawAll.length && !gate.show) return null;
  const raw = gate.show ? gate.keep : rawAll;
  const link = (row.menu_link || '').trim();
  const src = String(row.menu_source || '').trim();
  const delivery = /swiggy|zomato|delivery|takeaway/i.test(src);
  /* Two different problems, and until 30 December one switch answered both.
     A fused rupee glyph turns a printed 395 into a stored 3,395, and the figure is
     indistinguishable from a real one on the page; a wrapped dish name splits into
     two rows, each half taking its own line's price. Either way the stored list is
     known to be wrong, and a list like that reads as a broken app, so it is
     suppressed - menu_prices_suspect, set only where the defect is present.
     A venue whose list has not been checked against its own deck is a different
     claim: the list is as stored and may be right. Hiding 5,307 dishes on 48 venues
     because nobody had checked them was a menu that could not be used, so that state
     now renders the list with a caution - menu_prices_unverified. */
  const pricesSuppressed = !!row.menu_prices_suspect;
  const pricesCaution = !pricesSuppressed && !!row.menu_prices_unverified;
  const box = h('div', { class: 'menu' },
    h('p', { class: 'menu-head' }, delivery ? 'Delivery menu' : 'Menu'),
    delivery ? h('p', { class: 'menu-sub' }, 'Prices as the delivery app lists them, not the price at the table.') : null,
    /* Neither state leaves the page as a note and nothing else: the dish count
       says what is missing, so the page reads as a venue with a menu being
       rebuilt rather than a venue with no menu at all. */
    pricesSuppressed ? h('p', { class: 'menu-sub' },
      (rawAll.length ? rawAll.length + (rawAll.length === 1 ? ' dish' : ' dishes') + ', being rebuilt from the printed page. ' : '')
      + 'Prices and names are withheld until the rebuild is checked against the venue\u2019s own menu.') : null,
    pricesCaution ? h('p', { class: 'menu-sub' }, 'Prices and names on this menu are as stored from the menu images and have not been checked against the venue\u2019s own menu. Treat them as a guide.') : null,
    /* A menu read in part is not a menu read. Seventeen dishes checked against a
       page that holds a hundred and fifty-two is a real check on a fraction, and
       a reader who is not told will take the whole list as verified. The line
       says how much was read, in the same voice as the price note. */
    pricesSuppressed ? null : (menuCoverage(row) ? h('p', { class: 'menu-sub' }, menuCoverage(row)) : null));

  /* Main, 29 Dec: a venue whose parse is known to be wrong shows the sentence and
     the footer, nothing else - wrapped lines split into two dishes, each half taking
     its own line's price, and a list like that reads as a broken app. The list comes
     back when the parse passes a wrap test; until then the sentence is the honest
     page, and the counts go with the list because a count is a claim about the list.
     A venue that is merely unchecked is not in that state: it renders its list. */
  if (raw.length && !pricesSuppressed) {
    const cur = row.menu_currency || 'INR';
    const priceCur = displayCurrency();
    /* A menu quoted in one currency, read by someone whose chip says another:
       the figure follows the chip and the line below the head says what it was
       converted from. */
    const dishPrice = n => {
      if (pricesSuppressed) return '';
      if (!(typeof n === 'number' && n > 0)) return '';
      return convertMoney(n, cur, priceCur) || money(n, cur);
    };
    const anyPrice = !pricesSuppressed && raw.some(m => typeof m.price === 'number' && m.price > 0);
    /* The menu's own sections, in the menu's own order. The section travels in
       the data as "sec"; reading only "section" flattened every menu into one
       run of dishes. A section of three items is three lines: nothing padded,
       nothing invented, nothing repeated. */
    const secName = m => String(m.section || m.sec || '').replace(/\s+/g, ' ').trim().replace(/[.:;,]+$/, '');
    const dishName = m => String(m.item || '').replace(/\s+/g, ' ').trim().replace(/\.$/, '');
    /* Delivery menus list the same dish twice with a plural or a full stop
       moved: "Waffles" and "Waffle", "OG" and "O.g". Same dish, one line. */
    const dishKey = m => {
      const w = dishName(m).toLowerCase().replace(/\./g, '').replace(/[^a-z0-9 ]/g, ' ').replace(/\s+/g, ' ').trim().split(' ');
      if (w.length > 1 && w[w.length - 1].endsWith('s') && w[w.length - 1].length > 3) w[w.length - 1] = w[w.length - 1].slice(0, -1);
      return w.join(' ');
    };
    const order = [];
    const bySection = new Map();
    for (const m of raw) {
      const sec = secName(m);
      if (!bySection.has(sec)) { bySection.set(sec, []); order.push(sec); }
      bySection.get(sec).push(m);
    }
    const list = h('div', { class: 'menulist' + (anyPrice ? '' : ' noprice') });
    const buildList = () => {
    list.innerHTML = '';
    for (const sec of order) {
      /* A dish printed twice in one section is one line. The same dish under
         two headings is the menu's own doing, so both stay. */
      const seen = new Set();
      const dishes = [];
      for (const m of bySection.get(sec)) {
        const md = state.filters.menuDiet || 'all';
        if (md !== 'all') {
          const dv = dishVeg(m);
          /* Unknown stays unknown: a dish nobody marked is its own state, not
             a quiet non-veg. */
          if (md === 'veg' && dv !== 'veg') continue;
          if (md === 'egg' && !(dv === 'veg' || dv === 'egg')) continue;
          if (md === 'non' && dv !== 'non') continue;
          if (md === 'unknown' && dv) continue;
        }
        /* Two rows with the same name in one section are two dishes at two
           prices, and folding them drops one from the reader's view. Only a
           line repeated with the same name AND the same price is one line. His
           ruling, 29 Dec: a genuine duplicate row is a data problem, fixed in
           the file, never papered over here. */
        const key = dishKey(m) + '|' + String(m.price == null ? '' : m.price);
        if (seen.has(key)) continue;
        seen.add(key);
        dishes.push(m);
      }
      if (!dishes.length) continue;
      if (sec) list.append(h('p', { class: 'menusec' }, sec));
      for (const m of dishes) {
        const note = (m.note || '').trim();
        const veg = dishVeg(m);
        list.append(h('div', { class: 'menuitem' },
          h('span', { class: 'menudish' },
            veg ? (() => {
              const src = String(m.veg_source || '').toLowerCase();
              const ours = src === 'inferred' || src === 'guessed';
              return h('span', {
                class: 'vegmark ' + veg + (ours ? ' inferred' : ''),
                'aria-label': (veg === 'veg' ? 'Vegetarian' : veg === 'egg' ? 'Contains egg' : 'Non-vegetarian')
                  + (ours ? ', our reading from the name or heading, not a printed mark' : '')
              });
            })() : null,
            dishName(m), note ? h('span', { class: 'menunote' }, ' ' + note) : null),
          h('span', { class: 'menudots' }),
          h('span', { class: 'menuprice' }, anyPrice ? dishPrice(m.price) : '')));
      }
    }
    if (!list.children.length && (state.filters.menuDiet || 'all') !== 'all') {
      list.append(h('p', { class: 'menu-sub' }, 'No dishes with that mark are listed here. Choose All to see the rest.'));
    }
    };
    /* The filter sits with the menu it filters, above the first section. It
       hides dishes, never the place: a restaurant with no veg dish left still
       stands, it simply has nothing to show here. */
    {
      /* His marks, on the dishes of this one menu. Veg, veg with egg, non-veg
         and the dishes nobody has marked, each with its own count so the row
         says what is there before he taps it. */
      /* Main, 29 Dec: count the file, not the render. A count taken from what
         rendered changes when a filter changes and reads as a claim about the
         menu that the menu never made - it is how "All 74" appeared above 84
         rows. rawAll is the file's dish list; the list itself still renders the
         gate's keep. */
      const counts = { all: 0, veg: 0, egg: 0, non: 0, unknown: 0 };
      for (const m of rawAll) {
        const v = dishVeg(m);
        counts.all++;
        if (v === 'veg') { counts.veg++; counts.egg++; }
        else if (v === 'egg') counts.egg++;
        else if (v === 'non') counts.non++;
        else counts.unknown++;
      }
      const opts = [['all', 'All'], ['veg', 'Veg'], ['egg', 'Veg + egg'], ['non', 'Non-veg'], ['unknown', 'Unknown']];
      const row = h('div', { class: 'menudiet' });
      const btns = new Map();
      for (const [mode, label] of opts) {
        if (mode !== 'all' && !counts[mode]) continue;
        const b = h('button', {
          class: 'chipbtn menudietbtn', type: 'button',
          'aria-pressed': String((state.filters.menuDiet || 'all') === mode),
          onclick: () => {
            state.filters.menuDiet = mode;
            writeMenuDiet(mode);
            for (const [mm, bb] of btns) bb.setAttribute('aria-pressed', String(mm === mode));
            buildList();
          }
        }, label, h('span', { class: 'menudietn' }, ' ' + counts[mode]));
        btns.set(mode, b);
        row.append(b);
      }
      box.append(row);
      /* One line, where the marks are, saying where they come from. Every veg
         mark in the atlas is read from the dish name rather than off a printed
         icon, and a claim like that should say so once, above the dishes,
         rather than dress every dot up as uncertain. */
      /* A section mark is the menu's own heading applied to a block of dishes:
         still the restaurant speaking, but one step removed from a square beside
         the dish, so it says which it is once, here. */
      /* Where nothing in this menu carries a mark the restaurant printed, the
         chips read Unknown and nothing else: that says what is missing without
         saying why. One line here answers it, in the place the marks are, and
         it is driven by the dishes themselves so no city needs a flag. */
      if (!raw.some(m => {
        const src = String((m && m.veg_source) || '').toLowerCase();
        return src === 'printed' || src === 'section';
      })) {
        box.append(h('p', { class: 'menu-sub' }, 'No menu here carries a printed veg mark yet.'));
      }
      if (raw.some(m => String((m && m.veg_source) || '').toLowerCase() === 'section')) {
        box.append(h('p', { class: 'menu-sub' }, "Veg marks here follow the menu's own section headings."));
      }
      /* The lighter marks are our reading, and the line says so once, above the
         dishes, rather than every dot pretending to be a printed square. */
      if (raw.some(m => ['inferred', 'guessed'].includes(String((m && m.veg_source) || '').toLowerCase()))) {
        box.append(h('p', { class: 'menu-sub' }, 'The dotted marks are our reading of the dish name or the block heading, not a printed mark.'));
      }
    if (cur !== priceCur && anyPrice) {
      box.append(h('p', { class: 'menu-sub' }, `Prices converted from ${cur} at today's rate, approximate.`));
    }
    }
    buildList();
    box.append(list);
  }
  /* A flagged venue still needs a way to the real menu, so the link stays even
     though the list does not. */
  if (link) {
    box.append(h('a', { class: 'compare-row', href: link, target: '_blank', rel: 'noopener noreferrer' },
      h('span', { class: 'cr-app' }, 'See the full menu'),
      h('span', { class: 'cr-price' }, ''),
      h('span', { class: 'cr-note' }, 'leaves the app'),
      h('span', { class: 'cr-go' }, icon('out'))));
  }
  /* The footer: the coverage line in the same voice as the price sentence, then
     the read date. A flagged venue gets this and the sentence and nothing else. */
  if (pricesSuppressed && menuCoverage(row)) box.append(h('p', { class: 'menu-sub' }, menuCoverage(row)));
  if (row.menu_checked) box.append(h('p', { class: 'menuchecked' }, `Menu read ${niceDate(row.menu_checked)}`));
  /* With a list, or flagged, the block above is the whole menu. With neither,
     fall through to the single route to where the menu lives. */
  if (raw.length || pricesSuppressed) return box;

  /* no dishes: one clear way to the menu where it lives */
  const m = menuFor(row);
  if (m) {
    box.append(h('a', { class: 'compare-row', href: m.href, target: '_blank', rel: 'noopener noreferrer' },
      h('span', { class: 'cr-app' }, 'Menu on ' + m.app),
      h('span', { class: 'cr-price' }, ''),
      h('span', { class: 'cr-note' }, m.note),
      h('span', { class: 'cr-go' }, icon('out'))));
    return box;
  }
  return null;
}

/* ---------- one hotel ---------- */

/* A city's hotels can live in the city file rather than in the hotels layer -
   Aosta keeps all ten there, with no data/hotels/aosta.json at all. A card drawn
   from the city file carries that row's place in the file as its id, so the
   detail view has to look in both places the list draws from. Looking only in
   the layer found nothing, sent the reader back to the list, and a card that
   bounces you to where you started reads as a dead click. */
async function hotelRowsFor(slug, entry) {
  const out = [];
  const seen = new Set();
  const base = await loadCity(entry.file);
  for (let i = 0; i < base.length; i++) {
    const r = base[i];
    if (canonKind(r.kind) !== 'hotel') continue;
    r._i = i;
    const k = rowLinkKey(r);
    if (k) seen.add(k);
    out.push(r);
  }
  const layer = await loadHotels(slug, entry);
  for (let j = 0; j < layer.length; j++) {
    const r = layer[j];
    const k = rowLinkKey(r);
    if (k && seen.has(k)) continue;
    if (r._i == null) r._i = 'h' + j;
    out.push(r);
  }
  return out;
}

async function renderHotel(slug, idx) {
  const entry = findEntry(slug);
  if (!entry) { go('#/'); return; }
  const token = ++routeToken;
  closeSheet(true);
  state.repaint = null;
  state.current = { slug, hotel: idx };
  const view = $('#view');
  view.innerHTML = '';
  view.classList.remove('is-entering');
  void view.offsetWidth;
  view.classList.add('is-entering');

  view.append(h('div', { class: 'pad' },
    h('a', { class: 'backbtn', href: `#/city/${slug}/hotels` }, icon('back'), entry.city),
    h('div', { style: 'margin-top:20px' }, skeletonCards(3))));

  const hotels = await hotelRowsFor(slug, entry);
  if (token !== routeToken) return;
  const key = String(idx).replace(/^h/, '');
  const row = hotels.find((r, i) => String(r._i == null ? '' : r._i).replace(/^h/, '') === key || String(i) === key);
  if (!row) { go(`#/city/${slug}/hotels`); return; }

  /* photo strip: the property photo, then any extra rooms we hold */
  const shots = [];
  /* The curated frame belongs at the head of the strip, exactly as it does on a
     place card: a photo_file is a picture someone chose, and a hotel framed only
     that way would otherwise open with an empty gallery. */
  if ((row.photo_file || '').trim()) {
    const own = String(row.photo_file).trim().replace(/^\/+/, '');
    if (own) shots.push(photoURL(own));
  }
  if ((row.photo || '').trim()) shots.push(row.photo.trim());
  for (const p of (row.photos || [])) if (p && shots.indexOf(p) < 0) shots.push(p);
  const strip = h('div', { class: shots.length > 1 ? 'detail-strip multi' : 'detail-strip' });
  const urls = shots.slice(0, 6);
  if (shots.length) {
    urls.forEach((src, n) => {
      /* Every frame in the strip is given its source now, rather than left to
         the browser's lazy heuristics: inside a sideways scroller a lazy image
         can sit unpainted until the strip itself is scrolled, which reads as an
         empty frame. The hero leads at high priority, the rest at low, so the
         strip never holds up the page. */
      const img = h('img', {
        class: 'strip-img', src, alt: row.name, referrerpolicy: 'no-referrer',
        decoding: 'async', fetchpriority: n === 0 ? 'high' : 'low'
      });
      img.addEventListener('error', () => { if (img.parentNode) img.parentNode.remove(); });
      strip.append(h('button', {
        class: 'strip-frame', type: 'button',
        'aria-label': `Open photo ${n + 1} of ${urls.length}`,
        onclick: () => openViewer(urls, n)
      }, img));
    });
  } else {
    strip.append(noPhotoArt(row, entry, true));
  }

  /* A wide page has no thumb to swipe the strip with, so above the phone
     breakpoint it gets two handles of its own. They are built for however many
     frames this row actually has: one frame gets none, and the end of the strip
     is a disabled arrow rather than an arrow that does nothing. */
  const stripNav = (function (frames) {
    if (!frames || frames.length < 2) return [];
    const prev = h('button', { class: 'stripnav prev', type: 'button', 'aria-label': 'Previous photo' }, icon('back'));
    const next = h('button', { class: 'stripnav next', type: 'button', 'aria-label': 'Next photo' }, icon('go'));
    const frameList = () => Array.from(strip.querySelectorAll('.strip-frame'));
    const at = () => {
      const fs = frameList();
      if (!fs.length) return 0;
      const x = strip.scrollLeft + 8;
      let n = 0;
      for (let k = 0; k < fs.length; k++) if (fs[k].offsetLeft - strip.offsetLeft <= x) n = k;
      return n;
    };
    const step = dir => () => {
      const fs = frameList();
      const n = Math.max(0, Math.min(fs.length - 1, at() + dir));
      const f = fs[n];
      if (f) strip.scrollTo({ left: f.offsetLeft - strip.offsetLeft, behavior: 'smooth' });
    };
    const sync = () => {
      const fs = frameList();
      const n = at();
      prev.disabled = n <= 0;
      next.disabled = n >= fs.length - 1;
    };
    prev.addEventListener('click', step(-1));
    next.addEventListener('click', step(1));
    strip.addEventListener('scroll', sync, { passive: true });
    requestAnimationFrame(sync);
    return [prev, next];
  })(urls);

  const score = row.rating == null ? null : Number(row.rating);
  const scale = row.rating_scale || 10;
  const sub = row.scores || {};
  const bars = ['Cleanliness', 'Staff', 'Comfort']
    .filter(k => sub[k] != null)
    .map(k => h('div', { class: 'barrow' },
      h('span', { class: 'barlabel' }, k),
      h('span', { class: 'bartrack' }, h('span', { class: 'barfill', style: `width:${Math.max(4, Math.min(100, Number(sub[k]) / 10 * 100))}%` })),
      h('span', { class: 'barval' }, Number(sub[k]).toFixed(1))));

  const stay = hotelStay(row);
  const compare = compareBlock(compareRows(row, entry, stay));
  state.repaint = repaintPrices;

  /* The source writes the price as one long parenthetical. Lead with the number
     and keep the conditions as a quiet line under it. */
  const split = splitPriceNote(row.price_note);
  const priceHead = split.head;
  const priceSub = split.sub;
  /* and drop the price sentence from the blurb so it is not said twice */
  const blurb = onceList(txt(row.description).replace(/\s*From\s*[\u20b9$\u20ac\u00a3][^.]*\.?\s*$/i, '').trim());

  view.innerHTML = '';
  view.append(
    h('div', { class: 'detail' },
      h('div', { class: 'detail-hero' },
        strip,
        ...stripNav,
        h('a', { class: 'backbtn', href: `#/city/${slug}/hotels` }, icon('back'), entry.city)),
      h('div', { class: 'detail-body' },
        shots.length ? h('h1', null, row.name) : null,
        h('p', { class: 'detail-meta' }, (function () {
          const bits = [];
          for (const v of [row.category, shots.length ? (placeArea(row, entry) || entry.city) : '']) {
            if (!v) continue;
            if (bits.length) bits.push(h('span', { class: 'sep' }, '\u00b7'));
            bits.push(h('span', null, v));
          }
          return bits;
        })()),
        priceHead ? h('p', { class: 'hotel-headline', 'data-price': priceHead }, priceText(priceHead)) : null,
        priceSub ? h('p', { class: 'hotel-pricenote' }, priceSub) : null,
        score == null ? null : h('div', { class: 'detail-rating' },
          h('span', { class: 'big' }, score.toFixed(1)),
          icon('star', 'fill'),
          h('span', { class: 'of' }, '/' + scale),
          row.review_count != null
            ? h('span', { class: 'of' }, `${num(row.review_count)} reviews${sourceName(row.review_count_source) ? ' on ' + sourceName(row.review_count_source) : ''}`) : null),
        bars.length ? h('div', { class: 'barbox' }, ...bars) : null,
        blurb ? h('p', { class: 'desc' }, blurb) : null,
        row.address ? h('p', { class: 'hotel-addr' }, row.address) : null,
        compare,
        (function () {
          /* One way out, and it opens this hotel rather than a search that might
             land on its neighbour: the row's own link is the hotel's page on the
             site that supplied it. A row with no link says so instead of showing
             a button that goes nowhere. */
          const url = String((row.link || '').trim());
          const host = (function () {
            try { return new URL(url).hostname.replace(/^www\./, ''); } catch (e) { return ''; }
          })();
          if (!/^https?:/i.test(url)) {
            return h('p', { class: 'detail-note' }, 'This hotel is not linked yet.');
          }
          const booking = /booking\.com$/i.test(host);
          const label = booking ? 'Open this hotel on Booking.com' : 'Open this hotel\u2019s page';
          /* the host is a second line only when the label has not already named it */
          return h('a', {
            class: 'btn btn-primary hotel-open', href: url,
            target: '_blank', rel: 'noopener noreferrer'
          }, label, (!booking && host) ? h('span', { class: 'hotel-open-host' }, host) : null);
        })(),
        h('p', { class: 'detail-note' }, 'A guide, not a booking. Worth a call before you go.'))));
  restoreScroll(screen);
}

/* ---------- one place ---------- */

function mapsURL(entry, row) {
  /* Where we hold the venue's own place page, the Maps button goes straight to
     it: an exact page beats a search that can land on a neighbour. Rows without
     one keep the search, which is what every row used before. */
  const place = String((row && row.place_link) || '').trim();
  if (place) return place;
  const q = [row.name, row.area, entry.city, entry.country].filter(Boolean).join(', ');
  return 'https://www.google.com/maps/search/?api=1&query=' + encodeURIComponent(q);
}

async function sharePlace(entry, row, i) {
  const url = location.origin + location.pathname + `#/p/${entry.slug}/${i}`;
  const text = [row.name, placeArea(row, entry) || entry.city].filter(Boolean).join(' · ');
  if (navigator.share) {
    try { await navigator.share({ title: row.name, text, url }); return; }
    catch (e) { if (e && e.name === 'AbortError') return; }
  }
  try {
    await navigator.clipboard.writeText(url);
    toast('Link copied');
  } catch (e) {
    toast('Could not copy the link');
  }
}

async function renderPlace(slug, rawIdx) {
  state.growBrowse = null;
  diagStep('place:start');
  const entry = findEntry(slug);
  if (!entry) { go('#/'); return; }
  const token = ++routeToken;
  closeSheet(true);
  state.repaint = null;
  const view = $('#view');
  view.innerHTML = '';
  view.append(h('div', { class: 'pad' }, h('div', { style: 'margin-top:20px' }, skeletonCards(3))));

  let rows;
  try { rows = await loadCity(entry.file); }
  catch (e) {
    if (token !== routeToken) return;
    view.innerHTML = '';
    view.append(h('div', { class: 'pad' },
      h('a', { class: 'backbtn', href: `#/city/${entry.slug}` }, icon('back'), entry.city),
      h('div', { class: 'empty' },
        h('h2', null, 'Not available offline'),
        h('p', null, 'This place is in a city that has not been opened on this device yet. Open it once with a connection and it will stay.'))));
    return;
  }
  if (token !== routeToken) return;

  const all = allRows(entry);
  let row = null;
  let i = rawIdx;
  if (/^\d+$/.test(String(rawIdx))) { i = Number(rawIdx); row = all[i] || null; }
  else if (/^a\d+$/.test(String(rawIdx))) { i = String(rawIdx); row = addedFor(entry.slug)[Number(i.slice(1))] || null; }

  if (row && row.has_menu && !Array.isArray(row.menu)) {
    const got = await loadMenu(entry.slug, row);
    if (got) row.menu = got;
  }
  if (token !== routeToken) return;

  if (!row) {
    view.innerHTML = '';
    view.append(h('div', { class: 'pad' },
      h('a', { class: 'backbtn', href: `#/city/${entry.slug}` }, icon('back'), entry.city),
      h('div', { class: 'empty' },
        h('h2', null, 'That place has moved'),
        h('p', null, 'It is not in this build any more. Browse the city to find it again.'))));
    return;
  }

  pushRecent(entry, row, i);
  await loadPhotos(entry.slug);
  const shots = photoFor(entry.slug, i, row);

  const veg = vegState(row);
  const meta = [];
  if (catLabelFor(row)) meta.push(h('span', { class: 'cat' }, catLabelFor(row)));
  const hood = areaKey(row);
  if (hood) { meta.push(h('span', { class: 'sep' }, '·')); meta.push(h('span', null, hood)); }
  else { meta.push(h('span', { class: 'sep' }, '·')); meta.push(h('span', null, entry.city)); }
  if (veg === 'veg') meta.push(h('span', { class: 'vegdot' }, 'Veg'));

  const saveBtn = h('button', {
    class: 'act' + (isSaved(entry.slug, i) ? ' saved' : ''), type: 'button',
    onclick: () => {
      const on = toggleSave(snapshot(entry, row, i));
      saveBtn.className = 'act' + (on ? ' saved' : '');
      saveBtn.replaceChildren(icon('heart'), document.createTextNode(on ? 'Saved' : 'Save'));
      toast(on ? 'Saved' : 'Removed from saved');
    }
  }, icon('heart'), isSaved(entry.slug, i) ? 'Saved' : 'Save');

  const shareBtn = h('button', { class: 'act', type: 'button', onclick: () => sharePlace(entry, row, i) }, icon('share'), 'Share');
  const mapsBtn = h('a', { class: 'act', href: mapsURL(entry, row), target: '_blank', rel: 'noopener noreferrer' }, icon('pin'), 'Maps');
  const siteLabel = linkLabel(row.link);
  const siteBtn = (row.link || '').trim()
    ? h('a', { class: 'act', href: row.link.trim(), target: '_blank', rel: 'noopener noreferrer' }, icon('out'), siteLabel)
    : null;

  const actions = h('div', { class: 'actions' }, saveBtn, shareBtn, mapsBtn, siteBtn);

  const facts = h('dl', { class: 'facts' });
  const addFact = (label, value) => { if (value) facts.append(h('div', { class: 'fact' }, h('dt', null, label), h('dd', null, value))); };
  /* only what is not already said above the fold */
  const cuisines = Array.isArray(row.cuisines) ? row.cuisines.join(', ') : (row.cuisines || '');
  addFact('Cuisines', cuisines);
  addFact('Address', (row.address || '').trim());
  addFact('Phone', (row.phone || '').trim());
  addFact('Vegetarian', veg === 'veg' ? 'Stated vegetarian' : veg === 'options' ? 'Vegetarian options' : '');

  /* Photo strip first, the same shape as the hotel page: swipe when there is
     more than one, a single clean frame when there is one, and the drawn card
     only when we hold nothing real. */
  const dataShots = rowImages(row).map(u => ({ u, k: 'own' }));
  const stripShots = (dataShots.length ? dataShots : (shots || [])).slice(0, 5);
  const strip = h('div', { class: 'detail-strip' + (stripShots.length > 1 ? ' multi' : '') });
  if (stripShots.length) {
    const urls = stripShots.map(sh => heroURL(sh.u));
    stripShots.forEach((sh, n) => {
      const img = h('img', { class: 'strip-img', src: heroURL(sh.u), alt: row.name, referrerpolicy: 'no-referrer', decoding: 'async' });
      /* A curated frame that will not load is not a reason for the page to lose
         its photograph: try the next frame in the strip once, then drop the
         tile so the grid does not carry a hole. */
      let altTried = false;
      img.addEventListener('error', () => {
        const alt = urls[(n + 1) % urls.length];
        if (!altTried && urls.length > 1 && alt && alt !== img.src) { altTried = true; img.src = alt; return; }
        if (img.parentNode) img.parentNode.remove();
      });
      const frame = h('button', {
        class: 'strip-frame', type: 'button',
        'aria-label': `Open photo ${n + 1} of ${urls.length}`,
        onclick: () => openViewer(urls, n, stripShots.map(sh => viewerCredit(sh, row)))
      }, img);
      strip.append(frame);
    });
  } else {
    strip.append(noPhotoArt(row, entry, true));
  }

  const splitPrice = splitPriceNote(row.price_note);
  const priceHead = splitPrice.head;
  const priceSub = splitPrice.sub;
  const closed = row.closed === true;
  const tempClosed = isTempClosed(row);
  const hours = txt(row.hours).trim();
  const room = String(row.room || '').trim();
  const week = hoursWeek(row);
  const openNow = openState(row);
  const todayKey = DAY_KEYS[Math.max(0, DAY_KEYS.indexOf(hisClock().day))];
  const todayHours = week ? week[todayKey] : null;
  const isEat = canonKind(row.kind) === 'eat';
  state.repaint = repaintPrices;
  /* the hero already says the name and the area, so the line under it only
     carries what is new */
  const metaNoPhoto = [];
  if (catLabelFor(row)) metaNoPhoto.push(h('span', { class: 'cat' }, catLabelFor(row)));
  metaNoPhoto.push(h('span', { class: 'sep' }, '·'));
  metaNoPhoto.push(h('span', null, areaKey(row) || entry.city));
  if (veg === 'veg') metaNoPhoto.push(h('span', { class: 'vegdot' }, 'Veg'));

  view.innerHTML = '';
  view.append(
    h('div', { class: 'detail' },
      h('div', { class: 'detail-hero' },
        strip,
        h('a', { class: 'backbtn', href: `#/city/${entry.slug}/${kindTab(row.kind)}` }, icon('back'), entry.city)),
      h('div', { class: 'detail-body' },
        stripShots.length ? h('h1', null, row.name) : null,
        h('p', { class: 'detail-meta' }, stripShots.length ? meta : metaNoPhoto),
        vegBadge(row) ? h('div', { class: 'vegrow' }, vegBadge(row)) : null,
        priceHead ? h('p', { class: 'hotel-headline', 'data-price': priceHead }, priceText(priceHead)) : null,
        priceSub ? h('p', { class: 'hotel-pricenote' }, priceSub) : null,
        room ? h('p', { class: 'roomline' }, room) : null,
        closed ? h('p', { class: 'detail-hours' }, h('span', { class: 'hrs-k' }, 'Status'), h('span', null, 'This place has closed')) :
          tempClosed ? h('p', { class: 'detail-hours' }, h('span', { class: 'hrs-k' }, 'Status'),
            h('span', null, 'Temporarily closed'),
            txt(row.temp_closed_checked).trim()
              ? h('span', { class: 'hrs-src' }, ' seen ' + txt(row.temp_closed_checked).trim()) : null,
            txt(row.temp_closed_source).trim()
              ? h('a', { class: 'hrs-src', href: txt(row.temp_closed_source).trim(), target: '_blank', rel: 'noopener' }, ' on the venue page') : null) :
          /* A held row must not fall through to the legacy free-text hours. That string is the
             record the week was originally read from, and where it disagrees with what the page
             now says it is a claim we are no longer making: Trattoria Trippa rendered "Mon closed"
             seven days a week on an open restaurant that way. The string stays on the row for the
             re-read; it is simply not rendered while the row carries a hold. */
          (hours && !(row && row.hours_hold) ? h('p', { class: 'detail-hours' }, h('span', { class: 'hrs-k' }, 'Hours'), h('span', null, hours)) : null),
        /* A place that publishes no hours at all gets one line, not a table of
           seven identical words: seven rows of "Not printed" reads like a table
           that failed to load. The table is kept for the case it was built for,
           where some days are known and a few are not. */
        (!closed && !tempClosed && !week && (!hours || (row && row.hours_hold))) ? h('p', { class: 'detail-hours' },
          /* Two states, two sentences. "Hours not printed" is for a row where the page genuinely
             carries no week; a row carrying hours_hold is one we looked at and could not settle,
             and telling a reader it prints no hours when it prints hours we could not read is the
             app asserting something the data does not say. The reason (hours_note) is not rendered:
             it describes our reading, not the place. */
          h('span', null, (row && row.hours_hold) ? 'Hours not confirmed yet'
                                                  : 'Hours not printed for this place')) : null,
        (!closed && !tempClosed && week) ? h('details', { class: 'weekhours' },
          /* An all-day venue says it once: the dot carries the state and the
             line says "Open 24 hours". "Open now Open 24 hours" says open
             twice in six words, and a place open all day is never closed, so
             the badge word adds nothing. Every other row keeps its badge. */
          h('summary', null,
            h('span', { class: 'open-dot' + (openNow && openNow.open ? ' live' : '') }),
            isAllDay(todayHours) ? null
              : h('span', { class: 'wh-v' + (openNow && openNow.open ? ' is-open' : '') },
                  (openNow ? (openNow.open ? 'Open now' : 'Closed now') : 'Hours')),
            h('span', { class: 'wh-today' }, todayHours == null ? ''
              : (todayHours.length ? sortedWindows(todayHours).map(prettyWindow).join(', ') : 'closed today'))),
          h('div', { class: 'wh-list' }, DAY_KEYS.map(k => h('div', { class: 'wh-row' },
            h('span', { class: 'wh-d' }, DAY_NAME[k]),
            dayCell(row, week, k))))) : null,
        h('div', { class: 'detail-rating' },
          row.rating != null ? h('span', { class: 'big' }, Number(row.rating).toFixed(1)) : null,
          icon('star', 'fill'),
          row.review_count != null
            ? h('span', { class: 'of' }, reviewSource(row)
                ? `${num(row.review_count)} ratings on ${reviewSource(row)}`
                : `${num(row.review_count)} ratings`)
            : (noCountTier(row)
                ? h('span', { class: 'of' }, `Rating from ${listingSource(row)} \u00b7 no review count yet`)
                : null),
          h('span', { class: 'band' }, ratingWord(row.rating))),
        actions,
        /* One photograph, one credit, one line, printed whenever the row carries
           a credit however many photographs it shows: an attribution that only
           appears on single-photo rows is a licence breach waiting to happen.
           A credit that belongs to one image still prints only when there is
           one image for it to belong to. */
        (viewerCredit(null, row) || (stripShots.length === 1 ? viewerCredit(stripShots[0], row) : ''))
          ? h('a', { class: 'credit', href: '#/licences', style: 'display:block' },
              viewerCredit(null, row) || viewerCredit(stripShots[0], row))
          : null,
        usefulDesc(row) ? h('p', { class: 'desc', 'data-price': usefulDesc(row) }, priceText(usefulDesc(row))) : null,
        facts,
        isEat ? menuBlock(row) : null,
        h('p', { class: 'detail-note' }, 'A guide, not a booking. Worth a call before you go.'))));
}

/* Where a score came from is the guest's business only when it is somebody
   else's number: the guide's own source never appears. */
/* A field that holds an identifier is not a source name. Fifteen Paris hotel
   rows carried "booking-search-card" where the rest of the corpus carries
   "Booking.com", and the card printed the identifier as if it were a site. */
function sourceName(v) {
  const s = String(v || '').trim();
  if (!s) return '';
  if (/[_-]/.test(s) || /^[a-z0-9 ]+$/.test(s)) return '';
  return s;
}

function reviewSource(row) {
  const s = proper(row.rating_source);
  if (!s) return '';
  if (!sourceName(s)) return '';
  return /^(district|zomato|swiggy)$/i.test(s) ? '' : s;
}

/* A listing site can sell a place a rating without a buyer record: District and
   the delivery apps print a number and no review count. Such a row has not
   failed the floor, it is a row we cannot measure yet, and the tab names it
   instead of counting it among the ones under the line. His ruling, 29 Dec:
   "a row whose rating comes from District, Zomato or Swiggy with no review
   count sorts below rows that clear the floor, keeps its rating visible, and
   carries its own line rather than being counted as a failure." */
function listingSource(row) {
  const s = proper(row && (row.source || row.rating_source || ''));
  if (!s) return '';
  return /^(district|zomato|swiggy)$/i.test(s) ? s : '';
}
function noCountTier(row) {
  if (!row || row.rating == null || row.review_count != null) return false;
  return !!listingSource(row);
}

/* BY and BY-SA images must name the photographer; public domain ones need nothing. */
function photoCredit(shots) {
  const seen = new Set();
  const bits = [];
  for (const s of shots) {
    const who = (s.credit || '').trim();
    const lic = (s.license || '').trim();
    const key = who + '|' + lic;
    if (seen.has(key)) continue;
    seen.add(key);
    if (!who && !lic) continue;
    bits.push([who ? 'Photo ' + who : 'Photo', lic].filter(Boolean).join(' · '));
  }
  return bits.join('  ·  ');
}

function niceDate(s) {
  if (!s) return '';
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(s));
  if (!m) return String(s);
  const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
  return d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
}

/* The data carries a description on about one row in twenty, and many of those
   just restate the category and the area. Show the ones that say something. */
/* The source writes the price as one sentence with the conditions trailing it,
   sometimes in brackets and sometimes after a full stop. The number leads; the
   rest is a footnote. */
function splitPriceNote(note) {
  let head = String(note || '').trim();
  let sub = '';
  const m = head.match(/^(.*?)\s*\(([^)]*)\)\s*(.*)$/);
  if (m) {
    head = m[1];
    sub = [m[2], m[3]]
      .filter(Boolean)
      .map(x => String(x).replace(/^[.,;\s]+/, '').trim())
      .filter(Boolean)
      .join(' \u00b7 ');
  }
  const dot = head.search(/\.\s/);
  if (dot > 0) {
    sub = [head.slice(dot + 1).trim(), sub].filter(Boolean).join(' \u00b7 ');
    head = head.slice(0, dot).trim();
  }
  return {
    head: head.replace(/[.,;]\s*$/, '').trim(),
    sub: sub.replace(/\s+/g, ' ').replace(/^[.,;\s]+/, '').trim()
  };
}

function usefulDesc(row) {
  const d = txt(row.description).trim();
  if (!d) return '';
  /* Drop anything that only restates the heading, the area or the price. What
     is left has to carry at least a few words we do not already show. */
  const stripped = d
    .replace(/(?:from\s*)?[\u20b9$\u20ac\u00a3]\s?[\d,]+(?:\.\d+)?/g, ' ')
    .replace(/\b(?:for two|for one|a night|per night|approx|from)\b/gi, ' ')
    .replace(/[^A-Za-z ]+/g, ' ');
  const known = new Set(
    `${row.name || ''} ${row.category || ''} ${row.area || ''} ${row.city || ''} cafe restaurant bar hotel`
      .toLowerCase().split(/\s+/).filter(Boolean)
  );
  const fresh = stripped.split(/\s+/)
    .map(w => w.toLowerCase())
    .filter(w => w.length > 2 && !known.has(w));
  return fresh.length >= 3 ? d : '';
}

function ratingWord(r) {
  if (r == null) return '';
  if (r >= 4.8) return 'Exceptional';
  if (r >= 4.5) return 'Excellent';
  if (r >= 4.2) return 'Very good';
  return 'Good';
}

/* ---------- saved ---------- */

function renderSaved() {
  state.growBrowse = null;
  closeSheet(true);
  state.repaint = null;
  state.current = null;
  const view = $('#view');
  view.innerHTML = '';
  view.classList.remove('is-entering');
  void view.offsetWidth;
  view.classList.add('is-entering');

  const items = Object.values(state.saved)
    .sort((a, b) => (b.at || 0) - (a.at || 0));
  view.append(h('div', { class: 'pagehead' },
    h('a', { class: 'backbtn', href: '#/', style: 'margin-left:0' }, icon('back'), 'Cities'),
    h('h1', { style: 'margin-top:14px' }, 'Saved'),
    h('p', null, items.length
      ? `${num(items.length)} place${items.length === 1 ? '' : 's'}, kept on this device.`
      : 'Nothing saved yet. Tap the heart on any place and it lands here.'),
    h('p', { class: 'addlink-row' },
      h('a', { class: 'addlink', href: '#/add' }, icon('plus'), 'Add a place'))));

  if (!items.length) {
    view.append(h('div', { class: 'empty' },
      h('h2', null, 'Your list starts empty'),
      h('p', null, 'The heart sits on every place. Save the ones you want to remember, then come back to them here, even with no signal.'),
      h('p', null, h('a', { class: 'morelink', href: '#/' }, 'Find a city', icon('go')))));
    return;
  }

  const byCity = new Map();
  for (const it of items) {
    if (!byCity.has(it.slug)) byCity.set(it.slug, { city: it.city, country: it.country, items: [] });
    byCity.get(it.slug).items.push(it);
  }

  for (const [slug, group] of byCity) {
    const entry = findEntry(slug) || { slug, city: group.city, country: group.country };
    const sec = h('section', { class: 'area', style: 'margin-top:8px' });
    sec.append(h('div', { class: 'areahead' },
      h('span', { class: 'areaname' }, `${group.city}${group.country ? ' · ' + group.country : ''}`),
      h('span', { class: 'areacount' }, `${group.items.length}`)));
    const cards = h('div', { class: 'cards' });
    for (const it of group.items) {
      const row = { name: it.name, area: it.area, category: it.category, rating: it.rating, review_count: it.review_count, price_note: it.price_note, kind: it.kind };
      cards.append(placeCard(entry, row, it.idx, {}));
    }
    sec.append(cards);
    view.append(sec);
  }
  paintNav();
}

/* ---------- add ---------- */

function readCSV(text) {
  const rows = [];
  let row = [], field = '', quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"') {
        if (text[i + 1] === '"') { field += '"'; i++; } else quoted = false;
      } else field += c;
    } else if (c === '"') quoted = true;
    else if (c === ',') { row.push(field); field = ''; }
    else if (c === '\n') { row.push(field); rows.push(row); row = []; field = ''; }
    else if (c !== '\r') field += c;
  }
  if (field.length || row.length) { row.push(field); rows.push(row); }
  return rows.filter(r => r.some(c => c.trim() !== ''));
}

function checkRow(r) {
  const fails = [];
  if (!String(r.name || '').trim()) fails.push('name is empty');
  if (r.rating == null || Number.isNaN(Number(r.rating))) fails.push('rating is empty');
  else if (Number(r.rating) < 4) fails.push(`rating ${Number(r.rating).toFixed(1)} is under 4.0`);
  if (r.review_count == null || Number.isNaN(Number(r.review_count))) fails.push('review count is empty');
  else if (Number(r.review_count) < 100) fails.push(`review count ${num(Number(r.review_count))} is under 100`);
  return fails;
}

function renderAdd() {
  state.growBrowse = null;
  closeSheet(true);
  state.repaint = null;
  state.current = null;
  const view = $('#view');
  view.innerHTML = '';
  view.classList.remove('is-entering');
  void view.offsetWidth;
  view.classList.add('is-entering');

  const nameI = h('input', { id: 'f-name', type: 'text', placeholder: 'Place name' });
  const cityS = h('select', { id: 'f-city' }, ...state.entries.map(e => h('option', { value: e.slug }, `${e.city} · ${e.country}`)));
  const areaI = h('input', { id: 'f-area', type: 'text', placeholder: 'Area or neighbourhood' });
  const kindS = h('select', { id: 'f-kind' },
    h('option', { value: 'eat' }, 'Dining'),
    h('option', { value: 'sight' }, 'Sight'),
    h('option', { value: 'activity' }, 'Activity'));
  const catI = h('input', { id: 'f-cat', type: 'text', placeholder: 'restaurant, cafe, park…' });
  const ratingI = h('input', { id: 'f-rating', type: 'number', step: '0.1', min: '0', max: '5', placeholder: '4.4', inputmode: 'decimal' });
  const reviewsI = h('input', { id: 'f-reviews', type: 'number', step: '1', min: '0', placeholder: '1200', inputmode: 'numeric' });
  const priceI = h('input', { id: 'f-price', type: 'text', placeholder: '₹900 for two' });
  const hoursI = h('input', { id: 'f-hours', type: 'text', placeholder: '12pm–11pm' });
  const linkI = h('input', { id: 'f-link', type: 'url', placeholder: 'https://…' });
  const msg = h('p', { class: 'msg' });

  const form = h('form', { class: 'form', onsubmit: e => { e.preventDefault(); save(); } },
    h('div', { class: 'field' }, h('label', { for: 'f-name' }, 'Name'), nameI),
    h('div', { class: 'row2' },
      h('div', { class: 'field' }, h('label', { for: 'f-city' }, 'City'), cityS),
      h('div', { class: 'field' }, h('label', { for: 'f-kind' }, 'Kind'), kindS)),
    h('div', { class: 'field' }, h('label', { for: 'f-area' }, 'Area'), areaI),
    h('div', { class: 'field' }, h('label', { for: 'f-cat' }, 'Category'), catI),
    h('div', { class: 'row2' },
      h('div', { class: 'field' }, h('label', { for: 'f-rating' }, 'Rating'), ratingI),
      h('div', { class: 'field' }, h('label', { for: 'f-reviews' }, 'Reviews'), reviewsI)),
    h('div', { class: 'field' }, h('label', { for: 'f-price' }, 'Price'), priceI),
    h('div', { class: 'field' }, h('label', { for: 'f-hours' }, 'Hours'), hoursI),
    h('div', { class: 'field' }, h('label', { for: 'f-link' }, 'Link'), linkI),
    h('button', { class: 'btn btn-primary', type: 'submit' }, 'Add place'),
    msg
  );

  function save() {
    const entry = findEntry(cityS.value);
    const row = {
      name: nameI.value.trim(),
      city: entry.city,
      country: entry.country,
      area: areaI.value.trim(),
      kind: kindS.value,
      category: catI.value.trim().toLowerCase(),
      rating: ratingI.value === '' ? null : Number(ratingI.value),
      review_count: reviewsI.value === '' ? null : Math.round(Number(reviewsI.value)),
      veg: '', veg_flag: '', veg_level: '',
      price_note: priceI.value.trim(),
      hours: hoursI.value.trim(),
      link: linkI.value.trim(),
      source: 'Added by me',
      last_checked: new Date().toISOString().slice(0, 10),
      _added: true
    };
    const fails = checkRow(row);
    if (fails.length) {
      msg.className = 'msg bad';
      msg.textContent = `Not added: ${fails.join('; ')}.`;
      return;
    }
    if (!state.added[entry.slug]) state.added[entry.slug] = [];
    state.added[entry.slug].push(row);
    writeAdded();
    msg.className = 'msg good';
    msg.textContent = `${row.name} added to ${entry.city}. It stays in this browser.`;
    form.reset();
    paintAdded();
  }

  const csvMsg = h('p', { class: 'msg' });
  const file = h('input', { type: 'file', accept: '.csv,text/csv', class: 'fileinput' });
  file.addEventListener('change', async () => {
    const f = file.files && file.files[0];
    if (!f) return;
    const text = await f.text();
    const rows = readCSV(text);
    if (!rows.length) { csvMsg.className = 'msg bad'; csvMsg.textContent = 'That file is empty.'; return; }
    const head = rows[0].map(c => c.trim().toLowerCase());
    const need = ['name', 'city', 'rating', 'review_count'];
    const missing = need.filter(k => !head.includes(k));
    if (missing.length) {
      csvMsg.className = 'msg bad';
      csvMsg.textContent = `Header is missing ${missing.join(', ')}. Use: name,city,area,kind,category,rating,review_count,price_note,hours,link`;
      return;
    }
    let added = 0;
    const problems = [];
    for (let i = 1; i < rows.length; i++) {
      const get = k => { const j = head.indexOf(k); return j < 0 ? '' : (rows[i][j] || '').trim(); };
      const cityName = get('city');
      const entry = state.entries.find(e => e.city.toLowerCase() === cityName.toLowerCase());
      if (!entry) { problems.push(`line ${i + 1}: city “${cityName}” is not in the list`); continue; }
      const kindRaw = get('kind').toLowerCase();
      const kind = kindRaw === 'sight' || kindRaw === 'sights' ? 'sight' : kindRaw === 'activity' || kindRaw === 'activities' ? 'activity' : 'eat';
      const row = {
        name: get('name'), city: entry.city, country: entry.country, area: get('area'),
        kind, category: get('category').toLowerCase(),
        rating: get('rating') === '' ? null : Number(get('rating')),
        review_count: get('review_count') === '' ? null : Math.round(Number(get('review_count'))),
        veg: get('veg'), veg_flag: '', veg_level: '', price_note: get('price_note'), hours: get('hours'),
        link: get('link'), source: 'Added by me',
        last_checked: new Date().toISOString().slice(0, 10), _added: true
      };
      const fails = checkRow(row);
      if (fails.length) { problems.push(`line ${i + 1}: ${fails.join('; ')}`); continue; }
      if (!state.added[entry.slug]) state.added[entry.slug] = [];
      state.added[entry.slug].push(row);
      added++;
    }
    writeAdded();
    if (added) {
      csvMsg.className = 'msg good';
      csvMsg.textContent = `Added ${added}.${problems.length ? ' Skipped ' + problems.length + ': ' + problems.slice(0, 6).join('; ') + (problems.length > 6 ? '…' : '') : ''}`;
    } else {
      csvMsg.className = 'msg bad';
      csvMsg.textContent = `Nothing added. ${problems.slice(0, 6).join('; ')}`;
    }
    file.value = '';
    paintAdded();
  });

  const addedBox = h('div', { class: 'added-list' });
  function paintAdded() {
    addedBox.innerHTML = '';
    let total = 0;
    for (const slug in state.added) {
      for (const r of state.added[slug]) {
        total++;
        addedBox.append(h('div', { class: 'added-item' },
          h('span', null, `${r.name} · ${r.city}`),
          h('button', {
            type: 'button',
            onclick: () => {
              state.added[slug] = state.added[slug].filter(x => x !== r);
              if (!state.added[slug].length) delete state.added[slug];
              writeAdded(); paintAdded();
            }
          }, 'Remove')));
      }
    }
    if (!total) addedBox.append(h('p', { class: 'hint', style: 'padding:0' }, 'Nothing added from this browser yet.'));
  }

  view.append(
    h('div', { class: 'pagehead' },
      h('a', { class: 'backbtn', href: '#/', style: 'margin-left:0' }, icon('back'), 'Cities'),
      h('h1', { style: 'margin-top:14px' }, 'Add a place'),
      h('p', null, 'The bar is a 4.0 rating with at least 100 reviews. Anything under it stays out.')),
    form,
    h('div', { class: 'sectiontitle' }, h('h2', null, 'Import a CSV')),
    h('p', { class: 'hint' }, 'Columns: name, city, area, kind, category, rating, review_count, price_note, hours, link'),
    h('div', { class: 'pad', style: 'margin-top:10px' }, file, csvMsg),
    h('div', { class: 'sectiontitle' }, h('h2', null, 'Added from this browser')),
    addedBox,
    h('p', { class: 'hint', style: 'margin-top:14px' }, 'Saved in this browser only. Nothing is sent anywhere.')
  );
  paintAdded();
}

/* ---------- filter sheet ---------- */

let sheetOpen = false;

function closeSheet(immediate) {
  const root = $('#sheet-root');
  /* The body is unfrozen even when there is nothing to close: a frozen body is
     a page that paints and will not scroll, and that must not survive a route
     change because a sheet was already gone. */
  if (!root || !root.firstChild) {
    document.body.style.overflow = '';
    document.body.dataset.sheet = '0';
    sheetOpen = false;
    return;
  }
  const back = $('.sheet-backdrop', root);
  const sheet = $('.sheet', root);
  if (back) back.dataset.open = '0';
  if (sheet) sheet.dataset.open = '0';
  document.body.style.overflow = '';
  document.body.dataset.sheet = '0';
  sheetOpen = false;
  if (immediate) root.innerHTML = '';
  else setTimeout(() => { root.innerHTML = ''; }, 320);
}

function openSheet(entry, kind) {
  const root = $('#sheet-root');
  root.innerHTML = '';
  const all = allRows(entry);
  const tabRows = all.filter(r => canonKind(r.kind) === kind);
  const f = state.filters;
  const countNow = () => tabRows.filter(passes).length;

  const backdrop = h('div', { class: 'sheet-backdrop', onclick: () => closeSheet() });
  const sheet = h('div', { class: 'sheet', role: 'dialog', 'aria-modal': 'true', 'aria-label': 'Filters' });
  const body = h('div', { class: 'sheet-body' });
  const showBtn = h('button', { class: 'btn btn-primary', type: 'button', onclick: () => closeSheet() }, '');

  const refresh = () => {
    const n = countNow();
    showBtn.textContent = `Show ${num(n)} place${n === 1 ? '' : 's'}`;
    if (state.repaint) state.repaint();
  };
  const onChange = () => refresh();

  const group = (label, ...kids) => h('div', { class: 'fgroup' }, h('div', { class: 'flabel' }, label), ...kids);

  /* categories present in this tab */
  const catCounts = new Map();
  for (const r of tabRows) {
    const k = catLabelFor(r);
    /* A row with no category gets no chip. An "Uncategorised" box would be a
       label the data never gave us, and it confuses more than it filters. */
    if (!k) continue;
    catCounts.set(k, (catCounts.get(k) || 0) + 1);
  }
  const cats = [...catCounts].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  const catBox = h('div', { class: 'checklist' });
  for (const [key, n] of cats) {
    const id = 'cat-' + (key || 'none').toLowerCase().replace(/[^a-z0-9]+/g, '-');
    const input = h('input', { type: 'checkbox', id, checked: f.cats.has(key) });
    input.addEventListener('change', () => {
      if (input.checked) f.cats.add(key); else f.cats.delete(key);
      onChange();
    });
    catBox.append(h('label', { class: 'check', for: id }, input, `${key} (${n})`));
  }
  if (cats.length >= 2) body.append(group('Category', catBox));

  /* minimum rating */
  const rated = tabRows.map(r => (r.rating == null ? 0 : Number(r.rating))).filter(v => v > 0);
  const minR = rated.length ? Math.min(...rated) : 5;
  if (rated.length && minR < 4.9) {
    const ratingVal = h('span', { class: 'rangeval' }, Number(f.minRating).toFixed(1));
    const range = h('input', {
      type: 'range', min: '4', max: '5', step: '0.1', value: String(f.minRating),
      'aria-label': 'Minimum rating'
    });
    range.addEventListener('input', () => {
      f.minRating = parseFloat(range.value);
      ratingVal.textContent = f.minRating.toFixed(1);
      onChange();
    });
    body.append(group('Minimum rating', h('div', { class: 'range-row' }, range, ratingVal)));
  } else if (f.minRating > 4) {
    f.minRating = 4;
  }

  /* minimum reviews */
  const reviewSeg = h('div', { class: 'segmented' });
  const rc = tabRows.map(r => r.review_count || 0);
  const reviewOpts = [0].concat([100, 500, 1000, 5000].filter(n => rc.some(v => v >= n) && rc.some(v => v < n)));
  for (const n of reviewOpts) {
    const btn = h('button', {
      class: 'seg', type: 'button', 'aria-pressed': String(f.minReviews === n),
      onclick: () => {
        f.minReviews = n;
        for (const b of reviewSeg.children) b.setAttribute('aria-pressed', String(b === btn));
        onChange();
      }
    }, n === 0 ? 'Any' : `${num(n)}+`);
    reviewSeg.append(btn);
  }
  body.append(group('Minimum reviews', reviewSeg));

  /* price band */
  const present = BAND_ORDER.filter(b => tabRows.some(r => priceBand(r) === b));
  if (present.length > 1) {
    const priceSeg = h('div', { class: 'segmented' });
    const anyBtn = h('button', {
      class: 'seg', type: 'button', 'aria-pressed': String(f.priceBand === 'any'),
      onclick: () => { f.priceBand = 'any'; syncPrice(); onChange(); }
    }, 'Any');
    priceSeg.append(anyBtn);
    const bandBtns = new Map();
    for (const b of present) {
      const btn = h('button', {
        class: 'seg', type: 'button', 'aria-pressed': String(f.priceBand === b),
        onclick: () => { f.priceBand = b; syncPrice(); onChange(); }
      }, BAND_LABEL[b]);
      bandBtns.set(b, btn);
      priceSeg.append(btn);
    }
    function syncPrice() {
      anyBtn.setAttribute('aria-pressed', String(f.priceBand === 'any'));
      for (const [b, btn] of bandBtns) btn.setAttribute('aria-pressed', String(f.priceBand === b));
    }
    body.append(group('Price', priceSeg));
  }

  /* Vegetarian: only when the data can actually divide the list. "Not
     verified" is never offered as a choice, because it is not a kind of food.
     A row with no veg evidence simply is not filtered by this facet. */
  /* The same three choices as the bar, from the same rule, so the sheet and
     the bar can never disagree about what "veg" means. */
  /* Dishes, not restaurants: this one changes what a menu shows, so it is its
     own group with its own wording. It never removes a place from the list. */
  if (tabRows.some(r => canonKind(r.kind) === 'eat')) {
    const dishSeg = h('div', { class: 'segmented' });
    const dishOpts = [['all', 'Any dish'], ['veg', 'Veg'], ['egg', 'Veg + egg'], ['non', 'Non-veg'], ['unknown', 'Unknown']];
    const dishBtns = new Map();
    for (const [mode, label] of dishOpts) {
      const btn = h('button', {
        class: 'seg', type: 'button', 'aria-pressed': String((f.menuDiet || 'all') === mode),
        onclick: () => {
          f.menuDiet = mode;
          writeMenuDiet(mode);
          for (const [m, b] of dishBtns) b.setAttribute('aria-pressed', String(m === mode));
          onChange();
        }
      }, label);
      dishBtns.set(mode, btn);
      dishSeg.append(btn);
    }
    body.append(group('In menus', dishSeg));
    body.append(h('p', { class: 'fnote' }, 'Filters the dishes inside one place\'s menu. No place leaves the list.'));
  } else if (f.diet !== 'all') {
    /* the control cannot be offered here, so it cannot be left filtering */
    f.diet = 'all';
  }

  sheet.append(
    h('div', { class: 'sheet-grab' }),
    h('div', { class: 'sheet-head' },
      h('span', { class: 'sheet-title' }, 'Filters'),
      h('button', { class: 'sheet-close', type: 'button', onclick: () => closeSheet(), 'aria-label': 'Close filters' }, 'Close')),
    body,
    h('div', { class: 'sheet-foot' },
      h('button', {
        class: 'btn', type: 'button', onclick: () => {
          resetFilters();
          if (state.repaint) state.repaint();
          closeSheet(true);
        }
      }, 'Reset'),
      showBtn)
  );

  root.append(backdrop, sheet);
  document.body.style.overflow = 'hidden';
  document.body.dataset.sheet = '1';
  sheetOpen = true;
  requestAnimationFrame(() => {
    backdrop.dataset.open = '1';
    sheet.dataset.open = '1';
  });
  refresh();
  sheet.addEventListener('keydown', e => { if (e.key === 'Escape') closeSheet(); });
  setTimeout(() => showBtn.focus(), 80);
}

/* ---------- errors and boot ---------- */

function renderError(text) {
  const view = $('#view');
  view.innerHTML = '';
  view.append(h('div', { class: 'pad' },
    h('div', { class: 'empty' },
      h('h2', null, 'Atlas'),
      h('p', null, text))));
}

let scrollTick = false;
function onScroll() {
  const bar = $('#topbar');
  if (bar) bar.dataset.scrolled = window.scrollY > 4 ? '1' : '0';
  const top = document.querySelector('.totop');
  if (top) top.dataset.show = window.scrollY > 700 ? '1' : '0';
  if (scrollTick) return;
  scrollTick = true;
  requestAnimationFrame(() => { scrollTick = false; rememberScroll(); });
}

/* The data stamp cannot be baked at build time: a push that lands after the
   build would keep the old stamp and be cached exactly as before. The city
   index is fetched fresh on every open (no-store, and the worker asks the
   network first for it), and the cut it carries becomes the stamp for every
   other data URL in that session. One small request buys a stamp that is
   always the truth. */
function cutStamp(idx) {
  const gen = String((idx && idx.generated) || '').replace(/[^0-9]/g, '');
  const rows = idx && idx.rows ? idx.rows : 0;
  return gen ? gen + (rows ? '-' + rows : '') : '';
}

async function boot() {
  if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
  try {
    /* Asked for fresh, but allowed to answer from the copy on the phone when it
       has not changed: no-cache revalidates, so a push is never missed and an
       unchanged 328 KB is not downloaded again on every open. */
    const res = await fetch(DATA_DIR + 'index.json', { cache: 'no-cache' });
    if (!res.ok) throw new Error('HTTP ' + res.status);
    const idx = await res.json();
    const stamp = cutStamp(idx);
    if (stamp) DATA_V = stamp;
    state.index = idx;
    /* A city with nothing in it is not a city the app can keep its promise on:
       it opens to an empty page. The index drops these, and the list drops them
       again here, so a stale or half-written index cannot put one on screen. */
    state.entries = (idx.index || [])
      .filter(e => (Number(e.rows) || 0) > 0)
      .map(e => Object.assign({}, e, { slug: String(e.file).replace(/\.json$/, '') }));
    state.countries = [...new Set(state.entries.map(e => e.country))];
    if (!state.entries.length) throw new Error('the index is empty');
    diagStep('index:' + state.entries.length);
  } catch (e) {
    renderError(`Could not load the city index (${e.message}). If you opened this file directly, serve the folder instead.`);
    return;
  }
  loadGeo();

  /* Not awaited, and it never repaints anything: the cards that are already on
     screen take their photographs in place as the list arrives. */
  loadCovers();

  loadBundledRates();
  refreshRates();
  paintCurrency();
  window.addEventListener('hashchange', route);
  /* Coming back from the back/forward cache, an installed app can be shown
     again with the scroll reset and no hashchange at all. */
  window.addEventListener('pageshow', e => {
    if (!e.persisted) return;
    restoring = true;
    const y = scrollMemo.get(screen) || 0;
    if (y) applyScroll(y, 40);
    else restoring = false;
  });
  window.addEventListener('scroll', onScroll, { passive: true });
  paintNav();
  /* Opening the app again should cost nothing: pick up where the reader left. */
  /* A guide opens at its cover. A link somebody opened or shared still opens
     what it points at; reopening the app does not. The session marker is what
     tells the two apart. */
  /* The URL is the page. Nothing here rewrites it: a reload of a city stays on
     that city, a shared link opens what it points at, and a bare open with no
     hash lands on home. The old last-page resume is gone, and this marker only
     exists to keep old builds from restoring one. */
  try {
    if (!sessionStorage.getItem(SESSION_KEY)) sessionStorage.setItem(SESSION_KEY, '1');
  } catch (e) { /* private mode: nothing to remember */ }
  try { localStorage.removeItem(LS_LAST); } catch (e) {}
  route();
  diagStep('routed');
  onScroll();
}

/* A phone that already holds an old shell must never need its owner to clear
   anything. Three things do the work between them: the worker asks for its own
   script past the HTTP cache and takes over as soon as it installs, the page
   reloads once when a new worker claims it, and if a stale copy still answers,
   the page compares the stamp it is running with the one the host serves and
   drops the old worker and its caches itself. */
const REL_KEY = 'gp.reload.v1';
const CTRL_KEY = 'gp.ctrl.v1';
const BUILD_STAMP = (($('#build') || {}).textContent || '').trim();

function servedStamp() {
  /* A query the precache has never seen, so the answer comes from the host and
     not from the shell saved on the phone. */
  return fetch('./index.html?stamp=' + Date.now(), { cache: 'no-store' })
    .then(r => (r.ok ? r.text() : ''))
    .then(t => { const m = /id="build">v([0-9]+)/.exec(t || ''); return m ? 'v' + m[1] : ''; })
    .catch(() => '');
}

function dropOldWorker() {
  const regs = navigator.serviceWorker && navigator.serviceWorker.getRegistrations
    ? navigator.serviceWorker.getRegistrations()
    : Promise.resolve([]);
  return regs
    .then(rs => Promise.all((rs || []).map(r => r.unregister().catch(() => null))))
    .then(() => (window.caches ? caches.keys() : []))
    .then(keys => Promise.all((keys || []).map(k => caches.delete(k).catch(() => null))));
}

/* Asks the worker holding this page which build it is. A worker from before
   this build has no way to answer, so silence is the answer: it is old. */
function workerVersion() {
  return new Promise(resolve => {
    const ctrl = navigator.serviceWorker && navigator.serviceWorker.controller;
    if (!ctrl) return resolve('');
    let settled = false;
    const done = v => {
      if (settled) return;
      settled = true;
      try { navigator.serviceWorker.removeEventListener('message', onMsg); } catch (e) {}
      resolve(v);
    };
    const onMsg = e => { if (e.data && e.data.version) done(String(e.data.version)); };
    navigator.serviceWorker.addEventListener('message', onMsg);
    try { ctrl.postMessage('version'); } catch (e) { done('none'); }
    setTimeout(() => done('none'), 1200);
  });
}

const stampDigits = v => String(v || '').replace(/[^0-9]/g, '');

function checkBuild() {
  if (!BUILD_STAMP) return;
  /* The worker in control carries the build in its own URL. If the worker
     holding this page is from another build it goes now, before anything else
     is asked of it: unregister, clear every cache, reload once. This needs no
     cooperation from the old worker, which is the point. */
  const digits = String(BUILD_STAMP).replace(/[^0-9]/g, '');
  const ctrl = navigator.serviceWorker && navigator.serviceWorker.controller;
  if (ctrl && digits && String(ctrl.scriptURL || '').indexOf('?v=' + digits) < 0) {
    let seen = '';
    try { seen = sessionStorage.getItem(CTRL_KEY) || ''; } catch (e) {}
    if (seen !== digits) {
      try { sessionStorage.setItem(CTRL_KEY, digits); } catch (e) {}
      dropOldWorker().then(() => location.reload()).catch(() => {});
      return;
    }
  }
  const stage = () => { try { return Number(sessionStorage.getItem(REL_KEY) || 0) || 0; } catch (e) { return 0; } };
  const bump = () => { try { sessionStorage.setItem(REL_KEY, String(stage() + 1)); } catch (e) {} };
  const clearIt = () => {
    if (stage() >= 2) return;
    bump();
    dropOldWorker().then(() => location.reload()).catch(() => {});
  };
  servedStamp().then(served => {
    if (served && stampDigits(served) && stampDigits(served) !== stampDigits(BUILD_STAMP)) {
      /* The host serves another build than the one running. One reload to pick
         it up; if that did not change what is served, clear the worker out. */
      if (stage() >= 2) return;
      if (stage() === 0) { bump(); location.reload(); return; }
      clearIt();
      return;
    }
    /* Same build served, but an old worker may still be holding this page on a
       shell it saved long ago. A worker from before this build cannot answer,
       and one that answers with another build is just as stale. Either goes. */
    workerVersion().then(v => {
      if (!v) return;                                  /* nothing in control */
      if (v !== 'none' && stampDigits(v) === stampDigits(BUILD_STAMP)) {
        try { sessionStorage.removeItem(REL_KEY); } catch (e) {}
        return;
      }
      clearIt();
    });
  });
}

if ('serviceWorker' in navigator && location.protocol.startsWith('http')) {
  /* A new worker taking over means a new build is ready. Reload once so the new
     shell shows on this open rather than the one after. The two guards keep it
     from firing on a first install, when the fresh worker claims the page. */
  const hadController = !!navigator.serviceWorker.controller;
  let reloading = false;
  navigator.serviceWorker.addEventListener('controllerchange', () => {
    if (reloading) return;
    if (!hadController && performance.now() < 8000) return;
    reloading = true;
    location.reload();
  });
  /* Registered at once, not on load, and past the HTTP cache for its own
     script: a phone coming back to the app should learn about a new build
     before it settles on the old one. */
  /* The worker's own URL carries the build number. A browser holding the old
     worker script in its HTTP cache is therefore asked for a URL it has never
     seen, which it has to fetch, and that is the only way to be sure a phone
     that is already running tonight's build picks up the next one. Same scope,
     so it replaces the old worker rather than sitting beside it. */
  const SW_URL = './sw.js?v=' + (String(BUILD_STAMP).replace(/[^0-9]/g, '') || '1');
  navigator.serviceWorker.register(SW_URL, { updateViaCache: 'none' })
    .then(reg => { if (reg && reg.update) reg.update().catch(() => {}); })
    .catch(() => {});
  checkBuild();
  window.addEventListener('load', checkBuild);
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') checkBuild();
  });
}

boot();
