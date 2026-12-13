'use strict';
const CACHE='anilingo-v3';
const files=['./','index.html','styles.css','lessons.js','app.js','manifest.webmanifest','credits.html','assets/icon.svg','assets/icon-192.png','assets/icon-512.png'];
for(const id of ['morning','thanks','together','surprise','wait','kosys-greeting'])files.push('assets/'+id+'.mp4','assets/'+id+'.webp');
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(c=>c.addAll(files)).then(()=>self.skipWaiting())));
self.addEventListener('activate',event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('anilingo-')&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',event=>{
 const req=event.request;
 if(req.method!=='GET'||new URL(req.url).origin!==self.location.origin)return;
 event.respondWith((async()=>{
  const cached=await (await caches.open(CACHE)).match(req,{ignoreSearch:false});
  if(!cached)return fetch(req);
  const range=req.headers.get('Range');
  if(!range)return cached;
  const m=/^bytes=(\d*)-(\d*)$/.exec(range);
  const buf=await cached.arrayBuffer(), len=buf.byteLength;
  const first=m?.[1]?Number(m[1]):m?.[2]?Math.max(0,len-Number(m[2])):len;
  const last=m?.[1]&&m[2]?Math.min(Number(m[2]),len-1):len-1;
  if(first>=len||first>last)return new Response(null,{status:416,headers:{'Content-Range':'bytes */'+len}});
  return new Response(buf.slice(first,last+1),{status:206,headers:{'Accept-Ranges':'bytes','Content-Type':cached.headers.get('Content-Type')||'video/mp4','Content-Range':'bytes '+first+'-'+last+'/'+len,'Content-Length':String(last-first+1)}});
 })());
});
