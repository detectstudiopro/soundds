/* ============================================================
   SoundDS v3 — LA PORTADA DE INICIO
   ============================================================
   Lo primero que se ve al abrir la app, con el sistema visual nuevo
   (css/v3.css): buscador protagonista, foto de portada, cuadrados de color
   por sección, «sigue escuchando» y tus artistas en círculo.

   No toca la lógica de la app: solo pinta un bloque delante de lo que ya
   había y respeta los ids que usa app.js.
   ============================================================ */

import { t as _t } from './i18n.js?v=__VERSION__';

const COL = {
  rosa: '#ff2e88', violeta: '#8f5cff', lima: '#a8d92f',
  cian: '#12b8ab', naranja: '#f2691e', azul: '#2b6fd6', noche: '#1b1533',
};

/* atajo: la clave traducida, o la palabra de casa si falta.
   Va ANTES de las secciones, que lo usan (si no, el módulo entero se caía:
   «Cannot access 'T' before initialization» y no se pintaba NADA —
   Albert, 06/12/2026). */
const T = (k, d) => { try { const v = _t(k); return (v && v !== k) ? v : d; } catch (e) { return d; } };

/* Las secciones se calculan al pintar (no al cargar el módulo), para que
   los cuadros salgan en el idioma que toque ese día. */
const secciones = () => [
  { texto: T('v3.sec.musica', 'Tu música'),     ir: 'biblioteca', color: COL.rosa },
  { texto: T('v3.sec.listas', 'Tus listas'),    ir: 'listas',     color: COL.violeta },
  { texto: T('v3.sec.favoritos', 'Favoritos'),  ir: 'favoritos',  color: COL.naranja },
  { texto: T('v3.sec.descubrir', 'Descubrir'),  ir: 'novedades',  color: COL.cian },
  { texto: T('v3.sec.karaoke', 'Karaoke'),      ir: 'karaoke',    color: COL.azul },
  { texto: T('v3.sec.ambiente', 'Ambiente'),    ir: 'experience', color: COL.noche },
];

/* el SVG de la lupa, para no depender de ningún fichero */
const LUPA = `<svg width="21" height="21" viewBox="0 0 24 24" fill="none"
  stroke="currentColor" stroke-width="2.4" stroke-linecap="round">
  <circle cx="11" cy="11" r="7"/><path d="M20 20l-3.6-3.6"/></svg>`;

let pintado = null;      /* en qué idioma está pintado, para repintar si cambia */

/* Marca la vista de Inicio como «v3»: con eso css/v3.css aparta la portada
   clásica. Se hace en cuanto se carga el módulo, ANTES de que app.js pinte
   nada, para que no se lleguen a ver las dos portadas seguidas. */
function marcarV3() {
  const v = document.querySelector('[data-vista="inicio"]');
  if (v) v.classList.add('v3-portada');
}
marcarV3();
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', marcarV3, { once: true });
}

export function inicioV3Pintar(datos) {
  const caja = document.querySelector('#inicio-1x');
  if (!caja) return;

  /* el saludo que ya haya puesto la app («Buenos días, Albert») se
     conserva: si no, repintar lo dejaba en «—» */
  const etqVieja = (document.getElementById('x-hola-etiqueta') || {}).textContent || '';
  const nomViejo = (document.getElementById('x-hola-nombre') || {}).textContent || '';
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
        <p class="v3-s-Etq" id="x-hola-etiqueta">${esc(etqVieja || 'SoundDS')}</p>
        <h1 class="v3-s-nombre" id="x-hola-nombre">${esc(nomViejo || '—')}</h1>
      </div>
    </header>`;

  /* Reyes (1-6 de enero, con el tema Navidad): la estrella de Oriente arriba
     y la caravana caminando sobre el buscador (Albert, 12/12/2026). Solo se
     ve con body.reyes (lo pone temaAlEntrar según la fecha). */
  html += `<div class="reyes-estrella" aria-hidden="true"><svg width="40" height="40" viewBox="0 0 60 60"><polygon points="30,0 37,23 60,30 37,37 30,60 23,37 0,30 23,23" fill="#ffd970"/></svg></div>
  <svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
    <g id="rey-camello">
      <path class="rey-pata-trasera-lejana" d="M17 50 h6 l-1 29 h-5 z" fill="currentColor"/>
      <path class="rey-pata-delantera-lejana" d="M79 50 h6 l-1 29 h-5 z" fill="currentColor"/>
      <path d="M14 44 Q16 30 38 32 L58 30 Q66 16 78 28 L88 34 Q106 36 104 50 Q102 62 84 63 L34 63 Q16 62 14 44 Z" fill="currentColor"/>
      <path class="rey-pata-trasera-cercana" d="M27 50 h7 l-1 29 h-5 z" fill="currentColor"/>
      <path class="rey-pata-delantera-cercana" d="M88 50 h7 l-1 29 h-5 z" fill="currentColor"/>
      <g class="rey-cuello">
        <path d="M96 44 Q104 30 110 18" stroke="currentColor" stroke-width="9" fill="none" stroke-linecap="round"/>
        <ellipse cx="113" cy="17" rx="9" ry="6" transform="rotate(-18 113 17)" fill="currentColor"/>
        <circle cx="108" cy="11" r="3" fill="currentColor"/>
      </g>
      <path class="rey-cola" d="M15 42 Q6 52 10 64" stroke="currentColor" stroke-width="4" fill="none" stroke-linecap="round"/>
      <g class="rey-jinete">
        <path d="M50 34 L59 12 L68 34 Z" fill="var(--rey-robe, #8e44ad)"/>
        <circle cx="59" cy="9" r="4.5" fill="currentColor"/>
        <path d="M53 6 L56 1 L59 5 L62 1 L65 6 Z" fill="#eec478"/>
      </g>
    </g>
  </defs></svg>
  <div class="reyes-escena" aria-hidden="true">
    <div class="reyes-fila">
      <svg class="rey-c1" width="48" height="31" viewBox="0 0 122 80"><use href="#rey-camello"/></svg>
      <svg class="rey-c2" width="42" height="28" viewBox="0 0 122 80" style="--rey-robe:#27864a"><use href="#rey-camello"/></svg>
      <svg class="rey-c3" width="36" height="24" viewBox="0 0 122 80" style="--rey-robe:#2456a6"><use href="#rey-camello"/></svg>
    </div>
  </div>`;

  /* el buscador protagonista */
  /* 23/12/2026 (Albert): campo REAL. Se escribe aquí mismo y los
     resultados salen debajo, sin saltar a la pestaña Buscar ni hacer
     scroll para encontrar el foco en el móvil. */
  html += `<div class="v3-buscador" id="v3-buscador-caja">
      ${LUPA}
      <input type="search" id="v3-buscador-campo" autocomplete="off"
             enterkeyhint="search"
             placeholder="${esc(T('v3.buscador', '¿Qué te apetece escuchar?'))}"
             aria-label="${esc(T('v3.buscador', '¿Qué te apetece escuchar?'))}">
        <div class="muneco-navidad" aria-hidden="true"><svg width="76" height="93" viewBox="0 -8 100 122">
          <ellipse cx="50" cy="113" rx="34" ry="6" fill="#ffffff" opacity="0.85"/>
          <path d="M33 66 L15 50 M19 46 l-6 -4 M21 52 l-7 -1" stroke="#7a4a21" stroke-width="3.5" fill="none" stroke-linecap="round"/>
          <path d="M67 66 L85 52 M81 48 l6 -5 M79 55 l7 -2" stroke="#7a4a21" stroke-width="3.5" fill="none" stroke-linecap="round"/>
          <circle cx="50" cy="88" r="25" fill="#ffffff"/>
          <circle cx="50" cy="57" r="18" fill="#ffffff"/>
          <circle cx="50" cy="52" r="1.8" fill="#222"/>
          <circle cx="50" cy="62" r="1.8" fill="#222"/>
          <rect x="37" y="37" width="26" height="8" rx="4" fill="#c0392b"/>
          <rect x="58" y="41" width="8" height="16" rx="3" fill="#c0392b" transform="rotate(8 62 49)"/>
          <g id="muneco-cabeza">
            <circle cx="50" cy="24" r="13" fill="#ffffff"/>
            <circle cx="45.5" cy="22" r="1.8" fill="#222"/>
            <circle cx="54.5" cy="22" r="1.8" fill="#222"/>
            <polygon points="50,24 50,29.5 59,27" fill="#e67e22"/>
            <path id="muneco-sonrisa" d="M44 28 Q50 33 56 28" stroke="#222" stroke-width="1.8" fill="none" stroke-linecap="round"/>
            <path id="muneco-sonrisa-grande" d="M42 27 Q50 36 58 27" stroke="#222" stroke-width="2" fill="none" stroke-linecap="round"/>
            <rect x="42" y="1" width="16" height="10" rx="2" fill="#222"/>
            <rect x="38" y="10" width="24" height="3.5" rx="1.7" fill="#222"/>
          </g>
          <g class="muneco-chispas" fill="#ffd970">
            <path d="M20 4 l2.2 5 5 2.2 -5 2.2 -2.2 5 -2.2 -5 -5 -2.2 5 -2.2 z"/>
            <path d="M76 12 l1.8 4 4 1.8 -4 1.8 -1.8 4 -1.8 -4 -4 -1.8 4 -1.8 z"/>
          </g>
        </svg></div>
    </div>
    <div id="v3-resultados-inicio" class="v3-resultados-inicio" hidden></div>`;

  /* la portada: la foto manda — y TOCARLA LA PONE (Albert, 12/12/2026:
     tocaba Jenifer en el inicio y «no hace nada»: la tarjeta grande no tenía
     ningún onclick; el botón ▶ del inicio 1.x ni se ve con la portada v3). */
  if (foto.portada) {
    html += `<div class="v3-hero" data-cancion="${esc(foto.id || '')}"
        role="button" tabindex="0"
        aria-label="${esc(T('v3.heroEscuchar', 'Escuchar'))} ${esc(foto.titulo || '')}">
        <img src="${foto.portada}" alt="" crossorigin="anonymous"
             onerror="this.parentElement.querySelector('.v3-h-velo').style.background='linear-gradient(115deg,#2b1b4a,#0d0a18)'">
        <div class="v3-h-velo"></div>
        <div class="v3-h-texto">
          <p class="v3-h-etq">${sonandoAhora ? T('v3.sigue', 'Sigue escuchando') : T('v3.tumusica', 'Tu música')}</p>
          <h2 class="v3-h-tit">${esc(foto.titulo || 'Tu música')}</h2>
          <p class="v3-h-sub">${esc(foto.artista || '')}</p>
        </div>
        <span class="v3-h-play" aria-hidden="true">${sonandoAhora ? '⏸' : '▶'}</span>
      </div>`;
  }

  /* los cuadrados de color */
  html += `<div class="v3-cuadros">` + secciones().map((s, i) => {
    const port = artistas[i % Math.max(1, artistas.length)];
    return `<button class="v3-cuadro" data-ir="${s.ir}"
              style="background:linear-gradient(135deg,${s.color},${s.color}cc)">
        <span>${s.texto}</span>
        ${port ? `<img src="${port.portada}" alt="" onerror="this.remove()"
                     crossorigin="anonymous">` : ''}
      </button>`;
  }).join('') + `</div>`;

  /* Carrusel de carátulas (Albert, 29/12/2026): deslizar solo mira;
     tocar la central pone esa canción. Se monta tras pintar el bloque. */
  if (bib.length) {
    const modo = (() => { try { return localStorage.getItem('soundds.vista') || 'carrusel'; } catch (e) { return 'carrusel'; } })();
    html += `<h3 class="v3-sep">${T('v3.sec.musica', 'Tu música')}</h3>`
      + `<div class="vistas-toggle cf-selector" id="v3-selector">`
      + ['iconos','lista','carrusel'].map(m =>
          `<button class="toggle${modo === m ? ' activo' : ''}" data-v3-vista="${m}">${T('bib.' + m, m)}</button>`).join('')
      + `</div><div id="v3-coverflow"></div>`;
  }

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
    html += `<h3 class="v3-sep">${T('v3.artistas', 'Tus artistas')}</h3><div class="v3-artistas">`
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
  /* la clase es la que css/v3.css usa para apartar la portada clásica */
  marcarV3();
  caja.hidden = false;

  /* ---------- que todo responda al toque ---------- */
  bloque.querySelectorAll('.v3-cuadro[data-ir]').forEach(b => {
    b.onclick = () => {
      const ir = b.dataset.ir;
      const nav = document.querySelector(`nav button[data-ir="${ir}"]`);
      if (nav) nav.click();
      else if (window.irA) window.irA(ir);
    };
  });
  /* Buscar desde el Inicio, allí mismo (23/12/2026). Nada de navegar a
     la pestaña Buscar: escribir, ver resultados debajo y tocar para oír. */
  const campoInicio = bloque.querySelector('#v3-buscador-campo');
  const cajaRes = bloque.querySelector('#v3-resultados-inicio');
  if (campoInicio && cajaRes) {
    let temporizador = null;
    let numeroBusqueda = 0;
    const pintarResultados = (lista) => {
      if (!lista.length) {
        cajaRes.innerHTML = `<div class="vacio">${esc(T('est.sinResultados', 'Sin resultados.'))}</div>`;
        cajaRes.hidden = false;
        return;
      }
      /* Cada resultado lleva su «+» para añadirlo a una lista sin que
         suene (Albert, 25/12/2026): tocar la canción la pone, tocar el
         + abre el menú de listas. */
      cajaRes.innerHTML = lista.slice(0, 12).map((c, i) => `
        <div class="v3-cancion">
          <button class="v3-cancion-oir" data-res-inicio="${i}">
            <span class="v3-c-foto">
              ${c.portada ? `<img src="${esc(c.portada)}" alt="" loading="lazy" onerror="this.remove()">` : ''}
            </span>
            <span class="v3-c-texto">
              <b>${esc(c.titulo || '')}</b>
              <i>${esc(c.artista || '')}</i>
            </span>
          </button>
          <button class="v3-anadir-lista" data-anadir-inicio="${i}"
                  aria-label="${esc(T('listas.anadirA', 'Añadir a lista'))}"
                  title="${esc(T('listas.anadirA', 'Añadir a lista'))}">${esc(T('buscar.anadirListaCorto', '+ Lista'))}</button>
        </div>`).join('');
      cajaRes.hidden = false;
      cajaRes.querySelectorAll('[data-res-inicio]').forEach((b) => {
        b.onclick = () => {
          const ficha = lista[Number(b.dataset.resInicio)];
          if (ficha && window.oirDesdeInicio) window.oirDesdeInicio(ficha, lista);
        };
      });
      cajaRes.querySelectorAll('[data-anadir-inicio]').forEach((b) => {
        b.onclick = (ev) => {
          ev.stopPropagation();
          const ficha = lista[Number(b.dataset.anadirInicio)];
          if (ficha && window.anadirAListaDesdeInicio) {
            window.anadirAListaDesdeInicio(ficha);
          }
        };
      });
    };
    campoInicio.oninput = () => {
      const q = campoInicio.value.trim();
      clearTimeout(temporizador);
      numeroBusqueda += 1;
      const mio = numeroBusqueda;
      bloque.classList.toggle('buscando-inicio', q.length >= 2);
      if (q.length < 2) { cajaRes.hidden = true; cajaRes.innerHTML = ''; return; }
      cajaRes.innerHTML = `<div class="vacio">${esc(T('buscar.buscando', 'Buscando…'))}</div>`;
      cajaRes.hidden = false;
      temporizador = setTimeout(async () => {
        try {
          const lista = window.buscarDesdeInicio
            ? await window.buscarDesdeInicio(q) : [];
          if (mio !== numeroBusqueda) return;
          pintarResultados(lista || []);
        } catch (e) {
          if (mio !== numeroBusqueda) return;
          cajaRes.innerHTML = `<div class="vacio">${esc(T('err.red', 'Sin red'))}</div>`;
          cajaRes.hidden = false;
        }
      }, 320);
    };
  }
  /* Poner una canción de la portada con la FICHA en la mano (bib/recientes
     ya la traen completa). El puente por id (`desdeInicio`) busca en la
     biblioteca de la app, que puede no haber cargado todavía al pintar la
     portada: en local el toque respondía «No se ha podido conectar» sin
     haberlo intentado (12/12/2026). */
  const ponerCancion = (id) => {
    const c = bib.find(x => x.id === id) || recientes.find(x => x.id === id);
    if (c && window.sonarFichaPublica) { window.sonarFichaPublica(c); return; }
    if (id && window.desdeInicio) window.desdeInicio(id);
  };
  const cf = bloque.querySelector('#v3-coverflow');
  const pintarVistaInicio = () => {
    if (!cf) return;
    const modo = (() => { try { return localStorage.getItem('soundds.vista') || 'carrusel'; } catch (e) { return 'carrusel'; } })();
    bloque.querySelectorAll('[data-v3-vista]').forEach(b =>
      b.classList.toggle('activo', b.dataset.v3Vista === modo));
    const items = bib.slice(0, 24);
    if (modo === 'carrusel' && window.coverflowMontar) {
      window.coverflowMontar(cf, items, (c) => ponerCancion(c.id));
    } else if (modo === 'iconos') {
      cf.className = 'rejilla';
      cf.innerHTML = items.map(c => `<button class="tarjeta" data-cancion="${esc(c.id || '')}">
        ${c.portada ? `<img src="${esc(c.portada)}" alt="" loading="lazy" onerror="this.remove()">` : ''}
        <span class="tarjeta-cuerpo"><span class="tarjeta-tit">${esc(c.titulo || '')}</span>
        <span class="tarjeta-sub">${esc(c.artista || '')}</span></span></button>`).join('');
      cf.querySelectorAll('[data-cancion]').forEach(b => b.onclick = () => ponerCancion(b.dataset.cancion));
    } else {
      cf.className = 'v3-lista';
      cf.innerHTML = items.map(c => `<button class="v3-cancion" data-cancion="${esc(c.id || '')}">
        <span class="v3-c-foto">${c.portada ? `<img src="${esc(c.portada)}" alt="" loading="lazy" onerror="this.remove()">` : ''}</span>
        <span class="v3-c-texto"><b>${esc(c.titulo || '')}</b><i>${esc(c.artista || '')}</i></span></button>`).join('');
      cf.querySelectorAll('[data-cancion]').forEach(b => b.onclick = () => ponerCancion(b.dataset.cancion));
    }
  };
  pintarVistaInicio();
  bloque.querySelectorAll('[data-v3-vista]').forEach(b => {
    b.onclick = () => {
      try { localStorage.setItem('soundds.vista', b.dataset.v3Vista); } catch (e) {}
      pintarVistaInicio();
    };
  });
  bloque.querySelectorAll('.v3-rect[data-cancion]').forEach(b => {
    b.onclick = () => ponerCancion(b.dataset.cancion);
  });
  /* La tarjeta GRANDE también reproduce (con el teclado, Enter/Espacio). */
  bloque.querySelectorAll('.v3-hero[data-cancion]').forEach(b => {
    b.onclick = () => ponerCancion(b.dataset.cancion);
    b.onkeydown = (ev) => {
      if (ev.key === 'Enter' || ev.key === ' ') {
        ev.preventDefault();
        ponerCancion(b.dataset.cancion);
      }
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
  /* Se repinta si cambia el idioma: si no, los textos se quedaban en el
     idioma anterior hasta salir y volver a entrar (Albert, 06/12/2026). */
  const idioma = (typeof idiomaActual === 'function') ? idiomaActual()
                                                     : ((document.documentElement.lang || 'es').slice(0, 2));
  if (pintado === idioma) return;
  pintado = idioma;
  let b = { canciones: [] }, e = {};
  try {
    b = await (await fetch('/api/biblioteca', { credentials: 'same-origin' })).json();
  } catch (err) { /* sin red: se ve la app como siempre */ }
  try {
    e = await (await fetch('/api/estadisticas', { credentials: 'same-origin' })).json();
  } catch (err) { /* sin datos: la portada sale sin foto */ }
  inicioV3Pintar({ biblioteca: b.canciones || [], recientes: e.recientes || [] });
}