/* SoundDS — FLIGHT RECORDER (registrador de diagnóstico TEMPORAL).
 *
 * Incidencia a instrumentar (iPhone 17 Pro, 29/11/2026): con la PWA instalada,
 * al pulsar el TÍTULO de la canción en el reproductor de la Isla Dinámica se
 * abre OTRO contexto web a pantalla completa (Home Assistant) en lugar de
 * volver a SoundDS, y al cerrarlo se corta la música. Desde Safari ese mismo
 * gesto funciona bien.
 *
 * Este fichero SOLO OBSERVA. No sustituye ni modifica:
 *   · el motor de reproducción ni los elementos de audio;
 *   · los controles de Media Session (los envuelve para ver CUÁNDO los llama
 *     el sistema, pero el manejador original se ejecuta igual);
 *   · la navegación, el manifiesto ni el service worker.
 *
 * QUÉ GUARDA (marca de tiempo + nombre de evento + un par de datos):
 *   arranque, visibilidad, foco, pagehide/pageshow/freeze/resume,
 *   cambios de URL (solo ruta, nunca consulta ni fragmento), estado del
 *   documento, eventos del elemento de audio, llamadas del sistema a los
 *   manejadores de Media Session, estado y metadatos de la sesión, service
 *   worker y errores de JavaScript.
 *
 * QUÉ NO PUEDE VER JavaScript (documentado en el informe):
 *   · el toque nativo sobre la Isla Dinámica o el reproductor del sistema
 *     (gesto del sistema: no llega ningún evento a la página);
 *   · qué aplicación decide abrir iOS ni por qué;
 *   · cualquier cosa mientras la página está congelada (no corre JS).
 *
 * PRIVACIDAD: solo se activa para las cuentas de USUARIOS (o con ?diag=1).
 * No se guardan contraseñas, cookies, tokens ni credenciales. De la URL solo
 * se anota la ruta, nunca la consulta ni el fragmento (donde could ir un
 * token de acceso).
 *
 * RECUPERACIÓN: cada evento se guarda en localStorage (sobrevive a recargas y
 * a que iOS cierre la página) y se envía al servidor con sendBeacon a /diag;
 * el servidor lo apunta en su log, que se descarga por SFTP. Los eventos que
 * quedaron sin enviar se reenvían al abrir la app la próxima vez.
 */
(function () {
  'use strict';

  var USUARIOS = ['albert'];          /* sesiones a instrumentar            */
  var CLAVE_LOCAL = 'sds-diag';       /* localStorage: cronología           */
  var CLAVE_ENVIADO = 'sds-diag-enviado';
  var MAX_EVENTOS = 800;               /* techo de la cronología            */
  var URL_DIAG = '/diag';              /* el servidor la apunta en su log   */

  var activo = false;
  var seq = 0;                          /* número de evento (para reenvíos)  */
  var pill = null;

  function ahora() { return Date.now(); }

  function rutaSegura() {
    try { return String(location.pathname || '/'); } catch (e) { return '/'; }
  }

  function modoVisual() {
    var m = 'navegador';
    try {
      if (window.matchMedia) {
        if (window.matchMedia('(display-mode: standalone)').matches) m = 'standalone';
        else if (window.matchMedia('(display-mode: fullscreen)').matches) m = 'fullscreen';
        else if (window.matchMedia('(display-mode: minimal-ui)').matches) m = 'minimal-ui';
      }
      if (m === 'navegador' && window.navigator && window.navigator.standalone) m = 'standalone';
    } catch (e) {}
    return m;
  }

  /* ---- almacenamiento: la cronología sobrevive a recargas y cierres ---- */
  function leerLog() {
    try {
      var crudo = localStorage.getItem(CLAVE_LOCAL);
      var lista = crudo ? JSON.parse(crudo) : [];
      return Array.isArray(lista) ? lista : [];
    } catch (e) { return []; }
  }

  function guardarLog(lista) {
    try {
      if (lista.length > MAX_EVENTOS) lista = lista.slice(lista.length - MAX_EVENTOS);
      localStorage.setItem(CLAVE_LOCAL, JSON.stringify(lista));
    } catch (e) {}
  }

  function enviar(nombre, datos) {
    var linea = { n: ++seq, t: ahora(), e: nombre, d: datos || null };
    var lista = leerLog();
    lista.push(linea);
    guardarLog(lista);
    pintar();
    /* Al servidor: así se puede bajar la cronología por SFTP aunque iOS
       congele o cierre la página. sendBeacon sobrevive a la descarga. */
    try {
      var q = 'e=' + encodeURIComponent(nombre) +
              '&t=' + linea.t + '&i=' + linea.n +
              (datos ? '&d=' + encodeURIComponent(String(datos).slice(0, 120)) : '');
      var ok = navigator.sendBeacon ? navigator.sendBeacon(URL_DIAG + '?' + q)
                                    : false;
      if (ok) {
        try { localStorage.setItem(CLAVE_ENVIADO, String(linea.n)); } catch (e) {}
      }
    } catch (e) {}
  }

  /* Reenvía lo que no llegó al servidor (página congelada, beacon fallido). */
  function reenviarPendientes() {
    try {
      var enviado = parseInt(localStorage.getItem(CLAVE_ENVIADO) || '0', 10) || 0;
      var lista = leerLog();
      var pendientes = lista.filter(function (l) { return l.n > enviado; });
      pendientes.slice(-200).forEach(function (l) {
        var q = 'e=' + encodeURIComponent(l.e) + '&t=' + l.t + '&i=' + l.n +
                (l.d ? '&d=' + encodeURIComponent(String(l.d).slice(0, 120)) : '');
        if (navigator.sendBeacon) navigator.sendBeacon(URL_DIAG + '?' + q);
      });
    } catch (e) {}
  }

  /* ---- observadores: escuchan, nunca cambian el comportamiento ---- */
  function observar() {
    var audio = document.getElementById('audio');

    /* 1) Visibilidad: si al abrirse el otro contexto la nuestra se esconde. */
    document.addEventListener('visibilitychange', function () {
      enviar('visibilidad', document.visibilityState);
    });

    /* 2) Ciclo de vida de la página: congelación y reanudación de iOS. */
    window.addEventListener('pagehide', function (ev) {
      enviar('pagehide', ev.persisted ? 'persisted' : 'no-persisted');
    });
    window.addEventListener('pageshow', function (ev) {
      enviar('pageshow', ev.persisted ? 'persisted' : 'no-persisted');
    });
    window.addEventListener('freeze', function () { enviar('freeze'); });
    window.addEventListener('resume', function () { enviar('resume'); });
    window.addEventListener('focus', function () { enviar('foco', 'si'); });
    window.addEventListener('blur', function () { enviar('foco', 'no'); });
    window.addEventListener('beforeunload', function () { enviar('beforeunload'); });

    /* 3) Navegación dentro de la app: solo la ruta, nunca la consulta. */
    ['pushState', 'replaceState'].forEach(function (m) {
      var original = history[m];
      if (typeof original !== 'function') return;
      history[m] = function () {
        var antes = rutaSegura();
        var res = original.apply(this, arguments);
        try { enviar('url:' + m, antes + '->' + rutaSegura()); } catch (e) {}
        return res;
      };
    });
    window.addEventListener('popstate', function () { enviar('url:popstate', rutaSegura()); });
    window.addEventListener('hashchange', function () { enviar('url:hashchange', rutaSegura()); });

    /* 4) Estado del sonido de verdad: quién lo para y en qué estado queda. */
    if (audio) {
      ['play', 'pause', 'playing', 'waiting', 'stalled', 'ended', 'error',
       'abort', 'seeking', 'seeked', 'durationchange', 'loadedmetadata',
       'ratechange', 'emptied', 'canplay', 'suspend', 'loadstart'].forEach(function (tipo) {
        audio.addEventListener(tipo, function () {
          var d;
          try {
            d = 'pausado=' + (audio.paused ? 1 : 0) + ' t=' + Math.round(audio.currentTime || 0) +
                ' listo=' + (audio.readyState || 0) + ' red=' + (audio.networkState || 0) +
                ' err=' + (audio.error ? audio.error.code : '-');
          } catch (e) { d = '?'; }
          enviar('audio:' + tipo, d);
        });
      });
      /* El reloj: para ver si la canción sigue avanzando mientras tanto. */
      setInterval(function () {
        try {
          enviar('audio:reloj', 'pausado=' + (audio.paused ? 1 : 0) +
                ' t=' + Math.round(audio.currentTime || 0));
        } catch (e) {}
      }, 5000);
    }

    /* 5) Media Session: cuándo llama el SISTEMA a nuestros manejadores y en
          qué estado queda la sesión. El manejador original se ejecuta igual:
          solo se apunta la llamada, no se cambia. */
    if (navigator.mediaSession && typeof navigator.mediaSession.setActionHandler === 'function') {
      var propio = navigator.mediaSession.setActionHandler;
      navigator.mediaSession.setActionHandler = function (accion, manejador) {
        if (typeof manejador === 'function') {
          var envuelto = function (d) {
            enviar('sesion:llamada', accion +
                  (d && typeof d.seekTime === 'number' ? '@' + d.seekTime : ''));
            return manejador.apply(this, arguments);
          };
          return propio.call(navigator.mediaSession, accion, envuelto);
        }
        return propio.call(navigator.mediaSession, accion, manejador);
      };
      /* Estado publicitado y metadatos: ¿los conserva iOS o los pierde? */
      var metaAntes = null;
      setInterval(function () {
        try {
          enviar('sesion:estado', navigator.mediaSession.playbackState || '?');
          var m = navigator.mediaSession.metadata;
          var tit = m && m.title ? String(m.title).slice(0, 40) : null;
          if (tit !== metaAntes) { metaAntes = tit; enviar('sesion:metadata', tit || '(ninguno)'); }
        } catch (e) {}
      }, 3000);
    }

    /* 6) Service worker: ¿sigue al mando de la página? */
    if (navigator.serviceWorker) {
      navigator.serviceWorker.addEventListener('controllerchange', function () {
        enviar('sw:controller', navigator.serviceWorker.controller ? 'si' : 'no');
      });
      navigator.serviceWorker.addEventListener('message', function (ev) {
        var t = (ev && ev.data && ev.data.tipo) || 'mensaje';
        enviar('sw:mensaje', String(t).slice(0, 40));
      });
      try {
        navigator.serviceWorker.getRegistration().then(function (reg) {
          if (reg && reg.active) enviar('sw:activo', reg.active.scriptURL.slice(-30));
        }).catch(function () {});
      } catch (e) {}
    }

    /* 7) Errores de JavaScript: por si algo petaba en ese momento. */
    window.addEventListener('error', function (ev) {
      enviar('js:error', String(ev.message || ev).slice(0, 90));
    });
    window.addEventListener('unhandledrejection', function () {
      enviar('js:promesa');
    });
  }

  /* ---- panel mínimo para leer la cronología a mano si hace falta ---- */
  function pintar() {
    if (!pill) return;
    var lista = leerLog();
    pill.textContent = 'DIAG ' + lista.length;
    pill.setAttribute('title', 'Pulsa para ver el registro');
  }

  function montarPanel() {
    pill = document.createElement('div');
    pill.textContent = 'DIAG';
    pill.style.cssText = 'position:fixed;right:8px;bottom:96px;z-index:99999;' +
      'background:#0b0b14;color:#9fe;border:1px solid #335;border-radius:10px;' +
      'padding:4px 8px;font:11px/1.2 -apple-system,system-ui,sans-serif;' +
      'opacity:.85;cursor:pointer;user-select:none';
    pill.addEventListener('click', function () {
      var lista = leerLog();
      var caja = document.getElementById('sds-diag-ver');
      if (caja) { caja.remove(); return; }
      caja = document.createElement('pre');
      caja.id = 'sds-diag-ver';
      caja.style.cssText = 'position:fixed;left:6px;right:6px;top:60px;bottom:120px;' +
        'z-index:100000;overflow:auto;background:#000d;color:#9fe;border:1px solid #335;' +
        'border-radius:10px;padding:8px;font:10px/1.35 ui-monospace,monospace;' +
        'white-space:pre-wrap;margin:0';
      var txt = lista.slice(-400).map(function (l) {
        var f = new Date(l.t);
        var h = ('0' + f.getHours()).slice(-2) + ':' + ('0' + f.getMinutes()).slice(-2) +
                ':' + ('0' + f.getSeconds()).slice(-2) + '.' + ('00' + f.getMilliseconds()).slice(-3);
        return h + '  #' + l.n + '  ' + l.e + (l.d ? '  ' + l.d : '');
      }).join('\n');
      caja.textContent = txt || '(sin eventos)';
      document.body.appendChild(caja);
    });
    document.body.appendChild(pill);
  }

  /* ---- arranque: decidir si esta sesión se instrumenta ---- */
  function arrancar() {
    var forzado = false;
    try {
      var q = new URLSearchParams(location.search);
      if (q.get('diag') === '1') forzado = true;
      if (q.get('diag') === '0' || localStorage.getItem('sds-diag-off') === '1') {
        return;                                   /* apagado a mano */
      }
    } catch (e) {}

    /* Incidencia 29/11/2026: al pulsar el título de la canción en el
       minirreproductor la PWA se recargaba entera y no se sabía QUIÉN la
       abría. Estas tres cosas lo dicen, y ninguna más:
         · tipo   → 'navigate' la abrió una ventana nueva (el sistema);
                    'reload' la recargó la propia página; 'back_forward',
                    un volver atrás.
         · ref    → qué página nos mandó (solo servidor y ruta: nunca la
                    consulta ni el fragmento, igual que el resto).
         · host   → en qué dominio estábamos, para confirmar que es SoundDS.
       SOLO MIRA: no sustituye ni altera nada del arranque. */
    function comoAbrimos() {
      var tipo = '?', ref = '(ninguno)';
      try {
        var nav = (window.performance && performance.getEntriesByType)
          ? performance.getEntriesByType('navigation')[0] : null;
        if (nav && nav.type) tipo = nav.type;
      } catch (e) {}
      try {
        if (document.referrer) {
          var u = new URL(document.referrer);
          ref = u.host + u.pathname;
        }
      } catch (e) {}
      return ' tipo=' + tipo + ' ref=' + ref + ' host=' + location.host;
    }

    function empezar(porUsuario) {
      activo = true;
      enviar('arranque', 'modo=' + modoVisual() + ' ruta=' + rutaSegura() +
            ' por=' + porUsuario + ' sw=' + (navigator.serviceWorker &&
            navigator.serviceWorker.controller ? 'si' : 'no') + comoAbrimos());
      observar();
      reenviarPendientes();
      montarPanel();
      pintar();
      /* Al irse, lo último se manda también: es justo lo que interesa. */
      window.addEventListener('pagehide', function () { reenviarPendientes(); });
    }

    if (forzado) { empezar('url'); return; }

    /* Solo se instrumenta la sesión indicada: ni una línea de otras personas. */
    fetch('/api/estado').then(function (r) { return r.json(); }).then(function (e) {
      if (e && e.conectado && USUARIOS.indexOf(e.usuario) >= 0) empezar('usuario');
    }).catch(function () {});
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', arrancar);
  } else {
    arrancar();
  }
})();