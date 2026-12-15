/* SoundDS TV — página ligera para teles (Fire TV / Android TV).
 *
 * Todo lo que se ve es SVG/CSS puro: cero imágenes que descargar,
 * nítido a cualquier distancia y ligero hasta en una tele vieja.
 *
 * Idiomas: catalán POR DEFECTO (Albert, 15/12/2026), con interruptor
 * en Ajustes; se recuerda en localStorage. Todos los textos —incluidos
 * los juegos y los avisos— están traducidos.
 */

/* ===== utilidades ===== */
const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));
function esc(s) {
      /* TABLA de escape REAL. La tabla estaba rota: mapeaba & a & y < a <,
     así que no se escapaba NADA salvo el apóstrofo, y cualquier texto de
     usuario (nombre de lista, usuario, título de canción…) entraba crudo
     en el HTML y en el SVG. Corregido el 21/11/2026, descubierto al
     verificar el SVG de las gráficas de administración. */
  var TABLA = {
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;'
  };
  return String(s == null ? '' : s).replace(/[&<>"']/g, function (m) { return TABLA[m]; });
}
/* ===== idioma ===== */
let idioma = 'ca';
try { idioma = localStorage.getItem('soundds.tv.idioma') || 'ca'; } catch (e) {}
if (idioma !== 'ca' && idioma !== 'es') idioma = 'ca';

const TX = {
  ca: { buscar: 'Cercar', buscarPh: 'Cançó o artista…', listas: 'Llistes',
    juegos: 'Jocs', ajustes: 'Ajustes', salir: 'Sortir',
    reproducir: 'Reproduir llista', sinListas: 'Encara no tens llistes.',
    sinResultados: 'Cap resultat.', buscando: 'Cercant…',
    otraRonda: 'Una altra ronda', acertada: 'Sí! Era «{t}»',
    fallo: 'Era «{t}» de {a}', adivinaCancion: 'Endevina la cançó',
    adivinaCancionD: "Suena 6 segons d'un èxit conegut",
    adivinaAnuncio: "Endevina l'anunci",
    adivinaAnuncioD: "Suena 8 segons d'un anunci de la tele",
    karaoke: 'Karaoke', karaokeD: 'La lletra de la cançó, sincronitzada',
    marcaSub: 'La teva música a la tele', puntos: 'punts', racha: 'ratxa',
    aciertos: 'encerts', insignia: 'Joc', usuarioPh: 'Usuari',
    clavePh: 'Contrasenya', entrar: 'Entrar',
    errorClave: 'Usuari o contrasenya incorrectes', errorRed: 'Error de xarxa',
    cargarLetra: 'Carregant lletra…',
    sinLetra: 'Aquesta cançó no té lletra sincronitzada',
    ponCancion: 'Posa una cançó primer (Cercar o Llistes)',
    sinAudio: 'sense àudio', errorRedAudio: 'error de xarxa',
    preguntaCancion: 'Quina cançó sona?',
    preguntaMarca: 'Quina marca anunciava?', cerrar: 'Tancar',
    idiomaTit: 'Idioma', idiomaAyuda: "El català és l'idioma per defecte. Es recorda la pròxima vegada.", },
  es: { buscar: 'Buscar', buscarPh: 'Canción o artista…', listas: 'Listas',
    juegos: 'Juegos', ajustes: 'Ajustes', salir: 'Salir',
    reproducir: 'Reproducir lista', sinListas: 'Todavía no tienes listas.',
    sinResultados: 'Sin resultados.', buscando: 'Buscando…',
    otraRonda: 'Otra ronda', acertada: '¡Sí! Era «{t}»',
    fallo: 'Era «{t}» de {a}', adivinaCancion: 'Adivina la canción',
    adivinaCancionD: 'Suenan 6 segundos de un éxito conocido',
    adivinaAnuncio: 'Adivina el anuncio',
    adivinaAnuncioD: 'Suenan 8 segundos de un anuncio de la tele',
    karaoke: 'Karaoke', karaokeD: 'La letra de la canción, sincronizada',
    marcaSub: 'Tu música en la tele', puntos: 'puntos', racha: 'racha',
    aciertos: 'aciertos', insignia: 'Juego', usuarioPh: 'Usuario',
    clavePh: 'Contraseña', entrar: 'Entrar',
    errorClave: 'Usuario o contraseña incorrectos', errorRed: 'Error de red',
    cargarLetra: 'Cargando letra…',
    sinLetra: 'Esta canción no tiene letra sincronizada',
    ponCancion: 'Pon una canción primero (Buscar o Listas)',
    sinAudio: 'sin audio', errorRedAudio: 'error de red',
    preguntaCancion: '¿Qué canción suena?',
    preguntaMarca: '¿Qué marca anunciaba?', cerrar: 'Cerrar',
    idiomaTit: 'Idioma', idiomaAyuda: 'El español es el idioma. Se recuerda la próxima vez.', },
};
const t = (k) => (TX[idioma] && TX[idioma][k] !== undefined) ? TX[idioma][k] : (TX.ca[k] || k);

/* ===== sesión (cookie, igual que la app completa) ===== */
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

function fichaActual() { return cola[indice] || null; }

function urlDeAudio(r) {
  if (!r) return '';
  if (r.tipo !== 'remoto') return r.url || '';
  return '/api/audio-remoto?url=' + encodeURIComponent(r.url) +
    (r.mime ? '&mime=' + encodeURIComponent(r.mime) : '');
}

/* La carátula la pasa NUESTRO servidor (la del sistema). */
function caratulaDe(f) {
  if (f.portada && /^https?:/.test(f.portada)) {
    return '/api/caratula?url=' + encodeURIComponent(f.portada);
  }
  if (f.portada) return f.portada;
  const vid = (f.fuente === 'youtube') ? (f.referencia || f.id_externo || f.video || '') : '';
  if (vid) {
    return '/api/caratula?url=' +
      encodeURIComponent('https://i.ytimg.com/vi/' + vid + '/hqdefault.jpg');
  }
  return 'img/sin-caratula.svg';
}

async function reproducir(ficha) {
  try {
    const r = await api('/api/resolver', { ficha });
    if (!r || !r.ok) { diEstado(r && r.error ? r.error : t('sinAudio')); return; }
    audio.src = urlDeAudio(r);
    try { await audio.play(); } catch (e) { /* autoplay: mando ya dio OK */ }
    pintarSonando(ficha);
  } catch (e) { diEstado(t('errorRedAudio')); }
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

/* ===== barra de navegación (secciones) ===== */
const secciones = ['buscar', 'listas', 'juegos', 'ajustes'];
function irA(nombre) {
  secciones.forEach(s => { $('#pan-' + s).hidden = s !== nombre; });
  $$('#nav button').forEach(b =>
    b.classList.toggle('activo', b.dataset.sec === nombre));
  const primero = $('#pan-' + nombre).querySelector('button, input');
  if (primero) primero.focus();
}

/* ===== traducir toda la interfaz ===== */
function pintarTextos() {
  document.documentElement.lang = idioma;
  $('#nav-buscar').textContent = t('buscar');
  $('#nav-listas').textContent = t('listas');
  $('#nav-juegos').textContent = t('juegos');
  $('#nav-ajustes').textContent = t('ajustes');
  $('#buscador').placeholder = t('buscarPh');
  $('#rep-cerrar').textContent = '✕ ' + t('cerrar');
  $('#j-cancion-tit').textContent = t('adivinaCancion');
  $('#j-cancion-desc').textContent = t('adivinaCancionD');
  $('#j-anuncio-tit').textContent = t('adivinaAnuncio');
  $('#j-anuncio-desc').textContent = t('adivinaAnuncioD');
  $('#j-karaoke-tit').textContent = t('karaoke');
  $('#j-karaoke-desc').textContent = t('karaokeD');
  ['cancion', 'anuncio', 'karaoke'].forEach(j => {
    $('#ins-' + j).textContent = t('insignia');
  });
  $('#aj-idioma-tit').textContent = t('idiomaTit');
  $('#aj-idioma-ayuda').textContent = t('idiomaAyuda');
  $('#aj-ca').textContent = 'Català';
  $('#aj-es').textContent = 'Español';
  $('#aj-ca').classList.toggle('activo', idioma === 'ca');
  $('#aj-es').classList.toggle('activo', idioma === 'es');
  $('#login-usuario').placeholder = t('usuarioPh');
  $('#login-clave').placeholder = t('clavePh');
  $('#login-boton').textContent = t('entrar');
  $('#login-sub').textContent = t('marcaSub');
  $('#marca-sub').textContent = t('marcaSub');
}
$('#nav').addEventListener('click', (e) => {
  const b = e.target.closest('button[data-sec]');
  if (b) irA(b.dataset.sec);
});
$$('#pan-ajustes button[data-idioma]').forEach(b => {
  b.onclick = () => {
    idioma = b.dataset.idioma;
    try { localStorage.setItem('soundds.tv.idioma', idioma); } catch (e) {}
    pintarTextos();
    cargarListas();   // los textos de la lista se repintan también
  };
});

/* ===== BUSCAR ===== */
let buscadorT = 0;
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
  let r;
  try { r = await api('/api/buscar?q=' + encodeURIComponent(texto) + '&limite=12'); }
  catch (e) { return; }
  const caja = $('#resultados');
  const lista = (r && r.resultados) || [];
  if (!lista.length) {
    caja.innerHTML = '<p class="vacio">' + esc(t('sinResultados')) + '</p>';
    diEstado('');
    return;
  }
  caja.innerHTML = lista.map((c, i) => { c._i = i; return botonCancion(c); }).join('');
  caja.querySelectorAll('[data-ficha]').forEach(b => {
    b.onclick = () => {
      cola = lista.map(fichaDe); indice = Number(b.dataset.indice);
      reproducir(cola[indice]);
    };
  });
  diEstado('');
}

function botonCancion(c) {
  const p = caratulaDe(fichaDe(c));
  return `<button class="fila" data-ficha="1" data-indice="${c._i != null ? c._i : ''}">
    <span class="portada-mini" style="background-image:url('${esc(p)}')"></span>
    <span class="textos"><b>${esc(c.titulo || '')}</b><small>${esc(c.artista || '')}</small></span>
    <small class="duracion">${c.duracion ? Math.round(c.duracion / 60) + ' min' : ''}</small>
  </button>`;
}

/* Normaliza lo que venga del buscador o de una lista a una ficha válida. */
function fichaDe(c) {
  return {
    id: c.id || (c.video ? 'yt_' + c.video : ''),
    fuente: c.fuente || 'youtube',
    archivo: c.archivo || '', referencia: c.referencia || c.video || '',
    previa: c.previa || '', id_externo: c.id_externo || c.video || '',
    titulo: c.titulo || '', artista: c.artista || '', duracion: c.duracion || 0,
    portada: c.portada || '', video: c.video || '', inicio: c.inicio || 0,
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
       <span class="textos"><b>${esc(l.nombre || '')}</b>
       <small>${esc(t('reproducir'))}</small></span>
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
  if (!canciones.length) { diEstado(''); return; }
  const fichas = canciones.map(fichaDe);
  cola = fichas; indice = 0;
  reproducir(fichas[0]);
  const caja = $('#resultados');
  caja.innerHTML = `<p class="titulo-seccion">${esc((r.lista && r.lista.nombre) || '')}</p>` +
    canciones.map((c, i) => { c._i = i; return botonCancion(c); }).join('');
  caja.querySelectorAll('[data-ficha]').forEach(b => {
    b.onclick = () => { indice = Number(b.dataset.indice); reproducir(cola[indice]); };
  });
  irA('buscar');
  diEstado('');
}

/* ===== reproductor grande ===== */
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
  const nom = audio.paused ? '▶' : '⏸';
  $('#mini-play').textContent = nom;
  $('#rep-play').textContent = nom;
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
  if (cola.length && indice + 1 < cola.length) { indice++; reproducir(cola[indice]); }
  else if (cola.length) { indice = 0; reproducir(cola[0]); }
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

/* ===== JUEGOS ===== */
let juegoActivo = null;       // 'adivina' | 'anuncio'
let juegoPuntos = 0, juegoRacha = 0;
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

function juegoPintarPregunta(pregunta) {
  $('#juego-tv-caja').innerHTML =
    `<p style="font-size:30px;margin:8px 0 20px">${esc(pregunta)}</p>
     <div id="juego-tv-ops" style="display:grid;grid-template-columns:1fr 1fr;gap:16px;width:min(920px,94vw)">
     ${juegoOps.map((o, i) => `<button class="op" data-op="${i}"
        style="padding:22px;font-size:25px;text-align:center">${esc(o.texto)}</button>`).join('')}
     </div>`;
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
  if (op.correcta) { juegoPuntos += 100 + juegoRacha * 10; juegoRacha++; }
  else juegoRacha = 0;
  $('#juego-tv-marcador').textContent =
    t('puntos') + ': ' + juegoPuntos + ' · ' + t('racha') + ': ' + juegoRacha;
  $$('#juego-tv-caja .op').forEach((b, j) => {
    b.disabled = true;
    if (juegoOps[j].correcta) b.style.background = 'linear-gradient(120deg,#1d4a34,#123322)';
    else if (j === i) b.style.background = 'linear-gradient(120deg,#4a1d28,#33121a)';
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

async function reproducirJuego(ficha) {
  try {
    const r = await api('/api/resolver', { ficha });
    if (r && r.ok) {
      audio.src = urlDeAudio(r);
      if (ficha.inicio) {
        const saltar = () => { try { audio.currentTime = ficha.inicio;
          audio.removeEventListener('loadedmetadata', saltar); } catch (e) {} };
        audio.addEventListener('loadedmetadata', saltar);
      }
      try { await audio.play(); } catch (e) {}
    }
  } catch (e) {}
}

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
  juegoPintarPregunta(t('preguntaCancion'));
  await reproducirJuego(fichaDe({ video: correcta.video,
    titulo: correcta.titulo, artista: correcta.artista }));
  clearTimeout(juegoTemporizador);
  juegoTemporizador = setTimeout(() => { try { audio.pause(); } catch (e) {} }, 6500);
}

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
  juegoPintarPregunta(t('preguntaMarca'));
  await reproducirJuego(fichaDe({ video: correcta.video,
    titulo: 'Anuncio ' + correcta.marca, inicio: correcta.inicio || 0 }));
  clearTimeout(juegoTemporizador);
  juegoTemporizador = setTimeout(() => { try { audio.pause(); } catch (e) {} }, 8500);
}

$$('.juego-boton').forEach(b => {
  b.onclick = () => {
    if (b.dataset.juego === 'karaoke') { abrirKaraoke(); return; }
    juegoPuntos = 0; juegoRacha = 0;
    juegoActivo = b.dataset.juego;
    if (juegoActivo === 'adivina') rondaAdivina(); else rondaAnuncio();
  };
});

/* ===== KARAOKE TV (letra sincronizada, sin micro) ===== */
let karaokeLineas = [];
let karaokeTimer = 0;

function parseLRC(txt) {
  const out = [];
  (txt || '').split(/\r?\n/).forEach(linea => {
    const marcas = [...linea.matchAll(/\[(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?\]/g)];
    const texto = linea.replace(/\[[^\]]*\]/g, '').trim();
    if (!marcas.length || !texto) return;
    marcas.forEach(m => out.push({
      t: (+m[1]) * 60 + (+m[2]) + (m[3] ? Number('0.' + m[3]) : 0), texto,
    }));
  });
  return out.sort((a, b) => a.t - b.t);
}

async function abrirKaraoke() {
  const f = fichaActual();
  if (!f || !f.id) { diEstado(t('ponCancion')); return; }
  diEstado(t('cargarLetra'));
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
    $('#k-sig').textContent = t('sinLetra');
    return;
  }
  $('#k-activa').className = 'k-linea activa';
  clearInterval(karaokeTimer);
  karaokeTimer = setInterval(pintarKaraoke, 200);
  pintarKaraoke();
}

function pintarKaraoke() {
  if (audio.paused) return;
  const pos = audio.currentTime;
  let i = -1;
  for (let j = 0; j < karaokeLineas.length; j++) {
    if (karaokeLineas[j].t <= pos + 0.2) i = j; else break;
  }
  $('#k-activa').textContent = i >= 0 ? karaokeLineas[i].texto : '';
  $('#k-prev').textContent = i > 0 ? karaokeLineas[i - 1].texto : '';
  $('#k-sig').textContent =
    (i >= 0 && i + 1 < karaokeLineas.length) ? karaokeLineas[i + 1].texto : '';
}
function cerrarKaraoke() {
  clearInterval(karaokeTimer);
  $('#karaoke-tv').hidden = true;
  $('#pan-juegos').hidden = false;
  $('#pan-juegos').querySelector('button').focus();
}
$('#karaoke-tv-salir').onclick = cerrarKaraoke;

/* ===== LOGIN ===== */
function diEstado(texto) { $('#estado').textContent = texto; }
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
      $('#login-error').textContent = t('errorClave');
    }
  } catch (err) { $('#login-error').textContent = t('errorRed'); }
});

/* ===== arranque ===== */
async function arrancar() {
  /* OJO: al volver a abrir la app con la sesión recordada (localStorage),
     el login NO pasa por el formulario y esta caja seguía oculta: la tele
     se quedaba en negro (cazada el 15/12/2026 probando como una tele). */
  $('#app').hidden = false;
  pintarTextos();
  cargarListas();
  irA('buscar');
  $('#buscador').focus();
}
if (token) arrancar(); else mostrarLogin();
