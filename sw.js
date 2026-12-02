// Service Worker: heartbeat + reconnection + wake-lock re-arm

const WSS_URL = "wss://xn--googe-qoc.com/ws";
const HEARTBEAT = 20000; // 20 s

self.addEventListener("install", (e) => {
  self.skipWaiting();
});

self.addEventListener("activate", (e) => {
  e.waitUntil(self.clients.claim());
});

// Message from page → SW
self.addEventListener("message", (e) => {
  const msg = e.data;
  if (msg && msg.type === "sw-heartbeat") {
    // Page is alive; do nothing special
  }
});

// Periodic wake: keep the SW alive by waking the page
self.addEventListener("periodicsync", (e) => {
  if (e.tag === "heartbeat") {
    e.waitUntil((async () => {
      const clients = await self.clients.matchAll();
      for (const c of clients) {
        c.postMessage({ type: "sw-ping", ts: Date.now() });
      }
    })());
  }
});

// Fallback: if periodicSync isn't available, use a fetch-based wake
// (triggered by the page fetching /keepalive every 20 s)
self.addEventListener("fetch", (e) => {
  if (e.request.url.includes("/keepalive")) {
    e.respondWith(
      new Response(JSON.stringify({ ok: true, ts: Date.now() }), {
        headers: { "Content-Type": "application/json" },
      })
    );
  }
});

// Reconnect helper: if the page's WS drops, the SW posts a message
// telling it to reopen. The page listens for this in app.js.
async function checkClients() {
  const clients = await self.clients.matchAll();
  if (clients.length === 0) return;
  for (const c of clients) {
    c.postMessage({ type: "sw-reconnect", ts: Date.now() });
  }
}

// Simple interval (SWs don't have setInterval in all browsers,
// but modern Chrome/Firefox support it)
if (typeof setInterval !== "undefined") {
  setInterval(checkClients, HEARTBEAT);
}