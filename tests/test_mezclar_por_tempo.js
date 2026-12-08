/* Prueba de «Mezclar por tempo» (js/app.js).

   La mezcla empieza por el pulso MEDIO y va subiendo, así ninguna canción
   pega un frenazo con la siguiente. Las que no tienen medida se quedan al
   final.

   Uso: node tests/test_mezclar_por_tempo.js   (desde soundds/)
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

const inicio = APP.indexOf('function mezclarPorTempo(');
if (inicio < 0) { console.log('✗ no encuentro mezclarPorTempo'); process.exit(1); }
const fin = APP.indexOf('\nfunction ', inicio + 10);
const mezclar = new Function(APP.slice(inicio, fin) + '; return mezclarPorTempo;')();

const c = (id, bpm) => ({ id: id, titulo: id, bpm: bpm });

// la primera debe ser la del pulso MEDIO
const l = [c('a', 70), c('b', 90), c('d', 140), c('e', 180)];
const r = mezclar(l);
comprueba('empieza por la más lenta (arranca suave)', r[0].bpm === 70,
          'empezó en ' + r[0].bpm);

// sin saltos grandes: ninguna canción debe pegarse con otra muy lejana
let saltoMax = 0;
for (let i = 1; i < r.length; i++) saltoMax = Math.max(saltoMax, r[i].bpm - r[i-1].bpm);
comprueba('sin saltos de más de 70 pulsos',
          saltoMax <= 70, 'salto máximo ' + saltoMax);

// no se pierde ninguna
comprueba('no se pierde ninguna canción',
          r.length === l.length && l.every(x => r.some(y => y.id === x.id)));

// sube en general: el último debe ser más rápido que el primero
comprueba('acaba más rápido de lo que empieza',
          r[r.length-1].bpm > r[0].bpm, r[0].bpm + ' -> ' + r[r.length-1].bpm);

// las que no tienen medida van al final, en su orden
const mixtas = [c('x', 100), { id: 's1' }, { id: 's2' }, c('y', 120), c('z', 80)];
const r2 = mezclar(mixtas);
comprueba('las sin medir quedan al final en su orden',
          r2.slice(-2).map(x => x.id).join(',') === 's1,s2',
          r2.map(x => x.id).join(','));

// con menos de 2 medidas, no se toca
const r3 = mezclar([c('u', 100), { id: 't' }]);
comprueba('con pocas medidas, la lista queda igual',
          r3.length === 2 && r3[0].id === 'u' && r3[1].id === 't');

if (fallos) { console.log('\n' + fallos + ' fallo(s)'); process.exit(1); }
console.log('\nOK: mezclar por tempo funciona');
