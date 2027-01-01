const prefix = 'crud-maker:' + self.registration.scope + ':';
const version = prefix + '__VERSION__';
const assets = ['./','./index.html','./manifest.webmanifest','./icon-192.png','./icon-512.png'];
self.addEventListener('install', e => e.waitUntil(
  caches.open(version).then(c => c.addAll(assets)).then(() => self.skipWaiting())
));
self.addEventListener('activate', e => e.waitUntil(
  caches.keys().then(keys => Promise.all(keys.filter(k => k.startsWith(prefix) && k !== version)
    .map(k => caches.delete(k)))).then(() => self.clients.claim())
));
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || !assets.some(a => new URL(a,self.registration.scope).href===url.href)) return;
  e.respondWith(caches.open(version).then(c => c.match(e.request)).then(hit => hit || fetch(e.request)));
});
