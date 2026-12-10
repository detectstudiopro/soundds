/* Pruebas REALES de la cola: mover, quitar y el paso de muestras.

 * La cuenta de los índices vive en js/cola.js y aquí se prueba con node, sin
 * navegador: lo que se comprueba es justo lo que más fácil se rompe (qué
 * canción sigue SONANDO después de un movimiento).
 *
 * Uso: node tests/test_cola.js   (desde la raíz de soundds/) */

'use strict';

const path = require('path');
const { moverIndice, quitarIndice, siguienteMuestra } =
    require(path.join(path.dirname(path.dirname(__filename)), 'js', 'cola.js'));

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

const A = { id: 'a', titulo: 'A' };
const B = { id: 'b', titulo: 'B' };
const C = { id: 'c', titulo: 'C' };
const D = { id: 'd', titulo: 'D' };
const cola = [A, B, C, D];

/* ------------------------------- mover ------------------------------- */
console.log('mover dentro de la cola:');

// mover la que suena: su índice se arrastra con ella
let r = moverIndice(cola, 1, 3, 1);
comprueba('la canción que suena conserva su canción al moverse',
          r.indice === 3 && r.cola[3] === B,
          'indice=' + r.indice);
comprueba('y el resto queda recolocado',
          r.cola.map(x => x.id).join('') === 'acdb',
          r.cola.map(x => x.id).join(''));

// mover una de delante hacia atrás, sin tocar la que suena
r = moverIndice(cola, 0, 2, 2);
comprueba('mover una de delante hacia atrás baja la que suena una posición',
          r.indice === 1, 'indice=' + r.indice);
comprueba('y el orden es el esperado',
          r.cola.map(x => x.id).join('') === 'bcad',
          r.cola.map(x => x.id).join(''));

// mover una de detrás hacia delante
r = moverIndice(cola, 3, 1, 1);
comprueba('mover una de detrás hacia delante deja la que suena donde estaba',
          r.indice === 2, 'indice=' + r.indice);
comprueba('y el orden es el esperado',
          r.cola.map(x => x.id).join('') === 'adbc',
          r.cola.map(x => x.id).join(''));

// casos que no deben cambiar nada
r = moverIndice(cola, 2, 2, 2);
comprueba('mover a su propio sitio no cambia nada',
          r.indice === 2 && r.cola.map(x => x.id).join('') === 'abcd');
r = moverIndice(cola, -1, 2, 2);
comprueba('un movimiento fuera de rango se ignora',
          r.indice === 2 && r.cola.map(x => x.id).join('') === 'abcd');
r = moverIndice(cola, 0, 9, 0);
comprueba('un destino fuera de rango se ignora',
          r.cola.map(x => x.id).join('') === 'abcd');
r = moverIndice([], 0, 1, 0);
comprueba('con la cola vacía no rompe', Array.isArray(r.cola) && r.cola.length === 0);

/* ------------------------------- quitar ------------------------------ */
console.log('\nquitar de la cola:');
r = quitarIndice(cola, 0);
comprueba('quitar la que suena deja el índice en la siguiente',
          r.cola.map(x => x.id).join('') === 'bcd' && r.indice === 0,
          'indice=' + r.indice);
r = quitarIndice(cola, 2, 2);
comprueba('quitar una de después no mueve la que suena',
          r.cola.map(x => x.id).join('') === 'abd' && r.indice === 2);
// quitar la última no estropea la que suena (ni la Cambia de canción)
r = quitarIndice(cola, 3, 0);
comprueba('quitar la última no estropea el índice',
          r.cola.map(x => x.id).join('') === 'abc' && r.indice === 0,
          'indice=' + r.indice);
// quitar una de delante desplaza la que suena
r = quitarIndice(cola, 0, 2);
comprueba('quitar una de delante baja la que suena una posición',
          r.cola.map(x => x.id).join('') === 'bcd' && r.indice === 1,
          'indice=' + r.indice);
r = quitarIndice(cola, 99, 0);
comprueba('quitar un índice que no existe no rompe',
          r.cola.map(x => x.id).join('') === 'abcd');

/* ------------------------------ muestras ----------------------------- */
console.log('\nrecorrido de muestras:');
comprueba('de la primera canción toca la segunda',
          siguienteMuestra(0, 4) === 1);
comprueba('de la última no hay siguiente',
          siguienteMuestra(3, 4) === -1);
comprueba('con una sola canción no hay siguiente',
          siguienteMuestra(0, 1) === -1);
comprueba('con lista vacía no hay siguiente',
          siguienteMuestra(0, 0) === -1);

console.log('\n' + (fallos === 0 ? 'OK la cola' : fallos + ' FALLOS'));
process.exit(fallos === 0 ? 0 : 1);