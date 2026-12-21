const CACHE = "receitas-mouta-v15";
const SHELL = [
  "./",
  "./index.html",
  "./manifest.webmanifest",
  "./assets/fonts.css?v=15",
  "./assets/mouta-book.css?v=15",
  "./assets/book-shared.css?v=15",
  "./assets/app.css?v=15",
  "./assets/cozinha.css?v=15",
  "./assets/app.js?v=15",
  "./assets/cozinha.js?v=15",
  "./data/manifest.json?v=15",
  "./assets/icons/icon-192.png",
  "./assets/icons/icon-512.png",
  "./assets/fonts/font_0.woff2",
  "./assets/fonts/font_1.woff2",
  "./assets/fonts/font_2.woff2",
  "./assets/fonts/font_3.woff2",
  "./assets/fonts/font_4.woff2",
  "./assets/fonts/font_5.woff2"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE).then((cache) => cache.addAll(SHELL)).catch(() => {})
  );
});

self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "SKIP_WAITING") {
    self.skipWaiting();
  }
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

function toWebpUrl(urlObj) {
  const m = urlObj.pathname.match(/(\/assets\/)(illus-exp|illus-wc|illus-books|wm-vol1)\/([^/]+)\.(png|jpe?g)$/i);
  if (!m) return null;
  const copy = new URL(urlObj.href);
  copy.pathname = urlObj.pathname.replace(
    /(\/assets\/)(illus-exp|illus-wc|illus-books|wm-vol1)\/([^/]+)\.(png|jpe?g)$/i,
    "$1webp/$2/$3.webp"
  );
  copy.search = "";
  return copy.href;
}

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  // Transparent WebP upgrade for legacy PNG/JPG illustrations in immutable books/*.json
  const accept = req.headers.get("accept") || "";
  const webpHref = accept.includes("image/webp") ? toWebpUrl(url) : null;
  if (webpHref) {
    event.respondWith(
      caches.open(CACHE).then(async (cache) => {
        const cachedWebp = await cache.match(webpHref);
        if (cachedWebp) return cachedWebp;
        try {
          const res = await fetch(webpHref);
          if (res && res.ok) {
            cache.put(webpHref, res.clone());
            return res;
          }
        } catch (_) {}
        const cachedOrig = await cache.match(req);
        if (cachedOrig) return cachedOrig;
        return fetch(req);
      })
    );
    return;
  }

  // books/ and data/: stale-while-revalidate
  if (url.pathname.includes("/books/") || url.pathname.includes("/data/")) {
    event.respondWith(
      caches.open(CACHE).then(async (cache) => {
        const cached = await cache.match(req, { ignoreSearch: true });
        const net = fetch(req).then((res) => {
          if (res && res.ok) cache.put(req, res.clone());
          return res;
        }).catch(() => cached);
        return cached || net;
      })
    );
    return;
  }

  // Shell, fonts, webp images: cache-first
  event.respondWith(
    caches.match(req).then((cached) => {
      if (cached) return cached;
      return fetch(req).then((res) => {
        if (res && res.ok) {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(req, copy));
        }
        return res;
      }).catch(() => caches.match("./index.html"));
    })
  );
});
