/* Prueba de la letra palabra por palabra (js/app.js).

   Comprueba el parseo, que es lo que de verdad decide si el karaoke va bien:
     · LRC ENRIQUECIDO (<mm:ss.cc> dentro de la línea): usa esos tiempos;
     · LRC normal: reparte las palabras dentro de la frase según sus caracteres;
     · los tiempos van en orden y dentro de la frase.

   Uso: node tests/test_letra_palabras.js   (desde soundds/)
*/
'use strict';

const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');

const INICIO = APP.indexOf('/* ================= LETRA PALABRA POR PALABRA');
const FIN = APP.indexOf('async function cargarLetra(c) {');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

console.log('letra palabra por palabra:');
if (INICIO < 0 || FIN < 0) {
  console.log('  FALLA no encuentro el módulo en js/app.js');
  process.exit(1);
}

const mod = APP.slice(INICIO, FIN);

function analizar(lrc) {
  /* El módulo engancha eventos de audio al cargar: se le pasan dobles. */
  return new Function('audio', 'document', 'window', '$', 'lrc',
                      mod + '\nreturn parseLRCpalabras(lrc);')
    ({ addEventListener: () => {}, currentTime: 0, paused: true, duration: 0 },
     { documentElement: {} }, {}, () => null, lrc);
}

/* --- 1) LRC enriquecido: los tiempos son los que trae --- */
const enriquecido = [
  '[00:10.00]<00:10.00>Hola <00:10.50>mundo <00:11.20>bonito',
  '[00:12.00]<00:12.00>Adiós'
].join('\n');
let r = analizar(enriquecido);
comprueba('encierra las dos frases', r.length === 2, String(r.length));
comprueba('la primera frase empieza en 10 s', Math.abs(r[0].t - 10) < 0.001);
comprueba('tiene 3 palabras', r[0].palabras.length === 3, String(r[0].palabras.length));
comprueba('la primera palabra en 10 s', Math.abs(r[0].palabras[0].t - 10) < 0.001,
          String(r[0].palabras[0].t));
comprueba('la segunda en 10.5 s', Math.abs(r[0].palabras[1].t - 10.5) < 0.001,
          String(r[0].palabras[1].t));
comprueba('la tercera en 11.2 s', Math.abs(r[0].palabras[2].t - 11.2) < 0.001,
          String(r[0].palabras[2].t));
comprueba('el texto de la frase está limpio',
          r[0].texto === 'Hola mundo bonito', r[0].texto);
comprueba('los tiempos van en orden',
          r[0].palabras.every((w, i) => i === 0 || w.t >= r[0].palabras[i - 1].t));

/* --- 2) LRC normal: reparto proporcional --- */
const normal = [
  '[00:20.00]Cuatro palabras aqui',
  '[00:24.00]Otra frase'
].join('\n');
r = analizar(normal);
comprueba('encierra las dos frases', r.length === 2);
comprueba('3 palabras en la primera', r[0].palabras.length === 3, String(r[0].palabras.length));
comprueba('la primera palabra cae en el inicio de la frase',
          Math.abs(r[0].palabras[0].t - 20) < 0.001, String(r[0].palabras[0].t));
comprueba('las palabras caen DENTRO de la frase (20 s a 24 s)',
          r[0].palabras.every(w => w.t >= 20 - 0.001 && w.t <= 24.001),
          r[0].palabras.map(w => w.t).join(', '));
comprueba('la última palabra cae antes de que acabe la frase',
          r[0].palabras[2].t < 24, String(r[0].palabras[2].t));
comprueba('los tiempos van en orden',
          r[0].palabras.every((w, i) => i === 0 || w.t >= r[0].palabras[i - 1].t));
comprueba('las palabras son las de la frase',
          r[0].palabras.map(w => w.texto).join(' ') === 'Cuatro palabras aqui',
          r[0].palabras.map(w => w.texto).join(' '));

/* --- 3) cosas raras: no rompe --- */
comprueba('sin letra no revienta', analizar('').length === 0);
comprueba('línea sin marca se ignora', analizar('hola que tal').length === 0);
comprueba('marca sin texto no cuenta',
          analizar('[00:05.00]   ').filter(l => l.texto).length === 0);

console.log(fallos === 0 ? '\nPRUEBA DE LA LETRA SUPERADA' : '\n' + fallos + ' FALLOS');
process.exit(fallos === 0 ? 0 : 1);