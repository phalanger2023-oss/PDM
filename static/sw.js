/* Mode hors ligne : toute l'application (scripts, styles, bibliothèques) + les documents ouverts (PDF, brouillon), gardés sur l'appareil.
   Réseau d'abord ; pour l'application et les PDF, si le réseau est absent ou trop lent (5 s) et qu'une copie existe, on l'utilise.
   Les listes et les brouillons ne passent à la copie que si le réseau est VRAIMENT absent (jamais une version périmée « parce que lent »). */
const SHELL = 'pdm-shell-v1', DATA = 'pdm-data-v1', SLOW = 5000, MAX_PDF = 15;
self.addEventListener('install', (e) => {
  self.skipWaiting();
  e.waitUntil((async () => {
    const c = await caches.open(SHELL);
    let files = ['/', '/static/app.js', '/static/style.css'];
    try { const r = await fetch('/offline-manifest.json', { cache: 'no-cache' }); if (r.ok) files = (await r.json()).files || files; } catch { /* hors ligne à l'installation : le minimum */ }
    await Promise.all(files.map((u) => fetch(u, { cache: 'reload' }).then((r) => r.ok && !r.redirected && c.put(u, r)).catch(() => {})));
  })());
});
self.addEventListener('activate', (e) => e.waitUntil((async () => {
  for (const k of await caches.keys()) if (k !== SHELL && k !== DATA && /^pdm-(shell|data)-/.test(k)) await caches.delete(k);
  await self.clients.claim();
})()));
self.addEventListener('message', (e) => { if (e.data === 'clear') e.waitUntil(Promise.all([caches.delete(SHELL), caches.delete(DATA)])); });

const DOC_API = /^\/api\/docs\/[^/]+\/(annotations|project|pdf)$/;
const LIST_API = /^\/api\/(docs|folders|me|userprefs|releases)$/;
const isPdf = (p) => /\/pdf$/.test(p);
/** Le PDF est demandé avec « ?t=… » (toujours différent) : on le range sous son adresse sans paramètre. */
const keyOf = (u) => (isPdf(u.pathname) && !u.searchParams.get('dl') ? new Request(u.origin + u.pathname) : null);
async function prunePdfs() {
  const c = await caches.open(DATA), ks = (await c.keys()).filter((k) => isPdf(new URL(k.url).pathname));
  for (const k of ks.slice(0, Math.max(0, ks.length - MAX_PDF))) await c.delete(k); // les plus anciens d'abord
}
self.addEventListener('fetch', (e) => {
  const req = e.request, u = new URL(req.url);
  if (req.method !== 'GET' || u.origin !== location.origin) return;
  const api = u.pathname.startsWith('/api/');
  if (u.pathname === '/sw.js' || u.pathname === '/offline-manifest.json') return;
  if (api && !(DOC_API.test(u.pathname) || LIST_API.test(u.pathname))) return;
  if (api && u.searchParams.get('dl')) return;
  const pdf = api && isPdf(u.pathname), bucket = api ? DATA : SHELL, key = (api && keyOf(u)) || req;
  const patient = !api || pdf; // application et PDF : la copie peut remplacer un réseau lent
  e.respondWith((async () => {
    const net = (pdf ? fetch(req.url, { credentials: 'same-origin' }) : fetch(req)).then(async (res) => { // PDF : toujours en entier (sans « Range ») pour pouvoir le garder
      if (res.status === 200 && !res.redirected) { const c = await caches.open(bucket); await c.put(key, res.clone()); if (pdf) prunePdfs(); }
      return res;
    });
    try {
      if (!patient) return await net;
      const hit = await caches.match(key, { ignoreSearch: false });
      if (!hit) return await net;
      net.catch(() => {});
      return await Promise.race([net, new Promise((_, rej) => setTimeout(rej, SLOW))]);
    } catch {
      const hit = (await caches.match(key)) || (!api && req.mode === 'navigate' ? await caches.match('/') : null);
      if (hit) return hit;
      return new Response(api ? JSON.stringify({ error: 'Hors ligne' }) : 'Hors ligne', { status: 503, headers: { 'Content-Type': api ? 'application/json' : 'text/plain' } });
    }
  })());
});
