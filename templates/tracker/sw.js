{% load static %}
const STATIC_CACHE = 'milk-hisab-static-v2';
const PAGE_CACHE = 'milk-hisab-pages-v2';

const PRECACHE_URLS = [
  '/',
  '/dashboard/',
  '/offline/',
  '/manifest.webmanifest',
  '{% static "vendor/bootstrap/bootstrap.min.css" %}',
  '{% static "vendor/bootstrap/bootstrap.bundle.min.js" %}',
  '{% static "vendor/bootstrap-icons/bootstrap-icons.min.css" %}',
  '{% static "vendor/bootstrap-icons/fonts/bootstrap-icons.woff2" %}',
  '{% static "vendor/bootstrap-icons/fonts/bootstrap-icons.woff" %}',
  '{% static "css/app.css" %}?v=2',
  '{% static "js/db.js" %}?v=2',
  '{% static "js/sync.js" %}?v=2',
  '{% static "js/app.js" %}?v=2',
  '{% static "icons/milk-hisab.svg" %}'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(STATIC_CACHE).then(async (cache) => {
      for (const url of PRECACHE_URLS) {
        try {
          await cache.add(url);
        } catch (err) {
          // Some routes like '/' redirect when unauthenticated; cached on visit
        }
      }
    })
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((key) => key !== STATIC_CACHE && key !== PAGE_CACHE)
          .map((key) => caches.delete(key))
      )
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  // Never cache API or Export downloads in Service Worker
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/export/')) {
    return;
  }

  // Static assets: Stale-While-Revalidate so CSS/JS updates propagate cleanly
  if (url.pathname.startsWith('/static/') || url.pathname === '/manifest.webmanifest') {
    event.respondWith(
      caches.match(request).then((cached) => {
        const networkFetch = fetch(request)
          .then((resp) => {
            if (resp && resp.status === 200) {
              const copy = resp.clone();
              caches.open(STATIC_CACHE).then((cache) => cache.put(request, copy));
            }
            return resp;
          })
          .catch(() => cached);
        return cached || networkFetch;
      })
    );
    return;
  }

  // HTML navigation requests: Network-First, fall back to cached page or /offline/
  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request)
        .then((resp) => {
          // Cache authenticated app shell pages (avoid caching login redirects as '/')
          if (resp && resp.status === 200 && !resp.redirected) {
            const copy = resp.clone();
            caches.open(PAGE_CACHE).then((cache) => cache.put(url.pathname, copy));
          }
          return resp;
        })
        .catch(async () => {
          const pageCache = await caches.open(PAGE_CACHE);
          const cachedPage = await pageCache.match(url.pathname);
          if (cachedPage) return cachedPage;
          const cachedDash = await pageCache.match('/dashboard/');
          if (cachedDash) return cachedDash;
          const cachedRoot = await pageCache.match('/');
          if (cachedRoot) return cachedRoot;
          return caches.match('/offline/');
        })
    );
  }
});

// Background Sync API hook: wakes open windows to flush IndexedDB queue
self.addEventListener('sync', (event) => {
  if (event.tag === 'milk-hisab-sync') {
    event.waitUntil(
      self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((clients) => {
        clients.forEach((client) => client.postMessage({ type: 'RUN_SYNC' }));
      })
    );
  }
});
