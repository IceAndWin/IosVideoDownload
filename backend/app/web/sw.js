const CACHE_NAME = "clipvault-shell-v2";
const SHELL_ASSETS = [
  "/app",
  "/manifest.webmanifest",
  "/apple-touch-icon.png",
  "/icon-192.png",
  "/icon-512.png",
  "/favicon.png",
];

const OFFLINE_FALLBACK_HTML =
  '<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">' +
  '<title>ClipVault — Offline</title><style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#080a18;color:#f8fafc;font-family:-apple-system,sans-serif;text-align:center;padding:24px}</style></head>' +
  '<body><div><h1>ClipVault</h1><p>Нет подключения к интернету. Проверьте сеть и обновите страницу.</p></div></body></html>';

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_ASSETS))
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
  const url = new URL(event.request.url);
  if (event.request.method !== "GET") return;
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/api/") || url.pathname === "/health") return;

  if (event.request.mode === "navigate") {
    event.respondWith(
      fetch(event.request)
        .then((response) => {
          if (response.ok && (response.headers.get("content-type") || "").includes("text/html")) {
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put("/app", copy)).catch(() => {});
          }
          return response;
        })
        .catch(() =>
          caches.match("/app").then(
            (cached) =>
              cached ||
              new Response(OFFLINE_FALLBACK_HTML, {
                status: 503,
                headers: { "Content-Type": "text/html; charset=utf-8" },
              })
          )
        )
    );
    return;
  }

  if (SHELL_ASSETS.includes(url.pathname)) {
    event.respondWith(
      caches.open(CACHE_NAME).then((cache) =>
        cache.match(event.request).then((cached) => {
          const networkPromise = fetch(event.request)
            .then((fresh) => {
              if (fresh.ok) {
                cache.put(event.request, fresh.clone()).catch(() => {});
              }
              return fresh;
            })
            .catch(() => cached);
          return cached || networkPromise;
        })
      )
    );
  }
});
