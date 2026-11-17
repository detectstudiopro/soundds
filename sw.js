/* SoundDS — service worker.
 *
 * Estrategia:
 *   - Navegación (HTML): red primero, caché solo si no hay red. Así una
 *     actualización se ve siempre sin depender de la versión cacheada.
 *   - Estáticos (css/js/img/manifest): caché primero, que es lo que hace
 *     que la PWA arranque sin red.
 *   - NUNCA se cachea /api/ ni /datos/: ahí viven la sesión, los usuarios y
 *     la biblioteca. Cachearlos dejaría una sesión vieja pegada al navegador
 *     y haría imposible entrar o salir.
 *   - EL AUDIO NO se cachea aquí: se gestiona con la Cache API desde el
 *     módulo de descargas offline, que es quien sabe qué canciones ha bajado
 *     el usuario y cuánto espacio ocupan. Cachear música a ciegas llenaría
 *     el disco del móvil sin que el usuario lo pida. */

const VERSION = 'soundds-0.22.7';
const ESQUELETO = [
  './',
  './index.html',
  './css/soundds.css',
  './css/acceso.css',
  './js/app.js',
  './js/i18n.js',
  './lab/SoundDSPlayer.js',
  './manifest.webmanifest',
  './img/favicon.png',
  './img/icono-192.png',
  './img/icono-512.png',
  './img/sin-caratula.svg'
];

const NO_CACHear = (pathname) =>
  pathname.startsWith('/api/') ||
  pathname.startsWith('/datos/') ||
  pathname.startsWith('/musica/') ||
  /\.(mp3|m4a|ogg|wav|flac)$/i.test(pathname);

self.addEventListener('install', (e) => {
  e.waitUntil(
    caches.open(VERSION)
      .then(c => Promise.all(
        // «cache: reload» es IMPRESCINDIBLE: sin él la petición pasa por el
        // service worker viejo, que responde con la copia anterior, y la
        // caché nueva se queda con los ficheros de siempre (traducciones
        // antiguas incluidas) hasta que el usuario la borre a mano.
        ESQUELETO.map(u => c.add(new Request(u, { cache: 'reload' }))
                          .catch(() => null))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then(ks => Promise.all(ks.filter(k => k !== VERSION).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (url.origin !== location.origin) return;
  if (e.request.method !== 'GET') return;
  if (NO_CACHear(url.pathname)) return;

  const esNavegacion = e.request.mode === 'navigate';

  /* Navegación: red primero, para no enseñar una app vieja. */
  if (esNavegacion) {
    e.respondWith(
      fetch(e.request)
        .then(res => {
          if (res && res.ok) {
            const clon = res.clone();
            caches.open(VERSION).then(c => c.put('./index.html', clon));
          }
          return res;
        })
        .catch(() => caches.match('./index.html'))
    );
    return;
  }

  /* Estáticos: caché primero, red después. */
  e.respondWith(
    caches.match(e.request).then(hit => hit || fetch(e.request).then(res => {
      if (res && res.ok) {
        const clon = res.clone();
        caches.open(VERSION).then(c => c.put(e.request, clon));
      }
      return res;
    }))
  );
});
