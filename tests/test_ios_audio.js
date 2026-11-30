/* Prueba REAL del arreglo de audio para iPhone y iPad (js/app.js).

   En iOS el AudioContext se suspende cuando la pantalla se bloquea o la
   página se va al fondo. Como el sonido pasa por el grafo de Web Audio para
   poder medirlo y dibujar la lava, si el contexto se queda suspendido la
   canción se para y NO hay quien la reanude: con la pantalla bloqueada no hay
   toques. (Es un problema documentado en howler.js: goldfire/howler.js#1234.)

   Uso: node tests/test_ios_audio.js   (desde la raíz de soundds/) */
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

/* ---------- 1) el arreglo existe ---------- */
console.log('reanudar el sonido al volver:');
comprueba('hay una función que lo hace',
  /function reanudarSonidoSiSeQuedoColgado\(/.test(APP));
comprueba('se llama al volver a verse la página',
  /visibilitychange/.test(APP)
  && /if \(!document\.hidden\) reanudarSonidoSiSeQuedoColgado\(\);/.test(APP));
comprueba('y también al mostrar la página de nuevo',
  /window\.addEventListener\('pageshow', reanudarSonidoSiSeQuedoColgado\)/.test(APP));
comprueba('y cuando el sistema pide play desde el coche o el bloqueo',
  /document\.addEventListener\('play', reanudarSonidoSiSeQuedoColgado, true\)/.test(APP));

/* ---------- 2) qué hace y qué NO hace, de verdad ---------- */
const lineas = APP.split('\n');
const i = lineas.findIndex(l =>
  l.startsWith('function reanudarSonidoSiSeQuedoColgado()'));
comprueba('se encuentra la función', i >= 0);
let j = i + 1;
while (j < lineas.length && lineas[j] !== '}') j++;
const src = i < 0 ? '' : lineas.slice(i, j + 1).join('\n');

/* Caso A: el contexto está suspendido y la música sonaba: hay que reanudar. */
const ctxA = { state: 'suspended', reanudado: 0,
               resume: function () { this.reanudado++; this.state = 'running';
                                     return Promise.resolve(); } };
const audioA = { paused: false, currentTime: 10, duration: 200,
                 play: function () { this.sonando = true; return Promise.resolve(); } };
new Function('audioCtx', 'audio',
             src + '\nreanudarSonidoSiSeQuedoColgado();')(ctxA, audioA);
comprueba('con el contexto suspendido y la música puesta, reanuda',
          ctxA.reanudado === 1, String(ctxA.reanudado));

/* Caso B: en pausa, NO se toca nada (reanudar de más dejaría la música
   sonando sin que nadie la haya pedido). */
const ctxB = { state: 'suspended', reanudado: 0,
               resume: function () { this.reanudado++; return Promise.resolve(); } };
const audioB = { paused: true, currentTime: 0, duration: 200,
                 play: function () { this.sonando = true; return Promise.resolve(); } };
new Function('audioCtx', 'audio',
             src + '\nreanudarSonidoSiSeQuedoColgado();')(ctxB, audioB);
comprueba('en pausa no reanuda nada', ctxB.reanudado === 0, String(ctxB.reanudado));
comprueba('ni hace play', audioB.sonando !== true);

/* Caso C: el contexto ya va bien: no se toca. */
const ctxC = { state: 'running', reanudado: 0,
               resume: function () { this.reanudado++; return Promise.resolve(); } };
new Function('audioCtx', 'audio',
             src + '\nreanudarSonidoSiSeQuedoColgado();')(ctxC, audioA);
comprueba('si el contexto va bien, no lo toca', ctxC.reanudado === 0);

/* Caso D: no hay contexto todavía (no se ha abierto ninguna visualización):
   no debe romperse. */
new Function('audioCtx', 'audio',
             src + '\nreanudarSonidoSiSeQuedoColgado();')(null, audioA);
comprueba('sin contexto no rompe', true);

/* ---------- 3) el empujón al audio es mínimo ---------- */
comprueba('el empujón a la canción es de una centésima de segundo',
  /\+ 0\.01/.test(src), src);
/* el empujón va DENTRO del resume: si se hiciera antes, movería la canción sin
   haber arreglado el sonido. */
comprueba('el empujón ocurre al reanudar el contexto, no antes',
  /resume\(\)\.then/.test(src));

console.log('\n' + (fallos ? 'FALLOS: ' + fallos : 'todo en verde'));
process.exit(fallos ? 1 : 0);