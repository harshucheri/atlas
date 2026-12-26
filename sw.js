const VERSION = 'gp-v98';
const SHELL = [
  './',
  './index.html',
  './styles.css?v=98',
  './app.js?v=98',
  './manifest.webmanifest',
  './favicon.svg',
  './icon-192.png',
  './icon-512.png',
  './icon-512-maskable.png',
  './apple-touch-icon.png',
  './data/cities/index.json?d=20261226-1625-88800',
  './data/cities/geo.json?d=20261226-1625-88800',
  './data/covers/index.json?d=20261226-1625-88800',
  './hero.jpg?v=98',
  './hero-sm.jpg?v=98',
  './data/rates.json?d=20261226-1625-88800',
  './data/cities/suggest.json?d=20261226-1625-88800'
];

self.addEventListener('install', event => {
  /* Precache one file at a time and keep going if one is missing. A single 404
     used to fail the whole install, which left every installed copy on the old
     shell and was invisible from the outside. */
  event.waitUntil(
    caches.open(VERSION)
      .then(cache => Promise.all(SHELL.map(path =>
        cache.add(path).catch(() => null))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== VERSION).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', event => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;

  /* The two indexes that say what exists where - the city list and the hotels
     list - are asked for fresh first, because a data push can add a city or
     move a hotel and a stale answer makes a tab disappear until the next
     visit. Everything else under /data/ is served from the saved copy at once
     and refreshed behind the scenes. */
  if (/\/data\/(hotels|cities)\/index\.json$/.test(url.pathname)) {
    event.respondWith(
      fetch(req).then(res => {
        if (res && res.ok) caches.open(VERSION).then(cache => cache.put(req, res.clone()));
        return res;
      }).catch(() => caches.match(req).then(hit => hit || new Response('', { status: 504, statusText: 'offline and not saved' })))
    );
    return;
  }

  // City and search data: serve the saved copy at once, refresh it in the background.
  if (url.pathname.includes('/data/')) {
    event.respondWith(
      caches.open(VERSION).then(cache =>
        cache.match(req).then(hit => {
          const refresh = fetch(req).then(res => {
            if (res && res.ok) cache.put(req, res.clone());
            return res;
          }).catch(() => null);
          return hit || refresh.then(res => res || new Response('', { status: 504, statusText: 'offline and not saved' }));
        })
      )
    );
    return;
  }

  // Everything else: cache first, network fallback, and the shell for navigations.
  event.respondWith(
    caches.match(req).then(hit => hit || fetch(req).then(res => {
      if (res && res.ok && res.type === 'basic') {
        const copy = res.clone();
        caches.open(VERSION).then(cache => cache.put(req, copy));
      }
      return res;
    }).catch(() => {
      if (req.mode === 'navigate') return caches.match('./index.html');
      return new Response('', { status: 504 });
    }))
  );
});
