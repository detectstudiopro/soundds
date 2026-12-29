/* ============================================================
   SoundDS v3 — LA BIBLIOTECA
   ============================================================
   La pestaña «Biblioteca» con el sistema visual nuevo, en tres pestañas:

   - **Canciones**: la biblioteca de siempre, tal cual (mismo pintado,
     mismas tarjetas, misma búsqueda).
   - **Listas**: tus listas y las de casa, en tarjetas grandes.
   - **Artistas**: tus artistas en círculo, con cuántas canciones tiene cada
     uno; al tocar uno se abre su ficha (la de siempre).

   Y una fila de «+» para añadir de verdad, usando los caminos que ya tiene
   la app: buscar y guardar música, importar una lista y crear una lista.
   Nada de pódcasts inventados: SoundDS todavía no gestiona pódcasts.
   ============================================================ */

import { t as _t } from './i18n.js?v=__VERSION__';

const T = (k, d) => { try { const v = _t(k); return (v && v !== k) ? v : d; } catch (e) { return d; } };

let pestana = 'canciones';

function esc(s) {
  const A = String.fromCharCode(38);
  return String(s == null ? '' : s)
    .replace(new RegExp(A, 'g'), A + 'amp;')
    .replace(/</g, A + 'lt;')
    .replace(/>/g, A + 'gt;')
    .replace(/"/g, A + 'quot;');
}

/* ---------- las tres pestañas, con lo que se ve dentro ---------- */

async function pintarCanciones() {
  if (window.pintarBiblioteca) window.pintarBiblioteca();
}

async function pintarListasV3() {
  const caja = document.querySelector('#biblioteca-lista');
  if (!caja) return;
  let r = { listas: [] };
  try {
    r = await (await fetch('/api/listas', { credentials: 'same-origin' })).json();
  } catch (e) { /* sin red: se ve el mensaje de siempre abajo */ }
  const listas = (r && r.listas) || [];
  const modo = (() => { try { return localStorage.getItem('soundds.vista') || 'iconos'; } catch (e) { return 'iconos'; } })();
  if (modo === 'carrusel' && listas.length && window.coverflowMontar) {
    /* 5.0.17: a Llistes, el carrusel mostra LLISTES, no cançons. */
    window.coverflowMontar(caja, listas.map(l => ({
      id: l.id, titulo: l.nombre,
      artista: (l.n_canciones != null ? l.n_canciones + ' ' + T('bib.v3.canciones', 'canciones') : ''),
      portada: l.portada || '' })),
      (l) => { if (window.irA) window.irA('listas');
               if (window.abrirLista) window.abrirLista(l.id); });
    return;
  }
  caja.className = 'v3-listas';
  if (!listas.length) {
    caja.innerHTML = `<div class="vacio">${esc(T('listas.vacia', 'Todavía no hay listas'))}</div>`;
    return;
  }
  caja.innerHTML = `<div class="v3-listas-rej">` + listas.map((l) => `
    <div class="v3-lista">
      <button class="v3-lista-abrir" data-lista-ir="${esc(l.id)}">
        <b>${esc(l.nombre)}</b>
        <i>${l.n_canciones != null ? l.n_canciones + ' ' + esc(l.n_canciones === 1
          ? T('bib.v3.cancion1', 'canción')
          : T('bib.v3.canciones', 'canciones')) : ''}</i>
        <em>${l.usuario_id ? esc(T('bib.v3.mia', 'Tuya')) : esc(T('bib.v3.casa', 'De la casa'))}</em>
      </button>
      ${l.usuario_id ? `<button class="v3-lista-comp" data-lista-compartir="${esc(l.id)}"
            title="${esc(T('bib.v3.compartir', 'Compartir'))}">⇗</button>` : ''}
    </div>`).join('') + `</div>`;
  caja.querySelectorAll('.v3-lista-abrir[data-lista-ir]').forEach((b) => {
    b.onclick = () => {
      if (window.irA) window.irA('listas');
      if (window.abrirLista) window.abrirLista(b.dataset.listaIr);
    };
  });
  /* Compartir: el reparto con correos (y ver con quién está compartida) vive
     en Configuración → «Mis listas». Aquí solo se lleva hasta allí y se baja
     a esa sección (Albert, 06/12/2026: «¿lo de los enlaces de las listas?»). */
  caja.querySelectorAll('[data-lista-compartir]').forEach((b) => {
    b.onclick = () => {
      const abrir = document.getElementById('btn-perfil');
      if (abrir) abrir.click();
      setTimeout(() => {
        const seccion = document.getElementById('config-listas');
        const panel = seccion && seccion.closest('.panel');
        if (panel) panel.scrollIntoView({ block: 'center', behavior: 'smooth' });
      }, 400);
    };
  });
}

async function pintarArtistasV3() {
  const caja = document.querySelector('#biblioteca-lista');
  if (!caja) return;
  let b = { canciones: [] };
  try {
    b = await (await fetch('/api/biblioteca', { credentials: 'same-origin' })).json();
  } catch (e) { /* sin red: vacío */ }
  const bib = (b && b.canciones) || [];
  const por = {};
  bib.forEach((c) => {
    const a = (c.artista || '').trim();
    if (!a) return;
    por[a] = por[a] || { n: 0, portada: c.portada || '' };
    por[a].n += 1;
    if (!por[a].portada && c.portada) por[a].portada = c.portada;
  });
  const nombres = Object.keys(por).sort((x, y) => por[y].n - por[x].n);
  caja.className = 'v3-artistas-caja';
  if (!nombres.length) {
    caja.innerHTML = `<div class="vacio">${esc(T('est.vacio', 'Todavía no hay nada'))}</div>`;
    return;
  }
  /* Las FOTOS DE ARTISTA (retrato, no la portada del disco) vienen ya
     guardadas en la respuesta de la biblioteca: cero espera. Las que falten
     se piden UNA A UNA en segundo plano y se van colocando cuando lleguen
     (como los géneros): la pantalla nunca espera. */
  const fotos = (b && b.artistas_fotos) || {};
  const faltan = nombres.filter((a) => !fotos[a]);
  /* data-artista lo intercepta el oyente global de CAPTURA de app.js:
     al tocar un artista se abre su ficha, como en el resto de la app. */
  caja.innerHTML = nombres.map((a) => {
    const d = por[a];
    const foto = fotos[a] || '';
    const src = foto || d.portada || '';
    const esFoto = !!foto;
    return `<button class="v3-artista v3-artista-grande" data-artista="${esc(a)}">
        <span class="v3-a-foto">
          ${src ? `<img src="${esc(src)}" alt="" loading="lazy"${esFoto ? '' : ' data-portada="1"'}>` : ''}
        </span>
        <b>${esc(a)}</b>
        <i>${d.n} ${esc(d.n === 1
          ? T('bib.v3.cancion1', 'canción')
          : T('bib.v3.canciones', 'canciones'))}</i>
      </button>`;
  }).join('');
  fotosDeArtistaRellenar(caja, faltan);
}

/* Pide las fotos que faltan, de TRES en TRES como mucho, y las cambia en su
   sitio cuando llegan. Si una no existe o la red falla, se queda la portada
   de la canción: es lo que se veía antes, no se pierde nada. */
let _colaFotos = [];
let _fotosEnMarcha = 0;
async function fotosDeArtistaRellenar(caja, nombres) {
  _colaFotos = nombres || [];
  if (!_colaFotos.length) return;
  while (_colaFotos.length && _fotosEnMarcha < 3) {
    const a = _colaFotos.shift();
    _fotosEnMarcha += 1;
    try {
      const r = await (await fetch(
        '/api/artista-foto?artista=' + encodeURIComponent(a),
        { credentials: 'same-origin' })).json();
      const tarjeta = caja.querySelector(`.v3-artista[data-artista="${a.replace(/"/g, '\\"')}"]`);
      if (r && r.url && tarjeta) {
        const cajaFoto = tarjeta.querySelector('.v3-a-foto');
        if (cajaFoto) {
          cajaFoto.innerHTML = `<img src="${esc(r.url)}" alt="" loading="lazy">`;
        }
      }
    } catch (e) { /* sin foto: se queda la portada */ }
    _fotosEnMarcha -= 1;
  }
}

/* ---------- el bloque entero ---------- */

export function bibliotecaV3Pintar() {
  const vista = document.querySelector('[data-vista="biblioteca"]');
  if (!vista) return;

  const PESTANAS = [
    { id: 'canciones', texto: T('bib.v3.cancionesTab', 'Canciones') },
    { id: 'listas',    texto: T('nav.listas', 'Listas') },
    { id: 'artistas',  texto: T('bib.v3.artistas', 'Artistas') },
  ];

  let bloque = document.querySelector('#biblioteca-v3');
  if (!bloque) {
    bloque = document.createElement('div');
    bloque.id = 'biblioteca-v3';
    vista.insertBefore(bloque, vista.firstChild);
  }
  bloque.innerHTML = `
    <div class="v3-pestanas" role="tablist">
      ${PESTANAS.map(p => `
        <button class="v3-pestana ${p.id === pestana ? 'activa' : ''}"
                data-v3-pestana="${p.id}" role="tab"
                aria-selected="${p.id === pestana}">${esc(p.texto)}</button>`).join('')}
    </div>
    <div class="v3-anadir">
      <button class="v3-mas-btn" data-anadir="buscar">＋ ${esc(T('bib.v3.anadirMusica', 'Añadir música'))}</button>
      <button class="v3-mas-btn" data-anadir="importar">＋ ${esc(T('bib.v3.importarLista', 'Importar lista'))}</button>
      <button class="v3-mas-btn" data-anadir="crearLista">＋ ${esc(T('bib.v3.crearLista', 'Crear lista'))}</button>
    </div>`;

  bloque.querySelectorAll('[data-v3-pestana]').forEach((b) => {
    b.onclick = async () => {
      pestana = b.dataset.v3Pestana;
      /* Artistes no usa el selector de cançons: fora, no enganya. */
      const sel = document.querySelector('[data-vista="biblioteca"] .vistas-toggle');
      if (sel) sel.hidden = pestana === 'artistas';
      bloque.querySelectorAll('.v3-pestana').forEach(x =>
        x.classList.toggle('activa', x.dataset.v3Pestana === pestana));
      if (pestana === 'canciones') await pintarCanciones();
      if (pestana === 'listas') await pintarListasV3();
      if (pestana === 'artistas') await pintarArtistasV3();
    };
  });
  bloque.querySelectorAll('[data-anadir]').forEach((b) => {
    b.onclick = () => {
      const cual = b.dataset.anadir;
      if (cual === 'buscar') { if (window.irA) window.irA('buscar'); return; }
      if (cual === 'crearLista') { if (window.irA) window.irA('listas'); return; }
      /* importar: se abre el importador de siempre, el de la pantalla de
         listas. Se pulsa su botón para no duplicar la lógica. */
      const boton = document.getElementById('lista-importar-general');
      if (boton) boton.click();
    };
  });
}

export async function bibliotecaV3() {
  /* El armazón (pestañas y «+») se repinta en cada entrada: pintado una
     sola vez se quedaba en el idioma de arranque («Tus canciones»,
     «Importar») aunque la cuenta estuviera en catalán (21/12/2026). */
  bibliotecaV3Pintar();
  await pintarActual();
}

/* repinta la pestaña abierta (al cambiar de idioma, por ejemplo) */
function pintarActual() {
  if (pestana === 'listas') return pintarListasV3();
  if (pestana === 'artistas') return pintarArtistasV3();
  return pintarCanciones();
}