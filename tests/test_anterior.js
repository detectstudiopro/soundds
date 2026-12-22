/* «Anterior» como Spotify (Albert, 22/12/2026, en CarPlay): si la canción
   lleva más de 3 s, vuelve al principio; si acaba de empezar, pasa a la
   anterior. Es la misma función para el botón de la app y para
   MediaSession (previoustrack).

   Uso: node tests/test_anterior.js   (desde la raíz de soundds/) */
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

function motorCon(segundos) {
  const i = APP.indexOf('function anterior()');
  const j = APP.indexOf('function pintarPlayerVaciaTiempos()');
  if (i < 0 || j < 0) throw new Error('no encuentro anterior()');
  const cuerpo = APP.slice(i, j);
  const movidos = [];
  const buscados = [];
  const sandbox = {
    estado: { cola: [{ id: '1' }, { id: '2' }, { id: '3' }], indice: 1 },
    audio: { currentSrc: 'x', src: 'x', currentTime: segundos },
    player: { seekTo: (t) => buscados.push(t) },
    mover: (n) => movidos.push(n),
    pintarTiempos: () => {},
    publicarPosicionSistema: () => {},
  };
  const claves = Object.keys(sandbox);
  /* eslint-disable-next-line no-new-func */
  const fn = new Function(claves.join(','), cuerpo + '\nreturn anterior;');
  return { anterior: fn(...claves.map(k => sandbox[k])), movidos, buscados };
}

console.log('anterior como Spotify:');

let m = motorCon(47);
m.anterior();
comprueba('a los 47 s reinicia la canción', m.buscados[0] === 0 && !m.movidos.length);

m = motorCon(3);
m.anterior();
comprueba('a los 3 s justos pasa a la anterior', m.movidos[0] === 0 && !m.buscados.length);

m = motorCon(1.2);
m.anterior();
comprueba('recién empezada pasa a la anterior', m.movidos[0] === 0);

comprueba('MediaSession usa la misma función',
  (APP.match(/setActionHandler\('previoustrack', anterior\)/g) || []).length >= 2);
comprueba('los botones de la app usan la misma función',
  APP.includes("$('p-prior').onclick = anterior;")
  && APP.includes("$('esc-prior').onclick = anterior;"));

if (fallos) { console.log('\n' + fallos + ' fallos'); process.exit(1); }
console.log('\nOK anterior como Spotify');
