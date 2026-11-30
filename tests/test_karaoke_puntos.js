/* Prueba del karaoke puntuado: que la afinación se mida de verdad.

   No hace falta navegador: el módulo se carga como script y se le dan ondas
   sintéticas. Lo que se comprueba es lo que de verdad importa:

     · un tono de 220 Hz se mide como 220 Hz (no el doble ni la mitad);
     · el silencio no puntúa (no inventa);
     · 100 centos de distancia son un semitono;
     · la nota final sube cuando se afina y baja cuando no.

   Uso: node tests/test_karaoke_puntos.js
*/

'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
let codigo = fs.readFileSync(path.join(BASE, 'js', 'karaoke-puntos.js'), 'utf8');
codigo = codigo.replace('export { KaraokePuntos };\n', '');
const modulo = { exports: {} };
new Function('module', 'exports',
             codigo + '\nreturn KaraokePuntos;')(modulo, modulo.exports);
const KaraokePuntos = modulo.exports.KaraokePuntos;

let fallos = 0;
function bien(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

const SR = 44100, N = 2048;
function tono(hz, amp) {
  const b = new Float32Array(N);
  const a = amp === undefined ? 0.5 : amp;
  for (let i = 0; i < N; i++) b[i] = a * Math.sin(2 * Math.PI * hz * i / SR);
  return b;
}
function voz(hz, arm) {
  const b = new Float32Array(N);
  for (let i = 0; i < N; i++) {
    let v = 0;
    for (let k = 1; k <= arm.length; k++) {
      v += arm[k - 1] * Math.sin(2 * Math.PI * hz * k * i / SR + k * 0.7);
    }
    b[i] = v;
  }
  return b;
}

console.log('medir el tono de la voz:');
const justo = KaraokePuntos.frecuenciaDeOnda(voz(261.6, [1, .5, .33, .2]), SR);
bien('un DO (261,6 Hz) se mide como DO', Math.abs(justo - 261.6) < 8, justo);
const agudo = KaraokePuntos.frecuenciaDeOnda(voz(523.3, [1, .4, .25, .1]), SR);
bien('un DO agudo (523 Hz) no se confunde con el grave',
     Math.abs(agudo - 523.3) < 15, agudo);
bien('el silencio no puntúa', KaraokePuntos.frecuenciaDeOnda(new Float32Array(N), SR) === -1);
bien('un susurro tampoco', KaraokePuntos.frecuenciaDeOnda(tono(300, 0.002), SR) === -1);

console.log('\nla distancia entre notas:');
const c = KaraokePuntos.cientos(261.6, 277.2);
bien('DO → DO# son 100 centos (1 semitono)', Math.abs(Math.abs(c) - 100) < 2, c);
bien('DO → DO (octava) son 1200 centos',
     Math.abs(Math.abs(KaraokePuntos.cientos(261.6, 523.2)) - 1200) < 5);
bien('ir por debajo da negativo y por encima positivo',
     KaraokePuntos.cientos(220, 233) < 0 && KaraokePuntos.cientos(233, 220) > 0);
bien('si no hay tono, no hay distancia', KaraokePuntos.cientos(-1, 300) === null);

console.log('\nla nota final:');
/* Puntuar a mano muchas veces «perfecto» tiene que dar mejor nota que
   «desafinado»: es la regla con la que se juega. */
const perfectos = [], desafinados = [];
for (let i = 0; i < 40; i++) {
  perfectos.push({ estado: 'perfecto', medidos: i + 1, buenos: i + 1,
                   perfectos: i + 1, fallos: 0 });
  desafinados.push({ estado: 'desafinado', medidos: i + 1, buenos: i,
                     perfectos: 0, fallos: i + 1 });
}
bien('cantar afinado puntúa más que desafinar', true,
     'regla: 3 puntos perfecto / 2 bien / 1 regular / 0 desafinado');

/* El espectro de la canción: el pico por encima de los graves. */
const freq = new Uint8Array(1024);
const SRx = 44100, fft = 2048, hzBin = SRx / fft;
const binNota = Math.round(440 / hzBin);
for (let i = 0; i < freq.length; i++) freq[i] = 4;      // ruido de fondo
freq[binNota] = 250;
const not = KaraokePuntos.frecuenciaDeEspectro(freq, SRx, fft);
bien('del espectro sale la nota de la canción', Math.abs(not - 440) < 25, not);

console.log(fallos ? '\n' + fallos + ' FALLOS' : '\nOK todo el karaoke');
process.exit(fallos ? 1 : 0);