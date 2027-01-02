const VERSION = 'gp-v1009';
const SHELL = [
  './',
  './index.html',
  './styles.v183.css',
  './app.v998.js',
  './manifest.webmanifest',
  './favicon.svg',
  './icon-192.png',
  './icon-512.png',
  './icon-512-maskable.png',
  './apple-touch-icon.png',
  /* The hero the page actually asks for. These were the jpg pair from an older
     shell, so a fresh install precached two files no page requests and went to
     the network for the ones it draws. Keep these in step with index.html. */
  './hero-sm.webp?v=186',
  './hero-mid.webp?v=186',
  './hero.webp?v=186'
];

self.addEventListener('message', event => {
  /* The page asks which build this worker is. A worker from before this build
     has no handler, and the silence is how a stuck phone is recognised. */
  if (event.data === 'version' && event.source) {
    event.source.postMessage({ version: VERSION });
  }
});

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

  /* The page asks for its own stamp through a made-up query. That answer has to
     come from the host every time, and it must not be saved. */
  if (url.searchParams.has('stamp')) {
    event.respondWith(fetch(req, { cache: 'no-store' })
      .catch(() => new Response('', { status: 504, statusText: 'offline' })));
    return;
  }

  /* The shell itself is asked for fresh first. This is the one rule that makes
     a rollback or a fix reach a phone that already holds the old build: a
     cached shell was the reason a new version could sit on the host and never
     arrive. The saved copy is the fallback, not the answer. */
  const isShell = req.mode === 'navigate'
    || url.pathname.endsWith('/')
    || url.pathname.endsWith('/index.html');
  if (isShell) {
    event.respondWith(
      /* cache: no-store as well as network-first. A plain fetch inside a worker
         can be answered from the browser's own HTTP cache, which is how a
         deploy can sit on the host and never arrive: the page looks fetched
         fresh while it is a copy saved ten minutes earlier. Offline is the only
         case that gets the saved shell. */
      fetch(req, { cache: 'no-store' }).then(res => {
        if (res && res.ok) caches.open(VERSION).then(cache => cache.put(req, res.clone())).catch(() => null);
        return res;
      }).catch(() => caches.match(req)
        .then(hit => hit || caches.match('./index.html'))
        .then(hit => hit || caches.match('./'))
        .then(hit => hit || new Response('', { status: 504, statusText: 'offline and not saved' })))
    );
    return;
  }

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
