/* Prueba del CASSETTE (pestaña «Cassette» de la pantalla de escucha).

   Cubre lo que pidió Albert el 03/12/2026:

     1. la etiqueta lleva el TÍTULO y el ARTISTA de la canción que suena;
     2. se rellena al cambiar de canción (no se queda con la anterior);
     3. la letra es ESCRITA A MANO de verdad (Caveat incrustada, ligada), con
        la fuente servida y declarada;
     4. el cassette está CENTRADO (el fallo era un comentario sin cerrar que
        se comía las reglas: se comprueba que el CSS de la cinta existe);
     5. las bobinas son las nuevas, con dientes y eje.

   Uso: node tests/test_cassette.js   (desde soundds/) */

'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'UTF8');
const CSS = fs.readFileSync(path.join(BASE, 'css', 'acceso.css'), 'UTF8');
const INDEX = fs.readFileSync(path.join(BASE, 'index.html'), 'UTF8');
const SVG = fs.readFileSync(path.join(BASE, 'img', 'cinta-bob.svg'), 'UTF8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* ---------- 1 y 2) la etiqueta: título y artista, al día ---------- */
console.log('la etiqueta del cassette:');
comprueba('hay huecos para el título y el artista',
          INDEX.includes('id="cinta-et-tit"') && INDEX.includes('id="cinta-et-art"'));
comprueba('existe la función que la rellena',
          APP.includes('function cintaEtiqueta(c)'));
const fn = APP.slice(APP.indexOf('function cintaEtiqueta(c)'),
                     APP.indexOf('function cintaEtiqueta(c)') + 700);
comprueba('escribe el TÍTULO', fn.includes("tit.textContent = t"));
comprueba('escribe el ARTISTA', fn.includes("art.textContent = a"));
comprueba('sin canción, la etiqueta queda vacía (no inventa)',
          fn.includes('tit.hidden = !t'));

/* Se rellena al cambiar de canción Y al abrir el modo. */
const actualizar = APP.slice(APP.indexOf('function actualizarEscucha(c)'),
                             APP.indexOf('function actualizarEscucha(c)') + 1200);
comprueba('se rellena cuando cambia la canción',
          actualizar.includes('cintaEtiqueta(c)'));
comprueba('y también al abrir el cassette',
          APP.includes('cintaEtiqueta(cancionSonando());'));

/* ---------- 3) la letra escrita a mano ---------- */
console.log('letra de escribir a mano:');
comprueba('la fuente Caveat va INCRUSTADA (@font-face)',
          /@font-face[\s\S]{0,200}Caveat/.test(CSS));
comprueba('y está el fichero en fonts/',
          fs.existsSync(path.join(BASE, 'fonts', 'Caveat-etiqueta.ttf')));
const fichero = fs.existsSync(path.join(BASE, 'fonts', 'Caveat-etiqueta.ttf'))
  ? fs.readFileSync(path.join(BASE, 'fonts', 'Caveat-etiqueta.ttf')) : Buffer.alloc(0);
comprueba('el fichero es una fuente de verdad (TTF)',
          fichero.length > 50000 && fichero.slice(0, 4).toString('hex') === '00010000');
comprueba('la etiqueta usa la fuente con letras ligadas',
          /\.cinta-etiqueta \{[\s\S]{0,700}font-family:\s*'Caveat'/.test(CSS));
comprueba('el título se inclina un poco, como escrito a mano',
          /\.cinta-etiqueta b \{[\s\S]{0,300}rotate\(-/.test(CSS));
/* Los títulos largos NUNCA se desbordan (Albert, 03/12/2026). */
comprueba('el título se corta a DOS líneas como máximo',
          /\.cinta-etiqueta b \{[\s\S]{0,300}-webkit-line-clamp:\s*2/.test(CSS));
comprueba('y con puntos suspensivos si sobra',
          /\.cinta-etiqueta b \{[\s\S]{0,400}text-overflow:\s*ellipsis/.test(CSS));
comprueba('la etiqueta y el artista recortan, no desbordan',
          /\.cinta-etiqueta span \{[\s\S]{0,400}text-overflow:\s*ellipsis/.test(CSS)
          && /\.cinta-etiqueta \{[\s\S]{0,300}overflow/.test(CSS) === false
            || /\.cinta-etiqueta span \{[\s\S]{0,400}overflow:\s*hidden/.test(CSS));
comprueba('está anotada en TERCEROS (licencia OFL)',
          fs.readFileSync(path.join(BASE, 'TERCEROS.md'), 'UTF8')
            .includes('Caveat'));

/* ---------- 4) centrado y con cuerpo ---------- */
console.log('el cassette centrado y con cuerpo:');
comprueba('las reglas del cassette NO las tapa un comentario roto',
          !/\.esc-panel\[data-modo="karaoke"\] \/\*/.test(CSS));
comprueba('la fila de bobinas se centra',
          /\.cinta-bobinas \{[\s\S]{0,200}justify-content:\s*center/.test(CSS));
comprueba('el cuerpo del cassette es un plástico oscuro',
          /\.cinta \{[\s\S]{0,600}linear-gradient/.test(CSS));
comprueba('lleva etiqueta y tornillos',
          INDEX.includes('cinta-etiqueta') && INDEX.includes('cinta-tornillos'));

/* ---------- 5) las bobinas nuevas ---------- */
console.log('las bobinas parecen de verdad:');
comprueba('tienen los SEIS dientes',
          (SVG.match(/<rect/g) || []).length === 6);
comprueba('y el eje metálico del centro',
          SVG.includes('eje') && SVG.includes('r="7.5"'));
comprueba('la cinta enrollada se ve como celuloide',
          SVG.includes('cintaRoll'));

console.log('\n' + (fallos ? 'FALLOS: ' + fallos : 'OK el cassette'));
process.exit(fallos ? 1 : 0);