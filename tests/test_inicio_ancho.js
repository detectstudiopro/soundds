/* La pantalla de inicio NO se debe escorar ni cortar por los lados.

   Lo que vio Albert (02/12/2026): en el Inicio, los títulos de las filas
   salían cortados, sobraba un hueco enorme y los botones se salían por la
   derecha; los títulos de sección aparecían cortados por la izquierda. O sea:
   la pantalla se había desplazado de lado.

   Aquí queda fijado el arreglo:
     1. la app no se desplaza en horizontal (`#app { overflow-x: hidden }`, que
        se suma al `body { overflow-x: hidden }` que ya había);
     2. los títulos de sección se parten (palabras largas incluidas) en vez de
        empujar el ancho —los nombres de listas de Deezer son larguísimos—;
     3. las filas de canción mantienen su recorte (elipsis), que es el arreglo
        de verdad.

   Uso: node tests/test_inicio_ancho.js   (desde la raíz de soundds/) */
'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const CSS = fs.readFileSync(path.join(BASE, 'css', 'soundds.css'), 'utf8');
const CSS1X = fs.readFileSync(path.join(BASE, 'css', 'soundds-1x.css'), 'utf8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

console.log('la pantalla no se descorra:');

/* 1. el cuerpo ya se tapaba; ahora también la caja de la app. */
comprueba('el cuerpo no se desplaza en horizontal',
          /body \{[^}]*overflow-x:\s*hidden/.test(CSS));
comprueba('la caja de la app tampoco',
          /#app \{[^}]*overflow-x:\s*hidden/.test(CSS));

/* 2. los títulos de sección se parten en vez de empujar. */
comprueba('el título de sección puede partir palabras largas',
          /\.x-seccion-tit \{[^}]*overflow-wrap:\s*anywhere/.test(CSS1X));
comprueba('y no se estira más que el hueco que le toca',
          /\.x-seccion-tit \{[^}]*min-width:\s*0/.test(CSS1X));

/* 3. las filas siguen recortando su texto (el arreglo de verdad). */
comprueba('el título de la fila se corta con puntos',
          /\.x-fila-tit \{[^}]*text-overflow:\s*ellipsis/.test(CSS1X));
comprueba('y no empuja la fila',
          /\.x-fila-info \{[^}]*min-width:\s*0/.test(CSS1X));

if (fallos) {
  console.log('\nFALLAS: ' + fallos);
  process.exit(1);
}
console.log('\nOK el inicio ya no se descorra ni se corta por los lados');