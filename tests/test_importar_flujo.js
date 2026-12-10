/* Prueba REAL del flujo de importar listas (js/app.js).

   Ejecuta los handlers de verdad (extraídos de app.js) contra un servidor
   falso que responde como el de verdad, incluidas las tandas con canciones
   ambiguas. Cubre:
     1) importación sin ambigüedades: cuenta, avance y repintado;
     2) importación con varias coincidencias: se pregunta, se elige, y la
        elección se envía de verdad (antes se perdía y quedaba en «· 0»);
     3) orden y ausencia de duplicados en la lista;
     4) cancelar la importación;
     5) que no quede ninguna referencia a una función que no exista.

   Uso: node tests/test_importar_flujo.js   (desde la raíz de soundds/) */

'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) { console.log('  OK  ' + que); }
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* ---------- 5) referencias que ya no deben existir ---------- */
console.log('referencias del repintado:');
comprueba('no queda ninguna llamada a pintarListaDetalle',
          !/pintarListaDetalle/.test(APP));
comprueba('el detalle se repinta con abrirLista',
          /abrirLista\(T\.lista\)/.test(APP));

/* ---------- extraer el flujo real de app.js ---------- */
const lineas = APP.split('\n');
function extraer(desde, hasta) {
  const i = lineas.findIndex(l => l.includes(desde));
  if (i < 0) throw new Error('no encuentro el marcador: ' + desde);
  const j = lineas.findIndex((l, k) => k >= i && l.includes(hasta));
  if (j < 0) throw new Error('no encuentro el fin: ' + hasta);
  return [i, j];
}
const [i1, j1] = extraer('IMPORTAR: ARCHIVO DEL DISPOSITIVO',
                         "imp-lista-buscar').onclick = impListaLeer;");
const iIni = lineas.findIndex(l => l.includes("imp-lista-si').onclick = async () => {"));
let jFin = iIni;
while (lineas[jFin] !== '};') jFin++;          // cierre exacto, no un '};' suelto
let codigo = lineas.slice(i1, j1 + 1)
  .concat(lineas[iIni].replace("$('imp-lista-si').onclick = async () => {",
                               'async function handlerSi() {'))
  .concat(lineas.slice(iIni + 1, jFin + 1))
  .join('\n')
  .replace("$('imp-lista-buscar').onclick = impListaLeer;\n", '')
  .replace("$('imp-lista-archivo').onchange = (ev) => impListaArchivoElegido(ev.target);\n", '');
const iEsc = lineas.findIndex(l => l.startsWith('function esc(s) {'));
let jEsc = iEsc;
while (lineas[jEsc] !== '}') jEsc++;
codigo = lineas.slice(iEsc, jEsc + 1).join('\n') + '\n' + codigo +
  '\nmodule.exports = { impListaLeer, handlerSi, pedirEleccionAmbiguas };';

/* El resumen final del importador universal: `imp-lista-si` lo llama al
   terminar, así que sus handlers deben llevarlo. Se coge de app.js tal
   cual (definido justo después del handler). */
const iRes = lineas.findIndex(l => l.includes('function pintarResumenImportacion(T) {'));
if (iRes >= 0) {
  let jRes = iRes;
  while (lineas[jRes] !== '}') jRes++;
  codigo += '\n' + lineas.slice(iRes, jRes + 1).join('\n');
}

/* ---------- DOM mínimo ---------- */
class Fake {
  constructor(id) {
    this.id = id; this._html = ''; this.textContent = ''; this.hidden = true;
    this.value = ''; this.placeholder = ''; this.className = ''; this.dataset = {};
    this.checked = (id === 'imp-lista-nueva');   // el HTML llega marcado
    this._botones = []; this.onclick = null; this._attrs = {};
  }
  /* El manejador real marca con setAttribute/aria-pressed: el falso también. */
  getAttribute(n) { return this._attrs[n] === undefined ? null : this._attrs[n]; }
  setAttribute(n, v) { this._attrs[n] = String(v); }
  get classList() {
    const s = this;
    const set = new Set(String(s.className || '').split(/\s+/).filter(Boolean));
    return { add: c => { set.add(c); s.className = [...set].join(' '); },
             remove: c => { set.delete(c); s.className = [...set].join(' '); },
             contains: c => set.has(c) };
  }
  get innerHTML() { return this._html; }
  set innerHTML(v) {
    this._html = String(v); this._botones = [];
    const re = /<button[^>]*class="mini (amb-alt|amb-ninguna)"[^>]*data-k="(\d+)"(?:[^>]*data-j="(\d+)")?[^>]*>([^<]*)<\/button>/g;
    let m;
    while ((m = re.exec(this._html)) !== null) {
      const b = new Fake(this.id + '-btn');
      b.dataset = { k: m[2], j: m[3] || null, tipo: m[1] };
      b.textContent = m[4];
      this._botones.push(b);
    }
  }
  querySelectorAll(sel) {
    if (sel === '.amb-alt') return this._botones.filter(b => b.dataset.tipo === 'amb-alt');
    if (sel === '.amb-ninguna') return this._botones.filter(b => b.dataset.tipo === 'amb-ninguna');
    /* Selectores del tipo «.amb-ninguna[data-k="3"]» (los usa el manejador
       real para dejar limpia una duda cuando se elige algo). */
    const m = sel.match(/\.(amb-alt|amb-ninguna)\[data-k="(\d+)"\]/);
    if (m) return this._botones.filter(b => b.dataset.tipo === m[1]
      && String(b.dataset.k) === String(m[2]));
    return [];
  }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
}

const TEXTOS = {
  'impLista.pegaAlgo': 'Pega primero el enlace o el texto.',
  'buscar.buscando': 'Buscando…',
  'impLista.encontradas': 'Canciones que entrarían:',
  'impLista.anadidasAhora': 'añadidas',
  'impLista.sinEncontrar': 'sin encontrar',
  'impLista.listaCargada': 'Lista cargada: {n} de {t}',
  'impLista.ambEsperando': 'Elige la canción correcta para seguir',
  'impLista.ambNinguna': 'Ninguna de estas',
  'impLista.cancelado': 'Importación cancelada. No se ha añadido nada más.',
  'listas.anadida': 'Añadida', 'err.red': 'Error de red',
  'listas.creada': 'Lista creada', 'impLista.pegaAlgo': 'Pega algo',
  'impLista.cancelado': 'Importación cancelada', 'impLista.ambEsperando': 'Elige',
  'impLista.resTitulo': 'Resumen de la importación',
  'impLista.resNombre': 'Nombre original:',
  'impLista.resPlataforma': 'Plataforma:',
  'impLista.resTotal': 'Canciones en la lista:',
  'impLista.resAuto': 'Identificadas automáticamente:',
  'impLista.resConfirmadas': 'Confirmadas por ti:',
  'impLista.resNoEncontradas': 'No encontradas:',
  'impLista.resNoEncontradasTitulo': 'No se encontraron ({n}): búscalas a mano y añádelas',
  'impLista.buscarMano': 'Buscar',
  'impLista.resLista': 'Lista creada en SoundDS:',
  'plataforma.spotify': 'Spotify', 'plataforma.youtube': 'YouTube',
  'plataforma.deezer': 'Deezer',
  'spotify.aviso100': 'Spotify muestra hasta 100 canciones en esta página.'
};

/* Servidor falso que responde como el real: resuelve la tanda entera y solo
   inserta si no queda ninguna ambigua (si no, el orden se rompería).
   `nombre`/`plataforma`/`aviso` imitan lo que devuelve el importador
   universal (Spotify, YouTube, Deezer), para poder probar la creación de la
   lista nueva con el nombre original y el resumen final. */
function servidorFalso(opciones) {
  const entradas = opciones.entradas;              // [{titulo, artista}]
  const db = { lista: [] };                        // ids «fuente:id», en orden
  const pedidos = [];
  const cand = opciones.candidatos || (() => []);
  const creadas = [];
  return {
    pedidos, db, creadas,
    async api(ruta, datos) {
      pedidos.push(datos || {});
      // crear una lista nueva (la que pide el importador universal)
      if (ruta === '/api/listas' && datos && datos.nombre) {
        const id = 'l_nueva_' + creadas.length;
        creadas.push({ id: id, nombre: datos.nombre });
        return { ok: true, lista: { id: id, nombre: datos.nombre } };
      }
      if (!datos || !datos.confirmar) {
        return { ok: true, total: entradas.length,
                 canciones: entradas.slice(0, 200),
                 nombre: opciones.nombre || '',
                 plataforma: opciones.plataforma || '',
                 aviso: opciones.aviso || '' };
      }
      const desde = datos.desde || 0;
      const cuantas = Math.max(1, Math.min(Number(datos.cuantas) || 5, 10));
      const tanda = entradas.slice(desde, desde + cuantas);
      const elegidas = datos.elegidas || {};
      const descartadas = datos.descartadas || [];
      const noEncontradas = [], ambiguas = [], pendientes = [];
      let resueltas = 0;
      for (let i = 0; i < tanda.length; i++) {
        const clave = String(desde + i);
        const entrada = tanda[i];
        if (descartadas.indexOf(clave) >= 0) {
          noEncontradas.push(entrada); continue;
        }
        const el = elegidas[clave];
        const cands = cand(entrada) || [];
        /* La duda se puede resolver con UNA opción o con VARIAS: el servidor
           de verdad acepta las dos formas (una suelta o una lista). */
        const elegs = el === undefined || el === null ? []
          : (Array.isArray(el) ? el : [el]);
        const utiles = elegs.filter(x => x && x.id_externo);
        if (utiles.length) {
          let puestas = 0;
          for (const uno of utiles) {
            const c = cands.find(x => String(x.id_externo) === String(uno.id_externo));
            if (c) { pendientes.push({ pos: desde + i, ficha: c }); resueltas++; puestas++; }
          }
          if (!puestas) noEncontradas.push(entrada);
          continue;
        }
        if (!cands.length) { noEncontradas.push(entrada); continue; }
        if (cands.length > 1 &&
            (cands[0].confianza - cands[1].confianza) < 0.10) {
          ambiguas.push({ titulo: entrada.titulo, artista: entrada.artista,
                          entrada: desde + i,
                          alternativas: cands.slice(0, 4).map(c => ({
                            titulo: c.titulo, artista: c.artista, album: c.album,
                            duracion: c.duracion, fuente: c.fuente,
                            id_externo: c.id_externo, confianza: c.confianza })) });
          continue;
        }
        pendientes.push({ pos: desde + i, ficha: cands[0] });
      }
      const anadidas = [];
      if (!ambiguas.length) {
        pendientes.sort((a, b) => a.pos - b.pos);     // orden del fichero
        for (const p of pendientes) {
          const id = p.ficha.fuente + ':' + p.ficha.id_externo;
          if (db.lista.indexOf(id) < 0) { db.lista.push(id); anadidas.push(p.ficha); }
        }
      }
      return { ok: true, total: entradas.length,
               procesadas: desde + tanda.length,
               quedan: Math.max(0, entradas.length - (desde + tanda.length)),
               anadidas: anadidas.length, resueltas: resueltas,
               noEncontradas: noEncontradas, ambiguas: ambiguas };
    }
  };
}

/* ---------- montar el módulo con los stubs ---------- */
function montar(srv, listaAbierta) {
  const els = {};

/* El modal de importar y el aviso: el manejador los usa al terminar. */
for (const id of ['imp-lista', 'imp-lista-progreso']) els[id] = new Fake(id);  const avisos = [], repintados = [], navegaciones = [];
  ['imp-lista-origen', 'imp-lista-datos', 'imp-lista-info', 'imp-lista-confirmar',
   'imp-lista-progreso', 'imp-ambiguos-lista', 'imp-lista-ambiguos',
   'imp-lista-nueva-fila', 'imp-lista-nueva', 'imp-lista-resumen',
   'imp-lista-pendientes', 'imp-ambiguos-si', 'imp-ambiguos-no'].forEach(
     i => els[i] = new Fake(i));
  const caja = { innerHTML: '' };
  const mod = { exports: {} };
  const sandbox = {
    module: mod, exports: mod.exports, console,
    t: (c) => TEXTOS[c] || c,
    $: (id) => els[id],
    esc: (x) => String(x == null ? '' : x),
    aviso: (txt) => avisos.push(txt),
    pintarListas: () => repintados.push('barra'),
    abrirLista: (id) => repintados.push('detalle:' + id),
    irA: (v) => navegaciones.push(v),
    impListaTanda: { lista: 'l_1' },
    listaAbierta: listaAbierta,
    api: (ruta, datos) => srv.api(ruta, datos),
    /* De mentira: aquí no hay pantalla que mantener encendida. */
    pantallaDespierta: () => {},
    pantallaDormir: () => {},
    setTimeout, Promise
  };
  const fn = new Function('module', 'exports', 'require',
    'with (this) { ' + codigo + '\nreturn module.exports; }');
  fn.call(sandbox, mod, mod.exports, require);
  return { els, avisos, repintados, navegaciones, M: mod.exports,
           srv };
}

/* ---------- 1) sin ambigüedades ---------- */
(async () => {
  console.log('\nflujo sin ambigüedades (lista de 2):');
  const entradas = [{ titulo: 'Tema A', artista: 'Artista A' },
                    { titulo: 'Tema B', artista: 'Artista B' }];
  const srv = servidorFalso({ entradas, candidatos: (t) => [{
      titulo: t.titulo, artista: t.artista, album: '', duracion: 100,
      fuente: 'deezer', id_externo: 'd:' + t.titulo, confianza: 1.0 }] });
  const ctx = montar(srv, 'l_1');
  ctx.els['imp-lista-origen'].value = 'texto';
  ctx.els['imp-lista-datos'].value = 'Tema A - Artista A\nTema B - Artista B';
  await ctx.M.impListaLeer();
  comprueba('la previa dice 2', /2/.test(ctx.els['imp-lista-info'].textContent
                                          || ctx.els['imp-lista-info'].innerHTML));
  let ex = null;
  try { await ctx.M.handlerSi(); } catch (e) { ex = e; }
  comprueba('sin excepción', ex === null, ex && ex.message);
  /* El aviso de la pantalla (wake.noApoyo) solo sale cuando el navegador
     no deja mantenerla encendida; aquí no hay pantalla, se ignora. */
  comprueba('aviso con las 2 canciones',
            ctx.avisos.some(a => /2 de 2/.test(a))
            && !ctx.avisos.some(a => /Lista cargada/.test(a) && !/2 de 2/.test(a)),
            JSON.stringify(ctx.avisos));
  comprueba('progreso completo', /2 \/ 2/.test(ctx.els['imp-lista-progreso'].textContent),
            ctx.els['imp-lista-progreso'].textContent);
  comprueba('repesó el detalle y la barra',
            ctx.repintados.indexOf('detalle:l_1') >= 0 &&
            ctx.repintados.indexOf('barra') >= 0, JSON.stringify(ctx.repintados));
  /* Al terminar, la importación vuelve a la pantalla de listas: eso es navegar
     una vez, no «navegación rara». */
  comprueba('al terminar vuelve a la pantalla de listas',
            ctx.navegaciones.length === 1
            && ctx.navegaciones[0] === 'listas',
            JSON.stringify(ctx.navegaciones));
  comprueba('la lista guardó las 2 en orden',
            ctx.srv.db.lista.length === 2 &&
            ctx.srv.db.lista[0] === 'deezer:d:Tema A' &&
            ctx.srv.db.lista[1] === 'deezer:d:Tema B',
            JSON.stringify(ctx.srv.db.lista));

  /* ---------- 2) con varias coincidencias ---------- */
  console.log('\nflujo con varias coincidencias (lista de 3, 2 ambiguas):');
  const entradas2 = [{ titulo: 'Tema A', artista: 'Artista A' },
                     { titulo: 'Tema B', artista: 'Artista B' },
                     { titulo: 'Tema C', artista: 'Artista C' }];
  const cands = (t) => {
    if (t.titulo === 'Tema A' || t.titulo === 'Tema B') {
      // dos opciones Igual de buenas: AMBIGUA
      return [{ titulo: t.titulo, artista: t.artista, album: '', duracion: 100,
                fuente: 'deezer', id_externo: 'd:' + t.titulo, confianza: 1.0 },
              { titulo: t.titulo + ' (directo)', artista: t.artista, album: '',
                duracion: 120, fuente: 'youtube', id_externo: 'yt:' + t.titulo,
                confianza: 1.0 }];
    }
    return [{ titulo: t.titulo, artista: t.artista, album: '', duracion: 100,
              fuente: 'deezer', id_externo: 'd:' + t.titulo, confianza: 1.0 }];
  };
  const srv2 = servidorFalso({ entradas: entradas2, candidatos: cands });
  const ctx2 = montar(srv2, 'l_1');
  ctx2.els['imp-lista-origen'].value = 'texto';
  ctx2.els['imp-lista-datos'].value = 'Tema A - Artista A\nTema B - Artista B\nTema C - Artista C';
  await ctx2.M.impListaLeer();
  ex = null;
  const prom = ctx2.M.handlerSi();
  await new Promise(r => setTimeout(r, 30));
  comprueba('se abrió la ventana de elegir',
            ctx2.els['imp-lista-ambiguos'].hidden === false);
  // elige la SEGUNDA alternativa de cada canción ambigua
  const alts = ctx2.els['imp-ambiguos-lista'].querySelectorAll('.amb-alt');
  comprueba('hay 2 alternativas por canción ambigua', alts.length === 4,
            String(alts.length));
  alts.filter((_, i) => i % 2 === 1).forEach(b => b.onclick());
  ctx2.els['imp-ambiguos-si'].onclick();
  try { await prom; } catch (e) { ex = e; }
  const conConfirmar = ctx2.srv.pedidos.filter(p => p.confirmar);
  comprueba('sin excepción', ex === null, ex && ex.message);
  comprueba('se hizo una segunda petición con lo elegido', conConfirmar.length === 2,
            String(conConfirmar.length));
  const ele = conConfirmar[1] && conConfirmar[1].elegidas;
  comprueba('la elección viaja al servidor',
            ele && (ele['0'] || ele[0]) && (ele['1'] || ele[1]),
            JSON.stringify(ele));
  comprueba('aviso con las 3 canciones',
            ctx2.avisos.some(a => /3 de 3/.test(a)),
            JSON.stringify(ctx2.avisos));
  /* El progreso llega hasta el final: las dudas YA NO lo dejan a medias.
     Con dudas, el texto pasa a «resolviendo» y al terminar entran las 3. */
  const tx = ctx2.els['imp-lista-progreso'].textContent;
  comprueba('la tanda llega al final y se resuelven las dudas',
            /3 \/ 3/.test(tx) || /dudas|dubtes|Resolv/i.test(tx), tx);
  comprueba('repesó el detalle', ctx2.repintados.indexOf('detalle:l_1') >= 0);
  const orden = ctx2.srv.db.lista;
  comprueba('guarda las 3 sin duplicados y EN ORDEN del fichero',
            orden.length === 3 &&
            orden[0] === 'youtube:yt:Tema A' &&
            orden[1] === 'youtube:yt:Tema B' &&
            orden[2] === 'deezer:d:Tema C', JSON.stringify(orden));

  /* ---------- 3) cancelar ---------- */
  console.log('\ncancelar la importación:');
  const srv3 = servidorFalso({ entradas: entradas2, candidatos: cands });
  const ctx3 = montar(srv3, 'l_1');
  ctx3.els['imp-lista-origen'].value = 'texto';
  ctx3.els['imp-lista-datos'].value = 'Tema A - Artista A';
  await ctx3.M.impListaLeer();
  ex = null;
  const prom3 = ctx3.M.handlerSi();
  await new Promise(r => setTimeout(r, 30));
  ctx3.els['imp-ambiguos-no'].onclick();
  try { await prom3; } catch (e) { ex = e; }
  comprueba('sin excepción al cancelar', ex === null, ex && ex.message);
  comprueba('dice que se canceló',
            /cancelada/i.test(ctx3.avisos.concat(
                [ctx3.els['imp-lista-progreso'].textContent]).join(' ')),
            ctx3.els['imp-lista-progreso'].textContent
            + ' / ' + JSON.stringify(ctx3.avisos));
  comprueba('no añadió nada', ctx3.srv.db.lista.length === 0,
            JSON.stringify(ctx3.srv.db.lista));

  /* ---------- 4) importador universal: plataforma con nombre ---------- */
  console.log('\nimportador universal (Spotify, lista con nombre):');
  const entradas4 = [{ titulo: 'Tema A', artista: 'Artista A' },
                     { titulo: 'Tema B', artista: 'Artista B' }];
  const srv4 = servidorFalso({
    entradas: entradas4,
    candidatos: (t) => [{
      titulo: t.titulo, artista: t.artista, album: '', duracion: 100,
      fuente: 'deezer', id_externo: 'd:' + t.titulo, confianza: 1.0 }],
    nombre: 'Mi lista de Spotify', plataforma: 'spotify' });
  const ctx4 = montar(srv4, 'l_1');
  ctx4.els['imp-lista-origen'].value = 'spotify';
  ctx4.els['imp-lista-datos'].value = 'https://open.spotify.com/playlist/abc';
  await ctx4.M.impListaLeer();
  comprueba('la previa trae el nombre original',
            ctx4.els['imp-lista-info'].textContent
              .indexOf('Mi lista de Spotify') >= 0,
            ctx4.els['imp-lista-info'].textContent);
  comprueba('aparece la opción de lista nueva',
            ctx4.els['imp-lista-nueva-fila'].hidden === false);
  ex = null;
  try { await ctx4.M.handlerSi(); } catch (e) { ex = e; }
  comprueba('sin excepción', ex === null, ex && ex.message);
  comprueba('creó una lista nueva con el nombre original',
            ctx4.srv.creadas.length === 1 &&
            ctx4.srv.creadas[0].nombre === 'Mi lista de Spotify',
            JSON.stringify(ctx4.srv.creadas));
  // la importación va a la lista NUEVA, no a la que estaba abierta
  const destino = ctx4.srv.pedidos.filter(p => p.confirmar)
    .map(p => p.lista);
  comprueba('importó en la lista creada',
            destino.length > 0 && destino[0] === 'l_nueva_0',
            JSON.stringify(destino));
  comprueba('guarda las 2 canciones', ctx4.srv.db.lista.length === 2,
            JSON.stringify(ctx4.srv.db.lista));
  // y el resumen final se pinta con el nombre, la plataforma y los números
  const res = ctx4.els['imp-lista-resumen'];
  comprueba('se pinta el resumen', res.hidden === false);
  comprueba('el resumen trae el nombre original y la plataforma',
            res.innerHTML.indexOf('Mi lista de Spotify') >= 0 &&
            res.innerHTML.indexOf('Spotify') >= 0, res.innerHTML.slice(0, 120));
  comprueba('el resumen cuenta las canciones',
            /2/.test(res.innerHTML), res.innerHTML.slice(0, 120));

  /* ---------- 5) texto pegado: sin nombre, sin lista nueva ---------- */
  console.log('\ntexto pegado (no hay nombre que traer):');
  const srv5 = servidorFalso({ entradas: entradas4, candidatos: (t) => [{
      titulo: t.titulo, artista: t.artista, album: '', duracion: 100,
      fuente: 'deezer', id_externo: 'd:' + t.titulo, confianza: 1.0 }] });
  const ctx5 = montar(srv5, 'l_1');
  ctx5.els['imp-lista-origen'].value = 'texto';
  ctx5.els['imp-lista-datos'].value = 'Tema A - Artista A';
  await ctx5.M.impListaLeer();
  comprueba('no se ofrece crear lista nueva',
            ctx5.els['imp-lista-nueva-fila'].hidden === true);
  ex = null;
  try { await ctx5.M.handlerSi(); } catch (e) { ex = e; }
  comprueba('sin excepción', ex === null, ex && ex.message);
  comprueba('no creó ninguna lista', ctx5.srv.creadas.length === 0,
            JSON.stringify(ctx5.srv.creadas));
  comprueba('importó en la lista abierta',
            ctx5.srv.pedidos.filter(p => p.confirmar)
              .every(p => p.lista === 'l_1'));

  /* ---------- 6) una canción que NO se encuentra ----------
     Albert (04/12/2026): «algunas se quedan sin identificar y no se ve
     cuáles». El resumen debe nombrarlas y ofrecer buscarlas a mano. */
  console.log('\nflujo con una canción no encontrada (lista de 3):');
  const entradas6 = [{ titulo: 'Tema A', artista: 'Artista A' },
                     { titulo: 'Rara', artista: 'Grupo Raro' },
                     { titulo: 'Tema C', artista: 'Artista C' }];
  const srv6 = servidorFalso({ entradas: entradas6, candidatos: (t) => {
      if (t.titulo === 'Rara') return [];                 // no se encuentra
      return [{ titulo: t.titulo, artista: t.artista, album: '', duracion: 100,
                fuente: 'deezer', id_externo: 'd:' + t.titulo, confianza: 1.0 }];
    } });
  const ctx6 = montar(srv6, 'l_1');
  ctx6.els['imp-lista-origen'].value = 'texto';
  ctx6.els['imp-lista-datos'].value =
    'Tema A - Artista A\nRara - Grupo Raro\nTema C - Artista C';
  await ctx6.M.impListaLeer();
  ex = null;
  try { await ctx6.M.handlerSi(); } catch (e) { ex = e; }
  comprueba('sin excepción', ex === null, ex && ex.message);
  const res6 = ctx6.els['imp-lista-resumen'];
  comprueba('el resumen se pinta', res6.hidden === false);
  comprueba('el resumen NOMBRA la canción que falta',
            res6.innerHTML.indexOf('Rara — Grupo Raro') >= 0,
            res6.innerHTML.slice(0, 200));
  comprueba('y ofrece un botón para buscarla a mano',
            res6.innerHTML.indexOf('data-buscar-no="Rara — Grupo Raro"') >= 0,
            res6.innerHTML.slice(0, 200));
  comprueba('las que sí entraron no salen en esa lista',
            res6.innerHTML.indexOf('Tema A') < 0 ||
            res6.innerHTML.indexOf('data-buscar-no="Tema A') < 0);
  comprueba('la lista guardó las otras dos en orden',
            ctx6.srv.db.lista.length === 2 &&
            ctx6.srv.db.lista[0] === 'deezer:d:Tema A' &&
            ctx6.srv.db.lista[1] === 'deezer:d:Tema C',
            JSON.stringify(ctx6.srv.db.lista));

  console.log('\n' + (fallos === 0 ? 'OK todo el flujo de importar' : fallos + ' FALLOS'));
  process.exit(fallos === 0 ? 0 : 1);
})().catch(e => { console.error('error de arnés:', e); process.exit(2); });
