/* Prueba de las OPCIONES de debajo en modo DISCO (04/12/2026).

   Lo que reportó Albert: «las opciones no se ven, quedan detrás». Había
   DOS fallos debajo de ese síntoma:

     1. En modo disco las opciones estaban escondidas por CSS y el clic en
        «⋯ → Opciones» no pod con esa regla: no salían NUNCA en ese modo.
     2. Las opciones no venían plegadas con el atributo `hidden`, sino con
        CSS: el PRIMER clic las plegaba (no se veía nada) y hacía falta
        pulsar DOS veces.

   Se comprueba que:
     - el bloque trae `hidden` de entrada (plegadas, la lava manda);
     - el clic marca la caja con `pidiendo-opciones`;
     - el CSS respeta esa clase EN modo disco (`:not([hidden])`);
     - al abrir y al cerrar la pantalla vuelven a su estado plegado.

   Uso: node tests/test_opciones_disco.js   (desde soundds/) */

'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'UTF8');
const CSS = fs.readFileSync(path.join(BASE, 'css', 'soundds-1x.css'), 'UTF8');
const INDEX = fs.readFileSync(path.join(BASE, 'index.html'), 'UTF8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* 1. El bloque de extras arranca plegado de verdad (atributo, no solo CSS) */
comprueba('el bloque de opciones trae hidden en el HTML',
  /<div class="esc-controles" hidden>/.test(INDEX));

/* 2. El clic en «Opciones» marca la caja para que el CSS las enseñe */
comprueba('el clic marca pidiendo-opciones en la caja',
  /classList\.toggle\('pidiendo-opciones'/.test(APP));

/* 3. El CSS respeta esa clase también EN modo disco */
comprueba('elCSS muestra las opciones pedidas en modo disco',
  /\.caja-escucha\.pidiendo-opciones:has\(\.esc-panel\[data-modo="disco"\]\.activo\)[\s\S]{0,120}?:not\(\[hidden\]\) \{ display: flex; \}/.test(CSS));

/* 4. ...y no las muestra cuando vuelven a estar plegadas */
comprueba('la regla exige que NO estén plegadas',
  CSS.includes(':not([hidden]) { display: flex; }'));

/* 5. Al abrir la pantalla, plegadas siempre */
comprueba('abrirEscucha pliega las opciones de entrada',
  /function abrirEscucha\(\)[\s\S]{0,700}?opciones\.hidden = true/.test(APP));

/* 6. Al cerrar, se limpian (el disco vuelve a mandar la próxima vez) */
comprueba('cerrarEscucha pliega y quita la clase',
  /function cerrarEscucha\(\)[\s\S]{0,700}?classList\.remove\('pidiendo-opciones'\)/.test(APP));

console.log(fallos === 0 ? '\nTODO EN VERDE' : '\n' + fallos + ' FALLOS');
process.exit(fallos === 0 ? 0 : 1);