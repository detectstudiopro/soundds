/* SoundDS TV — página ligera para teles (Fire TV / Android TV).
 *
 * Fase 2 de «Ver en…»: la APK abre esta página y NO la app completa. Todo
 * aquí está pensado para una tele lenta y un mando:
 *   - Sin fondo animado, sin desenfoques, sin transiciones: HTML estático
 *     que se repinta por bloques. Las animaciones son de color, nada más.
 *   - Navegación 100 % por mando: los botones son <button> reales, el
 *     navegador ya mueve el foco con las flechas y OK hace click. Solo se
 *     añade un borde muy visible al elemento enfocado.
 *   - Música: el <audio> del propio documento; resolver = /api/resolver y
 *     el audio sale por /api/audio-remoto (el mismo camino de siempre).
 *   - Juegos: los 3 catálogos reales (famosas, anuncios) SIN blur animado
 *     ni fundidos: pista estática pixelada un instante y opciones grandes.
 *
 * Todo el texto va en el idioma del navegador (es/ca); si no, español.
 */

/* ===== utilidades ===== */
const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));
const esc = (s) => String(s == null ? '' : s)
  .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
  .replace(/"/g, '&quot;').replace(/'/g, '&#39;');

const ES = {
  buscar: 'Buscar', buscarPh: 'Canción o artista…',
  listas: 'Listas', juegos: 'Juegos', salir: 'Salir',
  reproducir: 'Reproducir lista', sinListas: 'No tienes listas todavía.',
  sinResultados: 'Sin resultados. Prueba con otra palabra.',
  buscando: 'Buscando…', jugar: '¡Jugar!', otraRonda: 'Otra ronda',
  acertada: '¡Sí! Era «{t}»', fallo: 'Era «{t}» de {a}',
  adivinaCancion: 'Adivina la canción', adivinaAnuncio: 'Adivina el anuncio',
  karaoke: 'Karaoke', pronto: 'Pronto: ábrelo en el móvil o el ordenador',
  sonando: 'Sonando', marcador: 'Marcador', puntos: 'puntos',
  racha: 'racha', aciertos: 'aciertos', entrar: 'Entrar',
  cargarMas: 'Más resultados', eligeLista: 'Elige una lista',
};
const CA = {
  buscar: 'Cercar', buscarPh: 'Cançó o artista…',
  listas: 'Llistes', juegos: 'Jocs', salir: 'Sortir',
  reproducir: 'Reproduir llista', sinListas: 'Encara no tens llistes.',
  sinResultados: 'Cap resultat. Prova amb una altra paraula.',
  buscando: 'Cercant…', jugar: 'A jugar!', otraRonda: 'Una altra ronda',
  acertada: 'Sí! Era «{t}»', fallo: 'Era «{t}» de {a}',
  adivinaCancion: 'Endevina la cançó', adivinaAnuncio: 'Endevina l\'anunci',
  karaoke: 'Karaoke', pronto: 'De pressa: obre-la al mòbil o l\'ordinador',
  sonando: 'Sonant', marcador: 'Marcador', puntos: 'punts',
  racha: 'ratxa', aciertos: 'encerts', entrar: 'Entrar',
  cargarMas: 'Més resultats', eligeLista: 'Tria una llista',
};const T = (navigator.language || '').toLowerCase().startsWith('ca') ? CA : ES;
const t = (k) => T[k] || k;

/* ===== sesión ===== */
/* La sesión va por COOKIE (la misma que la app completa: soundds_sesion):
   el servidor no acepta cabeceras raras y así la tele entra igual que el
   ordenador. El login hace POST /api/entrar y el servidor manda la cookie
   (Set-Cookie, misma raíz de dominio). */
let credenciales = null;
try { credenciales = JSON.parse(localStorage.getItem('soundds.tv.cred') || 'null'); } catch (e) {}
let token = credenciales && credenciales.usuario ? credenciales.usuario : null;

async function api(ruta, datos) {
  const cab = { 'Content-Type': 'application/json' };
  const r = await fetch(ruta, {
    method: datos ? 'POST' : 'GET',
    headers: cab,
    credentials: 'same-origin',
    body: datos ? JSON.stringify(datos) : undefined,
  });
  if (r.status === 401) { mostrarLogin(); throw new Error('sin sesión'); }
  return r.json();
}

/* ===== estado de reproducción ===== */
const audio = $('#audio');
let cola = [];
let indice = -1;
let juegaLista = null;

function fichaActual() { return cola[indice] || null; }

function urlDeAudio(r) {
  if (!r) return '';
  if (r.tipo !== 'remoto') return r.url || '';
  return '/api/audio-remoto?url=' + encodeURIComponent(r.url) +
    (r.mime ? '&mime=' + encodeURIComponent(r.mime) : '');
}

async function reproducir(ficha) {
  try {
    const r = await api('/api/resolver', { ficha });
    if (!r || !r.ok) { diEstado(r && r.error ? r.error : 'sin audio'); return; }
    audio.src = urlDeAudio(r);
    try { await audio.play(); } catch (e) { /* autoplay: mando ya dio OK */ }
    pintarSonando(ficha);
  } catch (e) { diEstado('error de red'); }
}

/* La carátula grande de la ficha (el resolvedor no la manda siempre): la
   pide al mismo paso del sistema que usa la app completa, /api/caratula. */
function caratulaDe(f) {
  if (f.portada) return f.portada;
  if (f.fuente === 'youtube' && (f.referencia || f.id_externo)) {
    return '/api/caratula?url=https%3A%2F%2Fi.ytimg.com%2Fvi%2F' +
      encodeURIComponent(f.referencia || f.id_externo) + '%2Fhqdefault.jpg';
  }
  return 'img/sin-caratula.svg';
}

function pintarSonando(f) {
  $('#sonando-titulo').textContent = f.titulo || '';
  $('#sonando-artista').textContent = f.artista || '';
  $('#rep-titulo').textContent = f.titulo || '';
  $('#rep-artista').textContent = f.artista || '';
  const p = caratulaDe(f);
  $('#sonando-img').src = p;
  $('#rep-img').src = p;
  $('#sonando').hidden = false;
}

/* ===== reproductor grande estilo Spotify ===== */
function fmt(s) {
  s = Math.max(0, Math.floor(s || 0));
  return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
}
function repSincronizar() {
  const d = audio.duration || 0, c = audio.currentTime || 0;
  $('#rep-barra-dentro').style.width = (d ? (c / d * 100) : 0) + '%';
  $('#rep-t-actual').textContent = fmt(c);
  $('#rep-t-total').textContent = fmt(d);
}
audio.addEventListener('timeupdate', () => {
  if (!$('#reproduciendo').hidden) repSincronizar();
  if (!audio.paused) $('#mini-play').textContent = '⏸';
  else $('#mini-play').textContent = '▶';
  const rp = $('#rep-play');
  if (rp) rp.textContent = audio.paused ? '▶' : '⏸';
});
function repAbrir() {
  if (!fichaActual()) return;
  $('#reproduciendo').hidden = false;
  repSincronizar();
  $('#rep-play').focus();
}
function repCerrar() {
  $('#reproduciendo').hidden = true;
  $('#sonando-abrir').focus();
}
$('#sonando-abrir').onclick = repAbrir;
$('#sonando-img').onclick = repAbrir;
$('#rep-cerrar').onclick = repCerrar;
$('#rep-barra').onclick = (e) => {
  if (!audio.duration) return;
  const r = e.currentTarget.getBoundingClientRect();
  audio.currentTime = (e.clientX - r.left) / r.width * audio.duration;
};
function playPause() { if (audio.paused) { audio.play().catch(() => {}); } else audio.pause(); }
function siguienteDeCola() {
  if (indice >= 0 && indice + 1 < cola.length) {
    indice++; reproducir(cola[indice]);
  } else if (cola.length) { indice = 0; reproducir(cola[0]); }
}
function anteriorDeCola() {
  if (indice > 0) { indice--; reproducir(cola[indice]); }
  else if (cola.length) { indice = cola.length - 1; reproducir(cola[indice]); }
}
$('#mini-play').onclick = playPause;
$('#mini-next').onclick = siguienteDeCola;
$('#mini-prev').onclick = anteriorDeCola;
$('#rep-play').onclick = playPause;
$('#rep-next').onclick = siguienteDeCola;
$('#rep-prev').onclick = anteriorDeCola;
audio.addEventListener('ended', () => { if (cola.length > 1) siguienteDeCola(); });

/* ===== barra de navegación (3 secciones) ===== */
const secciones = ['buscar', 'listas', 'juegos'];
function irA(nombre) {
  secciones.forEach(s => { $('#pan-' + s).hidden = s !== nombre; });
  $$('#nav button').forEach(b =>
    b.classList.toggle('activo', b.dataset.sec === nombre));
  const primero = $('#pan-' + nombre).querySelector('button, input');
  if (primero) primero.focus();
}

$('#nav').addEventListener('click', (e) => {
  const b = e.target.closest('button[data-sec]');
  if (b) irA(b.dataset.sec);
});

/* ===== BUSCAR ===== */
let buscadorT = 0;
let ultimaConsulta = '';
$('#buscador').addEventListener('input', () => {
  clearTimeout(buscadorT);
  const texto = $('#buscador').value.trim();
  if (texto.length < 2) return;
  buscadorT = setTimeout(() => buscar(texto), 600);
});
$('#buscador').addEventListener('keydown', (e) => {
  if (e.key === 'Enter') {
    const texto = $('#buscador').value.trim();
    if (texto.length >= 2) buscar(texto);
  }
});

async function buscar(texto) {
  diEstado(t('buscando'));
  ultimaConsulta = texto;
  let r;
  try { r = await api('/api/buscar?q=' + encodeURIComponent(texto) + '&limite=12'); }
  catch (e) { return; }
  const caja = $('#resultados');
  const lista = (r && r.resultados) || [];
  if (!lista.length) {
    caja.innerHTML = '<p class="vacio">' + esc(t('sinResultados')) + '</p>';
    return;
  }
  caja.innerHTML = lista.map((c, i) => { c._i = i; return botonCancion(c, 'res-' + i); }).join('');
  caja.querySelectorAll('[data-ficha]').forEach(b => {
    b.onclick = () => {
      cola = lista.map(fichaDe); indice = Number(b.dataset.indice); juegaLista = null;
      reproducir(cola[indice]);
    };
  });
  diEstado('');
}

function botonCancion(c, extra) {
  return `<button class="fila" data-ficha="1" data-indice="${c._i != null ? c._i : ''}">
    <span class="portada-mini" ${c.portada ? `style="background-image:url('${esc(c.portada)}')"` : ''}></span>
    <span class="textos"><b>${esc(c.titulo || '')}</b><small>${esc(c.artista || '')}</small></span>
    <small class="duracion">${c.duracion ? Math.round(c.duracion / 60) + ' min' : ''}</small>
  </button>`;
}

function fichaDe(c) {
  return {
    id: c.id || (c.fuente === 'youtube' || c.video ? 'yt_' + (c.referencia || c.id_externo || c.video || '') : ''),
    fuente: c.fuente || 'youtube',
    archivo: c.archivo || '', referencia: c.referencia || c.video || '',
    previa: c.previa || '', id_externo: c.id_externo || c.video || '',
    titulo: c.titulo || '', artista: c.artista || '', duracion: c.duracion || 0,
    inicio: c.inicio || 0,
  };
}

/* ===== LISTAS ===== */
async function cargarListas() {
  let r;
  try { r = await api('/api/listas'); } catch (e) { return; }
  const caja = $('#pan-listas .lista-caja');
  const listas = (r && r.listas) || [];
  if (!listas.length) {
    caja.innerHTML = '<p class="vacio">' + esc(t('sinListas')) + '</p>';
    return;
  }
  caja.innerHTML = listas.map(l =>
    `<button class="fila" data-lista="${esc(l.id)}">
       <span class="textos"><b>${esc(l.nombre || '')}</b></span>
       <small>${esc(t('reproducir'))}</small>
     </button>`).join('');
  caja.querySelectorAll('[data-lista]').forEach(b => {
    b.onclick = () => abrirLista(b.dataset.lista);
  });
}

async function abrirLista(id) {
  diEstado('…');
  let r;
  try { r = await api('/api/lista?id=' + encodeURIComponent(id)); } catch (e) { return; }
  const canciones = (r && r.canciones) || [];
  if (!canciones.length) { diEstado('vacía'); return; }
  cola = canciones.map(fichaDe); indice = 0; juegaLista = id;
  reproducir(cola[0]);
  const caja = $('#resultados');
  caja.innerHTML = `<p class="vacio"><b>${esc((r.lista && r.lista.nombre) || '')}</b></p>` +
    canciones.map((c, i) => { c._i = i; return botonCancion(c, 'lis-' + i); }).join('');
  caja.querySelectorAll('[data-ficha]').forEach(b => {
    b.onclick = () => { indice = Number(b.dataset.indice); reproducir(cola[indice]); };
  });
  irA('buscar');
  diEstado('');
}

/* ===== JUEGOS ===== */
/* Los 3, sin efectos pesados. El audio va por el MISMO <audio> global: el
   resolvedor normal da la URL (el audio real del anuncio sale de YouTube
   igual que una canción). Las opciones son 4 botones grandes. */

let juegoActivo = null;       // 'adivina' | 'anuncio'
let juegoPuntos = 0, juegoRacha = 0, juegoAciertos = 0, juegoRondas = 0;
let juegoTemporizador = 0;
let juegoOps = [];

function juegoPantalla(titulo) {
  $('#pan-juegos').hidden = true;
  $('#juego-tv').hidden = false;
  $('#juego-tv-titulo').textContent = titulo;
  $('#juego-tv-caja').innerHTML = '';
  $('#juego-tv-marcador').textContent =
    t('puntos') + ': ' + juegoPuntos + ' · ' + t('racha') + ': ' + juegoRacha;
  $('#juego-tv-salir').focus();
}

function juegoCerrar() {
  clearTimeout(juegoTemporizador);
  audio.pause(); audio.removeAttribute('src'); audio.load();
  $('#juego-tv').hidden = true;
  $('#pan-juegos').hidden = false;
  juegoActivo = null;
  $('#pan-juegos').querySelector('button').focus();
}

$('#juego-tv-salir').onclick = juegoCerrar;

function juegoPintarPregunta(pregunta, imagenUrl) {
  $('#juego-tv-caja').innerHTML = `
    ${imagenUrl ? `<img id="juego-tv-img" src="${esc(imagenUrl)}" alt="">` : ''}
    <p class="pregunta">${esc(pregunta)}</p>
    <div id="juego-tv-ops">${juegoOps.map((o, i) =>
      `<button class="op" data-op="${i}">${esc(o.texto)}</button>`).join('')}</div>`;
  $('#juego-tv-caja').querySelectorAll('.op').forEach(b => {
    b.onclick = () => responderJuego(Number(b.dataset.op), b);
  });
  const primero = $('#juego-tv-caja').querySelector('.op');
  if (primero) primero.focus();
}

function responderJuego(i, boton) {
  const op = juegoOps[i];
  if (!op || op.resuelta) return;
  juegoOps.forEach(o => { o.resuelta = true; });
  const acierto = !!op.correcta;
  if (acierto) { juegoPuntos += 100 + juegoRacha * 10; juegoRacha++; juegoAciertos++; }
  else juegoRacha = 0;
  juegoRondas++;
  $('#juego-tv-marcador').textContent =
    t('puntos') + ': ' + juegoPuntos + ' · ' + t('racha') + ': ' + juegoRacha;
  $$('#juego-tv-caja .op').forEach((b, j) => {
    b.disabled = true;
    if (juegoOps[j].correcta) b.classList.add('acierto');
    else if (j === i) b.classList.add('fallo');
  });
  clearTimeout(juegoTemporizador);
  audio.pause();
  const siguiente = document.createElement('button');
  siguiente.className = 'siguiente';
  siguiente.textContent = t('otraRonda');
  siguiente.onclick = () => juegoActivo === 'adivina' ? rondaAdivina() : rondaAnuncio();
  $('#juego-tv-caja').appendChild(siguiente);
  siguiente.focus();
}

/* --- Adivina la canción: suena 6 s de una FAMOSA (audio real) --- */
async function rondaAdivina() {
  juegoPantalla(t('adivinaCancion'));
  const cat = window.FAMOSAS_CANCIONES || [];
  if (cat.length < 4) { diEstado('catálogo sin cargar'); return; }
  const correcta = cat[Math.floor(Math.random() * cat.length)];
  const despistes = [];
  while (despistes.length < 3) {
    const c = cat[Math.floor(Math.random() * cat.length)];
    if (c !== correcta && !despistes.includes(c)) despistes.push(c);
  }
  juegoOps = [{ texto: correcta.titulo + ' — ' + correcta.artista, correcta: true },
    ...despistes.map(c => ({ texto: c.titulo + ' — ' + c.artista, correcta: false }))]
    .sort(() => Math.random() - 0.5);
  juegoPintarPregunta('¿Qué canción suena?', null);
  await reproducirJuego(fichaDe({
    fuente: 'youtube', video: correcta.video,
    titulo: correcta.titulo, artista: correcta.artista,
  }));
  clearTimeout(juegoTemporizador);
  juegoTemporizador = setTimeout(() => { try { audio.pause(); } catch (e) {} }, 6500);
}

/* --- Adivina el anuncio: suena 8 s desde el jingle, fotograma estático --- */
async function rondaAnuncio() {
  juegoPantalla(t('adivinaAnuncio'));
  const cat = window.ANUNCIOS_DATA || [];
  if (cat.length < 4) { diEstado('catálogo sin cargar'); return; }
  const correcta = cat[Math.floor(Math.random() * cat.length)];
  const despistes = [];
  while (despistes.length < 3) {
    const c = cat[Math.floor(Math.random() * cat.length)];
    if (c !== correcta && !despistes.includes(c)) despistes.push(c);
  }
  juegoOps = [{ texto: correcta.marca, correcta: true },
    ...despistes.map(c => ({ texto: c.marca, correcta: false }))]
    .sort(() => Math.random() - 0.5);
  juegoPintarPregunta('¿Qué marca anunciaba?', 'https://i.ytimg.com/vi/' + correcta.video + '/hqdefault.jpg');
  await reproducirJuego(fichaDe({
    fuente: 'youtube', video: correcta.video,
    titulo: 'Anuncio ' + correcta.marca, inicio: correcta.inicio || 0,
  }));
  clearTimeout(juegoTemporizador);
  juegoTemporizador = setTimeout(() => { try { audio.pause(); } catch (e) {} }, 8500);
}

async function reproducirJuego(ficha) {
  try {
    const r = await api('/api/resolver', { ficha });
    if (r && r.ok) {
      audio.src = urlDeAudio(r);
      if (ficha.inicio) {
        // El jingle del anuncio empieza en «inicio» segundos: se salta al
        // cargar (los metadatos llegan en cuanto hay audio suficiente).
        const saltar = () => { try { audio.currentTime = ficha.inicio;
                                    audio.removeEventListener('loadedmetadata', saltar); } catch (e) {} };
        audio.addEventListener('loadedmetadata', saltar);
      }
      try { await audio.play(); } catch (e) {}
    }
  } catch (e) {}
}

$$('.juego-boton').forEach(b => {
  b.onclick = () => {
    if (b.dataset.juego === 'karaoke') { abrirKaraoke(); return; }
    juegoPuntos = 0; juegoRacha = 0; juegoAciertos = 0; juegoRondas = 0;
    juegoActivo = b.dataset.juego;
    if (juegoActivo === 'adivina') rondaAdivina(); else rondaAnuncio();
  };
});

/* ===== KARAOKE TV (letra sincronizada gigante, SIN micro) =====
 * El micro se lleva en el móvil o el ordenador: en la tele, cantas tú
 * siguiendo la letra. Parse LRC propio (el de la app vive dentro de
 * app.js, que aquí no se carga: la página es ligera a propósito). */
let karaokeLineas = [];      // [{t, texto}] ordenadas
let karaokeTimer = 0;

function parseLRC(txt) {
  const out = [];
  (txt || '').split(/\r?\n/).forEach(linea => {
    const marcas = [...linea.matchAll(/\[(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?\]/g)];
    const texto = linea.replace(/\[[^\]]*\]/g, '').trim();
    if (!marcas.length || !texto) return;
    marcas.forEach(m => out.push({
      t: (+m[1]) * 60 + (+m[2]) + (m[3] ? Number('0.' + m[3]) : 0),
      texto,
    }));
  });
  return out.sort((a, b) => a.t - b.t);
}

async function abrirKaraoke() {
  const f = fichaActual();
  if (!f || !f.id) { diEstado('Pon una canción primero (Buscar o Listas)'); return; }
  diEstado('Cargando letra…');
  let r;
  try { r = await api('/api/letra?cancion=' + encodeURIComponent(f.id)); }
  catch (e) { return; }
  diEstado('');
  karaokeLineas = parseLRC(r && r.letra);
  $('#karaoke-tv').hidden = false;
  $('#pan-juegos').hidden = true;
  $('#karaoke-tv-salir').focus();
  if (!karaokeLineas.length) {
    $('#k-prev').textContent = '';
    $('#k-activa').textContent = f.titulo || '';
    $('#k-activa').className = 'k-sin';
    $('#k-sig').textContent = 'Sin letra sincronizada para esta canción';
    return;
  }
  $('#k-activa').className = 'k-linea activa';
  clearInterval(karaokeTimer);
  karaokeTimer = setInterval(pintarKaraoke, 200);
  pintarKaraoke();
}

function pintarKaraoke() {
  if (audio.paused) return;    // en pausa la letra se congela: es lo natural
  const pos = audio.currentTime;
  let i = -1;
  for (let j = 0; j < karaokeLineas.length; j++) {
    if (karaokeLineas[j].t <= pos + 0.2) i = j; else break;
  }
  const activa = i >= 0 ? karaokeLineas[i].texto : '';
  const prev = i > 0 ? karaokeLineas[i - 1].texto : '';
  const sig = (i >= 0 && i + 1 < karaokeLineas.length) ? karaokeLineas[i + 1].texto : '';
  const a = $('#k-activa');
  if (a.textContent !== activa) a.textContent = activa;
  $('#k-prev').textContent = prev;
  $('#k-sig').textContent = sig;
}

function cerrarKaraoke() {
  clearInterval(karaokeTimer);
  $('#karaoke-tv').hidden = true;
  $('#pan-juegos').hidden = false;
  $('#pan-juegos').querySelector('button').focus();
}
$('#karaoke-tv-salir').onclick = cerrarKaraoke;

/* ===== estado ===== */
function diEstado(texto) { $('#estado').textContent = texto; }

/* ===== LOGIN ===== */
function mostrarLogin() {
  $('#login').hidden = false;
  $('#app').hidden = true;
  $('#login-usuario').focus();
}
$('#login-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const usuario = $('#login-usuario').value.trim();
  const clave = $('#login-clave').value;
  if (!usuario || !clave) return;
  try {
    const r = await fetch('/api/entrar', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify({ usuario, clave }),
    });
    const d = await r.json();
    if (d && d.ok) {
      token = usuario;
      localStorage.setItem('soundds.tv.cred', JSON.stringify({ usuario }));
      $('#login').hidden = true;
      $('#app').hidden = false;
      arrancar();
    } else {
      $('#login-error').textContent = 'Usuario o clave incorrectos';
    }
  } catch (err) { $('#login-error').textContent = 'Error de red'; }
});

/* ===== arranque ===== */
async function arrancar() {
  $('#nav-buscar').textContent = t('buscar');
  $('#nav-listas').textContent = t('listas');
  $('#nav-juegos').textContent = t('juegos');
  $('#buscador').placeholder = t('buscarPh');
  cargarListas();
  irA('buscar');
  $('#buscador').focus();
}
if (token) arrancar(); else mostrarLogin();
