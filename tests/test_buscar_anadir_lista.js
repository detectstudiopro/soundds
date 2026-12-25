/* «+ Lista» evidente en resultados de búsqueda (Albert, 25/12/2026:
   «Quan cerco una cançó a cerca de soundds, no se com afegir-la a una
   llista»). El ≡ pequeño no se entendía y en la búsqueda del Inicio ni
   existía. Comprueba: píldora con texto en Cercar (casa e internet),
   botón + en el Inicio, puente al menú y claves ca/es. */
'use strict';
const fs = require('fs');
const path = require('path');
const BASE = path.dirname(path.dirname(__filename));
const app = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
const inicio = fs.readFileSync(path.join(BASE, 'js', 'inicio-v3.js'), 'utf8');
const i18n = fs.readFileSync(path.join(BASE, 'js', 'i18n.js'), 'utf8');
const css = fs.readFileSync(path.join(BASE, 'css', 'soundds.css'), 'utf8');
const v3css = fs.readFileSync(path.join(BASE, 'css', 'v3.css'), 'utf8');
let fallos = 0;
function comprueba(que, cond) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que); fallos++; }
}
const i1 = app.indexOf('function tarjetaBusquedaHTML(c) {');
const i2 = app.indexOf('const PROVEEDORES_ATRIBUCION', i1);
const tarjeta = app.slice(i1, i2);
comprueba('Cercar: dos píldoras «+ Lista» (casa e internet)',
  (tarjeta.match(/anadir-lista/g) || []).length === 2 &&
  (tarjeta.match(/buscar\.anadirListaCorto/g) || []).length === 2);
comprueba('Cercar: ya no hay ≡ en el resultado', !tarjeta.includes('>≡<'));
comprueba('Cercar: la píldora abre el menú (data-lista)',
  (tarjeta.match(/data-lista="1"/g) || []).length === 2);
comprueba('Inicio: cada resultado lleva su botón +',
  inicio.includes('data-anadir-inicio') && inicio.includes('v3-anadir-lista'));
comprueba('Inicio: el + no pone la canción (stopPropagation y puente)',
  inicio.includes('window.anadirAListaDesdeInicio') &&
  /data-anadir-inicio[\s\S]{0,400}stopPropagation/.test(inicio));
comprueba('puente en app.js hacia anadirCancionALista',
  app.includes('window.anadirAListaDesdeInicio = (ficha) => anadirCancionALista(ficha);'));
const j1 = app.indexOf('async function anadirCancionALista(c) {');
const fn = app.slice(j1, app.indexOf('function _crearListaBloque', j1));
comprueba('si no está en biblioteca, guarda la ficha antes del menú',
  fn.indexOf("api('/api/guardar'") > -1 &&
  fn.indexOf("api('/api/guardar'") < fn.indexOf('elegirListaPara(ficha.id)'));
comprueba('clave es «+ Lista»', i18n.includes("'buscar.anadirListaCorto': '+ Lista'"));
comprueba('clau ca «+ Llista»', i18n.includes("'buscar.anadirListaCorto': '+ Llista'"));
comprueba('píldora táctil 40px en css', /\.anadir-lista \{[^}]*min-height: 40px/.test(css));
comprueba('botón inicio táctil 40px en v3.css',
  /\.v3-anadir-lista \{[^}]*min-height: 40px/.test(v3css));
console.log('\n' + (fallos === 0 ? 'OK añadir a lista desde búsqueda' : fallos + ' FALLOS'));
process.exit(fallos === 0 ? 0 : 1);
