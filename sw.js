/* 원가노트(CostNote) Service Worker — 가벼운 오프라인 캐시 · 업데이트 즉시 반영 */
var VERSION = 'costnote-v5-font1';
var CACHE = VERSION;
var PRECACHE = [
  '/',
  '/index.html',
  '/manifest.json',
  '/favicon.svg',
  '/icons/icon-192.png',
  '/icons/icon-512.png',
  '/icons/icon-512-maskable.png',
  '/icons/apple-touch-icon.png',
  '/icons/favicon-32.png',
  '/og.png',
  '/templates/order-template.xlsx',
  '/templates/order-template.csv',
  '/templates/recipe-template.xlsx',
  '/templates/recipe-template.csv'
];

self.addEventListener('install', function(e){
  self.skipWaiting();
  e.waitUntil(
    caches.open(CACHE).then(function(c){
      return c.addAll(PRECACHE.map(function(u){ return new Request(u, {cache:'reload'}); }));
    }).catch(function(){})
  );
});

self.addEventListener('activate', function(e){
  e.waitUntil(
    caches.keys().then(function(keys){
      return Promise.all(keys.map(function(k){ return k === CACHE ? null : caches.delete(k); }));
    }).then(function(){ return self.clients.claim(); })
  );
});

self.addEventListener('fetch', function(e){
  var req = e.request;
  if(req.method !== 'GET') return;
  var url;
  try { url = new URL(req.url); } catch(err){ return; }
  if(url.origin !== self.location.origin) return;

  /* network-first: 항상 최신을 먼저, 끊기면 캐시로 */
  e.respondWith(
    fetch(req).then(function(res){
      if(res && res.status === 200 && res.type === 'basic'){
        var copy = res.clone();
        caches.open(CACHE).then(function(c){ c.put(req, copy); }).catch(function(){});
      }
      return res;
    }).catch(function(){
      return caches.match(req, {ignoreSearch:true}).then(function(hit){
        if(hit) return hit;
        if(req.mode === 'navigate'){
          return caches.match('/index.html').then(function(m){
            return m || new Response('오프라인 상태예요. 연결 후 다시 열어 주세요.', {status:503, headers:{'Content-Type':'text/plain; charset=utf-8'}});
          });
        }
        return new Response('', {status:504, statusText:'offline'});
      });
    })
  );
});
