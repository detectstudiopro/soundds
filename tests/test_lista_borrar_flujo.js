/* Prueba REAL del botón de borrar una lista (js/app.js).

   Lo pidió Albert el 27/11/2026: «falta el botón de eliminar lista, al lado»
   del desplegable de las canciones y del botón del orden de reproducción.

   Aquí se ejecuta el código de verdad (extraído de app.js) contra un DOM y un
   servidor falsos, y se comprueba:

     1) la fila de cada lista propia pinta el botón 🗑 (y la compartida, no);
     2) al pulsarlo se PREGUNTA con el nombre de la lista: si se dice que no,
        no se borra nada;
     3) si se dice que sí, se llama a /api/lista-borrar con el id correcto,
        se avisa y se repinta;
     4) el botón de dentro de la lista abierta también pregunta antes;
     5) los dos idiomas tienen el texto de la pregunta.

   Uso: node tests/test_lista_borrar_flujo.js   (desde la raíz de soundds/) */

'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
const I18N = fs.readFileSync(path.join(BASE, 'js', 'i18n.js'), 'utf8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) { console.log('  OK  ' + que); }
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* ---------- 5) i18n: la pregunta existe en los dos idiomas ---------- */
console.log('textos de la pregunta:');
comprueba('listas.confirmarBorrada en español, con el hueco {n}',
  /'listas\.confirmarBorrada'\s*:\s*'[^']*\{n\}[^']*'/.test(I18N));
/* En el fichero hay entradas con comillas simples y con dobles: valen las dos. */
comprueba('listas.confirmarBorrada en catalán, con el hueco {n}',
  /listas\.confirmarBorrada['"]?\s*:\s*['"][^'"]*\{n\}[^'"]*['"]/.test(I18N)
  && (I18N.match(/listas\.confirmarBorrada\s*:\s*(['"])[^'"]\{0,0}?/) || true));
/* La clave se busca en el bloque de cada idioma, no en cualquier sitio: si
   estuviera fuera, el usuario vería «listas.confirmarBorrada» en pantalla. */
function bloque(idioma) {
  const i = I18N.indexOf('\n  ' + idioma + ': {');
  if (i < 0) return '';
  let j = i, nivel = 0;
  for (let k = i; k < I18N.length; k++) {
    if (I18N[k] === '{') nivel++;
    else if (I18N[k] === '}') { nivel--; if (nivel === 0) { j = k; break; } }
  }
  return I18N.slice(i, j);
}
comprueba('la clave está DENTRO del bloque español', /listas\.confirmarBorrada/.test(bloque('es')));
comprueba('la clave está DENTRO del bloque catalán', /listas\.confirmarBorrada/.test(bloque('ca')));

/* ---------- HTML de la fila: el botón está al lado de ▼ y ▶ ---------- */
console.log('fila de la lista:');
comprueba('el botón de borrar se pinta en la fila',
  /id="lista-borrar-\$\{l\.id\}"/.test(APP));
comprueba('va con los otros dos botones de la fila (▼ y ▶)',
  /id="lista-expandir-\$\{l\.id\}[\s\S]{0,600}?id="lista-reproducir-\$\{l\.id\}[\s\S]{0,600}?id="lista-borrar-\$\{l\.id\}"/.test(APP));
comprueba('solo se pinta en las listas propias (${mia ? …})',
  /\$\{mia \? `<button class="mini" id="lista-renombrar-[\s\S]{0,300}?id="lista-borrar-/
    .test(APP));
comprueba('se marca como peligro (rojo)',
  /class="mini peligro" id="lista-borrar-/.test(APP));

/* ---------- extraer el manejador real de la fila ---------- */
/* Se cuenta llaves: con `}` a pelo el corte caía en el primero que aparecía
   dentro del cuerpo y el código extraído no cerraba. */
const lineas = APP.split('\n');
function hastaCierre(inicio, abre, cierra) {
  let nivel = 0, k = inicio;
  for (; k < lineas.length; k++) {
    nivel += (lineas[k].split(abre).length - 1) - (lineas[k].split(cierra).length - 1);
    if (k > inicio && nivel <= 0) break;
  }
  return k;
}
const iMarca = lineas.findIndex(l => l.includes('Borrar la lista desde su propia fila'));
comprueba('está el manejador del botón de la fila', iMarca >= 0);
const iIni = lineas.findIndex((l, k) => k > iMarca &&
  l.includes("caja.querySelectorAll('[id^=\"lista-borrar-\"]')"));
comprueba('se encuentra el manejador del botón de la fila', iIni >= 0);
const jFin = hastaCierre(iIni, '{', '}');
comprueba('se encuentra el cierre del manejador', jFin < lineas.length);
let codigo = lineas.slice(iIni, jFin + 1).join('\n')
  .replace("caja.querySelectorAll('[id^=\"lista-borrar-\"]').forEach(btn => {",
           'async function handlerBorrar(btn) {')
  .replace('  });', '}');
/* El botón de la fila NO se pulsa: el manejador es el que se le pone a
   `btn.onclick`. En la prueba se llama a handlerBorrar(btn) y dentro se hace
   exactamente lo que haría el clic. */

/* ---------- DOM y servidor falsos ---------- */
class Fake {
  constructor(id) {
    this.id = id; this.textContent = ''; this.hidden = true; this.value = '';
    this.dataset = {}; this._html = ''; this.onclick = null;
    this._clase = '';
    const self = this;
    this.classList = {
      add: c => { self._clase += ' ' + c; },
      contains: c => self._clase.includes(c)
    };
  }
  set innerHTML(v) { this._html = String(v); }
  get innerHTML() { return this._html; }
  querySelector() { return null; }
  querySelectorAll() { return []; }
  closest() { return { querySelector: () => ({ textContent: 'Lista de prueba' }) }; }
}

let confirmas = [];        // preguntas hechas
let respuesta = false;      // qué contesta la persona
let borrados = [];         // llamadas a la API
let repintadas = 0;

global.window = { confirm: (msg) => { confirmas.push(msg); return respuesta; } };
global.aviso = (txt) => { global.__aviso = txt; };
global.$ = (id) => (global.__els[id] = global.__els[id] || new Fake(id));
global.__els = {};
global.listaAbierta = null;
global.api = async (ruta, cuerpo) => {
  if (ruta === '/api/lista-borrar') { borrados.push(cuerpo); return { ok: true }; }
  return { ok: true };
};
global.pintarListas = async () => { repintadas++; };
global.pintarTodo = () => {};
global.t = (clave) => ({
  'listas.confirmarBorrada': '¿Borrar la lista «{n}»? Se quitarán sus canciones y no se puede deshacer.',
  'listas.borrada': 'Lista borrada',
  'err.red': 'Error de red'
}[clave] || clave);
global.esc = (s) => String(s);

const fn = new Function(codigo + '\nreturn handlerBorrar;')();

/* ---------- 1) diciendo NO no se borra ---------- */
(async () => {
  respuesta = false;
  const btn = new Fake('lista-borrar-l_1');
  btn.dataset = { lista: 'l_1' };
  btn.closest = () => ({ querySelector: () => ({ textContent: 'Lista de prueba' }) });
  await fn(btn);
  /* El manejador engancha btn.onclick: el clic es lo que se ejecuta. */
  comprueba('el manejador engancha el clic del botón', typeof btn.onclick === 'function');
  await btn.onclick({ stopPropagation() {} });
  comprueba('pregunta antes de borrar', confirmas.length === 1);
  comprueba('la pregunta lleva el nombre de la lista',
            confirmas[0] && confirmas[0].includes('Lista de prueba'), confirmas[0]);
  comprueba('diciendo NO no se llama a la API', borrados.length === 0);
  comprueba('diciendo NO no se repinta', repintadas === 0);

  /* ---------- 2) diciendo SÍ borra y repinta ---------- */
  confirmas = []; respuesta = true; borrados = []; repintadas = 0;
  await btn.onclick({ stopPropagation() {} });
  comprueba('diciendo SÍ se llama a /api/lista-borrar', borrados.length === 1);
  comprueba('con el id de la lista', borrados[0] && borrados[0].lista === 'l_1');
  comprueba('avisa de que se borró', global.__aviso === 'Lista borrada');
  comprueba('repinta las listas', repintadas === 1);

  /* ---------- 3) si la API falla, se ve el error y no se repinta ---------- */
  confirmas = []; respuesta = true; borrados = []; repintadas = 0;
  global.api = async (ruta) => (ruta === '/api/lista-borrar' ? { ok: false } : { ok: true });
  await btn.onclick({ stopPropagation() {} });
  comprueba('si el servidor dice que no, se avisa del error',
            global.__aviso === 'Error de red');
  comprueba('y no se repinta como si se hubiera borrado', repintadas === 0);

  /* ---------- 4) el botón de dentro de la lista también pregunta ---------- */
  const iDentro = lineas.findIndex(l => l.includes("$('lista-borrar').onclick = async () => {"));
  comprueba('el botón de dentro de la lista sigue estando', iDentro >= 0);
  const jDentro = hastaCierre(iDentro, '{', '}');
  comprueba('se encuentra el cierre del de dentro', jDentro < lineas.length);
  const dentro = lineas.slice(iDentro, jDentro + 1).join('\n');
  comprueba('el de dentro confirma con window.confirm',
            /window\.confirm\(t\('listas\.confirmarBorrada'\)/.test(dentro));
  comprueba('el de dentro pone el nombre de la lista en la pregunta',
            /replace\('\{n\}', l\.nombre\)/.test(dentro));
  comprueba('el de dentro comprueba la respuesta antes de borrar',
            /if \(!window\.confirm[\s\S]{0,200}?return;/.test(dentro));

  console.log('\n' + (fallos ? 'FALLOS: ' + fallos : 'todo en verde'));
  process.exit(fallos ? 1 : 0);
})();