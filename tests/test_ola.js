/* Prueba de la ola de la barra (js/app.js).

   Comprueba lo que se puede comprobar sin navegador:
     · que el módulo esté en app.js;
     · que la amplitud se calcule bien (silencio = 0, seno = el valor esperado);
     · que sin analizador no rompa;
     · que la ola se pare al pausar y arranque al darle al play.

   Uso: node tests/test_ola.js   (desde soundds/)
*/
'use strict';

const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');

const INICIO = APP.indexOf('/* ================= LA OLA EN LA BARRA');
/* El módulo acaba donde empieza el siguiente. */
let FIN = APP.indexOf('/* ================= AUTOMIX');
if (FIN < 0) {
  FIN = APP.indexOf("/* Al abrir la Configuración, el desplegable muestra lo que hay guardado. */");
}

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

console.log('la ola de la barra:');
if (INICIO < 0 || FIN < 0) {
  console.log('  FALLA no encuentro el módulo de la ola en js/app.js');
  process.exit(1);
}
comprueba('el módulo está en app.js', true, APP.slice(INICIO, FIN).split('\n').length + ' líneas');

/* Dobles: un analizador que devuelve la onda que le digamos. */
function montar(muestra) {
  const escuchadores = {};
  const analizador = {
    fftSize: 2048,
    getByteTimeDomainData: (d) => { for (let i = 0; i < d.length; i++) d[i] = muestra(i); }
  };
  const audio = {
    addEventListener: (t, f) => { (escuchadores[t] = escuchadores[t] || []).push(f); },
    currentTime: 3, paused: false, duration: 100
  };
  return { analizador: analizador, audio: audio, escuchadores: escuchadores };
}

const mod = APP.slice(INICIO, FIN);

function ev(extra, analizador, audio) {
  const stubs = {
    $: () => null,
    document: { documentElement: {}, addEventListener: () => {} },
    window: {},
    requestAnimationFrame: () => 0,
    cancelAnimationFrame: () => {},
    getComputedStyle: () => ({ getPropertyValue: () => '#8f74ff' })
  };
  return new Function('$', 'document', 'window', 'audio', 'analizador',
                      'requestAnimationFrame', 'cancelAnimationFrame',
                      'getComputedStyle', mod + extra)
    (stubs.$, stubs.document, stubs.window, audio || { addEventListener: () => {} },
     analizador, stubs.requestAnimationFrame, stubs.cancelAnimationFrame,
     stubs.getComputedStyle);
}


/* 1) silencio: amplitud 0 */
let m = montar(() => 128);
let rms = ev('\nreturn olaAmplitud();', m.analizador);
comprueba('silencio = amplitud 0', rms === 0, String(rms));

/* 2) seno de amplitud 0.5: el RMS debería ser ~0.35 */
m = montar((i) => Math.round(128 + 127 * 0.5 * Math.sin(i / 20)));
rms = ev('\nreturn olaAmplitud();', m.analizador);
comprueba('seno de media amplitud da ~0.35', Math.abs(rms - 0.354) < 0.02, String(rms));

/* 3) onda al máximo: ~1 */
m = montar(() => 255);
rms = ev('\nreturn olaAmplitud();', m.analizador);
comprueba('onda al máximo da ~1', Math.abs(rms - 1) < 0.02, String(rms));

/* 4) sin analizador: no rompe y devuelve 0 */
rms = ev('\nreturn olaAmplitud();', null);
comprueba('sin analizador devuelve 0', rms === 0, String(rms));

/* 5) los eventos de play y pausa están enganchados */
m = montar(() => 128);
ev('', m.analizador, m.audio);
comprueba('escucha el play', (m.escuchadores.play || []).length > 0);
comprueba('escucha la pausa', (m.escuchadores.pause || []).length > 0);

console.log(fallos === 0 ? '\nPRUEBA DE LA OLA SUPERADA' : '\n' + fallos + ' FALLOS');
process.exit(fallos === 0 ? 0 : 1);