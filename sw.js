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
/* Revisión de la caché: se cambia A MANO, y solo cuando hay que vaciar la
   caché a la fuerza SIN haber subido todavía una versión nueva — p. ej. un
   fichero cacheado estaba roto (29/11/2026: un `import` malo dejaba app.js
   entero sin ejecutar y nadie podía entrar) mientras el servidor ya servía
   el bueno. Como VERSION lo escribe el servidor al arrancar, hasta el
   reinicio seguiría valiendo la versión vieja; con esta revisión el
   navegador reinstala el worker, borra la caché anterior y vuelve a bajar el
   esqueleto desde la red. */
const REV = 'r13';
const CACHE = VERSION + '.' + REV;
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
  /* El visor del «año musical» y su motor de escenas: tienen que
     estar en el esqueleto o sin conexión se abre sin fondo. */
  './js/wrapped.js?v=__VERSION__',
  /* v3: el sistema visual nuevo y la portada de Inicio (06/12/2026). */
  './css/v3.css?v=__VERSION__',
  './js/inicio-v3.js?v=__VERSION__',
  './js/buscar-v3.js?v=__VERSION__',
  './js/biblioteca-v3.js?v=__VERSION__',
  './js/resumen-v3.js?v=__VERSION__',
  './js/podcasts-v3.js?v=__VERSION__',
  './js/cielo.js?v=__VERSION__',
  './js/color-portada.js?v=__VERSION__',
  './js/medir-tempo.js?v=__VERSION__',
  './css/temas.css?v=__VERSION__',
  './js/wrapped-video.js?v=__VERSION__',
  './js/wrapped-gl.js?v=__VERSION__',
  './manifest.webmanifest?v=__VERSION__',
  './img/favicon.png?v=__VERSION__',
  './img/icono-192.png?v=__VERSION__',
  './img/icono-512.png?v=__VERSION__',
  './img/icono-maskable.png?v=__VERSION__',
  './img/sin-caratula.svg',
  /* La letra de la etiqueta del cassette, para que se vea también sin
     conexión (va incrustada en fonts/). */
  './fonts/Caveat-etiqueta.ttf',
  './img/cinta-bob.svg',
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
  pathname.startsWith('/vistes/') ||
  pathname === '/sw.js' ||
  /\.(mp3|m4a|ogg|wav|flac)$/i.test(pathname);

self.addEventListener('install', (e) => {
  e.waitUntil(
    caches.open(CACHE)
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
      .then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (url.origin !== location.origin) return;
  if (e.request.method !== 'GET') return;
  if (NO_CACHear(url.pathname)) return;

  const esNavegacion = e.request.mode === 'navigate';

  /* PRUEBA del 29/11/2026: las navegaciones (abrir la app) las maneja el
     navegador, NO el service worker. En el iPhone de Albert el
     minirreproductor de la pantalla de bloqueo abría otro sitio en lugar de
     SoundDS, y esta es la última pieza nuestra que puede tocar el arranque
     de la página. Los estáticos (css, js, imágenes) siguen yendo por la
     caché para que arranque sin conexión. */
  if (esNavegacion) return;

  if (esNavegacion) {
    e.respondWith(
      fetch(e.request)
        .then(res => {
          if (res && res.ok) {
            const clon = res.clone();
            caches.open(CACHE).then(c => c.put('./index.html', clon));
          }
          return res;
        })
        .catch(() => caches.match('./index.html'))
    );
    return;
  }

  /* El CÓDIGO (.js y .css) va por RED primero y la caché es solo el
     respaldo sin conexión. Con «caché primero» pasaba algo muy cabrón: la
     URL lleva la versión (?v=2.1.58), pero el service worker tenía guardada
     la copia vieja de esta misma URL y la seguía sirviendo PARA SIEMPRE, así
     que los arreglos nuevos no llegaban a nadie (Albert, 07/12/2026: la
     versión se quedaba en «v—»). Las imágenes siguen yendo por caché: pesan
     mucho y no cambian casi nunca. */
  const esCodigo = /\.(js|css)$/i.test(url.pathname);

  if (esCodigo) {
    e.respondWith(
      fetch(e.request).then(res => {
        if (res && res.ok) {
          const clon = res.clone();
          caches.open(CACHE).then(c => c.put(e.request, clon));
        }
        return res;
      }).catch(() => caches.match(e.request))
    );
    return;
  }

  /* Estáticos (imágenes, fuentes…): caché primero, red después. */
  e.respondWith(
    caches.match(e.request).then(hit => hit || fetch(e.request).then(res => {
      if (res && res.ok) {
        const clon = res.clone();
        caches.open(CACHE).then(c => c.put(e.request, clon));
      }
      return res;
    }))
  );
});

/* ============================================================
   CONTROLES EN LA NOTIFICACIÓN (favorito, DJ, siguiente)
   ============================================================
   Los botones de una notificación solo funcionan si la crea el service
   worker: desde la página no hay quién los reciba. La página manda un
   mensaje con lo que suena, el service worker pinta la notificación, y al
   pulsar un botón le devuelve la acción a la página abierta, que es la que
   sabe qué canción está sonando y qué hacer con ella.

   Nada de esto se muestra si la persona no activa los controles extra en su
   Configuración: aquí no se pide permiso a nadie sin que lo pida. */
const NOTIF_TAG = 'soundds-controles';

self.addEventListener('message', (e) => {
  const d = e.data || {};
  if (d.tipo === 'notificacion-mostrar') {
    const c = d.cancion || {};
    self.registration.showNotification(c.titulo || 'SoundDS', {
      tag: NOTIF_TAG,
      renotify: false,
      silent: true,
      body: [c.artista, c.lista].filter(Boolean).join(' · '),
      icon: d.icono || './img/icono-192.png?v=__VERSION__',
      badge: './img/icono-maskable.png?v=__VERSION__',
      actions: [
        { action: 'favorito', title: d.textos.favorito || 'Favorito' },
        { action: 'dj', title: d.textos.dj || 'DJ' },
        { action: 'siguiente', title: d.textos.siguiente || 'Siguiente' }
      ],
      data: { cancion: c.id || '' },
      timestamp: 0
    });
  }
  if (d.tipo === 'traer-al-frente') {
    /* Incidencia del 29/11/2026: al tocar el TÍTULO de la canción en el
       minirreproductor de la Isla Dinámica o de la pantalla de bloqueo, iOS
       abre la PWA de SoundDS pero a veces deja POR DELANTE otra app que la
       persona tiene instalada (en el iPhone de Albert, Home Assistant). La
       página arranca por detrás y parece que «se ha ido a otro sitio».

       Aquí se le pide al sistema que ponga SoundDS delante en cuanto arranca.
       Solo se hace cuando lo pide la propia app al arrancar, y solo si hay
       una ventana de SoundDS abierta: si no la hay, no hay nada que traer.
       Si el sistema no deja, no pasa nada: se ignora en silencio. */
    self.clients.matchAll({ type: 'window', includeUncontrolled: true })
      .then(function (clientes) {
        const nuestra = clientes.find(function (c) {
          try {
            return new URL(c.url).origin === location.origin
                   && new URL(c.url).pathname.indexOf('index.html') >= 0;
          } catch (e) { return false; }
        });
        if (nuestra) return nuestra.focus().catch(function () {});
      })
      .catch(function () {});
  }
  if (d.tipo === 'notificacion-quitar') {
    self.registration.getNotifications({ tag: NOTIF_TAG })
      .then(ns => ns.forEach(n => n.close()));
  }
});

self.addEventListener('notificationclick', (e) => {
  e.notification.close();
  e.waitUntil((async () => {
    const accion = e.action || 'abrir';
    const clientes = await self.clients.matchAll({ type: 'window',
                                                   includeUncontrolled: true });
    const visible = clientes.find(c => c.visibilityState === 'visible');
    const destino = visible || clientes[0];
    if (!destino) {
      /* No hay ninguna ventana abierta: se abre la app y ya está. La dirección
         es la MISMA que la del manifiesto (start_url): si se abriera «./»
         (la raíz) el sistema la vería como otra app distinta y abriría una
         ventana nueva en lugar de la que suena — que es justo lo que hacía
         que la canción se cortara al tocar el minirreproductor (29/11/2026). */
      return self.clients.openWindow('./index.html');
    }
    if (accion === 'abrir') {
      destino.focus();
      return;
    }
    destino.postMessage({ tipo: 'notificacion-accion', accion });
    destino.focus();
  })());
});
