/* SoundDS — aplicación musical familiar.
 *
 * El reproductor NO se reescribe: se usa la máquina de estados validada del
 * laboratorio (lab/SoundDSPlayer.js). Este fichero solo la conecta con la
 * interfaz, el acceso de usuarios y el panel de administración.
 */

import { SoundDSPlayer, SoundDSState } from '../lab/SoundDSPlayer.js';
import { t, idioma, cambiarIdioma, aplicarTextos } from './i18n.js';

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
  return (c && c.portada) ? 'img/' + c.portada : SIN_CARATULA;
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
  if (usuario.pref && usuario.pref.vista) modoVista = usuario.pref.vista;
  $('btn-admin').hidden = usuario.rol !== 'admin';
  $('perfil-nombre').textContent = usuario.usuario;
  $('perfil-rol').textContent = usuario.rol === 'admin' ? 'Administrador' : 'Familiar (PRO)';
  /* El número de versión viene del servidor (version.txt): así no pueden
   * discrepar lo que ve el usuario y lo que responde la API. */
  const v = usuario.version || '';
  if ($('sistema-version')) $('sistema-version').textContent = v ? 'SoundDS ' + v : '—';
  if ($('ayuda-version')) $('ayuda-version').textContent = v ? 'SoundDS ' + v : 'SoundDS';
  pintarTodo();
}

/* ================= BIBLIOTECA ================= */
async function cargarBiblioteca() {
  const r = await api('/api/biblioteca');
  biblioteca = r.canciones || [];
  favoritos = new Set();
  const f = await api('/api/favoritos');
  (f.ids || []).forEach(id => favoritos.add(id));
}

function pintarTodo() {
  cargarBiblioteca().then(() => { pintarInicio(); pintarBiblioteca(); pintarFavoritos(); });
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
  </div>`;
}

function pintarInicio() {
  $('rejilla-inicio').innerHTML = biblioteca.length
    ? biblioteca.map(tarjetaHTML).join('')
    : `<div class="vacio">${t('est.vacio')}</div>`;
  enlazar($('rejilla-inicio'));
}

function pintarBiblioteca() {
  const caja = $('biblioteca-lista');
  const fn = modoVista === 'lista' ? filaHTML : tarjetaHTML;
  caja.className = modoVista === 'lista' ? 'lista' : 'rejilla';
  caja.innerHTML = biblioteca.length ? biblioteca.map(fn).join('')
                                      : `<div class="vacio">${t('est.vacio')}</div>`;
  document.querySelectorAll('.vistas-toggle .toggle').forEach(b =>
    b.classList.toggle('activo', b.dataset.modo === modoVista));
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
      reproducir(parseInt(el.dataset.i, 10));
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
}

function pintarBusqueda(q) {
  const caja = $('resultados');
  const txt = (q || '').trim().toLowerCase();
  if (!txt) { caja.innerHTML = ''; return; }
  const encontrados = biblioteca.filter(c =>
    (c.titulo + ' ' + c.artista + ' ' + c.album).toLowerCase().includes(txt));
  caja.className = modoVista === 'lista' ? 'lista' : 'rejilla';
  caja.innerHTML = encontrados.length
    ? encontrados.map(c => (modoVista === 'lista' ? filaHTML : tarjetaHTML)(c, biblioteca.indexOf(c))).join('')
    : `<div class="vacio">${t('est.sinResultados')}</div>`;
  enlazar(caja);
}

/* ================= REPRODUCTOR ================= */
const player = new SoundDSPlayer(audio, {
  seekStep: 10,
  onStateChange: () => actualizarBotonPlay(),
  onTrackEnded: () => siguienteAutomatico(),
  onError: (e) => aviso('Error de audio: ' + (e && e.message || e), true)
});

function reproducir(i, options) {
  if (i < 0 || i >= biblioteca.length) return;
  const c = biblioteca[i];
  estado.cola = biblioteca.slice();
  estado.indice = i;
  /* `audioUrl` es el campo que exige SoundDSPlayer.selectTrack(): sin él
   * devuelve null y la interfaz se queda en ▶ sin explicar nada. */
  player.selectTrack({
    id: c.id, titulo: c.titulo, artista: c.artista, album: c.album,
    audioUrl: 'audio/' + c.archivo, portada: portada(c)
  }, options);
  pintarPlayer(c);
  if (!$('escucha').hidden) actualizarEscucha(c);
  publicarMediaSession(c);
  api('/api/historial', { cancion: c.id, segundos: 0 }).catch(() => {});
}

function siguienteAutomatico() {
  if (estado.repeticion === 'una') { reproducir(estado.indice); return; }
  const ultimo = estado.indice >= biblioteca.length - 1;
  if (ultimo && estado.repeticion === 'no') { audio.pause(); return; }
  siguiente();
}

function siguiente() {
  if (estado.indice < 0) return;
  if (estado.aleatorio) {
    let n; do { n = Math.floor(Math.random() * biblioteca.length); }
    while (n === estado.indice && biblioteca.length > 1);
    reproducir(n);
  } else {
    reproducir((estado.indice + 1) % biblioteca.length);
  }
}

function anterior() {
  if (estado.indice < 0) return;
  reproducir((estado.indice - 1 + biblioteca.length) % biblioteca.length);
}

function pintarPlayer(c) {
  $('p-titulo').textContent = c.titulo;
  $('p-artista').textContent = c.artista;
  /* La caratula siempre visible en el reproductor: la de la canción y, si no
   * tiene o no llega, el dibujo del ecualizador. */
  const img = $('p-caratula');
  img.onerror = () => { img.onerror = null; img.src = SIN_CARATULA; };
  img.src = portada(c);
  img.alt = c.titulo;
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
    navigator.mediaSession.setActionHandler('pause', () => player.pause());
    navigator.mediaSession.setActionHandler('previoustrack', anterior);
    navigator.mediaSession.setActionHandler('nexttrack', siguiente);
  } catch (err) { console.warn('[SoundDS] MediaSession:', err); }
}

function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, m => ({'&':'&','<':'<','>':'>','"':'"'}[m])); }

/* ================= VISTAS ================= */
function irA(v) {
  document.querySelectorAll('.vista').forEach(s => s.classList.toggle('activa', s.dataset.vista === v));
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.toggle('activo', b.dataset.ir === v));
  $('tit-vista').textContent =
    v === 'inicio' ? t('nav.inicio') : v === 'buscar' ? t('nav.buscar')
    : v === 'biblioteca' ? t('nav.biblio') : v === 'favoritos' ? t('nav.fav') : 'SoundDS';
}

/* ================= EVENTOS ================= */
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
    aviso('Cuenta creada. Ya puedes entrar.');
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

$('p-play').onclick = () => {
  if (player.state === SoundDSState.PLAYING) player.pause();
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
});

$('campo-buscar').oninput = (ev) => pintarBusqueda(ev.target.value);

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

$('btn-salir').onclick = async () => { await api('/api/salir', {}).catch(() => {}); mostrarAcceso(); };
$('btn-perfil').onclick = () => { $('config').hidden = false; };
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
  for (const id of ['escucha', 'config', 'modal-clave', 'ayuda', 'admin']) {
    const el = $(id);
    if (el && !el.hidden) { el.hidden = true; return; }
  }
});

/* Tocar fuera de la caja también cierra, como en el resto de ventanas. */
[['ayuda', 'ayuda-cerrar'], ['admin', 'admin-cerrar'],
 ['modal-clave', 'mc-cerrar'], ['config', 'config-cerrar']]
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
  $('admin-usuarios').innerHTML = (u.usuarios || []).map(x => `<tr>
    <td>${esc(x.usuario)}</td><td>${esc(x.email || '—')}</td>
    <td>${esc(x.rol)}</td>
    <td><span class="etiqueta ${x.estado === 'activo' ? 'activo' : 'bloqueado'}">${esc(x.estado)}</span></td>
    <td>${x.usuario === usuario.usuario ? '' :
      `<button class="mini" data-bloq="${esc(x.usuario)}">${x.estado === 'activo' ? 'Bloquear' : 'Activar'}</button>`}</td>
  </tr>`).join('');
  $('admin-usuarios').querySelectorAll('[data-bloq]').forEach(b => {
    b.onclick = async () => {
      await api('/api/admin/usuario-estado', { usuario: b.dataset.bloq }).catch(() => {});
      await cargarAdmin();
    };
  });
  const c = await api('/api/admin/smtp').catch(() => ({}));
  if (c.host !== undefined) {
    $('smtp-host').value = c.host || '';
    $('smtp-puerto').value = c.puerto || 587;
    $('smtp-usuario').value = c.usuario || '';
    $('smtp-estado').textContent = c.host ? 'SMTP configurado.' : 'SMTP sin configurar.';
  }
  const cfg = await api('/api/admin/config').catch(() => ({}));
  if (cfg.cfg) $('admin-letras').checked = !!cfg.cfg.letras_internet;
}

$('admin-letras').onchange = async (ev) => {
  await api('/api/admin/config', { letras_internet: ev.target.checked }).catch(() => {});
  aviso(t('est.guardado'));
};

$('form-nuevo-usuario').onsubmit = async (ev) => {
  ev.preventDefault();
  const r = await api('/api/admin/crear-usuario', {
    usuario: $('nu-usuario').value, email: $('nu-correo').value, rol: $('nu-rol').value
  }).catch(() => ({ ok: false }));
  aviso(r.ok ? 'Usuario creado. Se le enviará su clave por correo si hay SMTP.' : (r.error || 'No se pudo crear.'));
  if (r.ok) { $('nu-usuario').value = $('nu-correo').value = ''; await cargarAdmin(); }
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
  aviso(r.ok ? 'Correo de prueba enviado.' : 'No se pudo enviar. Revisa el SMTP.', !r.ok);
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
  letraLineas = null;
  letraPlana = null;
  caja.innerHTML = `<p class="ayuda">${esc(t('esc.cargando'))}</p>`;
  nota.textContent = '';

  let r;
  try {
    r = await api('/api/letra?cancion=' + encodeURIComponent(c.id));
  } catch (e) {
    caja.innerHTML = `<div class="vacio">${esc(t('esc.sinRed'))}</div>`;
    return;
  }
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
  else if (r.origen === 'internet') nota.textContent = t('esc.letraInternet');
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
$('esc-play').onclick = () => {
  if (player.state === SoundDSState.PLAYING) player.pause(); else player.resume();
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

/* El contexto de audio puede quedar suspendido tras bloquear la pantalla:
 * cualquier toque lo vuelve a reanudar, o la pista dejaría de sonar. */
document.addEventListener('pointerdown', () => {
  if (audioCtx && audioCtx.state === 'suspended') audioCtx.resume();
});

/* ================= ARRANQUE ================= */
aplicarTextos();
comprobarSesion();