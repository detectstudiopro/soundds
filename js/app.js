/* SoundDS — aplicación musical familiar.
 *
 * El reproductor NO se reescribe: se usa la máquina de estados validada del
 * laboratorio (lab/SoundDSPlayer.js). Este fichero solo la conecta con la
 * interfaz, el acceso de usuarios y el panel de administración.
 */

import { SoundDSPlayer, SoundDSState } from '../lab/SoundDSPlayer.js';
import { t, idioma, cambiarIdioma, aplicarTextos } from './i18n.js';
import * as offline from './offline.js';

const API = '';
const audio = document.getElementById('audio');

/* ================= SESIÓN ================= */
let usuario = null;          // {usuario, rol, pref}
let biblioteca = [];
let favoritos = new Set();
let modoVista = localStorage.getItem('soundds.vista') || 'iconos';

const estado = { cola: [], indice: -1, aleatorio: false, repeticion: 'no' };
const $ = (id) => document.getElementById(id);

/* Portada: si una canción no trae, se muestra el dibujo del ecualizador en
 * lugar de un hueco roto. El atributo onerror cubre el caso de que la imagen
 * exista en la base pero no llegue a descargar. */
const SIN_CARATULA = 'img/sin-caratula.svg';
const FALLA_CARATULA = `onerror="this.onerror=null;this.src='${SIN_CARATULA}'"`;
function portada(c) {
  const p = c && c.portada;
  if (!p) return SIN_CARATULA;
  // Las carátulas de las fuentes ya vienen como dirección completa.
  if (/^https?:\/\//.test(p)) return p;
  // Lo subido por la familia vive en datos/musica y se sirve por /musica/;
  // las carátulas de los temas de prueba están en img/.
  return p.startsWith('musica/') ? '/musica/' + p.slice(7) : 'img/' + p;
}

/* Dirección del audio: igual que la carátula, /musica/ para lo subido y
 * audio/ para los temas de prueba que vienen con la app. */
function urlAudio(c) {
  const a = (c && c.archivo) || '';
  return a.startsWith('musica/') ? '/musica/' + a.slice(7) : 'audio/' + a;
}

/* ================= AVISOS ================= */
let _avisoT = null;
function aviso(texto, mal = false) {
  const a = $('aviso');
  a.textContent = texto;
  a.hidden = false;
  a.style.borderColor = mal ? 'var(--peligro)' : 'var(--borde)';
  clearTimeout(_avisoT);
  _avisoT = setTimeout(() => { a.hidden = true; }, 3200);
}

async function api(ruta, datos) {
  const opciones = { method: datos === undefined ? 'GET' : 'POST',
                     headers: { 'Content-Type': 'application/json' } };
  if (datos !== undefined) opciones.body = JSON.stringify(datos);
  const r = await fetch(API + ruta, opciones);
  if (r.status === 401) { mostrarAcceso(); throw new Error(t('err.sesion')); }
  return r.json();
}

/* ================= ACCESO ================= */
function mostrarAcceso() {
  usuario = null;
  $('app').hidden = true;
  $('acceso').hidden = false;
  $('registro').hidden = true;
  $('recordar').hidden = true;
}

async function comprobarSesion() {
  try {
    const e = await api('/api/estado');
    if (e.conectado) { usuario = e; entrar(); }
  } catch (err) { aviso(t('err.red'), true); }
}

function entrar() {
  $('acceso').hidden = true;
  $('registro').hidden = true;
  $('recordar').hidden = true;
  $('app').hidden = false;
  if (usuario.pref && usuario.pref.idioma) {
    cambiarIdioma(usuario.pref.idioma);
  } else {
    aplicarTextos();
  }
  /* La preferencia guardada solo puede ser «iconos» o «lista»: «Descargas»
   * es una vista temporal, y si se colara como preferencia la biblioteca se
   * abriría siempre en el apartado de descargas. */
  const vistaGuardada = usuario.pref && usuario.pref.vista;
  if (vistaGuardada === 'lista' || vistaGuardada === 'iconos') modoVista = vistaGuardada;
  viendoDescargas = false;
  $('btn-admin').hidden = usuario.rol !== 'admin';
  $('perfil-nombre').textContent = usuario.usuario;
  $('perfil-rol').textContent = usuario.rol === 'admin' ? t('perfil.rolAdmin') : t('perfil.rolFamiliar');
  /* El número de versión viene del servidor (version.txt): así no pueden
   * discrepar lo que ve el usuario y lo que responde la API. */
  const v = usuario.version || '';
  if ($('sistema-version')) $('sistema-version').textContent = v ? 'SoundDS ' + v : '—';
  if ($('ayuda-version')) $('ayuda-version').textContent = v ? 'SoundDS ' + v : 'SoundDS';
  if ($('cab-version')) $('cab-version').textContent = v ? 'v' + v : 'v—';
  pintarTodo();
  comprobarNovedades();
}

/* ================= DESCARGAS OFFLINE =================
 * Voluntarias y separadas: escuchar online no descarga nada, guardar en la
 * biblioteca no descarga nada, añadir a una lista no descarga nada.
 *
 * «Descargas» es una forma de MIRAR la biblioteca, no un modo que se guarda:
 * la preferencia del usuario sigue siendo solo «iconos» o «lista». */
let descargas = [];            // lo que hay en el dispositivo
let viendoDescargas = false;   // true = se está viendo el apartado Descargas

async function refrescarDescargas() {
  descargas = (await offline.listarDescargas()).filter(d => d.audio);
  const n = $('descargas-cuenta');
  if (n) n.textContent = descargas.length ? String(descargas.length) : '';
  if (viendoDescargas) pintarBiblioteca();
}

function tarjetaDescargaHTML(d) {
  return `<div class="fila descarga-fila" data-id="${d.id}">
    <img src="${portada(d)}" alt="">
    <div class="fila-info">
      <div class="fila-tit">${esc(d.titulo)}</div>
      <div class="fila-sub">${esc(d.artista)} · ${offline.textoBytes(d.bytes)}</div>
    </div>
    <button class="mini peligro" data-borrar-descarga="${d.id}">${t('descargas.quitar')}</button>
  </div>`;
}

async function pintarDescargas() {
  const caja = $('biblioteca-lista');
  caja.className = 'lista';
  if (!descargas.length) {
    caja.innerHTML = `<div class="vacio">${t('descargas.vacia')}</div>`;
    return;
  }
  const usados = await offline.espacioUsado();
  caja.innerHTML = `
    <p class="ayuda">${t('descargas.espacio')}: <b>${offline.textoBytes(usados)}</b></p>
    <div class="lista-descargas">${descargas.map(tarjetaDescargaHTML).join('')}</div>`;
  caja.querySelectorAll('[data-borrar-descarga]').forEach(b => {
    b.onclick = async () => {
      await offline.borrarDescarga(b.dataset.borrarDescarga);
      aviso(t('descargas.borrada'));
      refrescarDescargas();
    };
  });
}

/* Botón «Usar en modo offline» de una canción concreta. */
async function botonOffline(ficha, boton) {
  const id = ficha && ficha.id;          // los resultados remotos aún no tienen ficha
  if (!id) {
    boton.textContent = t('descargas.usar');
    boton.disabled = false;
    return;
  }
  const ya = await offline.leerDescarga(id);
  if (ya) {
    boton.textContent = t('descargas.descargada');
    boton.classList.add('hecha');
    return;
  }
  boton.textContent = t('descargas.usar');
  boton.disabled = false;
}

async function descargarOffline(ficha, boton) {
  boton.disabled = true;
  try {
    const r = await offline.descargar(ficha, (p) => {
      boton.textContent = t('descargas.bajando') + ' ' + Math.round(p * 100) + '%';
    });
    aviso(r.yaEstaba ? t('descargas.yaEstaba') : t('descargas.lista'));
    await refrescarDescargas();
    await botonOffline(ficha, boton);
  } catch (e) {
    aviso(e.message || t('descargas.fallo'), true);
    boton.textContent = t('descargas.usar');
    boton.disabled = false;
  }
}

/* ================= TU MÚSICA (historial, estadísticas, top 10) ================= */
async function pintarTuMusica() {
  let r;
  try { r = await api('/api/estadisticas'); } catch (e) { return; }

  const recientes = $('tm-recientes');
  recientes.innerHTML = r.recientes.length
    ? `<div class="tm-lista">${r.recientes.map(filaHistorialHTML).join('')}</div>`
    : `<div class="vacio">${t('tumusica.vacioHistorial')}</div>`;

  const mas = $('tm-mas');
  mas.innerHTML = r.mas_escuchadas.length
    ? r.mas_escuchadas.map(filaMasHTML).join('')
    : `<div class="vacio">${t('tumusica.vacioHistorial')}</div>`;

  try {
    const top = await api('/api/top10');
    $('tm-top10').innerHTML = top.resultados.length
      ? top.resultados.map((c, i) => filaTopHTML(c, i)).join('')
      : `<div class="vacio">${t('tumusica.sinTop')}</div>`;
    enlazar($('tm-top10'));
  } catch (e) {
    $('tm-top10').innerHTML = `<div class="vacio">${t('tumusica.sinTop')}</div>`;
  }
  enlazar(recientes);
  enlazar(mas);
}

function filaHistorialHTML(c) {
  const i = biblioteca.findIndex(x => x.id === c.id);
  return `<div class="fila tm-fila" data-i="${i}" title="${t('inicio.reanudar')} ${fmtTiempo(c.seg || 0)}">
    <img src="${portada(c)}" alt="" ${FALLA_CARATULA}>
    <div class="fila-info">
      <div class="fila-tit">${esc(c.titulo)}</div>
      <div class="fila-sub">${esc(c.artista)} · ${esc(c.cuando || '')} · ${t('tumusica.segundos')}: ${fmtTiempo(c.seg || 0)}</div>
    </div>
    <span class="fila-play">›</span>
  </div>`;
}

function filaMasHTML(c) {
  const i = biblioteca.findIndex(x => x.id === c.id);
  return `<div class="fila tm-fila" data-i="${i}">
    <img src="${portada(c)}" alt="" ${FALLA_CARATULA}>
    <div class="fila-info">
      <div class="fila-tit">${esc(c.titulo)}</div>
      <div class="fila-sub">${esc(c.artista)} · ${c.veces} ${t('tumusica.veces')} · ${fmtTiempo(c.segundos)}</div>
    </div>
    <span class="fila-play">›</span>
  </div>`;
}

function filaTopHTML(c, i) {
  return `<div class="fila tm-fila remoto" data-res='${esc(JSON.stringify(c))}'>
    <span class="top-num">${i + 1}</span>
    <img src="${portada(c)}" alt="" ${FALLA_CARATULA}>
    <div class="fila-info">
      <div class="fila-tit">${esc(c.titulo)}</div>
      <div class="fila-sub">${esc(c.artista)} · ${esc(c.album || '')}</div>
    </div>
    <button class="mini" data-guardar="1" data-i18n-title="ayuda.guardarFicha" title="${t('ayuda.guardarFicha')}">${t('tumusica.guardarTop')}</button>
  </div>`;
}

/* ================= COLA (Fase 5.1 y 5.2) ================= */
/* "La siguiente canción" se ve en el reproductor; la cola completa se abre
 * con el botón Cola y se puede reordenar y limpiar. */
function abrirCola() {
  const caja = $('cola-cuerpo');
  $('cola').hidden = false;
  if (!estado.cola.length) {
    caja.innerHTML = `<div class="vacio">${t('cola.vacia')}</div>`;
    return;
  }
  caja.innerHTML = estado.cola.map((c, i) => {
    const dentro = i === estado.indice;
    const enBiblio = biblioteca.findIndex(x => x.id === c.id);
    return `<div class="fila cola-fila ${dentro ? 'sonando' : ''}" data-i="${enBiblio}" data-cola="${i}">
      <span class="top-num">${i + 1}</span>
      <img src="${portada(c)}" alt="" ${FALLA_CARATULA}>
      <div class="fila-info">
        <div class="fila-tit">${esc(c.titulo)}</div>
        <div class="fila-sub">${dentro ? t('cola.siguiente') : t('cola.despues')} · ${esc(c.artista)}</div>
      </div>
      <span class="cola-mover">
        <button class="mini" data-cola-subir="${i}" title="${t('cola.subir')}" aria-label="${t('cola.subir')}">▲</button>
        <button class="mini" data-cola-bajar="${i}" title="${t('cola.bajar')}" aria-label="${t('cola.bajar')}">▼</button>
        <button class="mini peligro" data-cola-quitar="${i}" title="${t('cola.quitar')}" aria-label="${t('cola.quitar')}">✕</button>
      </span>
    </div>`;
  }).join('');

  caja.querySelectorAll('[data-cola-subir]').forEach(b => {
    b.onclick = (ev) => { ev.stopPropagation(); moverEnCola(+b.dataset.colaSubir, -1); };
  });
  caja.querySelectorAll('[data-cola-bajar]').forEach(b => {
    b.onclick = (ev) => { ev.stopPropagation(); moverEnCola(+b.dataset.colaBajar, 1); };
  });
  caja.querySelectorAll('[data-cola-quitar]').forEach(b => {
    b.onclick = (ev) => { ev.stopPropagation(); quitarDeCola(+b.dataset.colaQuitar); };
  });
  caja.querySelectorAll('[data-i]').forEach(el => {
    el.onclick = (ev) => {
      if (ev.target.closest('[data-cola-]')) return;
      const i = parseInt(el.dataset.i, 10);
      if (i >= 0) reproducir(i);
    };
  });
}

function moverEnCola(indice, direccion) {
  const destino = indice + direccion;
  if (destino < 0 || destino >= estado.cola.length) return;
  const c = estado.cola;
  [c[indice], c[destino]] = [c[destino], c[indice]];
  if (estado.indice === indice) estado.indice = destino;
  else if (estado.indice === destino) estado.indice = indice;
  abrirCola();
  pintarSiguiente();
}

function quitarDeCola(indice) {
  estado.cola.splice(indice, 1);
  if (estado.indice === indice) estado.indice = Math.min(estado.indice, estado.cola.length - 1);
  else if (estado.indice > indice) estado.indice -= 1;
  abrirCola();
  pintarSiguiente();
}

/* En el reproductor se ve siempre qué canción viene después. */
function pintarSiguiente() {
  const el = $('p-siguiente-info');
  if (!el) return;
  const sig = estado.cola[estado.indice + 1];
  if (sig) {
    el.textContent = '⏭ ' + sig.titulo;
    el.title = t('ayuda.verCola');
    el.hidden = false;
  } else {
    el.hidden = true;
  }
}

/* Aleatorio con canciones que ESTA cuenta ya ha escuchado. */
$('tm-azar').onclick = async () => {
  let r;
  try { r = await api('/api/azar', {}); } catch (e) { return; }
  if (!r.ok || !r.canciones.length) { aviso(t('tumusica.vacioHistorial'), true); return; }
  estado.cola = r.canciones;
  estado.indice = 0;
  aviso(t('tumusica.azar'));
  sonarFicha(estado.cola[0]);
  pintarSiguiente();
};

$('tm-cola').onclick = () => abrirCola();
$('cola-cerrar').onclick = () => { $('cola').hidden = true; };
$('p-siguiente-info') && ($('p-siguiente-info').onclick = () => abrirCola());

/* ================= IMPORTAR LISTAS (Fase 10.1/2) =================
 * Se importan METADATOS, nunca audio. Cada canción se identifica con
 * nuestras fuentes y, si encaja, se guarda su ficha (referencias). */
let importadas = [];        // lo que ha devuelto el importador
let importadasFichas = {};  // por índice: la ficha identificada (si la hay)

$('imp-buscar').onclick = async () => {
  const origen = $('imp-origen').value;
  const datos = $('imp-datos').value.trim();
  if (!datos) return;
  $('imp-resultado').innerHTML = `<div class="vacio">${t('buscar.buscando')}</div>`;
  let r;
  try { r = await api('/api/importar', { origen, datos }); }
  catch (e) { $('imp-resultado').innerHTML = `<div class="vacio">${t('err.red')}</div>`; return; }
  if (!r.ok || !r.total) {
    $('imp-resultado').innerHTML = `<div class="vacio">${r.error || t('importar.nada')}</div>`;
    return;
  }
  importadas = r.canciones;
  importadasFichas = {};
  $('imp-resultado').innerHTML =
    `<p class="ayuda">${r.total} ${t('importar.encontradas')}</p>` +
    importadas.map((c, i) => `
      <div class="fila tm-fila importada" data-imp="${i}">
        <img src="${portada(c) || SIN_CARATULA}" alt="">
        <div class="fila-info">
          <div class="fila-tit">${esc(c.titulo)}</div>
          <div class="fila-sub">${esc(c.artista)}${c.duracion ? ' · ' + fmtTiempo(c.duracion) : ''}</div>
          <div class="imp-estado" id="imp-estado-${i}"></div>
        </div>
        <button class="mini" data-identificar="${i}">${t('importar.identificar')}</button>
        <button class="mini" data-guardar-importada="${i}" hidden>${t('importar.anadir')}</button>
      </div>`).join('');
  $('imp-resultado').querySelectorAll('[data-identificar]').forEach(b => {
    b.onclick = () => identificarImportada(+b.dataset.identificar);
  });
  $('imp-resultado').querySelectorAll('[data-guardar-importada]').forEach(b => {
    b.onclick = () => guardarImportada(+b.dataset.guardarImportada);
  });
};

async function identificarImportada(i) {
  const c = importadas[i];
  const estado = $('imp-estado-' + i);
  estado.textContent = t('buscar.buscando');
  let r;
  try { r = await api('/api/identificar', { titulo: c.titulo, artista: c.artista }); }
  catch (e) { estado.textContent = t('err.red'); return; }
  const botonGuardar = document.querySelector(`[data-guardar-importada="${i}"]`);
  if (r.ok) {
    importadasFichas[i] = r.cancion;
    estado.textContent = '✓ ' + r.cancion.fuente + ' — ' + r.cancion.titulo;
    if (botonGuardar) botonGuardar.hidden = false;
    await cargarBiblioteca();
    pintarInicio(); pintarBiblioteca(); pintarFavoritos();
  } else {
    estado.textContent = t('importar.sinCoincidencia');
    if (botonGuardar) botonGuardar.hidden = true;
  }
}

async function guardarImportada(i) {
  const ficha = importadasFichas[i];
  if (!ficha) return;
  // Añadir a una lista: se guarda la REFERENCIA, no el audio.
  let listas;
  try { listas = (await api('/api/listas')).listas; } catch (e) { return; }
  if (!listas.length) { aviso(t('listas.vacia'), true); return; }
  const objetivo = window.prompt(t('importar.lista') + ':\n' +
    listas.map((l, n) => (n + 1) + '. ' + l.nombre).join('\n'), listas[0].nombre);
  const elegida = listas.find(l => l.nombre === objetivo) || listas[0];
  await api('/api/lista-anadir', { lista: elegida.id, cancion: ficha.id }).catch(() => {});
  aviso(t('listas.anadida'));
  pintarListas();
}

/* ================= LISTAS (privadas y familiares) =================
 * Una lista guarda REFERENCIAS a las fichas de la biblioteca: nunca copia la
 * canción ni descarga audio. */
let listaAbierta = null;      // id de la lista que se está viendo

async function pintarListas() {
  const caja = $('listas-caja');
  let r;
  try { r = await api('/api/listas'); } catch (e) { return; }
  if (listaAbierta) { await abrirLista(listaAbierta); return; }
  if (!r.listas.length) {
    caja.innerHTML = `<div class="vacio">${t('listas.vacia')}</div>`;
    $('lista-detalle').hidden = true;
    return;
  }
  caja.innerHTML = r.listas.map(l => {
    const mia = l.usuario_id === (usuario && usuario.id);
    return `<div class="fila lista-fila" data-lista="${l.id}">
      <div class="fila-info">
        <div class="fila-tit">${esc(l.nombre)}</div>
        <div class="fila-sub">${l.compartida ? t('listas.fam') : t('listas.privada')}${mia ? ' · ' + t('listas.mia') : ''}</div>
      </div>
      <span class="fila-play">›</span>
    </div>`;
  }).join('');
  caja.querySelectorAll('[data-lista]').forEach(el => {
    el.onclick = () => abrirLista(el.dataset.lista);
  });
}

async function abrirLista(id) {
  listaAbierta = id;
  const caja = $('lista-detalle');
  let r;
  try { r = await api('/api/lista?id=' + encodeURIComponent(id)); }
  catch (e) { listaAbierta = null; return; }
  const l = r.lista;
  const canciones = r.canciones || [];
  $('listas-caja').hidden = true;
  caja.hidden = false;
  caja.innerHTML = `
    <div class="lista-cab">
      <button class="mini" id="lista-volver">‹ ${t('comun.volver')}</button>
      <h3>${esc(l.nombre)}</h3>
      <span class="suave">${canciones.length} ${t('listas.canciones')} · ${l.compartida ? t('listas.fam') : t('listas.privada')}</span>
    </div>
    <div class="lista-acciones">
      <button class="mini" id="lista-anadir">+ ${t('listas.anadirCanciones')}</button>
      <button class="mini" id="lista-importar">${t('listas.importar')}</button>
      <button class="mini" id="lista-renombrar">${t('listas.renombrar')}</button>
      <button class="mini peligro" id="lista-borrar">${t('listas.borrar')}</button>
    </div>
    <div class="rejilla" id="lista-canciones">
      ${canciones.length ? canciones.map(c => tarjetaListaHTML(c)).join('')
                         : `<div class="vacio">${t('listas.sinCanciones')}</div>`}
    </div>`;
  $('lista-volver').onclick = () => { listaAbierta = null; caja.hidden = true;
    $('listas-caja').hidden = false; pintarListas(); };
  $('lista-anadir').onclick = () => elegirCanciones(id);
  $('lista-importar').onclick = () => abrirImportarALista(id);
  $('lista-borrar').onclick = async () => {
    await api('/api/lista-borrar', { lista: id }).catch(() => {});
    aviso(t('listas.borrada'));
    listaAbierta = null; caja.hidden = true; $('listas-caja').hidden = false;
    pintarListas();
  };
  $('lista-renombrar').onclick = async () => {
    const nombre = window.prompt(t('listas.phNombre'), l.nombre);
    if (!nombre || !nombre.trim()) return;
    await api('/api/lista-renombrar', { lista: id, nombre: nombre.trim() }).catch(() => {});
    aviso(t('est.guardado'));
    listaAbierta = id;
    abrirLista(id);
  };
  caja.querySelectorAll('[data-quitar]').forEach(b => {
    b.onclick = async (ev) => {
      ev.stopPropagation();
      await api('/api/lista-quitar', { lista: id, cancion: b.dataset.quitar }).catch(() => {});
      aviso(t('listas.quitada'));
      abrirLista(id);
    };
  });
  enlazar($('lista-canciones'));
}

function tarjetaListaHTML(c) {
  const i = biblioteca.findIndex(x => x.id === c.id);
  return `<div class="tarjeta" data-i="${i}">
    <img src="${portada(c)}" alt="" ${FALLA_CARATULA}>
    <div class="tarjeta-cuerpo">
      <div class="tarjeta-tit">${esc(c.titulo)}</div>
      <div class="tarjeta-sub">${esc(c.artista)}</div>
    </div>
    <button class="tarjeta-quitar" data-quitar="${c.id}" aria-label="${t('listas.quitar')}">✕</button>
  </div>`;
}

/* Modal para elegir canciones de la biblioteca (o de los resultados). */
async function elegirCanciones(idLista) {
  if (!biblioteca.length) await cargarBiblioteca();
  const caja = $('elegir-cuerpo');
  $('elegir').hidden = false;
  caja.innerHTML = biblioteca.map(c => `
    <div class="fila elegir-fila" data-cancion="${c.id}">
      <img src="${portada(c)}" alt="" ${FALLA_CARATULA}>
      <div class="fila-info">
        <div class="fila-tit">${esc(c.titulo)}</div>
        <div class="fila-sub">${esc(c.artista)}</div>
      </div>
      <button class="mini" data-anadir="${c.id}">+</button>
    </div>`).join('');
  caja.querySelectorAll('[data-anadir]').forEach(b => {
    b.onclick = async (ev) => {
      ev.stopPropagation();
      await api('/api/lista-anadir', { lista: idLista, cancion: b.dataset.anadir })
        .catch(() => {});
      aviso(t('listas.anadida'));
      abrirLista(idLista);
      $('elegir').hidden = true;
    };
  });
  $('elegir-cerrar').onclick = () => { $('elegir').hidden = true; };
}

$('form-lista').onsubmit = async (ev) => {
  ev.preventDefault();
  const nombre = $('lista-nombre').value.trim();
  if (!nombre) return;
  await api('/api/listas', { nombre, compartida: $('lista-compartida').checked })
    .catch(() => {});
  $('lista-nombre').value = '';
  $('lista-compartida').checked = false;
  aviso(t('listas.creada'));
  pintarListas();
};

/* ================= BIBLIOTECA ================= */
async function cargarBiblioteca() {
  const r = await api('/api/biblioteca');
  biblioteca = r.canciones || [];
  favoritos = new Set();
  const f = await api('/api/favoritos');
  (f.ids || []).forEach(id => favoritos.add(id));
}

/* ============ SEGUID ESCUCHANDO (historial) ============ */
let historial = [];          // lo último que se escuchó, con la posición

async function cargarHistorial() {
  try {
    historial = (await api('/api/historial')).canciones || [];
  } catch (e) {
    historial = [];
  }
}

/* mm:ss, para las marcas de "seguir desde". */
function fmtTiempo(seg) {
  seg = Math.max(0, Math.floor(seg || 0));
  const m = Math.floor(seg / 60);
  return m + ':' + String(seg % 60).padStart(2, '0');
}

/* Tarjeta de "seguid escuchando": igual que una tarjeta normal, pero con
 * una línea de progreso sobre la carátula y la marca del minuto por el que
 * se sigue. Si la canción quedó casi al final, se empieza de nuevo (nadie
 * quiere reanudar a falta de dos segundos). */
function tarjetaSeguirHTML(c) {
  const i = biblioteca.findIndex(x => x.id === c.id);
  const fav = favoritos.has(c.id);
  const dur = c.duracion || 0;
  const seg = Math.max(0, Math.min(c.seguir || 0, dur));
  const casiFin = dur > 0 && seg > dur - 5;
  const desde = casiFin ? 0 : seg;
  const pct = dur > 0 ? (seg / dur * 100) : 0;
  return `<div class="tarjeta seguir" data-i="${i}" data-seg="${desde}"
      title="${t('inicio.reanudar')} ${fmtTiempo(desde)}">
    <img src="${portada(c)}" alt="" ${FALLA_CARATULA}>
    <div class="tarjeta-cuerpo">
      <div class="tarjeta-tit">${esc(c.titulo)}</div>
      <div class="tarjeta-sub">${esc(c.artista)}</div>
    </div>
    <span class="tarjeta-marca">${fmtTiempo(desde)}</span>
    <div class="tarjeta-progreso"><span style="width:${pct.toFixed(1)}%"></span></div>
    <button class="tarjeta-fav ${fav ? 'on' : ''}" data-fav="${c.id}" aria-label="Favorito">♥</button>
  </div>`;
}

/* ================= INICIO CON CARRUSELES =================
 * La portada se parece a la de las apps modernas: franjas horizontales que se
 * desplazan con el dedo, una por sección, y un "ver todo" al final de cada
 * una. La rejilla de siempre se mantiene por debajo (para pantallas anchas y
 * para quien la prefiera). */
async function pintarInicio() {
  const recientes = historial.filter(c => biblioteca.some(x => x.id === c.id));
  const vistos = new Set(recientes.map(c => c.id));
  const resto = biblioteca.filter(c => !vistos.has(c.id));
  const favoritosBib = biblioteca.filter(c => favoritos.has(c.id));

  const carruseles = [];
  if (recientes.length) {
    carruseles.push(carruselHTML(t('inicio.sub'), recientes, true, 'inicio'));
  }
  if (resto.length) {
    carruseles.push(carruselHTML(t('inicio.biblioteca'), resto.slice(0, 24), false, 'biblioteca'));
  }
  if (favoritosBib.length) {
    carruseles.push(carruselHTML(t('nav.fav'), favoritosBib.slice(0, 24), false, 'favoritos'));
  }
  const cajaC = $('carruseles-inicio');
  cajaC.innerHTML = carruseles.join('') || `<div class="vacio">${t('listas.vacia')}</div>`;
  enlazar(cajaC);
  cajaC.querySelectorAll('[data-ver]').forEach(b => {
    b.onclick = () => irA(b.dataset.ver);
  });

  // La rejiga clásica se mantiene oculta por defecto (la usa "ver todo")
  const caja = $('rejilla-inicio');
  caja.innerHTML = recientes.length
    ? recientes.map(c => tarjetaSeguirHTML(Object.assign({}, biblioteca.find(x => x.id === c.id), { seguir: c.seguir }))).join('')
    : (biblioteca.length ? biblioteca.map(tarjetaHTML).join('')
                         : `<div class="vacio">${t('inicio.sinHistorial')}</div>`);
  enlazar(caja);
}

function carruselHTML(titulo, canciones, esSeguir, ver) {
  const tarjetas = canciones.map(c => {
    const datos = esSeguir
      ? Object.assign({}, biblioteca.find(x => x.id === c.id) || c, { seguir: c.seguir })
      : c;
    return esSeguir ? tarjetaSeguirHTML(datos) : tarjetaHTML(datos, biblioteca.indexOf(datos));
  }).join('');
  return `<div class="carrusel">
    <div class="carrusel-tit"><span>${esc(titulo)}</span>
      <a data-ver="${ver}">${t('inicio.verTodo')} ›</a></div>
    <div class="carrusel-pista">${tarjetas}</div>
  </div>`;
}

function pintarTodo() {
  Promise.all([cargarBiblioteca(), cargarHistorial()])
    .then(() => { pintarInicio(); pintarBiblioteca(); pintarFavoritos(); pintarListas(); });
}

function tarjetaHTML(c, i) {
  const fav = favoritos.has(c.id);
  return `<div class="tarjeta" data-i="${i}">
    <img src="${portada(c)}" alt="" ${FALLA_CARATULA}>
    <div class="tarjeta-cuerpo">
      <div class="tarjeta-tit">${esc(c.titulo)}</div>
      <div class="tarjeta-sub">${esc(c.artista)}</div>
    </div>
    <button class="tarjeta-fav ${fav ? 'on' : ''}" data-fav="${c.id}" aria-label="Favorito">♥</button>
    <button class="tarjeta-lista" data-lista="1" data-i18n-title="ayuda.anadirALista" title="${t('ayuda.anadirALista')}" aria-label="${t('listas.anadirA')}">≡</button>
    ${c.puedoQuitar ? `<button class="tarjeta-quitar" data-quitar-bib="${c.id}" title="${t('bib.quitar')}" aria-label="${t('bib.quitar')}">✕</button>` : ''}
  </div>`;
}

function filaHTML(c, i) {
  const fav = favoritos.has(c.id);
  return `<div class="fila" data-i="${i}">
    <img src="${portada(c)}" alt="" ${FALLA_CARATULA}>
    <div class="fila-info">
      <div class="fila-tit">${esc(c.titulo)}</div>
      <div class="fila-sub">${esc(c.artista)} · ${esc(c.album)}</div>
    </div>
    <button class="fila-fav ${fav ? 'on' : ''}" data-fav="${c.id}" aria-label="Favorito">♥</button>
    ${c.puedoQuitar ? `<button class="fila-quitar" data-quitar-bib="${c.id}" title="${t('bib.quitar')}" aria-label="${t('bib.quitar')}">✕</button>` : ''}
  </div>`;
}

function pintarBiblioteca() {
  const caja = $('biblioteca-lista');
  if (viendoDescargas) { pintarDescargas(); return; }
  const fn = modoVista === 'lista' ? filaHTML : tarjetaHTML;
  caja.className = modoVista === 'lista' ? 'lista' : 'rejilla';
  caja.innerHTML = biblioteca.length ? biblioteca.map(fn).join('')
                                      : `<div class="vacio">${t('est.vacio')}</div>`;
  document.querySelectorAll('.vistas-toggle .toggle').forEach(b =>
    b.classList.toggle('activo', b.dataset.modo === modoVista));
  const chipDescargas = document.querySelector('.vistas-toggle .toggle[data-modo=descargas]');
  if (chipDescargas) chipDescargas.hidden = descargas.length === 0;
  enlazar(caja);
}

function pintarFavoritos() {
  const lista = biblioteca.filter(c => favoritos.has(c.id));
  const caja = $('favoritos-lista');
  caja.className = modoVista === 'lista' ? 'lista' : 'rejilla';
  caja.innerHTML = lista.length
    ? lista.map(c => (modoVista === 'lista' ? filaHTML : tarjetaHTML)(c, biblioteca.indexOf(c))).join('')
    : `<div class="vacio">${t('est.vacio')}</div>`;
  enlazar(caja);
}

function enlazar(caja) {
  caja.querySelectorAll('[data-i]').forEach(el => {
    el.onclick = (ev) => {
      if (ev.target.closest('[data-fav]')) return;
      if (ev.target.closest('[data-quitar-bib]')) return;
      /* Si la tarjeta trae data-seg, es de "seguid escuchando": se
       * reanuda por donde se dejó la canción. */
      const opciones = el.dataset.seg !== undefined
        ? { reanudar: Number(el.dataset.seg) } : undefined;
      reproducir(parseInt(el.dataset.i, 10), opciones);
    };
  });
    /* Añadir una canción a una lista: desde resultados, biblioteca y carrusel.
   * Si la canción no está en la biblioteca, primero se guarda su ficha (solo
   * metadatos) y luego se elige la lista. */
  caja.querySelectorAll('[data-lista]').forEach(b => {
    b.onclick = async (ev) => {
      ev.stopPropagation();
      const tarjeta = b.closest('[data-res], [data-i]');
      let c = null;
      if (tarjeta && tarjeta.dataset.res) {
        try { c = JSON.parse(tarjeta.dataset.res); } catch (e) {}
      }
      if (!c && tarjeta && tarjeta.dataset.i !== undefined) {
        c = biblioteca[parseInt(tarjeta.dataset.i, 10)] || null;
      }
      if (!c) return;
      let ficha = c;
      if (!biblioteca.some(x => x.id === c.id)) {
        try {
          const r = await api('/api/guardar', { ficha: c });
          if (r.ok) {
            ficha = r.cancion;
            await cargarBiblioteca();
            pintarInicio(); pintarBiblioteca(); pintarFavoritos();
          } else { aviso(r.error || t('err.red'), true); return; }
        } catch (e) { aviso(t('err.red'), true); return; }
      }
      elegirListaPara(ficha.id);
    };
  });

/* Resultado de búsqueda que NO es de casa: se escucha al momento, sin
   * guardarlo y sin descargarlo. */
  caja.querySelectorAll('[data-res]').forEach(el => {
    el.onclick = (ev) => {
      if (ev.target.closest('[data-guardar]')) return;
      try {
        oirResultado(JSON.parse(el.dataset.res), caja);
      } catch (e) { aviso(t('err.red'), true); }
    };
  });
  /* Guardar en la biblioteca: solo metadatos y referencias, nunca audio. */
  caja.querySelectorAll('[data-guardar]').forEach(b => {
    b.onclick = async (ev) => {
      ev.stopPropagation();
      const tarjeta = b.closest('[data-res]');
      let ficha = {};
      try { ficha = JSON.parse(tarjeta.dataset.res); } catch (e) {}
      try {
        const r = await api('/api/guardar', { ficha });
        if (r.ok) {
          aviso(r.reutilizada ? t('est.yaEnBiblioteca') : t('est.guardado'));
          await cargarBiblioteca();
          pintarInicio(); pintarBiblioteca(); pintarFavoritos();
        } else aviso(r.error || t('err.red'), true);
      } catch (e) { aviso(t('err.red'), true); }
    };
  });
  caja.querySelectorAll('[data-fav]').forEach(b => {
    b.onclick = async (ev) => {
      ev.stopPropagation();
      const r = await api('/api/favorito', { cancion: b.dataset.fav });
      if (r.favorito) favoritos.add(b.dataset.fav); else favoritos.delete(b.dataset.fav);
      aviso(r.favorito ? t('est.favorito') : t('est.noFavorito'));
      pintarTodo();
    };
  });
  /* Quitar una canción de la biblioteca. Se pide confirmación: es la ficha
     que se guardó, no un audio que se pueda recuperar después. */
  caja.querySelectorAll('[data-quitar-bib]').forEach(b => {
    b.onclick = async (ev) => {
      ev.stopPropagation();
      const id = b.dataset.quitarBib;
      const c = biblioteca.find(x => x.id === id);
      if (!c) return;
      if (!window.confirm(t('bib.confirmarQuitar') + '\n\n' + c.titulo + '\n' + (c.artista || ''))) return;
      const r = await api('/api/cancion-quitar', { id: id }).catch(() => ({ ok: false }));
      if (r.ok) {
        aviso(t('bib.quitada'));
        await cargarBiblioteca();
        pintarTodo();
      } else {
        aviso(r.error || t('err.red'), true);
      }
    };
  });
}

/* ================= BUSCADOR =================
 * Busca en casa Y en las fuentes a la vez. Se puede escuchar cualquier
 * resultado SIN guardarlo y SIN descargarlo: reproducir y guardar en
 * biblioteca son dos acciones distintas en cada tarjeta. */
/* Los resultados se muestran por paginas de 20: con 38 o 40 canciones la
   pantalla se vuelve infinita y cuesta llegar al final. */
const POR_PAGINA = 20;
let resultadosBusqueda = [];
let paginaBusqueda = 1;

function pintarPaginaBusqueda() {
  const caja = $('resultados');
  const hasta = paginaBusqueda * POR_PAGINA;
  const trozo = resultadosBusqueda.slice(0, hasta);
  caja.innerHTML = trozo.map(c => tarjetaBusquedaHTML(c)).join('')
    + `<p class="credito-fuentes">${t('buscar.credito')}</p>`
    + (resultadosBusqueda.length > hasta
        ? `<button class="mini ancho" id="ver-mas-resultados">`
          + `${t('buscar.verMas')} (${resultadosBusqueda.length - hasta})`
          + `</button>`
        : '');
  enlazar(caja);
  const b = $('ver-mas-resultados');
  if (b) b.onclick = () => {
    paginaBusqueda++;
    pintarPaginaBusqueda();
  };
}

async function buscar(q) {
  const caja = $('resultados');
  const txt = (q || '').trim();
  if (txt.length < 2) {
    caja.innerHTML = `<div class="vacio">${t('buscar.pista')}</div>`;
    return;
  }
  caja.className = 'rejilla';
  caja.innerHTML = `<div class="vacio">${t('buscar.buscando')}</div>`;
  let r;
  try {
    r = await api('/api/buscar', { texto: txt });
  } catch (e) {
    caja.innerHTML = `<div class="vacio">${t('err.red')}</div>`;
    return;
  }
  if (!r.resultados.length) {
    caja.innerHTML = `<div class="vacio">${t('est.sinResultados')}</div>`;
    return;
  }
  resultadosBusqueda = r.resultados;
  paginaBusqueda = 1;
  pintarPaginaBusqueda();
}

/* Oír un resultado de búsqueda SIN guardarlo y SIN descargarlo. Los
 * resultados visibles hacen de cola, así que siguiente y anterior recorren
 * la búsqueda en lugar de la biblioteca. */
async function oirResultado(ficha, caja) {
  if (ficha.fuente === 'local') {
    const i = biblioteca.findIndex(x => x.id === ficha.id);
    if (i >= 0) { estado.cola = biblioteca.slice(); reproducir(i); return; }
  }
  const lista = [...caja.querySelectorAll('[data-res]')].map(el => {
    try { return JSON.parse(el.dataset.res); } catch (e) { return null; }
  }).filter(Boolean);
  estado.cola = lista;
  estado.indice = Math.max(0, lista.indexOf(ficha));
  sonarFicha(ficha);
}

/* Tarjeta de resultado de búsqueda. Los de internet no están en la
 * biblioteca: su botón es «Guardar» (metadatos), no el corazón de favoritos
 * de las canciones de casa. */
function tarjetaBusquedaHTML(c) {
  const deCasa = c.fuente === 'local';
  const fav = deCasa && favoritos.has(c.id);
  /* El origen no se enseña: a quien busca le da igual de dónde salga la
     canción. Solo lo llevan las fuentes que OBLIGAN a poner su nombre por
     dejarnos usar su catálogo (Deezer, para su API). */
  const obligaAtribuir = PROVEEDORES_ATRIBUCION.has(c.fuente);
  const etiqueta = deCasa ? t('buscar.deCasa') : nombreFuente(c.fuente);
  return `<div class="tarjeta resultado ${deCasa ? '' : 'remoto'}" data-res='${esc(JSON.stringify(c))}'>
    <img src="${portada(c)}" alt="" ${FALLA_CARATULA}>
    <div class="tarjeta-cuerpo">
      <div class="tarjeta-tit">${esc(c.titulo)}</div>
      <div class="tarjeta-sub">${esc(c.artista)}</div>
      ${obligaAtribuir ? `<div class="tarjeta-origen">${esc(etiqueta)}</div>` : ''}
    </div>
    ${deCasa
      ? `<button class="tarjeta-fav ${fav ? 'on' : ''}" data-fav="${c.id}" aria-label="Favorito">♥</button>
         <button class="tarjeta-lista" data-lista="1" data-i18n-title="ayuda.anadirALista" title="${t('ayuda.anadirALista')}" aria-label="${t('listas.anadirA')}">≡</button>`
      : `<button class="mini guardar" data-guardar="1" data-i18n-title="ayuda.guardarFicha" title="${t('ayuda.guardarFicha')}">${t('buscar.guardar')}</button>
         <button class="mini lista" data-lista="1" data-i18n-title="ayuda.anadirALista" title="${t('ayuda.anadirALista')}">${t('listas.anadirA')}</button>`}
  </div>`;
}

/* Proveedores que obligan a poner su nombre por dejar usar su catálogo.
   El resto del origen no se enseña: a quien busca le da igual. */
const PROVEEDORES_ATRIBUCION = new Set(['deezer']);

function nombreFuente(f) {
  return { youtube: 'YouTube', deezer: 'Deezer', itunes: 'Apple Music',
           musicbrainz: 'MusicBrainz', 'archive.org': 'Internet Archive' }[f] || f;
}

/* ================= REPRODUCTOR ================= */
const player = new SoundDSPlayer(audio, {
  seekStep: 10,
  onStateChange: () => actualizarBotonPlay(),
  onTrackEnded: () => siguienteAutomatico(),
  onError: (e) => aviso(t('err.audio') + (e && e.message || e), true)
});

function reproducir(i, opciones) {
  if (i < 0 || i >= biblioteca.length) return;
  const c = biblioteca[i];
  estado.cola = biblioteca.slice();
  estado.indice = i;
  pintarPlayerVacia();          // nada de la pista anterior mientras carga
  /* Las canciones de la biblioteca que son solo REFERENCIA (se guardó la
   * ficha, no el audio) se resuelven igual que un resultado de búsqueda. */
  if (c.fuente && !c.archivo) { sonarFicha(c, opciones); return; }
  /* `audioUrl` es el campo que exige SoundDSPlayer.selectTrack(): sin él
   * devuelve null y la interfaz se queda en ▶ sin explicar nada. */
  player.selectTrack({
    id: c.id, titulo: c.titulo, artista: c.artista, album: c.album,
    audioUrl: urlAudio(c), portada: portada(c)
  }, opciones || {});
  pintarPlayer(c);
  if (!$('escucha').hidden) actualizarEscucha(c);
  botonOffline(c, $('esc-descarga'));
  publicarMediaSession(c);
  const desde = (opciones && opciones.reanudar) || 0;
  api('/api/historial', { cancion: c.id, segundos: desde }).catch(() => {});
  if (desde > 1) reanudarEn(desde);
  programarGuardado();
  pintarSiguiente();
}

/* ================= SONAR UNA FICHA (RESUELTA AL MOMENTO) =================
 * Reproduce una canción que no es un fichero de casa: se le pregunta al
 * servidor de dónde sale el audio ahora mismo y se pone a sonar por el paso
 * de audio, que conserva los rangos (reproducción progresiva, avance y
 * retroceso). No se descarga nada al dispositivo. */
async function sonarFicha(ficha, opciones) {
  pintarPlayerVacia();          // la anterior desaparece ya, no al resolver
  let r;
  try {
    r = await api('/api/resolver', { ficha: {
      id: ficha.id, fuente: ficha.fuente, archivo: ficha.archivo,
      referencia: ficha.referencia, previa: ficha.previa,
      id_externo: ficha.id_externo } });
  } catch (e) { aviso(t('err.red'), true); return; }
  if (!r || !r.ok) {
    aviso(r && r.error ? r.error : t('buscar.sinFuente'), true);
    return;
  }
  /* El paso de audio del servidor (y no la dirección de la fuente) es lo que
   * oye el navegador: así la referencia no caduca en cuanto cambia la fuente. */
  const url = r.tipo === 'remoto'
    ? '/api/audio-remoto?url=' + encodeURIComponent(r.url) +
      (r.mime ? '&mime=' + encodeURIComponent(r.mime) : '')
    : r.url;
  player.selectTrack({
    id: ficha.id || (ficha.fuente + ':' + ficha.id_externo),
    titulo: ficha.titulo, artista: ficha.artista, album: ficha.album,
    audioUrl: url, portada: portada(ficha)
  }, opciones || {});
  pintarPlayer(ficha);
  if (!$('escucha').hidden) actualizarEscucha(ficha);
  publicarMediaSession(ficha);
  if (r.parcial) aviso(r.nota || t('buscar.fragmento'));
  if (ficha.id) api('/api/historial', { cancion: ficha.id, segundos: 0 }).catch(() => {});
  /* El botón de «usar sin conexión» refleja si esta canción ya está en el
   * dispositivo (las fichas resueltas también pasan por aquí). */
  botonOffline(ficha, $('esc-descarga'));
  programarGuardado();
  pintarSiguiente();
}

/* Llevar la canción a un punto concreto SIN tocar el reproductor del
 * laboratorio: él no acepta seek mientras carga, así que se espera a que el
 * audio tenga datos y se insiste unas pocas veces. Si no se consigue, la
 * canción empieza desde el principio, que no es un fallo que se note. */
function reanudarEn(segundos) {
  let intentos = 0;
  const saltar = () => {
    if (estado.indice < 0) return false;
    if (audio.readyState >= 2 && audio.duration > 0) {
      player.seekTo(segundos);
      return Math.abs(audio.currentTime - segundos) < 2;
    }
    return false;
  };
  if (saltar()) return;
  const t = setInterval(() => {
    intentos += 1;
    if (saltar() || intentos > 20) clearInterval(t);   // hasta 4 segundos
  }, 200);
}

/* ================= GUARDAR EL PROGRESO =================
 * Es lo que hace posible "seguid escuchando" en otro aparato: cada 15
 * segundos, al pausar y al salir se guarda por dónde va la canción. */
let _guardadoT = null;

function guardarProgreso() {
  if (estado.indice < 0 || audio.paused) return;
  const c = biblioteca[estado.indice];
  if (!c) return;
  api('/api/historial', {
    cancion: c.id, segundos: +audio.currentTime.toFixed(1)
  }).catch(() => {});
}

function programarGuardado() {
  clearInterval(_guardadoT);
  _guardadoT = setInterval(guardarProgreso, 15000);
}

window.addEventListener('pagehide', guardarProgreso);
document.addEventListener('visibilitychange', () => {
  if (document.hidden) guardarProgreso();
});

function siguienteAutomatico() {
  if (estado.repeticion === 'una') {
    if (estado.cola === biblioteca) reproducir(estado.indice);
    else sonarFicha(estado.cola[estado.indice]);
    return;
  }
  const ultimo = estado.indice >= estado.cola.length - 1;
  if (ultimo && estado.repeticion === 'no') { audio.pause(); return; }
  siguiente();
}

/* La cola puede ser la biblioteca o una lista puntual (resultados de una
 * búsqueda): siguiente y anterior valen para las dos. */
function mover(n) {
  if (estado.indice < 0 || !estado.cola.length) return;
  if (estado.cola === biblioteca) { reproducir(n); return; }
  const c = estado.cola[n];
  if (!c) return;
  estado.indice = n;
  if (c.fuente === 'local') {
    const i = biblioteca.findIndex(x => x.id === c.id);
    if (i >= 0) { estado.cola = biblioteca.slice(); reproducir(i); return; }
  }
  sonarFicha(c);
}

function siguiente() {
  if (estado.indice < 0) return;
  if (estado.aleatorio) {
    let n; do { n = Math.floor(Math.random() * estado.cola.length); }
    while (n === estado.indice && estado.cola.length > 1);
    mover(n);
  } else {
    mover((estado.indice + 1) % estado.cola.length);
  }
}

function anterior() {
  if (estado.indice < 0) return;
  mover((estado.indice - 1 + estado.cola.length) % estado.cola.length);
}

/* Se vacía el reproductor en cuanto se pide una canción nueva. Así, si la
 * nueva tarda en resolverse (o no se puede reproducir), nunca se queda visible
 * la portada y el título de la pista anterior. */
function pintarPlayerVacia() {
  $('p-titulo').textContent = '—';
  $('p-artista').textContent = '';
  for (const id of ['p-caratula', 'esc-caratula']) {
    const img = $(id);
    if (!img) continue;
    img.onerror = null;
    img.removeAttribute('src');
    img.src = SIN_CARATULA;
  }
  const letra = $('esc-letra');
  if (letra) {
    letraLineas = null; letraPlana = null;
    letra.innerHTML = `<p class="ayuda">${esc(t('esc.cargando'))}</p>`;
  }
  const nota = $('esc-letra-nota');
  if (nota) nota.textContent = '';
}

function pintarPlayer(c) {
  $('p-titulo').textContent = c.titulo;
  $('p-artista').textContent = c.artista;
  /* La caratula siempre visible en el reproductor: la de la canción y, si no
   * tiene o no llega, el dibujo del ecualizador. */
  const img = $('p-caratula');
  img.onerror = () => { img.onerror = null; img.src = SIN_CARATULA; };
  /* Se quita la portada anterior ANTES de poner la nueva: si la nueva tarda
   * en cargar (o no existe), antes se quedaba visible la de la pista previa
   * y parecía que no había cambiado de canción. */
  img.removeAttribute('src');
  img.alt = c.titulo;
  img.src = portada(c);
  const esc = $('esc-caratula');
  if (esc) {
    esc.onerror = () => { esc.onerror = null; esc.src = SIN_CARATULA; };
    esc.removeAttribute('src');
    esc.src = portada(c);
  }
}

function actualizarBotonPlay() {
  const txt = player.state === SoundDSState.PLAYING ? '⏸' : '▶';
  $('p-play').textContent = txt;
  if ($('esc-play')) $('esc-play').textContent = txt;
}

function publicarMediaSession(c) {
  if (!('mediaSession' in navigator)) return;
  try {
    navigator.mediaSession.metadata = new MediaMetadata({
      title: c.titulo, artist: c.artista, album: c.album,
      artwork: [{ src: portada(c), sizes: '512x512', type: 'image/svg+xml' }]
    });
    navigator.mediaSession.playbackState = 'playing';
    navigator.mediaSession.setActionHandler('play', () => player.resume());
    /* Al pausar desde la pantalla de bloqueo también se guarda el punto. */
    navigator.mediaSession.setActionHandler('pause', () => pausarYGuardar());
    navigator.mediaSession.setActionHandler('previoustrack', anterior);
    navigator.mediaSession.setActionHandler('nexttrack', siguiente);
  } catch (err) { console.warn('[SoundDS] MediaSession:', err); }
}

function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, m => ({'&':'&','<':'<','>':'>','"':'"'}[m])); }

/* ================= VISTAS ================= */
function irA(v) {
  if (v === 'tumusica') { pintarTuMusica(); }
  if (v === 'listas') { listaAbierta = null; $('lista-detalle').hidden = true;
    $('listas-caja').hidden = false; }
  document.querySelectorAll('.vista').forEach(s => s.classList.toggle('activa', s.dataset.vista === v));
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.toggle('activo', b.dataset.ir === v));
  $('tit-vista').textContent =
    v === 'inicio' ? t('nav.inicio') : v === 'buscar' ? t('nav.buscar')
    : v === 'biblioteca' ? t('nav.biblio') : v === 'favoritos' ? t('nav.fav')
    : v === 'listas' ? t('nav.listas') : v === 'tumusica' ? t('nav.tumusica') : 'SoundDS';
}

/* ================= PONER LA LETRA A MANO =================
 * La letra de una canción se puede corregir o escribir aqui: se guarda en el
 * equipo y, a partir de ahi, ya no se busca en internet. */
$('esc-poner-letra').onclick = async () => {
  const c = biblioteca[estado.indice] || (estado.cola && estado.cola[estado.indice]);
  if (!c) return;
  $('letra-editar').hidden = false;
  $('letra-texto').value = 'Cargando…';
  $('letra-error').hidden = true;
  try {
    const r = await api('/api/letra?cancion=' + encodeURIComponent(c.id));
    $('letra-texto').value = r.letra || '';
  } catch (e) {
    $('letra-texto').value = '';
  }
  $('letra-guardar').onclick = async () => {
    const texto = $('letra-texto').value;
    try {
      const r = await api('/api/letra-guardar', { cancion: c.id, letra: texto });
      if (!r.ok) { $('letra-error').textContent = r.error; $('letra-error').hidden = false; return; }
      aviso(t('esc.letraGuardada'));
      $('letra-editar').hidden = true;
      if (escModo === 'karaoke') await cargarLetra(c);
    } catch (e) { $('letra-error').textContent = t('err.red'); $('letra-error').hidden = false; }
  };
};
$('letra-cerrar').onclick = () => { $('letra-editar').hidden = true; };

/* ================= SISTEMA DE NOVEDADES =================
 * Aviso flotante que aparece UNA sola vez por persona y versión, justo
 * después de una actualización, con cuenta atrás y cierre automático.
 * El "ya lo vi" se guarda en el servidor: no reaparece al salir y volver a
 * entrar ni al recargar. */
let _novedadesCuenta = null;

async function comprobarNovedades() {
  let r;
  try { r = await api('/api/novedades'); } catch (e) { return; }
  if (!r.activas || !r.actual || !Object.keys(r.actual).length) return;
  if (r.vistas.includes(r.version)) return;      // ya lo vio esta persona
  mostrarNovedades(r);
}

function mostrarNovedades(r) {
  const panel = $('novedades-panel');
  const caja = $('novedades-cuerpo');
  if (!panel || !caja) return;          // sin panel no se rompe el arranque
  const bloques = [
    ['novedades.mejoras', r.actual.mejoras],
    ['novedades.funciones', r.actual.funciones],
    ['novedades.correcciones', r.actual.correcciones]
  ].filter(b => b[1] && b[1].length);
  caja.innerHTML = bloques.map(b => `
    <div class="nov-bloque">
      <h4>${t(b[0])}</h4>
      <ul>${b[1].map(x => `<li>${esc(x)}</li>`).join('')}</ul>
    </div>`).join('') || `<p class="suave">${t('novedades.titulo')} ${r.version}</p>`;
  panel.hidden = false;

  // se marca como visto en el servidor en cuanto se muestra
  api('/api/novedades-vista', { version: r.version }).catch(() => {});

  const segundos = Math.max(0, r.segundos || 0);
  let quedan = segundos;
  const cuenta = $('novedades-cuenta');
  cuenta.textContent = quedan;
  clearInterval(_novedadesCuenta);
  if (quedan > 0) {
    _novedadesCuenta = setInterval(() => {
      quedan -= 1;
      cuenta.textContent = quedan;
      if (quedan <= 0) { clearInterval(_novedadesCuenta); panel.hidden = true; }
    }, 1000);
  }
  $('novedades-cerrar').onclick = () => {
    clearInterval(_novedadesCuenta);
    panel.hidden = true;
  };
  $('novedades-ver').onclick = () => {
    clearInterval(_novedadesCuenta);
    panel.hidden = true;
    abrirNovedades();
  };
}

/* Ventana con las novedades de la versión actual y las anteriores. */
async function abrirNovedades() {
  let r;
  try { r = await api('/api/novedades'); } catch (e) { return; }
  const lista = r.historial.length ? r.historial : [{ version: r.version, ...r.actual }];
  $('ayuda').hidden = false;
  const cuerpo = document.querySelector('#ayuda .ayuda-cuerpo');
  const previo = cuerpo.innerHTML;
  cuerpo.innerHTML = `
    <h3>${t('novedades.titulo')} — ${r.version}</h3>
    ${lista.map(v => `
      <div class="nov-version">
        <h4>${v.version}${v.version === r.version ? ' · ' + t('admin.version').toLowerCase() : ''}</h4>
        ${['mejoras', 'funciones', 'correcciones'].map(k => (v[k] && v[k].length)
          ? `<p class="nov-etiqueta">${t('novedades.' + (k === 'funciones' ? 'funciones' : k))}</p><ul>${v[k].map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : '').join('')}
      </div>`).join('')}
    <button class="ancho" id="nov-volver">${t('comun.volver')}</button>`;
  $('nov-volver').onclick = () => { cuerpo.innerHTML = previo; aplicarTextos(); };
  $('ayuda-cerrar').onclick = () => { cuerpo.innerHTML = previo; aplicarTextos(); $('ayuda').hidden = true; };
}

/* El botón «Novedades» que va debajo del número de versión. */
if ($('btn-novedades')) $('btn-novedades').onclick = () => abrirNovedades();

/* Ventana para elegir a qué lista va la canción. */
async function elegirListaPara(idCancion) {
  const caja = $('el-cuerpo');
  $('elegir-lista').hidden = false;
  caja.innerHTML = `<div class="vacio">${t('buscar.buscando')}</div>`;
  let listas;
  try { listas = (await api('/api/listas')).listas; } catch (e) { return; }
  if (!listas.length) {
    /* No hay ninguna lista: se crea aquí mismo, sin salir de la pantalla,
       y la canción entra en ella. Antes solo se decía «no hay listas». */
    caja.innerHTML = `<div class="vacio">${t('listas.vacia')}</div>
      <div class="elegir-crear">
        <input type="text" id="el-nueva-lista" maxlength="60"
               data-i18n-ph="listas.nuevaPh" placeholder="Nombre de la lista nueva">
        <button class="primario" id="el-crear-lista">${t('listas.crearYAnadir')}</button>
      </div>`;
    const nombre = $('el-nueva-lista');
    const crear = async () => {
      const n = (nombre.value || '').trim();
      if (!n) { aviso(t('listas.pideNombre'), true); return; }
      let r;
      try { r = await api('/api/listas', { nombre: n }); }
      catch (e) { aviso(t('err.red'), true); return; }
      if (!r.ok) { aviso(r.error || t('err.red'), true); return; }
      await api('/api/lista-anadir',
        { lista: r.lista.id, cancion: idCancion }).catch(() => {});
      aviso(t('listas.anadida'));
      $('elegir-lista').hidden = true;
      pintarListas(); pintarTodo();
    };
    $('el-crear-lista').onclick = crear;
    nombre.onkeydown = (ev) => { if (ev.key === 'Enter') crear(); };
    nombre.focus();
    return;
  }
  caja.innerHTML = listas.map(l => `
    <div class="fila elegir-fila" data-lista-id="${l.id}">
      <div class="fila-info">
        <div class="fila-tit">${esc(l.nombre)}</div>
        <div class="fila-sub">${l.compartida ? t('listas.fam') : t('listas.privada')}</div>
      </div>
      <button class="mini" data-elegir-lista="${l.id}">${t('listas.anadirA')}</button>
    </div>`).join('');
  caja.querySelectorAll('[data-elegir-lista]').forEach(b => {
    b.onclick = async (ev) => {
      ev.stopPropagation();
      await api('/api/lista-anadir',
        { lista: b.dataset.elegirLista, cancion: idCancion }).catch(() => {});
      aviso(t('listas.anadida'));
      $('elegir-lista').hidden = true;
      pintarListas();
    };
  });
}
$('el-cerrar').onclick = () => { $('elegir-lista').hidden = true; };

/* ================= EVENTOS ================= 

/* Desde "Seguid escuchando" se salta a la biblioteca completa. */
if ($('inicio-todas')) {
  $('inicio-todas').onclick = () => irA('biblioteca');
}
document.querySelectorAll('.nav-btn').forEach(b => { b.onclick = () => irA(b.dataset.ir); });

$('form-entrar').onsubmit = async (ev) => {
  ev.preventDefault();
  const err = $('error-entrar'); err.hidden = true;
  try {
    const r = await api('/api/entrar', { usuario: $('campo-usuario').value, clave: $('campo-clave').value });
    if (!r.ok) { err.textContent = r.error || t('err.usuarioClave'); err.hidden = false; return; }
    usuario = r; entrar();
  } catch (e) { err.textContent = t('err.red'); err.hidden = false; }
};

$('ver-clave').onclick = () => {
  const i = $('campo-clave');
  i.type = i.type === 'password' ? 'text' : 'password';
};

$('ir-registro').onclick = () => { $('acceso').hidden = true; $('registro').hidden = false; };
$('reg-volver').onclick = () => { $('registro').hidden = true; $('acceso').hidden = false; };
$('ir-recordar').onclick = () => { $('acceso').hidden = true; $('recordar').hidden = false; };
$('rec-volver').onclick = () => { $('recordar').hidden = true; $('acceso').hidden = false; };

$('form-registro').onsubmit = async (ev) => {
  ev.preventDefault();
  const err = $('error-registro'); err.hidden = true;
  try {
    const r = await api('/api/registrar', {
      usuario: $('reg-usuario').value, correo: $('reg-correo').value, clave: $('reg-clave').value
    });
    if (!r.ok) { err.textContent = r.error; err.hidden = false; return; }
    aviso(t('reg.cuentaCreada'));
    $('registro').hidden = true; $('acceso').hidden = false;
  } catch (e) { err.textContent = t('err.red'); err.hidden = false; }
};

$('form-recordar').onsubmit = async (ev) => {
  ev.preventDefault();
  const err = $('error-recordar'); err.hidden = true;
  try {
    await api('/api/recordar', { email: $('rec-correo').value });
    $('res-usuario').value = $('rec-correo').value;
    aviso(t('recordar.enviado'));
    $('form-restablecer').hidden = false;
  } catch (e) { err.textContent = t('err.red'); err.hidden = false; }
};

$('form-restablecer').onsubmit = async (ev) => {
  ev.preventDefault();
  const err = $('error-restablecer'); err.hidden = true;
  try {
    const r = await api('/api/restablecer', {
      email: $('rec-correo').value, codigo: $('res-codigo').value, clave: $('res-clave').value
    });
    if (!r.ok) { err.textContent = r.error; err.hidden = false; return; }
    aviso(t('est.claveCambiada'));
    $('recordar').hidden = true; $('acceso').hidden = false;
  } catch (e) { err.textContent = t('err.red'); err.hidden = false; }
};

/* Pausar guarda el punto exacto (después de pausar ya no se puede leer
 * currentTime con garantía de que sea el último). */
function pausarYGuardar() {
  const seg = audio.currentTime;
  player.pause();
  const c = biblioteca[estado.indice];
  if (c) api('/api/historial', {
    cancion: c.id, segundos: +seg.toFixed(1)
  }).catch(() => {});
}

$('p-play').onclick = () => {
  if (player.state === SoundDSState.PLAYING) pausarYGuardar();
  else player.resume();
};
$('p-siguiente').onclick = siguiente;
$('p-prior').onclick = anterior;
$('p-barra').onclick = (ev) => {
  const r = ev.currentTarget.getBoundingClientRect();
  if (audio.duration) player.seekTo(audio.duration * ((ev.clientX - r.left) / r.width));
};
audio.addEventListener('timeupdate', () => {
  if (!audio.duration) return;
  const pct = (audio.currentTime / audio.duration * 100).toFixed(2) + '%';
  $('p-progreso').style.width = pct;
  if (!$('escucha').hidden) {
    $('esc-progreso').style.width = pct;
    resaltarLetra();
  }
  pintarTiempos();
});
/* La duración se conoce cuando los metadatos están listos, antes de darle al
   play: así se ve "0:00 / 3:20" desde el primer momento. */
audio.addEventListener('loadedmetadata', pintarTiempos);
audio.addEventListener('durationchange', pintarTiempos);

function pintarTiempos() {
  const trans = fmtTiempo(audio.currentTime || 0);
  const dur = audio.duration && isFinite(audio.duration)
    ? fmtTiempo(audio.duration) : '0:00';
  const texto = trans + ' / ' + dur;
  if ($('p-tiempo')) $('p-tiempo').textContent = texto;
  if ($('esc-tiempo')) $('esc-tiempo').textContent = texto;
}

$('campo-buscar').oninput = (ev) => buscar(ev.target.value);

$('sel-idioma').onchange = async (ev) => {
  cambiarIdioma(ev.target.value);
  if (usuario) {
    usuario.pref = Object.assign({}, usuario.pref, { idioma: ev.target.value });
    await api('/api/preferencias', { pref: { idioma: ev.target.value } }).catch(() => {});
  }
  pintarTodo();
};

document.querySelectorAll('.vistas-toggle .toggle').forEach(b => {
  b.onclick = async () => {
    if (b.dataset.modo === 'descargas') {
      // El apartado Descargas es una vista temporal: no se guarda como
      // preferencia (si se guardara, la biblioteca se abriría siempre ahí).
      viendoDescargas = true;
      pintarBiblioteca();
      return;
    }
    viendoDescargas = false;
    modoVista = b.dataset.modo;
    localStorage.setItem('soundds.vista', modoVista);
    usuario.pref = Object.assign({}, usuario.pref, { vista: modoVista });
    await api('/api/preferencias', { pref: { vista: modoVista } }).catch(() => {});
    pintarBiblioteca(); pintarFavoritos();
  };
});

$('perfil-clave').onclick = () => {
  /* Campo de usuario oculto: el navegador necesita verlo para guardar la
   * contraseña en el gestor, aunque solo se rellena el formulario. */
  $('mc-usuario').value = usuario ? usuario.usuario : '';
  $('modal-clave').hidden = false;
};
$('mc-cerrar').onclick = () => { $('modal-clave').hidden = true; };
$('perfil-idioma').onclick = () => {
  $('sel-idioma').value = idioma() === 'es' ? 'ca' : 'es';
  $('sel-idioma').onchange({ target: $('sel-idioma') });
};

$('form-cambiar-clave').onsubmit = async (ev) => {
  ev.preventDefault();
  const err = $('error-clave'); err.hidden = true;
  try {
    const r = await api('/api/clave', { actual: $('mc-actual').value, nueva: $('mc-nueva').value });
    if (!r.ok) { err.textContent = r.error; err.hidden = false; return; }
    aviso(t('est.claveCambiada'));
    $('modal-clave').hidden = true;
    $('mc-actual').value = $('mc-nueva').value = '';
  } catch (e) { err.textContent = t('err.red'); err.hidden = false; }
};

$('btn-salir').onclick = async () => {
  /* Al salir se guarda el punto por el que se iba, se para la música (si no,
   * seguía sonando un rato tras cerrar sesión) y se corta el guardado
   * periódico. */
  guardarProgreso();
  await api('/api/salir', {}).catch(() => {});
  clearInterval(_guardadoT); _guardadoT = null;
  try { player.pause(); } catch (e) {}
  try { audio.pause(); } catch (e) {}
  audio.removeAttribute('src');
  audio.load();
  mostrarAcceso();
};
$('btn-perfil').onclick = async () => {
  $('config').hidden = false;
  await pintarConfigListas();
};

/* ============ IMPORTAR UNA LISTA ENTERA A UNA LISTA ============
 * Pegar un enlace, ver cuántas canciones entrarían, confirmar, y seguimiento
 * del progreso canción por canción. */
let impListaTanda = null;      // {lista, origen, datos, total, desde, anadidas, fallidas}

function abrirImportarALista(lid) {
  impListaTanda = { lista: lid, origen: 'deezer', datos: '', total: 0,
                    desde: 0, anadidas: 0, fallidas: 0 };
  $('imp-lista-datos').value = '';
  $('imp-lista-info').textContent = '';
  $('imp-lista-confirmar').hidden = true;
  $('imp-lista-progreso').hidden = true;
  $('imp-lista').hidden = false;
}

$('imp-lista-cerrar').onclick = () => { $('imp-lista').hidden = true; };

$('imp-lista-buscar').onclick = async () => {
  const origen = $('imp-lista-origen').value;
  const datos = $('imp-lista-datos').value.trim();
  if (!datos) { $('imp-lista-info').textContent = t('impLista.pegaAlgo'); return; }
  $('imp-lista-info').textContent = t('buscar.buscando');
  $('imp-lista-confirmar').hidden = true;
  let r;
  try {
    r = await api('/api/importar-a-lista',
      { lista: impListaTanda.lista, origen: origen, datos: datos });
  } catch (e) { $('imp-lista-info').textContent = t('err.red'); return; }
  if (!r.ok) {
    $('imp-lista-info').textContent = r.error || t('importar.nada');
    return;
  }
  impListaTanda.origen = origen;
  impListaTanda.datos = datos;
  impListaTanda.total = r.total;
  impListaTanda.desde = 0;
  impListaTanda.anadidas = 0;
  impListaTanda.fallidas = 0;
  const nombres = (r.canciones || []).slice(0, 3).map(c =>
    (c.titulo || '') + (c.artista ? ' — ' + c.artista : '')).join('\n');
  $('imp-lista-info').innerHTML = esc(t('impLista.encontradas') + ' ' + r.total)
    + (nombres ? '\n' + esc(nombres) : '');
  $('imp-lista-confirmar').hidden = false;
};

$('imp-lista-no').onclick = () => {
  $('imp-lista-confirmar').hidden = true;
  $('imp-lista-info').textContent = t('impLista.noAnadido');
};

$('imp-lista-si').onclick = async () => {
  $('imp-lista-confirmar').hidden = true;
  const p = $('imp-lista-progreso');
  p.hidden = false;
  const T = impListaTanda;
  p.textContent = '0 / ' + T.total + '…';
  // Se añade por tandas: cada petición identifica unas pocas canciones, así
  // la interfaz va mostrando el avance y nada se queda colgado.
  while (T.desde < T.total) {
    let r;
    try {
      r = await api('/api/importar-a-lista',
        { lista: T.lista, origen: T.origen, datos: T.datos,
          confirmar: true, desde: T.desde, cuantas: 5 });
    } catch (e) { p.textContent = t('err.red'); return; }
    if (!r.ok) { p.textContent = r.error || t('err.red'); return; }
    T.desde = r.procesadas;
    T.anadidas += r.anadidas;
    T.fallidas += (r.noEncontradas || []).length;
    p.textContent = T.desde + ' / ' + T.total + ' · '
      + t('impLista.anadidasAhora') + ' ' + T.anadidas
      + (T.fallidas ? ' · ' + t('impLista.sinEncontrar') + ' ' + T.fallidas : '');
  }
  aviso(t('listas.anadida') + ' · ' + T.anadidas);
  if (listaAbierta === T.lista) await pintarListaDetalle(T.lista);
  pintarListas();
};

/* ============ CORREO A LOS USUARIOS (desde Admin) ============
 * Plantillas listas para Novedades, caídas y reinicios, editables antes de
 * enviar. Siempre en CCO. */
const PLANTILLAS_CORREO = {
  novedades: {
    asunto: "Tenemos novedades en SoundDS",
    texto: "Hola:\n\nTenemos muy buenas noticias. Acabamos de lanzar una nueva actualización en SoundDS diseñada para que la experiencia sea aún mejor.\n\n¿Qué hay de nuevo?\n\n• [Nombre de la función]: [explicación breve en una línea de qué hace y cómo ayuda].\n\n• [Mejora adicional]: [detalle corto. Ej. Hemos rediseñado la pantalla de inicio para que sea más rápida].\n\n¿Cómo probarlo?\n\nSolo abre: https://soundds.duckdns.org en tu dispositivo. Si no ves la actualización aún, espérate un rato y vuelve a probarlo.\n\nPruébalo y cuéntanos qué te parece respondiendo a este correo.\n\nUn saludo,\nEl equipo de SoundDS"
  },
  errores: {
    asunto: "SoundDS: problemas técnicos (ya estamos en ello)",
    texto: "Hola [Nombre del usuario]:\n\nTe escribimos para informarte de que en estos momentos SoundDS está experimentando problemas técnicos que afectan al funcionamiento de la app.\n\n¿Qué estamos haciendo?\n\nNuestro equipo técnico ya ha identificado el origen del fallo y está trabajando con máxima prioridad para restablecer el servicio lo antes posible.\n\n• Estado actual: en proceso de reparación.\n\n• Tus datos: tu cuenta y toda tu información están completamente a salvo.\n\nTe volveremos a escribir en cuanto todo vuelva a funcionar con normalidad. Pedimos disculpas por las molestias ocasionadas.\n\nGracias por tu paciencia,\nEl equipo de SoundDS"
  },
  reinicios: {
    asunto: "Reinicio programado de SoundDS",
    texto: "Hola [Nombre del usuario]:\n\nTe informamos de que hoy realizaremos un reinicio rutinario en nuestros servidores para aplicar mejoras de rendimiento y estabilidad en SoundDS.\n\n¿Cómo te afectará?\n\n• Horario previsto: hoy, de [Hora inicio] a [Hora fin] ([zona horaria, ej. hora peninsular]).\n\n• Duración estimada: unos 10-15 minutos.\n\n• Impacto: es posible que experimentes una breve desconexión o que la app tarde unos segundos más en cargar durante ese intervalo.\n\nTe recomendamos guardar cualquier cambio que estés realizando unos minutos antes de la hora indicada. Pasado ese tiempo, todo volverá a funcionar con normalidad de forma automática.\n\nGracias por tu comprensión,\nEl equipo técnico de SoundDS"
  },
  libre: { asunto: "", texto: "" }
};

let cmUsuarios = [];

function abrirCorreoMasivo() {
  $('cm-a').value = 'todos';
  $('cm-plantilla').value = 'novedades';
  $('cm-asunto').value = PLANTILLAS_CORREO.novedades.asunto;
  $('cm-cuerpo').value = PLANTILLAS_CORREO.novedades.texto;
  $('cm-elegir').hidden = true;
  $('cm-estado').hidden = true;
  $('correo-masivo').hidden = false;
  cargarUsuariosCorreo();
}

async function cargarUsuariosCorreo() {
  let r;
  try { r = await api('/api/usuarios'); } catch (e) { return; }
  cmUsuarios = (r.usuarios || []).map(u => ({ id: u.id, usuario: u.usuario }));
  $('cm-lista-usuarios').innerHTML = cmUsuarios.map(u =>
    `<label class="config-compartir-fila"><input type="checkbox" data-cm-usuario="${u.id}"><span>${esc(u.usuario)}</span></label>`
  ).join('') || `<p class="ayuda">${t('config.sinUsuarios')}</p>`;
}

$('cm-cerrar').onclick = () => { $('correo-masivo').hidden = true; };
$('btn-abrir-correo-masivo').onclick = abrirCorreoMasivo;

$('cm-a').onchange = () => {
  $('cm-elegir').hidden = $('cm-a').value !== 'seleccionados';
};

$('cm-plantilla').onchange = () => {
  const p = PLANTILLAS_CORREO[$('cm-plantilla').value] || PLANTILLAS_CORREO.libre;
  $('cm-asunto').value = p.asunto;
  $('cm-cuerpo').value = p.texto;
};

$('cm-enviar').onclick = async () => {
  const a = $('cm-a').value;
  let cuerpo = { a: a, asunto: $('cm-asunto').value.trim(),
                 cuerpo: $('cm-cuerpo').value,
                 remitente: $('cm-remitente').value.trim() || 'SoundDS' };
  if (a === 'uno') {
    const marcados = Array.from(
      document.querySelectorAll('#cm-lista-usuarios input[type=checkbox]'));
    const uno = marcados.find(x => x.checked);
    if (!uno) { aviso(t('cm.eligeUno'), true); return; }
    cuerpo.usuario = cmUsuarios.find(u => u.id === uno.dataset.cmUsuario);
    cuerpo.usuario = cuerpo.usuario ? cuerpo.usuario.usuario : '';
  } else if (a === 'seleccionados') {
    const marcados = Array.from(
      document.querySelectorAll('#cm-lista-usuarios input[type=checkbox]'))
      .filter(x => x.checked).map(x => x.dataset.cmUsuario);
    if (!marcados.length) { aviso(t('cm.eligeAlguien'), true); return; }
    cuerpo.usuarios = marcados;
  }
  const estado = $('cm-estado');
  estado.hidden = false;
  estado.textContent = t('buscar.buscando');
  let r;
  try { r = await api('/api/admin/correo-masivo', cuerpo); }
  catch (e) { estado.textContent = t('err.red'); return; }
  if (r.ok) {
    estado.textContent = t('cm.enviadoA') + ' ' + r.enviados
      + (r.sinCorreo && r.sinCorreo.length
         ? ' · ' + t('cm.sinCorreo') + ' ' + r.sinCorreo.join(', ') : '');
    aviso(t('cm.enviadoA') + ' ' + r.enviados);
  } else {
    estado.textContent = r.error || t('err.red');
  }
};

/* ============ COMPARTIR MIS LISTAS, USUARIO POR USUARIO ============
 * Se hace desde la Configuración de cada uno, no desde Admin: cualquier
 * persona decide con quién comparte cada lista suya. */
let configListasCargadas = null;     // {usuarios, porLista:{id:{compartido:[]}}}

async function pintarConfigListas() {
  const caja = $('config-listas');
  if (!caja) return;
  caja.innerHTML = `<div class="vacio">${t('buscar.buscando')}</div>`;
  let listas, usuarios;
  try {
    listas = (await api('/api/listas')).listas || [];
    usuarios = (await api('/api/usuarios')).usuarios || [];
  } catch (e) { caja.innerHTML = ''; return; }

  const mias = listas.filter(l => l.usuario_id === usuario.id);
  if (!mias.length) {
    caja.innerHTML = `<div class="vacio">${t('config.sinListas')}</div>`;
    return;
  }
  if (!usuarios.length) {
    caja.innerHTML = `<div class="vacio">${t('config.sinUsuarios')}</div>`;
    return;
  }
  // El estado de compartir de cada lista, una por una
  const porLista = {};
  for (const l of mias) {
    try { porLista[l.id] = (await api('/api/lista-compartir?lista=' + l.id)).compartido || []; }
    catch (e) { porLista[l.id] = []; }
  }
  configListasCargadas = { usuarios, porLista };

  caja.innerHTML = mias.map(l => {
    const compartidos = porLista[l.id] || [];
    const filas = usuarios.map(u => {
      const c = compartidos.find(x => x.id === u.id);
      return `<label class="config-compartir-fila">
        <input type="checkbox" data-lista="${l.id}" data-usuario="${u.id}"
               ${c ? 'checked' : ''}>
        <span>${esc(u.usuario)}</span>
        ${c ? `<span class="config-compartir-edita">${c.edita ? t('config.puedeCambiar') : t('config.soloOir')}</span>` : ''}
      </label>`;
    }).join('');
    const conAlguien = compartidos.length > 0;
    return `<div class="config-lista" data-lista="${l.id}">
      <div class="config-lista-cab">
        <strong>${esc(l.nombre)}</strong>
        <span class="suave">${conAlguien ? compartidos.length + ' ' + t('config.compartidos') : t('listas.privada')}</span>
      </div>
      <div class="config-compartir">${filas}</div>
      <label class="config-compartir-editar">
        <input type="checkbox" data-editar="${l.id}" ${compartidos.some(x => x.edita) ? 'checked' : ''}>
        <span>${t('config.editarTambien')}</span>
      </label>
    </div>`;
  }).join('');

  // marcar o desmarcar un usuario: se manda la lista completa de ese momento
  caja.querySelectorAll('.config-compartir input[type=checkbox]').forEach(ch => {
    ch.onchange = async () => {
      const lid = ch.dataset.lista, uid = ch.dataset.usuario;
      const cajaLista = caja.querySelector(`.config-lista[data-lista="${lid}"]`);
      const marcados = Array.from(
        cajaLista.querySelectorAll(`input[data-usuario]`)).filter(x => x.checked)
        .map(x => x.dataset.usuario);
      const edita = cajaLista.querySelector(`input[data-editar="${lid}"]`).checked;
      const r = await api('/api/lista-compartir',
        { lista: lid, usuarios: marcados, puedeEditar: edita }).catch(() => ({ ok: false }));
      aviso(r.ok ? t('est.guardado') : t('err.red'), !r.ok);
      await pintarConfigListas();
    };
  });
  // el «pueden cambiarla» va aparte: no debe reescribir los usuarios marcados
  caja.querySelectorAll('input[data-editar]').forEach(ch => {
    ch.onchange = async () => {
      const lid = ch.dataset.editar;
      const cajaLista = caja.querySelector(`.config-lista[data-lista="${lid}"]`);
      const marcados = Array.from(
        cajaLista.querySelectorAll('input[data-usuario]')).filter(x => x.checked)
        .map(x => x.dataset.usuario);
      const r = await api('/api/lista-compartir',
        { lista: lid, usuarios: marcados, puedeEditar: ch.checked }).catch(() => ({ ok: false }));
      aviso(r.ok ? t('est.guardado') : t('err.red'), !r.ok);
    };
  });
}
$('config-cerrar').onclick = () => { $('config').hidden = true; };

/* ================= PANEL DE ADMINISTRACIÓN ================= */
$('btn-admin').onclick = async () => {
  $('admin').hidden = false;
  await cargarAdmin();
};

$('admin-cerrar').onclick = () => { $('admin').hidden = true; };

/* ---- Ayuda ---- */
$('btn-ayuda').onclick = () => { $('ayuda').hidden = false; };
$('ayuda-cerrar').onclick = () => { $('ayuda').hidden = true; };

/* Esc cierra la ventana que esté encima: en el ordenador es lo esperado y
 * en el móvil no estorba. */
document.addEventListener('keydown', (ev) => {
  if (ev.key !== 'Escape') return;
  for (const id of ['escucha', 'config', 'modal-clave', 'ayuda', 'admin', 'elegir', 'letra-editar', 'elegir-lista', 'imp-lista', 'correo-masivo']) {
    const el = $(id);
    if (el && !el.hidden) { el.hidden = true; return; }
  }
});

/* Tocar fuera de la caja también cierra, como en el resto de ventanas. */
[['ayuda', 'ayuda-cerrar'], ['admin', 'admin-cerrar'],
 ['modal-clave', 'mc-cerrar'], ['config', 'config-cerrar'], ['elegir', 'elegir-cerrar'],
 ['letra-editar', 'letra-cerrar']]
  .forEach(([capa]) => {
    const el = $(capa);
    el.addEventListener('click', (ev) => {
      if (ev.target === el) el.hidden = true;
    });
  });

document.querySelectorAll('.admin-pestanas button').forEach(b => {
  b.onclick = () => {
    document.querySelectorAll('.admin-pestanas button').forEach(x => x.classList.toggle('activo', x === b));
    document.querySelectorAll('.admin-pan').forEach(p => p.classList.toggle('activo', p.dataset.pan === b.dataset.pan));
  };
});

async function cargarAdmin() {
  const u = await api('/api/admin/usuarios').catch(() => ({ usuarios: [] }));
  const soyYo = (x) => x.usuario === usuario.usuario;
  $('admin-usuarios').innerHTML = (u.usuarios || []).map(x => `<tr>
    <td>${esc(x.usuario)}</td>
    <td>${esc(x.email || '—')}</td>
    <td>${esc(x.rol === 'admin' ? t('admin.rolAdmin') : t('admin.rolFamiliar'))}</td>
    <td><span class="etiqueta ${x.estado === 'activo' ? 'activo' : 'bloqueado'}">${esc(x.estado === 'activo' ? t('admin.estadoActivo') : t('admin.estadoBloqueado'))}</span></td>
    <td class="admin-acciones">
      ${soyYo(x) ? '' :
        `<button class="mini" data-bloq="${esc(x.usuario)}">${x.estado === 'activo' ? t('admin.bloquear') : t('admin.activar')}</button>`}
      ${soyYo(x) ? '' :
        `<button class="mini" data-editar="${esc(x.usuario)}" data-correo="${esc(x.email || '')}" data-rol="${esc(x.rol)}" title="${t('admin.editar')}" aria-label="${t('admin.editar')}">✎</button>`}
      ${soyYo(x) ? '' :
        `<button class="mini" data-clave="${esc(x.usuario)}" title="${t('admin.nuevaClave')}" aria-label="${t('admin.nuevaClave')}">🔑</button>`}
      ${soyYo(x) ? '' :
        `<button class="mini peligro" data-borrar="${esc(x.usuario)}" title="${t('admin.borrarUsuario')}" aria-label="${t('admin.borrarUsuario')}">🗑</button>`}
    </td>
  </tr>`).join('');

  $('admin-usuarios').querySelectorAll('[data-bloq]').forEach(b => {
    b.onclick = async () => {
      await api('/api/admin/usuario-estado', { usuario: b.dataset.bloq }).catch(() => {});
      await cargarAdmin();
    };
  });
  /* Editar correo y rol de una cuenta.
     El correo se guarda SOLO y en cuanto se confirma: antes había que pasar
     también por el prompt del rol y, si se cancelaba, el correo se perdía. */
  $('admin-usuarios').querySelectorAll('[data-editar]').forEach(b => {
    b.onclick = async () => {
      const usuario = b.dataset.editar;
      const correo = window.prompt(t('admin.correoUsuario'), b.dataset.correo || '');
      if (correo === null) return;              // cancelado: no se toca nada
      if (correo.trim() !== (b.dataset.correo || '').trim()) {
        const r = await api('/api/admin/usuario-editar',
          { usuario: usuario, email: correo.trim() }).catch(() => ({ ok: false }));
        if (!r.ok) { aviso(r.error || t('err.red'), true); return; }
        aviso(t('est.guardado'));
      }
      // El rol es otro cambio aparte: cancelarlo aquí ya no deshace el correo.
      const rol = window.prompt(t('admin.rolUsuario') + ' (' + t('admin.rolAdmin')
        + ' / ' + t('admin.rolFamiliar') + ')', b.dataset.rol || 'familiar');
      if (rol === null || !rol.trim()) { await cargarAdmin(); return; }
      const r2 = await api('/api/admin/usuario-editar',
        { usuario: usuario, rol: rol.trim().toLowerCase() }).catch(() => ({ ok: false }));
      if (!r2.ok) aviso(r2.error || t('err.red'), true);
      await cargarAdmin();
    };
  });
  /* Restablecer la clave: se genera en el servidor y se ve UNA sola vez. */
  $('admin-usuarios').querySelectorAll('[data-clave]').forEach(b => {
    b.onclick = async () => {
      if (!window.confirm(t('admin.confirmarClave'))) return;
      const r = await api('/api/admin/usuario-clave', { usuario: b.dataset.clave })
        .catch(() => ({ ok: false }));
      if (r.ok) {
        window.alert(t('admin.claveGenerada') + '\n\n' + b.dataset.clave + '\n' + r.clave_inicial);
        aviso(r.correo_enviado ? t('admin.claveEnviada') : t('admin.claveGenerada'));
      } else aviso(t('err.red'), true);
      await cargarAdmin();
    };
  });
  /* Borrar una cuenta: se van sus favoritos, historial y listas. */
  $('admin-usuarios').querySelectorAll('[data-borrar]').forEach(b => {
    b.onclick = async () => {
      if (!window.confirm(t('admin.confirmarBorrado'))) return;
      const r = await api('/api/admin/usuario-borrar', { usuario: b.dataset.borrar })
        .catch(() => ({ ok: false }));
      aviso(r.ok ? t('admin.usuarioBorrado') : t('err.red'), !r.ok);
      await cargarAdmin();
    };
  });
  const c = await api('/api/admin/smtp').catch(() => ({}));
  if (c.host !== undefined) {
    $('smtp-host').value = c.host || '';
    $('smtp-puerto').value = c.puerto || 587;
    $('smtp-usuario').value = c.usuario || '';
    $('smtp-estado').textContent = c.host ? t('admin.smtpConfigurado') : t('admin.smtpSinConfigurar');
  }
  const cfg = await api('/api/admin/config').catch(() => ({}));
  if (cfg.cfg) $('admin-letras').checked = !!cfg.cfg.letras_internet;
  // panel de novedades
  try {
    const nov = await api('/api/admin/novedades', {});
    if (nov.cfg) {
      $('nov-activas').checked = !!nov.cfg.novedades_activas;
      $('nov-segundos').value = nov.cfg.novedades_segundos || 10;
      const actual = (nov.cfg.novedades || {})[usuario.version || ''];
      if (actual) {
        const lineas = [];
        for (const [k, v] of Object.entries({ Mejoras: actual.mejoras, Funciones: actual.funciones, Correcciones: actual.correcciones })) {
          (v || []).forEach(x => lineas.push(k + ': ' + x));
        }
        $('nov-contenido').value = lineas.join('\n');
      }
      const historial = Object.entries(nov.cfg.novedades || {}).sort((a, b) => b[0].localeCompare(a[0]));
      $('nov-historial').innerHTML = historial.map(([v, c]) =>
        `<div class="nov-version"><h4>${esc(v)}</h4>` +
        (Object.keys(c).length ? Object.entries(c).map(([k, arr]) =>
          `<p class="nov-etiqueta">${esc(k)}</p><ul>${(arr||[]).map(x => `<li>${esc(x)}</li>`).join('')}</ul>`).join('') : '') +
        `</div>`).join('') || `<p class="suave">—</p>`;
    }
  } catch (e) {}

$('nov-guardar').onclick = async () => {
  const texto = $('nov-contenido').value || '';
  const contenido = { Mejoras: [], Funciones: [], Correcciones: [] };
  let clave = null;
  for (const linea of texto.split('\n')) {
    const l = linea.trim();
    if (!l) continue;
    const m = l.match(/^(Mejoras|Funciones|Correcciones):\s*(.*)$/i);
    if (m) { clave = m[1]; contenido[clave].push(m[2]); }
    else if (clave) contenido[clave].push(l);
  }
  const r = await api('/api/admin/novedades', {
    novedades_activas: $('nov-activas').checked,
    novedades_segundos: +$('nov-segundos').value || 10,
    novedades: Object.assign({}, (await api('/api/admin/novedades', {})).cfg.novedades || {},
      { [usuario.version || '']: { mejoras: contenido.Mejoras, funciones: contenido.Funciones, correcciones: contenido.Correcciones } })
  }).catch(() => ({ ok: false }));
  $('nov-estado').textContent = r.ok ? t('est.guardado') : t('err.red');
  await cargarAdmin();
}
}

$('admin-letras').onchange = async (ev) => {
  await api('/api/admin/config', { letras_internet: ev.target.checked }).catch(() => {});
  aviso(t('est.guardado'));
};

$('form-nuevo-usuario').onsubmit = async (ev) => {
  ev.preventDefault();
  const r = await api('/api/admin/crear-usuario', {
    usuario: $('nu-usuario').value, email: $('nu-correo').value,
    rol: $('nu-rol').value, clave: $('nu-clave').value
  }).catch(() => ({ ok: false }));
  if (r.ok) {
    aviso(r.clave_puesta
      ? t('admin.usuarioCreadoClave')
      : t('admin.usuarioCreado'));
  } else {
    aviso(r.error || t('admin.usuarioNoCreado'), true);
  }
  if (r.ok) {
    $('nu-usuario').value = $('nu-correo').value = $('nu-clave').value = '';
    await cargarAdmin();
  }
};

$('form-smtp').onsubmit = async (ev) => {
  ev.preventDefault();
  await api('/api/admin/smtp', {
    host: $('smtp-host').value, puerto: $('smtp-puerto').value,
    usuario: $('smtp-usuario').value, clave: $('smtp-clave').value
  }).catch(() => {});
  aviso(t('est.guardado'));
  $('smtp-clave').value = '';
};

$('admin-resembrar').onclick = async () => {
  await api('/api/admin/resembrar', {}).catch(() => {});
  await pintarTodo();
  aviso(t('est.guardado'));
};

$('admin-probar-correo').onclick = async () => {
  const r = await api('/api/admin/probar-correo', {}).catch(() => ({ ok: false }));
  aviso(r.ok ? t('admin.correoPruebaOk') : t('admin.correoPruebaMal'), !r.ok);
};

/* ================= VISTA DE ESCUCHA ================= */
/* Tres formas de mirar lo que suena: carátula, ecualizador con el sonido real
 * y karaoke con la letra sincronizada. Se abre tocando la carátula o el
 * título del reproductor. */

let escModo = 'caratula';
let letraLineas = null;    // [{t, texto}] cuando la letra trae tiempos
let letraPlana = null;     // líneas sin tiempos
let audioCtx = null, analizador = null, freq = null, rafEsc = 0;

function abrirEscucha() {
  if (estado.indice < 0) { aviso(t('est.vacio'), true); return; }
  $('escucha').hidden = false;
  actualizarEscucha(biblioteca[estado.indice]);
  if (escModo === 'ecualizador') arrancarEcualizador();
}

function cerrarEscucha() {
  $('escucha').hidden = true;
  pararEcualizador();
}

function actualizarEscucha(c) {
  if (!c) return;
  $('esc-titulo').textContent = c.titulo;
  $('esc-artista').textContent = [c.artista, c.album].filter(Boolean).join(' · ');
  const img = $('esc-caratula');
  img.onerror = () => { img.onerror = null; img.src = SIN_CARATULA; };
  img.src = portada(c);
  cargarLetra(c);
  pintarEscucha();
}

function pintarEscucha() {
  $('esc-play').textContent = player.state === SoundDSState.PLAYING ? '⏸' : '▶';
  if (audio.duration) {
    $('esc-progreso').style.width =
      (audio.currentTime / audio.duration * 100).toFixed(2) + '%';
  }
}

function cambiarModoEscucha(m) {
  escModo = m;
  document.querySelectorAll('.esc-modos button').forEach(b =>
    b.classList.toggle('activo', b.dataset.modo === m));
  document.querySelectorAll('.esc-panel').forEach(p =>
    p.classList.toggle('activo', p.dataset.modo === m));
  if (m === 'ecualizador') arrancarEcualizador();
  else pararEcualizador();
  if (m === 'karaoke') resaltarLetra();
}

/* ---- ecualizador: lee el espectro real del audio ---- */
function arrancarEcualizador() {
  const cv = $('esc-canvas');
  if (!cv) return;
  try {
    if (!audioCtx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (AC) {
        audioCtx = new AC();
        /* createMediaElementSource redirige el sonido por el grafo de Web
         * Audio: a partir de aquí el analizador ve el audio de verdad. */
        const fuente = audioCtx.createMediaElementSource(audio);
        analizador = audioCtx.createAnalyser();
        analizador.fftSize = 128;
        analizador.smoothingTimeConstant = 0.78;
        fuente.connect(analizador);
        analizador.connect(audioCtx.destination);
        freq = new Uint8Array(analizador.frequencyBinCount);
      }
    }
    /* Si el contexto queda suspendido, el audio no suena: se reanuda ya. */
    if (audioCtx && audioCtx.state === 'suspended') audioCtx.resume();
  } catch (e) {
    console.warn('[SoundDS] analizador no disponible:', e);
    analizador = null;
  }

  cancelAnimationFrame(rafEsc);
  const ctx = cv.getContext('2d');
  const dibuja = () => {
    const dpr = window.devicePixelRatio || 1;
    const w = cv.clientWidth || 320;
    const h = Math.max(150, Math.round(w * 0.53));
    if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) {
      cv.width = Math.round(w * dpr);
      cv.height = Math.round(h * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    if (analizador) analizador.getByteFrequencyData(freq);
    const n = analizador ? freq.length : 40;
    const br = w / n;
    for (let i = 0; i < n; i++) {
      const v = analizador ? freq[i] / 255 : 0.05;
      const bh = Math.max(4, v * (h - 26));
      const bw = br * 0.62;
      const x = i * br + (br - bw) / 2;
      const y = h - 13 - bh;
      const g = ctx.createLinearGradient(0, y, 0, h - 13);
      g.addColorStop(0, '#1fd6b0');
      g.addColorStop(1, 'rgba(31,214,176,.22)');
      ctx.fillStyle = g;
      if (ctx.roundRect) {
        ctx.beginPath();
        ctx.roundRect(x, y, bw, bh, Math.min(bw / 2, 5));
        ctx.fill();
      } else {
        ctx.fillRect(x, y, bw, bh);
      }
    }
    rafEsc = requestAnimationFrame(dibuja);
  };
  dibuja();
}

function pararEcualizador() {
  if (rafEsc) cancelAnimationFrame(rafEsc);
  rafEsc = 0;
  /* audioCtx NO se cierra: cerrarlo cortaría el sonido de la pista. */
}

/* ---- karaoke ---- */
function parseLRC(txt) {
  const out = [];
  txt.split(/\r?\n/).forEach(linea => {
    const marcas = [...linea.matchAll(/\[(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?\]/g)];
    const texto = linea.replace(/\[[^\]]*\]/g, '').trim();
    if (!marcas.length || !texto) return;
    marcas.forEach(m => out.push({
      t: (+m[1]) * 60 + (+m[2]) + (m[3] ? Number('0.' + m[3]) : 0),
      texto
    }));
  });
  return out.sort((a, b) => a.t - b.t);
}

async function cargarLetra(c) {
  const caja = $('esc-letra');
  const nota = $('esc-letra-nota');
  const pedida = c.id;                 // por si se cambia de canción mientras llega
  letraLineas = null;
  letraPlana = null;
  caja.innerHTML = `<p class="ayuda">${esc(t('esc.cargando'))}</p>`;
  nota.textContent = '';

  let r;
  try {
    r = await api('/api/letra?cancion=' + encodeURIComponent(pedida));
  } catch (e) {
    caja.innerHTML = `<div class="vacio">${esc(t('esc.sinRed'))}</div>`;
    return;
  }
  // Si mientras cargaba se ha cambiado de canción, esta letra ya no vale.
  const actual = biblioteca[estado.indice] || (estado.cola && estado.cola[estado.indice]);
  if (!actual || (actual.id !== pedida)) return;
  if (!r.letra) {
    caja.innerHTML = `<div class="vacio">${esc(t('esc.sinLetra'))}</div>`;
    return;
  }
  const lineas = parseLRC(r.letra);
  if (lineas.length) {
    letraLineas = lineas;
    caja.innerHTML = lineas.map(l => `<p>${esc(l.texto)}</p>`).join('');
  } else {
    letraPlana = r.letra.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
    caja.innerHTML = letraPlana.map(s => `<p>${esc(s)}</p>`).join('');
    nota.textContent = t('esc.letraSinTiempos');
  }
  if (r.ejemplo) nota.textContent = t('esc.letraEjemplo');
  else if (r.origen === 'internet') nota.textContent = t('esc.letraInternetRevisar');
  else if (r.origen === 'local' && !nota.textContent) nota.textContent = t('esc.letraLocal');
  if (escModo === 'karaoke') resaltarLetra();
}

function resaltarLetra() {
  if (!letraLineas || $('escucha').hidden || escModo !== 'karaoke') return;
  const ahora = audio.currentTime;
  let idx = -1;
  for (let i = 0; i < letraLineas.length; i++) {
    if (letraLineas[i].t <= ahora + 0.05) idx = i; else break;
  }
  const caja = $('esc-letra');
  const ps = caja.children;
  for (let i = 0; i < ps.length; i++) {
    const on = i === idx;
    if (ps[i].classList.contains('on') !== on) {
      ps[i].classList.toggle('on', on);
      ps[i].classList.toggle('pasada', i < idx);
    }
  }
  if (idx >= 0 && ps[idx]) {
    const p = ps[idx];
    const destino = p.offsetTop - caja.clientHeight / 2 + p.clientHeight / 2;
    if (Math.abs(caja.scrollTop - destino) > 6) caja.scrollTop = destino;
  }
}

/* ---- abrir y controles ---- */
$('p-caratula').onclick = abrirEscucha;
$('p-texto').onclick = abrirEscucha;
$('esc-cerrar').onclick = cerrarEscucha;
$('esc-descarga').onclick = () => {
  const c = biblioteca[estado.indice] || (estado.cola && estado.cola[estado.indice]);
  if (c) descargarOffline(c, $('esc-descarga'));
};
$('esc-play').onclick = () => {
  if (player.state === SoundDSState.PLAYING) pausarYGuardar(); else player.resume();
};
$('esc-siguiente').onclick = siguiente;
$('esc-prior').onclick = anterior;
$('esc-barra').onclick = (ev) => {
  const r = ev.currentTarget.getBoundingClientRect();
  if (audio.duration) player.seekTo(audio.duration * ((ev.clientX - r.left) / r.width));
};
document.querySelectorAll('.esc-modos button').forEach(b => {
  b.onclick = () => cambiarModoEscucha(b.dataset.modo);
});

/* Las pestañas se quedan, pero también se cambia tocando la carátula o el
 * ecualizador: hace falta menos precisión y se descubre solo. */
const ORDEN_MODO = ['caratula', 'ecualizador', 'karaoke'];
function siguienteModoEscucha() {
  const i = ORDEN_MODO.indexOf(escModo);
  cambiarModoEscucha(ORDEN_MODO[(i + 1) % ORDEN_MODO.length]);
}
$('esc-caratula').onclick = siguienteModoEscucha;
$('esc-canvas').onclick = siguienteModoEscucha;

/* En el karaoke, tocar una línea lleva la canción justo a ese punto. */
$('esc-letra').addEventListener('click', (ev) => {
  const p = ev.target.closest('p');
  if (!p || !letraLineas) return;
  const i = [...$('esc-letra').children].indexOf(p);
  if (i >= 0 && letraLineas[i]) player.seekTo(letraLineas[i].t);
});

/* …y tocar el FONDO del karaoke (fuera del texto) cambia de vista, igual que
 * la carátula y el ecualizador. Así el texto salta y a la vez se puede pasar
 * de vista sin ir a las pestañas de arriba. */
document.querySelector('.esc-panel[data-modo="karaoke"]').addEventListener('click', (ev) => {
  if (ev.target.closest('p') || ev.target.closest('button')) return;
  if (escModo === 'karaoke') siguienteModoEscucha();
});

/* El contexto de audio puede quedar suspendido tras bloquear la pantalla:
 * cualquier toque lo vuelve a reanudar, o la pista dejaría de sonar. */
document.addEventListener('pointerdown', () => {
  if (audioCtx && audioCtx.state === 'suspended') audioCtx.resume();
});

/* ================= ARRANQUE ================= */
refrescarDescargas().catch(() => {});
aplicarTextos();
comprobarSesion();