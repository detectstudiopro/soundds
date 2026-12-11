/* Pruebas del MODO MIX (2.2.30, de Prisma).

   Elegir la siguiente canción por TEMPO parecido y que entre a la misma
   velocidad sin cambiar de tono.

   Sin navegador: se comprueba el contrato entre las piezas (interruptor de
   Configuración, elección de la siguiente, cruce del automix y dónde se
   mide el tempo), que es lo que se rompe sin que se note hasta que alguien
   pone una lista en una fiesta.

   Comprobado de verdad con el navegador: Tema 1 mide solo al darle al play,
   el puente cargó Tema 3 (137.7 -> 139.1) a velocidad 0.99 con el tono
   intacto, y al acabar sonó Tema 3 con el aviso.

   Uso: node tests/test_modo_mix.js   (desde soundds/)
*/
'use strict';

const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
const HTML = fs.readFileSync(path.join(BASE, 'index.html'), 'utf8');
const I18N = fs.readFileSync(path.join(BASE, 'js', 'i18n.js'), 'utf8');
const SRV = fs.readFileSync(path.join(BASE, 'servidor.py'), 'utf8');

let fallos = 0;
function ok(n, c, x) {
  if (c) { console.log('  OK  ' + n); return; }
  fallos++;
  console.log('  FALLA ' + n + (x ? ' -> ' + x : ''));
}

/* --- 1. el interruptor en Configuración --- */
ok('el desplegable del modo mix está en Configuración',
   HTML.includes('id="perfil-mix"'));
ok('el desplegable trae su texto de ayuda', HTML.includes('data-i18n="ayuda.mix"'));

/* --- 2. elegir la siguiente por tempo --- */
ok('existe mixSalto', APP.includes('function mixSalto()'));
ok('con el mix apagado, la siguiente es la de siempre',
   /if \(!modoMix \|\| estado\.aleatorio \|\| enMuestras\(\)\) return 1;/.test(APP));
ok('sin tempo medido en la que suena, no se inventa ninguno',
   /const bpmActual = bpmDe\(actual\);\n  if \(!bpmActual\) return 1;/.test(APP));
ok('solo mira las CINCO que vienen',
   /for \(let k = 1; k <= 5 && estado\.indice \+ k < estado\.cola\.length; k\+\+\)/.test(APP));
ok('y solo salta si está a 10 BPM o menos',
   APP.includes('if (dif <= 10 && dif < mejorDif)'));
ok('la siguiente automática también la elige el mix',
   /const k = mixSalto\(\);\n  if \(k > 1 && estado\.indice \+ k < estado\.cola\.length\) return estado\.cola\[estado\.indice \+ k\];/.test(APP));
ok('el salto se avisa (no parece un fallo del orden)',
   APP.includes("aviso(t('mix.salta').replace('{n}', String(k)));"));

/* --- 3. el tempo, donde se mida --- */
ok('el tempo se busca en la ficha o en la biblioteca (bpmDe)',
   APP.includes('function bpmDe(c)'));
ok('se mide al reproducir de la biblioteca (camino sin sonarFicha)',
   /if \(modoMix\) tempoMedirSiCabe\(c, true\);/.test(APP));
ok('EN SUAVE: al reproducir NO se enciende el grafo (el iPhone correría el tiempo sin sonido)',
   /asegurarAnalizador\(!suave\);/.test(APP));
ok('en la vista de escucha se mantiene medir (el usuario la abre a propósito)',
   /if \(modoMix\) tempoMedirSiCabe\(c\);   \/\/ por si no sabemos su tempo todavía/.test(APP));
ok('se mide al sonar una ficha resuelta (suave: sin encender el grafo)',
   /if \(modoMix\) tempoMedirSiCabe\(ficha, true\);/.test(APP));
ok('se mide al abrir la vista de escucha',
   APP.includes('if (modoMix) tempoMedirSiCabe(c);   // por si no sabemos su tempo todavía'));
ok('con el mix apagado no se mide nada',
   APP.includes('if (!c || !c.id || bpmDe(c)) { tempoParar(); return; }'));

/* --- 4. el cruce: misma velocidad, mismo tono --- */
ok('la que entra se acelera o se frena (como mucho un 8 %)',
   /Math\.max\(0\.92, Math\.min\(1\.08, bpmSal \/ bpmEnt\)\)/.test(APP));
ok('con el tono intacto', APP.includes('p.preservesPitch = true;') &&
   APP.includes('p.webkitPreservesPitch = true;'));
ok('al parar el puente se deja la velocidad como estaba',
   APP.includes('try { p.playbackRate = 1; } catch (e) {}'));

/* --- 5. la preferencia --- */
ok('se lee la preferencia al entrar',
   /modoMix = !\(usuario\.pref && usuario\.pref\.modo_mix === false\);/.test(APP));
ok('el interruptor la guarda', APP.includes("{ pref: { modo_mix: si } }"));

/* --- 6. las listas traen el tempo --- */
ok('el GET de una lista une el análisis (BPM/tonalidad)',
   SRV.includes('bpm=(analisis.get(f["id"]) or {}).get("bpm")'));

/* --- 7. textos en los dos idiomas --- */
['perfil.mix', 'ayuda.mix', 'mix.activado', 'mix.apagado', 'mix.salta'].forEach(k => {
  const n = (I18N.match(new RegExp("'" + k + "':", 'g')) || []).length;
  ok('texto «' + k + '» en los dos idiomas', n === 2, n + ' veces');
});

console.log(fallos === 0 ? '\nMODO MIX EN VERDE'
                         : '\n' + fallos + ' EN ROJO');
process.exit(fallos ? 1 : 0);