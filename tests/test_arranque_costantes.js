/* Ninguna constante de nivel superior puede REASIGNARSE.
 *
   Incidencia del 30/11/2026, móvil de Albert (Els Catarres):

       const letraMarcada = { i: -1, j: -1 };   // línea 9698
       ...
       letraMarcada = { i, j };                 // línea 9685

   Reasignar una `const` es un TypeError. Chrome lo dice en español corriente
   («Assignment to constant variable»), pero Safari lo dice en inglés raro
   («Attempted to assign to readonly property») y además lo lanza en CADA
   `timeupdate` de cada canción con letra palabra por palabra. Con eso, la
   pantalla de escucha se queda a medias y no hay nada en la consola del móvil
   que ayude.

   Node no lo ve: `node --check` solo mira sintaxis, y esto es de tiempo de
   ejecución. Este test compara las declaraciones con las asignaciones.

   Uso: node tests/test_arranque_costantes.js   (desde la raíz de soundds/) */
'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
const CSS = fs.readFileSync(path.join(BASE, 'css', 'acceso.css'), 'utf8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

const lineas = APP.split('\n');

/* ---------- 1) constantes de nivel superior y sus reasignaciones ---------- */
console.log('constantes de nivel superior:');
const constsGlobal = {};
const localesPorNombre = {};
lineas.forEach((l, n) => {
  const m = l.match(/^\s*(?:export\s+)?(?:async\s+)?(const|let|var)\s+([A-Za-z_$][\w$]*)\s*=/);
  if (!m) return;
  const nombre = m[2];
  if (n === 0 || (m[1] === 'const' && !/^\s/.test(l))) {
    constsGlobal[nombre] = n + 1;                 // columna 0: ámbito del módulo
  } else {
    (localesPorNombre[nombre] = localesPorNombre[nombre] || []).push(n + 1);
  }
});
comprueba('hay constantes de nivel superior que mirar',
          Object.keys(constsGlobal).length > 0);

/* Una reasignación REAL es `letraMarcada = …` en la columna 0: la variable
   ENTERA, no una propiedad suya (`estado.cola = …`, `OLA.raf = …` son legales
   con const). Una asignación DENTRO de una función con sangría puede estar
   tocando una variable local del mismo nombre: solo se marca cuando el nombre
   no tiene ninguna declaración local en todo el fichero. */
const reasignadas = [];
lineas.forEach((l, n) => {
  if (!/^\s{0,20}[A-Za-z_$][\w$]*\s*=(?!=)/.test(l)) return;
  const m = l.match(/^\s{0,20}([A-Za-z_$][\w$]*)\s*=(?!=)/);
  const v = m[1];
  if (!constsGlobal[v] || n + 1 === constsGlobal[v]) return;
  if (localesPorNombre[v] && /^\s+/.test(l)) return;   // hay local: puede ser esa
  reasignadas.push(v + ': const en ' + constsGlobal[v] +
                   ' pero se reasigna en ' + (n + 1) + ' → ' + l.trim());
});
comprueba('ninguna constante de nivel superior se reasigna',
          reasignadas.length === 0, reasignadas.join(' | '));

/* La que mordió a Albert, por nombre, para que no vuelva ni cambiada de
   sitio: se declara junto a sus hermanas y se REASIGNA en letraMarcarPalabra. */
console.log('la del incidencia de Els Catarres:');
comprueba('letraMarcada se declara con `let`, no con `const`',
  lineas.some(l => /^\s*let letraMarcada\s*=/.test(l)));
const desde = APP.indexOf('function letraMarcarPalabra');
const hasta = APP.indexOf('\nfunction ', desde + 10);
const cuerpo = desde < 0 || hasta < 0 ? '' : APP.slice(desde, hasta);
comprueba('se encuentra function letraMarcarPalabra', desde >= 0);
comprueba('letraMarcarPalabra la reasigna (y por eso tiene que ser `let`)',
  /letraMarcada = \{/.test(cuerpo));

/* ---------- 2) la fila de pestañas no depende del scroll horizontal ----------
 * 1.6.3 la dejó con `overflow-x: auto` + `scroll-snap-align: center`. En el
 * iPhone de Albert la fila ENTERA desaparecía (se quedaba a cero de alto), y
 * con ella las seis pestañas. `flex-wrap: wrap` no depende de eso. */
console.log('la fila de pestañas (.esc-modos):');
/* Sin comentarios: si no, los comentarios que explican justo este fallo
   contarían como fallo otra vez. */
const cssLimpio = CSS.replace(/\/\*[\s\S]*?\*\//g, '');
const iCss = cssLimpio.indexOf('.esc-modos {');
const bloque = iCss < 0 ? '' : cssLimpio.slice(iCss, cssLimpio.indexOf('}', iCss));
comprueba('existe la regla .esc-modos', bloque.length > 0);
if (bloque) {
  comprueba('envuelve con flex-wrap (la que no cabe, baja de fila)',
            /flex-wrap:\s*wrap/.test(bloque));
  comprueba('NO depende de scroll horizontal (lo que se la llevaba en el iPhone)',
            !/overflow-x/.test(bloque));
  comprueba('NO lleva scroll-snap', !/scroll-snap/.test(cssLimpio));
  comprueba('los botones no se comprimen hasta desaparecer',
            /\.esc-modos button \{[^}]*flex:\s*0 1 auto/.test(cssLimpio));
}

if (fallos) {
  console.log('\nFALLAS: ' + fallos);
  process.exit(1);
}
console.log('\nOK ninguna constante se reasigna y las pestañas no dependen del scroll');