"use strict";
const CACHE = 'fixit-drafts-shell-__CACHE_VERSION__';
const FILES = __SHELL_FILES__;
const allowed = new Set(FILES.map(path => new URL(path,self.location.origin).pathname));
self.addEventListener('install', event => {
  event.waitUntil(caches.open(CACHE).then(cache => Promise.all(FILES.map(async path => {
    const response = await fetch(path,{credentials:'omit',cache:'reload'});
    if (!response.ok || response.redirected) throw new Error('Offline screen could not be prepared');
    await cache.put(path,response);
  }))));
});
self.addEventListener('activate', event => {
  event.waitUntil(Promise.all([self.clients.claim(),caches.keys().then(keys => Promise.all(
    keys.filter(key => key.startsWith('fixit-drafts-shell-') && key !== CACHE).map(key => caches.delete(key))))]));
});
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);
  if (url.origin !== self.location.origin || event.request.method !== 'GET') return;
  // Only a fixed public shell/static allowlist is cached. APIs, media, sign-in,
  // personal pages and administrator responses always go to the network.
  if (event.request.mode === 'navigate' && (
      /^\/(?:resident\/)?report\/$/.test(url.pathname) ||
      /^\/(?:resident\/)?reports\/[^/]+\/edit\/$/.test(url.pathname) ||
      url.pathname === '/offline/report/' || url.pathname === '/resident/')) {
    event.respondWith(fetch(event.request).catch(async () => {
      const fallback = await caches.match('/offline/report/');
      return fallback || new Response('Open New report online once to prepare offline reporting.',{status:503});
    }));
  } else if (allowed.has(url.pathname)) {
    event.respondWith(caches.match(url.pathname).then(response => response || fetch(event.request)));
  }
});
