/* 오프라인 캐시 — 페이지는 네트워크 우선(오프라인이면 캐시), 아이콘·매니페스트는 캐시 우선입니다.
   앱을 수정해 다시 배포할 때는 아래 VERSION 숫자를 올리세요. */
const VERSION = "v18";
const CACHE = "rx3-" + VERSION;
const CORE = ["./", "./manifest.webmanifest", "./icons/icon-192.png", "./icons/icon-512.png", "./icons/apple-touch-icon.png", "./icons/favicon.png",
  "./fonts/LevelUp-Regular.woff2", "./fonts/LevelUp-Bold.woff2"];

self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(CORE)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  const req = e.request;
  if(req.method !== "GET") return;
  const url = new URL(req.url);
  if(url.origin !== location.origin){
    /* 글꼴 등 외부 파일: 네트워크 우선, 실패하면 캐시 */
    e.respondWith(fetch(req).then(r => { const copy = r.clone(); caches.open(CACHE).then(c => c.put(req, copy)); return r; })
      .catch(() => caches.match(req)));
    return;
  }
  if(req.mode === "navigate"){
    /* 페이지는 네트워크 우선 — 새 배포가 바로 보이고, 오프라인이면 캐시.
       캐시 열쇠는 "./" 하나: Cloudflare는 /index.html을 /로 돌려보내므로(리디렉션) index.html을 따로 담지 않음 */
    e.respondWith(fetch(req).then(r => { const copy = r.clone(); caches.open(CACHE).then(c => c.put("./", copy)); return r; })
      .catch(() => caches.match("./")));
    return;
  }
  e.respondWith(caches.match(req).then(hit => hit || fetch(req).then(r => {
    const copy = r.clone(); caches.open(CACHE).then(c => c.put(req, copy)); return r;
  })));
});
