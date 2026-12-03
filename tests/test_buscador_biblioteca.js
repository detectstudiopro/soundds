/* Prueba del BUSCADOR DE LA BIBLIOTECA y del campo del código del dúo.

   1. El buscador filtra por título, artista y álbum, sin distinguir
      mayúsculas, acentos ni signos, y NUNCA cambia el sitio de la canción en
      la biblioteca (para que «reproducir» toque la que es).
   2. Tocar el campo del código del dúo NO cambia de pantalla (antes saltaba
      a la vista siguiente y no se podía escribir el código).

   Uso: node tests/test_buscador_biblioteca.js   (desde soundds/) */

'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'UTF8');
const INDEX = fs.readFileSync(path.join(BASE, 'index.html'), 'UTF8');
const I18N = fs.readFileSync(path.join(BASE, 'js', 'i18n.js'), 'UTF8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* ---------- 1) el buscador está en su sitio ---------- */
console.log('el buscador de la biblioteca:');
comprueba('hay campo de búsqueda en la vista Biblioteca',
          INDEX.includes('id="bib-buscar-campo"') &&
          INDEX.indexOf('id="bib-buscar-campo"') > INDEX.indexOf('data-vista="biblioteca"'));
comprueba('y botón de «ver todo»', INDEX.includes('id="bib-buscar-limpiar"'));
comprueba('existe la función que compara', APP.includes('function bibCoincide('));
comprueba('el filtro se aplica sin cambiar los índices',
          /const indices = \[\];[\s\S]{0,220}biblioteca\.forEach\(\(c, i\) => \{ if \(bibCoincide/.test(APP));
comprueba('si no hay nada que coincida, se dice (no se queda en blanco)',
          APP.includes("t('bib.sinResultado')"));
comprueba('el filtro se engancha al escribir', APP.includes("campo.addEventListener('input'"));
comprueba('se conecta al arrancar', APP.includes('bibBuscarEnlazar();'));
comprueba('los textos están en los dos idiomas',
          I18N.includes("'bib.buscarPh'") && I18N.includes("'bib.buscarLimpiar'") &&
          I18N.includes("'bib.sinResultado'"));

/* ---------- la comparación, de verdad ---------- */
console.log('busca como la gente escribe:');
const INI = APP.indexOf('function _bibClave(');
const FIN = APP.indexOf('function bibCoincide(');
const modulo = APP.slice(INI, APP.indexOf('function pintarBiblioteca()'));
const aren = { biblioteca: [], bibFiltro: '', esc: (s) => s, t: (k) => k };
const fn = new Function('aren', 'with (aren) { ' + modulo + '\nreturn { bibCoincide: bibCoincide, _bibClave: _bibClave }; }');
const { bibCoincide, _bibClave } = fn(aren);

const friki = { titulo: 'Viva la Vida', artista: 'Coldplay', album: 'Viva la Vida' };
comprueba('por título, tal cual', bibCoincide(friki, 'viva la vida'));
comprueba('sin acentos ni mayúsculas', bibCoincide(friki, 'VIVA LA VIDA'));
comprueba('por artista', bibCoincide(friki, 'coldplay'));
comprueba('por álbum', bibCoincide(friki, 'viva la vida'));
comprueba('una palabra basta', bibCoincide(friki, 'frío') === false && bibCoincide(friki, 'cold'));
comprueba('con signos de por medio', bibCoincide({ titulo: "L'Empordà", artista: 'Sopa de Cabra' }, "l emporda"));
comprueba('sin texto no filtra nada', bibCoincide(friki, ''));

/* ---------- 2) el campo del código del dúo no salta de pantalla ---------- */
console.log('el código del dúo se puede escribir:');
const karaoke = APP.slice(APP.indexOf("data-modo=\"karaoke\"]').addEventListener('click'") - 200,
                          APP.indexOf("data-modo=\"karaoke\"]').addEventListener('click'") + 500);
comprueba('el panel del karaoke ignora los toques en campos',
          karaoke.includes("closest('input, select, textarea, label, .duo-caja')"));
const disco = APP.slice(APP.indexOf('cajaPanel.addEventListener(\'click\''),
                       APP.indexOf('cajaPanel.addEventListener(\'click\'') + 500);
comprueba('y el panel del disco también',
          disco.includes("closest('input, select, textarea, label, .duo-caja, button')"));

/* ---------- 3) el cassette ya no es pestaña ---------- */
console.log('el cassette vive solo dentro del Disco:');
comprueba('no hay pestaña de Cassette', !INDEX.includes('id="esc-cinta"'));
comprueba('su panel sigue como aparcamiento invisible',
          /class="esc-panel" data-modo="cinta" hidden/.test(INDEX));
comprueba('la función que lo devuelve sigue',
          APP.includes('function cintaDevolver()') && APP.includes('function cintaALlevar()'));

console.log('\n' + (fallos ? 'FALLOS: ' + fallos : 'OK buscador y código del dúo'));
process.exit(fallos ? 1 : 0);