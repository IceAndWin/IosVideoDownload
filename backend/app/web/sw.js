const CACHE_NAME = "clipvault-pwa-v6";
const STATIC_ASSETS = [
  "/",
  "/app",
  "/styles.css?v=6",
  "/app.js?v=6",
  "/manifest.webmanifest",
  "/apple-touch-icon.png",
  "/icon-192.png",
  "/icon-512.png",
  "/favicon.png",
];

const OFFLINE_HTML = `<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>ClipVault — Офлайн</title>
  <style>
    body { margin: 0; min-height: 100vh; display: flex; align-items: center; justify-content: center; background: #070916; color: #f8fafc; font-family: -apple-system, BlinkMacSystemFont, sans-serif; padding: 24px; text-align: center; }
    .box { max-width: 360px; background: #141830; border: 1px solid rgba(148,163,184,0.2); border-radius: 20px; padding: 24px; }
    h1 { margin: 0 0 8px; font-size: 20px; }
    p { margin: 0 0 18px; color: #94a3b8; font-size: 14px; line-height: 1.5; }
    button { border: none; border-radius: 12px; padding: 12px 20px; background: #0ea5e9; color: #fff; font-weight: 700; font-size: 14px; cursor: pointer; }
  </style>
</head>
<body>
  <div class="box">
    <h1>Нет подключения к сети</h1>
    <p>Для поиска и скачивания видео нужен интернет. Проверьте соединение и обновите страницу.</p>
    <button onclick="location.reload()">Обновить</button>
  </div>
</body>
</html>`;

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) => cache.addAll(STATIC_ASSETS))
      .catch(() => undefined)
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key)))
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  // Never cache API calls or health checks
  if (url.pathname.startsWith("/api/") || url.pathname === "/health") {
    return;
  }

  // Network-first for HTML navigations so UI updates apply immediately
  if (req.mode === "navigate" || url.pathname === "/" || url.pathname === "/app") {
    event.respondWith(
      fetch(req)
        .then((res) => {
          if (res.ok && res.type === "basic") {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put("/app", copy)).catch(() => {});
          }
          return res;
        })
        .catch(() =>
          caches.match("/app").then(
            (cached) =>
              cached ||
              new Response(OFFLINE_HTML, {
                status: 503,
                headers: { "Content-Type": "text/html; charset=utf-8" },
              })
          )
        )
    );
    return;
  }

  // Stale-while-revalidate for CSS, JS, manifest, icons
  event.respondWith(
    caches.match(req).then((cached) => {
      const networkFetch = fetch(req)
        .then((res) => {
          if (res.ok && res.type === "basic") {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(req, copy)).catch(() => {});
          }
          return res;
        })
        .catch(() => cached);
      return cached || networkFetch;
    })
  );
});
