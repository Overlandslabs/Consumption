// LC76 Overland Reference Library — library-wide service worker
// Caches the ENTIRE library for offline field use. Cache-first with
// background revalidation (stale-while-revalidate). Offline navigation
// falls back to the library index, never to an unrelated page.
// Bump CACHE (v1 -> v2 ...) when a library file is added, removed or renamed
// (plain edits refresh by themselves). EXCEPTION (2 Dec 2026): the Places
// page and its list are NETWORK-FIRST — see the fetch handler.
//
// CROSS-ORIGIN MAP ASSETS (added 7 Jul 2026): the interactive Leaflet maps
// in Profiles 007/008/009 depend on the Leaflet library (cdnjs.cloudflare.com)
// and raster basemap tiles (tile.openstreetmap.org for 007/008/009)
// (CartoDB dark basemap removed — all profiles now use OSM). These are cross-origin and were previously invisible to
// this worker (see the old same-origin-only guard below), so the map showed
// solid black offline. CDN_HOSTS below allowlists exactly those hosts for
// cache-first-with-revalidate treatment, same as same-origin files. Tile/CDN
// responses from these hosts are typically OPAQUE (status 0, unreadable body)
// because the browser fetches <img>/<script>/<link> cross-origin subresources
// in no-cors mode by default — opaque responses can still be cached and
// replayed correctly, they just can't be inspected for a true/false success
// code. This is an accepted, standard trade-off for offline tile caching.
// PRECACHE below includes the Leaflet library files plus a fixed 3×3 tile
// grid around each map's DEFAULT view (computed via the standard slippy-map
// tile formula) — panning/zooming beyond that grid still needs connectivity,
// but any tiles fetched successfully while online are cached opportunistically
// for later offline reuse via the same runtime fetch handler.

const CACHE = 'lc76-library-v43';

const CDN_HOSTS = [
  'cdnjs.cloudflare.com',
  'a.tile.openstreetmap.org', 'b.tile.openstreetmap.org', 'c.tile.openstreetmap.org'
];

const PRECACHE = [
  './',
  './index.html',
  './LC76_Library.css',   // shared stylesheet — Design Guidelines v2.0 (13 Oct 2026)
  './LC76_Library.js',    // shared script — Design Guidelines v2.0 (13 Oct 2026)
  './fonts/bebas-neue-latin-400-normal.woff2',   // library fonts kept offline (9 Dec 2026)
  './fonts/bebas-neue-latin-ext-400-normal.woff2',
  './fonts/ibm-plex-mono-latin-400-normal.woff2',
  './fonts/ibm-plex-mono-latin-500-normal.woff2',
  './fonts/ibm-plex-mono-latin-600-normal.woff2',
  './fonts/ibm-plex-mono-latin-ext-400-normal.woff2',
  './fonts/ibm-plex-mono-latin-ext-500-normal.woff2',
  './fonts/ibm-plex-mono-latin-ext-600-normal.woff2',
  './fonts/oswald-latin-400-normal.woff2',
  './fonts/oswald-latin-500-normal.woff2',
  './fonts/oswald-latin-600-normal.woff2',
  './fonts/oswald-latin-700-normal.woff2',
  './fonts/oswald-latin-ext-400-normal.woff2',
  './fonts/oswald-latin-ext-500-normal.woff2',
  './fonts/oswald-latin-ext-600-normal.woff2',
  './fonts/oswald-latin-ext-700-normal.woff2',
  './manifest.json',
  './manifest-index.json',
  './manifest-card.json',   // Reference Card home-screen tile (3 Nov 2026)
  './manifest-emergency.json',   // R10 home-screen tile (3 Nov 2026)
  './manifest-satphone.json',    // R43 home-screen tile (3 Nov 2026)
  './manifest-places.json',      // R44 home-screen tile (2 Dec 2026)
  './icon-index-192.svg',
  './apple-touch-icon-index.png',   // iPhone home-screen icon (3 Nov 2026)
  './lc76-header.jpg',              // index header photo (3 Dec 2026)
  './Angola_Overland_Profile_2026-04.html',
  './Botswana_Overland_Profile_2026-04.html',
  './LC76_1HZ_Troubleshooting_Guide.html',
  './LC76_AT_Tyre_Review_R19.html',
  './LC76_Battery_Training_Guide.html',
  './LC76_Border_Crossings_Guide.html',
  './LC76_Brake_System_Guide.html',
  './LC76_Bush_Mechanics_Guide.html',
  './LC76_Comms_Navigation_Guide.html',
  './LC76_Cooling_System_Guide.html',
  './LC76_Crank_Battery_Care.html',
  './LC76_Crew_Readiness_Training_Register.html',
  './LC76_Cross_Reference_Index.html',
  './LC76_Departure_Checklist.html',
  './LC76_Drivetrain_Training_Guide.html',
  './LC76_Driving_Conditions_Guide.html',
  './LC76_Electrical_Wiring_Guide.html',
  './LC76_Emergency_Procedures_Guide.html',
  './LC76_Expedition_Operations_Plan.html',
  './LC76_Expedition_Documentation_Money_Guide.html',
  './LC76_Wheel_Tyre_Field_Procedures.html',
  './LC76_Expedition_Systems_Map.html',
  './LC76_Engine_Training.html',
  './LC76_Fire_Safety_Guide.html',
  './LC76_Fuel_Log_Analyser.html',
  './LC76_Fuel_Range_Calculator.html',
  './LC76_Fuel_System_Guide.html',
  './LC76_Health_Hygiene_Guide.html',
  './LC76_History_of_Overlanding.html',
  './LC76_History_of_the_Land_Cruiser.html',
  './LC76_How_To_Use_This_Library.html',
  './LC76_Open_Items_Dashboard.html',
  './LC76_Insurance_Medevac.html',
  './LC76_IsatPhone_Operating_Guide.html',
  './LC76_Fuse_Finder.html',     // R45 Fuse Finder (8 Dec 2026)
  './LC76_Rain_Season_Card.html', // R46 Rain Season Card (16 Dec 2026)
  './LC76_Rain_Seasons.json',    // R46 master: rain seasons by area (built into the page; kept offline too)
  './LC76_Season_Planner.html',  // R48 Season Planner, the simple one (28 Dec 2026)
  './LC76_Route_Planner.html',   // R47 Route Planner (28 Dec 2026; first called Season Planner)
  './LC76_Route_Planner_Data.json', // R47 ground types, stops and road distances the page reads
  './LC76_Places.html',          // R44 Places list (2 Dec 2026)
  './LC76_Places.json',          // R44 master list the page reads
  './LC76_Basemap.json',         // R44 offline atlas map — Natural Earth, public domain (3 Dec 2026)
  './LC76_Kalahari_Profile_2026-04.html',
  './LC76_Karoo_Winter_Loop_2026.html',
  './LC76_LiFePO4_Calculator.html',
  './LC76_LiFePO4_System_Report.html',
  './LC76_Overlanders_Manifesto.html',
  './LC76_Overlanders_Manifesto_Commentary.html',
  './LC76_Expedition_as_a_System.html',
  './LC76_Owner_Authority_Affidavit.html',
  './LC76_Packing_Optimisation_Guide.html',
  './LC76_Pre_Trip_Prep_Protocol.html',
  './LC76_Reference_Card.html',
  './LC76_Seal_Gasket_Atlas.html',
  './LC76_Security_Scams_Guide.html',
  './LC76_Service_Checklist.html',
  './LC76_Service_History.html',
  './LC76_Service_Ledger_Archive.html',
  './LC76_Service_Ledger_Current.html',
  './LC76_Build_Register.html',
  './LC76_Spares_Tools.html',
  './LC76_Suspension_Steering_Guide.html',
  './LC76_Trip_Fuel_Planner.html',
  './LC76_Turbo_Operations_Guide.html',
  './LC76_Tyre_Management_Guide.html',
  './LC76_Tyre_Pressure_Calculator.html',
  './LC76_Upgrade_Assessment.html',
  './LC76_Vehicle_Recovery_Guide.html',
  './LC76_Water_Budget_Calculator.html',
  './LC76_Water_Management_Guide.html',
  './LC76_Wildlife_Camp_Safety_Guide.html',
  './Namibia_Overland_Profile_2026-04.html',
  './Tanzania_Overland_Profile_2026-05.html',
  './Mozambique_Overland_Profile_2026-07.html',
  './Malawi_Overland_Profile_2026-07.html',
  './Zimbabwe_Overland_Profile_2026-07.html',
  './Kenya_Overland_Profile_2026-07.html',
  './Uganda_Overland_Profile_2026-12.html',
  './Rwanda_Overland_Profile_2026-12.html',
  './Zambia_Overland_Profile_2026-04.html',
  // ── Cross-origin map assets (Leaflet lib + default-view tile grids) ──
  'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css',
  'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js',
  // OSM tiles — Profile 007 (Mozambique) + Profile 008 (Malawi) default views
  'https://a.tile.openstreetmap.org/6/37/35.png',
  'https://a.tile.openstreetmap.org/6/38/34.png',
  'https://a.tile.openstreetmap.org/6/38/37.png',
  'https://a.tile.openstreetmap.org/6/39/33.png',
  'https://a.tile.openstreetmap.org/6/39/36.png',
  'https://a.tile.openstreetmap.org/7/74/73.png',
  'https://a.tile.openstreetmap.org/7/75/66.png',
  'https://a.tile.openstreetmap.org/7/75/69.png',
  'https://a.tile.openstreetmap.org/7/75/72.png',
  'https://a.tile.openstreetmap.org/7/76/68.png',
  'https://a.tile.openstreetmap.org/7/76/74.png',
  'https://a.tile.openstreetmap.org/7/77/67.png',
  'https://a.tile.openstreetmap.org/7/77/70.png',
  'https://b.tile.openstreetmap.org/6/37/33.png',
  'https://b.tile.openstreetmap.org/6/37/36.png',
  'https://b.tile.openstreetmap.org/6/38/35.png',
  'https://b.tile.openstreetmap.org/6/39/34.png',
  'https://b.tile.openstreetmap.org/6/39/37.png',
  'https://b.tile.openstreetmap.org/7/74/74.png',
  'https://b.tile.openstreetmap.org/7/75/67.png',
  'https://b.tile.openstreetmap.org/7/75/70.png',
  'https://b.tile.openstreetmap.org/7/75/73.png',
  'https://b.tile.openstreetmap.org/7/76/66.png',
  'https://b.tile.openstreetmap.org/7/76/69.png',
  'https://b.tile.openstreetmap.org/7/76/72.png',
  'https://b.tile.openstreetmap.org/7/77/68.png',
  'https://c.tile.openstreetmap.org/6/37/34.png',
  'https://c.tile.openstreetmap.org/6/37/37.png',
  'https://c.tile.openstreetmap.org/6/38/33.png',
  'https://c.tile.openstreetmap.org/6/38/36.png',
  'https://c.tile.openstreetmap.org/6/39/35.png',
  'https://c.tile.openstreetmap.org/7/74/72.png',
  'https://c.tile.openstreetmap.org/7/75/68.png',
  'https://c.tile.openstreetmap.org/7/75/74.png',
  'https://c.tile.openstreetmap.org/7/76/67.png',
  'https://c.tile.openstreetmap.org/7/76/70.png',
  'https://c.tile.openstreetmap.org/7/76/73.png',
  'https://c.tile.openstreetmap.org/7/77/66.png',
  'https://c.tile.openstreetmap.org/7/77/69.png',
  // Kenya 010 map (z6, -0.5/37.5) 3x3 OSM grid
  'https://c.tile.openstreetmap.org/6/37/31.png',
  'https://a.tile.openstreetmap.org/6/37/32.png',
  'https://b.tile.openstreetmap.org/6/37/33.png',
  'https://a.tile.openstreetmap.org/6/38/31.png',
  'https://b.tile.openstreetmap.org/6/38/32.png',
  'https://c.tile.openstreetmap.org/6/38/33.png',
  'https://b.tile.openstreetmap.org/6/39/31.png',
  'https://c.tile.openstreetmap.org/6/39/32.png',
  'https://a.tile.openstreetmap.org/6/39/33.png',
  // OSM tiles — Profile 009 (Zimbabwe) default view (x=36 column only;
  // the remaining 6 tiles at x=37/38 already appear in the 007/008 grids above)
  'https://a.tile.openstreetmap.org/6/36/33.png',
  'https://b.tile.openstreetmap.org/6/36/34.png',
  'https://c.tile.openstreetmap.org/6/36/35.png',
];

// Install: precache every file individually so one missing/renamed file
// cannot abort the whole precache (cache.addAll is all-or-nothing).
self.addEventListener('install', function (e) {
  e.waitUntil(
    caches.open(CACHE).then(function (cache) {
      return Promise.allSettled(
        PRECACHE.map(function (url) {
          // Cross-origin CDN assets (Leaflet lib, map tiles) must be requested
          // in no-cors mode — a plain cache.add() defaults to 'cors' mode for
          // absolute URLs, which fails outright against servers (tile CDNs)
          // that don't send CORS headers. no-cors yields a cacheable opaque
          // response instead, which is what the browser needs to replay an
          // <img>/<script>/<link> tag from cache.
          var isCrossOrigin = /^https?:\/\//i.test(url);
          var reqInit = isCrossOrigin
            ? { mode: 'no-cors', cache: 'reload' }
            : { cache: 'reload' };
          return cache.add(new Request(url, reqInit)).catch(function (err) {
            console.warn('[sw] precache miss:', url, err && err.message);
          });
        })
      );
    })
  );
  self.skipWaiting();
});

// Update library (added 19 Nov 2026, owner ruling): the index page's
// "Update library" button sends {type:'lc76-refresh-all'} with a
// MessageChannel port. Every PRECACHE file is fetched fresh from the network
// (bypassing the browser's HTTP cache) and written over its cached copy, so
// pages the reader has not opened since an edit are brought up to date too.
// Progress goes back on the port; a file that fails keeps its old copy.
// Library files only: the map library and map tiles (cross-origin) were
// stored at install, rarely change, and the tile servers ask users not to
// bulk-download, so this button leaves them alone.
// Six fetches at a time so a phone on a weak signal is not swamped.
self.addEventListener('message', function (e) {
  if (!e.data || e.data.type !== 'lc76-refresh-all') return;
  var port = e.ports && e.ports[0];
  if (!port) return;
  var list = PRECACHE.filter(function (u) { return !/^https?:\/\//i.test(u); });
  var total = list.length, done = 0, failed = 0, next = 0;
  e.waitUntil(caches.open(CACHE).then(function (cache) {
    function one(url) {
      var req = new Request(url, { cache: 'reload' });
      return fetch(req).then(function (resp) {
        var ok = resp && resp.status === 200 && resp.type === 'basic';
        if (!ok) { throw new Error('status ' + (resp && resp.status)); }
        return cache.put(req, resp);
      }).then(function () { done++; }, function () { failed++; })
        .then(function () {
          port.postMessage({ type: 'progress', done: done, failed: failed, total: total });
        });
    }
    function worker() {
      if (next >= total) return Promise.resolve();
      var url = list[next++];
      return one(url).then(worker);
    }
    var lanes = [];
    for (var i = 0; i < 6; i++) { lanes.push(worker()); }
    return Promise.all(lanes).then(function () {
      port.postMessage({ type: 'complete', done: done, failed: failed, total: total });
    });
  }));
});

// Activate: drop old caches.
self.addEventListener('activate', function (e) {
  e.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(
        keys.filter(function (k) { return k !== CACHE; })
            .map(function (k) { return caches.delete(k); })
      );
    }).then(function () { return self.clients.claim(); })
  );
});

// Fetch: same-origin GET, PLUS the allowlisted cross-origin CDN hosts (map
// library + tiles) via CDN_HOSTS above. Everything else cross-origin is left
// alone (this worker never touches it). Cache-first for instant offline load,
// with a background network refresh. If both cache and network fail on a
// navigation, fall back to the library index. The Places page and list are
// the exception: network-first (below).
self.addEventListener('fetch', function (e) {
  var req = e.request;
  if (req.method !== 'GET') return;
  var url = new URL(req.url);
  var sameOrigin = (url.origin === self.location.origin);
  var isAllowedCdn = CDN_HOSTS.indexOf(url.hostname) !== -1;
  if (!sameOrigin && !isAllowedCdn) return;

  // The Places list (R44) is NETWORK-FIRST: online, it always shows the
  // latest list and page; offline, the cached copy (owner, 2 Dec 2026).
  // The Season Planner (R48) and Route Planner (R47) the same way: a phone kept showing an older copy (28 Dec 2026).
  if (sameOrigin && (/\/LC76_Places\.(json|html)$/.test(url.pathname) || /\/LC76_(Season_Planner|Route_Planner|Route_Planner_Data|Rain_Seasons)\.(json|html)$/.test(url.pathname))) {
    e.respondWith(
      caches.open(CACHE).then(function (cache) {
        // The saved copy: used when offline, on a bad answer, or when the
        // network takes longer than 6 seconds (a weak signal in the field).
        function saved() {
          return cache.match(req, { ignoreSearch: true }).then(function (c) {
            if (c) { return c; }
            if (req.mode === 'navigate') { return cache.match('./index.html'); }
            return new Response('', { status: 504, statusText: 'Offline' });
          });
        }
        var net = fetch(req.url, { cache: 'no-cache', credentials: 'same-origin' }).then(function (resp) {
          if (resp && resp.ok && resp.type === 'basic') { cache.put(req, resp.clone()); return resp; }
          throw new Error('not ok');
        });
        var timer = new Promise(function (resolve, reject) { setTimeout(function () { reject(new Error('slow')); }, 6000); });
        return Promise.race([net, timer]).catch(saved);
      })
    );
    return;
  }

  e.respondWith(
    caches.open(CACHE).then(function (cache) {
      return cache.match(req).then(function (cached) {
        var network = fetch(req).then(function (resp) {
          // Same-origin: only cache clean 200/basic responses (unchanged
          // behaviour). Cross-origin CDN: these arrive opaque (status 0,
          // unreadable) because the browser fetches them in no-cors mode —
          // opaque responses are still valid to cache and replay, we just
          // can't verify their status code, so accept type 'opaque' too.
          var cacheable = (resp && resp.status === 200 && resp.type === 'basic')
                        || (resp && resp.type === 'opaque');
          if (cacheable) {
            cache.put(req, resp.clone());
          }
          return resp;
        }).catch(function () { return null; });

        // Serve cache immediately if present; otherwise wait for network.
        if (cached) { return cached; }
        return network.then(function (resp) {
          if (resp) { return resp; }
          if (req.mode === 'navigate') { return cache.match('./index.html'); }
          return new Response('', { status: 504, statusText: 'Offline' });
        });
      });
    })
  );
});
