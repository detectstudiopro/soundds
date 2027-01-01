/* 5.0.24 (Albert 01/01/2027): «torna a tallar les cançons, abans que
   acabin i continua sent +10 i -10 a android».
   Causas: (1) el final se decidía con la duración de la FICHA; si es
   más corta que el audio real, se saltaba antes de acabar.
   (2) AUTOMIX venía activo a 3 s por defecto: fundía cada final y el
   segundo <audio> del puente hacía que Chrome repusiera seek ±10 en
   Android Auto. Uso: node tests/test_5024_tall_i_android.js */
'use strict';
const fs = require('fs');
const path = require('path');
const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
let fallos = 0;
function ok(q, c) { console.log((c ? '  OK  ' : '  FALLA ') + q); if (!c) fallos++; }
function extraer(inicio, fin) {
  const i = APP.indexOf(inicio); if (i < 0) { console.error('no ' + inicio); process.exit(2); }
  const j = APP.indexOf(fin, i); return APP.slice(i, j) + fin;
}
/* duracionFinReal ejecutada de verdad */
const srcFin = extraer('function duracionFinReal()', '\n}\n');
function finCon(durAudio, durFicha) {
  const fn = new Function('audio', 'sonandoAhora', 'duracionFiable',
    srcFin + '; return duracionFinReal();');
  return fn({ duration: durAudio }, { duracion: durFicha }, () => durFicha);
}
ok('ficha corta (180) y audio real 240: manda el audio, no corta',
   finCon(240, 180) === 240);
ok('estimación absurda (600 vs ficha 240): manda la ficha',
   finCon(600, 240) === 240);
ok('sin duración de elemento: ficha', finCon(NaN, 240) === 240);
ok('audio y ficha iguales: esa', finCon(243, 243) === 243);
/* los tres caminos de final usan duracionFinReal */
ok('vigía del final usa duración real',
   APP.slice(APP.indexOf('function vigiaDelFinal'))
      .slice(0, 9000).includes('const dur = duracionFinReal();'));
ok('respaldo timeupdate usa duración real',
   APP.includes('const durF = duracionFinReal();'));
ok('respaldo intervalo usa duración real',
   APP.includes('const dur = duracionFinReal(); if (!dur) return;'));
/* automix apagado por defecto */
ok('AUTOMIX nace apagado', /const AUTOMIX = \{[\s\S]{0,600}activo: false/.test(APP));
const srcCross = extraer('function crossfadeAplicar(n)', '\n}\n');
function crossCon(n) {
  const AUTOMIX = { activo: true, segundos: 3 };
  const fn = new Function('AUTOMIX', '$', 'automixPararPuente',
    srcCross + '; crossfadeAplicar(arguments[3]); return AUTOMIX;');
  return fn(AUTOMIX, () => null, () => {}, n);
}
ok('sin preferencia: sin fundido', crossCon(undefined).activo === false);
ok('preferencia null: sin fundido', crossCon(null).activo === false);
ok('preferencia 0: sin fundido', crossCon(0).activo === false);
ok('elegido 6 a mano: fundido 6', crossCon(6).activo === true && crossCon(6).segundos === 6);
/* puente: al sonar borra seek y republica sesión principal */
const iPuente = APP.indexOf('await p.play();');
const trozo = APP.slice(iPuente, iPuente + 1400);
ok('puente borra seek± al sonar', trozo.includes("'seekbackward', 'seekforward'"));
ok('puente republica sesión principal (seekto barra 5.0.26)', trozo.includes('publicarMediaSession(cAct'));
ok('puente republica sesión principal', trozo.includes("publicarMediaSession(cAct, 'playing')"));
console.log(fallos ? fallos + ' fallos' : 'todo verde');
process.exit(fallos ? 1 : 0);
