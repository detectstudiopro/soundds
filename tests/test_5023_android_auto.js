/* Android Auto (Albert 01/01/2027, foto; Estela 24/12/2026):
   1) La tarjeta del coche enseñaba «−10/+10» en vez de anterior/siguiente.
   2) Sonaba una lista, se buscaba otra canción, sonaba la nueva
      («Tramuntana») pero la tarjeta se quedaba con la anterior
      («Confia en mi»).

   Extrae `publicarMediaSession`, el listener «playing» y
   `radPublicarSesion` de js/app.js y los EJECUTA contra un
   navigator.mediaSession de mentira, en Android y en iPhone.

   Uso: node tests/test_5023_android_auto.js */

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

function extraer(inicio, fin) {
  const i = APP.indexOf(inicio);
  if (i < 0) { console.error('no encuentro ' + inicio); process.exit(2); }
  const j = APP.indexOf(fin, i);
  if (j < 0) { console.error('no encuentro el final de ' + inicio); process.exit(2); }
  return APP.slice(i, j);
}

const SRC_PUBLICAR = extraer('function publicarMediaSession(c', '\n}\n') + '\n}\n';
const SRC_PLAYING = extraer("audio.addEventListener('playing'",
                            "audio.addEventListener('seeked'");
const SRC_RADIO = extraer('function radPublicarSesion(', '\n}\n') + '\n}\n';

function montar(userAgent) {
  const caja = { acciones: [], metas: [], estado: 'none', colas: 0, oyentes: {} };
  const sandbox = {
    _caja: caja,
    console: console,
    navigator: {
      userAgent: userAgent,
      mediaSession: {
        set metadata(v) { caja.metas.push(v); },
        get metadata() { return caja.metas[caja.metas.length - 1]; },
        set playbackState(v) { caja.estado = v; },
        get playbackState() { return caja.estado; },
        setActionHandler: function (n, h) {
          caja.acciones.push(h === null ? n + ':borrado' : n);
        },
        setPositionState: function () {},
        setQueue: function () { caja.colas++; }
      }
    },
    MediaMetadata: function (d) { Object.assign(this, d); },
    audio: {
      duration: 200, currentTime: 30, playbackRate: 1,
      addEventListener: function (ev, fn) { caja.oyentes[ev] = fn; }
    },
    SoundDSState: { PLAYING: 'PLAYING' },
    player: { state: 'PLAYING', resume: function () {} },
    pausarYGuardar: function () {},
    pararSonido: function () {},
    anterior: function () {},
    siguiente: function () {},
    obraMediaSession: function () { return []; },
    t: function (c) { return c; },
    notifMostrar: function () {},
    notifQuitar: function () {},
    notifListaActual: '',
    duracionSesionReal: function (c) { return (c && c.duracion) || 200; },
    posicionVisible: function () { return 30; },
    publicarPosicionSistema: function () {},
    cancionSonando: function () { return sandbox.sonandoAhora; },
    sonandoAhora: null,
    _interrupcionSistema: false,
    _saltosPorError: 0,
    radAudio: null,
    radCerrarAudio: function () {}
  };
  const fn = new Function(
    'with (this) { ' + SRC_PUBLICAR + SRC_RADIO + SRC_PLAYING +
    'return { publicar: publicarMediaSession, radio: radPublicarSesion, caja: _caja }; }');
  const api = fn.call(sandbox);
  api.sandbox = sandbox;
  api.dispararPlaying = function () { caja.oyentes.playing(); };
  return api;
}

const CONFIA = { id: 'a1', titulo: 'Confia en mi', artista: 'Ai tunes Roberto tablas', duracion: 200 };
const TRAMUNTANA = { id: 'b2', titulo: 'Tramuntana', artista: 'Guitarricadelafuente', duracion: 210 };

console.log('Android Auto: lista sonando y cambio desde la búsqueda:');
const and = montar('Mozilla/5.0 (Linux; Android 14; Pixel) Chrome/140 Mobile');
and.sandbox.sonandoAhora = CONFIA;
and.publicar(CONFIA);
let acc = and.caja.acciones;
comprueba('anterior/siguiente registrados',
          acc.includes('previoustrack') && acc.includes('nexttrack'), acc.join(','));
comprueba('seek −10/+10 borrados SIEMPRE (no solo sesión vieja)',
          acc.includes('seekbackward:borrado') && acc.includes('seekforward:borrado'),
          acc.join(','));
comprueba('en Android seekto borrado (no sustituye a anterior/siguiente)',
          acc.includes('seekto:borrado') && !acc.includes('seekto'), acc.join(','));
comprueba('no se publica cola vacía a Chrome', and.caja.colas === 0, String(and.caja.colas));
comprueba('la tarjeta enseña la de la lista',
          and.caja.metas[and.caja.metas.length - 1].title === 'Confia en mi');

/* Buscar y poner otra: sonarFicha publica en pausa mientras resuelve. */
and.sandbox.sonandoAhora = TRAMUNTANA;
and.publicar(TRAMUNTANA, 'paused');
comprueba('al buscar, metadata nueva aunque aún resuelva',
          and.caja.metas[and.caja.metas.length - 1].title === 'Tramuntana' &&
          and.caja.estado === 'paused', and.caja.estado);

/* Y al sonar de verdad, se republica en playing: la tarjeta cambia. */
const metasAntes = and.caja.metas.length;
and.dispararPlaying();
comprueba('al sonar, metadata republicada en playing (tarjeta al día)',
          and.caja.metas.length > metasAntes &&
          and.caja.metas[and.caja.metas.length - 1].title === 'Tramuntana' &&
          and.caja.estado === 'playing', and.caja.estado);
acc = and.caja.acciones;
comprueba('al sonar, anterior/siguiente siguen y ±10 fuera',
          acc.lastIndexOf('nexttrack') > acc.lastIndexOf('seekto:borrado') &&
          acc.includes('seekbackward:borrado'), acc.join(','));

/* Buffering de la misma canción: no republicar (sin parpadeo). */
const metas2 = and.caja.metas.length;
and.dispararPlaying();
comprueba('misma canción ya en playing: no se republica',
          and.caja.metas.length === metas2, String(and.caja.metas.length));

/* Aunque un camino no publicara, el playing pone la que suena. */
and.sandbox.sonandoAhora = CONFIA;
and.dispararPlaying();
comprueba('si lo que suena cambió, el playing lo publica',
          and.caja.metas[and.caja.metas.length - 1].title === 'Confia en mi');

/* Radio: fuera handlers de canción; al volver, la canción se republica. */
and.radio('Emisora X', 'etiqueta', '');
acc = and.caja.acciones;
comprueba('la radio borra anterior/siguiente y seek',
          acc.lastIndexOf('nexttrack:borrado') > acc.lastIndexOf('nexttrack') &&
          acc.lastIndexOf('previoustrack:borrado') > acc.lastIndexOf('previoustrack'),
          acc.join(','));
and.dispararPlaying();
comprueba('al volver a la canción, metadata de la canción otra vez',
          and.caja.metas[and.caja.metas.length - 1].title === 'Confia en mi');

console.log('\niPhone/CarPlay: seekto se conserva, ±10 fuera:');
const ios = montar('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) Safari');
ios.sandbox.sonandoAhora = CONFIA;
ios.publicar(CONFIA);
acc = ios.caja.acciones;
comprueba('seekto registrado fuera de Android', acc.includes('seekto'), acc.join(','));
comprueba('seek −10/+10 borrados también en iPhone',
          acc.includes('seekbackward:borrado') && acc.includes('seekforward:borrado'),
          acc.join(','));
comprueba('anterior/siguiente registrados en iPhone',
          acc.includes('previoustrack') && acc.includes('nexttrack'), acc.join(','));

console.log('\n' + (fallos === 0 ? 'OK Android Auto 5.0.23' : 'FALLAS:' + fallos));
process.exit(fallos === 0 ? 0 : 1);
