/* Pruebas de las TEXTURAS de los temas Clàssic y Modernista (2.2.28).

   Comprueban lo que se puede romper sin abrir el navegador:
   · los dos data-URI SVG de css/temas.css existen y son XML VÁLIDO
     (un SVG mal formado = textura invisible, y no se veía el error);
   · la de Clàssic tiene NOTAS DE VERDAD (cabezas elípticas inclinadas,
     plicas, banderines) recorriendo pentagramas que convergen;
   · la de Modernista es mosaico: teselas con junta, rosetas de escamas y
     bandas onduladas;
   · el generador (utilidades/rehacer-texturas.py) sigue pudiendo
     regenerarlas sin romper el CSS.

   Uso: node tests/test_texturas_temas.js   (desde soundds/)
*/
'use strict';

const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const CSS = fs.readFileSync(path.join(BASE, 'css', 'temas.css'), 'utf8');

let fallos = 0;
function ok(n, c, x) {
  if (c) { console.log('  OK  ' + n); return; }
  fallos++;
  console.log('  FALLA ' + n + (x ? ' -> ' + x : ''));
}

/* --- comprobador de XML sin dependencias ------------------------------- */
function xmlValido(svg) {
  if (!/^<svg[\s>]/.test(svg) || !/<\/svg>\s*$/.test(svg)) return false;
  const etiquetas = svg.match(/<[^>]*>/g) || [];
  const pila = [];
  for (const et of etiquetas) {
    if (/^<\?|^<!/.test(et)) continue;
    if (/^<\//.test(et)) {
      const nombre = et.slice(2, -1).trim();
      if (pila.pop() !== nombre) return false;   // cierre desemparejado
      continue;
    }
    if (/\/>$/.test(et)) continue;               // etiqueta vacía: no abre
    pila.push(et.slice(1).split(/[\s>]/)[0]);
  }
  return pila.length === 0;
}

/* --- sacar el data-URI de un tema ---------------------------------------- */
function texturaDe(tema) {
  const i = CSS.indexOf(':root[data-tema="' + tema + '"] body::after');
  if (i < 0) return null;
  const j = CSS.indexOf('\n}\n', i);
  const bloque = CSS.slice(i, j);
  const m = bloque.match(/url\("data:image\/svg\+xml,([\s\S]*?)"\)/);
  if (!m) return null;
  return m[1].replace(/%23/g, '#').replace(/%20/g, ' ').replace(/\\'/g, "'");
}

/* ============================ CLÀSSIC ==================================== */
const classic = texturaDe('classic');
ok('clàssic: la textura existe', !!classic);
if (classic) {
  ok('clàssic: el SVG es XML válido', xmlValido(classic),
     classic.slice(0, 60));
  const notas = (classic.match(/<ellipse/g) || []).length;
  ok('clàssic: hay notas de verdad (>= 30 cabezas)', notas >= 30, notas);
  ok('clàssic: las cabezas van inclinadas como las reales',
     /transform='rotate\(-2\d /.test(classic));
  ok('clàssic: las notas llevan plica',
     /<path d='M [\d.-]+ [\d.-]+ L [\d.-]+ [\d.-]+' stroke='[^']+' stroke-width/m.test(classic));
  ok('clàssic: hay corcheas con banderín',
     /fill='none'/g.test(classic) && (classic.match(/q /g) || []).length >= 20);
  const pentagramas = (classic.match(/stroke-linecap='round'/g) || []).length;
  ok('clàssic: el camino tiene pentagramas convergentes (>= 30 trazos)',
     pentagramas >= 30, pentagramas);
  ok('clàssic: hay una clave al principio', /C -14 -6/.test(classic));
}

/* ========================== MODERNISTA =================================== */
const gaudi = texturaDe('modernista');
ok('modernista: la textura existe', !!gaudi);
if (gaudi) {
  ok('modernista: el SVG es XML válido', xmlValido(gaudi));
  const teselas = (gaudi.match(/stroke-width='2.2'/g) || []).length;
  ok('modernista: hay teselas con junta (>= 120)', teselas >= 120, teselas);
  const escamas = (gaudi.match(/path d='M [\d.-]+ [\d.-]+ a /g) || []).length;
  ok('modernista: hay rosetas de escamas (>= 100 pétalos)', escamas >= 100, escamas);
  ok('modernista: las rosetas tienen ojo central',
     /fill-opacity='.5'\/>/.test(gaudi));
  const bandas = (gaudi.match(/stroke-width='34'/g) || []).length;
  ok('modernista: hay bandas onduladas (>= 6)', bandas >= 6, bandas);
  ok('modernista: la paleta es la de Gaudí',
     ['#3fb8a8', '#2e6fb7', '#c69a3c', '#e0bb44', '#7a9a4f']
       .every(c => gaudi.includes(c)));
}

/* ====================== el generador sigue funcionando ==================== */
try {
  const out = require('child_process')
    .execFileSync('python3', ['utilidades/rehacer-texturas.py', '--vista'],
                  { cwd: BASE, encoding: 'utf8', stdio: 'pipe' });
  ok('generador: --vista funciona', /vista previa/.test(out));
  const prev = fs.readFileSync(
    path.join(BASE, 'docs', 'capturas', 'textura-gaudi.svg'), 'utf8');
  ok('generador: escribe el SVG de vista previa', xmlValido(prev));
} catch (e) {
  ok('generador: --vista funciona', false, String(e).slice(0, 120));
}

console.log(fallos === 0 ? ' -> todo en verde' : ' -> ' + fallos + ' fallos');
process.exit(fallos === 0 ? 0 : 1);
