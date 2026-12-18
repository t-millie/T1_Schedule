// 티밀리 service worker: offline cache, notification clicks, background alarm checks.
const CACHE = 't1-app-v8';
const SHELL = ['./', 'index.html', 'manifest.webmanifest', 'icons/icon-192.png', 'icons/icon-512.png'];

self.addEventListener('install', e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL))); self.skipWaiting(); });
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE && k !== 't1-settings').map(k => caches.delete(k)))));
  self.clients.claim();
});

// Network first (keeps schedule fresh), cache as offline fallback.
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (u.origin !== location.origin || e.request.method !== 'GET') return;
  // cache: 'no-cache' revalidates with the server so a new version shows up right away.
  e.respondWith(fetch(e.request, {cache: 'no-cache'}).then(r => {
    const copy = r.clone(); caches.open(CACHE).then(c => c.put(e.request, copy)); return r;
  }).catch(() => caches.match(e.request, {ignoreSearch: true})));
});

// Tapping a notification opens the app on that item.
self.addEventListener('notificationclick', e => {
  e.notification.close();
  const id = e.notification.data?.id;
  const url = new URL(id ? `./?open=${encodeURIComponent(id)}` : './', self.registration.scope).href;
  e.waitUntil(clients.matchAll({type: 'window', includeUncontrolled: true}).then(list => {
    for (const c of list) { if ('focus' in c) { c.postMessage({open: id}); return c.focus(); } }
    return clients.openWindow(url);
  }));
});

// The page mirrors its settings into the Cache API (localStorage is not readable here).
async function readSettings() {
  const r = await (await caches.open('t1-settings')).match('settings.json');
  return r ? r.json() : null;
}

// Chrome on Android may wake an installed app periodically; timing is up to the browser.
self.addEventListener('periodicsync', e => {
  if (e.tag === 't1-alarms') e.waitUntil(backgroundCheck());
});
async function backgroundCheck() {
  const SETTINGS = await readSettings();
  if (!SETTINGS?.on) return;
  const D = await (await fetch('schedule.json', {cache: 'no-cache'})).json();
  const now = Date.now(), lead = (SETTINGS.lead || 30) * 6e4;
  const type = e => ['ticket', 'goods', 'fan', 'match'].includes(e.kind) ? e.kind : 'event';
  const shown = await self.registration.getNotifications();
  for (const e of D.events) {
    if (!e.start || e.allDay || !SETTINGS.types?.[type(e)]) continue;
    const t = new Date(e.start).getTime();
    if (now >= t - lead && now < t && !shown.some(n => n.tag === e.id)) {
      const mins = Math.max(1, Math.round((t - now) / 6e4));
      const title = e.kind === 'match' ? `${mins}분 뒤 경기: T1 vs ${e.opp || '미정'}` : `${mins}분 뒤: ${e.title || e.tour || '일정'}`;
      await self.registration.showNotification(title, {body: [e.tour, e.bo, e.venue || e.place].filter(Boolean).join(' · '), icon: 'icons/icon-192.png', tag: e.id, data: {id: e.id}});
    }
  }
}

// Alerts sent by the notifier through Firebase Cloud Messaging (data-only messages).
self.addEventListener('push', e => {
  let p = {};
  try { p = e.data ? e.data.json() : {}; } catch (err) {}
  const d = p.data || p.notification || p;
  if (!d.title) return;
  e.waitUntil(self.registration.showNotification(d.title, {
    body: d.body || '', icon: 'icons/icon-192.png', badge: 'icons/icon-192.png', tag: d.tag || d.id, data: {id: d.id}
  }));
});
