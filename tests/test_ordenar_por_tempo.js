/* Prueba de ordenar la cola por tempo (js/app.js).

   El AutoMix necesita que las canciones seguidas no salten de tempo: se
   ordenan de la que suena hacia fuera, siempre buscando la más parecida.

   Uso: node tests/test_ordenar_por_tempo.js   (desde soundds/)
*/
'use strict';

const fs = require('fs');
const path = require('path');

const APP = fs.readFileSync(path.join(__dirname, '..', 'js', 'app.js'), 'UTF8');

// se evalúa solo la función (es pura: no toca el DOM)
const inicio = APP.indexOf('function ordenarPorTempo(');
if (inicio < 0) {
  console.log('✗ no encuentro ordenarPorTempo en app.js');
  process.exit(1);
}
const fin = APP.indexOf("$('cola-por-tempo').onclick", inicio);
if (fin < 0) {
  console.log('✗ no encuentro el manejador del botón en app.js');
  process.exit(1);
}
const codigo = APP.slice(inicio, fin);

let fallos = 0;
function comprueba(nombre, cond, detalle) {
  if (cond) { console.log('  ✓ ' + nombre); }
  else { console.log('  ✗ ' + nombre + (detalle ? ' — ' + detalle : '')); fallos++; }
}

const ordenar = new Function(codigo + '; return ordenarPorTempo;')();

// 1) ordena por proximidad de BPM, empezando por la que suena
const cola = [
  { id: 'a', titulo: 'a', bpm: 100 },
  { id: 'b', titulo: 'b', bpm: 180 },
  { id: 'c', titulo: 'c', bpm: 105 },
  { id: 'd', titulo: 'd', bpm: 175 },
];
const r = ordenar(cola.map((x) => x));
comprueba('la primera no se mueve', r[0].id === 'a', r[0].id);
comprueba('después viene la más parecida (105)', r[1].id === 'c', r[1].id);
comprueba('y luego la otra parecida (100 → saltamos: 180 o 175)',
          ['b', 'd'].includes(r[2].id), r[2].id);

// 2) las que no tienen BPM se quedan al final, en su orden
const mixta = [
  { id: 'x', titulo: 'x', bpm: 120 },
  { id: 'y', titulo: 'y' },
  { id: 'z', titulo: 'z', bpm: 122 },
  { id: 'w', titulo: 'w' },
];
const r2 = ordenar(mixta);
comprueba('sin BPM al final, en su orden',
          r2.length === 4 && !r2[0].bpm === false && r2[2].id === 'y' && r2[3].id === 'w',
          r2.map((c) => c.id).join(','));

// 3) si no hay ningún BPM, no se toca nada
const sinNada = [{ id: 'p' }, { id: 'q' }];
const r3 = ordenar(sinNada);
comprueba('sin ningún análisis, la cola queda igual',
          r3.length === 2 && r3[0].id === 'p' && r3[1].id === 'q');

// 4) no pierde canciones
comprueba('no se pierde ninguna canción',
          r.length === cola.length && r.every((c) => cola.some((x) => x.id === c.id)));

if (fallos) {
  console.log('\n' + fallos + ' comprobación(es) fallida(s)');
  process.exit(1);
}
console.log('\nOK: ordenar por tempo funciona');