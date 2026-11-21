/* SoundDS — aplicación musical familiar.
 *
 * El reproductor NO se reescribe: se usa la máquina de estados validada del
 * laboratorio (lab/SoundDSPlayer.js). Este fichero solo la conecta con la
 * interfaz, el acceso de usuarios y el panel de administración.
 */

/* Los imports llevan `?v=__VERSION__`: el servidor sustituye ese hueco por
 * la versión que está corriendo al servir app.js. Así, al actualizarse, el
 * navegador pide i18n.js (y el resto) con la URL NUEVA y no se queda con un
 * módulo de una versión anterior guardado en caché: era la causa de los
 * textos sin traducir en «Escribir a los usuarios» y en Configuración. */
import { SoundDSPlayer, SoundDSState } from '../lab/SoundDSPlayer.js?v=__VERSION__';
import { t, idioma, cambiarIdioma, aplicarTextos } from './i18n.js?v=__VERSION__';
import * as offline from './offline.js?v=__VERSION__';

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
  $('nav-admin').hidden = usuario.rol !== 'admin';
  if ($('perfil-experiencia')) {
    $('perfil-experiencia').value =
      (usuario.pref && usuario.pref.experience_registro === false) ? '0' : '1';
  }
  if ($('perfil-captura')) {
    $('perfil-captura').value =
      (usuario.pref && usuario.pref.captura_musica === false) ? '0' : '1';
  }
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
  experienceEstado();
}

/* ================= EXPERIENCE (fase 1) =================
 * Actividades y ambientes. Elegir una:
 *   · se marca visualmente,
 *   · se guarda en el servidor (cuándo empieza y cuándo acaba, por cuenta),
 *   · las canciones que suenen mientras tanto quedan asociadas a ella
 *     (eventos de escucha), que es lo que hará falta en la fase 2.
 * Nada de esto se comparte: cada cuenta ve lo suyo.
 */
const ACTIVIDADES = [
  { id: 'estudio',       foto: 'img/experience/estudio.jpg' },
  { id: 'deporte',       foto: 'img/experience/deporte.jpg' },
  { id: 'viaje',         foto: 'img/experience/viaje.jpg' },
  { id: 'relax',         foto: 'img/experience/relax.jpg' },
  { id: 'fiesta',        foto: 'img/experience/fiesta.jpg' },
  { id: 'concentracion', foto: 'img/experience/concentracion.jpg' },
];

let actividadActiva = null;      // la que está elegida ahora
let actividadDesde = null;       // cuándo empezó (texto del servidor)
let experienciaRegistro = true;  // ¿guarda datos esta cuenta?
let capturaMusica = true;        // ¿registra actividad musical general?
let _ultimaCancion = null;       // para el evento de «repetición»
let _ultimaCancionCuando = 0;

function actNombre(id) { return t('experience.act.' + id); }
function actTexto(id) { return t('experience.act.' + id + '.texto'); }

async function experienceEstado() {
  try {
    const r = await api('/api/experience/estado');
    experienciaRegistro = r.registro !== false;
    actividadActiva = r.actividad || null;
    actividadDesde = r.desde || null;
  } catch (e) { /* sin red: se ve la rejilla igual */ }
  // La captura general se lee de las preferencias del usuario (ya cargadas).
  capturaMusica = !(usuario.pref && usuario.pref.captura_musica === false);
  pintarExperience();
}

function pintarExperience() {
  const rejilla = $('experience-rejilla');
  rejilla.innerHTML = ACTIVIDADES.map(a => `
    <button class="act-boton ${actividadActiva === a.id ? 'activa' : ''}"
            data-act="${a.id}" aria-pressed="${actividadActiva === a.id}">
      <img src="${a.foto}" alt="${esc(actNombre(a.id))}" loading="lazy">
      <span class="act-nombre">${esc(actNombre(a.id))}</span>
      <span class="act-texto">${esc(actTexto(a.id))}</span>
    </button>`).join('');
  rejilla.querySelectorAll('[data-act]').forEach(b => {
    b.onclick = () => elegirActividad(b.dataset.act);
  });
  // la barra de «estás en…»
  const caja = $('experience-activa');
  if (actividadActiva) {
    caja.hidden = false;
    $('experience-activa-nombre').textContent = actNombre(actividadActiva);
    $('experience-activa-tiempo').textContent = actividadDesde || '';
  } else {
    caja.hidden = true;
  }
  // y el reproductor lo dice también, para que se vea desde cualquier pestaña
  const pintaPlayerAct = () => {
    const et = document.getElementById('player-actividad');
    if (!et) return;
    et.textContent = actividadActiva ? actNombre(actividadActiva) : '';
    et.hidden = !actividadActiva;
  };
  pintaPlayerAct();
  pintarResumenExperience();
  pintarAjustes();
}

async function elegirActividad(id) {
  if (actividadActiva === id) { await terminarActividad(); return; }
  if (!experienciaRegistro) { aviso(t('experience.sinRegistro'), true); return; }
  let r;
  try { r = await api('/api/experience/actividad', { actividad: id }); }
  catch (e) { aviso(t('err.red'), true); return; }
  if (!r.ok) { aviso(r.error || t('err.red'), true); return; }
  actividadActiva = id;
  actividadDesde = r.cuando;
  aviso(t('experience.elegida') + ' ' + actNombre(id));
  pintarExperience();
  // empieza a sonar ya, con lo tuyo: la actividad es para escuchar música
  if (audio.paused) experienceEscuchar();
}

async function terminarActividad() {
  try { await api('/api/experience/fin', {}); } catch (e) {}
  actividadActiva = null; actividadDesde = null;
  aviso(t('experience.terminada'));
  pintarExperience();
}

/* «Escuchar ahora»: tu música, en orden al azar, sin salir del reproductor. */
async function experienceEscuchar() {
  let r;
  try { r = await api('/api/azar', {}); } catch (e) { return; }
  if (!r.ok || !r.canciones.length) { aviso(t('tumusica.vacioHistorial'), true); return; }
  estado.cola = r.canciones;
  estado.indice = 0;
  sonarFicha(estado.cola[0]);
  pintarSiguiente();
}

async function pintarResumenExperience() {
  const caja = $('experience-resumen');
  let r;
  try { r = await api('/api/experience/estado'); } catch (e) { return; }
  const mins = r.minutos_por_actividad || {};
  const claves = Object.keys(mins).filter(k => mins[k] > 0);
  if (!claves.length) {
    caja.innerHTML = `<p class="ayuda">${t('experience.sinDatos')}</p>`;
    return;
  }
  // Ordenado de más a menos. Se dice «minutos escuchados con X activado»:
  // lo que se puede demostrar, no lo que suponemos.
  claves.sort((a, b) => mins[b] - mins[a]);
  caja.innerHTML = claves.map(k => {
    const nombre = t('experience.act.' + k) || k;
    const minsTxt = mins[k] < 1 ? '<1' : Math.round(mins[k]);
    return `<div class="exp-fila">
      <span class="exp-nombre">${esc(nombre)}</span>
      <span class="exp-barra"><i style="width:${Math.min(100, mins[k] / (mins[claves[0]] || 1) * 100)}%"></i></span>
      <span class="exp-min">${minsTxt} min</span>
    </div>`;
  }).join('');
}

/* ================= RESUMEN MUSICAL INDIVIDUAL (fase 3) =================
 * Vista personal: memoria musical, resumen mensual/anual, ADN musical.
 * Solo usa datos de esta cuenta; nunca expone búsquedas privadas. */
let resumenVista = 'mes';   // 'mes' | 'anio'

async function pintarResumenMusical() {
  const caja = $('resumen-cards-mes');
  const cajaAnio = $('resumen-cards-anio');
  const topMes = $('resumen-top-mes');
  const topAnio = $('resumen-top-anio');
  const artMes = $('resumen-top-artistas-mes');
  const compMes = $('resumen-comportamiento-mes');
  const actMes = $('resumen-actividades-mes');
  const evoAnio = $('resumen-evolucion-anio');
  const adn = $('resumen-adn-body');

  let r;
  try { r = await api('/api/musica/memoria'); } catch (e) {
    [caja, cajaAnio, topMes, topAnio, artMes, compMes, actMes, evoAnio, adn].forEach(c => {
      if (c) c.innerHTML = `<p class="ayuda">${t('est.error')}</p>`;
    });
    return;
  }
  if (!r.ok) {
    [caja, cajaAnio, topMes, topAnio, artMes, compMes, actMes, evoAnio, adn].forEach(c => {
      if (c) c.innerHTML = `<p class="ayuda">${r.error || t('est.error')}</p>`;
    });
    return;
  }
  const mem = r.memoria || {};

  // tarjetas de métricas globales (iguales para mes y año)
  pintarResumenCards(caja, mem.resumen);
  pintarResumenCards(cajaAnio, mem.resumen);

  if (resumenVista === 'mes') {
    $('resumen-mensual').hidden = false;
    $('resumen-anual').hidden = true;
    pintarTopCanciones(topMes, mem.canciones.slice(0, 10), true);
    pintarTopArtistas(artMes, mem.afinidades.artista, 10);
    pintarComportamiento(compMes, mem.comportamiento);
    pintarActividades(actMes, mem.actividad);
  } else {
    $('resumen-mensual').hidden = true;
    $('resumen-anual').hidden = false;
    const anio = mem.evolucion && mem.evolucion.length ? mem.evolucion[mem.evolucion.length - 1].mes.slice(0, 4) : '';
    const evolucion = mem.evolucion.filter(e => e.mes.startsWith(anio));
    pintarTopCanciones(topAnio, mem.canciones.slice(0, 20), false);
    pintarEvolucion(evoAnio, evolucion);
  }

  pintarADN(adn, mem);
  resumenConectarBotones();
}

// Tarjetas de métricas resumen (totales, minutos, canciones, descubrimientos…)
function pintarResumenCards(caja, res) {
  if (!caja) return;
  const cards = [
    { clave: 'total_minutos', etiqueta: t('resumen.titulo').split(' ')[0], sufijo: ' min', valor: (res && res.total_minutos !== undefined) ? res.total_minutos : 0 },
    { clave: 'canciones_distintas', etiqueta: 'Canciones distintas', sufijo: '', valor: (res && res.canciones_distintas !== undefined) ? res.canciones_distintas : 0 },
    { clave: 'completas', etiqueta: 'Completas', sufijo: '', valor: (res && res.completas !== undefined) ? res.completas : 0 },
    { clave: 'descubrimientos', etiqueta: 'Descubrimientos', sufijo: '', valor: (res && res.descubrimientos !== undefined) ? res.descubrimientos : 0 },
  ];
  caja.innerHTML = cards.map(c => `
    <div class="resumen-card">
      <div class="resumen-card-valor">${c.valor}${c.sufijo}</div>
      <div class="resumen-card-etiqueta">${esc(c.etiqueta)}</div>
    </div>`).join('');
}

// Top canciones con carátula
function pintarTopCanciones(caja, canciones, conPosicion) {
  if (!caja) return;
  if (!canciones || !canciones.length) {
    caja.innerHTML = `<p class="ayuda">${t('tumusica.vacioHistorial')}</p>`;
    return;
  }
  caja.innerHTML = canciones.map((c, i) => {
    const pos = conPosicion ? (i + 1) : '';
    return `<div class="resumen-fila">
      <div class="resumen-pos">${pos}</div>
      <img class="resumen-caratula" src="${portada(c)}" alt="" ${FALLA_CARATULA} loading="lazy">
      <div class="resumen-info">
        <div class="resumen-titulo">${esc(c.titulo || '')}</div>
        <div class="resumen-artista">${esc(c.artista || '')} — ${esc(c.album || '')}</div>
      </div>
      <div class="resumen-dato">${c.veces} · ${Math.round(c.segundos || 0)} s</div>
    </div>`;
  }).join('');
}

// Top artistas / géneros (afinidades normalizadas 0..1)
function pintarTopArtistas(caja, afinidades, limite) {
  if (!caja) return;
  const pares = Object.entries(afinidades || {}).slice(0, limite);
  if (!pares.length) {
    caja.innerHTML = `<p class="ayuda">—</p>`;
    return;
  }
  caja.innerHTML = pares.map(([nombre, peso]) => `
    <div class="resumen-fila">
      <div class="resumen-pos"></div>
      <div class="resumen-info">
        <div class="resumen-titulo">${esc(nombre)}</div>
        <div class="resumen-artista">afinidad ${Math.round(peso * 100)} %</div>
      </div>
      <div class="resumen-dato">${Math.round(peso * 100)} %</div>
    </div>`).join('');
}

// Comportamiento de escucha
function pintarComportamiento(caja, comp) {
  if (!caja) return;
  const filas = [];
  if (comp.completas) filas.push(['Escuchas completas', comp.completas]);
  if (comp.repeticiones) filas.push(['Repeticiones', comp.repeticiones]);
  if (comp.saltos) filas.push(['Saltos tempranos', comp.saltos]);
  if (!filas.length) {
    caja.innerHTML = `<p class="ayuda">Sin datos de comportamiento todavía.</p>`;
    return;
  }
  caja.innerHTML = filas.map(([etiqueta, valor]) => `
    <div class="resumen-card">
      <div class="resumen-card-valor">${valor}</div>
      <div class="resumen-card-etiqueta">${esc(etiqueta)}</div>
    </div>`).join('');
}

// Actividades de Experience
function pintarActividades(caja, actividad) {
  if (!caja) return;
  const filas = (actividad || []).slice(0, 6);
  if (!filas.length) {
    caja.innerHTML = `<p class="ayuda">${t('experience.sinDatos')}</p>`;
    return;
  }
  caja.innerHTML = filas.map(a => `
    <div class="resumen-fila">
      <div class="resumen-pos"></div>
      <div class="resumen-info">
        <div class="resumen-titulo">${esc(t('experience.act.' + a.actividad) || a.actividad)}</div>
        <div class="resumen-artista">${a.reproducciones} escuchas · ${Math.round(a.segundos || 0)} s</div>
      </div>
      <div class="resumen-dato">${Math.round((a.segundos || 0) / 60)} min</div>
    </div>`).join('');
}

// Evolución mensual del año
function pintarEvolucion(caja, evolucion) {
  if (!caja) return;
  if (!evolucion || !evolucion.length) {
    caja.innerHTML = `<p class="ayuda">—</p>`;
    return;
  }
  caja.innerHTML = evolucion.map(e => `
    <div class="resumen-fila">
      <div class="resumen-pos"></div>
      <div class="resumen-info">
        <div class="resumen-titulo">${e.mes.slice(5, 7)}/${e.mes.slice(0, 4)}</div>
        <div class="resumen-artista">${e.reproducciones} escuchas · ${Math.round(e.segundos || 0)} s</div>
      </div>
      <div class="resumen-dato">${Math.round((e.segundos || 0) / 60)} min</div>
    </div>`).join('');
}

// ADN musical: géneros, décadas, álbumes más fuertes
function pintarADN(caja, mem) {
  if (!caja) return;
  const afin = mem.afinidades || {};
  const bloques = [
    { clave: 'genero', etiqueta: 'Géneros' },
    { clave: 'decada', etiqueta: 'Décadas' },
    { clave: 'album', etiqueta: 'Álbumes' },
  ];
  let html = '';
  bloques.forEach(b => {
    const pares = Object.entries(afin[b.clave] || {}).slice(0, 4);
    html += `<div class="adn-bloque">
      <div class="adn-tit">${b.etiqueta}</div>
      ${pares.map(([n, p]) => `<div class="adn-item"><span>${esc(n)}</span><span>${Math.round(p * 100)} %</span></div>`).join('') || '<div class="adn-vacío">—</div>'}
    </div>`;
  });
  caja.innerHTML = html;
}

// Selector de periodo y reinicio de memoria
function resumenConectarBotones() {
  const mes = $('resumen-mes');
  const anio = $('resumen-anio');
  const reiniciar = $('resumen-reiniciar');
  if (mes) mes.onclick = () => { resumenVista = 'mes'; pintarResumenMusical(); };
  if (anio) anio.onclick = () => { resumenVista = 'anio'; pintarResumenMusical(); };
  if (reiniciar) reiniciar.onclick = async () => {
    if (!confirm(t('resumen.reiniciar') + '?')) return;
    try {
      const r = await api('/api/musica/memoria-reiniciar', { confirmar: true });
      if (r.ok) { aviso('Memoria reiniciada'); pintarResumenMusical(); }
      else aviso(r.error || t('est.error'), true);
    } catch (e) { aviso(t('est.error'), true); }
  };
}

/* ---- eventos del reproductor ----
 * Se manda un evento cuando una canción empieza y otro cuando se cierra
 * (acaba, se cambia o se repite). El tiempo escuchado se calcula de la
 * diferencia entre las dos posiciones: nunca se inventa. */
function experienceEvento(tipo, cancion, segundos) {
  if (!experienciaRegistro || !cancion) return;
  api('/api/experience/evento', { tipo: tipo, cancion: cancion,
                                  segundos: Math.round(segundos || 0) }).catch(() => {});
}

/* Cierra el evento de la canción que está sonando: se llama JUSTO antes de
   poner otra. Menos de 5 segundos no es escucha que se pueda contar, así que
   no se manda nada (mejor faltar que inventar). */
function experienceCerrar(tipo) {
  if (!experienciaRegistro) return;
  const c = cancionSonando();
  if (!c || !c.id) return;
  let seg = audio.currentTime;
  if (audio.duration && Math.abs(seg - audio.duration) < 2) seg = audio.duration;
  if (seg < 5) return;
  experienceEvento(tipo, c.id, seg);
}

/* ---- captura musical general (fuera de Experience) ----
 * Registra cada reproducción con su origen, con o sin actividad Experience
 * activa. Siempre respeta capturaMusica (preferencia del usuario).
 * El endpoint detallado /api/musica/evento guarda también duración,
 * porcentaje, dispositivo y sesión para la memoria musical (fase 3). */

function musicaEvento(tipo, cancion, segundos, origen) {
  if (!capturaMusica || !cancion) return;
  api('/api/musica/captura', { tipo: tipo, cancion: cancion,
                               segundos: Math.round(segundos || 0),
                               origen: origen || 'desconocido' }).catch(() => {});
  musicaEventoDetallado(tipo, cancion, segundos, origen);
}

/* Evento detallado para la memoria musical individual (fase 3).
 * Guarda duración, porcentaje, dispositivo y sesión si el reproductor
 * está disponible. No falla silenciosamente si falta algún dato. */
function musicaEventoDetallado(tipo, cancion, segundos, origen) {
  if (!capturaMusica || !cancion) return;
  let duracion = null, porcentaje = null;
  if (typeof audio !== 'undefined' && audio) {
    duracion = audio.duration || null;
    const d = audio.duration || 0;
    const s = audio.currentTime || 0;
    porcentaje = d > 0 ? Math.round((s / d) * 1000) / 10 : null;
  }
  let dispositivo = 'desconocido';
  try {
    if (typeof navigator !== 'undefined') {
      const ua = navigator.userAgent || '';
      dispositivo = /Mobile/.test(ua) ? 'movil' :
                    /Tablet|iPad/.test(ua) ? 'tableta' : 'escritorio';
    }
  } catch (_) {}
  const session_id = sessionStorage.getItem('sds_session') || '';
  api('/api/musica/evento', {
    tipo: tipo, cancion: cancion,
    segundos: Math.round(segundos || 0),
    duracion: duracion,
    porcentaje: porcentaje,
    origen: origen || 'desconocido',
    actividad: typeof actividadActual !== 'undefined' ? (actividadActual || '') : '',
    dispositivo: dispositivo,
    session_id: session_id,
  }).catch(() => {});
}

function musicaCerrar(tipo, origen) {
  if (!capturaMusica) return;
  const c = cancionSonando();
  if (!c || !c.id) return;
  let seg = audio.currentTime;
  if (audio.duration && Math.abs(seg - audio.duration) < 2) seg = audio.duration;
  if (seg < 5) return;
  musicaEvento(tipo, c.id, seg, origen);
}

$('experience-escuchar').onclick = () => experienceEscuchar();
$('experience-terminar').onclick = () => terminarActividad();

/* ================= AJUSTES DE EXPERIENCE =================
 * Ajustes rápidos: más energía, más tranquila, cambiar un poco, menos
 * repetida, más de mi estilo. Y una petición de texto libre que usa la IA
 * central si está disponible, o el motor convencional si no. */

let ajusteActual = null;  // id del ajuste activo, o null

function pintarAjustes() {
  const caja = $('experience-ajustes');
  if (!caja) return;
  // Mostrar ajustes solo si hay una actividad seleccionada o se quiere ajustar
  caja.hidden = false;

  // Resaltar el ajuste activo
  caja.querySelectorAll('.ajuste-btn').forEach(b => {
    const activo = b.dataset.ajuste === ajusteActual;
    b.classList.toggle('activa', activo);
    b.setAttribute('aria-pressed', activo);
  });

  // Estado de la IA central
  const estadoIA = $('experience-ia-estado');
  if (estadoIA) {
    estadoIA.textContent = t('experience.iaNoDisponible');
    estadoIA.hidden = false;
  }
}

function mapearAjusteIntencion(ajuste) {
  const MAPA = {
    mas_energia: { energia: "mas" },
    mas_tranquila: { energia: "menos" },
    cambiar_un_poco: { estilo: "cambiar_un_poco" },
    menos_repetida: { repeticion: "menos" },
    mas_de_mi_estilo: { estilo: "mas_de_mi_estilo" },
  };
  return MAPA[ajuste] || {};
}

async function aplicarAjuste(ajuste) {
  if (!experienciaRegistro) {
    aviso(t('experience.sinRegistro'), true);
    return;
  }
  ajusteActual = ajuste;
  const intencion = mapearAjusteIntencion(ajuste);
  pintarAjustes();

  // Si hay una canción sonando, pedir recomendaciones con el nuevo ajuste
  // y reproducir la primera disponible (sin reiniciar la sesión).
  if (estado.cola && estado.cola.length && estado.indice >= 0) {
    const actual = estado.cola[estado.indice];
    try {
      const r = await api('/api/musica/recomendar', {
        actividad: actividadActiva || 'ninguna',
        limite: 5,
        intencion: intencion,
      });
      if (r.ok && r.recomendaciones.length) {
        // Insertar la primera recomendación justo después de la actual
        const siguiente = r.recomendaciones[0];
        if (siguiente.id && siguiente.id !== actual.id) {
          estado.cola.splice(estado.indice + 1, 0, siguiente);
          aviso(t('experience.ajuste.' + ajuste) || t('experience.ajuste.titulo'));
        }
      }
    } catch (e) { /* silencioso: el ajuste se aplica visualmente */ }
  }
  aviso(t('experience.ajuste.' + ajuste) || '');
}

async function enviarPeticionIA() {
  const input = $('experience-peticion');
  if (!input) return;
  const texto = (input.value || '').trim();
  if (!texto) return;

  // Desactivar el botón mientras se procesa
  const btn = $('experience-peticion-enviar');
  if (btn) { btn.disabled = true; btn.textContent = t('esc.cargando'); }

  try {
    const r = await api('/api/musica/recomendar', {
      actividad: actividadActiva || 'ninguna',
      limite: 10,
      peticion: texto,
    });
    if (r.ok && r.recomendaciones.length) {
      // Reemplazar la cola con las recomendaciones de la IA
      estado.cola = r.recomendaciones;
      estado.indice = 0;
      ajusteActual = null;
      pintarAjustes();
      await sonarFicha(estado.cola[0]);
      const fuenteIA = r.ia_usada ? t('experience.iaUsada') : t('experience.iaNoDisponible');
      aviso(t('experience.elegida') + ' · ' + fuenteIA);
    } else {
      aviso(t('buscar.sinResultados'), true);
    }
  } catch (e) {
    aviso(t('err.red'), true);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = t('experience.ajuste.peticion'); }
    input.value = '';
  }
}

/* Conectar controles de ajustes */
document.querySelectorAll('.ajuste-btn').forEach(b => {
  b.onclick = () => aplicarAjuste(b.dataset.ajuste);
});
$('experience-peticion-enviar').onclick = () => enviarPeticionIA();
$('experience-peticion').addEventListener('keypress', (e) => {
  if (e.key === 'Enter') enviarPeticionIA();
});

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
  return `<div class="fila descarga-fila" data-id="${d.id}" data-oir-descarga="${d.id}" role="button" tabindex="0">
    <img src="${portada(d)}" alt="">
    <div class="fila-info">
      <div class="fila-tit">${esc(d.titulo)}</div>
      <div class="fila-sub">${esc(d.artista)} · ${offline.textoBytes(d.bytes)}</div>
    </div>
    <span class="chip-baixada">${t('descargas.descargada')}</span>
    <button class="mini peligro" data-borrar-descarga="${d.id}">${t('descargas.quitar')}</button>
  </div>`;
}

/* Oír una canción que ya está en el aparato, sin tocar la red. */
async function oirDescarga(d) {
  if (!d) return;
  const url = await offline.urlOffline(d.id);
  if (!url) { aviso(t('descargas.fallo'), true); return; }
  /* La cola pasa a ser las descargas: así «siguiente» y «anterior»
     recorren lo que hay en el aparato (y suena sin conexión). */
  estado.cola = descargas.slice();
  estado.indice = Math.max(0, descargas.findIndex(x => x.id === d.id));
  pararSonido();
  pintarPlayerVacia();
  player.selectTrack({
    id: d.id, titulo: d.titulo, artista: d.artista, album: d.album,
    audioUrl: url, portada: portada(d)
  });
  pintarPlayer(d);
  if (!$('escucha').hidden) actualizarEscucha(d);
  publicarMediaSession(d);
  botonOffline(d, $('esc-descarga'));
  if (d.id) api('/api/historial', { cancion: d.id, segundos: 0 }).catch(() => {});
  programarGuardado();
  pintarSiguiente();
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
    b.onclick = async (ev) => {
      ev.stopPropagation();
      await offline.borrarDescarga(b.dataset.borrarDescarga);
      aviso(t('descargas.borrada'));
      refrescarDescargas();
    };
  });
  /* Tocar una canción la oye desde el aparato (antes la fila parecía
     pinchable pero no hacía nada). */
  caja.querySelectorAll('[data-oir-descarga]').forEach(el => {
    const abrir = () => {
      const d = descargas.find(x => x.id === el.dataset.oirDescarga);
      oirDescarga(d);
    };
    el.onclick = (ev) => {
      if (ev.target.closest('[data-borrar-descarga]')) return;
      abrir();
    };
    el.onkeydown = (ev) => {
      if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); abrir(); }
    };
  });
}

/* Botón «Usar en modo offline» de una canción concreta. */
async function botonOffline(ficha, boton) {
  /* Clave de descarga: vale para las de casa (id de base) y para los
     resultados de internet (fuente + id externo). */
  const id = offline.claveDescarga(ficha);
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
  let datos = $('imp-datos').value.trim();
  // Si se seleccionó un fichero del dispositivo (M3U/TXT), leer su contenido.
  const archivo = $('imp-archivo');
  if (archivo && archivo.files && archivo.files[0]) {
    datos = await new Promise((resolve, reject) => {
      const lector = new FileReader();
      lector.onload = (ev) => resolve(lector.target.result);
      lector.onerror = () => reject(new Error('no se pudo leer el fichero'));
      lector.readAsText(archivo.files[0], 'utf-8');
    });
    $('imp-datos').value = datos;
  }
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
      <div class="fila-acciones">
        <button class="mini" id="lista-expandir-${l.id}" data-lista="${l.id}" aria-label="${t('listas.verContenido')}">▼</button>
        <button class="mini" id="lista-reproducir-${l.id}" data-lista="${l.id}" data-i18n-title="ayuda.reproducirLista" title="${t('ayuda.reproducirLista')}">▶</button>
      </div>
    </div>
    <div class="lista-contenido" id="lista-contenido-${l.id}" hidden>
      <div class="lista-canciones-preview" id="lista-canciones-preview-${l.id}">
        <div class="vacio">${t('listas.desplegarParaVer')}</div>
      </div>
    </div>`;
  }).join('');
  
  // Eventos para expandir/contraer listas
  caja.querySelectorAll('[id^="lista-expandir-"]').forEach(btn => {
    btn.onclick = async (ev) => {
      ev.stopPropagation();
      const listaId = btn.dataset.lista;
      const contenido = $('lista-contenido-' + listaId);
      const preview = $('lista-canciones-preview-' + listaId);
      
      if (contenido.hidden) {
        // Expandir: cargar canciones
        try {
          const r = await api(`/api/lista?id=${encodeURIComponent(listaId)}`);
          const canciones = r.canciones || [];
          
          if (canciones.length === 0) {
            preview.innerHTML = `<div class="vacio">${t('listas.sinCanciones')}</div>`;
          } else {
            // Mostrar solo las primeras 5 canciones
            const previewCanciones = canciones.slice(0, 5);
            preview.innerHTML = `
              <div class="mini-canciones">
                ${previewCanciones.map(c => `
                  <div class="mini-cancion">
                    <img src="${portada(c)}" alt="" ${FALLA_CARATULA}>
                    <div class="mini-cancion-info">
                      <div class="mini-cancion-tit">${esc(c.titulo)}</div>
                      <div class="mini-cancion-sub">${esc(c.artista)}</div>
                    </div>
                    <button class="mini-cancion-play" data-cancion="${c.id}" data-lista="${listaId}" aria-label="${t('ayuda.reproducirCancion')}">▶</button>
                  </div>
                `).join('')}
              </div>
              <div class="mini-pie">
                <button class="mini primario" data-poner-lista="${listaId}"
                        data-i18n-title="ayuda.reproducirLista" title="${t('ayuda.reproducirLista')}">▶ ${t('listas.ponerLista')}</button>
                <span class="ver-todas" data-ver-todas="${listaId}">${t('listas.verTodas')} ${canciones.length} ${t('listas.canciones')} ›</span>
              </div>
            `;
          }

          contenido.hidden = false;
          btn.innerHTML = '▲';
          btn.setAttribute('aria-label', t('listas.ocultarContenido'));

          // Eventos para reproducir canciones individuales
          preview.querySelectorAll('.mini-cancion-play').forEach(playBtn => {
            playBtn.onclick = async (ev) => {
              ev.stopPropagation();
              const cancionId = playBtn.dataset.cancion;
              const lid = playBtn.dataset.lista;
              reproducirDesdeLista(lid, cancionId);
            };
          });

          // Poner la lista entera: se abre la ventana del orden
          const poner = preview.querySelector('[data-poner-lista]');
          if (poner) {
            poner.onclick = (ev) => { ev.stopPropagation(); abrirOrdenLista(poner.dataset.ponerLista); };
          }

          // Ver todas las canciones: abre el detalle completo de la lista
          const verTodas = preview.querySelector('[data-ver-todas]');
          if (verTodas) {
            verTodas.onclick = (ev) => { ev.stopPropagation(); abrirLista(verTodas.dataset.verTodas); };
          }
          
        } catch (e) {
          aviso(t('est.error'), true);
        }
      } else {
        // Contraer
        contenido.hidden = true;
        btn.innerHTML = '▼';
        btn.setAttribute('aria-label', t('listas.verContenido'));
      }
    };
  });
  
  // Eventos para reproducir listas enteras
  caja.querySelectorAll('[id^="lista-reproducir-"]').forEach(btn => {
    btn.onclick = async (ev) => {
      ev.stopPropagation();
      const listaId = btn.dataset.lista;
      reproducirLista(listaId);
    };
  });
}

// Función para reproducir una lista completa
/* La lista que se va a reproducir, mientras se elige el orden. */
let listaParaOrden = null;

/* Ventana propia para elegir el orden. Antes era un prompt del navegador:
 * en el móvil salía feo y gris, y en el ordenador lo descartan solo, así que
 * no se podía elegir nada. */
function abrirOrdenLista(listaId) {
  listaParaOrden = listaId;
  $('orden-lista').hidden = false;
}

/* Se monta la cola en el orden elegido y suena. La cola es ESTA selección, no
 * la biblioteca entera: así «siguiente» recorre la lista en el orden que se ha
 * pedido y no el orden de siempre. */
async function ponerListaEnOrden(orden) {
  const listaId = listaParaOrden;
  $('orden-lista').hidden = true;
  if (!listaId) return;
  let r;
  try {
    r = await api(`/api/lista?id=${encodeURIComponent(listaId)}`);
  } catch (e) { aviso(t('err.red'), true); return; }
  const canciones = r.canciones || [];
  if (!canciones.length) { aviso(t('listas.sinCanciones'), true); return; }
  let cola = canciones;
  if (orden === 'inverso') cola = [...canciones].reverse();
  else if (orden === 'azar') cola = [...canciones].sort(() => Math.random() - 0.5);
  estado.cola = cola;
  estado.indice = 0;
  await sonarFicha(cola[0]);
  aviso(r.lista && r.lista.nombre
    ? t('listas.reproduciendoLista') + ' · ' + r.lista.nombre
    : t('listas.reproduciendoLista'));
}

/* Desde cada canción del desplegable se salta a la ventana del orden con la
 * lista ya elegida: así se puede poner la lista entera sin desplegar antes. */
async function reproducirLista(listaId) {
  let canciones = [];
  try {
    const r = await api(`/api/lista?id=${encodeURIComponent(listaId)}`);
    canciones = r.canciones || [];
  } catch (e) { aviso(t('err.red'), true); return; }
  if (!canciones.length) { aviso(t('listas.sinCanciones'), true); return; }
  abrirOrdenLista(listaId);
}

/* La ventana del orden: cada opción pone la lista entera en ese orden. */
$('orden-lista-cerrar').onclick = () => { $('orden-lista').hidden = true; };
document.querySelectorAll('.orden-opcion').forEach(b => {
  b.onclick = () => ponerListaEnOrden(b.dataset.orden);
});

// Función para reproducir una canción específica desde una lista
async function reproducirDesdeLista(listaId, cancionId) {
  try {
    const r = await api(`/api/lista?id=${encodeURIComponent(listaId)}`);
    const canciones = r.canciones || [];

    // Encontrar el índice de la canción en la lista
    const indiceEnLista = canciones.findIndex(c => c.id === cancionId);

    if (indiceEnLista === -1) {
      aviso(t('listas.cancionNoEncontrada'), true);
      return;
    }

    // Crear cola de reproducción con el orden de la lista
    estado.cola = canciones;
    estado.indice = indiceEnLista;
    sonarFicha(canciones[indiceEnLista]);
  } catch (e) {
    aviso(t('err.red'), true);
  }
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
    <div class="lista-vista-toggle">
      <button class="toggle ${modoVista === 'iconos' ? 'activo' : ''}" data-lista-vista="iconos">${t('bib.iconos')}</button>
      <button class="toggle ${modoVista === 'lista' ? 'activo' : ''}" data-lista-vista="lista">${t('bib.lista')}</button>
    </div>
    <div id="lista-canciones" class="${modoVista === 'lista' ? 'lista' : 'rejilla'}">
      ${canciones.length
        ? canciones.map(c => modoVista === 'lista' ? filaListaHTML(c)
                                                   : tarjetaListaHTML(c)).join('')
        : `<div class="vacio">${t('listas.sinCanciones')}</div>`}
    </div>`;
  // cambiar la vista aquí mismo (iconos ↔ lista) y volver a pintar
  caja.querySelectorAll('[data-lista-vista]').forEach(b => {
    b.onclick = () => {
      modoVista = b.dataset.listaVista;
      try { localStorage.setItem('soundds.vista', modoVista); } catch (e) {}
      abrirLista(id);
    };
  });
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

/* La misma canción en vista de lista (filas), para que la ventana de una
   lista respete la vista elegida en Biblioteca: iconos o lista. */
function filaListaHTML(c) {
  const i = biblioteca.findIndex(x => x.id === c.id);
  return `<div class="fila" data-i="${i}">
    <img src="${portada(c)}" alt="" ${FALLA_CARATULA}>
    <div class="fila-info">
      <div class="fila-tit">${esc(c.titulo)}</div>
      <div class="fila-sub">${esc(c.artista)}</div>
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
/* La pantalla de inicio, ordenada como en el móvil manda el dueño:
 * Seguir escuchando · Mi música · Mis listas · Favoritos · Biblioteca.
 * Cada bloque lleva su «ver más», que lleva a la pestaña correspondiente: es
 * el camino cómodo para llegar a «Tu música» y «Favoritos», que en el móvil
 * ya no están en la barra de abajo (allí van Inicio, Buscar, Biblioteca,
 * Listas y Experience). */
async function pintarInicio() {
  const recientes = historial.filter(c => biblioteca.some(x => x.id === c.id));
  const vistos = new Set(recientes.map(c => c.id));
  const resto = biblioteca.filter(c => !vistos.has(c.id));
  const favoritosBib = biblioteca.filter(c => favoritos.has(c.id));

  const carruseles = [];
  // 1. Seguir escuchando
  if (recientes.length) {
    carruseles.push(carruselHTML(t('inicio.sub'), recientes, true, 'tumusica'));
  }
  // 2. Mi música (lo que más repites)
  let est = null;
  try { est = await api('/api/estadisticas'); } catch (e) {}
  if (est && est.mas_escuchadas && est.mas_escuchadas.length) {
    carruseles.push(carruselHTML(t('tumusica.mas'), est.mas_escuchadas.slice(0, 20),
                                 false, 'tumusica'));
  }
  // 3. Mis listas
  let rl = null;
  try { rl = await api('/api/listas'); } catch (e) {}
  if (rl && rl.listas && rl.listas.length) {
    carruseles.push(listasCarruselHTML(t('nav.listas'), rl.listas.slice(0, 20), 'listas'));
  }
  // 4. Favoritos
  if (favoritosBib.length) {
    carruseles.push(carruselHTML(t('nav.fav'), favoritosBib.slice(0, 24), false, 'favoritos'));
  }
  // 5. Biblioteca
  if (resto.length) {
    carruseles.push(carruselHTML(t('inicio.biblioteca'), resto.slice(0, 24), false, 'biblioteca'));
  }
  const cajaC = $('carruseles-inicio');
  cajaC.innerHTML = carruseles.join('') || `<div class="vacio">${t('listas.vacia')}</div>`;
  enlazar(cajaC);
  cajaC.querySelectorAll('[data-ver]').forEach(b => {
    b.onclick = () => irA(b.dataset.ver);
  });
  // Tocar una lista del carrusel la abre en su pestaña
  cajaC.querySelectorAll('[data-lista-ir]').forEach(el => {
    el.onclick = () => { const id = el.dataset.listaIr; irA('listas'); abrirLista(id); };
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

/* Carrusel de listas: cada tarjeta abre la lista en su pestaña. Sin foto
   propia: una lista no tiene carátula, así que se muestra su nombre y si es
   privada o familiar. */
function listasCarruselHTML(titulo, listas, ver) {
  const tarjetas = listas.map(l => {
    const mia = l.usuario_id === (usuario && usuario.id);
    const sub = (l.compartida ? t('listas.fam') : t('listas.privada'))
              + (mia ? ' · ' + t('listas.mia') : '');
    return `<button class="tarjeta lista-tarjeta" data-lista-ir="${l.id}">
      <span class="tarjeta-cuerpo">
        <span class="tarjeta-tit">${esc(l.nombre)}</span>
        <span class="tarjeta-sub">${esc(sub)}</span>
      </span>
    </button>`;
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
  /* La marca de la pestaña activa se pinta ANTES de nada: «Descargas» es
     una vista temporera y, si se hiciera después de pintarla, el botón se
     quedaba sin marcar y no se sabía dónde se estaba. */
  const viendo = viendoDescargas ? 'descargas' : modoVista;
  document.querySelectorAll('.vistas-toggle .toggle').forEach(b =>
    b.classList.toggle('activo', b.dataset.modo === viendo));
  const chipDescargas = document.querySelector('.vistas-toggle .toggle[data-modo=descargas]');
  if (chipDescargas) chipDescargas.hidden = descargas.length === 0;
  if (viendoDescargas) { pintarDescargas(); return; }
  const fn = modoVista === 'lista' ? filaHTML : tarjetaHTML;
  caja.className = modoVista === 'lista' ? 'lista' : 'rejilla';
  caja.innerHTML = biblioteca.length ? biblioteca.map(fn).join('')
                                      : `<div class="vacio">${t('est.vacio')}</div>`;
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
  // Registrar la búsqueda y los resultados (captura general).
  if (capturaMusica) {
    const ids = r.resultados.map(c => c.id).filter(Boolean);
    api('/api/musica/busqueda', {
      consulta: txt,
      resultados_ids: ids,
      seleccionada: ''
    }).catch(() => {});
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
  pararSonido();                // nada de la pista anterior mientras carga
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
  experienceEvento('inicio', c.id, desde);
  musicaEvento('inicio', c.id, desde, 'directo');
  if (desde > 1) reanudarEn(desde);
  programarGuardado();
  pintarSiguiente();
}

/* ================= SONAR UNA FICHA (RESUELTA AL MOMENTO) =================
 * Reproduce una canción que no es un fichero de casa: se le pregunta al
 * servidor de dónde sale el audio ahora mismo y se pone a sonar por el paso
 * de audio, que conserva los rangos (reproducción progresiva, avance y
 * retroceso). No se descarga nada al dispositivo. */

/* Lo que hay ahora mismo en el reproductor. Se guarda para poder volver a
 * enseñarlo cuando la canción nueva no se puede resolver: así el reproductor
 * nunca se queda en blanco con la música de antes todavía sonando. */
let sonando = null;

/* Parar el sonido sin tocar el progreso. Se llama JUSTO antes de vaciar el
 * reproductor al cambiar de canción; si no, una canción que falla (o una cola
 * que se ha terminado) dejaba la interfaz vacía mientras la anterior seguía
 * sonando por debajo. */
function pararSonido() {
  try { player.pause(); } catch (e) {}
  try { audio.pause(); } catch (e) {}
}

/* Volver a mostrar la canción anterior cuando la nueva no ha podido sonar. */
function volverAPrevia(previa) {
  if (!previa) return;
  sonando = previa;
  pintarPlayer(previa);
  actualizarBotonPlay();
  pintarTiempos();
}

async function sonarFicha(ficha, opciones) {
  const previa = sonando;
  pararSonido();                // el sonido se para AL MISMO tiempo que la vista
  pintarPlayerVacia();          // la anterior desaparece ya, no al resolver
  /* Si esta canción ya está descargada en el aparato, suena DESDE AHÍ: no
     hace falta conexión y no se gasta ni un mega de datos. Es también lo
     que hace funcionar «siguiente» y «anterior» dentro de las descargas
     cuando no hay cobertura. */
  const clave = offline.claveDescarga(ficha);
  if (clave) {
    const d = await offline.leerDescarga(clave);
    if (d && d.audio) {
      const url = URL.createObjectURL(d.audio);
      player.selectTrack({
        id: ficha.id || clave, titulo: ficha.titulo, artista: ficha.artista,
        album: ficha.album, audioUrl: url, portada: portada(ficha)
      }, opciones || {});
      pintarPlayer(ficha);
      if (!$('escucha').hidden) actualizarEscucha(ficha);
      publicarMediaSession(ficha);
      if (ficha.id) api('/api/historial', { cancion: ficha.id, segundos: 0 }).catch(() => {});
  experienceEvento('inicio', ficha.id, 0);
  musicaEvento('inicio', ficha.id, 0, ficha.origen || 'directo');
      botonOffline(ficha, $('esc-descarga'));
      programarGuardado();
      pintarSiguiente();
      return;
    }
  }
  let r;
  /* Resolver cuesta unos segundos y a veces la petición se corta (el móvil
     cambia de wifi a datos, el servidor está resolviendo otra canción…). Se
     reintenta una vez antes de decir que no se puede: es la diferencia entre
     «no suena» y «inténtalo otra vez». */
  let ultimoError = null;
  for (let intento = 1; intento <= 2; intento++) {
    try {
      r = await api('/api/resolver', { ficha: {
        id: ficha.id, fuente: ficha.fuente, archivo: ficha.archivo,
        referencia: ficha.referencia, previa: ficha.previa,
        id_externo: ficha.id_externo } });
      ultimoError = null;
      break;
    } catch (e) {
      ultimoError = e;
      if (intento === 1) {
        aviso(t('esc.reintentando'));
        await new Promise(res => setTimeout(res, 900));
      }
    }
  }
  if (ultimoError) {
    aviso(t('err.reproducir'), true);
    volverAPrevia(previa);
    return;
  }
  if (!r || !r.ok) {
    aviso(r && r.error ? r.error : t('buscar.sinFuente'), true);
    volverAPrevia(previa);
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
  musicaEvento('inicio', ficha.id, 0, ficha.origen || 'directo');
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

/* La canción que está sonando, esté en la cola que esté: la cola puede ser la
 * biblioteca entera o una selección (aleatorio de lo mío, una lista, los
 * resultados de una búsqueda).
 *
 * Lo que hay en la COLA manda y se devuelve TAL CUAL, también cuando la
 * canción no tiene id de base (los resultados de internet no lo tienen).
 * Antes se descartaban esos y se caía en `biblioteca[indice]`, que con una
 * cola puntual es OTRA canción: eso es lo que hacía que «usar sin conexión»
 * bajara la canción equivocada. */
function cancionSonando() {
  const c = estado.cola && estado.cola[estado.indice];
  if (c) return c;
  return biblioteca[estado.indice] || null;
}

function guardarProgreso() {
  if (estado.indice < 0 || audio.paused) return;
  const c = cancionSonando();
  // El historial es de las canciones de la biblioteca: un resultado de
  // internet aún no es de nadie, así que no tiene dónde guardarse.
  if (!c || !c.id) return;
  api('/api/historial', {
    cancion: c.id, segundos: +audio.currentTime.toFixed(1)
  }).catch(() => {});
}

function programarGuardado() {
  clearInterval(_guardadoT);
  _guardadoT = setInterval(guardarProgreso, 15000);
}

window.addEventListener('pagehide', () => {
  guardarProgreso();
  // El intervalo de actividad se cierra al salir: cada visita es un tramo
  // concreto, que es lo que la fase 2 necesita poder contar.
  if (experienciaRegistro && actividadActiva) {
    api('/api/experience/fin', {}).catch(() => {});
  }
});
document.addEventListener('visibilitychange', () => {
  if (document.hidden) guardarProgreso();
});

function siguienteAutomatico() {
  if (estado.repeticion === 'una') {
    experienceCerrar('repeticion');       // la misma canción, otra vez
    musicaCerrar('repeticion', 'directo');
    if (estado.cola === biblioteca) reproducir(estado.indice);
    else sonarFicha(estado.cola[estado.indice]);
    return;
  }
  experienceCerrar('fin');                // llegó al final por sí sola
  musicaCerrar('fin', 'directo');
  const ultimo = estado.indice >= estado.cola.length - 1;
  if (ultimo && estado.repeticion === 'no') { audio.pause(); return; }
  siguiente();
}

/* La cola puede ser la biblioteca o una lista puntual (resultados de una
 * búsqueda): siguiente y anterior valen para las dos. */
/* La cola puede ser la biblioteca o una lista puntual (resultados de una
 * búsqueda, un aleatorio, una lista): siguiente y anterior valen para las
 * dos, y la cola puntual se respeta TAL CUAL. Antes, si la canción era de
 * casa, se sustituía toda la cola por la biblioteca y el aleatorio se
 * convertía en el orden de siempre; el audio de casa se resuelve por el
 * mismo camino que una referencia. */
function mover(n) {
  if (estado.indice < 0 || !estado.cola.length) return;
  if (n < 0 || n >= estado.cola.length) return;
  const antes = cancionSonando();
  const despues = estado.cola[n];
  if (antes && despues && antes.id !== despues.id) {
    experienceCerrar('salto');
    musicaCerrar('salto', 'directo');
  }
  else if (antes && despues && antes.id === despues.id) {
    experienceCerrar('repeticion');
    musicaCerrar('repeticion', 'directo');
  }
  if (estado.cola === biblioteca) { reproducir(n); return; }
  const c = estado.cola[n];
  if (!c) return;
  estado.indice = n;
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
  /* Se recuerda lo que se está enseñando: si la siguiente canción no se puede
   * resolver, se vuelve a poner esta en pantalla en lugar de un hueco vacío. */
  sonando = { id: c.id, titulo: c.titulo, artista: c.artista, album: c.album, portada: c.portada };
  fichaActual = c;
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

/* La portada para la sesión multimedia (pantalla de bloqueo, CarPlay).
 *
 * iOS no carga SVG en MediaMetadata: cuando la portada es un SVG —las de
 * prueba y las canciones sin carátula propia lo son— hay iPhones que se
 * quedan sin los controles de «anterior» y «siguiente», justo los que
 * faltaban. Por eso se manda siempre una imagen de mapa de bits: la portada si
 * ya lo es, y el icono de la app si no. */
function obraMediaSession(c) {
  const p = (portada(c) || '').split('?')[0];
  if (/\.svg$/i.test(p) || !p) {
    return [{ src: 'img/icono-512.png', sizes: '512x512', type: 'image/png' }];
  }
  const tipo = /\.png$/i.test(p) ? 'image/png' : 'image/jpeg';
  return [{ src: p, sizes: '512x512', type: tipo }];
}

function publicarMediaSession(c) {
  if (!('mediaSession' in navigator)) return;
  try {
    navigator.mediaSession.metadata = new MediaMetadata({
      title: c.titulo, artist: c.artista, album: c.album,
      artwork: obraMediaSession(c)
    });
    navigator.mediaSession.playbackState = 'playing';
    navigator.mediaSession.setActionHandler('play', () => player.resume());
    /* Al pausar desde la pantalla de bloqueo también se guarda el punto. */
    navigator.mediaSession.setActionHandler('pause', () => pausarYGuardar());
    /* iOS solo muestra UN juego de botones en la pantalla de bloqueo: o los de
       canción anterior/siguiente, o los de saltar 10 segundos. Si se registran
       los dos, se queda solo con los de saltar (por eso desaparecieron
       «anterior» y «siguiente» al añadir el ±10). Se registra el que la persona
       haya elegido en su Configuración; por omisión, el de canción. */
    const cuales = (usuario && usuario.pref && usuario.pref.bloqueo) || 'canciones';
    if (cuales === 'saltos') {
      try {
        navigator.mediaSession.setActionHandler('seekbackward', () => saltar(-10));
        navigator.mediaSession.setActionHandler('seekforward', () => saltar(10));
      } catch (e) { /* navegadores viejos: no pasa nada */ }
    }
    if (cuales !== 'saltos') {
      navigator.mediaSession.setActionHandler('previoustrack', anterior);
      navigator.mediaSession.setActionHandler('nexttrack', siguiente);
    }
    /* La barra de progreso del coche necesita saber dónde estamos. */
    if (navigator.mediaSession.setPositionState && audio.duration) {
      try {
        navigator.mediaSession.setPositionState({
          duration: audio.duration,
          playbackRate: audio.playbackRate || 1,
          position: Math.min(audio.currentTime, audio.duration)
        });
      } catch (e) {}
    }
  } catch (err) { console.warn('[SoundDS] MediaSession:', err); }
}

/* Escapar para meter texto en HTML.
 *
 * FALTABA la comilla simple, y eso rompía las canciones catalanas: los
 * atributos van con comillas simples (data-res='…') y un título como
 * «Ja t'ho diré» cortaba el atributo, con lo que el JSON de dentro quedaba
 * inválido. El resultado: al darle a play salía «No se ha podido conectar con
 * el servidor» y al darle a «Desar», «falta título o fuente». Los dos errores
 * eran este. */
function esc(s) {
  var TABLA = { '&': '&', '<': '<', '>': '>', '"': '"', "'": '' + String.fromCharCode(38) + '#39;' };
  return String(s == null ? '' : s).replace(/[&<>"']/g, function (m) { return TABLA[m]; });
}


/* ================= VISTAS ================= */
function irA(v) {
  if (v === 'tumusica') { pintarTuMusica(); }
  if (v === 'experience') { experienceEstado(); }
  if (v === 'resumen-musical') { pintarResumenMusical(); }
  if (v === 'admin') { cargarAdminEstado(); }
  if (v === 'listas') { listaAbierta = null; $('lista-detalle').hidden = true;
    $('listas-caja').hidden = false; }
  document.querySelectorAll('.vista').forEach(s => s.classList.toggle('activa', s.dataset.vista === v));
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.toggle('activo', b.dataset.ir === v));
  $('tit-vista').textContent =
    v === 'inicio' ? t('nav.inicio') : v === 'buscar' ? t('nav.buscar')
    : v === 'experience' ? t('nav.experience')
    : v === 'resumen-musical' ? t('nav.resumen')
    : v === 'admin' ? t('admin.tituloAmplia')
    : v === 'biblioteca' ? t('nav.biblio') : v === 'favoritos' ? t('nav.fav')
    : v === 'listas' ? t('nav.listas') : v === 'tumusica' ? t('nav.tumusica') : 'SoundDS';
}

/* ================= ADMINISTRACIÓN AMPLIA ================= */
async function cargarAdminEstado() {
  $('admin-est-error').hidden = true;
  try {
    const r = await api('/api/admin/estado');
    const s = r.sistema || {};
    $('admin-est-version').textContent = s.version || '—';
    $('admin-est-usuarios').textContent = s.usuarios_total ?? '—';
    $('admin-est-admin').textContent = s.usuarios_admin ?? '—';
    $('admin-est-activos').textContent = s.usuarios_activos ?? '—';
    $('admin-est-bloqueados').textContent = s.usuarios_bloqueados ?? '—';
    $('admin-est-memoria').textContent = s.motor_memoria_ok === true ? 'Disponible' : 'No';
  } catch (e) {
    $('admin-est-error').hidden = false;
    $('admin-est-error').textContent = 'No se pudo cargar el estado.';
    console.error('admin estado:', e);
  }
}

async function cargarAdminDatos() {
  $('admin-det-error').hidden = true;
  try {
    const r = await api('/api/admin/datos');
    const d = r.datos || {};
    $('admin-det-evt').textContent = d.eventos_detalle_total ?? '—';
    $('admin-det-evtLegado').textContent = d.eventos_legado_total ?? '—';
    $('admin-det-canciones').textContent = d.canciones_registradas ?? '—';
    $('admin-det-usuariosEscucha').textContent = d.usuarios_con_escucha ?? '—';
    $('admin-det-semana').textContent = d.eventos_ultima_semana ?? '—';
    $('admin-det-persistencia').textContent = d.persistencia || 'SQLite';
    const cont = $('admin-det-tipos');
    cont.innerHTML = '';
    for (const tipo in (d.eventos_por_tipo || {})) {
      const x = document.createElement('div');
      x.textContent = tipo + ': ' + d.eventos_por_tipo[tipo];
      cont.appendChild(x);
    }
  } catch (e) {
    $('admin-det-error').hidden = false;
    $('admin-det-error').textContent = 'No se pudo cargar los datos.';
    console.error('admin datos:', e);
  }
}

async function cargarAdminMemoria() {
  $('admin-mem-error').hidden = true;
  $('admin-mem-disponible').textContent = 'Comprobando…';
  try {
    const r = await api('/api/admin/memoria-estado');
    $('admin-mem-disponible').textContent = r.motor === 'MemoriaMusical' ? 'Sí' : 'No';
    const body = $('admin-mem-body');
    body.innerHTML = '';
    (r.usuarios || []).forEach(u => {
      const tr = document.createElement('tr');
      tr.innerHTML =
        '<td>' + (u.usuario || '—') + '</td>' +
        '<td>' + (u.rol || '—') + '</td>' +
        '<td>' + (u.total_eventos ?? 0) + '</td>' +
        '<td>' + (u.total_minutos ?? 0) + '</td>' +
        '<td>' + (u.canciones_distintas ?? 0) + '</td>' +
        '<td>' + (u.descubrimientos ?? 0) + '</td>';
      body.appendChild(tr);
    });
  } catch (e) {
    $('admin-mem-error').hidden = false;
    $('admin-mem-error').textContent = 'No se pudo cargar la memoria.';
    console.error('admin memoria:', e);
  }
}

async function cargarAdminResumen() {
  $('admin-res-error').hidden = true;
  try {
    const r = await api('/api/admin/resumen-estado');
    const d = r.resumen || {};
    $('admin-res-con-datos').textContent = d.usuarios_con_datos ?? '—';
    $('admin-res-sin-datos').textContent = d.usuarios_sin_datos ?? '—';
    $('admin-res-motor').textContent = d.motor_memoria_disponible === true ? 'Sí' : 'No';
  } catch (e) {
    $('admin-res-error').hidden = false;
    $('admin-res-error').textContent = 'No se pudo cargar el resumen.';
    console.error('admin resumen:', e);
  }
}

async function probarAPIsAdmin() {
  const out = $('admin-diag-resultado');
  out.textContent = 'Probando…';
  const pruebas = [
    ['/api/admin/memoria-estado', 'memoria'],
    ['/api/resumen-mensual', 'mensual'],
    ['/api/resumen-anual', 'anual'],
    ['/api/admin/estado', 'globales'],
    ['/api/memoria-reiniciar', 'reiniciar'],
  ];
  let ok = 0, mal = 0;
  for (const [ruta, etiqueta] of pruebas) {
    try {
      await api(ruta);
      ok++;
    } catch (e) {
      mal++;
    }
  }
  out.textContent = 'OK: ' + ok + ' | Fallos: ' + mal;
  out.style.color = mal === 0 ? 'var(--exito)' : 'var(--peligro-texto)';
}

document.querySelectorAll('.admin-tab').forEach(b => {
  b.onclick = () => {
    document.querySelectorAll('.admin-tab').forEach(x => x.classList.remove('activo'));
    b.classList.add('activo');
    document.querySelectorAll('.admin-pan').forEach(p => p.classList.remove('activo'));
    const pan = $('admin-pan-' + b.dataset.pan) || document.querySelector('[data-pan="' + b.dataset.pan + '"]');
    if (pan) pan.classList.add('activo');
    if (b.dataset.pan === 'estado') { cargarAdminEstado(); }
    if (b.dataset.pan === 'datos') { cargarAdminDatos(); }
    if (b.dataset.pan === 'memoria') { cargarAdminMemoria(); }
    if (b.dataset.pan === 'resumen') { cargarAdminResumen(); }
    if (b.dataset.pan === 'diagnostico') { probarAPIsAdmin(); }
  };
});
$('admin-diag-probar').onclick = probarAPIsAdmin;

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
/* El bloque «crear lista nueva» del diálogo de elegir lista. Va SIEMPRE, tanto
   si ya hay listas como si no: quien tiene listas también quiere poder crear
   otra en el momento, sin cerrar la ventana. */
function _crearListaBloque(idCancion, caja) {
  const div = document.createElement('div');
  div.className = 'elegir-crear';
  div.innerHTML = `
    <input type="text" id="el-nueva-lista" maxlength="60"
           data-i18n-ph="listas.nuevaPh" placeholder="Nombre de la lista nueva">
    <button class="primario" id="el-crear-lista">${t('listas.crearYAnadir')}</button>`;
  caja.appendChild(div);
  const nombre = div.querySelector('#el-nueva-lista');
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
  div.querySelector('#el-crear-lista').onclick = crear;
  nombre.onkeydown = (ev) => { if (ev.key === 'Enter') crear(); };
}

async function elegirListaPara(idCancion) {
  const caja = $('el-cuerpo');
  $('elegir-lista').hidden = false;
  caja.innerHTML = `<div class="vacio">${t('buscar.buscando')}</div>`;
  let listas;
  try { listas = (await api('/api/listas')).listas; } catch (e) { return; }
  if (!listas.length) {
    caja.innerHTML = `<div class="vacio">${t('listas.vacia')}</div>`;
    _crearListaBloque(idCancion, caja);
    caja.querySelector('#el-nueva-lista').focus();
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
  // y abajo, siempre, la de crear una lista nueva
  _crearListaBloque(idCancion, caja);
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

/* ================= ACCESO CON PROVEEDORES EXTERNOS (Google / Microsoft) ================= */
/* Los botones solo se muestran si el servidor tiene el proveedor configurado.
   Se consulta al arranque y se ocultan los que no estén disponibles. */
async function configurarProveedoresExternos() {
  const btnGoogle = $('btn-google');
  const btnMicrosoft = $('btn-microsoft');
  const contenedor = document.querySelector('.acceso-proveedores');
  if (!btnGoogle || !btnMicrosoft || !contenedor) return;

  try {
    const g = await api('/api/auth/google/iniciar');
    if (g.ok && g.url) {
      btnGoogle.hidden = false;
      btnGoogle.onclick = () => { location.href = g.url; };
    } else {
      btnGoogle.hidden = true;
    }
  } catch (e) {
    btnGoogle.hidden = true;
  }

  try {
    const m = await api('/api/auth/microsoft/iniciar');
    if (m.ok && m.url) {
      btnMicrosoft.hidden = false;
      btnMicrosoft.onclick = () => { location.href = m.url; };
    } else {
      btnMicrosoft.hidden = true;
    }
  } catch (e) {
    btnMicrosoft.hidden = true;
  }

  // Si ninguno está disponible, ocultar el separador y el contenedor.
  if (btnGoogle.hidden && btnMicrosoft.hidden) {
    document.querySelector('.acceso-divisor')?.classList.add('oculto');
    contenedor.hidden = true;
  }
}

/* Manejar el resultado del callback de OAuth (hash de la URL). */
function manejarResultadoAuthExterno() {
  const hash = location.hash || "";
  const okMatch = hash.match(/#auth_ok=([^&]*)/);
  const errMatch = hash.match(/#auth_err=([^&]*)/);
  if (okMatch) {
    const proveedor = okMatch[1];
    let texto = t('auth.entrado_ok');
    texto = texto.replace('{proveedor}', proveedor === 'google' ? t('auth.google') : t('auth.microsoft'));
    aviso(texto);
    location.hash = '';
    comprobarSesion();
  } else if (errMatch) {
    const motivo = errMatch[1];
    let texto = t('auth.error_proveedor');
    texto = texto.replace('{motivo}', motivo);
    const err = $('error-entrar');
    err.textContent = texto;
    err.hidden = false;
    location.hash = '';
  }
}

/* ================= REGISTRO ================= */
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
  const c = cancionSonando();
  if (c && c.id) api('/api/historial', {
    cancion: c.id, segundos: +seg.toFixed(1)
  }).catch(() => {});
}

/* Saltar 10 segundos: desde el mini y desde la vista grande. Y también desde
   la pantalla de bloqueo y CarPlay, que preguntan por seekbackward/seekforward. */
function saltar(segundos) {
  if (!audio.duration) return;
  const destino = Math.max(0, Math.min(audio.currentTime + segundos, audio.duration - 0.4));
  player.seekTo(destino);
  pintarTiempos();
}
$('p-menos').onclick = () => saltar(-10);
$('p-mas').onclick = () => saltar(10);
$('esc-menos').onclick = () => saltar(-10);
$('esc-mas').onclick = () => saltar(10);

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
  /* La posición en la sesión del sistema (pantalla de bloqueo, CarPlay). */
  if ('mediaSession' in navigator && navigator.mediaSession.setPositionState
      && audio.duration) {
    try {
      navigator.mediaSession.setPositionState({
        duration: audio.duration,
        playbackRate: audio.playbackRate || 1,
        position: Math.min(audio.currentTime, audio.duration)
      });
    } catch (e) {}
  }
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

/* ¿Guarda esta cuenta su actividad musical? Se guarda en el servidor con el
   resto de preferencias; si se dice que no, no se registra nada. */
$('perfil-experiencia').onchange = async (ev) => {
  const si = ev.target.value === '1';
  await api('/api/preferencias', { pref: { experience_registro: si } }).catch(() => {});
  experienciaRegistro = si;
  if (!si) { actividadActiva = null; actividadDesde = null; }
  aviso(si ? t('est.guardado') : t('experience.sinRegistro'));
  if (viendo('experience')) pintarExperience();
};

/* ¿Registra esta cuenta su actividad musical general? Independiente de
   Experience: se puede tener una sin la otra. */
$('perfil-captura').onchange = async (ev) => {
  const si = ev.target.value === '1';
  await api('/api/preferencias', { pref: { captura_musica: si } }).catch(() => {});
  capturaMusica = si;
  aviso(si ? t('est.guardado') : t('experience.sinCaptura'));
};

/* ¿Se está viendo la vista de Experience? (para repintar al cambiar el ajuste) */
function viendo(v) {
  const s = document.querySelector('.vista.activa');
  return s && s.dataset.vista === v;
}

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

/* Botones de la pantalla de bloqueo: se guarda en la cuenta y se aplica la
   próxima vez que suene una canción. */
$('perfil-bloqueo').onchange = async (ev) => {
  if (!usuario) return;
  usuario.pref = Object.assign({}, usuario.pref, { bloqueo: ev.target.value });
  await api('/api/preferencias', { pref: { bloqueo: ev.target.value } }).catch(() => {});
  aviso(t('est.guardado'));
  /* Se vuelve a publicar la sesión para que el cambio se note ya mismo. */
  const c = biblioteca[estado.indice] || (estado.cola && estado.cola[estado.indice]);
  if (c) publicarMediaSession(c);
};

/* Al abrir la Configuración, el desplegable muestra lo que hay guardado. */
if ($('perfil-bloqueo')) {
  const _abrirConfigOriginal = $('btn-perfil').onclick;
  $('btn-perfil').onclick = async () => {
    await _abrirConfigOriginal();
    if (usuario && usuario.pref && usuario.pref.bloqueo) {
      $('perfil-bloqueo').value = usuario.pref.bloqueo;
    }
    await pintarConfigListas();
  };
}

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
/* Plantillas de correo, completas en los dos idiomas. Al cambiar el idioma se
   recargan (con lo que hubieras escrito a mano se pierde: se avisa). El nombre
   de la persona NO se escribe aquí: el servidor pone el verdadero en
   [Nombre del usuario] al enviar, y por eso esos correos van de uno en uno. */
const PLANTILLAS_CORREO = {
  es: {
    /* Novedades: la lista de viñetas NO se escribe aquí. La pone el servidor
       con las novedades de la última versión; si esa versión no tiene ninguna,
       se usa «semilla» (el texto de partida) y las escribe el administrador.
       «antes» y «despues» son el resto del correo. */
    novedades: {
      asunto: "🚀 SoundDS se actualiza: esto es lo nuevo (y te va a flipar)",
      antes: "¡Hola, [Nombre del usuario]! 👋\n\nTenemos noticias que te van a encantar 🎉. Acabamos de lanzar una nueva actualización en SoundDS, diseñada especialmente para que tu experiencia sea aún más épica. 🚀\n\n🆕 ¿Qué hay de nuevo?\nHemos estado trabajando duro para traerte lo mejor. Esto es lo que acaba de aterrizar:\n\n",
      semilla: "• [Nombre de la función]: [explicación breve en una línea de qué hace y cómo ayuda al usuario].\n\n• [Mejora adicional]: [detalle corto. Ej. Hemos rediseñado la pantalla de inicio para que sea más rápida].",
      despues: "\n\n🕹️ ¿Cómo probarlo?\n¡Es pan comido! Solo tienes que abrir este enlace en tu dispositivo:\n\n👉 https://soundds.duckdns.org\n\nSi aún no ves la actualización, no te agobies 😅. Dale un respiro de un rato, vuelve a entrar y ¡listo!\n\n💬 Queremos saber de ti\nPruébalo y cuéntanos qué te parece. ¿Te mola? ¿Echas algo en falta? ¿Tienes una idea loca? Responde a este mismo correo y nos lo cuentas. Leemos absolutamente todo. 👀\n\n¡Dale caña y disfruta de la nueva versión! 🎧\n\nUn saludo,\nEl equipo de SoundDS\nTu música, tus reglas. 🎵"
    },
    errores: {
      asunto: "⚠️ Aviso importante: estamos arreglando un problema en SoundDS",
      texto: "Hola, [Nombre del usuario]:\n\nTe escribimos para avisarte de que SoundDS está teniendo problemas técnicos en estos momentos y la App no está funcionando como debería. 😔\n\nSabemos que es un fastidio, así que no te vamos a marear con tecnicismos. Aquí tienes lo importante:\n\n🛠️ ¿Qué está pasando y qué estamos haciendo?\nNuestro equipo técnico ya ha localizado el origen del fallo y está trabajando a tope para solucionarlo lo antes posible.\n\nEstado actual: 🚧 En proceso de reparación. (Queda menos).\n\nTus datos: 🔒 Tu cuenta y toda tu información están completamente a salvo. No te preocupes por nada.\n\n⏳ ¿Y ahora qué?\nNo hace falta que hagas nada. Te volveremos a escribir en cuanto todo vuelva a funcionar con normalidad.\n\nPerdón por el lío y gracias por aguantar el tirón. 🙏\n\nGracias por tu paciencia,\nEl equipo de SoundDS\nTu música, tus reglas. 🎵"
    },
    /* Reinicios: las horas y la zona se rellenan con los campos de arriba
       ([Hora inicio], [Hora fin], [Zona horaria]), no a mano en el texto. */
    reinicios: {
      asunto: "🛠️ Aviso: pequeño mantenimiento programado hoy (10-15 min)",
      texto: "¡Hola, [Nombre del usuario]! 👋\n\nTe avisamos de que hoy toca un pequeño mantenimiento en nuestros servidores. Nada grave, es solo para aplicar mejoras de rendimiento y estabilidad en SoundDS. 🛠️✨\n\nPara que no te pille por sorpresa, aquí tienes los detalles:\n\n⏰ ¿Cómo te afectará?\nHorario previsto: Hoy, de [Hora inicio] a [Hora fin] ([Zona horaria, ej. hora peninsular]).\n\nDuración estimada: Unos 10-15 minutos (lo que dura un café ☕ o un par de canciones).\n\nImpacto: Es posible que notes una breve desconexión o que la app tarde unos segundos extra en cargar durante ese ratito. ¡Nada que no se arregle solo!\n\n💡 Un consejo rápido\nSi estás en medio de algo importante, guarda tus cambios unos minutos antes de la hora indicada. Pasado ese tiempo, todo volverá a funcionar con normalidad de forma automática. 🚀\n\nGracias por tu comprensión,\nEl equipo técnico de SoundDS\nTu música, tus reglas. 🎵"
    },
    libre: { asunto: "", texto: "" }
  },
  ca: {
    novedades: {
      asunto: "🚀 SoundDS s'actualitza: això és el nou (et fliparàs)",
      antes: "Hola, [Nombre del usuario]! 👋\n\nTenim notícies que t'encantaran 🎉. Acabem de llançar una nova actualització de SoundDS, dissenyada especialment perquè la teva experiència sigui encara més èpica. 🚀\n\n🆕 Què hi ha de nou?\nHem estat treballant dur per portar-te el millor. Això és el que acaba d'arribar:\n\n",
      semilla: "• [Nom de la funció]: [explicació breu en una línia de què fa i com ajuda l'usuari].\n\n• [Millora addicional]: [detall curt. Ex. Hem redissenyat la pantalla d'inici perquè sigui més ràpida].",
      despues: "\n\n🕹️ Com provar-ho?\nÉs pa i nabius! Només has d'obrir aquest enllaç al teu dispositiu:\n\n👉 https://soundds.duckdns.org\n\nSi encara no veus l'actualització, no t'amoïnis 😅. Dóna-li un respir un rato, torna a entrar i ¡llest!\n\n💬 Volem saber de tu\nProva-ho i explica'ns què et sembla. Et mola? Trobes a faltar res? Tens una idea boja? Respon a aquest mateix correu i explica'ns-ho. Llegim absolutament tot. 👀\n\nDóna-li-hi caixa i gaudeix de la nova versió! 🎧\n\nUna salutació,\nL'equip de SoundDS\nLa teva música, les teves regles. 🎵"
    },
    errores: {
      asunto: "⚠️ Avís important: estem arreglant un problema a SoundDS",
      texto: "Hola, [Nombre del usuario]:\n\nT'escric per avisar-te que SoundDS està tenint problemes tècnics en aquests moments i l'App no està funcionant com hauria. 😔\n\nSabem que és un contratemps, així que no et marejarem amb tècnicismes. Aquí tens l'important:\n\n🛠️ Què està passant i què estem fent?\nEl nostre equip tècnic ja ha localitzat l'origen de la fallada i està treballant a tota màquina per solucionar-lo com més aviat millor.\n\nEstat actual: 🚧 En procés de reparació. (Queda menys).\n\nLes teves dades: 🔒 El teu compte i tota la teva informació estan completament fora de perill. No et preocupis per res.\n\n⏳ I ara què?\nNo cal que facis res. Et tornarem a escriure quan tot torni a funcionar amb normalitat.\n\nPerdó pel lío i gràcies per aguantar el tir. 🙏\n\nGràcies per la teva paciència,\nL'equip de SoundDS\nLa teva música, les teves regles. 🎵"
    },
    reinicios: {
      asunto: "🛠️ Avís: petit manteniment programat avui (10-15 min)",
      texto: "Hola, [Nombre del usuario]! 👋\n\nT'avisem que avui toca un petit manteniment als nostres servidors. Res greu, només és per aplicar millores de rendiment i estabilitat a SoundDS. 🛠️✨\n\nPerquè no t'agafi de sorpresa, aquí tens els detalls:\n\n⏰ Com t'afectarà?\nHorari previst: Avui, de [Hora inicio] a [Hora fin] ([Zona horaria, ej. hora peninsular]).\n\nDurada estimada: Uns 10-15 minuts (el que dura un cafè ☕ o un parell de cançons).\n\nImpacte: És possible que notis una breu desconnexió o que l'app trigui uns segons extra a carregar durant aquest rato. ¡Res que no s'arregli sol!\n\n💡 Un consell ràpid\nSi estàs enmig d'alguna cosa important, desa els tevis canvis uns minuts abans de l'hora indicada. Passat aquest temps, tot tornarà a funcionar amb normalitat de forma automàtica. 🚀\n\nGràcies per la teva comprensió,\nL'equip tècnic de SoundDS\nLa teva música, les teves regles. 🎵"
    },
    libre: { asunto: "", texto: "" }
  }
};

let cmIdioma = 'es';      // idioma en el que se está escribiendo el correo

/* Rellena asunto y cuerpo con la plantilla elegida en el idioma elegido.

   La de «Novedades» es la única que se rellena sola: la lista de viñetas sale
   de las novedades de la última versión (lo mismo que ven al entrar en la
   app). Si esa versión no tiene novedades, o no se pueden leer, se deja el
   texto de partida para que el administrador las escriba a mano: el cuerpo
   siempre queda editable. */
async function cmCargarPlantilla() {
  const tipo = $('cm-plantilla').value;
  const p = (PLANTILLAS_CORREO[cmIdioma] || PLANTILLAS_CORREO.es)[tipo]
           || {asunto: "", texto: ""};
  let asunto = p.asunto, texto = p.texto || "";
  // Los tres campos de las horas solo tienen sentido con «Reinicios
  // programados»: con las demás plantillas estorban.
  $('cm-horas').hidden = (tipo !== 'reinicios');
  if (tipo === 'reinicios') {
    texto = cmMeterHoras(texto);
  }
  if (tipo === 'novedades') {
    const nov = await cmNovedadesUltimaVersion();
    if (nov) {
      // el asunto lleva la versión: se ve de qué actualización se habla
      asunto += " " + nov.version;
      texto = (p.antes || "") + nov.vinetas + (p.despues || "");
    } else {
      texto = (p.antes || "") + (p.semilla || "") + (p.despues || "");
    }
  }
  $('cm-asunto').value = asunto;
  $('cm-cuerpo').value = texto;
  return {asunto: asunto, texto: texto};
}

/* Las horas del reinicio, puestas en su sitio del texto.

   Los huecos ([Hora inicio], [Hora fin], [Zona horaria]) los rellena quien
   envía en los tres campos de arriba: se escriben una vez y el texto queda
   listo. Si alguno está vacío se deja el hueco a la vista y se avisa, para que
   no salga un correo con «de [Hora inicio] a [Hora fin]» sin rellenar. Devuelve
   también la lista de lo que falta, para avisar antes de enviar. */
function cmMeterHoras(texto) {
  const v = {
    '[Hora inicio]': $('cm-hora-inicio').value.trim(),
    '[Hora fin]': $('cm-hora-fin').value.trim(),
    '[Zona horaria, ej. hora peninsular]': $('cm-zona').value.trim(),
    '[Zona horaria]': $('cm-zona').value.trim(),
  };
  cmHorasQueFaltan = Object.keys(v).filter(k => !v[k]);
  let fuera = texto;
  for (const k in v) fuera = fuera.split(k).join(v[k] || k);
  return fuera;
}

/* Avisa en la propia ventana de lo que falta antes de enviar. */
function cmAvisarHorasQueFaltan() {
  if (!cmHorasQueFaltan.length) return '';
  return t('cm.horasFaltan') + ': ' + cmHorasQueFaltan
    .map(x => x.replace(/[[\]]/g, '')).join(', ');
}

/* Las novedades de la última versión, en viñetas («• texto»), o null si no hay
   ninguna. Devuelve también la versión, para el asunto. */
async function cmNovedadesUltimaVersion() {
  let r;
  /* El contenido de las novedades se pide EN EL IDIOMA DEL CORREO: el
     administrador puede tenerlas escritas en castellano y en catalán, y un
     correo en catalán no puede llevar las viñetas en español. */
  try { r = await api('/api/novedades', { idioma: cmIdioma || 'es' }); }
  catch (e) { return null; }
  if (!r || !r.version) return null;
  const act = r.actual || {};
  // primero lo nuevo, luego las mejoras y por último los arreglos
  const listas = (Array.isArray(act.funciones) ? act.funciones : [])
      .concat(Array.isArray(act.mejoras) ? act.mejoras : [])
      .concat(Array.isArray(act.correcciones) ? act.correcciones : []);
  const limpias = listas.map(x => String(x).trim()).filter(x => x);
  if (!limpias.length) return null;
  return {version: r.version, vinetas: limpias.map(x => "• " + x).join("\n\n")};
}

let cmUsuarios = [];
let cmHorasQueFaltan = [];   // horas del reinicio sin rellenar

async function abrirCorreoMasivo() {
  $('cm-a').value = 'todos';
  $('cm-plantilla').value = 'novedades';
  /* El idioma arranca en el de la interfaz: si la app está en catalán, el
     correo se empieza a escribir en catalán. */
  cmIdioma = (typeof idioma === 'function' && idioma() === 'ca') ? 'ca' : 'es';
  $('cm-idioma').value = cmIdioma;
  await cmCargarPlantilla();
  $('cm-elegir').hidden = true;
  $('cm-estado').hidden = true;
  $('correo-masivo').hidden = false;
  cargarUsuariosCorreo();
  pintarBajasCorreo();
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

/* La lista de usuarios se muestra tanto para «a uno» como para «varios
   concretos»: antes solo salía en «varios», así que al elegir «a uno» no había
   a quien marcar y el envío se quedaba sin destinatario. */
$('cm-a').onchange = () => {
  const a = $('cm-a').value;
  $('cm-elegir').hidden = (a !== 'uno' && a !== 'seleccionados');
  const pista = document.querySelector('#cm-elegir .ayuda[data-i18n]');
  if (pista) {
    pista.setAttribute('data-i18n', a === 'uno' ? 'cm.eligeUno' : 'cm.marcaCasillas');
    pista.textContent = t(a === 'uno' ? 'cm.eligeUno' : 'cm.marcaCasillas');
  }
};

/* En «a uno» las casillas se comportan como radios: marcar una desmarca las
   demás. Se hace por DELEGACIÓN, sobre el contenedor: la lista se vuelve a
   pintar cada vez que se abre la ventana, y si se enganchara casilla por
   casilla las nuevas se quedarían sin el comportamiento. */
$('cm-lista-usuarios').addEventListener('change', (ev) => {
  const ch = ev.target;
  if (!ch || !ch.matches || !ch.matches('input[type=checkbox]')) return;
  if ($('cm-a').value !== 'uno' || !ch.checked) return;
  $('cm-lista-usuarios').querySelectorAll('input[type=checkbox]').forEach(o => {
    if (o !== ch) o.checked = false;
  });
});

/* Quién se ha dado de baja de los correos, con su botón para reactivarlo. Se
   carga al abrir la ventana de correo, que es cuando se va a enviar algo. */
async function pintarBajasCorreo() {
  const caja = $('cm-bajas-lista');
  if (!caja) return;
  caja.innerHTML = `<div class="vacio">${t('buscar.buscando')}</div>`;
  let r;
  try { r = await api('/api/admin/correo-bajas'); } catch (e) { caja.innerHTML = ''; return; }
  if (!r.bajas.length) {
    caja.innerHTML = `<div class="vacio">${t('cm.bajasNadie')}</div>`;
    return;
  }
  caja.innerHTML = r.bajas.map(b => `
    <div class="fila elegir-fila">
      <div class="fila-info">
        <div class="fila-tit">${esc(b.usuario)}</div>
        <div class="fila-sub">${esc(b.email || '—')} · ${b.cuando ? esc(b.cuando.slice(0, 10)) : ''}${b.origen ? ' · ' + esc(b.origen) : ''}</div>
      </div>
      <button class="mini" data-reactivar="${esc(b.usuario)}">${t('cm.bajasReactivar')}</button>
    </div>`).join('');
  caja.querySelectorAll('[data-reactivar]').forEach(b => {
    b.onclick = async (ev) => {
      ev.stopPropagation();
      const res = await api('/api/admin/correo-reactivar', { usuario: b.dataset.reactivar })
        .catch(() => ({ ok: false }));
      aviso(res.ok ? t('cm.bajasReactivada') : t('err.red'), !res.ok);
      await pintarBajasCorreo();
    };
  });
}

$('cm-plantilla').onchange = () => { cmCargarPlantilla(); };

/* Cambiar el idioma del correo recarga la plantilla en ese idioma. Se avisa
   antes si hay algo escrito a mano, porque se pierde. */
$('cm-idioma').onchange = async () => {
  const antesA = $('cm-asunto').value, antesC = $('cm-cuerpo').value;
  const plantilla = await cmCargarPlantilla();
  cmIdioma = $('cm-idioma').value;
  await cmCargarPlantilla();
  const cambio = (antesA !== plantilla.asunto || antesC !== plantilla.texto);
  if (cambio && (antesA || antesC)) {
    aviso(t('cm.idiomaCambiado'));
  }
};

/* Al escribir las horas se refresca el cuerpo: así se ve cómo queda sin
   tener que darle a ningún botón. */
['cm-hora-inicio', 'cm-hora-fin', 'cm-zona'].forEach(id => {
  $(id).oninput = () => {
    if ($('cm-plantilla').value !== 'reinicios') return;
    $('cm-cuerpo').value = cmMeterHoras(
      (PLANTILLAS_CORREO[cmIdioma] || PLANTILLAS_CORREO.es).reinicios.texto);
    const av = cmAvisarHorasQueFaltan();
    const est = $('cm-estado');
    est.hidden = !av;
    est.textContent = av;
    est.style.color = '';
  };
});

/* Lo que hay ahora mismo en la ventana de correo. Lo recogen el envío y la
   vista previa: si cada uno leyera los campos por su cuenta, la vista previa
   podría enseñar una cosa y mandar otra. */
function cmRecoger() {
  const a = $('cm-a').value;
  const datos = { a: a, asunto: $('cm-asunto').value.trim(),
                  cuerpo: $('cm-cuerpo').value,
                  remitente: $('cm-remitente').value.trim() || 'SoundDS',
                  // El servidor solo la usa para el ESTILO del correo (color o
                  // tranquilo, con botón o sin él). El texto es este de aquí.
                  plantilla: $('cm-plantilla').value,
                  idioma: $('cm-idioma').value };
  if (a === 'uno') {
    const marcados = Array.from(
      document.querySelectorAll('#cm-lista-usuarios input[type=checkbox]'));
    const uno = marcados.find(x => x.checked);
    if (uno) {
      const u = cmUsuarios.find(z => z.id === uno.dataset.cmUsuario);
      if (u) datos.usuario = u.usuario;
    }
  } else if (a === 'seleccionados') {
    datos.usuarios = Array.from(
      document.querySelectorAll('#cm-lista-usuarios input[type=checkbox]'))
      .filter(x => x.checked).map(x => x.dataset.cmUsuario);
  }
  return datos;
}

/* Vista previa: enseña el correo TAL CUAL saldría, sin enviar nada. El
   servidor lo compone con el mismo código que el envío real. */
$('cm-previa').onclick = async () => {
  const faltan = ($('cm-plantilla').value === 'reinicios')
      ? cmAvisarHorasQueFaltan() : '';
  if (faltan) { aviso(faltan, true); return; }
  const b = $('cm-previa');
  b.disabled = true;
  const r = await api('/api/admin/correo-previa', cmRecoger())
    .catch(() => ({ ok: false }));
  b.disabled = false;
  if (!r.ok) { aviso(r.error || t('err.red'), true); return; }
  $('cm-previa-asunto').textContent = r.asunto;
  // «sandbox» vacío: el correo se ve, pero no puede tocar la app.
  $('cm-previa-marco').srcdoc = r.html || '';
  $('cm-previa-capa').hidden = false;
};

$('cm-previa-cerrar').onclick = () => { $('cm-previa-capa').hidden = true; };

$('cm-enviar').onclick = async () => {
  const a = $('cm-a').value;
  const cuerpo = cmRecoger();
  // Si es un aviso de reinicio con las horas sin poner, se dice ANTES de
  // enviar: es de las pocas cosas que no se deben descubrir después.
  const faltan = ($('cm-plantilla').value === 'reinicios')
      ? cmAvisarHorasQueFaltan() : '';
  if (faltan) { aviso(faltan, true); return; }
  if (a === 'uno' && !cuerpo.usuario) { aviso(t('cm.eligeUno'), true); return; }
  if (a === 'seleccionados' && !(cuerpo.usuarios || []).length) {
    aviso(t('cm.eligeAlguien'), true); return;
  }
  const estado = $('cm-estado');
  estado.hidden = false;
  estado.textContent = t('buscar.buscando');
  let r;
  try { r = await api('/api/admin/correo-masivo', cuerpo); }
  catch (e) { estado.textContent = t('err.red'); return; }
  const resumen = (txt) => txt
    + (r.sinCorreo && r.sinCorreo.length
       ? ' · ' + t('cm.sinCorreo') + ' ' + r.sinCorreo.join(', ') : '');
  if (r.ok) {
    estado.textContent = resumen(t('cm.enviadoA') + ' ' + r.enviados);
    aviso(t('cm.enviadoA') + ' ' + r.enviados);
  } else {
    estado.textContent = resumen(r.error || t('err.red'));
  }
};

/* ============ COMPARTIR MIS LISTAS, USUARIO POR USUARIO ============
 * Se hace desde la Configuración de cada uno, no desde Admin: cualquier
 * persona decide con quién comparte cada lista suya. */
let configListasCargadas = null;     // {usuarios, porLista:{id:{compartido:[]}}}
let cmPendientesLista = {};         // listas con cambios sin guardar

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
      <div class="config-lista-pie">
        <button class="mini" data-guardar="${l.id}" disabled
                data-i18n-title="ayuda.guardarCompartir">${t('config.guardarCompartir')}</button>
        <span class="suave" data-guardar-estado="${l.id}" hidden></span>
      </div>
    </div>`;
  }).join('');

  /* Marcar o desmarcar NO comparte: solo apunta el cambio. Se comparte cuando
     le das a «Guardar», que además es quien manda el correo a los recién
     llegados. Así se puede corregir sin haber avisado a nadie todavía. */
  caja.querySelectorAll('.config-compartir input[type=checkbox]').forEach(ch => {
    ch.onchange = () => cmListaCambiada(ch.dataset.lista);
  });
  caja.querySelectorAll('input[data-editar]').forEach(ch => {
    ch.onchange = () => cmListaCambiada(ch.dataset.editar);
  });
  caja.querySelectorAll('[data-guardar]').forEach(b => {
    b.onclick = () => cmGuardarCompartidas(b.dataset.guardar);
  });
}

/* Cómo está una lista en la pantalla ahora mismo. */
function cmEstadoLista(lid) {
  const cajaLista = document.querySelector(`.config-lista[data-lista="${lid}"]`);
  if (!cajaLista) return null;
  return {
    usuarios: Array.from(cajaLista.querySelectorAll('input[data-usuario]'))
      .filter(x => x.checked).map(x => x.dataset.usuario),
    edita: !!cajaLista.querySelector(`input[data-editar="${lid}"]`).checked,
  };
}

/* Una lista tiene cambios sin guardar. */
function cmListaCambiada(lid) {
  cmPendientesLista[lid] = true;
  const b = document.querySelector(`[data-guardar="${lid}"]`);
  if (b) { b.disabled = false; b.classList.add('pendiente'); }
  const est = document.querySelector(`[data-guardar-estado="${lid}"]`);
  if (est) { est.hidden = false; est.textContent = t('config.sinGuardar'); }
}

/* Guarda con quién está compartida una lista y avisa por correo a quien
   acaba de recibirla. */
async function cmGuardarCompartidas(lid) {
  const estado = cmEstadoLista(lid);
  if (!estado) return;
  const b = document.querySelector(`[data-guardar="${lid}"]`);
  const est = document.querySelector(`[data-guardar-estado="${lid}"]`);
  if (b) b.disabled = true;
  if (est) { est.hidden = false; est.textContent = t('comun.guardando'); }
  let r;
  try {
    r = await api('/api/lista-compartir',
      { lista: lid, usuarios: estado.usuarios, puedeEditar: estado.edita });
  } catch (e) { r = { ok: false }; }
  delete cmPendientesLista[lid];
  if (!r.ok) {
    if (b) b.classList.add('pendiente');
    aviso(t('err.red'), true);
    return;
  }
  if (b) b.classList.remove('pendiente');
  // Se dice qué ha pasado con cada persona, no solo «guardado»
  let msg = t('est.guardado');
  if (r.avisados && r.avisados.length) {
    msg += ' · ' + t('listas.avisados') + ' ' + r.avisados.join(', ');
  }
  if (r.sinCorreo && r.sinCorreo.length) {
    msg += ' · ' + t('listas.sinCorreoLargo') + ' ' + r.sinCorreo.join(', ');
  }
  if (r.excluidos && r.excluidos.length) {
    msg += ' · ' + t('cm.excluidosBaja') + ' ' + r.excluidos.join(', ');
  }
  if (r.fallos && r.fallos.length) {
    msg += ' · ' + t('listas.fallosAviso') + ' ' + r.fallos.join('; ');
  }
  if (est) est.textContent = msg;
  aviso(msg);
  await pintarConfigListas();
}

$('config-cerrar').onclick = () => {
  // Si hay cambios sin guardar, se avisa: cerrar los tira a la basura.
  const pendientes = Object.keys(cmPendientesLista).length;
  if (pendientes && !confirm(t('config.sinGuardarAviso'))) return;
  $('config').hidden = true;
};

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
  for (const id of ['escucha', 'config', 'modal-clave', 'ayuda', 'admin', 'elegir', 'letra-editar', 'elegir-lista', 'imp-lista', 'correo-masivo', 'orden-lista']) {
    const el = $(id);
    if (el && !el.hidden) { el.hidden = true; return; }
  }
});

/* Tocar fuera de la caja también cierra, como en el resto de ventanas. */
[['ayuda', 'ayuda-cerrar'], ['admin', 'admin-cerrar'],
 ['modal-clave', 'mc-cerrar'], ['config', 'config-cerrar'], ['elegir', 'elegir-cerrar'],
 ['letra-editar', 'letra-cerrar'], ['orden-lista', 'orden-lista']]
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
  /* El contenido de novedades de una versión, EN UN IDIOMA.

   El administrador puede escribirlas por idioma ({"es": …, "ca": …}). Lo que
   esté guardado todo junto —como se hacía antes— es el de castellero: así las
   versiones antiguas siguen mostrándose. */
function novContenidoDe(novedades, version, idioma) {
  const bloque = (novedades || {})[version];
  if (!bloque) return {};
  if (bloque.es || bloque.ca) return bloque[idioma] || bloque.es || {};
  return idioma === 'ca' ? {} : bloque;
}

/* El otro idioma: el que NO está elegido ahora en el panel. */
function otroIdioma() {
  return $('nov-idioma').value === 'ca' ? 'es' : 'ca';
}

/* Al cambiar de idioma en el panel se recarga el texto de ese idioma. */
$('nov-idioma').onchange = async () => { await cargarAdmin(); };

// panel de novedades
  try {
    const nov = await api('/api/admin/novedades', {});
    if (nov.cfg) {
      $('nov-activas').checked = !!nov.cfg.novedades_activas;
      $('nov-segundos').value = nov.cfg.novedades_segundos || 10;
      const actual = novContenidoDe(nov.cfg.novedades, usuario.version || '',
                                    $('nov-idioma').value || 'es');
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
  // Se guarda EL IDIOMA ELEGIDO y se respeta el otro: si solo se
  // sobreescribiera la versión entera, escribir las novedades en catalán
  // borraría las de castellano.
  const cfgNov = (await api('/api/admin/novedades', {})).cfg.novedades || {};
  const version = usuario.version || '';
  const bloque = Object.assign({}, novContenidoDe(cfgNov, version, otroIdioma()));
  bloque.mejoras = contenido.Mejoras;
  bloque.funciones = contenido.Funciones;
  bloque.correcciones = contenido.Correcciones;
  const porIdioma = Object.assign({}, cfgNov);
  const viejoBloque = porIdioma[version];
  if (viejoBloque && (viejoBloque.es || viejoBloque.ca)) {
    porIdioma[version] = Object.assign({}, viejoBloque);
    porIdioma[version][$('nov-idioma').value || 'es'] = bloque;
  } else {
    // lo que había estaba escrito todo junto: es el de castellano
    porIdioma[version] = { es: ($('nov-idioma').value === 'ca' ? (viejoBloque || {}) : bloque),
                           ca: ($('nov-idioma').value === 'ca' ? bloque : {}) };
  }
  const r = await api('/api/admin/novedades', {
    novedades_activas: $('nov-activas').checked,
    novedades_segundos: +$('nov-segundos').value || 10,
    novedades: porIdioma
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
  const conClave = !!$('smtp-clave').value;
  const r = await api('/api/admin/smtp', {
    host: $('smtp-host').value, puerto: $('smtp-puerto').value,
    usuario: $('smtp-usuario').value, clave: $('smtp-clave').value
  }).catch(() => ({ ok: false }));
  if (!r.ok) {
    aviso(t('err.red'), true);
    return;
  }
  // El servidor dice si la contraseña de aplicación ha entrado en el disco:
  // así se sabe de verdad si se ha guardado, y no solo que el formulario se
  // ha enviado.
  aviso(r.claveGuardada ? t('admin.smtpGuardada')
                        : t('admin.smtpGuardadaSinClave'));
  $('smtp-clave').value = '';
  $('smtp-estado').textContent = t('admin.smtpConfigurado');
};

$('admin-resembrar').onclick = async () => {
  await api('/api/admin/resembrar', {}).catch(() => {});
  await pintarTodo();
  aviso(t('est.guardado'));
};

$('admin-probar-correo').onclick = async () => {
  const r = await api('/api/admin/probar-correo', {}).catch(() => ({ ok: false }));
  // Si falla, se enseña el MOTIVO (clave equivocada, red…): sin eso solo
  // decía «no» y no había manera de arreglarlo.
  aviso(r.ok ? t('admin.correoPruebaOk')
             : t('admin.correoPruebaMal') + (r.error ? ' · ' + r.error : ''),
        !r.ok);
};

/* ================= VISTA DE ESCUCHA ================= */
/* Tres formas de mirar lo que suena: carátula, ecualizador con el sonido real
 * y karaoke con la letra sincronizada. Se abre tocando la carátula o el
 * título del reproductor. */

let escModo = 'caratula';
let letraLineas = null;    // [{t, texto}] cuando la letra trae tiempos
let letraPlana = null;     // líneas sin tiempos
let audioCtx = null, analizador = null, freq = null, rafEsc = 0;

/* La canción que está sonando de verdad. La guarda pintarPlayer(), que es por
   donde pasa todo lo que se pone en pantalla. Hace falta porque el índice de
   la cola no siempre es el de la biblioteca: al reproducir un resultado de
   búsqueda, estado.indice apunta a ESA cola, y leer biblioteca[indice] daba
   otra canción (con su carátula y su letra) en la vista de escucha. */
let fichaActual = null;

function abrirEscucha() {
  if (estado.indice < 0 && !fichaActual) { aviso(t('est.vacio'), true); return; }
  $('escucha').hidden = false;
  actualizarEscucha(fichaActual || cancionSonando());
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
      g.addColorStop(0, '#8f74ff');
      g.addColorStop(1, 'rgba(143,116,255,.24)');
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
  /* Se descarga la canción que SUENA, no la que esté en esa posición de la
     biblioteca: la cola puede ser una búsqueda, un aleatorio o una lista, y
     `biblioteca[indice]` era otra canción. */
  const c = cancionSonando();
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
configurarProveedoresExternos();
manejarResultadoAuthExterno();