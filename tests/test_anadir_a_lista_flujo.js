/* Prueba REAL del flujo «Añadir a lista» (I-3).

   El diálogo debe ofrecer, siempre, las dos cosas: elegir una lista que ya
   existe y crear una nueva en el momento (con la canción dentro). Ejecuta
   los handlers de verdad (extraídos de js/app.js) contra un servidor falso
   con la misma semántica que el de verdad (las listas nacen privadas y solo
   su dueño puede cambiarlas).

   Uso: node tests/test_anadir_a_lista_flujo.js   (desde la raíz de soundds/) */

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

/* ---------- DOM mínimo ---------- */
class Fake {
  constructor(tag) {
    this.tag = tag || 'div'; this.children = []; this._html = '';
    this.textContent = ''; this.hidden = true; this.value = '';
    this.className = ''; this.placeholder = ''; this.dataset = {};
    this.onclick = null; this._ons = {};
  }
  focus() {}
  get innerHTML() { return this._html; }
  set innerHTML(v) {
    this._html = String(v); this.children = [];
    const re = /<button[^>]*data-elegir-lista="([^"]+)"[^>]*>([^<]*)<\/button>/g;
    let m;
    while ((m = re.exec(this._html)) !== null) {
      const b = new Fake('button');
      b.dataset = { elegirLista: m[1] };
      b.textContent = m[2];
      this.children.push(b);
    }
  }
  appendChild(h) { this.children.push(h); return h; }
  querySelector(sel) {
    if (sel === '#el-nueva-lista' || sel === '#el-crear-lista') {
      for (const c of this.children) {
        if (c._nl || c._crear) {
          return sel === '#el-nueva-lista' ? c._nl : c._crear;
        }
        if (c.querySelector) {
          const r = c.querySelector(sel); if (r) return r;
        }
      }
    }
    return null;
  }
  querySelectorAll(sel) {
    if (sel === '[data-elegir-lista]') {
      return this.children.filter(c => c.dataset && c.dataset.elegirLista);
    }
    return [];
  }
}
global.document = { createElement: (tag) => {
  const el = new Fake(tag);
  if (tag === 'div') {
    const input = new Fake('input'); input.id = 'el-nueva-lista';
    const boton = new Fake('button'); boton.id = 'el-crear-lista';
    el._nl = input; el._crear = boton;
    el.querySelector = (sel) => sel === '#el-nueva-lista' ? el._nl
                                 : sel === '#el-crear-lista' ? el._crear : null;
  }
  return el;
} };

const TEXTOS = {
  'buscar.buscando': 'Buscando…', 'listas.vacia': 'No tienes ninguna lista todavía.',
  'listas.crearYAnadir': 'Crear la lista y añadir',
  'listas.crearOtra': 'O crea una lista nueva y añade la canción directamente:',
  'listas.nuevaPh': 'Nombre de la lista nueva', 'listas.anadirA': 'Añadir',
  'listas.fam': 'Familiar', 'listas.privada': 'Privada',
  'listas.pideNombre': 'Ponle un nombre', 'listas.anadida': 'Añadida',
  'err.red': 'Error de red'
};

/* ---------- extraer los handlers reales ---------- */
const lineas = APP.split('\n');
const i1 = lineas.findIndex(l => l.startsWith('function _crearListaBloque('));
const i2 = lineas.findIndex(l => l.startsWith("$('el-cerrar').onclick"));
if (i1 < 0 || i2 < 0) { console.error('no encuentro el flujo en app.js'); process.exit(2); }
const iEsc = lineas.findIndex(l => l.startsWith('function esc(s) {'));
let jEsc = iEsc;
while (lineas[jEsc] !== '}') jEsc++;
const codigo = lineas.slice(iEsc, jEsc + 1).concat(lineas.slice(i1, i2)).join('\n') +
  '\nmodule.exports = { elegirListaPara, _crearListaBloque };';

/* ---------- servidor fiel al real ---------- */
function montar(listasIniciales, listaCanciones) {
  const els = {};
  ['el-cuerpo', 'elegir-lista'].forEach(i => els[i] = new Fake('div'));
  const avisos = [], creadas = [], anadidas = [], rechazos = [];
  const listas = listasIniciales.map(l => Object.assign({}, l));
  const sandbox = {
    module: { exports: {} }, exports: {}, console, require,
    t: (c) => TEXTOS[c] || c,
    $: (id) => els[id],
    esc: (x) => String(x == null ? '' : x),
    aviso: (txt) => avisos.push(txt),
    pintarListas: () => {}, pintarTodo: () => {},
    impListaTanda: null, listaAbierta: null,
    resultadosBusqueda: [], ultimaBusqueda: '',
    fichaParaResolver: (c) => c,
    api: async (ruta, datos) => {
      if (ruta === '/api/listas') {
        if (!datos) return { listas };
        const l = { id: 'l_' + (creadas.length + 1), usuario_id: 'u_yo',
                    nombre: datos.nombre, compartida: 0,
                    cuando: '2026-11-22 01:00:00' };
        listas.push(l); creadas.push(l);
        return { ok: true, lista: l };
      }
      if (ruta === '/api/lista-anadir') {
        const l = listas.find(x => x.id === datos.lista);
        if (!l) { rechazos.push('desconocida'); return { ok: false, error: 'lista desconocida' }; }
        if (l.usuario_id !== 'u_yo') {
          rechazos.push('ajena'); return { ok: false, error: 'solo escuchas esta lista' };
        }
        if (listaCanciones.some(x => x.lista === l.id && x.cancion === datos.cancion)) {
          return { ok: true, yaEstaba: true };
        }
        listaCanciones.push({ lista: l.id, cancion: datos.cancion });
        anadidas.push({ lista: l.id, cancion: datos.cancion });
        return { ok: true };
      }
      throw new Error('ruta inesperada ' + ruta);
    }
  };
  const fn = new Function('module', 'exports', 'require',
    'with (this) { ' + codigo + '\nreturn module.exports; }');
  fn.call(sandbox, sandbox.module, sandbox.module.exports, require);
  return { els, avisos, creadas, anadidas, rechazos, M: sandbox.module.exports,
           htmlCrear: () => els['el-cuerpo'].children
              .filter(c => c._html && /el-nueva-lista/.test(c._html))
              .map(c => c._html).join(''),
           bloqueCrear: () => els['el-cuerpo'].children.find(c => c._crear) };
}

(async () => {
  /* ---------- 1) con listas: se ofrecen las dos cosas ---------- */
  console.log('con listas ya creadas:');
  const lc = [];
  const ctx = montar([{ id: 'l_1', usuario_id: 'u_yo', nombre: 'Viaje',
                        compartida: 0 }], lc);
  await ctx.M.elegirListaPara('cancion-1');
  comprueba('ofrece la lista existente',
            /data-elegir-lista="l_1"/.test(ctx.els['el-cuerpo']._html));
  comprueba('ofrece crear una nueva (rótulo visible)',
            /O crea una lista nueva/.test(ctx.htmlCrear()));
  comprueba('el botón dice «Crear la lista y añadir»',
            /Crear la lista y añadir/.test(ctx.htmlCrear()));

  // el usuario crea la nueva y la canción debe acabar dentro
  const bc = ctx.bloqueCrear();
  bc._nl.value = 'Serenata de domingo';
  await bc._crear.onclick();
  comprueba('crea la lista (privada, como el servidor)',
            ctx.creadas.length === 1 && ctx.creadas[0].compartida === 0 &&
            ctx.creadas[0].nombre === 'Serenata de domingo', JSON.stringify(ctx.creadas));
  comprueba('la canción acaba en la lista nueva',
            lc.length === 1 && lc[0].lista === ctx.creadas[0].id &&
            lc[0].cancion === 'cancion-1', JSON.stringify(lc));
  comprueba('cierra el diálogo', ctx.els['elegir-lista'].hidden === true);
  comprueba('avisa de que está añadida', ctx.avisos.length === 1);
  comprueba('sin rechazos del servidor', ctx.rechazos.length === 0);

  /* ---------- 2) sin listas ---------- */
  console.log('\nsin ninguna lista:');
  const lc2 = [];
  const ctx2 = montar([], lc2);
  await ctx2.M.elegirListaPara('cancion-2');
  comprueba('dice que no hay listas', /No tienes ninguna lista/.test(ctx2.els['el-cuerpo']._html));
  comprueba('ofrece crear la primera', /O crea una lista nueva/.test(ctx2.htmlCrear()));
  ctx2.bloqueCrear()._nl.value = 'Serenata';
  await ctx2.bloqueCrear()._crear.onclick();
  comprueba('crea la lista y mete la canción',
            ctx2.creadas.length === 1 && lc2[0].cancion === 'cancion-2');

  /* ---------- 3) nombre vacío: no crea nada ---------- */
  console.log('\nnombre vacío:');
  const lc3 = [];
  const ctx3 = montar([{ id: 'l_1', usuario_id: 'u_yo', nombre: 'Viaje', compartida: 0 }], lc3);
  await ctx3.M.elegirListaPara('cancion-3');
  ctx3.bloqueCrear()._nl.value = '   ';
  await ctx3.bloqueCrear()._crear.onclick();
  comprueba('avisa y no crea lista', ctx3.avisos.length > 0 &&
            ctx3.creadas.length === 0 && lc3.length === 0);

  /* ---------- 4) duplicado: no repite la canción ---------- */
  console.log('\nla misma canción otra vez:');
  const lc4 = [{ lista: 'l_1', cancion: 'cancion-4' }];
  const ctx4 = montar([{ id: 'l_1', usuario_id: 'u_yo', nombre: 'Viaje', compartida: 0 }], lc4);
  await ctx4.M.elegirListaPara('cancion-4');
  ctx4.els['el-cuerpo'].querySelectorAll('[data-elegir-lista]')[0].onclick({ stopPropagation() {} });
  comprueba('no duplica (ya estaba)', lc4.length === 1 && ctx4.rechazos.length === 0);

  console.log('\n' + (fallos === 0 ? 'OK el flujo de añadir a lista' : fallos + ' FALLOS'));
  process.exit(fallos === 0 ? 0 : 1);
})().catch(e => { console.error('error de arnés:', e); process.exit(2); });
