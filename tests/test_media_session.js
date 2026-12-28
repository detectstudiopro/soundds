/* Prueba REAL de los controles multimedia (pantalla de bloqueo y coche).

   Extrae `publicarMediaSession` de js/app.js y la EJECUTA contra un
   `navigator.mediaSession` de mentira que apunta qué acciones se registran.
   Comprueba las que necesita Android (stop, seekto) y las de iOS.

   Uso: node tests/test_media_session.js   (desde la raíz de soundds/) */

'use strict';
const fs = require('fs');
const path = require('path');
const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'UTF8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

function montar(pref, juegoPrevio, veces) {
  veces = veces || 0;            // publicaciones extra en la MISMA sesión
  const caja = { acciones: [], metas: [], estado: 'none', posicion: null };
  const sandbox = {
    _caja: caja,
    console: console,
    navigator: {
      mediaSession: {
        set metadata(v) { caja.metas.push(v); },
        get metadata() { return caja.metas[caja.metas.length - 1]; },
        set playbackState(v) { caja.estado = v; },
        get playbackState() { return caja.estado; },
        /* `null` es borrar el handler (el caso de los ±10 s): se apunta como
           «borrado» para poder comprobarlo. */
        setActionHandler: function (n, h) {
          caja.acciones.push(h === null ? n + ':borrado' : n);
        },
        setPositionState: function (p) { caja.posicion = p; }
      }
    },
    MediaMetadata: function (d) { Object.assign(this, d); },
    usuario: pref ? { pref: { bloqueo: pref } } : null,
    audio: { duration: 200, currentTime: 30 },
    duracionSesionReal: function(c){ return (c&&c.duracion)||200; },
    player: { resume: function () {} },
    pausarYGuardar: function () {},
    pararSonido: function () {},
    saltar: function () {},
    anterior: function () {},
    siguiente: function () {},
    obraMediaSession: function () { return []; },
    t: function (c) { return c; },
    /* La notificación la manda el service worker: aquí no hay, y no pasa
       nada. Si no está definida, cada publicación de sesión petaría. */
    notifMostrar: function () { sandbox._notifs = (sandbox._notifs || 0) + 1; },
    notifListaActual: ''
  };
  const i = APP.indexOf('function publicarMediaSession(c')  >= 0
          ? APP.indexOf('function publicarMediaSession(c')
          : APP.indexOf('function publicarMediaSession(');
  if (i < 0) { console.error('no encuentro publicarMediaSession'); process.exit(2); }
  const j = APP.indexOf('\n}\n', i) + 3;
  const src = APP.slice(i, j);
  /* `juegoPrevio` simula una sesión que en versiones anteriores dejó los
     ±10 s registrados (`_juego === 'saltos'`): hay que borrarlos una vez.
     Incidencia iOS del 29/11/2026: ver index.html, opción «perfil-bloqueo». */
  const llamada = (juegoPrevio
                   ? 'publicarMediaSession._juego = "' + juegoPrevio + '"; '
                   : '')
    + 'publicarMediaSession({ titulo: "Tema A", artista: "Artista A", album: "Disco" }); '
      .repeat(veces + 1);
  const devuelta = 'return this._caja;';
  const fn = new Function('with (this) { ' + src + llamada + devuelta + ' }');
  return fn.call(sandbox);
}

console.log('controles del sistema (por omisión: canciones):');
const r = montar(null);
const tiene = function (n) { return r.acciones.indexOf(n) >= 0; };
comprueba('play', tiene('play'), r.acciones.join(','));
comprueba('pause', tiene('pause'), r.acciones.join(','));
comprueba('stop (Android Auto / bloqueo Android)', tiene('stop'), r.acciones.join(','));
comprueba('seekto (barra del coche)', tiene('seekto'), r.acciones.join(','));
comprueba('nexttrack', tiene('nexttrack'), r.acciones.join(','));
comprueba('previoustrack', tiene('previoustrack'), r.acciones.join(','));
comprueba('por omisión NO manda los ±10 s',
          !tiene('seekbackward') && !tiene('seekforward'), r.acciones.join(','));
comprueba('marca el estado como playing', r.estado === 'playing', r.estado);
comprueba('publica título y artista',
          r.metas.length && r.metas[0].title === 'Tema A' && r.metas[0].artist === 'Artista A',
          JSON.stringify(r.metas));
comprueba('publica la posición (duración y dónde estamos)',
          r.posicion && r.posicion.duration === 200 &&
          Math.abs(r.posicion.position - 30) < 1, JSON.stringify(r.posicion));
/* La notificación extra cuelga de la misma publicación: si el ajuste está en
   «No» (por omisión) no debe pedir nada al service worker. */
comprueba('la notificación extra no se muestra si no se pide',
          (r._notifs || 0) === 0, String(r._notifs));

console.log('\nsesión anterior con ±10 s (se borran UNA vez):');
/* En versiones anteriores la preferencia «saltos» registraba
   seekbackward/seekforward y iOS se quedaba con ese juego de botones
   (incidencia 29/11/2026). El ajuste ya no existe, pero si la sesión
   anterior los dejó puestos, hay que borrarlos. `juegoPrevio` simula
   esa sesión vieja. */
const r2 = montar(null, 'saltos');
const borro = function (n) { return r2.acciones.indexOf(n + ':borrado') >= 0; };
comprueba('borra seekbackward/seekforward viejos',
          borro('seekbackward') && borro('seekforward'), r2.acciones.join(','));
comprueba('y deja las canciones puestas',
          r2.acciones.indexOf('nexttrack') >= 0 &&
          r2.acciones.indexOf('previoustrack') >= 0, r2.acciones.join(','));
/* Y una segunda publicación en la MISMA sesión no vuelve a tocarlos (ya
   están borrados: `_juego` ya vale «canciones»). */
const r3 = montar(null, 'saltos', 1);
const borrados = function (n) {
  return r3.acciones.filter(x => x === n + ':borrado').length;
};
comprueba('la segunda vez ya no hay nada que borrar',
          borrados('seekbackward') === 1 && borrados('seekforward') === 1,
          r3.acciones.join(','));

console.log('\n' + (fallos === 0 ? 'OK los controles multimedia' : fallos + ' FALLOS'));
process.exit(fallos === 0 ? 0 : 1);
