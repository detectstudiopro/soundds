/* ============================================================
   SoundDS v3 — ESTADÍSTICAS (Resumen musical)
   ============================================================
   La pantalla de números con ganas de entrar: una portada con TU media de
   escucha bien grande, tus tres primeras canciones como podio y el botón del
   «año musical» a un toque.

   Los datos salen de /api/musica/memoria, la misma que usa el resto de la
   pantalla: aquí no se calcula nada nuevo ni se inventa nada.
   ============================================================ */

import { t as _t } from './i18n.js?v=__VERSION__';

const T = (k, d) => { try { const v = _t(k); return (v && v !== k) ? v : d; } catch (e) { return d; } };

/* Se repinta CADA VEZ que se entra: así los números son los de ahora y no
   los de cuando se abrió la app (con el arranque sin sesión salían a cero). */

function esc(s) {
  const A = String.fromCharCode(38);
  return String(s == null ? '' : s)
    .replace(new RegExp(A, 'g'), A + 'amp;')
    .replace(/</g, A + 'lt;')
    .replace(/>/g, A + 'gt;')
    .replace(/"/g, A + 'quot;');
}

const num = (n) => new Intl.NumberFormat(document.documentElement.lang || 'es').format(Number(n) || 0);

export function resumenV3Pintar(mem) {
  const vista = document.querySelector('[data-vista="resumen-musical"]');
  if (!vista) return;
  const res = (mem && mem.resumen) || {};
  const canciones = ((mem && mem.canciones) || []).slice(0, 3);
  const afin = ((mem && mem.afinidades) || {}).artista || [];
  /* Los minutos se enseñan redondos: 772,5 min se lee peor que 773. */
  const minutos = Math.round(Number(res.total_minutos) || 0);

  let bloque = document.querySelector('#resumen-v3');
  if (!bloque) {
    bloque = document.createElement('div');
    bloque.id = 'resumen-v3';
    vista.insertBefore(bloque, vista.children[1] || null);
  }
  bloque.innerHTML = `
    <div class="v3-stats-hero">
      <div class="v3-st-luz"></div>
      <p class="v3-st-etq">${esc(T('v3.stats.etq', 'Tu música, en números'))}</p>
      <div class="v3-st-numero">${num(minutos)}<small>min</small></div>
      <p class="v3-st-sub">${esc(T('resumen.minutosTotales', 'Minutos totales'))}</p>
      <div class="v3-st-chips">
        <span class="v3-st-chip"><b>${num(res.canciones_distintas || 0)}</b>${esc(T('resumen.cancionesDistintas', 'Canciones distintas'))}</span>
        <span class="v3-st-chip"><b>${num(res.descubrimientos || 0)}</b>${esc(T('resumen.descubrimientos', 'Descubrimientos'))}</span>
        ${afin.length ? `<span class="v3-st-chip"><b>${esc(afin[0].artista || afin[0].nombre || '')}</b>${esc(T('v3.stats.topArtista', 'Tu artista'))}</span>` : ''}
      </div>
    </div>`;

  /* el podio de verdad, con las carátulas */
  if (canciones.length) {
    bloque.innerHTML += `
      <h3 class="v3-sep">${esc(T('v3.stats.podio', 'Tu podio'))}</h3>
      <div class="v3-podio">
        ${canciones.map((c, i) => `
          <button class="v3-podio-fila" data-cancion="${esc(c.id || '')}">
            <span class="v3-p-pos">${i + 1}</span>
            ${c.portada ? `<img src="${esc(c.portada)}" alt="" loading="lazy" onerror="this.remove()">` : ''}
            <b>${esc(c.titulo || '')}</b>
            <i>${esc(c.artista || '')}</i>
          </button>`).join('')}
      </div>`;
  }

  /* el año musical, a un toque */
  bloque.innerHTML += `
    <button class="v3-wrapped-btn" id="resumen-v3-wrapped">✨ ${esc(T('wrapped.boton', 'Tu año musical'))}</button>`;

  /* Sin datos NO se inventa nada: se dice y se ofrece el reinicio (Albert,
     06/12/2026). El botón es el de siempre de la pantalla, el que ya borra
     la memoria musical de verdad. */
  if (!minutos && !canciones.length) {
    bloque.innerHTML += `
      <p class="ayuda v3-sin-datos">${esc(T('v3.stats.sinDatos',
        'Todavía no hay datos suficientes para contar tu música. Si ves números que no tienen sentido, puedes empezar de cero la memoria musical.'))}</p>
      <button class="v3-wrapped-btn v3-vaciar-btn" id="resumen-v3-reiniciar">
        ${esc(T('resumen.reiniciar', 'Reiniciar mi memoria musical'))}</button>`;
    const re = bloque.querySelector('#resumen-v3-reiniciar');
    if (re) re.onclick = () => {
      const original = document.getElementById('resumen-reiniciar');
      if (original) original.click();
      else if (window.irA) { window.irA('resumen-musical'); }
    };
  }

  /* las canciones del podio se pueden poner (las que estén en la biblioteca) */
  bloque.querySelectorAll('.v3-podio-fila[data-cancion]').forEach((b) => {
    b.onclick = () => {
      if (b.dataset.cancion && window.desdeInicio) window.desdeInicio(b.dataset.cancion);
    };
  });

  const btn = bloque.querySelector('#resumen-v3-wrapped');
  if (btn) btn.onclick = async () => {
    btn.disabled = true;
    try {
      const r = await (await fetch('/api/musica/resumen-anual', {
        method: 'POST', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' }, body: '{}'
      })).json();
      if (window.wrappedAbrir) window.wrappedAbrir(r && r.ok ? r : {});
    } catch (e) {
      if (window.avisoSoundDS) window.avisoSoundDS(T('err.red', 'Sin red'), true);
    } finally { btn.disabled = false; }
  };
}

export async function resumenV3() {
  let r = {};
  try {
    r = await (await fetch('/api/musica/memoria', {
      method: 'POST', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' }, body: '{}'
    })).json();
  } catch (e) { /* sin red: se ven las gráficas de siempre */ }
  resumenV3Pintar((r && r.memoria) || {});
}