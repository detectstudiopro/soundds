/* ============================================================
   SoundDS v3 — PÓDCASTS
   ============================================================
   Buscar pódcats (catálogo de Apple, gratis), suscribirse por dirección,
   ver los episodios de cada uno, escucharlos y seguir por donde ibas.

   El audio NO se guarda: el episodio se transmite desde el servidor del
   pódcast, igual que las canciones de YouTube. Lo único que se guarda en
   la base es la lista (unos KB), igual que las referencias de las canciones.
   ============================================================ */

import { t as _t } from './i18n.js?v=__VERSION__';

const T = (k, d) => { try { const v = _t(k); return (v && v !== k) ? v : d; } catch (e) { return d; } };

let pintado = null;

function esc(s) {
  const A = String.fromCharCode(38);
  return String(s == null ? '' : s)
    .replace(new RegExp(A, 'g'), A + 'amp;')
    .replace(/</g, A + 'lt;')
    .replace(/>/g, A + 'gt;')
    .replace(/"/g, A + 'quot;');
}

function api(ruta, cuerpo) {
  return fetch(ruta, {
    method: 'POST', credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(cuerpo || {})
  }).then((r) => r.json());
}

/* minutos y segundos, en corto */
function dur(seg) {
  const s = Number(seg) || 0;
  if (!s) return '';
  const m = Math.round(s / 60);
  if (m < 60) return m + ' ' + T('pod.min', 'min');
  return Math.floor(m / 60) + ' h ' + (m % 60) + ' ' + T('pod.min', 'min');
}

/* ---------------------------------------------- los resultados */
function pintarResultados(lista) {
  const caja = document.querySelector('#pod-resultados');
  if (!caja) return;
  if (!lista.length) {
    caja.innerHTML = `<div class="vacio">${esc(T('pod.sinResultados', 'No he encontrado pódcasts con ese nombre'))}</div>`;
    return;
  }
  caja.innerHTML = lista.map((r) => `
    <div class="fila">
      ${r.portada ? `<img src="${esc(r.portada)}" alt="" loading="lazy" onerror="this.remove()">` : ''}
      <div class="fila-info">
        <div class="fila-tit">${esc(r.titulo)}</div>
        <div class="fila-sub">${esc(r.autor || '')}${(r.generos || []).length ? ' · ' + esc(r.generos[0]) : ''}</div>
      </div>
      <button class="mini" data-anadir="${esc(r.feed)}" data-titulo="${esc(r.titulo)}"
              data-autor="${esc(r.autor || '')}" data-portada="${esc(r.portada || '')}">＋</button>
    </div>`).join('');
  caja.querySelectorAll('[data-anadir]').forEach((b) => {
    b.onclick = async () => {
      b.disabled = true;
      try {
        const r = await api('/api/podcasts', {
          feed: b.dataset.anadir,
          ficha: { titulo: b.dataset.titulo, autor: b.dataset.autor, portada: b.dataset.portada }
        });
        if (r.ok) {
          const av = document.querySelector('#pod-aviso');
          if (av) {
            av.hidden = false;
            av.textContent = r.yaEstaba
              ? T('pod.yaEstaba', 'Ya lo tenías')
              : T('pod.anadido', 'Añadido') + ' · ' + (r.episodios || 0) + ' ' + T('pod.episodios', 'episodios');
          }
          pintarMios();
        } else if (window.avisoSoundDS) {
          window.avisoSoundDS(r.error || T('err.red', 'Sin red'), true);
        }
      } catch (e) {
        if (window.avisoSoundDS) window.avisoSoundDS(T('err.red', 'Sin red'), true);
      }
      b.disabled = false;
    };
  });
}

/* --------------------------------------------- mis pódcasts */
function pintarMios() {
  const caja = document.querySelector('#pod-mios');
  if (!caja) return;
  fetch('/api/podcasts', { credentials: 'same-origin' }).then((r) => r.json()).then((r) => {
    const mios = (r && r.podcasts) || [];
    /* La fila de «Pódcasts» está SIEMPRE visible: antes se ocultaba hasta
       tener alguno y no se podía añadir el primero (Albert, 07/12/2026: «¿dónde
       está la opción de pódcasts? no lo encuentro»). */
    document.querySelectorAll('.mas-fila[data-ir="podcasts"]').forEach((b) => {
      b.hidden = false;
    });
    if (!mios.length) {
      caja.innerHTML = `<div class="vacio">${esc(T('pod.ninguno', 'Todavía no tienes ningún pódcast'))}</div>`;
      return;
    }
    caja.innerHTML = mios.map((p) => `
      <button class="v3-pod" data-pod="${esc(p.id)}">
        <span class="v3-p-foto">
          ${p.portada ? `<img src="${esc(p.portada)}" alt="" loading="lazy" onerror="this.remove()">` : ''}
        </span>
        <b>${esc(p.titulo)}</b>
        <i>${esc(p.autor || '')}</i>
        <em>${p.nuevos ? p.nuevos + ' ' + esc(p.nuevos === 1
          ? T('pod.nuevo1', 'nuevo')
          : T('pod.nuevos', 'nuevos')) : ''}</em>
      </button>`).join('');
    caja.querySelectorAll('[data-pod]').forEach((b) => {
      b.onclick = () => abrirPodcast(b.dataset.pod);
    });
  }).catch(() => {});
}

/* -------------------------------- un pódcast: sus episodios */
let podAbierto = null;

function abrirPodcast(id) {
  podAbierto = id;
  const caja = document.querySelector('#pod-mios');
  const av = document.querySelector('#pod-aviso');
  api('/api/podcasts/episodios', { podcast: id }).then((r) => {
    if (!r.ok) {
      if (window.avisoSoundDS) window.avisoSoundDS(r.error, true);
      return;
    }
    const p = r.podcast;
    const epis = (r.episodios || []);
    const filaEpisodios = epis.map((e) => {
      const clave = 'pod_' + String(e.guid || '').slice(0, 60);
      return `<div class="v3-epi ${e.escuchado ? 'oido' : ''}">
        <button class="v3-epi-play" data-audio="${esc(e.audio)}" data-titulo="${esc(e.titulo)}"
                data-pod="${esc(e.podcast_id)}" data-guid="${esc(e.guid)}"
                data-duracion="${esc(e.duracion || 0)}" data-portada="${esc(e.portada || p.portada || '')}"
                data-pos="${esc(e.posicion || 0)}" data-autor="${esc(p.autor || '')}"
                data-album="${esc(p.titulo)}" data-clave="${esc(clave)}">
          <span class="v3-e-tit">${esc(e.titulo)}</span>
          <span class="v3-e-meta">${dur(e.duracion)}${e.posicion ? ' · ' + esc(T('pod.seguir', 'sigues por')) + ' ' + dur(e.posicion) : ''}</span>
        </button>
        <div class="v3-epi-lado">
          <button class="v3-epi-salto" data-saltar="-30"
                  title="${esc(T('pod.atras30', 'Atrás 30 segundos'))}">⟲30</button>
          <button class="v3-epi-salto" data-saltar="30"
                  title="${esc(T('pod.adelante30', 'Adelante 30 segundos'))}">30⟫</button>
          <button class="v3-epi-bajar" data-bajar="${esc(clave)}"
                  title="${esc(T('pod.bajar', 'Descargar para sin conexión'))}">⬇</button>
          <button class="v3-epi-ok" data-oido="${esc(e.guid)}" data-pod="${esc(e.podcast_id)}"
                  title="${esc(T('pod.marcar', 'Marcar como escuchado'))}">${e.escuchado ? '✓' : ''}</button>
        </div>
      </div>`;
    }).join('');
    caja.innerHTML = `
      <button class="v3-volver" id="pod-volver">‹ ${esc(T('v3.volver', 'Volver'))}</button>
      <div class="v3-pod-cab">
        ${p.portada ? `<img src="${esc(p.portada)}" alt="" onerror="this.remove()">` : ''}
        <div><b>${esc(p.titulo)}</b><i>${esc(p.autor || '')}</i></div>
        <button class="mini peligro" id="pod-quitar">${esc(T('pod.quitar', 'Quitar'))}</button>
      </div>
      <div class="v3-epis">${filaEpisodios || `<div class="vacio">${esc(T('pod.sinEpisodios', 'Este pódcast no tiene episodios con audio'))}</div>`}</div>`;
    caja.querySelector('#pod-volver').onclick = pintarMios;
    caja.querySelector('#pod-quitar').onclick = async () => {
      const r = await api('/api/podcasts/quitar', { podcast: id });
      if (r.ok) { podAbierto = null; pintarMios(); }
    };
    caja.querySelectorAll('.v3-epi-play').forEach((b) => {
      b.onclick = () => {
        const lista = [...caja.querySelectorAll('.v3-epi-play')]
          .map(x => x.dataset);
        ponerEpisodio(b.dataset, lista);
        api('/api/podcasts/estado',
            { podcast: b.dataset.pod, guid: b.dataset.guid }).catch(() => {});
      };
    });
    /* los 30 segundos de toda la vida, en los episodios */
    caja.querySelectorAll('.v3-epi-salto').forEach((b) => {
      b.onclick = () => {
        if (window.podSaltar) window.podSaltar(Number(b.dataset.saltar) || 0);
      };
    });
    /* descargar el episodio para oírlo sin conexión (y marcarlo) */
    caja.querySelectorAll('.v3-epi-bajar').forEach((b) => {
      b.onclick = async () => {
        const clave = b.dataset.bajar;
        const ya = await window.podUrlOffline(clave).catch(() => null);
        if (ya) {
          b.textContent = '✓';
          b.classList.add('hecho');
          return;
        }
        b.disabled = true;
        b.textContent = '…';
        try {
          await window.descargarEpisodio({
            id: clave, titulo: b.closest('.v3-epi').querySelector('.v3-e-tit').textContent,
            artista: p.autor || '', album: p.titulo,
            duracion: Number(b.closest('.v3-epi').querySelector('.v3-epi-play').dataset.duracion) || 0,
            portada: (p.portada || ''), fuente: 'podcast',
            referencia: b.closest('.v3-epi').querySelector('.v3-epi-play').dataset.audio,
            audio: b.closest('.v3-epi').querySelector('.v3-epi-play').dataset.audio
          }, b);
          b.textContent = '✓';
          b.classList.add('hecho');
        } catch (e) {
          b.textContent = '⬇';
        }
        b.disabled = false;
      };
    });
    caja.querySelectorAll('.v3-epi-ok').forEach((b) => {
      b.onclick = () => {
        api('/api/podcasts/estado',
            { podcast: b.dataset.pod, guid: b.dataset.oido,
              escuchado: !b.textContent.trim() }).then(() => {
          b.textContent = b.textContent.trim() ? '' : '✓';
        });
      };
    });
    if (av) { av.hidden = true; }
  }).catch(() => {});
}

/* ------------------------------------- reproducir un episodio */
async function ponerEpisodio(d, lista) {
  /* COLA AUTOMÁTICA: la lista visible se pone entera como cola (en su
     orden, empezando por el episodio tocado); al acabar uno, suena el
     siguiente — y si está descargado, desde el aparato. */
  const aFicha = (x) => ({
    id: x.clave || ('pod_' + String(x.guid || '').slice(0, 40)),
    titulo: x.titulo, artista: x.autor || '', album: x.album || '',
    duracion: Number(x.duracion) || 0, portada: x.portada || '',
    fuente: 'podcast', referencia: x.audio, audio: x.audio,
    origen: 'podcast', posicion: Number(x.pos) || 0,
    podcast: x.pod, guid: x.guid
  });
  if (Array.isArray(lista) && lista.length && window.ponerColaPodcasts) {
    const idx = lista.findIndex(x => x.guid === d.guid);
    window.ponerColaPodcasts(lista.map(aFicha), idx >= 0 ? idx : 0);
  }
  /* Si el episodio ya está descargado, suena del dispositivo (sin red). */
  try {
    const local = d.clave ? await window.podUrlOffline(d.clave) : null;
    if (local && window.podSonarLocal) {
      const fichaLocal = {
        id: d.clave, titulo: d.titulo, artista: d.autor || '', album: d.album || '',
        duracion: Number(d.duracion) || 0, portada: d.portada || '',
        fuente: 'podcast', referencia: d.audio, audio: d.audio,
        origen: 'podcast', posicion: Number(d.pos) || 0,
        podcast: d.pod, guid: d.guid
      };
      window.podSonarLocal(fichaLocal, local, Number(d.pos) || 0);
      return;
    }
  } catch (e) { /* si falla, se sigue por la red como siempre */ }
  const ficha = {
    id: d.clave || ('pod_' + String(d.guid || '').slice(0, 40)),
    titulo: d.titulo, artista: d.autor || '', album: d.album || '',
    duracion: Number(d.duracion) || 0, portada: d.portada || '',
    fuente: 'podcast', referencia: d.audio, audio: d.audio,
    origen: 'podcast', posicion: Number(d.pos) || 0,
    podcast: d.pod, guid: d.guid
  };
  const desde = Number(d.pos) || 0;
  if (window.sonarFichaPublica) {
    window.sonarFichaPublica(ficha, { desde: desde });
  } else if (window.sonarFicha) {
    window.sonarFicha(ficha, { desde: desde });
  }
  /* La posición se va guardando mientras suena (ver «vigiaDelPodcast»). */
  if (window.vigiaPodcastIniciar) window.vigiaPodcastIniciar(ficha);
}

export async function podcastsV3() {
  const idioma = (typeof idiomaActual === 'function') ? idiomaActual()
                                                     : ((document.documentElement.lang || 'es').slice(0, 2));
  if (pintado === idioma) { pintarMios(); return; }
  pintado = idioma;

  const buscarBtn = document.querySelector('#pod-buscar-btn');
  if (buscarBtn) buscarBtn.onclick = async () => {
    const campo = document.querySelector('#pod-buscar');
    const texto = (campo && campo.value || '').trim();
    if (texto.length < 2) return;
    const av = document.querySelector('#pod-aviso');
    if (av) { av.hidden = false; av.textContent = T('buscar.buscando', 'Buscando…'); }
    try {
      const r = await api('/api/podcasts/buscar', { texto: texto });
      if (av) av.hidden = true;
      pintarResultados((r && r.resultados) || []);
    } catch (e) {
      if (av) { av.hidden = false; av.textContent = T('err.red', 'Sin red'); }
    }
  };
  const feedBtn = document.querySelector('#pod-feed-btn');
  if (feedBtn) feedBtn.onclick = async () => {
    const campo = document.querySelector('#pod-feed');
    const feed = (campo && campo.value || '').trim();
    if (feed.length < 8) return;
    const av = document.querySelector('#pod-aviso');
    if (av) { av.hidden = false; av.textContent = T('buscar.buscando', 'Buscando…'); }
    try {
      const r = await api('/api/podcasts', { feed: feed });
      if (r.ok) {
        if (av) {
          av.hidden = false;
          av.textContent = (r.yaEstaba ? T('pod.yaEstaba', 'Ya lo tenías')
            : T('pod.anadido', 'Añadido') + ' · ' + (r.episodios || 0) + ' ' + T('pod.episodios', 'episodios'));
        }
        if (campo) campo.value = '';
        pintarMios();
      } else if (av) { av.hidden = false; av.textContent = r.error || T('err.red', 'Sin red'); }
    } catch (e) {
      if (av) { av.hidden = false; av.textContent = T('err.red', 'Sin red'); }
    }
  };
  const campoB = document.querySelector('#pod-buscar');
  if (campoB) campoB.onkeydown = (ev) => { if (ev.key === 'Enter') { ev.preventDefault(); if (buscarBtn) buscarBtn.click(); } };

  pintarMios();
}