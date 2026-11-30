const VERSION='0.13.16';
// Older app windows clear caches named riferto-* during an update.
const CACHE=`riferto.pwa-v${VERSION}`;
const STATIC=['./index.html','./measurement-units.js','./styles.css?v=0.13.16','./design-0133.css?v=0.13.16','./share.js?v=0.13.16','./drive-backup.js?v=0.13.16','./pin-guard.js?v=0.13.16','./ui-nav.js?v=0.13.16','./bootstrap.js?v=0.13.16','./setup-security.js?v=0.13.16','./app.js?v=0.13.16','./family-core.js?v=0.13.16','./responsive-family-ui.js?v=0.13.16','./settings-info-0131.js?v=0.13.16','./update-source-0134.js?v=0.13.16','./biometric.js?v=0.13.16','./credential-ui.js?v=0.13.16','./storage-backup.js?v=0.13.16','./backup-package-0132.js?v=0.13.16','./backup-mode-0132.js?v=0.13.16','./backup-guard.js?v=0.13.16','./loinc-search.js?v=0.13.16','./reports-search.js?v=0.13.16','./report-view-guard.js?v=0.13.16','./canonical-backfill.js?v=0.13.16','./trend.js?v=0.13.16','./trend-matrix-polish.js?v=0.13.16','./settings-accordion.js?v=0.13.16','./polish-0121.js?v=0.13.16','./report-polish-0122.js?v=0.13.16','./update-badge-ui.js?v=0.13.16','./manifest.webmanifest?v=0.13.16','./icon-riferto.svg?v=0.13.16','./assets/buymeacoffee.svg?v=0.13.16','./loinc-common.json','./changelog.html'];
self.addEventListener('install',event=>event.waitUntil((async()=>{
  const cache=await caches.open(CACHE);
  const requests=STATIC.map(url=>new Request(new URL(url,self.registration.scope),{cache:'reload'}));
  await cache.addAll(requests);
  const shell=await cache.match('./index.html');
  if(!shell || !(await shell.text()).includes(`./bootstrap.js?v=${VERSION}`)){
    throw new Error('Riferto app shell version does not match the service worker');
  }
  await self.skipWaiting();
})()));
self.addEventListener('activate',event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>(k.startsWith('riferto-')||k.startsWith('riferto.pwa-'))&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',event=>{
  if(event.request.method!=='GET')return;
  const req=event.request;
  const url=new URL(req.url);
  // Never cache cross-origin Google OAuth or Drive requests (especially authorized responses).
  if(url.origin!==self.location.origin || !url.pathname.startsWith(new URL(self.registration.scope).pathname))return;
  if(url.pathname.endsWith('/version.json')){event.respondWith(fetch(req,{cache:'no-store'}));return}
  if(req.mode==='navigate'){
    event.respondWith(caches.open(CACHE).then(cache=>cache.match('./index.html')).then(cached=>cached||fetch(req,{cache:'no-store'}).then(r=>{const copy=r.clone();caches.open(CACHE).then(c=>c.put('./index.html',copy));return r})));
    return;
  }
  event.respondWith(caches.match(req).then(cached=>cached||fetch(req,{cache:'no-store'}).then(r=>{const copy=r.clone();caches.open(CACHE).then(c=>c.put(req,copy));return r})));
});