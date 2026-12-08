/* Prueba de la radio continua (js/app.js): la elección de canciones.

   Comprueba la función PURA `colaRadioElegir`: sin repetir lo que ya está en
   la cola, ni lo que la radio ya ha puesto, y diciendo cuándo se agotó.

   Uso: node tests/test_radio_continua.js   (desde soundds/)
*/
'use strict';

const fs = require('fs');
const path = require('path');

const APP = fs.readFileSync(path.join(__dirname, '..', 'js', 'app.js'), 'UTF8');

let fallos = 0;
function comprueba(nombre, cond, detalle) {
  if (cond) { console.log('  ✓ ' + nombre); }
  else { console.log('  ✗ ' + nombre + (detalle ? ' — ' + detalle : '')); fallos++; }
}

// se extrae la función pura del módulo
const inicio = APP.indexOf('function colaRadioElegir(');
if (inicio < 0) { console.log('✗ no encuentro colaRadioElegir'); process.exit(1); }
const fin = APP.indexOf('\n}', inicio) + 2;
const codigo = APP.slice(inicio, fin);

const colaRadioElegir = new Function('RADIO_CONTINUA_LIMITE',
                                     codigo + '; return colaRadioElegir;')(20);

const cola = [{ id: 'a' }, { id: 'b' }];
const ya = new Set(['x']);

const r1 = colaRadioElegir([{ id: 'c' }, { id: 'd' }], cola, ya);
comprueba('añade lo nuevo', r1.nuevas.length === 2, r1.nuevas.length);
comprueba('no se agota si hay nuevas', r1.agotada === false);

const r2 = colaRadioElegir([{ id: 'a' }, { id: 'b' }], cola, ya);
comprueba('no repite lo que ya está en la cola',
          r2.nuevas.length === 0 && r2.agotada === true);

const r3 = colaRadioElegir([{ id: 'x' }, { id: 'e' }], cola, ya);
comprueba('no repite lo que la radio ya puso',
          r3.nuevas.length === 1 && r3.nuevas[0].id === 'e');

const r4 = colaRadioElegir([{ id: 'z' }, { id: 'y' }], cola, new Set(), 2);
comprueba('respeta el límite', r4.nuevas.length === 2, r4.nuevas.length);

const r5 = colaRadioElegir([null, { sinId: true }, { id: 'ok' }], cola, new Set());
comprueba('ignora las propuestas sin id', r5.nuevas.length === 1);

const r6 = colaRadioElegir([], cola, new Set());
comprueba('sin propuestas se agota', r6.agotada === true);

if (fallos) { console.log('\n' + fallos + ' fallo(s)'); process.exit(1); }
console.log('\nOK: la elección de la radio continua funciona');
