const CACHE_NAME = "smstudio-shell-v2.0.9";
const SHELL_ASSETS = [
  "/",
  "/index.html",
  "/settings",
  "/settings.html",
  "/about",
  "/about.html",
  "/terms",
  "/terms.html",
  "/privacy",
  "/privacy.html",
  "/support",
  "/support.html",
  "/offline",
  "/offline.html",
  "/css/base.css",
  "/css/layout.css",
  "/css/components.css",
  "/css/modals.css",
  "/css/pages.css",
  "/js/common.js",
  "/js/nav.js",
  "/js/api.js",
  "/js/player.js",
  "/js/app.js",
  "/js/settings.js",
  "/manifest.json",
  "/favicon.svg",
  "/icons/ui-sprite.svg",
  "/icons/icon-192.png",
  "/icons/icon-512.png",
  "/icons/maskable-192.png",
  "/icons/maskable-512.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) =>
      Promise.all(SHELL_ASSETS.map((asset) => cache.add(asset).catch(() => null)))
    )
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);

  if (
    url.pathname.startsWith("/api/") ||
    url.pathname.startsWith("/docs") ||
    url.pathname.startsWith("/openapi") ||
    url.pathname.startsWith("/redoc")
  ) {
    return;
  }

  // Navigation: network-first, fallback to cache, then offline page
  if (req.mode === "navigate") {
    event.respondWith(
      fetch(req)
        .then((resp) => {
          if (resp && resp.ok) {
            const clone = resp.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(req, clone)).catch(() => {});
          }
          return resp;
        })
        .catch(() =>
          caches.match(req).then((c) => c || caches.match("/") || caches.match("/offline.html"))
        )
    );
    return;
  }

  // Static shell: cache-first, then network
  event.respondWith(
    caches.match(req).then((cached) => {
      const networkFetch = fetch(req)
        .then((resp) => {
          if (resp && resp.ok && url.origin === self.location.origin) {
            const clone = resp.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(req, clone)).catch(() => {});
          }
          return resp;
        })
        .catch(() => cached);
      return cached || networkFetch;
    })
  );
});
