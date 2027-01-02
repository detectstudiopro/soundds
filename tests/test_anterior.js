/* «Anterior» es la canción anterior, SIEMPRE (Albert, vídeo CarPlay
   02/01/2027: «Volverá» a 2:24, pulsa anterior y vuelve a 0:03 de la
   misma canción). Sustituye el comportamiento «como Spotify» del
   22/12/2026 (más de 3 s = reiniciar), que Albert ha corregido.
   Misma función para el botón de la app y MediaSession previoustrack.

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

function motorCon(segundos, indice, nCola) {
  const i = APP.indexOf('function anterior()');
  const j = APP.indexOf('function pintarPlayerVaciaTiempos()');
  if (i < 0 || j < 0) throw new Error('no encuentro anterior()');
  const cuerpo = APP.slice(i, j);
  const movidos = [];
  const buscados = [];
  const cola = Array.from({ length: nCola == null ? 3 : nCola },
                          (_, k) => ({ id: String(k + 1) }));
  const sandbox = {
    estado: { cola, indice: indice == null ? 1 : indice },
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

console.log('anterior siempre a la canción anterior:');

let m = motorCon(144);           /* el caso del vídeo: 2:24 */
m.anterior();
comprueba('a los 2:24 pasa a la anterior, no reinicia',
  m.movidos[0] === 0 && !m.buscados.length,
  JSON.stringify({ movidos: m.movidos, buscados: m.buscados }));

m = motorCon(47);
m.anterior();
comprueba('a los 47 s pasa a la anterior', m.movidos[0] === 0 && !m.buscados.length);

m = motorCon(3);
m.anterior();
comprueba('a los 3 s pasa a la anterior', m.movidos[0] === 0 && !m.buscados.length);

m = motorCon(1.2);
m.anterior();
comprueba('recién empezada pasa a la anterior', m.movidos[0] === 0);

m = motorCon(144, 0);
m.anterior();
comprueba('en la primera envuelve a la última', m.movidos[0] === 2);

m = motorCon(144, 0, 1);
m.anterior();
comprueba('con una sola canción, anterior es ella misma', m.movidos[0] === 0);

m = motorCon(144, -1, 0);
m.anterior();
comprueba('sin cola no hace nada', !m.movidos.length && !m.buscados.length);

comprueba('MediaSession usa la misma función',
  (APP.match(/setActionHandler\('previoustrack', anterior\)/g) || []).length >= 2);
comprueba('nexttrack sigue con siguiente',
  (APP.match(/setActionHandler\('nexttrack', siguiente\)/g) || []).length >= 2);
comprueba('los botones de la app usan la misma función',
  APP.includes("$('p-prior').onclick = anterior;")
  && APP.includes("$('esc-prior').onclick = anterior;"));
comprueba('anterior ya no busca el segundo 0',
  !APP.slice(APP.indexOf('function anterior()'),
             APP.indexOf('function pintarPlayerVaciaTiempos()'))
       .includes('seekTo'));

if (fallos) { console.log('\n' + fallos + ' fallos'); process.exit(1); }
console.log('\nOK anterior siempre a la canción anterior');
