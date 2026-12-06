/* ============================================================
   SoundDS v3 — LA PORTADA DE INICIO
   ============================================================
   Lo primero que se ve al abrir la app, con el sistema visual nuevo
   (css/v3.css): buscador protagonista, foto de portada, cuadrados de color
   por sección, «sigue escuchando» y tus artistas en círculo.

   No toca la lógica de la app: solo pinta un bloque delante de lo que ya
   había y respeta los ids que usa app.js.
   ============================================================ */

const COL = {
  rosa: '#ff2e88', violeta: '#8f5cff', lima: '#a8d92f',
  cian: '#12b8ab', naranja: '#f2691e', azul: '#2b6fd6', noche: '#1b1533',
};

const SECCIONES = [
  { texto: 'Tu música',   ir: 'biblioteca', color: COL.rosa },
  { texto: 'Tus listas',  ir: 'listas',     color: COL.violeta },
  { texto: 'Favoritos',   ir: 'favoritos',  color: COL.naranja },
  { texto: 'Descubrir',   ir: 'novedades',  color: COL.cian },
  { texto: 'Karaoke',     ir: 'karaoke',    color: COL.azul },
  { texto: 'Ambiente',    ir: 'experience', color: COL.noche },
];

/* el SVG de la lupa, para no depender de ningún fichero */
const LUPA = `<svg width="21" height="21" viewBox="0 0 24 24" fill="none"
  stroke="currentColor" stroke-width="2.4" stroke-linecap="round">
  <circle cx="11" cy="11" r="7"/><path d="M20 20l-3.6-3.6"/></svg>`;

let pintado = false;

export function inicioV3Pintar(datos) {
  const caja = document.querySelector('#inicio-1x');
  if (!caja) return;
  const bib = (datos && datos.biblioteca) || [];
  const recientes = (datos && datos.recientes) || [];

  /* la canción que se usa de foto: la más reciente o la primera */
  const foto = recientes[0] || bib[0] || {};
  /* ¿Suena algo ahora mismo? El hero no debe prometer «sigue escuchando»
     cuando no hay nada sonando (Albert, 06/12/2026). */
  const sonandoAhora = !!(window.sonando && !window.sonando.paused
                          && window.sonando.currentTime > 0);
  /* los «artistas» salen de las canciones: su portada y su nombre */
  const artistas = [];
  const vistos = {};
  bib.forEach((c) => {
    const a = (c.artista || '').trim();
    if (!a || vistos[a] || artistas.length >= 8) return;
    vistos[a] = 1;
    if (c.portada) artistas.push({ nombre: a, portada: c.portada });
  });

  /* ---------- el bloque nuevo, delante de lo que ya había ---------- */
  let html = '';

  /* el saludo, con los ids que la app ya usa */
  html += `<header class="v3-saludo">
      <div>
        <p class="v3-s Etq" id="x-hola-etiqueta">SoundDS</p>
        <h1 class="v3-s-nombre" id="x-hola-nombre">—</h1>
      </div>
    </header>`;

  /* el buscador protagonista */
  html += `<div class="v3-buscador" id="v3-buscador-caja">
      ${LUPA}
      <span>¿Qué te apetece escuchar?</span>
    </div>`;

  /* la portada: la foto manda */
  if (foto.portada) {
    html += `<div class="v3-hero">
        <img src="${foto.portada}" alt="" crossorigin="anonymous"
             onerror="this.parentElement.querySelector('.v3-h-velo').style.background='linear-gradient(115deg,#2b1b4a,#0d0a18)'">
        <div class="v3-h-velo"></div>
        <div class="v3-h-texto">
          <p class="v3-h-etq">${sonandoAhora ? 'Sigue escuchando' : 'Tu música'}</p>
          <h2 class="v3-h-tit">${esc(foto.titulo || 'Tu música')}</h2>
          <p class="v3-h-sub">${esc(foto.artista || '')}</p>
        </div>
      </div>`;
  }

  /* los cuadrados de color */
  html += `<div class="v3-cuadros">` + SECCIONES.map((s, i) => {
    const port = artistas[i % Math.max(1, artistas.length)];
    return `<button class="v3-cuadro" data-ir="${s.ir}"
              style="background:linear-gradient(135deg,${s.color},${s.color}cc)">
        <span>${s.texto}</span>
        ${port ? `<img src="${port.portada}" alt="" onerror="this.remove()"
                     crossorigin="anonymous">` : ''}
      </button>`;
  }).join('') + `</div>`;

  /* sigue escuchando, el rectángulo semitransparente */
  if (recientes[1] || bib[1]) {
    const r = recientes[1] || bib[1];
    html += `<div class="v3-rect" data-cancion="${esc(r.id || '')}">
        <div class="v3-r-luz"></div>
        <div class="v3-r-foto">
          ${r.portada ? `<img src="${esc(r.portada)}" alt="" onerror="this.remove()">` : ''}
        </div>
        <div class="v3-r-texto">
          <b>${esc(r.titulo || '')}</b>
          <i>${esc(r.artista || '')}</i>
        </div>
      </div>`;
  }

  /* tus artistas, en círculo */
  if (artistas.length) {
    html += `<h3 class="v3-sep">Tus artistas</h3><div class="v3-artistas">`
         + artistas.map(a => `
          <button class="v3-artista" data-artista="${esc(a.nombre)}">
            <span class="v3-a-foto">
              <img src="${esc(a.portada)}" alt="" onerror="this.closest('.v3-artista').remove()">
            </span>
            <b>${esc(a.nombre)}</b>
          </button>`).join('') + `</div>`;
  }

  /* se monta delante, sin borrar lo que la app ya pinta detrás */
  let bloque = document.querySelector('#inicio-v3');
  if (!bloque) {
    bloque = document.createElement('div');
    bloque.id = 'inicio-v3';
    caja.insertBefore(bloque, caja.firstChild);
  }
  bloque.innerHTML = html;
  pintado = true;

  /* ---------- que todo responda al toque ---------- */
  bloque.querySelectorAll('.v3-cuadro[data-ir]').forEach(b => {
    b.onclick = () => {
      const ir = b.dataset.ir;
      const nav = document.querySelector(`nav button[data-ir="${ir}"]`);
      if (nav) nav.click();
      else if (window.irA) window.irA(ir);
    };
  });
  const bs = document.querySelector('#v3-buscador-caja');
  if (bs) bs.onclick = () => {
    const real = document.querySelector('#campo-buscar');
    const nav = document.querySelector('nav button[data-ir="buscar"]');
    if (nav) nav.click();
    if (real) setTimeout(() => real.focus(), 250);
  };
  bloque.querySelectorAll('.v3-rect[data-cancion]').forEach(b => {
    b.onclick = () => {
      const id = b.dataset.cancion;
      if (id && window.desdeInicio) window.desdeInicio(id);
    };
  });
  bloque.querySelectorAll('.v3-artista[data-artista]').forEach(b => {
    b.onclick = () => {
      const a = b.dataset.artista;
      if (a && window.buscarArtista) window.buscarArtista(a);
    };
  });
}

function esc(s) {
  const A = String.fromCharCode(38);
  return String(s == null ? '' : s)
    .replace(new RegExp(A, 'g'), A + 'amp;')
    .replace(/</g, A + 'lt;')
    .replace(/>/g, A + 'gt;')
    .replace(/"/g, A + 'quot;');
}

/* ============================================================
   Coger los datos y pintar. Se llama cada vez que se abre Inicio.
   ============================================================ */
export async function inicioV3() {
  if (pintado) return;
  let b = { canciones: [] }, e = {};
  try {
    b = await (await fetch('/api/biblioteca', { credentials: 'same-origin' })).json();
  } catch (err) { /* sin red: se ve la app como siempre */ }
  try {
    e = await (await fetch('/api/estadisticas', { credentials: 'same-origin' })).json();
  } catch (err) { /* sin datos: la portada sale sin foto */ }
  inicioV3Pintar({ biblioteca: b.canciones || [], recientes: e.recientes || [] });
}