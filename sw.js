'use strict';

const CACHE = 'anilingo-v10-1.0.0';
const FILES = [
  './',
  'index.html',
  'styles.css',
  'lessons.js',
  'player.js',
  'app.js',
  'manifest.webmanifest',
  'credits.html',
  'credits.js',
  'assets/icon.svg',
  'assets/solo-p-leveller-logo.svg',
  'assets/hls.light.min.js',
  'assets/hls.LICENSE.txt',
  'assets/listening.webp',
  'assets/icon-192.png',
  'assets/icon-512.png',
];

const LOCAL_REELS = [
  'morning',
  'thanks',
  'together',
  'surprise',
  'wait',
  'kosys-greeting',
  'kosys-system-dept',
  'kosys-digital-curse',
  'kosys-keep-quiet',
];

for (const id of LOCAL_REELS) {
  FILES.push(`assets/${id}.mp4`, `assets/${id}.webp`);
}

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE).then((c) => c.addAll(FILES)).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith('anilingo-') && k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  const url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== self.location.origin || url.pathname.startsWith('/api/')) {
    return;
  }
  event.respondWith(
    (async () => {
      const cached = await (await caches.open(CACHE)).match(req, { ignoreSearch: false });
      if (!cached) return fetch(req);
      const range = req.headers.get('Range');
      if (!range) return cached;
      const m = /^bytes=(\d*)-(\d*)$/.exec(range.trim());
      if (!m || (!m[1] && !m[2])) {
        return new Response(null, { status: 416 });
      }
      const buf = await cached.arrayBuffer();
      const len = buf.byteLength;
      const first = m[1] ? Number(m[1]) : Math.max(0, len - Number(m[2]));
      const last = m[1] && m[2] ? Math.min(Number(m[2]), len - 1) : len - 1;
      if (!Number.isSafeInteger(first) || !Number.isSafeInteger(last) || first < 0 || first >= len || first > last) {
        return new Response(null, { status: 416, headers: { 'Content-Range': `bytes */${len}` } });
      }
      return new Response(buf.slice(first, last + 1), {
        status: 206,
        headers: {
          'Accept-Ranges': 'bytes',
          'Content-Type': cached.headers.get('Content-Type') || 'video/mp4',
          'Content-Range': `bytes ${first}-${last}/${len}`,
          'Content-Length': String(last - first + 1),
        },
      });
    })()
  );
});
