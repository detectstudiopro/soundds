/* La voz del DJ, el botón «Jugar» y el desborde de pantalla: cuatro cosas que
   Albert vio el 01/12/2026 en el móvil y que no tenían ninguna prueba.

   Uso: node tests/test_voz_y_botones.js   (desde la raíz de soundds/) */
'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
const HTML = fs.readFileSync(path.join(BASE, 'index.html'), 'utf8');
const CSS1X = fs.readFileSync(path.join(BASE, 'css', 'soundds-1x.css'), 'utf8');
const CSSBASE = fs.readFileSync(path.join(BASE, 'css', 'soundds.css'), 'utf8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* ---------- 1) la voz del DJ: nunca las «mejoradas» ---------- */
console.log('voz del DJ:');
/* Se quitan los comentarios: si no, el comentario que EXPLICA el fallo
   contaría como fallo otra vez. */
const dj = APP.slice(APP.indexOf('function djElegirVoz'),
                     APP.indexOf('function djHablar'))
               .replace(/\/\*[\s\S]*?\*\//g, '')
               .replace(/\/\/[^\n]*/g, '');
comprueba('se encuentra djElegirVoz', dj.includes('function djElegirVoz'));
/* 1.6.3 prefirió `localService === false` (las voces «mejoradas»). En el
   iPhone esas se aceptan y NO suenan: el DJ se quedó mudo del todo. */
comprueba('NO prefiere las voces localService === false',
  !/localService\s*===?\s*false/.test(dj), 'sigue filtrando por localService');
comprueba('sigue prefiriendo el castellano o el catalán',
  /\/\^\(ca\|es\)\//.test(dj) || /\(\?:\^\(ca\|es\)\)/.test(dj) || /\^\(ca\|es\)/.test(dj));

console.log('voz del DJ (reintento):');
const hablar = APP.slice(APP.indexOf('function djHablar'),
                         APP.indexOf('function djTextoPara'));
comprueba('se encuentra djHablar', hablar.includes('function djHablar'));
comprueba('si la voz no arranca, reintenta con la del sistema (v.voice = null)',
  /v\.voice\s*=\s*null/.test(hablar));
comprueba('el reintento está temporizado (no es inmediato)',
  /setTimeout\(/.test(hablar));
comprueba('también reintenta si la voz da error',
  /\.onerror\s*=/.test(hablar));
comprueba('no se elige la voz mejorada ni al reintentar',
  !/localService\s*===?\s*false/.test(hablar));

/* ---------- 2) el botón «Jugar» se tiene que leer ---------- */
console.log('botón «Jugar»:');
comprueba('#juego-empezar existe en el HTML', /id="juego-empezar"/.test(HTML));
comprueba('el CSS le pone texto blanco sobre degradado',
  /#juego \.juego-botones #juego-empezar[\s\S]{0,400}?color:\s*#fff[\s\S]{0,200}?background:\s*var\(--x-degradado\)/.test(CSS1X),
  'no se encuentra la regla de #juego-empezar');
comprueba('las opciones del juego también tienen contraste propio',
  /#juego \.juego-opciones button \{[\s\S]{0,400}?color:\s*var\(--x-texto\)/.test(CSS1X));

/* ---------- 3) el ecualizador se cierra con su ✕ ---------- */
console.log('cerrar el ecualizador:');
comprueba('el botón eq-cerrar está en el HTML', /id="eq-cerrar"/.test(HTML));
comprueba('y está conectado en app.js',
  /\$\('eq-cerrar'\)\.onclick/.test(APP));
comprueba('el CSS le da forma de botón',
  /\.esc-eq-cerrar \{/.test(CSS1X));

/* ---------- 4) nada se desborda horizontalmente ---------- */
console.log('desborde de pantalla:');
comprueba('body corta el desborde horizontal',
  /body\s*\{\s*overflow-x:\s*hidden/.test(CSSBASE));
comprueba('el subtítulo de cada fila también se trunca',
  /\.fila-sub \{[^}]*text-overflow:\s*ellipsis/.test(CSSBASE));
comprueba('el título de cada fila se sigue truncando',
  /\.fila-tit \{[^}]*text-overflow:\s*ellipsis/.test(CSSBASE));
comprueba('y el contenedor del texto puede encogerse (min-width: 0)',
  /\.fila-info \{[^}]*min-width:\s*0/.test(CSSBASE));

if (fallos) {
  console.log('\nFALLAS: ' + fallos);
  process.exit(1);
}
console.log('\nOK la voz del DJ suena, «Jugar» se lee, el ecualizador se cierra');
console.log('OK y la pantalla no se desborda');