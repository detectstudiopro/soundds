/* Pruebas del TEMPORIZADOR DE SUEÑO (4.1.0).

   Para la música a los 15/30/45/60 minutos o al terminar la canción,
   desvaneciendo el volumen en los últimos 30 segundos.

   Lo que se puede romper sin navegador (y aquí se vigila):
     · la curva del desvanecimiento (factor): 1 hasta los 30 s, 0 al llegar;
     · que el factor viva DENTRO de volPoner() — si un sitio toca el volumen
       por otro camino, el sueño no apaga bien o se queda sordo;
     · que la vigía de cada 250 ms lo mueva y pare a su hora;
     · que «al terminar esta canción» pare ANTES del salto a la siguiente
       (y antes de la repetición de una);
     · el menú ⋯, sus opciones y los textos en los dos idiomas.

   Uso: node tests/test_sueno.js   (desde soundds/)
*/
'use strict';

const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
const HTML = fs.readFileSync(path.join(BASE, 'index.html'), 'utf8');
const I18N = fs.readFileSync(path.join(BASE, 'js', 'i18n.js'), 'utf8');

let fallos = 0;
function ok(n, c, x) {
  if (c) { console.log('  OK  ' + n); return; }
  fallos++;
  console.log('  FALLA ' + n + (x ? ' -> ' + x : ''));
}

/* --- la curva del desvanecimiento, tal cual está en app.js --- */
const m = APP.match(/function suenoFactor\(restanSeg\) \{[\s\S]*?\n\}/);
ok('suenoFactor existe en app.js', !!m);
if (m) {
  // eslint-disable-next-line no-eval
  const suenoFactor = eval('(function(){ ' + m[0] + ' return suenoFactor; })()');
  ok('sin cuenta atrás: volumen entero (1)', suenoFactor(null) === 1);
  ok('60 s: volumen entero (1)', suenoFactor(60) === 1);
  ok('30 s: empieza a bajar aquí (1)', suenoFactor(30) === 1);
  ok('15 s: mitad (0.5)', suenoFactor(15) === 0.5);
  ok('3 s: casi mudo (0.1)', Math.abs(suenoFactor(3) - 0.1) < 1e-9);
  ok('0 s: silencio (0)', suenoFactor(0) === 0);
  ok('pasado el plazo: silencio (0)', suenoFactor(-5) === 0);
}

/* --- el factor vive dentro de volPoner --- */
ok('volPoner multiplica por el factor del sueño',
  APP.includes('* suenoFactorActual()'));
ok('suenoFactorActual existe', APP.includes('function suenoFactorActual()'));
ok('la vigía mueve el sueño cada 250 ms',
  /function vigiaDelFinal\(\) \{\s*\n\s*suenoTick\(\)/.test(APP));

/* --- «al terminar esta canción» para antes de saltar --- */
const iSiguiente = APP.indexOf('async function siguienteAutomatico()');
const iSueno = APP.indexOf('if (_suenoAlAcabar) { suenoApagar(true); return; }', iSiguiente);
const iRepUna = APP.indexOf("estado.repeticion === 'una'", iSiguiente);
ok('siguienteAutomatico conoce el sueño', iSiguiente >= 0 && iSueno > iSiguiente);
ok('el sueño para ANTES de la repetición de una',
  iRepUna > iSueno && iSueno > iSiguiente);

/* --- el menú y sus opciones --- */
ok('el menú ⋯ tiene la fila del sueño', HTML.includes('id="esc-menu-sueno"'));
ok('existe el menú de opciones del sueño', HTML.includes('id="esc-sueno-menu"'));
for (const min of [15, 30, 45, 60]) {
  ok('opción de ' + min + ' minutos', HTML.includes('data-sueno-min="' + min + '"'));
}
ok('opción «al terminar esta canción»', HTML.includes('id="esc-sueno-acabar"'));
ok('opción apagar', HTML.includes('id="esc-sueno-apagar"'));
ok('el toque abre las opciones', APP.includes("$('esc-menu-sueno').onclick"));
ok('las opciones ponen el temporizador', APP.includes('suenoPoner(Number('));

/* --- textos en los dos idiomas --- */
for (const k of ['esc.menuSueno', 'esc.suenoAcabar', 'esc.suenoApagar',
                 'esc.suenoPuesto', 'esc.suenoFin', 'esc.suenoApagado']) {
  const veces = I18N.split("'" + k + "'").length - 1;
  ok(k + ' en es y ca (2)', veces === 2, 'veces=' + veces);
}

console.log(fallos ? ('FALLAS:' + fallos) : 'OK');
process.exit(fallos ? 1 : 0);
