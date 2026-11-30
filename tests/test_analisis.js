/* Prueba REAL del modo «Análisis» (las funciones puras de js/app.js).

   No hace falta sonido: se comprueba la matemática sobre espectros de verdad,
   incluidos los casos en los que NO se debe inventar un número.

   Uso: node tests/test_analisis.js   (desde la raíz de soundds/) */
'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* ---------- 1) el modo está en la interfaz ---------- */
console.log('modo «Análisis»:');
const INDEX = fs.readFileSync(path.join(BASE, 'index.html'), 'utf8');
comprueba('hay botón de Análisis en la barra de modos',
  /data-modo="analisis"/.test(INDEX));
comprueba('hay panel para el modo Análisis',
  /class="esc-panel"[^>]*data-modo="analisis"/.test(INDEX));
comprueba('los seis números tienen sitio',
  ['x-an-energia', 'x-an-brillo', 'x-an-graves', 'x-an-medios',
   'x-an-agudos', 'x-an-pulso'].every(id => INDEX.includes('id="' + id + '"')));

/* ---------- 2) el cambio de modo lo arranca y lo para ---------- */
comprueba('cambiarModoEscucha arranca el análisis', /if \(m === 'analisis'\) arrancarAnalisis\(\);/.test(APP));
comprueba('y lo para al salir', /else pararAnalisis\(\);/.test(APP));

/* ---------- 3) extraer las funciones puras ---------- */
const lineas = APP.split('\n');
/* Una función empieza en su línea y acaba justo antes de la siguiente
   declaración a nivel de módulo (function/const/let/var). */
function funcion(nombre) {
  const i = lineas.findIndex(l => l.startsWith('function ' + nombre + '('));
  if (i < 0) { comprueba('se encuentra function ' + nombre, false); return ''; }
  let j = i + 1;
  while (j < lineas.length
         && !/^(function |const |let |var )/.test(lineas[j])) j++;
  comprueba('se encuentra function ' + nombre, true);
  return lineas.slice(i, j).join('\n');
}
const fRasgos = funcion('xRasgosDeEspectro');
const fBandas = funcion('xBandasDeEspectro');
const fPulso = funcion('xPulsoDeIntervalos');
const fIntervalos = funcion('xIntervalosDeGolpes');
const fFlujo = funcion('xFlujoEspectral');
const fUmbral = funcion('xUmbralFlujo');

const codigo = [fRasgos, fBandas, fPulso, fIntervalos, fFlujo, fUmbral].join('\n')
  + '\nreturn { rasgos: xRasgosDeEspectro, bandas: xBandasDeEspectro,'
  + ' pulso: xPulsoDeIntervalos, intervalos: xIntervalosDeGolpes,'
  + ' flujo: xFlujoEspectral, umbral: xUmbralFlujo };';
const fn = new Function(codigo)();

/* ---------- 4) sin espectro no hay números ---------- */
console.log('sin datos:');
comprueba('espectro vacío → null', fn.rasgos([]) === null);
comprueba('sin espectro → null', fn.rasgos(null) === null);
comprueba('bandas sin espectro → null', fn.bandas(null) === null);

/* ---------- 5) espectro de silencio ---------- */
console.log('silencio:');
const silencio = new Array(64).fill(0);
const rS = fn.rasgos(silencio);
comprueba('la energía es 0', rS && rS.energia === 0, JSON.stringify(rS));
/* sin sonido las tres bandas están a 0 y no inventan reparto */
const bS = fn.bandas(silencio);
comprueba('las tres bandas a 0', bS.graves === 0 && bS.medios === 0
  && bS.agudos === 0, JSON.stringify(bS));
/* sin golpes no hay pulso que medir */
comprueba('sin golpes no se inventa un pulso',
  fn.pulso(fn.intervalos([], 10000, 5000)) === null);
comprueba('con pocos intervalos tampoco', fn.pulso([500, 495]) === null);
/* intervalos que no se parecen: eso no es un pulso, es ruido */
comprueba('intervalos desiguales no dan pulso',
  fn.pulso([200, 900, 250, 850, 300]) === null,
  String(fn.pulso([200, 900, 250, 850, 300])));

/* ---------- 6) espectro lleno ---------- */
console.log('sonido lleno:');
const lleno = new Array(64).fill(255);
const rL = fn.rasgos(lleno);
comprueba('la energía llega al tope', rL && rL.energia === 1, JSON.stringify(rL));
/* El reparto es en porcentaje. Con todo al máximo toca un tercio cada banda;
   el tercio de agudos lleva una banda más porque 64 no se parte en tres
   iguales: se comprueba contra el reparto exacto del analizador. */
const bL = fn.bandas(lleno);
comprueba('un tercio para cada banda',
  Math.abs(bL.graves - 21 / 64) < 0.001 && Math.abs(bL.medios - 21 / 64) < 0.001
  && Math.abs(bL.agudos - 22 / 64) < 0.001, JSON.stringify(bL));
comprueba('las tres bandas suman el 100 %',
  Math.abs(bL.graves + bL.medios + bL.agudos - 1) < 0.0001);

/* ---------- 7) graves frente a agudos ---------- */
console.log('reparto de frecuencias:');
const graves = new Array(64).fill(0);
for (let i = 0; i < 20; i++) graves[i] = 250;
const agudos = new Array(64).fill(0);
for (let i = 44; i < 64; i++) agudos[i] = 250;
const bg = fn.bandas(graves), ba = fn.bandas(agudos);
comprueba('con graves: los graves mandan', bg.graves > 0.9 && bg.agudos === 0,
  JSON.stringify(bg));
comprueba('con agudos: los agudos mandan', ba.agudos > 0.9 && ba.graves === 0,
  JSON.stringify(ba));
comprueba('el reparto siempre suma 1',
  Math.abs(bg.graves + bg.medios + bg.agudos - 1) < 0.0001
  && Math.abs(ba.graves + ba.medios + ba.agudos - 1) < 0.0001);
/* un silencio a medias (bandas casi nulas) tampoco reparte raro */
const casi = fn.bandas([0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
comprueba('un golpe mínimo no rompe el reparto',
  casi && Math.abs(casi.graves + casi.medios + casi.agudos - 1) < 0.0001,
  JSON.stringify(casi));

/* ---------- 7) el flujo: cómo se detecta un golpe ---------- */
console.log('flujo espectral:');
const A = new Array(64).fill(20);
const B = new Array(64).fill(60);
comprueba('si el sonido sube, hay flujo', fn.flujo(A, B) > 0.1,
  String(fn.flujo(A, B)));
comprueba('si baja, no hay flujo (bajar no es un golpe)', fn.flujo(B, A) === 0);
comprueba('si nada cambia, no hay flujo', fn.flujo(A, A) === 0);
comprueba('sin espectro anterior el flujo es 0', fn.flujo(null, B) === 0);
comprueba('espectros de tamaños distintos: 0 y no revienta',
  fn.flujo([1, 2], [1, 2, 3]) === 0);
/* el umbral se adapta a la canción */
const flujosSuaves = [];
for (let i = 0; i < 60; i++) flujosSuaves.push(0.001 + (i % 3) * 0.0005);
const flujosFuertes = [];
for (let i = 0; i < 60; i++) flujosFuertes.push(0.02 + (i % 3) * 0.004);
const uS = fn.umbral(flujosSuaves), uF = fn.umbral(flujosFuertes);
comprueba('el umbral sube con una canción más bestia',
  uS !== null && uF !== null && uF > uS * 5, uS + ' vs ' + uF);
comprueba('un flujo normal en una canción no es un golpe',
  fn.flujo(A, B) > uS);
comprueba('sin flujos no hay umbral', fn.umbral([]) === null);

/* ---------- 8) el pulso: se mide, no se adivina ---------- */
console.log('pulso:');
/* un golpe cada 500 ms = 120 ppm: lo que da una canción normal */
const lento = [];
for (let i = 0; i < 12; i++) lento.push(i * 500);
comprueba('un pulso de 120 ppm se mide', fn.pulso(fn.intervalos(lento, 6000, 5000)) === 120,
  String(fn.pulso(fn.intervalos(lento, 6000, 5000))));
/* 90 ppm: un golpe cada 667 ms */
const medio = [];
for (let i = 0; i < 10; i++) medio.push(i * 667);
comprueba('un pulso de 90 ppm se mide', fn.pulso(fn.intervalos(medio, 7000, 5000)) === 90,
  String(fn.pulso(fn.intervalos(medio, 7000, 5000))));
/* un intervalo perdido no cambia la medida: se usa la mediana */
/* cinco intervalos iguales: el 100 % son parecidos, así que la medida vale */
const estables = [500, 500, 500, 500, 500, 500];
comprueba('un golpe perdido no cambia la medida',
  fn.pulso(fn.intervalos([0, 500, 1000, 2500, 3000, 3500, 4000, 4500], 4600, 9000)) === 120,
  String(fn.pulso(fn.intervalos([0, 500, 1000, 2500, 3000, 3500, 4000, 4500], 4600, 9000))));
comprueba('con intervalos estables la medida se mantiene',
  fn.pulso(estables) === 120, String(fn.pulso(estables)));
/* fuera de rango: no es una canción */
const rapidisimo = [80, 80, 80, 80, 80, 80, 80];
comprueba('algo imposiblemente rápido no se da como pulso',
  fn.pulso(rapidisimo) === null, String(fn.pulso(rapidisimo)));
const lentisimo = [5000, 5000, 5000, 5000, 5000];
comprueba('algo imposiblemente lento tampoco', fn.pulso(lentisimo) === null,
  String(fn.pulso(lentisimo)));
comprueba('intervalos negativos se descartan', fn.pulso([-5, -5, -5, -5]) === null);
/* la ventana: lo de hace más de 5 s no cuenta */
comprueba('los golpes viejos se olvidan',
  fn.pulso(fn.intervalos([0, 500, 1000], 99999, 5000)) === null);

/* ---------- 9) nada de divisiones por cero ---------- */
console.log('robustez:');
comprueba('espectro de un solo valor no revienta',
  (() => { try { fn.rasgos([7]); return true; } catch (e) { return false; } })());
comprueba('bandas con número impar de bandas no revientan',
  (() => { try { fn.bandas([1, 2, 3, 4, 5, 6, 7]); return true; }
           catch (e) { return false; } })());

console.log('\n' + (fallos ? 'FALLOS: ' + fallos : 'todo en verde'));
process.exit(fallos ? 1 : 0);