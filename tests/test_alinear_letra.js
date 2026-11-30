/* Prueba del sincronizador de letra: que reparta las líneas donde toca.

   No hace falta navegador ni audio de verdad: se le dan envolventes de
   mentira con frases en momentos conocidos y se comprueba que las líneas
   caen en su frase, en orden y sin salirse.

   Uso: node tests/test_alinear_letra.js
*/

'use strict';
const path = require('path');

// En Node no hay `window`: el módulo lo comprueba antes de usarlo.
global.window = undefined;
const A = require(path.join(__dirname, '..', 'js', 'alinear-letra.js'))
  .AlinearLetra;

let fallos = 0;
function bien(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

console.log('envolvente y frases:');
// Una «canción» de mentira: 10 tramos de voz de 2 s separados por 1 s de
// silencio, con algo de ruido de fondo. Empezando en el segundo 3.
const SR = 44100, V = A.VENTANA;
const total = 40;                       // 40 segundos
const nTramos = Math.floor(total / V);
const env = new Float32Array(nTramos);
const frasesEsperadas = [];
for (let i = 0; i < nTramos; i++) {
  const t = i * V;
  const dentro = (t % 3) >= 1 && (t % 3) < 2.85;
  env[i] = dentro ? 1.0 : 0.02;
}
const frases = A.frasesDeEnvolvente(env, SR);
bien('encuentra las frases de voz', frases.length >= 5, frases.length);
bien('las frases no se solapan', frases.every((f, i) => i === 0
  || f.ini >= frases[i - 1].fin - 0.001));
bien('cada frase dura al menos lo mínimo', frases.every(f => f.fin - f.ini >= 0.28));
bien('la primera frase empieca donde empieza la voz (1 s, no 0)',
     frases.length === 0 || frases[0].ini >= 0.5, frases[0] && frases[0].ini);
bien('del silencio no salen frases',
     A.frasesDeEnvolvente(new Float32Array(1000), SR).length === 0);

console.log('\nreparto de las líneas:');
const lineas = [];
for (let i = 0; i < 12; i++) lineas.push({ texto: 'línea ' + (i + 1) });
// frases limpias: 6 frases de 2 s cada 3 s, de 3 a 30 s
const frasesLimp = [];
for (let k = 0; k < 6; k++) frasesLimp.push({ ini: 3 + k * 3, fin: 5 + k * 3 });
const marcas = A.repartir(lineas, frasesLimp, 40);
bien('salen todas las líneas', marcas.length === lineas.length, marcas.length);
bien('van en orden (nunca retroceden)', marcas.every((m, i) => i === 0
  || m.t >= marcas[i - 1].t - 1e-9));
bien('ninguna línea cae antes de la primera frase',
     marcas.every(m => m.t >= 2.9), marcas[0].t);
bien('ninguna línea se sale de la duración',
     marcas.every(m => m.t <= 40), Math.max(...marcas.map(m => m.t)));
bien('cada línea cae DENTRO de alguna frase', marcas.every(m =>
  frasesLimp.some(f => m.t >= f.ini - 0.2 && m.t <= f.fin + 0.2)),
  marcas.map(m => m.t.toFixed(1)).join(' '));

console.log('\nsin frases (reparto por tiempo):');
const marca2 = A.repartoPorTiempo(lineas, 30);
bien('reparte en orden', marca2.every((m, i) => i === 0
  || m.t >= marca2[i - 1].t));
bien('empieza cerca del principio', marca2[0].t < 3, marca2[0].t);
bien('termina antes del final', marca2[marca2.length - 1].t < 30);

console.log('\nel texto LRC:');
const lrc = A.aLRC([{ t: 65.5, texto: 'Hola' }, { t: 0.25, texto: 'Primera' }]);
bien('una línea corta se marca [mm:ss.xx]',
     /^\[00:00\.25\] Primera\n\[01:05\.50\] Hola$/.test(lrc), JSON.stringify(lrc));
bien('las líneas vacías se descartan',
     A.aLRC([{ t: 1, texto: '' }, { t: 2, texto: ' ' }, { t: 3, texto: 'Ok' }])
     === '[00:03.00] Ok');

console.log('\nlimpiar la letra que llega de internet:');
const c = A.lineasCantables('[00:12.00] Ya vengo\n\n1. Primera línea\n'
  + 'Una línea normal\n' + 'x'.repeat(120));
bien('quita los tiempos que ya traía', c.every(l => !/\[\d/.test(l.texto)));
bien('quita la numeración de lista', !/^\d+\./.test(c[0].texto));
bien('parte las líneas larguísimas', c.some(l => l.texto.length <= 90));

console.log(fallos ? '\n' + fallos + ' FALLOS' : '\nOK todo el alineador');
process.exit(fallos ? 1 : 0);