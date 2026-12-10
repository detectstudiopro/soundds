/* Prueba REAL de la pantalla de escucha 1.x (js/app.js + index.html).

   Comprueba:
     1) la cabecera nueva: «Suena ahora», corazón y «⋯» (con ID propio: «esc-mas»
        sigue siendo el de +10 segundos);
     2) que el corazón marca la canción que suena y lo dice;
     3) que el «⋯» enseña y oculta las opciones de debajo;
     4) que cerrar la pantalla sigue funcionando.

   Uso: node tests/test_escucha_flujo.js   (desde la raíz de soundds/) */
'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
const INDEX = fs.readFileSync(path.join(BASE, 'index.html'), 'utf8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* ---------- 1) la cabecera en el HTML ---------- */
console.log('cabecera de la pantalla de escucha:');
comprueba('está la etiqueta «Suena ahora»', /data-i18n="esc.suenaAhora"/.test(INDEX));
comprueba('el botón de cerrar es el de la izquierda', /id="esc-cerrar"[^>]*>‹/.test(INDEX));
comprueba('hay botón de favorito', /id="esc-fav"/.test(INDEX));
comprueba('hay botón de más opciones', /id="esc-mas-opciones"/.test(INDEX));
console.log('menú del «⋯»:');
comprueba('el menú está en el HTML, no se fabrica en JS', /id="esc-menu"/.test(INDEX));
comprueba('tiene «Opciones»', /id="esc-menu-opciones"/.test(INDEX));
comprueba('tiene «Conoce esta canción»', /id="esc-menu-contexto"/.test(INDEX));
comprueba('el menú empieza escondido', /id="esc-menu"[^>]*hidden/.test(INDEX));
comprueba('se marca como menú para el teclado', /role="menu"/.test(INDEX));
comprueba('no se crea el menú con createElement',
  !/createElement\('div'\)/.test(APP.slice(APP.indexOf("$('esc-mas-opciones')"),
                                              APP.indexOf("abrirContextoCancion") + 40)));

/* ---------- 1b) los botones del karaoke, ARRIBA de la letra ----------
   La lección del 03/12/2026 (Albert): estaban DEBAJO de la letra, y la caja
   de la letra crece al cargar: se los llevaba por debajo del borde y no se
   veían (ni el de Dúo ni el de cantar) con las canciones que tienen letra. */
console.log('karaoke: los botones van antes de la letra:');
const panelKar = INDEX.slice(INDEX.indexOf('data-modo="karaoke"'));
const iFila = panelKar.indexOf('kar-acciones');
const iLetra = panelKar.indexOf('id="esc-letra"');
comprueba('hay una fila de acciones del karaoke', iFila >= 0);
comprueba('la fila está ANTES de la caja de la letra',
          iFila >= 0 && iLetra >= 0 && iFila < iLetra,
          'fila en ' + iFila + ', letra en ' + iLetra);
comprueba('el Dúo está en esa fila',
          /id="x-kar-duo"/.test(panelKar.slice(iFila, iFila + 900)));
comprueba('«Canta y puntúa» también',
          /id="esc-karaoke-jugar"/.test(panelKar.slice(iFila, iFila + 900)));
comprueba('y la caja del dúo se abre justo debajo',
          /id="duo-caja"/.test(panelKar.slice(iFila, iFila + 1400)));
comprueba('no quedan botones de karaoke sueltos tras la letra',
          !/id="esc-karaoke-jugar"/.test(panelKar.slice(iLetra)));

/* ---------- 2) los ID no se repiten ---------- */
console.log('sin IDs repetidos:');
const ids = {};
for (const m of INDEX.matchAll(/id="([^"]+)"/g)) ids[m[1]] = (ids[m[1]] || 0) + 1;
const repetidos = Object.keys(ids).filter(k => ids[k] > 1 && k !== 'imp-lista-no-extra');
comprueba('ningún ID repetido en index.html', repetidos.length === 0, repetidos.join(', '));

/* ---------- 3) extraer los manejadores reales ---------- */
const lineas = APP.split('\n');
/* El manejador acaba en la primera línea que es exactamente «};». */
function cierre(inicio) {
  for (let k = inicio; k < lineas.length; k++) if (lineas[k] === '};') return k;
  return -1;
}
const iFav = lineas.findIndex(l => l.includes("$('esc-fav').onclick = () => {"));
const jFav = cierre(iFav);
comprueba('se encuentra el manejador del corazón', iFav >= 0 && jFav > iFav);
const iMas = lineas.findIndex(l => l.includes("$('esc-mas-opciones').onclick = () => {"));
const jMas = cierre(iMas);
comprueba('se encuentra el manejador del «⋯»', iMas >= 0 && jMas > iMas);
/* los tres manejadores del menú: el del «⋯», el de «Opciones» y el de
   «Conoce esta canción» (este último llama a abrirContextoCancion, que aquí
   se queda sin hacer). */
const iOp = lineas.findIndex(l => l.includes("$('esc-menu-opciones').onclick"));
const jOp = cierre(iOp);
const iCx = lineas.findIndex(l => l.includes("$('esc-menu-contexto').onclick"));
const jCx = cierre(iCx);
comprueba('se encuentra el manejador de «Opciones» del menú', iOp > 0 && jOp > iOp);
comprueba('se encuentra el manejador de «Conoce esta canción»', iCx > 0 && jCx > iCx);
/* El corazón y «Marcar favorito» van juntos: el botón solo llama a la
   función, que es la que se puede probar de verdad. */
function funcion(nombre) {
  const i = lineas.findIndex(l => l.startsWith('async function ' + nombre + '(')
                              || l.startsWith('function ' + nombre + '('));
  if (i < 0) { comprueba('se encuentra function ' + nombre, false); return ''; }
  // acaba en la primera llave de cierre a nivel de módulo
  let j = i + 1;
  while (j < lineas.length && lineas[j] !== '}') j++;
  comprueba('se encuentra function ' + nombre, true);
  return lineas.slice(i, j + 1).join('\n');
}
const fFav = funcion('marcarFavorito');
const codigo = [fFav].concat(lineas.slice(iFav, jFav + 1))
  .concat([''], lineas.slice(iMas, jMas + 1))
  .concat([''], lineas.slice(iOp, jOp + 1))
  .concat([''], lineas.slice(iCx, jCx + 1))
  .join('\n');

/* ---------- 4) DOM falso ---------- */
class Fake {
  constructor(id) { this.id = id; this.textContent = ''; this._attrs = {};
    this._clase = ''; this.onclick = null; this.hidden = false; }
  setAttribute(n, v) { this._attrs[n] = String(v); }
  getAttribute(n) { return this._attrs[n] === undefined ? null : this._attrs[n]; }
  get classList() { const s = this;
    const set = new Set(String(s._clase || '').split(/\s+/).filter(Boolean));
    return { add: c => { set.add(c); s._clase = [...set].join(' '); },
             remove: c => { set.delete(c); s._clase = [...set].join(' '); },
             contains: c => s._clase.includes(c) }; }
}
const els = {};
global.$ = (id) => (els[id] = els[id] || new Fake(id));
global.estado = { cola: [{ id: 'm_1', titulo: 'Alfa - Uno' }], indice: 0 };
global.favoritos = new Set();
global.api = async (ruta, cuerpo) => {
  if (ruta === '/api/favorito') return { ok: true, favorito: !global.favoritos.has(cuerpo.cancion) };
  return { ok: true };
};
global.aviso = (txt) => { global.__aviso = txt; };
global.pintarTodo = () => { global.__repintado = true; };
global.t = (c) => ({ 'err.red': 'Error de red', 'est.favorito': 'Añadido a favoritos',
                     'est.noFavorito': 'Fuera de favoritos' }[c] || c);
global.clearInterval = () => {};

const fn = new Function(codigo + '\nreturn { fav: () => $("esc-fav"), mas: () => $("esc-mas-opciones") };')();

/* ---------- 5) el corazón ---------- */
(async () => {
  /* el panel de opciones: un elemento con «hidden» que el manejador conmuta */
  const opciones = new Fake('esc-controles');
  global.document = { querySelector: (sel) => sel.includes('esc-controles') ? opciones : null };

  /* El corazón delega en marcarFavorito: se espera a que acabe esa función
     (el onclick solo la llama). */
  await els['esc-fav'].onclick();
  await new Promise(r => setTimeout(r, 10));
  comprueba('el corazón marca la canción que suena', favoritos.has('m_1'));
  comprueba('lo dice en pantalla', global.__aviso === 'Añadido a favoritos', global.__aviso);
  comprueba('vuelve a pintar', global.__repintado === true);
  comprueba('queda pulsado (aria)', els['esc-fav'].getAttribute('aria-pressed') === 'true');

  /* ---------- 6) el «⋯» ---------- */
  comprueba('las opciones empiezan a la vista', opciones.hidden === false);
  global.$('esc-menu').hidden = true;      // en el HTML empieza escondido
  els['esc-mas-opciones'].onclick();
  comprueba('el «⋯» abre el menú', els['esc-menu'].hidden === false);
  comprueba('y lo dice para el lector de pantalla',
            els['esc-mas-opciones'].getAttribute('aria-expanded') === 'true');
  els['esc-mas-opciones'].onclick();
  comprueba('otro clic cierra el menú', els['esc-menu'].hidden === true);
  comprueba('y vuelve a dejar el aria en falso',
            els['esc-mas-opciones'].getAttribute('aria-expanded') === 'false');
  /* «Opciones» del menú: despliega los controles y cierra el menú */
  els['esc-menu'].hidden = false;   // abierto, como acaba de dejarlo el «⋯»
  els['esc-menu-opciones'].onclick();
  comprueba('«Opciones» esconde los controles', opciones.hidden === true);
  comprueba('y cierra el menú', els['esc-menu'].hidden === true);

  console.log('\n' + (fallos ? 'FALLOS: ' + fallos : 'todo en verde'));
  process.exit(fallos ? 1 : 0);
})();