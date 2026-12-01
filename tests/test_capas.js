/* Orden de apilamiento: los diálogos tienen que verse SOBRE la pantalla de
   escucha, y los avisos sobre todo lo demás.

   Incidencia del 30/11/2026, móvil de Albert: «que hace dormir y radio
   d'aquest artista? no veo que haga nada». No era que no hicieran nada: era
   que NO SE VEÍAN. La pantalla de escucha es `.capa.capa-escucha` y tenía
   `z-index: 95`, por encima de `.capa` (90, los 17 diálogos) y de `.aviso`
   (80, el mensaje flotante). Todo lo que se abriera desde dentro de la
   escucha —«Dormir», «Ayuda», «Config», el juego, la cola— nacía detrás.

   Uso: node tests/test_capas.js   (desde la raíz de soundds/) */
'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const CSS = fs.readFileSync(path.join(BASE, 'css', 'acceso.css'), 'utf8');
const CSS2 = fs.readFileSync(path.join(BASE, 'css', 'soundds.css'), 'utf8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* El z-index de un selector, mirando el bloque que le sigue. */
function zDe(css, selector) {
  const i = css.indexOf(selector + ' {');
  if (i < 0) return null;
  const bloque = css.slice(i, css.indexOf('}', i));
  const m = bloque.match(/z-index:\s*(\d+)/);
  return m ? Number(m[1]) : null;
}

console.log('orden de apilamiento:');
const escucha = zDe(CSS, '.capa-escucha');   // la pantalla de escucha
const capa = zDe(CSS, '.capa');              // los diálogos
const aviso = zDe(CSS, '.aviso');            // el mensaje flotante

comprueba('se encuentra .capa-escucha (la pantalla de escucha)', escucha !== null);
comprueba('se encuentra .capa (los diálogos)', capa !== null);
comprueba('se encuentra .aviso (el mensaje flotante)', aviso !== null);

if (escucha !== null && capa !== null && aviso !== null) {
  /* El fallo era justo este: escucha por encima de los diálogos. */
  comprueba('la pantalla de escucha NO tapa los diálogos',
            escucha < capa, 'escucha=' + escucha + ' diálogos=' + capa);
  comprueba('la pantalla de escucha NO tapa los avisos',
            escucha < aviso, 'escucha=' + escucha + ' aviso=' + aviso);
  /* Pero tiene que seguir tapando la app: la navegación de abajo. */
  const nav = zDe(CSS2, '.nav');
  if (nav !== null) {
    comprueba('sigue tapando la navegación de abajo',
              escucha > nav, 'escucha=' + escucha + ' nav=' + nav);
  }
  /* Y el aviso, el más alto de todos: se vea desde donde se vea. */
  const acceso = zDe(CSS, '.acceso');
  if (acceso !== null) {
    comprueba('el aviso se ve incluso sobre la pantalla de acceso',
              aviso > acceso, 'aviso=' + aviso + ' acceso=' + acceso);
  }
}

/* El diálogo de «Dormir» se crea con className = 'capa': comprobar que el
   código sigue haciéndolo así y no con otra clase sin z-index. */
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
console.log('el diálogo de Dormir:');
comprueba('se crea con la clase «capa» (la que tiene z-index)',
  /caja\.className = 'capa'/.test(APP.slice(APP.indexOf('function elegirTiempo') - 400,
                                            APP.indexOf('function elegirTiempo') + 900)));

if (fallos) {
  console.log('\nFALLAS: ' + fallos);
  process.exit(1);
}
console.log('\nOK los diálogos y los avisos se ven sobre la pantalla de escucha');
/* ---------- El Dalí no debe quedarse en negro ----------
 * El motor tiene dos caminos para avanzar (el requestAnimationFrame y un
 * temporizador de respaldo). Si cada uno lee el reloj a su manera, la resta
 * da un número absurdo y la franja se pinta fuera del lienzo: negro total,
 * sin error. */
'use strict';
const fs2 = require('fs');
const path2 = require('path');
const DER = fs2.readFileSync(path2.join(path2.dirname(module.filename),
                                        '..', 'js', 'derretir.js'), 'utf8');

console.log('motor del Dalí:');
// sin comentarios: si no, el que EXPLICA el fallo cuenta como fallo otra vez
const soloBucle = DER.slice(DER.indexOf('Derretir.prototype.arrancar'),
                            DER.indexOf('Derretir.prototype.parar'))
                     .replace(/\/\*[\s\S]*?\*\//g, '')
                     .replace(/\/\/[^\n]*/g, '');
comprueba('hay UNA sola lectura de reloj, compartida por los dos caminos',
  (soloBucle.match(/performance\.now\(\)/g) || []).length === 1 &&
  !/Date\.now\(\)/.test(soloBucle),
  'los caminos leen el reloj cada uno por su cuenta');
comprueba('el bucle y el temporizador pasan por la misma función',
  (soloBucle.match(/darPaso\(this\)/g) || []).length === 2,
  'no comparten el avance del tiempo');
comprueba('el salto de tiempo está acotado (ni negativo ni exagerado)',
  /Math\.max\(0, Math\.min\(0\.05/.test(DER));
comprueba('el tiempo solo arranca cuando hay una medida anterior',
  /anterior < 0 \? 0/.test(DER));

if (fallos) {
  console.log('\nFALLAS: ' + fallos);
  process.exit(1);
}
console.log('\nOK el Dalí usa un solo reloj y no se sale del lienzo');
