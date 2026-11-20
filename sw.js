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

/* El número de versión lo escribe el servidor al servir este fichero (sustituye
   __VERSION__). Así, cada vez que cambia la versión cambia este fichero, el
   navegador reinstala el service worker y Renueva la caché. Si el fichero no
   cambiara nunca, los navegadores seguirían sirviendo el JavaScript antiguo
   aunque el servidor ya tenga el nuevo: que es exactamente lo que pasaba. */
const VERSION = '__VERSION__';
/* Las URLs llevan el MISMO ?v=__VERSION__ que usan index.html y los imports
   de app.js: la caché guarda lo que la página pide. Sin el parámetro, en
   modo offline el navegador pediría «i18n.js?v=0.22.xx», no encontraría
   nada y la app arrancaría con los textos sin traducir (o no arrancaría). */
const ESQUELETO = [
  './',
  './index.html',
  './css/soundds.css?v=__VERSION__',
  './css/acceso.css?v=__VERSION__',
  './css/experience.css?v=__VERSION__',
  './css/escritorio.css?v=__VERSION__',
  './js/app.js?v=__VERSION__',
  './js/i18n.js?v=__VERSION__',
  './js/offline.js?v=__VERSION__',
  './lab/SoundDSPlayer.js?v=__VERSION__',
  './manifest.webmanifest?v=__VERSION__',
  './img/favicon.png?v=__VERSION__',
  './img/icono-192.png?v=__VERSION__',
  './img/icono-512.png?v=__VERSION__',
  './img/icono-maskable.png?v=__VERSION__',
  './img/sin-caratula.svg',
  './img/onda-logo.gif?v=__VERSION__',
  './img/experience/estudio.jpg',
  './img/experience/deporte.jpg',
  './img/experience/viaje.jpg',
  './img/experience/relax.jpg',
  './img/experience/fiesta.jpg',
  './img/experience/concentracion.jpg'
];

const NO_CACHear = (pathname) =>
  pathname.startsWith('/api/') ||
  pathname.startsWith('/datos/') ||
  pathname.startsWith('/musica/') ||
  /* sw.js tiene que salir SIEMPRE de la red: si se guarda en la caché, el
     navegador pide la versión nueva y este mismo service worker le responde
     con la vieja, así que nunca se entera de que hay una versión nueva y
     sigue sirviendo el JavaScript antiguo. */
  pathname === '/sw.js' ||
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
