/* ============================================================
   SoundDS v3 — LA PANTALLA DE BUSCAR
   ============================================================
   La pestaña «Buscar» con el sistema visual nuevo: un buscador protagonista
   (el de siempre, solo que más grande) y debajo **Vibraciones**, cuadrados
   de color por género y por ambiente, más tus artistas en círculo.

   De dónde sale cada cosa (nada inventado):
   - los **géneros** son los de TUS canciones (campo género de la biblioteca);
     al tocar uno se ve la lista de verdad y se puede poner.
   - los **ambientes** son los 6 de siempre de Experience, con su foto real;
     al tocar uno se activa esa actividad (igual que en su pantalla).
   - la **gente** son los artistas de tu biblioteca; al tocar uno se busca.

   Misma filosofía que la portada: no toca la lógica, solo pinta un bloque
   delante y usa los ids de siempre.
   ============================================================ */

import { t as _t } from './i18n.js?v=__VERSION__';

const COL = {
  rosa: '#ff2e88', violeta: '#8f5cff', lima: '#a8d92f',
  cian: '#12b8ab', naranja: '#f2691e', azul: '#2b6fd6', noche: '#1b1533',
};

const T = (k, d) => { try { const v = _t(k); return (v && v !== k) ? v : d; } catch (e) { return d; } };

/* el micro y el eslabón, para los dos botones de siempre */
const MICRO = `<svg width="22" height="22" viewBox="0 0 24 24" fill="none"
  stroke="currentColor" stroke-width="2.2" stroke-linecap="round">
  <rect x="9" y="2.5" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0"/>
  <path d="M12 17.5V21"/></svg>`;
const ESLABON = `<svg width="22" height="22" viewBox="0 0 24 24" fill="none"
  stroke="currentColor" stroke-width="2.2" stroke-linecap="round">
  <path d="M10 13.5a4 4 0 0 0 5.7 0l2.3-2.3a4 4 0 0 0-5.7-5.7l-1.3 1.3"/>
  <path d="M14 10.5a4 4 0 0 0-5.7 0L6 12.8a4 4 0 0 0 5.7 5.7l1.3-1.3"/></svg>`;

/* Los ambientes reales de Experience (los mismos ids y las mismas fotos). */
const AMBIENTES = [
  { id: 'estudio',       clave: 'experience.act.estudio',       color: COL.azul,    foto: 'img/experience/estudio.jpg' },
  { id: 'deporte',       clave: 'experience.act.deporte',       color: COL.naranja, foto: 'img/experience/deporte.jpg' },
  { id: 'viaje',         clave: 'experience.act.viaje',         color: COL.cian,    foto: 'img/experience/viaje.jpg' },
  { id: 'relax',         clave: 'experience.act.relax',         color: COL.lima,    foto: 'img/experience/relax.jpg' },
  { id: 'fiesta',        clave: 'experience.act.fiesta',        color: COL.rosa,    foto: 'img/experience/fiesta.jpg' },
  { id: 'concentracion', clave: 'experience.act.concentracion', color: COL.violeta, foto: 'img/experience/concentracion.jpg' },
];

const PALETA = [COL.rosa, COL.violeta, COL.cian, COL.naranja, COL.azul, COL.lima];

/* OJO: esta pantalla se repinta CADA VEZ que se entra (sin recordar el
   idioma). Antes se pintaba una sola vez y, como al arrancar la app todavía
   no hay sesión, tus géneros no aparecían nunca hasta recargar (Albert,
   06/12/2026). */

function esc(s) {
  const A = String.fromCharCode(38);
  return String(s == null ? '' : s)
    .replace(new RegExp(A, 'g'), A + 'amp;')
    .replace(/</g, A + 'lt;')
    .replace(/>/g, A + 'gt;')
    .replace(/"/g, A + 'quot;');
}

/* La lista de canciones de un género, en grande y jugable. */
function listaGenero(gen, canciones) {
  const bloque = document.querySelector('#buscar-v3');
  const anterior = document.querySelector('#buscar-v3-rejilla');
  if (anterior) anterior.hidden = true;
  let lista = document.querySelector('#buscar-v3-lista');
  if (!lista) {
    lista = document.createElement('div');
    lista.id = 'buscar-v3-lista';
    bloque.appendChild(lista);
  }
  const modoGen = () => { try { return localStorage.getItem('soundds.vista') || 'lista'; } catch (e) { return 'lista'; } };
  const pintarGen = () => {
    const modo = modoGen();
    lista.innerHTML = `
    <button class="v3-volver" id="buscar-v3-volver">‹ ${esc(T('v3.volver', 'Volver'))}</button>
    <h3 class="v3-sep">${esc(gen)}</h3>
    <div class="vistas-toggle cf-selector">${['iconos','lista','carrusel'].map(m =>
      `<button class="toggle${modo === m ? ' activo' : ''}" data-gen-vista="${m}">${esc(T('bib.' + m, m))}</button>`).join('')}</div>
    <div id="gen-cuerpo"></div>`;
    const cuerpo = lista.querySelector('#gen-cuerpo');
    if (modo === 'carrusel' && window.coverflowMontar) {
      window.coverflowMontar(cuerpo, canciones,
        (c) => { if (window.desdeInicio) window.desdeInicio(c.id); });
    } else if (modo === 'iconos') {
      cuerpo.className = 'rejilla';
      cuerpo.innerHTML = canciones.map((c) => `
        <button class="tarjeta" data-id="${esc(c.id || '')}">
          ${c.portada ? `<img src="${esc(c.portada)}" alt="" loading="lazy" onerror="this.remove()">` : ''}
          <span class="tarjeta-cuerpo"><span class="tarjeta-tit">${esc(c.titulo || '')}</span>
          <span class="tarjeta-sub">${esc(c.artista || '')}</span></span></button>`).join('');
    } else {
      cuerpo.className = 'v3-lista';
      cuerpo.innerHTML = canciones.map((c) => `
        <button class="v3-cancion" data-id="${esc(c.id || '')}">
          <span class="v3-c-foto">${c.portada ? `<img src="${esc(c.portada)}" alt="" loading="lazy" onerror="this.remove()">` : ''}</span>
          <span class="v3-c-texto"><b>${esc(c.titulo || '')}</b><i>${esc(c.artista || '')}</i></span>
        </button>`).join('');
    }
    lista.querySelectorAll('[data-gen-vista]').forEach(b => b.onclick = () => {
      try { localStorage.setItem('soundds.vista', b.dataset.genVista); } catch (e) {}
      pintarGen();
    });
    lista.querySelector('#buscar-v3-volver').onclick = () => {
      lista.hidden = true;
      if (anterior) anterior.hidden = false;
    };
    lista.querySelectorAll('[data-id]').forEach((b) => {
      b.onclick = () => { if (window.desdeInicio) window.desdeInicio(b.dataset.id); };
    });
  };
  pintarGen();
  lista.hidden = false;
  lista.querySelector('#buscar-v3-volver').onclick = () => {
    lista.hidden = true;
    if (anterior) anterior.hidden = false;
  };
  lista.querySelectorAll('.v3-cancion[data-id]').forEach((b) => {
    b.onclick = () => { if (window.desdeInicio) window.desdeInicio(b.dataset.id); };
  });
  if (bloque.scrollIntoView) bloque.scrollIntoView({ block: 'start', behavior: 'smooth' });
}

export function buscarV3Pintar(datos) {
  const caja = document.querySelector('[data-vista="buscar"]');
  if (!caja) return;
  const bib = (datos && datos.canciones) || [];

  /* los géneros de verdad, con cuántas canciones tiene cada uno */
  const porGen = {};
  bib.forEach((c) => {
    const g = (c.genero || '').trim();
    if (!g) return;
    porGen[g] = porGen[g] || { canciones: [] };
    porGen[g].canciones.push(c);
  });
  const gens = Object.keys(porGen).sort((a, b) => porGen[b].canciones.length - porGen[a].canciones.length);

  /* los artistas de verdad */
  const artistas = [];
  const vistos = {};
  bib.forEach((c) => {
    const a = (c.artista || '').trim();
    if (!a || vistos[a] || artistas.length >= 10) return;
    vistos[a] = 1;
    if (c.portada) artistas.push({ nombre: a, portada: c.portada });
  });

  let html = '';

  /* 0) CHIPS DE GÉNERO (de Prisma, 10/12/2026): los géneros de tu biblio,
     arriba del todo y a un toque. Tocar uno arma la lista y suena. */
  if (gens.length) {
    html += `<div class="v3-chips" id="v3-chips-generos">`
         + gens.slice(0, 12).map((g) => `
      <button class="v3-chip" data-genero="${esc(g)}">${esc(g)}
        <span>${porGen[g].canciones.length}</span></button>`).join('')
         + `</div>`;
  }

  html += `<h3 class="v3-sep">${esc(T('v3.vibraciones', 'Vibraciones'))}</h3>`;

  /* 0) Las dos herramientas de siempre, pero a la vista: sin esto había que
     bajarse hasta el final de la pantalla para usarlas (Albert, 06/12/2026:
     «¿está el shazam nuestro?» y «¿lo de los enlaces de las listas?»). */
  html += `<div class="v3-herr">
      <button class="v3-vib v3-vib-herr" data-herr="shazam"
              style="background:linear-gradient(135deg,#2b6fd6,#12b8ab)">
        ${MICRO}
        <span class="v3-v-nombre">${esc(T('recon.titulo', '¿Qué suena?'))}</span>
        <span class="v3-v-sub">${esc(T('v3.herr.shazam', 'Escucha y te digo la canción'))}</span>
      </button>
      <button class="v3-vib v3-vib-herr" data-herr="enlace"
              style="background:linear-gradient(135deg,#8f5cff,#ff2e88)">
        ${ESLABON}
        <span class="v3-v-nombre">${esc(T('enlace.titulo', 'Pegar un enlace'))}</span>
        <span class="v3-v-sub">${esc(T('v3.herr.enlace', 'De Spotify, YouTube, Deezer…'))}</span>
      </button>
    </div>`;

  /* 1) Tus géneros: color de verdad, con el número de canciones al lado */
  html += `<div class="v3-rejilla-vib">` + gens.slice(0, 6).map((g, i) => {
    const n = porGen[g].canciones.length;
    return `<button class="v3-vib" data-genero="${esc(g)}"
              style="background:linear-gradient(135deg,${PALETA[i % PALETA.length]},${PALETA[i % PALETA.length]}aa)">
        <span class="v3-v-nombre">${esc(g)}</span>
        <span class="v3-v-sub">${n} ${esc(n === 1
          ? T('v3.vib.cancion1', 'canción')
          : T('v3.vib.canciones', 'canciones'))}</span>
      </button>`;
  }).join('');

  /* 2) Los ambientes de siempre, con SU foto: no se inventa nada */
  html += AMBIENTES.map((a) => `
    <button class="v3-vib v3-vib-foto" data-ambiente="${a.id}"
            style="background:linear-gradient(160deg,${a.color},#0d0a18)">
      <img src="${a.foto}" alt="" loading="lazy" onerror="this.remove()">
      <span class="v3-v-nombre">${esc(T(a.clave, a.id))}</span>
    </button>`).join('');

  html += `</div>`;

  if (!gens.length) {
    html += `<p class="ayuda">${esc(T('v3.vib.sinGeneros',
      'Todavía ninguna canción tuya tiene género puesto: aquí aparecerán tus vibraciones en cuanto las etiquetes.'))}</p>`;
  }

  /* 3) Tu gente en círculo */
  if (artistas.length) {
    html += `<h3 class="v3-sep">${esc(T('v3.gente', 'Gente'))}</h3><div class="v3-artistas">`
         + artistas.map((a) => `
          <button class="v3-artista" data-artista="${esc(a.nombre)}">
            <span class="v3-a-foto">
              <img src="${esc(a.portada)}" alt="" loading="lazy" onerror="this.closest('.v3-artista').remove()">
            </span>
            <b>${esc(a.nombre)}</b>
          </button>`).join('') + `</div>`;
  }

  let bloque = document.querySelector('#buscar-v3');
  if (!bloque) {
    bloque = document.createElement('div');
    bloque.id = 'buscar-v3';
    /* 5.0.17: el cercador, una vegada i a dalt; les seccions, a sota. */
    const buscador = caja.querySelector('.buscador');
    if (buscador && buscador.nextSibling) caja.insertBefore(bloque, buscador.nextSibling);
    else caja.insertBefore(bloque, caja.firstChild);
  }
  bloque.innerHTML = `<div id="buscar-v3-rejilla">${html}</div>`;

  /* toque: cada cosa hace lo suyo */
  bloque.querySelectorAll('.v3-vib[data-genero], .v3-chip[data-genero]').forEach((b) => {
    b.onclick = () => listaGenero(b.dataset.genero, porGen[b.dataset.genero].canciones);
  });
  bloque.querySelectorAll('.v3-vib[data-ambiente]').forEach((b) => {
    b.onclick = async () => {
      const id = b.dataset.ambiente;
      try {
        const r = await fetch('/api/experience/actividad', {
          method: 'POST', credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ actividad: id })
        });
        const j = await r.json().catch(() => ({}));
        if (!j.ok && window.avisoSoundDS) window.avisoSoundDS(j.error || T('err.red', 'Sin red'), true);
      } catch (e) {
        if (window.avisoSoundDS) window.avisoSoundDS(T('err.red', 'Sin red'), true);
      }
      /* Se va a la pantalla del ambiente para verlo funcionando. */
      const nav = document.querySelector('nav button[data-ir="experience"]');
      if (nav) nav.click(); else if (window.irA) window.irA('experience');
    };
  });
  /* «¿Qué suena?» y «Pegar un enlace»: son los paneles de siempre; aquí solo
     se les da un botón grande y se baja hasta ellos para que se vea funcionar.
     Nada de lógica duplicada. */
  bloque.querySelectorAll('.v3-vib[data-herr]').forEach((b) => {
    b.onclick = () => {
      if (b.dataset.herr === 'shazam') {
        const boton = document.getElementById('recon-escuchar');
        const panel = boton && boton.closest('.panel');
        if (panel) panel.scrollIntoView({ block: 'center', behavior: 'smooth' });
        if (boton) boton.click();
        return;
      }
      const campo = document.getElementById('enlace-url');
      if (campo) {
        const panel = campo.closest('.panel');
        if (panel) panel.scrollIntoView({ block: 'center', behavior: 'smooth' });
        campo.focus();
      }
    };
  });

  /* Los círculos de artista NO llevan onclick: el oyente global de CAPTURA
     de app.js ya abre la ficha del artista al tocar cualquier cosa con
     [data-artista] (y para el de la tarjeta), así que aquí sobra. */
}

export async function buscarV3() {
  let b = { canciones: [] };
  try {
    b = await (await fetch('/api/biblioteca', { credentials: 'same-origin' })).json();
  } catch (err) { /* sin red: se ven solo los ambientes */ }
  buscarV3Pintar({ canciones: (b && b.canciones) || [] });
}