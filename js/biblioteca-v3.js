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
  /* data-artista lo intercepta el oyente global de CAPTURA de app.js:
     al tocar un artista se abre su ficha, como en el resto de la app. */
  caja.innerHTML = nombres.map((a) => {
    const d = por[a];
    return `<button class="v3-artista v3-artista-grande" data-artista="${esc(a)}">
        <span class="v3-a-foto">
          ${d.portada ? `<img src="${esc(d.portada)}" alt="" loading="lazy" onerror="this.remove()">` : ''}
        </span>
        <b>${esc(a)}</b>
        <i>${d.n} ${esc(d.n === 1
          ? T('bib.v3.cancion1', 'canción')
          : T('bib.v3.canciones', 'canciones'))}</i>
      </button>`;
  }).join('');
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
  /* El armazón (pestañas y «+») se pinta una vez; el CONTENIDO de la pestaña
     abierta se refresca cada vez que se entra, para que no se quede con los
     datos de cuando se abrió la sesión. */
  if (!document.querySelector('#biblioteca-v3')) bibliotecaV3Pintar();
  await pintarActual();
}

/* repinta la pestaña abierta (al cambiar de idioma, por ejemplo) */
function pintarActual() {
  if (pestana === 'listas') return pintarListasV3();
  if (pestana === 'artistas') return pintarArtistasV3();
  return pintarCanciones();
}