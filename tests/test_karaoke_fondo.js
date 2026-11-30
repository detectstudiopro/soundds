/* Prueba del fondo del karaoke (la carátula por detrás de la letra).

   Sin navegador: se saca la función de js/app.js y se le da una caja falsa.
   Lo que importa de verdad:

     · con carátula de verdad, se pone de fondo (con su dirección escapada);
     · con la carátula genérica, NO se pone nada: un cuadro gris detrás de la
       letra molesta más que ayuda;
     · sin canción, tampoco;
     · si la caja no existe (pantalla sin karaoke), no revienta.

   Uso: node tests/test_karaoke_fondo.js   (desde soundds/)
*/
'use strict';

const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');

const INICIO = APP.indexOf('function karFondoPoner(c) {');
const FIN = APP.indexOf('/* ---- modo disco (experiencia 1.x) ----');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

console.log('karaoke: la carátula por detrás de la letra:');

if (INICIO < 0 || FIN < 0) {
  console.log('  FALLA no encuentro karFondoPoner en js/app.js');
  process.exit(1);
}
const mod = APP.slice(INICIO, FIN);

/* Caja falsa que apunta lo que se le escribe. */
function cajaDom(id) {
  return { id: id, style: {} };
}

const codigo = mod + `
;(function(){
  var fallos = 0;
  function ok(n, c, x) { if (!c) fallos++; console.log((c ? '  OK  ' : '  FALLA ') + n + (x && !c ? ' -> ' + x : '')); }

  var caja = { style: {} };
  global.__caja = caja;
  global.$ = function (id) { return id === 'kar-fondo' ? caja : null; };
  global.portada = function (c) { return c && c.portada ? c.portada : 'img/sin.png'; };
  global.SIN_CARATULA = 'img/sin.png';

  karFondoPoner({ id: 1, portada: '/api/caratula/9.jpg' });
  ok('con carátula la pone de fondo',
     caja.style.backgroundImage.indexOf('/api/caratula/9.jpg') >= 0,
     caja.style.backgroundImage);
  var v = caja.style.backgroundImage;
  ok('la direccion va entre comillas dobles',
     v.slice(0, 5) === 'url("' && v.slice(-2) === '")', v);

  karFondoPoner({ id: 2, portada: 'img/sin.png' });
  ok('con la genérica no pone nada', caja.style.backgroundImage === 'none',
     caja.style.backgroundImage);

  karFondoPoner(null);
  ok('sin canción no pone nada', caja.style.backgroundImage === 'none');

  global.$ = function () { return null; };
  try { karFondoPoner({ id: 3, portada: '/x.jpg' }); ok('sin la caja no revienta', true); }
  catch (e) { ok('sin la caja no revienta', false, e.message); }

  console.log(fallos === 0 ? ' -> todo en verde' : ' -> ' + fallos + ' fallos');
  process.exit(fallos === 0 ? 0 : 1);
})();`;

new Function('$', 'portada', 'SIN_CARATULA', codigo)(
  (id) => (id === 'kar-fondo' ? global.__caja : null),
  (c) => (c && c.portada ? c.portada : 'img/sin.png'),
  'img/sin.png');