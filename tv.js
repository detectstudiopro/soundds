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

/* La tele abre SIEMPRE arriba del todo. Sin esto, el navegador recuerda
   dónde estaba la visita pasada y la app aparece a media página: sin
   cabecera, sin menú y con el buscador al final (fallo visto en
   producción el 16/12/2026). */
try { if ('scrollRestoration' in history) history.scrollRestoration = 'manual'; } catch (e) {}
function arribaDelTodo() {
  window.scrollTo(0, 0);
  requestAnimationFrame(() => window.scrollTo(0, 0));
}

const TX = {
  ca: { buscar: 'Cercar', buscarPh: 'Cançó o artista…', listas: 'Llistes',
    juegos: 'Jocs', ajustes: 'Ajustos', salir: 'Sortir',
    reproducir: 'Reproduir llista', sinListas: 'Encara no tens llistes.',
    sinResultados: 'Cap resultat.', buscando: 'Cercant…',
    otraRonda: 'Una altra ronda', acertada: 'Sí! Era «{t}»',
    fallo: 'Era «{t}» de {a}', adivinaCancion: 'Endevina la cançó',
    adivinaCancionD: "Sonen 6 segons d'un èxit conegut",
    adivinaArtista: "Endevina l'artista",
    adivinaArtistaD: 'Sonen 6 segons i tries qui canta',
    adivinaDecada: 'Endevina la dècada',
    adivinaDecadaD: 'De quina època és aquesta cançó?',
    adivinaAnuncio: "Endevina l'anunci",
    adivinaAnuncioD: "Sonen 8 segons d'un anunci de la tele",
    siguienteLinea: 'La línia següent', siguienteLineaD: 'Llegeix la frase i tria què ve després',
    preguntaSiguiente: 'Què ve després de «{l}»?',
    listaMisteriosa: 'De quina llista és?', listaMisteriosaD: 'Escolta i tria la llista correcta',
    preguntaLista: 'De quina llista és aquesta cançó?',
    originalVersion: 'Original o versió', originalVersionD: 'Escolta i tria: és l’original o una versió?',
    preguntaOriginal: 'És l’original o una versió?',
    opcionOriginal: 'L’original — {a}', opcionVersion: 'Versió — {a}',
    relampago: 'Mode llampec', relampagoD: 'Només 3 segons! Punts dobles',
    heroTit: 'Música i jocs, espectacular',
    heroSub: 'Escolta les teves cançons, juga amb el presentador i canta a casa.',
    heroJugar: '▶ Jugar ara', heroJuegos: 'Tots els jocs', heroListas: 'Les meves llistes',
    heroJuegosTit: 'Jocs destacats', heroListasTit: 'Les teves llistes', heroPicksTit: 'Per començar',
    chipTodo: 'Tot', chipMusica: 'Música', chipJuegos: 'Jocs', heroEyebrow: 'Joc destacat', heroArtistasTit: 'Artistes per començar',
    bingo: 'Bingo musical', bingoD: 'Escolta i marca la cançó',
    bingoEscolta: 'Quina cançó sona? Marca-la!',
    bingoCompleto: 'Bingo! Has omplert el cartró',
    ruleta: 'Ruleta de la música', ruletaD: "Una cançó a l'atzar de les teves llistes",
    ruletaToca: 'Prem el botó i mira on cau',
    girar: 'Gira la ruleta', girarOtra: 'Gira una altra vegada',
    karaoke: 'Karaoke', karaokeD: 'La lletra de la cançó, sincronitzada',
    marcaSub: 'Música i jocs a la tele', puntos: 'punts', racha: 'ratxa',
    aciertos: 'encerts', insignia: 'Joc', usuarioPh: 'Usuari',
    clavePh: 'Contrasenya', entrar: 'Entrar',
    errorClave: 'Usuari o contrasenya incorrectes', errorRed: 'Error de xarxa',
    verClave: 'Mostrar contrasenya', ocultarClave: 'Amagar contrasenya',
    errorEspera: 'Massa intents. Espera {n} min i torna-ho a provar.',
    codiBoton: 'Entrar amb codi',
    codiAjuda: 'Al mòbil, ja dins de SoundDS, obre soundds.duckdns.org/tv-codi.html i posa aquest codi:',
    codiCaducat: 'El codi ha caducat. Torna a prémer «Entrar amb codi».',
    errorPrueba: 'La teva prova gratuïta ha acabat.',
    cargarLetra: 'Carregant lletra…',
    sinLetra: 'Aquesta cançó no té lletra sincronitzada',
    sinSonido: "No s'ha sentit res. Prova «Una altra ronda».",
    keTitulo: 'Tria una cançó', kePh: 'Cerca una cançó o un artista…',
    keTotes: 'Totes', keCa: 'Catalanes', keEs: 'Espanyoles', keEn: 'Estrangeres',
    keNoLetra: 'sense karaoke', keNada: 'Cap cançó trobada.',
    keTria: 'Tria una bandera per començar.',
    keAvisa: "Aquesta cançó encara no té karaoke. Prova'n una altra.",
    juegoSalir: 'Sortir del joc',
    sesionTit: 'Sessió', sesionAviso: 'Tanca la sessió perquè entri una altra persona.',
    sesionBoton: 'Tancar sessió', salirAviso: "Si no es tanca, prem 'Enrere' al comandament.",
    ponCancion: 'Posa una cançó primer (Cercar o Llistes)',
    sinAudio: 'sense àudio', errorRedAudio: 'error de xarxa',
    preguntaCancion: 'Quina cançó sona?',
    preguntaArtista: 'Qui canta aquesta cançó?',
    preguntaDecada: 'De quina dècada és?',
    preguntaMarca: 'Quina marca anunciava?', cerrar: 'Tancar',
    puntsAra: 'Ara: {n} punts', puntsGuanyats: '+{n} punts', puntsPerduts: '−{n} punts',
    modeSol: 'Joc sol', modeSolD: 'Tu contra el presentador',
    modeGrup: 'Joc en grup', modeGrupD: 'Torns, rànquing i guanyador final',
    quantsJugadors: 'Quants jugadors?', nomJugador: 'Nom del jugador {n}',
    jugadorN: 'Jugador {n}', comencar: 'Començar', tornDe: 'Torn de {n}',
    ranking: 'Rànquing', metaPunts: 'Primer a 5.000 punts guanya el joc',
    guanyadorJoc: 'Guanyador del joc', guanyadorFinal: 'Guanyador final',
    seguentJoc: 'Següent joc', tornarJugar: 'Tornar a jugar',
    jocsGuanyats: 'jocs guanyats', jocDe: 'Joc {i} de {n}',
    sortirGrup: 'Sortir del grup · Joc sol',
    restablirJoc: 'Restablir joc', restablirSegur: 'Segur? Esborra grup i punts',
    modeCapSol: 'Sol · {n} punts', modeCapGrup: 'Grup · Podi: {p}',
    carregantSo: 'Preparant el so…',
    idiomaTit: 'Idioma', idiomaAyuda: "El català és l'idioma per defecte. Es recorda la pròxima vegada.",
    appTit: 'Aplicació', version: 'Versió',
    repNo: 'Sense repetició', repLista: 'Repetint la llista', repUna: 'Repetint aquesta cançó',
    aleSi: 'Aleatori activat', aleNo: 'Aleatori desactivat',
    saltando: 'Aquesta cançó no sona, passo a la següent…', cargandoCancion: 'Preparant la cançó…', },
  es: { buscar: 'Buscar', buscarPh: 'Canción o artista…', listas: 'Listas',
    juegos: 'Juegos', ajustes: 'Ajustes', salir: 'Salir',
    reproducir: 'Reproducir lista', sinListas: 'Todavía no tienes listas.',
    sinResultados: 'Sin resultados.', buscando: 'Buscando…',
    otraRonda: 'Otra ronda', acertada: '¡Sí! Era «{t}»',
    fallo: 'Era «{t}» de {a}', adivinaCancion: 'Adivina la canción',
    adivinaCancionD: 'Suenan 6 segundos de un éxito conocido',
    adivinaArtista: 'Adivina el artista',
    adivinaArtistaD: 'Suenan 6 segundos y eliges quién canta',
    adivinaDecada: 'Adivina la década',
    adivinaDecadaD: '¿De qué época es esta canción?',
    adivinaAnuncio: 'Adivina el anuncio',
    adivinaAnuncioD: 'Suenan 8 segundos de un anuncio de la tele',
    siguienteLinea: 'La línea siguiente', siguienteLineaD: 'Lee la frase y elige qué viene después',
    preguntaSiguiente: '¿Qué viene después de «{l}»?',
    listaMisteriosa: '¿De qué lista es?', listaMisteriosaD: 'Escucha y elige la lista correcta',
    preguntaLista: '¿De qué lista es esta canción?',
    originalVersion: 'Original o versión', originalVersionD: 'Escucha y elige: ¿es el original o una versión?',
    preguntaOriginal: '¿Es el original o una versión?',
    opcionOriginal: 'El original — {a}', opcionVersion: 'La versión — {a}',
    relampago: 'Modo relámpago', relampagoD: '¡Solo 3 segundos! Puntos dobles',
    heroTit: 'Música y juegos, espectacular',
    heroSub: 'Escucha tus canciones, juega con el presentador y canta en casa.',
    heroJugar: '▶ Jugar ahora', heroJuegos: 'Todos los juegos', heroListas: 'Mis listas',
    heroJuegosTit: 'Juegos destacados', heroListasTit: 'Tus listas', heroPicksTit: 'Para empezar',
    chipTodo: 'Todo', chipMusica: 'Música', chipJuegos: 'Juegos', heroEyebrow: 'Juego destacado', heroArtistasTit: 'Artistas para empezar',
    bingo: 'Bingo musical', bingoD: 'Escucha y marca la canción',
    bingoEscolta: '¿Qué canción suena? ¡Márcala!',
    bingoCompleto: '¡Bingo! Has llenado el cartón',
    ruleta: 'Ruleta de la música', ruletaD: 'Una canción al azar de tus listas',
    ruletaToca: 'Pulsa el botón y mira dónde cae',
    girar: 'Gira la ruleta', girarOtra: 'Gira otra vez',
    karaoke: 'Karaoke', karaokeD: 'La letra de la canción, sincronizada',
    marcaSub: 'Música y juegos en la tele', puntos: 'puntos', racha: 'racha',
    aciertos: 'aciertos', insignia: 'Juego', usuarioPh: 'Usuario',
    clavePh: 'Contraseña', entrar: 'Entrar',
    errorClave: 'Usuario o contraseña incorrectos', errorRed: 'Error de red',
    verClave: 'Mostrar contraseña', ocultarClave: 'Ocultar contraseña',
    errorEspera: 'Demasiados intentos. Espera {n} min y vuelve a probarlo.',
    codiBoton: 'Entrar con código',
    codiAjuda: 'En el móvil, ya dentro de SoundDS, abre soundds.duckdns.org/tv-codi.html y pon este código:',
    codiCaducat: 'El código ha caducado. Vuelve a pulsar «Entrar con código».',
    errorPrueba: 'Tu prueba gratuita ha terminado.',
    cargarLetra: 'Cargando letra…',
    sinLetra: 'Esta canción no tiene letra sincronizada',
    sinSonido: 'No ha sonado nada. Prueba «Otra ronda».',
    keTitulo: 'Elige una canción', kePh: 'Busca una canción o un artista…',
    keTotes: 'Todas', keCa: 'Catalanas', keEs: 'Españolas', keEn: 'Extranjeras',
    keNoLetra: 'sin karaoke', keNada: 'Ninguna canción encontrada.',
    keTria: 'Elige una bandera para empezar.',
    keAvisa: 'Esta canción todavía no tiene karaoke. Prueba con otra.',
    juegoSalir: 'Salir del juego',
    sesionTit: 'Sesión', sesionAviso: 'Cierra la sesión para que entre otra persona.',
    sesionBoton: 'Cerrar sesión', salirAviso: 'Si no se cierra, pulsa «Atrás» en el mando.',
    ponCancion: 'Pon una canción primero (Buscar o Listas)',
    sinAudio: 'sin audio', errorRedAudio: 'error de red',
    preguntaCancion: '¿Qué canción suena?',
    preguntaArtista: '¿Quién canta esta canción?',
    preguntaDecada: '¿De qué década es?',
    preguntaMarca: '¿Qué marca anunciaba?', cerrar: 'Cerrar',
    puntsAra: 'Ahora: {n} puntos', puntsGuanyats: '+{n} puntos', puntsPerduts: '−{n} puntos',
    modeSol: 'Juego solo', modeSolD: 'Tú contra el presentador',
    modeGrup: 'Juego en grupo', modeGrupD: 'Turnos, ranking y ganador final',
    quantsJugadors: '¿Cuántos jugadores?', nomJugador: 'Nombre del jugador {n}',
    jugadorN: 'Jugador {n}', comencar: 'Empezar', tornDe: 'Turno de {n}',
    ranking: 'Ranking', metaPunts: 'El primero en llegar a 5.000 puntos gana el juego',
    guanyadorJoc: 'Ganador del juego', guanyadorFinal: 'Ganador final',
    seguentJoc: 'Siguiente juego', tornarJugar: 'Volver a jugar',
    jocsGuanyats: 'juegos ganados', jocDe: 'Juego {i} de {n}',
    sortirGrup: 'Salir del grupo · Juego solo',
    restablirJoc: 'Restablecer juego', restablirSegur: '¿Seguro? Borra grupo y puntos',
    modeCapSol: 'Solo · {n} puntos', modeCapGrup: 'Grupo · Podio: {p}',
    carregantSo: 'Preparando el sonido…',
    idiomaTit: 'Idioma', idiomaAyuda: 'El español es el idioma. Se recuerda la próxima vez.',
    appTit: 'Aplicación', version: 'Versión',
    repNo: 'Sin repetición', repLista: 'Repitiendo la lista', repUna: 'Repitiendo esta canción',
    aleSi: 'Aleatorio activado', aleNo: 'Aleatorio desactivado',
    saltando: 'Esta canción no suena, paso a la siguiente…', cargandoCancion: 'Preparando la canción…', },
};

/* Las 7 tarjetas de Jocs: [id, título, descripción] */
const JUEGOS_TEXTO = [
  ['cancion', 'adivinaCancion', 'adivinaCancionD'],
  ['artista', 'adivinaArtista', 'adivinaArtistaD'],
  ['decada', 'adivinaDecada', 'adivinaDecadaD'],
  ['anuncio', 'adivinaAnuncio', 'adivinaAnuncioD'],
  ['siguiente', 'siguienteLinea', 'siguienteLineaD'],
  ['lista', 'listaMisteriosa', 'listaMisteriosaD'],
  ['original', 'originalVersion', 'originalVersionD'],
  ['relampago', 'relampago', 'relampagoD'],
  ['bingo', 'bingo', 'bingoD'],
  ['ruleta', 'ruleta', 'ruletaD'],
  ['karaoke', 'karaoke', 'karaokeD'],
];
const t = (k) => (TX[idioma] && TX[idioma][k] !== undefined) ? TX[idioma][k] : (TX.ca[k] || k);

/* ===== sesión (cookie, igual que la app completa) ===== */
let credenciales = null;
try { credenciales = JSON.parse(localStorage.getItem('soundds.tv.cred') || 'null'); } catch (e) {}
let token = credenciales && credenciales.usuario ? credenciales.usuario : null;

async function api(ruta, datos) {
  const cab = { 'Content-Type': 'application/json' };
  /* Tope de espera (21/12/2026): en la tele vieja una petición colgada
     dejaba la app muda esperando para siempre. 15 s y a otra cosa. */
  let senal;
  try {
    const ctl = new AbortController();
    senal = ctl.signal;
    setTimeout(() => { try { ctl.abort(); } catch (e) {} }, 15000);
  } catch (e) {}
  const r = await fetch(ruta, {
    method: datos ? 'POST' : 'GET',
    headers: cab,
    credentials: 'same-origin',
    signal: senal,
    body: datos ? JSON.stringify(datos) : undefined,
  });
  if (r.status === 401) { mostrarLogin(); throw new Error('sin sesión'); }
  return r.json();
}

/* Ningún fallo en silencio (21/12/2026): la TV avisaba en pantalla pero
   no reportaba al servidor, así que un fallo en la tele era invisible en
   el log. Mismo freno que la app: máximo 10 por sesión y sin repetir. */
const _fallosTv = new Set();
function reportarFallo(motivo, detalle, ficha) {
  const clave = String(motivo) + '|' + String(detalle).slice(0, 80);
  if (_fallosTv.has(clave) || _fallosTv.size >= 10) return;
  _fallosTv.add(clave);
  try {
    fetch('/api/reporte-fallo', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify({
        motivo: 'tv-' + String(motivo || '').slice(0, 50),
        detalle: String(detalle || '').slice(0, 140),
        cancion: String((ficha && ficha.id) || '').slice(0, 40),
      }),
    }).catch(() => {});
  } catch (e) {}
}

/* ===== estado de reproducción ===== */
const audio = $('#audio');
/* Error del elemento de audio (formato, red): se reporta con la ficha que
   sonaba; el silencio de despertarAudio no cuenta. */
audio.addEventListener('error', () => {
  if (!audio.src || audio.src.indexOf('data:') === 0) return;
  const err = audio.error;
  reportarFallo('audio', 'codigo ' + (err ? err.code : '?') + ' ' +
    ((err && err.message) || ''), fichaActual());
  /* Y no quedarse muda: salto a la siguiente con aviso (21/12/2026). */
  if (!enJuegoOKaraoke() && cola.length > 1 && saltosSeguidos < 3) {
    saltosSeguidos++;
    diEstado(t('saltando'));
    setTimeout(() => siguienteDeCola(true), 600);
  } else if (!enJuegoOKaraoke()) diEstado(t('sinAudio'));
});
let cola = [];
let indice = -1;
/* Repetición y aleatorio tipo Spotify (21/12/2026, pedido de Albert):
   repeticion 'no' | 'lista' | 'una'; se recuerdan en la tele. */
let repeticion = 'no', aleatorio = false;
try {
  repeticion = localStorage.getItem('soundds.tv.repeticion') || 'no';
  aleatorio = localStorage.getItem('soundds.tv.aleatorio') === '1';
} catch (e) {}
if (['no', 'lista', 'una'].indexOf(repeticion) < 0) repeticion = 'no';
let saltosSeguidos = 0;   /* saltos por error seguidos: tope, sin bucle */
let intentoSonar = 0;     /* generación: un intento viejo no pisa al nuevo */
let vigilante = 0;        /* temporizador anti-mudez */

/* En la tele el navegador solo deja sonar lo que empiece con un TOQUE de
   verdad. Al abrir un juego se esperan unos segundos a que el servidor
   resuelva la canción, y cuando por fin se llama a play() el gesto del
   mando ya ha caducado: NO SUENA NADA (Albert, 16/12/2026, Fire TV).
   Un silencio de una milésima en el primer toque «despierta» el elemento
   de audio y ya suena todo lo de después. */
let audioDespierto = false;
function despertarAudio() {
  if (audioDespierto) return;
  /* Si ya suena algo, no hay nada que despertar: tocar el src aquí
     reiniciaba la canción y la dejaba en pausa (21/12/2026). */
  if (!audio.paused && audio.currentTime > 0) { audioDespierto = true; return; }
  audioDespierto = true;
  const silencio = 'data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=';
  const guardado = audio.src;
  try {
    audio.src = silencio;
    audio.muted = true;
    const p = audio.play();
    const volver = () => {
      try { audio.pause(); audio.muted = false; if (guardado) audio.src = guardado; } catch (e) {}
    };
    if (p && p.then) p.then(volver, () => { audio.muted = false; });
    else volver();
  } catch (e) {}
}
['pointerdown', 'keydown', 'submit'].forEach((ev) =>
  document.addEventListener(ev, despertarAudio, { passive: true }));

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
  if (f.portada) {
    return /^https?:|^\/|^img\//.test(f.portada)
      ? f.portada
      : '/img/' + String(f.portada).replace(/^\.\//, '');
  }
  const vid = (f.fuente === 'youtube') ? (f.referencia || f.id_externo || f.video || '') : '';
  if (vid) {
    return '/api/caratula?url=' +
      encodeURIComponent('https://i.ytimg.com/vi/' + vid + '/hqdefault.jpg');
  }
  return 'img/sin-caratula.svg';
}

/* ===== DIRECCIONES YA RESUELVAS (la tele no espera a YouTube) =====
   Mismo problema que en la web (18/12/2026): la primera canción de una
   lista tardaba ~6,5 s en sonar porque la dirección se resolvía AL PULSAR.
   Aquí se resuelve AL ABRIR, y mientras suena una ya se prepara la que
   viene, así «siguiente» y el salto automático del final no hacen hueco. */
const precargasTv = new Map();      // clave -> {t, r} dirección ya resuelta
const precargandoTv = new Map();    // clave -> promesa en vuelo (sin repetir)
const PRECARGA_TV_TTL = 8 * 60000;  // 8 min: menos que la caché del servidor

function claveFicha(f) {
  return String((f && (f.id || f.video || f.referencia || f.id_externo
                       || f.titulo)) || '');
}

/* La dirección de ESTA ficha, compartida: si ya está en vuelo se espera a la
   misma promesa en vez de pedirla otra vez (abrir la lista y pulsar la
   primera canción es UNA sola petición). */
function direccionDe(f) {
  if (!f) return Promise.resolve(null);
  const k = claveFicha(f);
  if (!k) return Promise.resolve(null);
  const g = precargasTv.get(k);
  if (g && Date.now() - g.t < PRECARGA_TV_TTL) return Promise.resolve(g.r);
  let p = precargandoTv.get(k);
  if (!p) {
    p = api('/api/resolver', { ficha: f })
      .then((r) => {
        if (r && r.ok) {
          precargasTv.set(k, { t: Date.now(), r });
          while (precargasTv.size > 40) {
            precargasTv.delete(precargasTv.keys().next().value);
          }
        }
        return r || null;
      })
      .catch((e) => { reportarFallo('resolver', (e && e.message) || e, f); return null; })
      .finally(() => { precargandoTv.delete(k); });
    precargandoTv.set(k, p);
  }
  return p;
}

/* Las TRES primeras de lo que se acaba de abrir (lista, búsqueda, inicio):
   así el primer play no espera a YouTube. */
function precargarTv(lista, n) {
  try {
    (lista || []).slice(0, n || 3).forEach((f) => { if (f) direccionDe(f); });
  } catch (e) {}
}

/* Nunca muda ni esperando eternamente (21/12/2026): si resolver falla,
   si el audio da error o si a los 12 s no ha empezado a sonar, se avisa
   y se salta a la siguiente (máximo 3 saltos seguidos, como la app
   móvil). En juegos y karaoke no se salta: manda su propio flujo. */
function enJuegoOKaraoke() {
  return !!juegoActivo || !$('#karaoke-tv').hidden || !$('#karaoke-elegir').hidden;
}
function falloYSaltar(ficha, motivo) {
  reportarFallo('reproducir', motivo, ficha);
  if (enJuegoOKaraoke() || cola.length < 2 || saltosSeguidos >= 3) {
    diEstado(t('sinAudio'));
    return;
  }
  saltosSeguidos++;
  diEstado(t('saltando'));
  setTimeout(() => siguienteDeCola(true), 600);
}
function vigilarArranque(ficha, intento) {
  clearTimeout(vigilante);
  vigilante = setTimeout(() => {
    if (intento !== intentoSonar) return;
    if (audio.paused || audio.currentTime < 0.2) {
      falloYSaltar(ficha, 'no arranca en 12 s');
    }
  }, 12000);
}
audio.addEventListener('playing', () => {
  saltosSeguidos = 0;
  clearTimeout(vigilante);
  diEstado('');
});

async function reproducir(ficha) {
  const intento = ++intentoSonar;
  diEstado(t('cargandoCancion'));
  pintarSonando(ficha);
  /* La que viene se resuelve mientras se resuelve ESTA: sin ella, «siguiente»
     y el salto automático del final esperaban ~6,5 s (18/12/2026). */
  try { if (cola[indice + 1]) precargarTv([cola[indice + 1]], 1); } catch (e) {}
  try {
    /* Audio ya precargado en el dispositivo (karaoke): se reproduce desde
       la caché, al instante y sin depender de la red. */
    const ya = await keAudioCachado(ficha.video || ficha.referencia || ficha.id_externo);
    if (intento !== intentoSonar) return;
    if (ya) {
      try {
        const prev = audio.src;
        if (prev && prev.indexOf('blob:') === 0) URL.revokeObjectURL(prev);
      } catch (e) {}
      audio.src = ya;
      vigilarArranque(ficha, intento);
      try { await audio.play(); } catch (e) { /* el mando ya dio OK */ }
      return;
    }
    /* Misma dirección que la precarga (si estaba preparada, aquí no se pide
       otra vez: se comparte la promesa). */
    const r = await direccionDe(ficha);
    if (intento !== intentoSonar) return;
    if (!r || !r.ok) {
      falloYSaltar(ficha, (r && r.error) || 'sin dirección');
      return;
    }
    audio.src = urlDeAudio(r);
    vigilarArranque(ficha, intento);
    try { await audio.play(); } catch (e) { /* autoplay: mando ya dio OK */ }
  } catch (e) {
    if (intento === intentoSonar) falloYSaltar(ficha, (e && e.message) || e);
  }
}
function pintarSonando(f) {
  $('#sonando-titulo').textContent = f.titulo || '';
  $('#sonando-artista').textContent = f.artista || '';
  $('#rep-titulo').textContent = f.titulo || '';
  $('#rep-artista').textContent = f.artista || '';
  const p = caratulaDe(f);
  $('#sonando-img').src = p;
  $('#rep-img').src = p;
  const fondoRep = $('#rep-fondo');
  if (fondoRep) fondoRep.style.backgroundImage = p ? `url("${p}")` : 'none';
  $('#sonando').hidden = false;
}

/* ===== barra de navegación (secciones) ===== */
const secciones = ['buscar', 'listas', 'juegos', 'ajustes'];
function irA(nombre) {
  if (nombre === 'juegos') { presentadorPrecargar(); presentadorOcultar(); }
  else if (nombre === 'buscar') presentadorMostrar();
  else presentadorOcultar();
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
  JUEGOS_TEXTO.forEach(([id, titulo, desc]) => {
    const a = $('#j-' + id + '-tit'), b = $('#j-' + id + '-desc'), c = $('#ins-' + id);
    if (a) a.textContent = t(titulo);
    if (b) b.textContent = t(desc);
    if (c) c.textContent = t('insignia');
  });
  $('#aj-idioma-tit').textContent = t('idiomaTit');
  $('#aj-idioma-ayuda').textContent = t('idiomaAyuda');
  $('#aj-ca').textContent = 'Català';
  $('#aj-es').textContent = 'Español';
  $('#aj-ca').classList.toggle('activo', idioma === 'ca');
  $('#aj-es').classList.toggle('activo', idioma === 'es');
  $('#aj-app-tit').textContent = t('appTit');
  $('#aj-sesion-tit').textContent = t('sesionTit');
  $('#aj-sesion-ayuda').textContent = t('sesionAviso');
  $('#aj-sesion').textContent = t('sesionBoton');
  $('#aj-salir').textContent = t('salir');
  const salirJ = $('#juego-tv-salir');
  if (salirJ) salirJ.textContent = '✕ ' + t('juegoSalir');
  const salirG = $('#grup-sortir');
  if (salirG) salirG.textContent = '✕ ' + t('sortirGrup');
  const restablir = $('#joc-restablir');
  if (restablir && !restablir.dataset.segur) restablir.textContent = '↺ ' + t('restablirJoc');
  fetch('/version.txt').then((r) => r.text()).then((v) => {
    $('#aj-version').textContent = t('version') + ' ' + v.trim() + ' · SoundDS TV';
  }).catch(() => {});
  $('#login-usuario').placeholder = t('usuarioPh');
  $('#login-clave').placeholder = t('clavePh');
  $('#login-boton').textContent = t('entrar');
  $('#login-codi-boton').textContent = t('codiBoton');
  $('#login-codi-ajuda').textContent = t('codiAjuda');
  const ver = $('#login-ver-clave');
  if (ver) ver.setAttribute('aria-label',
    $('#login-clave').type === 'password' ? t('verClave') : t('ocultarClave'));
  $('#login-sub').textContent = t('marcaSub');
  $('#marca-sub').textContent = t('marcaSub');
  $('#hero-jugar').textContent = t('heroJugar');
  $('#hero-juegos').textContent = t('heroJuegos');
  $('#hc-cancion').textContent = t('adivinaCancion');
  $('#hc-artista').textContent = t('adivinaArtista');
  $('#hc-bingo').textContent = t('bingo');
  $('#hc-karaoke').textContent = t('karaoke');
  $('#hc-ruleta').textContent = t('ruleta');
  $('#hc-original').textContent = t('originalVersion');
  $('#hero-juegos-tit').textContent = t('heroJuegosTit');
  $('#hero-listas-tit').textContent = t('heroListasTit');
  $('#listas-tit').textContent = t('heroListasTit');
  $('#hero-picks-tit').textContent = t('heroPicksTit');
  $('#feat-eyebrow').textContent = t('heroEyebrow');
  $('#feat-tit').textContent = t('adivinaCancion');
  $('#feat-sub').textContent = t('adivinaCancionD');
  $('#chip-todo').textContent = t('chipTodo');
  $('#chip-musica').textContent = t('chipMusica');
  $('#chip-juegos').textContent = t('chipJuegos');
  $('#hero-artistas-tit').textContent = t('heroArtistasTit');
  $('#juegos-tit').textContent = t('juegos');
  pintarModeCapcalera();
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
/* «Tancar sessió»: se sale de la cuenta y se vuelve a la pantalla de
   entrada. Ya no está liado con el botón de salir de la app. */
$('#aj-sesion').onclick = async () => {
  try { await fetch('/api/salir', { method: 'POST', credentials: 'same-origin' }); } catch (e) {}
  try { localStorage.removeItem('soundds.tv.cred'); } catch (e) {}
  audio.pause();
  $('#sonando').hidden = true;
  mostrarLogin();
};

/* «Sortir»: se sale de la aplicación y se vuelve al menú de la tele.
   Tres vías en cascada (la primera que funcione gana):
     1. Puente nativo AndroidSalir.salir() (APK v0.2.3+)
     2. Navegación a soundds://salir — la APK lo intercepta
     3. window.close() + aviso (el navegador no siempre permite cerrar) */
$('#aj-salir').onclick = () => {
  try { audio.pause(); } catch (e) {}
  try { localStorage.removeItem('soundds.tv.karaokeVideos'); } catch (e) {}
  try {
    if (window.AndroidSalir && typeof window.AndroidSalir.salir === 'function') {
      window.AndroidSalir.salir();
      return;
    }
  } catch (e) {}
  /* Vía 2: la APK intercepta esta URL y cierra la actividad. En navegador
     normal la navegación falla silenciosamente (es un esquema inventado). */
  try { window.location.href = 'soundds://salir'; } catch (e) {}
  /* Vía 3: cierre clásico del navegador. */
  setTimeout(() => {
    try { window.open('', '_self'); window.close(); } catch (e) {}
    setTimeout(() => { if (!document.hidden) diEstado(t('salirAviso')); }, 600);
  }, 400);
};

/* ===== HERO DE INICIO ===== */
function heroMostrar(si) {
  const h = $('#hero-tv');
  if (h) h.hidden = !si;
}
$$('#hero-tv button[data-hero]').forEach((b) => {
  b.onclick = () => irA(b.dataset.hero);
});
/* El logo SoundDS vuelve al INICIO desde cualquier sección. */
const marcaInicio = $('#marca-inicio');
if (marcaInicio) {
  marcaInicio.onclick = () => irA('buscar');
  marcaInicio.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') { irA('buscar'); e.preventDefault(); }
  });
}
$$('#hero-tv [data-hero-juego]').forEach((b) => {
  b.onclick = () => {
    irA('juegos');
    presentadorPrecargar();
    const destino = $('.juego-boton[data-juego="' + b.dataset.heroJuego + '"]');
    if (destino) setTimeout(() => destino.click(), 250);
  };
});
$$('.chip').forEach((b) => {
  b.onclick = () => {
    $$('.chip').forEach((x) => x.classList.toggle('activo', x === b));
    const k = b.dataset.chip;
    if (k === 'juegos') irA('juegos');
    else if (k === 'musica') {
      const p = document.querySelector('#hero-picks .fila');
      if (p) { p.scrollIntoView({ block: 'center' }); p.focus(); }
    } else {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  };
});

/* ===== INICIO: artistas para empezar (círculos estilo Spotify) ===== */
function cargarArtistas() {
  const caja = $('#hero-artistas');
  const cat = window.FAMOSAS_CANCIONES || [];
  if (!caja || !cat.length) return;
  const vistos = new Set();
  const lista = [];
  for (const c of cat) {
    if (!c.artista || vistos.has(c.artista)) continue;
    vistos.add(c.artista);
    lista.push(c);
    if (lista.length >= 8) break;
  }
  caja.innerHTML = lista.map((c) => {
    const portada = caratulaDe(fichaDe({ video: c.video, titulo: c.titulo, artista: c.artista }));
    return `<button class="artista-tile" data-video="${esc(c.video)}" data-titulo="${esc(c.titulo || '')}" data-artista="${esc(c.artista)}"><img loading="lazy" decoding="async" src="${esc(portada)}" alt=""><b>${esc(c.artista)}</b></button>`;
  }).join('');
  caja.querySelectorAll('.artista-tile').forEach((b) => {
    b.onclick = () => {
      const f = fichaDe({ video: b.dataset.video, titulo: b.dataset.titulo, artista: b.dataset.artista });
      cola = [f]; indice = 0;
      // El inicio se queda a la vista: se reproduce con el mini-reproductor
      // abajo, como en las apps de música de verdad.
      reproducir(f);
    };
  });
}

let picksInicio = [];

/* ===== INICIO: listas y canciones para empezar (estilo Amazon Music) ===== */async function cargarInicio() {
  let listasInicio = [];
  try {
    const r = await api('/api/listas');
    const listas = (r && r.listas) || [];
    listasInicio = listas;
    const cajaL = $('#hero-listas-caja');
    if (cajaL) {
      if (!listas.length) {
        cajaL.innerHTML = '<p class="vacio">' + esc(t('sinListas')) + '</p>';
      } else {
        let html = '';
        for (const l of listas.slice(0, 4)) {
          let portada = '', n = 0;
          try {
            const det = await api('/api/lista?id=' + encodeURIComponent(l.id));
            const cs = (det && det.canciones) || [];
            n = cs.length;
            if (cs.length) portada = caratulaDe(fichaDe(cs[0]));
          } catch (e) {}
          const estilo = portada ? ` style="background-image:url('${esc(portada)}')"` : '';
          html += `<button class="lista-tile" data-hero-lista="${esc(l.id)}"><span class="lista-tile-img"${estilo}></span><b>${esc(l.nombre || '')}</b><small>${esc(t('reproducir'))}${n ? ' · ' + n : ''}</small></button>`;
        }
        cajaL.innerHTML = html;
        cajaL.querySelectorAll('[data-hero-lista]').forEach((b) => {
          b.onclick = () => abrirLista(b.dataset.heroLista);
        });
      }
    }
  } catch (e) {}
  try {
    let r = await api('/api/buscar?q=a&limite=8');
    let lista = (r && r.resultados) || [];
    if (!lista.length && listasInicio.length) {
      const det = await api('/api/lista?id=' + encodeURIComponent(listasInicio[0].id));
      lista = ((det && det.canciones) || []).slice(0, 8);
    }
    const cajaP = $('#hero-picks');
    picksInicio = lista;
    /* Las TRES primeras de «para empezar», ya resueltas. */
    precargarTv(lista.map(fichaDe), 3);
    if (cajaP) {
      if (lista.length) {
        cajaP.innerHTML = lista.map((c, i) => { c._i = i; return botonCancion(c); }).join('');
        cajaP.querySelectorAll('[data-ficha]').forEach((b) => {
          b.onclick = () => {
            cola = lista.map(fichaDe); indice = Number(b.dataset.indice);
            reproducir(cola[indice]);
          };
        });
      } else {
        const tit = $('#hero-picks-tit');
        if (tit) tit.hidden = true;
        cajaP.hidden = true;
      }
    }
  } catch (e) {}
}

/* ===== BUSCAR ===== */
let buscadorT = 0;
$('#buscador').addEventListener('input', () => {
  clearTimeout(buscadorT);
  const texto = $('#buscador').value.trim();
  if (texto.length < 2) {
    $('#resultados').innerHTML = '';
    heroMostrar(true);
    return;
  }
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
    heroMostrar(true);
    diEstado('');
    return;
  }
  caja.innerHTML = lista.map((c, i) => { c._i = i; return botonCancion(c); }).join('');
  heroMostrar(false);
  /* Las TRES primeras de la búsqueda, ya resueltas. */
  precargarTv(lista.map(fichaDe), 3);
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
  const caja = $('#pan-listas .rejilla-tiles');
  const listas = (r && r.listas) || [];
  if (!caja) return;
  if (!listas.length) {
    caja.innerHTML = '<p class="vacio">' + esc(t('sinListas')) + '</p>';
    return;
  }
  // Carátula de la primera canción de cada lista, en paralelo: la rejilla
  // se pinta de una vez y no canción a canción.
  const detalles = await Promise.all(listas.map(async (l) => {
    try { return await api('/api/lista?id=' + encodeURIComponent(l.id)); } catch (e) { return null; }
  }));
  caja.innerHTML = listas.map((l, i) => {
    const cs = (detalles[i] && detalles[i].canciones) || [];
    const portada = cs.length ? caratulaDe(fichaDe(cs[0])) : '';
    const estilo = portada ? ` style="background-image:url('${esc(portada)}')"` : '';
    return `<button class="lista-tile" data-lista="${esc(l.id)}"><span class="lista-tile-img"${estilo}></span><b>${esc(l.nombre || '')}</b><small>${esc(t('reproducir'))}${cs.length ? ' · ' + cs.length : ''}</small></button>`;
  }).join('');
  caja.querySelectorAll('[data-lista]').forEach((b) => {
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
  /* Las TRES primeras, ya resueltas mientras se pinta la lista: el primer
     play (lo normal: la primera) no espera a YouTube (18/12/2026). */
  precargarTv(fichas, 3);
  reproducir(fichas[0]);
  const caja = $('#resultados');
  caja.innerHTML = `<p class="titulo-seccion">${esc((r.lista && r.lista.nombre) || '')}</p>` +
    canciones.map((c, i) => { c._i = i; return botonCancion(c); }).join('');
  caja.querySelectorAll('[data-ficha]').forEach(b => {
    b.onclick = () => { indice = Number(b.dataset.indice); reproducir(cola[indice]); };
  });
  heroMostrar(false);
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
let ultimoIconoPlay = '';
audio.addEventListener('timeupdate', () => {
  if (!$('#reproduciendo').hidden) repSincronizar();
  const nom = audio.paused ? '▶' : '⏸';
  if (nom !== ultimoIconoPlay) {
    ultimoIconoPlay = nom;
    $('#mini-play').textContent = nom;
    $('#rep-play').textContent = nom;
  }
});
['play', 'pause'].forEach((ev) => audio.addEventListener(ev, () => {
  const nom = audio.paused ? '▶' : '⏸';
  ultimoIconoPlay = nom;
  $('#mini-play').textContent = nom;
  $('#rep-play').textContent = nom;
}));
function repAbrir() {
  if (!fichaActual()) return;
  $('#reproduciendo').hidden = false;
  presentadorOcultar();
  repSincronizar();
  $('#rep-play').focus();
}
function repCerrar() {
  $('#reproduciendo').hidden = true;
  if (!$('#pan-buscar').hidden) presentadorMostrar();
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
/* Siguiente con aleatorio/repetición (21/12/2026). `automatico` = vino
   del final de la canción o de un salto por error; el botón manual
   siempre avanza aunque esté «repetir esta canción». */
function siguienteDeCola(automatico) {
  if (!cola.length) return;
  if (aleatorio && cola.length > 1) {
    let n = indice;
    while (n === indice) n = Math.floor(Math.random() * cola.length);
    indice = n;
  } else if (indice + 1 < cola.length) indice++;
  else if (automatico && repeticion === 'no' && !aleatorio) {
    diEstado(''); return; /* fin de la lista: para, como Spotify */
  } else indice = 0;
  reproducir(cola[indice]);
}
function anteriorDeCola() {
  /* Como Spotify: si lleva más de 3 s, «anterior» reinicia la canción. */
  if (audio.currentTime > 3) { audio.currentTime = 0; return; }
  if (indice > 0) { indice--; reproducir(cola[indice]); }
  else if (cola.length) { indice = cola.length - 1; reproducir(cola[indice]); }
}
function pintarModos() {
  const rep = repeticion === 'una' ? '🔂' : '🔁';
  ['#rep-repetir', '#mini-repetir'].forEach((sel) => {
    const b = $(sel); if (!b) return;
    b.textContent = rep;
    b.classList.toggle('modo-activo', repeticion !== 'no');
    b.title = t(repeticion === 'una' ? 'repUna' : repeticion === 'lista' ? 'repLista' : 'repNo');
  });
  ['#rep-aleatorio', '#mini-aleatorio'].forEach((sel) => {
    const b = $(sel); if (!b) return;
    b.classList.toggle('modo-activo', aleatorio);
    b.title = t(aleatorio ? 'aleSi' : 'aleNo');
  });
}
function ciclarRepeticion() {
  repeticion = repeticion === 'no' ? 'lista' : repeticion === 'lista' ? 'una' : 'no';
  try { localStorage.setItem('soundds.tv.repeticion', repeticion); } catch (e) {}
  pintarModos();
  diEstado(t(repeticion === 'una' ? 'repUna' : repeticion === 'lista' ? 'repLista' : 'repNo'));
}
function alternarAleatorio() {
  aleatorio = !aleatorio;
  try { localStorage.setItem('soundds.tv.aleatorio', aleatorio ? '1' : '0'); } catch (e) {}
  pintarModos();
  diEstado(t(aleatorio ? 'aleSi' : 'aleNo'));
}
$('#mini-play').onclick = playPause;
$('#rep-repetir').onclick = ciclarRepeticion;
$('#mini-repetir').onclick = ciclarRepeticion;
$('#rep-aleatorio').onclick = alternarAleatorio;
$('#mini-aleatorio').onclick = alternarAleatorio;
$('#rep-karaoke').onclick = () => { const f = fichaActual(); $('#reproduciendo').hidden = true; if (f) arrancarKaraokeCon(f); };
pintarModos();
$('#mini-next').onclick = siguienteDeCola;
$('#mini-prev').onclick = anteriorDeCola;
$('#rep-play').onclick = playPause;
$('#rep-next').onclick = siguienteDeCola;
$('#rep-prev').onclick = anteriorDeCola;
audio.addEventListener('ended', () => {
  if (enJuegoOKaraoke()) return;
  if (repeticion === 'una') { audio.currentTime = 0; audio.play().catch(() => {}); return; }
  if (cola.length > 1 || repeticion === 'lista') siguienteDeCola(true);
});

/* ===== VOZ DEL PRESENTADOR =====
   Los M4A ya están grabados en tv/voz/ca/ y tv/voz/es/: el presentador no gasta clave ni
   cuota en el servidor. Se dice la frase ANTES de la música para no pisarla.
   Voz sobre UN solo elemento (#voz-audio) para que el 3D lea su amplitud. */
const vozEl = document.getElementById('voz-audio');
let presentadorNum = 1;
function presentadorFoto(n) {
  presentadorNum = n || 1;
  const f = document.getElementById('presentador-foto');
  if (f) f.src = '/tv/img/presentador-' + presentadorNum + '.png';
}
function presentadorMostrar() {
  const p = document.getElementById('presentador');
  if (p) p.classList.add('visible');
  /* Hi ha presentador encara que el 3D no pinti (fallback 2D): els
     marges de l'inici/cerca el tenen en compte igual. */
  document.body.classList.add('presentador-llest');
}
function presentadorOcultar() {
  const p = document.getElementById('presentador');
  if (p) p.classList.remove('visible', 'habla');
}
function presentadorHablando(si) {
  const p = document.getElementById('presentador');
  if (p) p.classList.toggle('habla', !!si);
}
function vozParar() {
  if (vozEl) { try { vozEl.pause(); } catch (e) {} }
  presentadorHablando(false);
}
const ANIM_VOZ = { hola: 'wave', correcte: 'celebrate', molt_be: 'celebrate',
  record: 'dance', casi: 'think', fallo: 'think', gracies: 'bow', ultima: 'point',
  encert_1: 'celebrate', encert_2: 'celebrate', encert_3: 'celebrate',
  ratxa_grup: 'dance', error_1: 'think', error_2: 'think', error_3: 'think',
  empat: 'point', lider: 'point', torn_seguent: 'point', torn_ultim: 'point',
  guanyador_joc: 'celebrate', seguent_joc: 'wave', guanyador_final: 'dance',
  revanja: 'wave' };

/* Precarga del presentador y de las voces al abrir Juegos (antes se
   cargaba al empezar la primera ronda y salía tarde). */
let p3dPrecargado = false;
let p3dIntentos = 0;
function presentadorPrecargar() {
  if (p3dPrecargado) return;
  /* tv3d.js es un módulo (se ejecuta DESPUÉS de este script): si aún no
     está, reintentar. Si el módulo no llega nunca (webOS sin importmap
     o CDN caído), parar: queda el fallback 2D, mai buit. */
  if (!window.p3dCargar) {
    if (++p3dIntentos < 25) { setTimeout(presentadorPrecargar, 400); return; }
    p3dPrecargado = true;
    try { precargarResoluciones(); } catch (e) {}
    return;
  }
  p3dPrecargado = true;
  if (window.p3dCargar) { try { window.p3dCargar(); } catch (e) {} }
  try { precargarResoluciones(); } catch (e) {}
  const calentar = () => {
    ['hola','comencem','endevina_canco','endevina_artista','endevina_decada',
     'endevina_anunci','quina_canco','correcte','fallo','casi','record',
     'altra_ronda','ultima','gracies','ruleta','karaoke',
     'torn_seguent','torn_ultim','encert_1','encert_2','encert_3',
     'ratxa_grup','error_1','error_2','error_3','empat','lider',
     'guanyador_joc','seguent_joc','guanyador_final','revanja'].forEach((n) => {
      try { fetch('/tv/voz/' + idioma + '/' + n + '.m4a', { cache: 'force-cache' }).catch(() => {}); } catch (e) {}
    });
    SFX_NOMBRES.forEach((n) => {
      try { fetch('/tv/efectos/' + n + '.mp3', { cache: 'force-cache' }).catch(() => {}); } catch (e) {}
    });
  };
  if (window.requestIdleCallback) requestIdleCallback(calentar, { timeout: 3000 });
  else setTimeout(calentar, 600);
}

/* ===== EFECTOS DE JUEGO (ElevenLabs, 17/12/2026) =====
   Campana de acierto, zumbador amable de fallo y fanfarria de racha:
   viven en tv/efectos/ (NO en tv/voz/) y se precargan al abrir Juegos
   para que suenen al instante, sin esperar a la red. */
const SFX_NOMBRES = ['acierto', 'fallo', 'racha'];
const sfxCache = {};
function sfx(nombre) {
  try {
    if (!sfxCache[nombre]) {
      const a = new Audio('/tv/efectos/' + nombre + '.mp3');
      a.volume = 0.75;
      sfxCache[nombre] = a;
    }
    const a = sfxCache[nombre];
    a.currentTime = 0;
    a.play().catch(() => {});
  } catch (e) {}
}
function vozDecir(nombre) {
  return new Promise((listo) => {
    let hecho = false;
    let timer = 0;
    const fin = () => {
      if (hecho) return;
      hecho = true;
      clearTimeout(timer);
      presentadorHablando(false);
      // Al acabar de hablar señala hacia el juego, como en un plató.
      const a = ANIM_VOZ[nombre];
      if (!a || a === 'wave') {
        if (window.p3dSenalar) { try { window.p3dSenalar(); } catch (e) {} }
        else if (window.p3dIdle) { try { window.p3dIdle(); } catch (e) {} }
      } else if (window.p3dIdle) { try { window.p3dIdle(); } catch (e) {} }
      listo();
    };
    try {
      vozParar();
      vozEl.src = '/tv/voz/' + idioma + '/' + nombre + '.m4a';
      vozEl.onended = fin;
      vozEl.onerror = fin;
      presentadorMostrar();
      presentadorHablando(true);
      if (window.p3dHablar) { try { window.p3dHablar(ANIM_VOZ[nombre] || 'talk'); } catch (e) {} }
      const p = vozEl.play();
      /* La voz NO bloquea la ronda: se lanza y se sigue. Antes había un
         await implícito (6 s de tope) que retrasaba la canción: en la tele
         la espera total pasaba de 3 s a más de 10 y se notaba mucho. */
      if (p && p.then) p.catch(fin);
      timer = setTimeout(fin, 6000);
    } catch (e) { fin(); }
  });
}

/* ===== JUEGOS ===== */
let juegoActivo = null;        // 'cancion' | 'artista' | 'decada' | 'anuncio' | 'bingo' | 'ruleta'
let juegoSiguiente = null;     // qué ronda lanza el botón «Una altra ronda»
let juegoPuntos = 0, juegoRacha = 0;
let juegoMultiplicador = 1;   // x2 en modo relámpago
let juegoTemporizador = 0;
let juegoOps = [];
/* Turno de ronda: si empiezas otra ronda mientras la anterior aún está
   esperando al servidor, la vieja NO debe sonar ni cortar la nueva (fallo
   cazado el 15/12/2026: un clip se quedaba en 5,2 s y se paraba). */
let juegoTurno = 0;

/* ===== MODE GRUP (Albert, 24/12/2026) =====
   Sol o grup a cada joc amb encert. En grup: 2-6 jugadors amb nom,
   torn que passa a cada ronda, rànquing sempre en pantalla i torneig
   pels 9 jocs amb encert (ruleta i karaoke no en tenen: queden fora).
   Primer a 5.000 punts guanya el joc; en acabar tots, guanyador final
   (més jocs guanyats; empat, més punts totals) amb nom en gran,
   confeti i We Are The Champions cercada i sonada com la resta.
   En fallar es resten punts a TOTS els jocs, també en sol. */
const GRUP_JOCS = ['cancion', 'artista', 'decada', 'anuncio', 'siguiente',
  'lista', 'original', 'relampago', 'bingo'];
const GRUP_META = 5000;
let grup = null;   // {jugadors:[{nom,punts,total,victories,racha}], torn, ordre, idx, jocAcabat}
let modeJoc = null;   // null (sense triar) | 'sol' | 'grup'
function grupOrdre(cual) {
  const i = GRUP_JOCS.indexOf(cual);
  return i < 0 ? GRUP_JOCS.slice() : GRUP_JOCS.slice(i).concat(GRUP_JOCS.slice(0, i));
}
function grupGuanyadorFinal(jugadors) {
  return jugadors.slice().sort((a, b) =>
    (b.victories - a.victories) || (b.total - a.total))[0];
}
/* Fallar resta: meitat del valor de la pista a l'anunci, 50 a la resta
   (100 al llampec, que és de punts dobles). Bingo: −25 per cel·la. */
function puntsError(valorPista, mult) {
  return -(valorPista !== null && valorPista !== undefined
    ? Math.round(valorPista / 2) : 50 * (mult || 1));
}
function grupJugador() { return grup ? grup.jugadors[grup.torn] : null; }
function aplicarPunts(delta) {
  juegoPuntos += delta;
  if (grup) { const j = grupJugador(); j.punts = juegoPuntos; j.total += delta; }
}
function grupPassarTorn() {
  if (!grup) return;
  const j = grupJugador(); j.punts = juegoPuntos; j.racha = juegoRacha;
  grup.torn = (grup.torn + 1) % grup.jugadors.length;
  const n = grupJugador(); juegoPuntos = n.punts; juegoRacha = n.racha || 0;
}
/* Comentaris del locutor en grup (Albert, 24/12/2026): encerts i
   errors roten entre 3 frases, ratxa, i notícia si canvia el líder,
   hi ha empat al capdamunt o algú s'acosta als 5.000. */
function grupLiderIdx() {
  if (!grup) return -1;
  let millor = -1, idx = -1, empat = false;
  grup.jugadors.forEach((j, i) => {
    if (j.punts > millor) { millor = j.punts; idx = i; empat = false; }
    else if (j.punts === millor) empat = true;
  });
  return empat ? -1 : idx;
}
function grupVeuNom(correcta) {
  grup.comentaris = (grup.comentaris || 0) + 1;
  if (correcta && juegoRacha >= 3) return 'ratxa_grup';
  if (grup.comentaris % 4 === 0) return 'torn_seguent';
  const n = (grup.comentaris % 3) + 1;
  return (correcta ? 'encert_' : 'error_') + n;
}
function grupNoticia(liderAbans) {
  if (!grup || liderAbans < 0) return null;
  const ara = grupLiderIdx();
  const top = Math.max.apply(null, grup.jugadors.map(j => j.punts));
  if (ara === -1 && top > 0) return 'empat';
  if (ara >= 0 && ara !== liderAbans) return 'lider';
  if (!grup.ultimDit && top >= GRUP_META - 500 && top < GRUP_META) {
    grup.ultimDit = true;
    return 'torn_ultim';
  }
  return null;
}
/* Capçalera, entre el títol i Cercar (Albert, 24/12/2026): una sola
   línia amb el mode triat. Sol: «Sol · X punts». Grup: podi dels 3
   primers ordenat, noms COMPLETS. Si no cap, marquesina tipus ticker
   de notícies (dues còpies, pausa llegible a cada volta); si cap,
   quiet i centrat. Sense joc amb mode triat, no hi posa res. */
function modeCapcaleraText() {
  if (grup) {
    const podi = grup.jugadors.slice()
      .sort((a, b) => grup.final
        ? (b.victories - a.victories) || (b.total - a.total)
        : (b.punts - a.punts) || (b.total - a.total))
      .slice(0, 3)
      .map(j => String(j.nom || '').trim() + ' ' +
        (grup.final ? j.total : j.punts))
      .join(' · ');
    return t('modeCapGrup').replace('{p}', podi);
  }
  if (modeJoc === 'sol') {
    return t('modeCapSol').replace('{n}', juegoPuntos);
  }
  return '';
}
let modeCapcaleraUltim = null;
function pintarModeCapcalera() {
  const el = $('#mode-capcalera');
  if (!el) return;
  const enJoc = !$('#juego-tv').hidden && GRUP_JOCS.includes(juegoActivo);
  const text = enJoc ? modeCapcaleraText() : '';
  const restablir = $('#joc-restablir');
  if (restablir) {
    restablir.hidden = !(enJoc && (grup || modeJoc));
    if (!restablir.dataset.segur) restablir.textContent = '↺ ' + t('restablirJoc');
  }
  if (text === modeCapcaleraUltim && el.hidden === !text) return;
  modeCapcaleraUltim = text;
  el.hidden = !text;
  el.classList.remove('mou');
  el.innerHTML = '';
  if (!text) return;
  const ticker = document.createElement('span');
  ticker.className = 'ticker';
  const copia = document.createElement('span');
  copia.textContent = text;
  ticker.appendChild(copia);
  el.appendChild(ticker);
  /* Només es mou si de veritat no cap; velocitat constant i suau. */
  const ample = copia.scrollWidth;
  const disponible = el.clientWidth - 36;
  if (ample > disponible) {
    const segona = copia.cloneNode(true);
    segona.setAttribute('aria-hidden', 'true');
    ticker.appendChild(segona);
    el.style.setProperty('--ticker-durada',
      Math.max(12, Math.round((ample + 64) / 55)) + 's');
    el.classList.add('mou');
  }
}
function grupPintarRanking() {
  const caixa = $('#grup-ranking');
  const sortir = $('#grup-sortir');
  if (sortir) {
    sortir.hidden = !grup;
    sortir.textContent = '✕ ' + t('sortirGrup');
  }
  pintarModeCapcalera();
  if (!caixa) return;
  if (!grup) { caixa.hidden = true; caixa.innerHTML = ''; return; }
  const ordre = grup.jugadors.map((j, i) => ({ j, i }))
    .sort((a, b) => grup.final
      ? (b.j.victories - a.j.victories) || (b.j.total - a.j.total)
      : (b.j.punts - a.j.punts) || (b.j.total - a.j.total));
  caixa.hidden = false;
  caixa.innerHTML = `<h3>${esc(t('ranking'))}</h3>` + ordre.map(({ j, i }, pos) =>
    `<div class="grup-fila${i === grup.torn ? ' torn' : ''}">
       <span class="grup-pos">${pos + 1}</span>
       <span class="grup-nom">${esc(j.nom)}</span>
       <span class="grup-punts">${grup.final ? j.total : j.punts}</span>
       <small>🏆 ${j.victories} · ${j.total}</small>
     </div>`).join('');
}
function grupVeuResposta(correcta, liderAbans) {
  const torn = juegoTurno;
  const noticia = grupNoticia(liderAbans);
  vozDecir(grupVeuNom(correcta)).then(() => {
    if (noticia && grup && !grup.jocAcabat && turnoVivo(torn)) {
      vozDecir(noticia);
    }
  });
}
function nuevoTurno() {
  juegoTurno++;
  clearTimeout(juegoTemporizador);
  try { audio.pause(); } catch (e) {}
  return juegoTurno;
}
function turnoVivo(turno) { return turno === undefined || turno === juegoTurno; }

const esperar = (ms) => new Promise((ok) => setTimeout(ok, ms));
function mezclar(lista) {
  const c = lista.slice();
  for (let i = c.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [c[i], c[j]] = [c[j], c[i]];
  }
  return c;
}
/* Opciones falsas: valores DISTINTOS del campo (un artista no se repite). */
function otrosDe(cat, correcta, n, campo) {
  const vistos = new Set([String(correcta[campo] == null ? '' : correcta[campo])]);
  const out = [];
  for (const c of mezclar(cat)) {
    const v = String(c[campo] == null ? '' : c[campo]);
    if (!v || vistos.has(v)) continue;
    vistos.add(v); out.push(c);
    if (out.length >= n) break;
  }
  return out;
}

/* ===== EFECTOS ESPECIALES (confeti) ===== */
let fxCanvas = null, fxCtx = null, fxParticulas = [], fxAnim = 0;

function fxDibujar() {
  fxAnim = requestAnimationFrame(fxDibujar);
  if (!fxCtx || !fxCanvas) { fxAnim = 0; return; }
  fxCtx.clearRect(0, 0, fxCanvas.width, fxCanvas.height);
  fxParticulas = fxParticulas.filter(p => p.vida > 0);
  if (!fxParticulas.length) {
    cancelAnimationFrame(fxAnim); fxAnim = 0;
    fxCtx.clearRect(0, 0, fxCanvas.width, fxCanvas.height);
    return;
  }
  for (const p of fxParticulas) {
    p.x += p.vx; p.y += p.vy; p.vy += p.g; p.vx *= 0.99; p.rot += p.vr; p.vida--;
    fxCtx.save();
    fxCtx.translate(p.x, p.y);
    fxCtx.rotate(p.rot);
    fxCtx.globalAlpha = Math.min(1, p.vida / 30);
    fxCtx.fillStyle = p.col;
    fxCtx.fillRect(-p.tam / 2, -p.tam / 2, p.tam, p.tam * 0.62);
    fxCtx.restore();
  }
}

/* Explosión de confeti desde un elemento (o desde el centro si no hay). */
function confeti(origen) {
  try {
    if (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    if (!fxCanvas) {
      fxCanvas = document.createElement('canvas');
      fxCanvas.id = 'fx-confeti';
      document.body.appendChild(fxCanvas);
      fxCtx = fxCanvas.getContext('2d');
    }
    fxCanvas.width = innerWidth;
    fxCanvas.height = innerHeight;
    const r = (origen && origen.getBoundingClientRect)
      ? origen.getBoundingClientRect()
      : { left: innerWidth / 2, top: innerHeight / 2, width: 0, height: 0 };
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    const colores = ['#e8b54d', '#f7dd96', '#3ddc97', '#35c7e8', '#ff4d8d', '#a97bff'];
    for (let i = 0; i < 70; i++) {
      const a = Math.random() * Math.PI * 2, v = 3 + Math.random() * 7;
      fxParticulas.push({
        x: cx, y: cy, vx: Math.cos(a) * v, vy: Math.sin(a) * v - 4,
        g: 0.22 + Math.random() * 0.12, tam: 4 + Math.random() * 6,
        col: colores[i % colores.length], rot: Math.random() * Math.PI,
        vr: (Math.random() - 0.5) * 0.3, vida: 70 + Math.random() * 30,
      });
    }
    if (!fxAnim) fxDibujar();
  } catch (e) {}
}

function pintarMarcador() {
  const m = $('#juego-tv-marcador');
  m.textContent = (grup
    ? t('tornDe').replace('{n}', grupJugador().nom) + ' · ' +
      t('jocDe').replace('{i}', grup.idx + 1).replace('{n}', grup.ordre.length) + ' · '
    : '') +
    t('puntos') + ': ' + juegoPuntos + ' · ' + t('racha') + ': ' + juegoRacha;
  grupPintarRanking();
  m.classList.remove('tick');
  void m.offsetWidth;
  m.classList.add('tick');
}

/* Presentador 3D por juego: 1 = azul marino/dorado, 4 = crema/turquesa. */
const PRES_POR_JUEGO = { cancion: 1, artista: 1, decada: 1, anuncio: 1, siguiente: 4, lista: 1, original: 1, relampago: 4, bingo: 4, ruleta: 4 };

function juegoPantalla(titulo) {
  clearTimeout(juegoTemporizador);
  pistaParar();
  $('#pan-juegos').hidden = true;
  $('#juego-tv').hidden = false;
  $('#juego-tv-titulo').textContent = titulo;
  $('#juego-tv-caja').innerHTML = '';
  pintarMarcador();
  presentadorMostrar();
  presentadorFoto(PRES_POR_JUEGO[juegoActivo] || 1);
  if (window.p3dCambiar) { try { window.p3dCambiar(PRES_POR_JUEGO[juegoActivo] || 1); } catch (e) {} }
  if (window.p3dCargar) { try { window.p3dCargar(); } catch (e) {} }
}

function juegoCerrar() {
  nuevoTurno();
  vozParar();
  pistaParar();
  presentadorOcultar();
  audio.pause(); audio.removeAttribute('src'); audio.load();
  $('#juego-tv').hidden = true;
  $('#pan-juegos').hidden = false;
  juegoActivo = null; juegoSiguiente = null;
  /* El grup es manté en sortir al menú (Albert, 24/12/2026): noms,
     punts, victòries i torn vius per canviar de joc a mà sense
     tornar a preguntar sol/grup. Només el botó «Sortir del grup»
     el tanca. */
  grupPintarRanking();
  const b = $('#pan-juegos').querySelector('button');
  if (b) b.focus();
}

/* ===== pista del anuncio: mosaico que se aclara por pasos =====
   Antes: filter blur continuo 18→6px y al acabar pistaParar() ESCONDÍA
   la imagen (Albert en webOS, 24/12/2026). El blur continuo además es
   pesado en webOS. Ahora: canvas redibujado solo 6 veces (mosaico
   20→40→80→160→320→nítida), puntos que marcan el paso, y la imagen
   QUEDA visible hasta responder, cambiar de ronda o salir. Sin filter. */
let pistaTimer = 0, pistaImg = null, pistaPas = 0, pistaToken = 0, pistaResolta = null;
const PISTA_PASSOS = [20, 40, 80, 160, 320, 0];   // 0 = nítida
/* Com més s'aclareix, menys punts (Albert, 24/12/2026): el valor
   possible es veu en directe sobre la imatge i baixa a cada pas. */
const PISTA_PUNTS = [300, 250, 200, 150, 100, 50];
function pistaPintarPunts() {
  const el = $('#juego-tv-pista-valor');
  if (!el) return;
  el.textContent = pistaResolta !== null
    ? (pistaResolta < 0
        ? t('puntsPerduts').replace('{n}', -pistaResolta)
        : t('puntsGuanyats').replace('{n}', pistaResolta))
    : t('puntsAra').replace('{n}', PISTA_PUNTS[pistaPas]);
}
function pistaDibuixar() {
  $$('#juego-tv-pista-punts i').forEach((d, i) =>
    d.classList.toggle('fet', i <= pistaPas));
  pistaPintarPunts();
  const cv = $('#juego-tv-pista-canvas');
  if (!cv || !pistaImg || !pistaImg.naturalWidth) return;
  const ctx = cv.getContext('2d');
  if (!ctx) return;
  const W = cv.width, H = cv.height;
  const iw = pistaImg.naturalWidth, ih = pistaImg.naturalHeight;
  const esc = Math.max(W / iw, H / ih);
  const sw = W / esc, sh = H / esc, sx = (iw - sw) / 2, sy = (ih - sh) / 2;
  const cols = PISTA_PASSOS[pistaPas];
  ctx.imageSmoothingEnabled = !cols;
  if (!cols) { ctx.drawImage(pistaImg, sx, sy, sw, sh, 0, 0, W, H); }
  else {
    const rows = Math.max(2, Math.round(cols * H / W));
    const petit = document.createElement('canvas');
    petit.width = cols; petit.height = rows;
    petit.getContext('2d').drawImage(pistaImg, sx, sy, sw, sh, 0, 0, cols, rows);
    ctx.drawImage(petit, 0, 0, cols, rows, 0, 0, W, H);
  }
}
function pistaParar() {
  clearInterval(pistaTimer);
  pistaTimer = 0; pistaToken++;
  const c = $('#juego-tv-pista');
  if (c) c.hidden = true;
}
/* Al responder: nítida del todo y se queda a la vista. */
function pistaRevelar(guanyats) {
  if ($('#juego-tv-pista').hidden) return;
  clearInterval(pistaTimer); pistaTimer = 0;
  if (guanyats !== undefined) pistaResolta = guanyats;
  pistaPas = PISTA_PASSOS.length - 1;
  pistaDibuixar();
  pistaPintarPunts();
}
function pistaAnuncio(video, ms) {
  const caja = $('#juego-tv-pista');
  if (!caja || !video) return;
  const token = ++pistaToken;
  pistaPas = 0; pistaResolta = null; pistaPintarPunts();
  pistaImg = new Image();
  pistaImg.onload = () => { if (token === pistaToken) pistaDibuixar(); };
  pistaImg.onerror = () => { if (token === pistaToken) caja.hidden = true; };
  pistaImg.src = 'https://i.ytimg.com/vi/' + encodeURIComponent(video) + '/hqdefault.jpg';
  caja.hidden = false;
  pistaDibuixar();
  clearInterval(pistaTimer);
  pistaTimer = setInterval(() => {
    if (token !== pistaToken) { clearInterval(pistaTimer); return; }
    if (pistaPas < PISTA_PASSOS.length - 1) pistaPas++;
    pistaDibuixar(); pistaPintarPunts();
    if (pistaPas >= PISTA_PASSOS.length - 1) {
      clearInterval(pistaTimer); pistaTimer = 0;   // nítida y QUEDA
    }
  }, Math.max(400, Math.round(ms / (PISTA_PASSOS.length - 1))));
}

/* ===== MANDO: fletxes espacials a TOTA la TV =====
   Albert a webOS (24/12/2026): primer als jocs no sabia passar d'una
   opció a altra sense el ratolí del comandament, molt lent; després,
   a la pantalla inicial, el punter es veia però les fletxes no passaven
   (només funcionaven dins dels jocs). Ara: moviment 2D per geometria a
   tota la TV — inici, pestanyes, targetes de jocs, cercar, llistes,
   reproductor, ajustos, login i karaoke — amb keyCode 37-40 de
   webOS/FireTV, captura abans que la navegació espacial de la tele,
   OK/Enter tria, i si res té el focus la primera fletxa el posa.
   L'àmbit és la pantalla oberta: si hi ha una capa (joc, karaoke,
   reproductor gran, login), les fletxes no surten d'allà. */
function focoVisible(el) {
  if (!el || el.disabled) return false;
  if (el.closest && el.closest('[hidden]')) return false;
  const r = el.getBoundingClientRect();
  return r.width > 0 && r.height > 0;
}
function focoAmbito() {
  const capes = ['#login', '#juego-tv', '#karaoke-elegir', '#karaoke-tv',
    '#reproduciendo'];
  for (const sel of capes) {
    const capa = $(sel);
    if (capa && !capa.hidden) {
      const lista = $$(sel + ' button, ' + sel + ' input, ' + sel +
        ' select, ' + sel + ' [tabindex="0"]').filter(focoVisible);
      return { lista, volta: sel === '#juego-tv' };
    }
  }
  const lista = $$('#app button, #app input, #app select, ' +
    '#app [tabindex="0"]').filter(focoVisible);
  return { lista, volta: false };
}
function focoPrimer(lista) {
  /* Sense focus (punter del comandament): la primera fletxa el posa al
     botó gran de l'inici si es veu; si no, a la pestanya activa. */
  const preferits = ['#hero-jugar', '#nav button.activo', '#rep-play',
    '#login-usuario'];
  for (const sel of preferits) {
    const el = $(sel);
    if (el && lista.includes(el)) return el;
  }
  return lista[0] || null;
}
/* El punter del Magic Remote no ha de robar el focus: si queda quiet
   sobre una opció i les fletxes mouen el focus a una altra, el
   navegador de webOS pot tornar el focus a l'element sota el punter
   (Albert 24/12/2026: punter visible i les fletxes «no passen», ni
   dins d'Endevina l'artista). Guardem on ha posat el focus el
   comandament i, si algú el mou sense que el punter s'hagi mogut de
   veritat, el tornem. Si el punter es mou, focus i punter s'acorden. */
let focoMando = null, focoMandoQuan = 0;
let punterX = -1, punterY = -1;
function focoPosar(el) {
  if (!el) return;
  focoMando = el; focoMandoQuan = Date.now();
  try { el.focus(); } catch (e) {}
  try { el.scrollIntoView({ block: 'nearest', inline: 'nearest' }); }
  catch (e) {}
}
document.addEventListener('focusin', (e) => {
  if (!focoMando || e.target === focoMando) return;
  if (Date.now() - focoMandoQuan > 1200) return;
  /* Només és robatori si el nou focus és l'element sota el punter
     quiet; un canvi de pantalla de l'app (Enter obre un joc) és bo. */
  if (punterX < 0) return;
  const sota = document.elementFromPoint(punterX, punterY);
  const elSota = sota && sota.closest
    ? sota.closest('button, input, select, [tabindex="0"]') : null;
  if (elSota !== e.target) return;
  const desti = focoMando;
  setTimeout(() => {
    if (document.activeElement !== desti && focoVisible(desti)) {
      try { desti.focus(); } catch (err) {}
    }
  }, 0);
}, true);
document.addEventListener('mousemove', (e) => {
  const mogut = Math.abs(e.clientX - punterX) + Math.abs(e.clientY - punterY);
  punterX = e.clientX; punterY = e.clientY;
  if (mogut < 8) return;   // tremolor/quiet: no toca el focus
  focoMando = null;        // el punter mana: focus i punter d'acord
  const el = e.target && e.target.closest
    ? e.target.closest('button, input, select, [tabindex="0"]') : null;
  if (el && focoVisible(el) && document.activeElement !== el &&
      !(document.activeElement &&
        document.activeElement.tagName === 'INPUT')) {
    try { el.focus(); } catch (err) {}
  }
}, true);
/* Focus inicial automàtic: en entrar, en tornar a la finestra i en
   passar el Magic Remote de punter a 5-way (cursorStateChange de
   webOS: la primera fletxa només canvia de mode i se la menja el
   sistema, LG ho documenta així). Si res té el focus, el posem. */
function focoInicialAutomatic() {
  const actiu = document.activeElement;
  if (actiu && actiu !== document.body && focoVisible(actiu)) return;
  const { lista } = focoAmbito();
  if (lista.length) focoPosar(focoPrimer(lista));
}
window.addEventListener('focus', () => setTimeout(focoInicialAutomatic, 60));
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) setTimeout(focoInicialAutomatic, 60);
});
document.addEventListener('cursorStateChange', (e) => {
  const visible = e.detail && e.detail.visibility;
  if (!visible) setTimeout(focoInicialAutomatic, 60);
});
function focoMoverDireccion(dir) {
  const { lista, volta } = focoAmbito();
  if (!lista.length) return;
  const actual = lista.includes(document.activeElement)
    ? document.activeElement : null;
  if (!actual) { focoPosar(focoPrimer(lista)); return; }
  const r = actual.getBoundingClientRect();
  const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
  let millor = null, millorPunt = Infinity;
  for (const b of lista) {
    if (b === actual) continue;
    const q = b.getBoundingClientRect();
    const dx = (q.left + q.width / 2) - cx;
    const dy = (q.top + q.height / 2) - cy;
    let principal, secundari;
    if (dir === 'right') { if (dx <= 4) continue; principal = dx; secundari = Math.abs(dy); }
    else if (dir === 'left') { if (dx >= -4) continue; principal = -dx; secundari = Math.abs(dy); }
    else if (dir === 'down') { if (dy <= 4) continue; principal = dy; secundari = Math.abs(dx); }
    else { if (dy >= -4) continue; principal = -dy; secundari = Math.abs(dx); }
    const punt = principal + secundari * 4;
    if (punt < millorPunt) { millorPunt = punt; millor = b; }
  }
  if (!millor && volta) {   // als jocs, de la vora oposada, el més alineat
    let extrem = null;
    for (const b of lista) {
      if (b === actual) continue;
      const q = b.getBoundingClientRect();
      const v = (dir === 'right' || dir === 'left')
        ? q.left + q.width / 2 : q.top + q.height / 2;
      const alineat = (dir === 'right' || dir === 'left')
        ? Math.abs((q.top + q.height / 2) - cy)
        : Math.abs((q.left + q.width / 2) - cx);
      const punt = ((dir === 'right' || dir === 'down') ? v : -v) + alineat * 2;
      if (extrem === null || punt < extrem) { extrem = punt; millor = b; }
    }
  }
  if (millor) focoPosar(millor);
}
const TECLES_FLETXA = { ArrowRight: 'right', Right: 'right', ArrowLeft: 'left',
  Left: 'left', ArrowDown: 'down', Down: 'down', ArrowUp: 'up', Up: 'up' };
const CODIS_FLETXA = { 37: 'left', 38: 'up', 39: 'right', 40: 'down' };
/* keydown I keyup: a webOS la primera fletxa canvia el Magic Remote
   de punter a 5-way i el sistema se la pot menjar sencera o deixar
   passar només el keyup. Actuem al keydown i, si només arriba el
   keyup, actuem llavors; el duplicat es descarta per temps. Codis
   reals LG: fletxes 37-40, OK 13, enrere 461. */
const teclesVistes = {};
function teclaComandament(e, esKeyup) {
  const codi = e.keyCode || e.which || 0;
  const clau = codi || e.key || '';
  if (esKeyup) {
    const vist = teclesVistes[clau] || 0;
    delete teclesVistes[clau];
    if (Date.now() - vist < 1200) return;   // parella del keydown: ja actuat
  } else {
    teclesVistes[clau] = Date.now();
  }
  const dir = TECLES_FLETXA[e.key] || CODIS_FLETXA[e.keyCode || e.which];
  const actiu = document.activeElement;
  if (dir) {
    /* En un camp de text, esquerra/dreta mouen el cursor; només surten
       del camp als extrems. Amunt/avall sempre canvien d'element
       (del cercador als resultats, per exemple). */
    if (actiu && actiu.tagName === 'INPUT' &&
        (dir === 'left' || dir === 'right')) {
      const pos = actiu.selectionStart;
      const llarg = (actiu.value || '').length;
      if (pos !== null && pos !== undefined &&
          ((dir === 'left' && pos > 0) || (dir === 'right' && pos < llarg))) {
        return;
      }
    }
    focoMoverDireccion(dir);
    e.preventDefault(); e.stopPropagation();
    return;
  }
  if (e.key === 'Enter' || e.key === 'OK' ||
      e.keyCode === 13 || e.which === 13) {
    /* En un camp de text, Enter és del camp (cercar, entrar): no tocar. */
    if (actiu && (actiu.tagName === 'INPUT' || actiu.tagName === 'TEXTAREA')) {
      return;
    }
    const { lista } = focoAmbito();
    focoMando = null;
    if (actiu && lista.includes(actiu)) { actiu.click(); }
    else { focoPosar(focoPrimer(lista)); }
    e.preventDefault(); e.stopPropagation();
    return;
  }
  if (e.key === 'Escape' || e.key === 'Backspace' || e.key === 'GoBack' ||
      e.keyCode === 461 || e.keyCode === 10009) {
    /* En un camp de text, Backspace esborra: no és «enrere». */
    if (e.key === 'Backspace' && actiu &&
        (actiu.tagName === 'INPUT' || actiu.tagName === 'TEXTAREA')) {
      return;
    }
    /* Atrás cierra primero lo que está encima (21/12/2026): juego,
       karaoke, reproductor grande; si no hay nada, vuelve al inicio. */
    if (!$('#juego-tv').hidden) { juegoCerrar(); e.preventDefault(); return; }
    if (!$('#karaoke-elegir').hidden) { keCerrar(); e.preventDefault(); return; }
    if (!$('#karaoke-tv').hidden) { cerrarKaraoke(); e.preventDefault(); return; }
    if (!$('#reproduciendo').hidden) { repCerrar(); e.preventDefault(); return; }
    if (!$('#login').hidden) return;
    const enInicio = !$('#pan-buscar').hidden && !$('#hero-tv').hidden;
    if (!enInicio) { irA('buscar'); arribaDelTodo(); e.preventDefault(); }
  }
}
document.addEventListener('keydown', (e) => teclaComandament(e, false), true);
document.addEventListener('keyup', (e) => teclaComandament(e, true), true);
$('#juego-tv-salir').onclick = juegoCerrar;
/* Sortir del grup / tornar a sol: única via que tanca el grup.
   Torna al menú de jocs; en triar-ne un, torna a preguntar sol/grup. */
$('#grup-sortir').onclick = () => {
  grup = null; modeJoc = null; juegoPuntos = 0; juegoRacha = 0;
  juegoCerrar();
};
/* Restablir joc (Albert, 24/12/2026): per si no s'acaba i es vol
   jugar amb un altre grup. Confirmació simple en dos tocs; esborra
   grup, punts i torn i torna a triar sol/grup al mateix joc. */
let restablirTimer = null;
$('#joc-restablir').onclick = () => {
  const boto = $('#joc-restablir');
  if (!boto.dataset.segur) {
    boto.dataset.segur = '1';
    boto.textContent = '⚠ ' + t('restablirSegur');
    clearTimeout(restablirTimer);
    restablirTimer = setTimeout(() => {
      delete boto.dataset.segur;
      boto.textContent = '↺ ' + t('restablirJoc');
    }, 4000);
    return;
  }
  clearTimeout(restablirTimer);
  delete boto.dataset.segur;
  const cual = juegoActivo;
  grup = null; modeJoc = null; juegoPuntos = 0; juegoRacha = 0;
  grupPintarRanking();
  if (GRUP_JOCS.includes(cual)) obrirModeJoc(cual);
  else juegoCerrar();
};

function juegoPintarPregunta(pregunta) {
  $('#juego-tv-caja').innerHTML =
    `<p class="pregunta">${esc(pregunta)}</p>
     <p class="aviso" id="juego-aviso"></p>
     <div id="juego-tv-ops">
     ${juegoOps.map((o, i) => `<button class="op" data-op="${i}">${esc(o.texto)}</button>`).join('')}
     </div>`;
  $('#juego-tv-caja').querySelectorAll('.op').forEach(b => {
    b.onclick = () => responderJuego(Number(b.dataset.op));
  });
  const primero = $('#juego-tv-caja').querySelector('.op');
  if (primero) focoPosar(primero);
}

function botonSiguiente(etiqueta) {
  const b = document.createElement('button');
  b.className = 'siguiente';
  b.textContent = etiqueta || (grup
    ? t('tornDe').replace('{n}', grupJugador().nom) + ' · ' + t('otraRonda')
    : t('otraRonda'));
  b.onclick = () => { if (juegoSiguiente) juegoSiguiente(); };
  $('#juego-tv-caja').appendChild(b);
  b.focus();
  setTimeout(() => b.focus(), 120);
  return b;
}

function responderJuego(i) {
  const op = juegoOps[i];
  if (!op || op.resuelta) return;
  juegoOps.forEach(o => { o.resuelta = true; });
  const valorPista = juegoActivo === 'anuncio' && !$('#juego-tv-pista').hidden
    ? PISTA_PUNTS[pistaPas] : null;
  const liderAbans = grupLiderIdx();
  const delta = op.correcta
    ? (valorPista !== null ? valorPista
        : (100 + juegoRacha * 10) * juegoMultiplicador)
    : puntsError(valorPista, juegoMultiplicador);
  aplicarPunts(delta);
  if (op.correcta) juegoRacha++; else juegoRacha = 0;
  juegoMultiplicador = 1;
  pintarMarcador();
  $$('#juego-tv-caja .op').forEach((b, j) => {
    b.classList.add('bloqueada');
    if (juegoOps[j].correcta) {
      b.style.background = 'linear-gradient(120deg,#1d4a34,#123322)';
      b.classList.add('acierto');
    } else if (j === i) {
      b.style.background = 'linear-gradient(120deg,#4a1d28,#33121a)';
      b.classList.add('fallo');
    }
  });
  if (op.correcta) {
    const btnOk = $('#juego-tv-caja .op.acierto');
    confeti(btnOk);
    if (juegoRacha >= 3) setTimeout(() => confeti(btnOk), 200);
  }
  clearTimeout(juegoTemporizador);
  pistaRevelar(valorPista === null ? undefined : delta);
  try { audio.pause(); } catch (e) {}
  if (grup) grupVeuResposta(op.correcta, liderAbans);
  else vozDecir(op.correcta ? (juegoRacha >= 3 ? 'record' : 'correcte') : 'fallo');
  /* El efecto suena JUNTO a la voz del presentador (como en los concursos):
     con racha de 3 o más la campana se cambia por la fanfarria. */
  sfx(op.correcta ? (juegoRacha >= 3 ? 'racha' : 'acierto') : 'fallo');
  try { precargarResoluciones(); } catch (e) {}
  if (grup && juegoPuntos >= GRUP_META) { grupFiJoc(); return; }
  grupPassarTorn();
  pintarMarcador();
  botonSiguiente();
}

/* El servidor tarda unos segundos en resolver el vídeo: se PIDE en cuanto
   empieza la ronda y la voz del presentador tapa esa espera. */
/* Resolver con memoria en la tele (9 min): el servidor tarda ~8 s en
   resolver un vídeo nuevo, pero repite al instante si la URL sigue fresca.
   Precargar al abrir Juegos hace que la primera ronda no espere. */
const resueltosCache = new Map();
function pedirAudio(ficha) {
  const clave = ficha.video || ficha.referencia || ficha.id || '';
  const hit = clave && resueltosCache.get(clave);
  if (hit && Date.now() - hit.ts < 9 * 60 * 1000) return Promise.resolve(hit.url);
  return api('/api/resolver', { ficha })
    .then((r) => {
      if (!r || !r.ok) return '';
      const url = urlDeAudio(r);
      if (clave && url) resueltosCache.set(clave, { url, ts: Date.now() });
      return url;
    })
    .catch(() => '');
}
/* Prepara 6 canciones al abrir los juegos (y después de cada respuesta).
   Con 3 apenas había variedad y volvían a salir las mismas; con 6 la
   siguiente ronda suele estar lista antes de que el presentador acabe
   de hablar. */
/* Barra de precarga ESTILO CONSOLA en Juegos (la misma que la del karaoke,
   que Albert pidió para el resto de juegos, 17/12/2026): se ve mientras la
   tele resuelve los audios y sube con cada uno resuelto. Si no queda nada
   que resolver, no se enseña. */
let resPrecargando = false;
async function precargarResoluciones() {
  if (resPrecargando) return;
  const cat = window.FAMOSAS_CANCIONES || [];
  const anuncios = window.ANUNCIOS_DATA || [];
  const tareas = [];
  /* Los anuncios se resuelven igual: su catálogo es corto y con las 6
     primeras frías la ronda no se queda muda. */
  for (const c of mezclar(cat.filter((c) => !resueltosCache.has(c.video))).slice(0, 6)) {
    tareas.push(fichaDe({ video: c.video, titulo: c.titulo, artista: c.artista }));
  }
  for (const c of mezclar(anuncios.filter((c) => !resueltosCache.has(c.video))).slice(0, 6)) {
    tareas.push(fichaDe({ video: c.video, titulo: 'Anuncio ' + c.marca }));
  }
  if (!tareas.length) return;
  resPrecargando = true;
  const barra = $('#juegos-carga'), dentro = $('#juegos-carga-dentro');
  if (barra) barra.hidden = false;
  if (dentro) dentro.style.width = '0%';
  let hechas = 0;
  const marca = () => {
    hechas++;
    if (dentro) dentro.style.width = Math.round((hechas / tareas.length) * 100) + '%';
    if (hechas >= tareas.length) {
      resPrecargando = false;
      if (barra) setTimeout(() => { barra.hidden = true; }, 900);
    }
  };
  tareas.forEach((f) => pedirAudio(f).then(marca, marca));
}
/* Memoria de lo que ya ha sonado. Sin esto, el juego elegía SIEMPRE las
   canciones ya resueltas (las precargadas suenan antes) y la misma canción
   se repetía dos y tres veces seguidas (Albert, 16/12/2026). */
const sonadosRecientes = [];
function yaSonado(clave) { return sonadosRecientes.indexOf(clave) >= 0; }
function marcarSonado(clave) {
  if (!clave) return;
  sonadosRecientes.push(clave);
  if (sonadosRecientes.length > 12) sonadosRecientes.shift();
}
/* Elige la correcta. Orden de preferencia:
     1) que NO haya sonado aún Y esté resuelta (suena al instante);
     2) cualquier resuelta (puede repetirse, pero no deja la ronda muda);
     3) cualquiera sin sonar (se espera unos segundos, pero hay variedad).
   Con el catálogo corto de anuncios se acaba repitiendo: es mejor jugar
   con el mismo anuncio que quedarse sin ronda. */
function elegirCorrecta(cat) {
  const clave = (c) => String(c.video || c.id || c.titulo || '');
  const resuelta = (c) => resueltosCache.has(c.video);
  const frescas = cat.filter((c) => !yaSonado(clave(c)));
  const base = frescas.length >= 3 ? frescas : cat;
  const nuevasYListas = base.filter(resuelta);
  const listas = cat.filter(resuelta);
  const candidatas = nuevasYListas.length ? nuevasYListas : (listas.length ? listas : base);
  const c = candidatas[Math.floor(Math.random() * candidatas.length)];
  marcarSonado(clave(c));
  return c;
}

function avisoJuego(visible) {
  const a = document.getElementById('juego-aviso');
  if (a) a.textContent = visible ? t('carregantSo') : '';
}

async function sonarPedido(pedido, ms, turno, inicio) {
  const url = await pedido;
  if (!url || !turnoVivo(turno)) return false;
  audio.src = url;
  avisoJuego(true);
  /* Sonar PRIMERO: si se espera varios segundos a saltar, el navegador puede
     bloquear el play (gesto del mando caducado). Luego se salta al medio y
     el temporizador del clip cuenta desde el salto. */
  try { await audio.play(); } catch (e) {}
  if (!turnoVivo(turno)) return false;
  if (inicio) {
    /* Espera los metadatos ANTES de sonar. Con «random» salta a un trozo del
       medio (30-55%): muchos videoclips empiezan con intro muda o hablada y
       no se oye la canción (Albert, 16/12/2026). */
    await new Promise((res) => {
      let hecho = false;
      const fin2 = () => {
        if (hecho) return;
        hecho = true;
        audio.removeEventListener('loadedmetadata', probar);
        audio.removeEventListener('durationchange', probar);
        clearTimeout(timer2);
        res();
      };
      const probar = () => {
        try {
          if (inicio === 'random') {
            const d = audio.duration;
            // La duracion puede tardar (stream): si aun no se conoce, esperar.
            if (d && isFinite(d) && d > 20) {
              audio.currentTime = d * (0.3 + Math.random() * 0.25);
              fin2();
            }
          } else {
            audio.currentTime = inicio;
            fin2();
          }
        } catch (e) { fin2(); }
      };
      const timer2 = setTimeout(fin2, 2500);
      audio.addEventListener('loadedmetadata', probar);
      audio.addEventListener('durationchange', probar);
      probar();
    });
    if (!turnoVivo(turno)) return false;
  }
  avisoJuego(true);
  try { await audio.play(); } catch (e) {}
  if (!turnoVivo(turno)) return false;
  /* ¿Está sonando de verdad? Si a los 2,5 s sigue en silencio se reintenta
     una vez (algunos navegadores rechazan el primer play) y, si sigue
     muda, se avisa: una ronda sin sonido no se puede jugar. */
  if (!(await esperarSonido(2500))) {
    try { await audio.play(); } catch (e) {}
    if (!(await esperarSonido(2000))) {
      avisoJuego(false);
      diEstado(t('sinSonido'));
      return false;
    }
  }
  avisoJuego(false);
  clearTimeout(juegoTemporizador);
  juegoTemporizador = setTimeout(() => { try { audio.pause(); } catch (e) {} }, ms);
  return true;
}

/* true cuando el audio está avanzando de verdad (no solo «play» aceptado). */
function esperarSonido(ms) {
  const t0 = Date.now();
  return new Promise((res) => {
    const mira = () => {
      if (!audio.paused && audio.currentTime > 0.05) return res(true);
      if (Date.now() - t0 >= ms) return res(false);
      setTimeout(mira, 200);
    };
    mira();
  });
}

/* --- 1. Endevina la cançó --- */
async function rondaCancion() {
  const turno = nuevoTurno();
  juegoActivo = 'cancion'; juegoSiguiente = rondaCancion;
  juegoPantalla(t('adivinaCancion'));
  const cat = window.FAMOSAS_CANCIONES || [];
  if (cat.length < 4) { diEstado('catálogo sin cargar'); return; }
  const correcta = elegirCorrecta(cat);
  juegoOps = mezclar([{ texto: correcta.titulo + ' — ' + correcta.artista, correcta: true }]
    .concat(otrosDe(cat, correcta, 3, 'id').map(c =>
      ({ texto: c.titulo + ' — ' + c.artista, correcta: false }))));
  const pedido = pedirAudio(fichaDe({ video: correcta.video,
    titulo: correcta.titulo, artista: correcta.artista }));
  juegoPintarPregunta(t('preguntaCancion'));
  /* La voz manda: la canción espera a que el locutor acabe (máx 6 s).
     Si suenan a la vez, el FireTV corta la voz al abrir el canal de la
     canción y el locutor se queda mudo (Albert, 17/12/2026). */
  await vozDecir('endevina_canco');
  if (!turnoVivo(turno)) return;
  await sonarPedido(pedido, 6500, turno, 'random');
}

/* --- 2. Endevina l'artista --- */
async function rondaArtista() {
  const turno = nuevoTurno();
  juegoActivo = 'artista'; juegoSiguiente = rondaArtista;
  juegoPantalla(t('adivinaArtista'));
  const cat = window.FAMOSAS_CANCIONES || [];
  if (cat.length < 4) { diEstado('catálogo sin cargar'); return; }
  const correcta = elegirCorrecta(cat);
  juegoOps = mezclar([{ texto: correcta.artista, correcta: true }]
    .concat(otrosDe(cat, correcta, 3, 'artista').map(c =>
      ({ texto: c.artista, correcta: false }))));
  const pedido = pedirAudio(fichaDe({ video: correcta.video,
    titulo: correcta.titulo, artista: correcta.artista }));
  juegoPintarPregunta(t('preguntaArtista'));
  vozDecir('endevina_artista');
  if (!turnoVivo(turno)) return;
  await sonarPedido(pedido, 6500, turno, 'random');
}

/* --- 3. Endevina la dècada --- */
async function rondaDecada() {
  const turno = nuevoTurno();
  juegoActivo = 'decada'; juegoSiguiente = rondaDecada;
  juegoPantalla(t('adivinaDecada'));
  const cat = (window.FAMOSAS_CANCIONES || []).filter(c => c.decada);
  if (cat.length < 4) { diEstado('catálogo sin cargar'); return; }
  const correcta = elegirCorrecta(cat);
  juegoOps = mezclar([{ texto: correcta.decada, correcta: true }]
    .concat(otrosDe(cat, correcta, 3, 'decada').map(c =>
      ({ texto: c.decada, correcta: false }))));
  const pedido = pedirAudio(fichaDe({ video: correcta.video,
    titulo: correcta.titulo, artista: correcta.artista }));
  juegoPintarPregunta(t('preguntaDecada'));
  vozDecir('endevina_decada');
  if (!turnoVivo(turno)) return;
  await sonarPedido(pedido, 6500, turno, 'random');
}

/* --- 4. Endevina l'anunci --- */
async function rondaAnuncio() {
  const turno = nuevoTurno();
  juegoActivo = 'anuncio'; juegoSiguiente = rondaAnuncio;
  juegoPantalla(t('adivinaAnuncio'));
  const cat = window.ANUNCIOS_DATA || [];
  if (cat.length < 4) { diEstado('catálogo sin cargar'); return; }
  const correcta = elegirCorrecta(cat);
  juegoOps = mezclar([{ texto: correcta.marca, correcta: true }]
    .concat(otrosDe(cat, correcta, 3, 'marca').map(c =>
      ({ texto: c.marca, correcta: false }))));
  const pedido = pedirAudio(fichaDe({ video: correcta.video,
    titulo: 'Anuncio ' + correcta.marca, inicio: correcta.inicio || 0 }));
  juegoPintarPregunta(t('preguntaMarca'));
  vozDecir('endevina_anunci');
  if (!turnoVivo(turno)) return;
  pistaAnuncio(correcta.video, 8500);
  const sono = await sonarPedido(pedido, 8500, turno, correcta.inicio || 0);
  if (!sono) pistaParar();
}

/* --- 5. La línia següent (letra sincronizada) --- */
async function rondaSiguiente() {
  const turno = nuevoTurno();
  juegoActivo = 'siguiente'; juegoSiguiente = rondaSiguiente;
  juegoPantalla(t('siguienteLinea'));
  const aviso = (txt) => grupSaltarJoc(txt);
  /* SOLO canciones con letra sincronizada garantizada: primero las FAMOSAS
     (letra desde lrclib, éxitos conocidos) y si ninguna sale, la biblioteca.
     Nunca se muestra «no tiene letra sincronizada» (Albert, 17/12/2026). */
  const famosas = window.FAMOSAS_CANCIONES || [];
  let f = null, lineas = [];
  for (let intento = 0; intento < 5 && famosas.length; intento++) {
    if (!turnoVivo(turno)) return;
    const c = elegirCorrecta(famosas);
    let letra = null;
    try {
      const r = await api('/api/letra-karaoke?titulo=' + encodeURIComponent(c.titulo) +
        '&artista=' + encodeURIComponent(c.artista || ''));
      letra = r && r.sincronizada ? r.letra : null;
    } catch (e) {}
    lineas = letra ? parseLRC(letra) : [];
    if (lineas.length >= 8) {
      f = fichaDe({ video: c.video, titulo: c.titulo, artista: c.artista });
      f._karaoke = { titulo: c.titulo, artista: c.artista };
      break;
    }
  }
  if (!f) {
    /* Respaldo: la biblioteca con letra (como siempre). */
    const cand = await cancionConLetra();
    if (!cand) { aviso(t('ponCancion')); return; }
    f = fichaDe(cand);
    try {
      const r = await api('/api/letra?cancion=' + encodeURIComponent(f.id));
      lineas = parseLRC(r && r.letra);
    } catch (e) {}
    if (!turnoVivo(turno)) return;
  }
  const candidatas = lineas.map((l, i) => i).filter((i) =>
    i + 1 < lineas.length && lineas[i].texto.trim().length >= 4 &&
    lineas[i + 1].texto.trim().length >= 4);
  if (candidatas.length < 4 || falsasPosibles(lineas) < 3) { aviso(t('sinLetra')); return; }
  const idx = candidatas[Math.floor(Math.random() * candidatas.length)];
  const correcta = lineas[idx + 1].texto;
  const vistas = new Set([correcta, lineas[idx].texto]);
  const falsas = [];
  for (const l of mezclar(lineas)) {
    if (falsas.length >= 3) break;
    const txt = l.texto.trim();
    if (txt.length < 4 || vistas.has(txt)) continue;
    vistas.add(txt); falsas.push(txt);
  }
  if (falsas.length < 3) { aviso(t('sinLetra')); return; }
  juegoOps = mezclar([{ texto: correcta, correcta: true }]
    .concat(falsas.map((txt) => ({ texto: txt, correcta: false }))));
  juegoPintarPregunta(t('preguntaSiguiente').replace('{l}', lineas[idx].texto));
  vozDecir('karaoke');
  /* Y SUENA LA CANCIÓN: la pista desde un poco antes de la línea mostrada,
     para que se oiga el contexto (antes este juego no sonaba nada). */
  const pedido = pedirAudio(f);
  await sonarPedido(pedido, 11000, turno, Math.max(0, (lineas[idx].t || 0) - 2.5));
}
function falsasPosibles(lineas) {
  const textos = new Set(lineas.map((l) => l.texto.trim()).filter((t) => t.length >= 4));
  return Math.max(0, textos.size - 1);
}

/* --- 6. De quina llista és? --- */
async function rondaLista() {
  const turno = nuevoTurno();
  juegoActivo = 'lista'; juegoSiguiente = rondaLista;
  juegoPantalla(t('listaMisteriosa'));
  const aviso = (txt) => grupSaltarJoc(txt);
  let listas = [];
  try { const r = await api('/api/listas'); listas = (r && r.listas) || []; } catch (e) {}
  if (listas.length < 2) { aviso(t('sinListas')); return; }
  const detalles = {};
  const detalleDe = async (l) => {
    if (detalles[l.id]) return detalles[l.id];
    let det = null;
    try {
      const r = await api('/api/lista?id=' + encodeURIComponent(l.id));
      det = { canciones: (r && r.canciones) || [] };
    } catch (e) {}
    detalles[l.id] = det;
    return det;
  };
  let elegida = null, ficha = null;
  for (const l of mezclar(listas)) {
    const det = await detalleDe(l);
    if (det && det.canciones.length) {
      elegida = l;
      ficha = fichaDe(det.canciones[Math.floor(Math.random() * det.canciones.length)]);
      break;
    }
  }
  if (!elegida || !ficha) { aviso(t('sinListas')); return; }
  const nombres = new Set([elegida.nombre || '']);
  const dist = [];
  for (const l of mezclar(listas)) {
    if (dist.length >= 3) break;
    if (l.id === elegida.id) continue;
    const det = await detalleDe(l);
    if (!det) continue;
    const ids = new Set(det.canciones.map((c) => c.id || c.video || ''));
    const miId = ficha.id || ficha.video || '';
    if (miId && ids.has(miId)) continue;
    const nm = l.nombre || '';
    if (!nm || nombres.has(nm)) continue;
    nombres.add(nm); dist.push(l);
  }
  if (!dist.length || !turnoVivo(turno)) { if (turnoVivo(turno)) aviso(t('sinListas')); return; }
  juegoOps = mezclar([{ texto: elegida.nombre || '', correcta: true }]
    .concat(dist.map((l) => ({ texto: l.nombre || '', correcta: false }))));
  const pedido = pedirAudio(ficha);
  juegoPintarPregunta(t('preguntaLista'));
  vozDecir('quina_canco');
  if (!turnoVivo(turno)) return;
  await sonarPedido(pedido, 8000, turno, 'random');
}

/* --- 7. Original o versió (vídeos verificados con yt-dlp, 16/12/2026) --- */
const ORIGINALES = [
  { titulo: 'La Bamba', original: { artista: 'Ritchie Valens', video: 'HwjkTH5xCTw' }, version: { artista: 'Los Lobos', video: 'nLAWPrCUQQ0' } },
  { titulo: 'Hallelujah', original: { artista: 'Leonard Cohen', video: 'YrLk4vdY28Q' }, version: { artista: 'Jeff Buckley', video: 'y8AWFf7EAc4' } },
  { titulo: 'Respect', original: { artista: 'Otis Redding', video: 'rEgKSj1VHZ0' }, version: { artista: 'Aretha Franklin', video: 'A134hShx_gw' } },
  { titulo: 'I Will Always Love You', original: { artista: 'Dolly Parton', video: 'pW2TgGy5gjY' }, version: { artista: 'Whitney Houston', video: '3JWTaaS7LdU' } },
  { titulo: 'All Along the Watchtower', original: { artista: 'Bob Dylan', video: 'bT7Hj-ea0VE' }, version: { artista: 'Jimi Hendrix', video: 'TLV4_xaYynY' } },
  { titulo: 'Twist and Shout', original: { artista: 'The Isley Brothers', video: 'cTaqn8_gMR0' }, version: { artista: 'The Beatles', video: '958mJ3rV_LQ' } },
];

async function rondaOriginal() {
  const turno = nuevoTurno();
  juegoActivo = 'original'; juegoSiguiente = rondaOriginal;
  juegoPantalla(t('originalVersion'));
  const par = ORIGINALES[Math.floor(Math.random() * ORIGINALES.length)];
  const esOriginal = Math.random() < 0.5;
  const clip = esOriginal ? par.original : par.version;
  juegoOps = mezclar([
    { texto: t('opcionOriginal').replace('{a}', par.original.artista), correcta: esOriginal },
    { texto: t('opcionVersion').replace('{a}', par.version.artista), correcta: !esOriginal },
  ]);
  const pedido = pedirAudio(fichaDe({ video: clip.video, titulo: par.titulo, artista: clip.artista }));
  juegoPintarPregunta(t('preguntaOriginal'));
  vozDecir('quina_canco');
  if (!turnoVivo(turno)) return;
  await sonarPedido(pedido, 6500, turno, 'random');
}

/* --- 8. Mode llampec: 3 segundos, puntos dobles --- */
async function rondaRelampago() {
  const turno = nuevoTurno();
  juegoActivo = 'relampago'; juegoSiguiente = rondaRelampago;
  juegoMultiplicador = 2;
  juegoPantalla(t('relampago'));
  const cat = window.FAMOSAS_CANCIONES || [];
  if (cat.length < 4) { diEstado('catálogo sin cargar'); return; }
  const correcta = elegirCorrecta(cat);
  juegoOps = mezclar([{ texto: correcta.titulo + ' — ' + correcta.artista, correcta: true }]
    .concat(otrosDe(cat, correcta, 3, 'id').map((c) =>
      ({ texto: c.titulo + ' — ' + c.artista, correcta: false }))));
  const pedido = pedirAudio(fichaDe({ video: correcta.video, titulo: correcta.titulo, artista: correcta.artista }));
  juegoPintarPregunta(t('preguntaCancion'));
  vozDecir('endevina_canco');
  await sonarPedido(pedido, 3000, turno, 'random');
}

/* --- 5. Bingo musical (cartró de 9) --- */
const bingo = { carton: [], marcadas: new Set(), actual: null, turno: 0, resolviendo: false };

async function rondaBingo() {
  bingo.turno = nuevoTurno();
  juegoActivo = 'bingo'; juegoSiguiente = rondaBingo;
  juegoPantalla(t('bingo'));
  const cat = window.FAMOSAS_CANCIONES || [];
  if (cat.length < 9) { diEstado('catálogo sin cargar'); return; }
  bingo.carton = mezclar(cat).slice(0, 9);
  bingo.marcadas = new Set();
  bingo.actual = null;
  bingo.resolviendo = false;
  bingoPintar();
  bingo.carton.forEach((c, i) => setTimeout(() => { pedirAudio(fichaDe({ video: c.video, titulo: c.titulo, artista: c.artista })).catch(() => {}); }, 400 * (i + 1)));
  vozDecir('quina_canco');
  if (!turnoVivo(bingo.turno)) return;
  await bingoSiguienteClip(bingo.turno);
}

function bingoPintar(reciente, error, foco) {
  $('#juego-tv-caja').innerHTML =
    `<p class="pregunta">${esc(t('bingoEscolta'))}</p>
     <p class="aviso" id="juego-aviso"></p>
     <div class="bingo-tarjeta">${bingo.carton.map((c, i) =>
       `<button class="bingo-celda${bingo.marcadas.has(i) ? ' marcada bloqueada' : ''}${i === reciente ? ' recien' : ''}${i === error ? ' fallada' : ''}"
          data-celda="${i}">${esc(c.titulo)}</button>`
     ).join('')}</div>`;
  $('#juego-tv-caja').querySelectorAll('.bingo-celda').forEach(b => {
    b.onclick = () => bingoTocar(Number(b.dataset.celda));
  });
  /* En fallar, el focus es queda on era el comandament (cel·la de
     l'error); si no, primera cel·la lliure com sempre. */
  const destino = (foco !== undefined && foco !== null)
    ? $('#juego-tv-caja').querySelector(`[data-celda="${foco}"]`)
    : $('#juego-tv-caja').querySelector('.bingo-celda:not(.marcada)');
  if (destino) destino.focus();
}

async function bingoSiguienteClip(turno, evitar) {
  let libres = bingo.carton.map((c, i) => i).filter(i => !bingo.marcadas.has(i));
  if (!libres.length) return;
  /* Després d'un error, la següent no és la mateixa que s'acaba de
     revelar (si només en queda una lliure, és aquella i prou). */
  const otras = libres.filter(i => i !== evitar);
  if (otras.length) libres = otras;
  bingo.actual = libres[Math.floor(Math.random() * libres.length)];
  const c = bingo.carton[bingo.actual];
  await sonarPedido(pedirAudio(fichaDe({ video: c.video, titulo: c.titulo,
    artista: c.artista })), 6500, turno, 'random');
}

async function bingoTocar(i) {
  /* actual pot ser 0 (primera cel·la): comparar amb null, no !actual,
     o aquella cançó no es podia marcar mai. resolviendo tanca el
     doble toc mentre es resol l'error/l'encert. */
  if (bingo.actual === null || bingo.resolviendo || bingo.marcadas.has(i)) return;
  bingo.resolviendo = true;
  const liderAbans = grupLiderIdx();
  if (i === bingo.actual) {
    bingo.marcadas.add(i);
    aplicarPunts(50); juegoRacha++;
    pintarMarcador();
    clearTimeout(juegoTemporizador);
    try { audio.pause(); } catch (e) {}
    bingoPintar(i);
    confeti($('#juego-tv-caja').querySelector(`[data-celda="${i}"]`));
    if (grup && juegoPuntos >= GRUP_META) {
      bingo.resolviendo = false;
      grupFiJoc();
      return;
    }
    if (bingo.marcadas.size === bingo.carton.length) {
      bingo.resolviendo = false;
      setTimeout(() => confeti(), 250);
      diEstado(t('bingoCompleto'));
      vozDecir('record');
      grupPassarTorn(); pintarMarcador();
      botonSiguiente();
      return;
    }
    if (grup) grupVeuResposta(true, liderAbans); else vozDecir('correcte');
    grupPassarTorn(); pintarMarcador();
    if (!turnoVivo(bingo.turno)) { bingo.resolviendo = false; return; }
    /* bingoSiguienteClip fixa la nova actual abans d'esperar l'àudio:
       es pot respondre mentre sona el clip, no cal esperar que acabi. */
    const clip = bingoSiguienteClip(bingo.turno);
    bingo.resolviendo = false;
    await clip;
  } else {
    /* Error (Albert, 24/12/2026: «no segueix a la següent, ja no et
       deixa jugar»): es marca la cel·la fallada en vermell, es diu
       quina era i se segueix amb la següent cançó. La cel·la no es
       bloqueja: la seva cançó encara pot sortir més endavant. */
    const era = bingo.actual;
    aplicarPunts(-25);
    juegoRacha = 0;
    pintarMarcador();
    clearTimeout(juegoTemporizador);
    try { audio.pause(); } catch (e) {}
    bingoPintar(null, i, i);
    const aviso = $('#juego-aviso');
    if (aviso) aviso.textContent = t('fallo')
      .replace('{t}', bingo.carton[era].titulo)
      .replace('{a}', bingo.carton[era].artista);
    if (grup) grupVeuResposta(false, liderAbans); else vozDecir('fallo');
    sfx('fallo');
    await esperar(1400);
    if (!turnoVivo(bingo.turno)) { bingo.resolviendo = false; return; }
    grupPassarTorn(); pintarMarcador();
    bingoPintar(null, null, i);
    const clip = bingoSiguienteClip(bingo.turno, era);
    bingo.resolviendo = false;
    await clip;
  }
}

/* --- 6. Ruleta de les teves llistes --- */
async function rondaRuleta() {
  juegoActivo = 'ruleta'; juegoSiguiente = rondaRuleta;
  juegoPantalla(t('ruleta'));
  $('#juego-tv-caja').innerHTML =
    `<div class="ruleta-caja">
       <p class="pregunta">${esc(t('ruletaToca'))}</p>
       <div class="ruleta-nombre" id="ruleta-nombre">♪</div>
       <button class="op" id="ruleta-girar">${esc(t('girar'))}</button>
     </div>`;
  const b = $('#ruleta-girar');
  b.onclick = girarRuleta;
  b.focus();
}

async function girarRuleta() {
  const turno = nuevoTurno();
  const boton = $('#ruleta-girar');
  const nombre = $('#ruleta-nombre');
  if (!boton || !nombre) return;
  boton.disabled = true;
  let listas = [];
  try { const r = await api('/api/listas'); listas = (r && r.listas) || []; } catch (e) {}
  if (!listas.length) {
    diEstado(t('sinListas'));
    boton.disabled = false;
    return;
  }
  vozDecir('ruleta');
  for (let k = 0; k < 14; k++) {
    nombre.textContent = listas[Math.floor(Math.random() * listas.length)].nombre || '';
    await esperar(80 + k * 20);
  }
  const elegida = listas[Math.floor(Math.random() * listas.length)];
  nombre.textContent = elegida.nombre || '';
  let canciones = [];
  try {
    const r = await api('/api/lista?id=' + encodeURIComponent(elegida.id));
    canciones = (r && r.canciones) || [];
  } catch (e) {}
  if (canciones.length) {
    if (!turnoVivo(turno)) return;
    const f = fichaDe(canciones[Math.floor(Math.random() * canciones.length)]);
    await reproducir(f);
    nombre.textContent = (elegida.nombre || '') + ' — ' + (f.titulo || '');
    nombre.classList.remove('tick');
    void nombre.offsetWidth;
    nombre.classList.add('tick');
    confeti(nombre);
  }
  if (!/^$/.test(boton.textContent)) boton.textContent = t('girarOtra');
  boton.disabled = false;
  boton.focus();
}

/* --- mode sol / grup: pantalles i torneig --- */
function titolJoc(cual) {
  const fila = JUEGOS_TEXTO.find(([id]) => id === cual);
  return fila ? t(fila[1]) : t('juegos');
}
function obrirModeJoc(cual) {
  nuevoTurno(); vozParar(); pistaParar();
  juegoActivo = cual;
  if (grup) {
    modeJoc = 'grup';
    /* Ja hi ha grup: canvi de joc a mà sense tornar a preguntar.
       Noms, punts de cadascú, victòries, total i torn es conserven;
       el torneig torna a començar per aquest joc. */
    grup.ordre = grupOrdre(cual); grup.idx = 0;
    grup.jocAcabat = false; grup.final = false; grup.ultimDit = false;
    juegoPuntos = grupJugador().punts;
    juegoRacha = grupJugador().racha || 0;
    RONDAS[cual]();
    return;
  }
  modeJoc = null;   // encara sense triar: capçalera buida
  juegoPuntos = 0; juegoRacha = 0;
  juegoPantalla(titolJoc(cual));
  $('#juego-tv-caja').innerHTML =
    `<div class="mode-botons">
       <button class="mode-boto" id="mode-sol"><b>${esc(t('modeSol'))}</b>
         <small>${esc(t('modeSolD'))}</small></button>
       <button class="mode-boto" id="mode-grup"><b>${esc(t('modeGrup'))}</b>
         <small>${esc(t('modeGrupD'))}</small></button>
     </div>
     <p class="aviso">${esc(t('metaPunts'))}</p>`;
  $('#mode-sol').onclick = () => {
    grup = null; modeJoc = 'sol'; juegoPuntos = 0; juegoRacha = 0;
    RONDAS[cual]();
  };
  $('#mode-grup').onclick = () => grupQuants(cual);
  focoPosar($('#mode-sol'));
}
function grupQuants(cual) {
  juegoPantalla(t('modeGrup'));
  $('#juego-tv-caja').innerHTML =
    `<p class="pregunta">${esc(t('quantsJugadors'))}</p>
     <div class="mode-quants">${[2, 3, 4, 5, 6].map(n =>
       `<button class="mode-n" data-n="${n}">${n}</button>`).join('')}</div>`;
  $$('#juego-tv-caja .mode-n').forEach(b => {
    b.onclick = () => grupNoms(cual, Number(b.dataset.n));
  });
  focoPosar($('#juego-tv-caja .mode-n'));
}
function grupNoms(cual, n) {
  juegoPantalla(t('modeGrup'));
  $('#juego-tv-caja').innerHTML =
    `<div class="mode-noms">${Array.from({ length: n }, (_, i) =>
       `<label>${esc(t('nomJugador').replace('{n}', i + 1))}
          <input class="mode-nom" maxlength="14" autocomplete="off"
            value="${esc(t('jugadorN').replace('{n}', i + 1))}"></label>`).join('')}
     </div>
     <button class="siguiente" id="mode-comencar">${esc(t('comencar'))}</button>`;
  $('#mode-comencar').onclick = () => {
    const noms = $$('#juego-tv-caja .mode-nom').map((inp, i) =>
      inp.value.trim() || t('jugadorN').replace('{n}', i + 1));
    grup = {
      jugadors: noms.map(nom => ({ nom, punts: 0, total: 0, victories: 0, racha: 0 })),
      torn: 0, ordre: grupOrdre(cual), idx: 0, jocAcabat: false,
    };
    modeJoc = 'grup';
    grupComencarJoc();
  };
  focoPosar($('#juego-tv-caja .mode-nom'));
}
/* Joc sense material (sense lletra, sense llistes): en grup no pot
   bloquejar el torneig repetint la mateixa ronda morta. Salta al
   següent joc sense guanyador; en sol, «Una altra ronda» com sempre. */
function grupSaltarJoc(txt) {
  $('#juego-tv-caja').innerHTML = '<p class="pregunta">' + esc(txt) + '</p>';
  if (!grup) { botonSiguiente(); return; }
  const ultim = grup.idx >= grup.ordre.length - 1;
  const b = document.createElement('button');
  b.className = 'siguiente';
  b.textContent = ultim ? t('guanyadorFinal') : t('seguentJoc');
  b.onclick = () => {
    if (ultim) { grupFinal(); return; }
    grup.idx++;
    grup.torn = grup.idx % grup.jugadors.length;
    grupComencarJoc();
  };
  $('#juego-tv-caja').appendChild(b);
  focoPosar(b);
}
function grupComencarJoc() {
  grup.jocAcabat = false;
  grup.ultimDit = false;
  grup.jugadors.forEach(j => { j.punts = 0; j.racha = 0; });
  juegoPuntos = grupJugador().punts; juegoRacha = 0;
  RONDAS[grup.ordre[grup.idx]]();
}
function grupFiJoc() {
  if (!grup || grup.jocAcabat) return;
  grup.jocAcabat = true;
  const guanyador = grupJugador();
  guanyador.victories++;
  nuevoTurno(); pistaParar();
  try { audio.pause(); } catch (e) {}
  juegoPantalla(titolJoc(grup.ordre[grup.idx]));
  pintarMarcador();
  const ultim = grup.idx >= grup.ordre.length - 1;
  $('#juego-tv-caja').innerHTML =
    `<p class="pregunta">🏆 ${esc(t('guanyadorJoc'))}</p>
     <div class="guanyador-nom">${esc(guanyador.nom)}</div>
     <p class="aviso">${guanyador.punts} ${esc(t('puntos'))} · 🏆 ${guanyador.victories} ${esc(t('jocsGuanyats'))}</p>
     <button class="siguiente" id="grup-seguent">${esc(ultim ? t('guanyadorFinal') : t('seguentJoc'))}</button>`;
  confeti(); setTimeout(() => confeti(), 350);
  sfx('racha');
  const idxFi = grup.idx;
  vozDecir('guanyador_joc').then(() => {
    if (!ultim && grup && grup.jocAcabat && grup.idx === idxFi) {
      vozDecir('seguent_joc');
    }
  });
  $('#grup-seguent').onclick = () => {
    if (ultim) { grupFinal(); return; }
    grup.idx++;
    grup.torn = grup.idx % grup.jugadors.length;   // comença un altre cada joc
    grupComencarJoc();
  };
  focoPosar($('#grup-seguent'));
}
async function grupChampions() {
  /* We Are The Champions cercada i sonada com la resta de cançons:
     es resol en directe, no es descarrega cap fitxer. */
  try {
    const r = await api('/api/buscar?q=' +
      encodeURIComponent('We Are The Champions Queen') + '&limite=5');
    const lista = (r && r.resultados) || [];
    const tria = lista.find(c => /champion/i.test(c.titulo || '')) || lista[0];
    if (!tria) return;
    const url = await pedirAudio(fichaDe(tria));
    if (!url || !grup) return;
    audio.src = url;
    await audio.play().catch(() => {});
  } catch (e) {}
}
function grupFinal() {
  grup.final = true;
  const guanyador = grupGuanyadorFinal(grup.jugadors);
  nuevoTurno(); pistaParar();
  juegoPantalla(t('guanyadorFinal'));
  pintarMarcador();
  $('#juego-tv-caja').innerHTML =
    `<p class="pregunta">🏆 ${esc(t('guanyadorFinal'))} 🏆</p>
     <div class="guanyador-nom final">${esc(guanyador.nom)}</div>
     <p class="aviso">🏆 ${guanyador.victories} ${esc(t('jocsGuanyats'))} · ${guanyador.total} ${esc(t('puntos'))}</p>
     <button class="siguiente" id="grup-tornar">${esc(t('tornarJugar'))}</button>`;
  confeti();
  [300, 650, 1000, 1450].forEach(ms => setTimeout(() => confeti(), ms));
  vozDecir('guanyador_final').then(() => {
    if (grup && grup.final) vozDecir('revanja');
  });
  grupChampions();
  $('#grup-tornar').onclick = () => {
    try { audio.pause(); } catch (e) {}
    grup.jugadors.forEach(j => { j.punts = 0; j.total = 0; j.victories = 0; j.racha = 0; });
    grup.idx = 0; grup.torn = 0; grup.final = false;
    grupComencarJoc();
  };
  focoPosar($('#grup-tornar'));
}

/* --- arranque de cada juego desde su tarjeta --- */
const RONDAS = {
  cancion: rondaCancion, artista: rondaArtista, decada: rondaDecada,
  anuncio: rondaAnuncio, siguiente: rondaSiguiente, lista: rondaLista,
  original: rondaOriginal, relampago: rondaRelampago,
  bingo: rondaBingo, ruleta: rondaRuleta,
};

$$('.juego-boton').forEach(b => {
  b.addEventListener('focus', presentadorPrecargar);
  b.addEventListener('mouseenter', presentadorPrecargar);
  b.onclick = () => {
    presentadorPrecargar();
    const cual = b.dataset.juego;
    if (cual === 'karaoke') { abrirKaraoke(); return; }
    const ronda = RONDAS[cual];
    if (!ronda) return;
    juegoPuntos = 0; juegoRacha = 0;
    /* Jocs amb encert: primer sol o grup. Ruleta no té encert: directa. */
    if (GRUP_JOCS.includes(cual)) { obrirModeJoc(cual); return; }
    ronda();   // ruleta: el grup es conserva per al següent joc
  };
});

/* Saludo del presentador la primera vez que se abren los juegos. */
let saludado = false;
$('#nav-juegos').addEventListener('click', () => {
  presentadorPrecargar();
  if (saludado || !$('#juego-tv').hidden) return;
  saludado = true;
  vozDecir('hola');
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

/* Elige de la biblioteca una canción que de verdad tenga letra
   sincronizada; si no hay, la primera que haya. */
async function cancionConLetra() {
  let cs = [];
  try {
    const b = await api('/api/biblioteca');
    cs = ((b && b.canciones) || []).filter((c) => c && c.id);
  } catch (e) {}
  if (!cs.length) {
    try {
      const r = await api('/api/buscar?q=a&limite=20');
      cs = ((r && r.resultados) || []).filter((c) => c && c.id);
    } catch (e) {}
  }
  const prueba = (c) => /prueba|^tema \d|^pista/i.test(String(c.titulo || ''));
  cs.sort((a, b) => (prueba(a) ? 1 : 0) - (prueba(b) ? 1 : 0));
  for (const c of cs.slice(0, 4)) {
    try {
      const l = await api('/api/letra?cancion=' + encodeURIComponent(c.id));
      if (l && l.letra && /\[\d{1,2}:\d{2}/.test(l.letra)) return c;
    } catch (e) {}
  }
  return cs[0] || null;
}

/* ===== ELEGIR CANCIÓN PARA EL KARAOKE =====
   Al pulsar Karaoke ya no se coge lo que suene: se abre una pantalla para
   ELEGIR. Buscador arriba, grupos (Totes / Catalanes / Espanyoles /
   Estrangeres) y una lista vertical. Solo se puede cantar lo que tiene
   letra sincronizada de verdad: se comprueba en lrclib y se marca ✓. */
let keGrupo = null; /* null = sin bandera pulsada: no se muestran canciones */
let keTexto = '';
let keLista = [];
let keCacheLetra = {};     // 'titulo|artista' → {sincronizada}
let keListo = false;
let keBuscarT = 0;

/* La lista que se ve: el catálogo del grupo, o lo que se haya buscado. */
function keListaActual() {
  if (keTexto) return keLista;
  if (!keGrupo) return []; /* sin bandera pulsada: nada de canciones */
  const cat = window.KARAOKE_CANCIONES || [];
  return keGrupo === 'totes' ? cat : cat.filter((c) => c.idioma === keGrupo);
}
/* Busca en el servidor: lo de casa primero y lo de YouTube detrás. */
async function keBuscar(texto) {
  let r;
  try { r = await api('/api/buscar?texto=' + encodeURIComponent(texto) + '&limite=20'); }
  catch (e) { return; }
  const filas = (r && r.resultados) || [];
  keLista = filas.map((c) => ({
    titulo: c.titulo || '', artista: c.artista || '',
    idioma: c.idioma || 'es', video: c.video || '', id: c.id || '',
  }));
  kePintar();
}
/* Teclado de la tele dentro de la pantalla nueva: las flechas bajan por la
   lista y Escape vuelve a los juegos. */
document.addEventListener('keydown', (e) => {
  if ($('#karaoke-elegir').hidden) return;
  if (e.key === 'Escape' || e.key === 'GoBack') { keCerrar(); e.preventDefault(); return; }
  if (['ArrowDown', 'ArrowUp', 'ArrowRight', 'ArrowLeft'].indexOf(e.key) < 0) return;
  const tgt = e.target;
  /* En el buscador manda el foco normal del mando (salir del campo). */
  if (tgt && tgt.id === 'ke-buscador') return;
  const enCancion = tgt && tgt.classList && tgt.classList.contains('ke-cancion');
  const enGrupo = tgt && tgt.classList && tgt.classList.contains('ke-grupo');
  const filas = $$('#ke-lista .ke-cancion');
  const grupos = $$('#ke-grupos .ke-grupo');

  /* IZQUIERDA/DERECHA: solo dentro de la fila de canciones, en ARO
     (del final se vuelve al principio). Entre banderas manda la
     navegación normal del mando. */
  if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
    if (!enCancion || !filas.length) return;
    const i = filas.indexOf(tgt);
    const sig = filas[(i + (e.key === 'ArrowRight' ? 1 : -1) + filas.length) % filas.length];
    if (sig) { sig.focus(); e.preventDefault(); }
    return;
  }

  /* ABAJO: de una bandera a la primera canción; por la fila, con vuelta
     al principio (aro). Antes una flecha «arriba» desde una bandera caía
     en una canción cualquiera de la cola. */
  if (e.key === 'ArrowDown') {
    if (enGrupo && filas.length) { filas[0].focus(); e.preventDefault(); return; }
    if (enCancion && filas.length) {
      const i = filas.indexOf(tgt);
      const sig = filas[(i + 1) % filas.length];
      if (sig) { sig.focus(); e.preventDefault(); }
      return;
    }
    return;
  }

  /* ARRIBA: la primera canción vuelve a SU bandera, y de la bandera al
     buscador (recorrido completo: buscador → banderas → canciones →
     banderas → buscador, en círculo). */
  if (e.key === 'ArrowUp') {
    if (enCancion && filas.length) {
      const i = filas.indexOf(tgt);
      if (i === 0) {
        const g = $('#ke-grupos .ke-grupo.activo') || grupos[0];
        if (g) { g.focus(); e.preventDefault(); }
      } else {
        const alt = filas[i - 1];
        if (alt) { alt.focus(); e.preventDefault(); }
      }
      return;
    }
    if (enGrupo) {
      const b = $('#ke-buscador');
      if (b) { b.focus(); e.preventDefault(); }
      return;
    }
    return;
  }
});
$('#ke-buscador').addEventListener('input', () => {
  clearTimeout(keBuscarT);
  keTexto = $('#ke-buscador').value.trim();
  if (keTexto.length < 2) { keLista = []; kePintar(); return; }
  keBuscarT = setTimeout(() => keBuscar(keTexto), 500);
});
$('#ke-buscador').addEventListener('keydown', (e) => {
  if (e.key === 'Enter') keBuscar($('#ke-buscador').value.trim());
});
$$('#ke-grupos .ke-grupo').forEach((b) => {
  b.onclick = () => {
    keGrupo = b.dataset.keGrupo;
    $$('#ke-grupos .ke-grupo').forEach((x) => x.classList.toggle('activo', x === b));
    keTexto = ''; $('#ke-buscador').value = '';
    keLista = [];
    kePintar();
    const primero = $('#ke-lista .ke-cancion');
    if (primero) primero.focus();
    /* Precarga el audio de las primeras canciones del grupo (caché local). */
    kePrecargarGrupo(keGrupo);
  };
});

function keNombreGrupo(g) {
  if (g === 'ca') return t('keCa');
  if (g === 'es') return t('keEs');
  if (g === 'en') return t('keEn');
  return t('keTotes');
}
function keClave(c) { return (c.titulo || '') + '|' + (c.artista || ''); }

/* Vídeo de una canción: el que trae la lista, o el que se haya buscado
   en YouTube una vez (queda guardado en el navegador de la tele). */
function keVideo(c) {
  if (c.video) return c.video;
  try {
    const g = JSON.parse(localStorage.getItem('soundds.tv.karaokeVideos') || '{}');
    const v = g[keClave(c)];
    if (v) return v;
  } catch (e) {}
  return '';
}
async function keBuscarVideo(c) {
  const tenia = keVideo(c);
  if (tenia) return tenia;
  const q = (c.titulo + ' ' + c.artista + ' karaoke').trim();
  let r;
  try { r = await api('/api/buscar?texto=' + encodeURIComponent(q) + '&limite=8'); }
  catch (e) { return ''; }
  const filas = (r && r.resultados) || [];
  /* El buscador trae `id_externo` (o `referencia` completa), NO `video`. */
  const videoDe = (x) => (x && (x.video || x.id_externo || '')).toString().trim();
  const bueno = filas.find((x) => videoDe(x)) || null;
  if (!bueno) return '';
  const vid = videoDe(bueno).split('?')[0].split('/').pop().replace(/^watch\?v=/, '');
  try {
    const g = JSON.parse(localStorage.getItem('soundds.tv.karaokeVideos') || '{}');
    g[keClave(c)] = vid;
    localStorage.setItem('soundds.tv.karaokeVideos', JSON.stringify(g));
  } catch (e) {}
  return vid;
}

async function keMarcar(c) {
  const clave = keClave(c);
  if (keCacheLetra[clave]) return keCacheLetra[clave];
  let r;
  try {
    r = await api('/api/letra-karaoke?titulo=' + encodeURIComponent(c.titulo) +
      '&artista=' + encodeURIComponent(c.artista || ''));
  } catch (e) { r = null; }
  const estado = { sincronizada: !!(r && r.sincronizada) };
  keCacheLetra[clave] = estado;
  return estado;
}

/* Pinta la lista del grupo elegido (o lo que se haya buscado). */
function kePintar() {
  const caja = $('#ke-lista');
  if (!caja) return;
  const filas = keListaActual().slice();
  caja.innerHTML = filas.map((c) => {
    const est = keCacheLetra[keClave(c)];
    const marca = est ? (est.sincronizada ? '<span class="ke-ok">✓ karaoke</span>'
      : '<span class="ke-no">' + esc(t('keNoLetra')) + '</span>') : '<span class="ke-no">…</span>';
    /* Carátula: la de YouTube si sabemos el vídeo (por id o por la memoria
       de la tele); si no, el dibujo del ecualizador. Carrusel vertical. */
    /* El WebView viejo del FireTV no renderiza SVG dentro de <img> en
       este contexto: para las canciones sin vídeo se usa el PNG de la
       marca (icono-192.png), que sí pinta siempre. */
    const video = keVideo(c);
    const cara = video
      ? 'https://i.ytimg.com/vi/' + encodeURIComponent(video) + '/mqdefault.jpg'
      : '/img/icono-192.png';
    return `<button class="ke-cancion" data-ke-titulo="${esc(c.titulo)}" data-ke-artista="${esc(c.artista || '')}" data-ke-idioma="${esc(c.idioma || '')}">
      <span class="ke-caja"><img class="ke-caratula" src="${esc(cara)}" alt="" loading="lazy" onerror="this.style.visibility='hidden'">
      <span class="ke-idioma ${esc(c.idioma || '')}">${esc((c.idioma || '').toUpperCase())}</span>
      <span class="ke-estado">${marca}</span></span>
      <span class="ke-textos"><b>${esc(c.titulo)}</b><small>${esc(c.artista || '')}</small></span></button>`;
  }).join('');
  caja.querySelectorAll('[data-ke-titulo]').forEach((b) => {
    b.onclick = async () => {
      const titulo = b.dataset.keTitulo, artista = b.dataset.keArtista;
      const c = { titulo, artista, idioma: b.dataset.keIdioma };
      const est = await keMarcar(c);
      kePintarUn(b, est);
      if (est.sincronizada) keCantar(c);
      else diEstado(t('keAvisa'));
    };
  });
  if (!filas.length) {
    const aviso = (keGrupo || keTexto) ? t('keNada') : t('keTria');
    caja.innerHTML = '<p class="vacio">' + esc(aviso) + '</p>';
  }
}
function kePintarUn(b, est) {
  const est2 = b.querySelector('.ke-estado');
  if (est2 && est) est2.innerHTML = est.sincronizada
    ? '<span class="ke-ok">✓ karaoke</span>' : '<span class="ke-no">' + t('keNoLetra') + '</span>';
}

/* Abre la pantalla de elegir. */
async function keAbrir() {
  keListo = false;
  keLista = [];
  $('#ke-titulo').textContent = t('keTitulo');
  $('#ke-buscador').placeholder = t('kePh');
  /* OJO: antes esto hacía textContent sobre el botón ENTERO y borraba la
     bandera de dentro — por eso jamás se había visto ninguna. Solo se
     actualiza el <b> de la etiqueta. Además, al entrar NO hay grupo:
     las canciones aparecen solo al pulsar una bandera (Albert, 17/12/2026). */
  keGrupo = null; keTexto = '';
  const inp = $('#ke-buscador');
  if (inp) inp.value = '';
  $$('#ke-grupos .ke-grupo').forEach((b) => {
    b.classList.remove('activo');
    const lbl = b.querySelector('b');
    if (lbl) lbl.textContent = keNombreGrupo(b.dataset.keGrupo);
  });
  $('#karaoke-elegir').hidden = false;
  $('#pan-juegos').hidden = true;
  $('#juego-tv').hidden = true;
  presentadorMostrar();
  kePintar();
  const b = $('#ke-lista .ke-cancion');
  /* El foco al ENTRAR está en el BUSCADOR, como pidió Albert. */
  const busc = $('#ke-buscador');
  if (busc) busc.focus();
  try { vozDecir('karaoke'); } catch (e) {}
  keListo = true;
  /* PRECARGA con barra (estilo consola, como pidió Albert): las canciones
     se comprueban una a una y la barra sube con cada una. Mientras juegas,
     el resto de resoluciones siguen en segundo plano. */
  const carga = $('#ke-carga'), dentro = $('#ke-carga-dentro');
  if (carga) carga.hidden = false;
  if (dentro) dentro.style.width = '0%';
  const todas = (window.KARAOKE_CANCIONES || []);
  const total = todas.length || 1;
  let hechas = 0;
  for (const c of todas) {
    if ($('#karaoke-elegir').hidden) return;
    await keMarcar(c);
    hechas++;
    if (dentro) dentro.style.width = Math.round((hechas / total) * 100) + '%';
    if ($('#karaoke-elegir').hidden) return;
    /* Marca EN SU SITIO, sin repintar la lista: el innerHTML completo
       perdía el foco y la pantalla «se refrescaba» cada pocos segundos. */
    const est = keCacheLetra[keClave(c)];
    if (est) {
      $$('#ke-lista .ke-cancion').forEach((btn) => {
        if (btn.dataset.keTitulo === c.titulo &&
            (btn.dataset.keArtista || '') === (c.artista || '')) kePintarUn(btn, est);
      });
    }
  }
  if (carga) setTimeout(() => { carga.hidden = true; }, 900);
}
function keCerrar() {
  $('#karaoke-elegir').hidden = true;
  /* Si se sale mientras una canción de karaoke está sonando, se para. */
  try { audio.pause(); } catch (e) {}
  $('#sonando').hidden = true;
  diEstado('');
  /* Volver a Juegos pasando por irA: es quien garantiza el panel visible,
     el foco en la primera tarjeta y el presentador como toque. */
  $('#pan-juegos').hidden = false;
  irA('juegos');
}
/* Elegida una canción: se busca su vídeo (si no está), se pone a sonar y
   se abre el karaoke con ella. */
/* ===== PRECARGA DE AUDIO (anti-desincronía) =====
   Los primeros audios del grupo se bajan a la CACHÉ DEL DISPOSITIVO y se
   reproducen desde ahí: empiezan al instante y sin tirones de red, así la
   letra (anclada a audio.currentTime) no se puede desincronizar (Albert). */
const KE_AUDIO_CACHE = 'soundds-ke-audio';
const KE_AUDIO_MAX = 12;
function keVidLimpio(x) {
  if (!x) return '';
  const s = String(x);
  const m = s.match(/[?&]v=([A-Za-z0-9_-]{6,})/) || s.match(/youtu\.be\/([A-Za-z0-9_-]{6,})/) ||
    s.match(/vi\/([A-Za-z0-9_-]{6,})/) || s.match(/^([A-Za-z0-9_-]{11})$/);
  return m ? m[1] : s.split('?')[0].split('/').pop();
}
async function keAudioCachado(video) {
  const vid = keVidLimpio(video);
  if (!vid || typeof caches === 'undefined') return '';
  try {
    const ca = await caches.open(KE_AUDIO_CACHE);
    const r = await ca.match('ke:' + vid);
    if (!r) return '';
    return URL.createObjectURL(await r.blob());
  } catch (e) { return ''; }
}
async function kePrecargarAudio(c) {
  if (typeof caches === 'undefined') return false;
  try {
    const video = await keBuscarVideo(c);
    if (!video) return false;
    const ca = await caches.open(KE_AUDIO_CACHE);
    const clave = 'ke:' + keVidLimpio(video);
    if (await ca.match(clave)) return true;
    const f = fichaDe({ video, titulo: c.titulo, artista: c.artista });
    const r = await api('/api/resolver', { ficha: f });
    if (!r || !r.ok) return false;
    const resp = await fetch(urlDeAudio(r));
    if (!resp || !resp.ok) return false;
    await ca.put(clave, resp);
    /* Que no llene el disco de la tele: como máximo KE_AUDIO_MAX audios. */
    let idx = [];
    try { idx = JSON.parse(localStorage.getItem('soundds.tv.keAudioIdx') || '[]'); } catch (e) {}
    idx = idx.filter((x) => x !== clave);
    idx.push(clave);
    while (idx.length > KE_AUDIO_MAX) {
      const v = idx.shift();
      try { await ca.delete(v); } catch (e) {}
    }
    try { localStorage.setItem('soundds.tv.keAudioIdx', JSON.stringify(idx)); } catch (e) {}
    return true;
  } catch (e) { return false; }
}
/* Baja en segundo plano los primeros audios del grupo pulsado. Si la barra
   de oro está libre (la precarga de letras ya terminó), se usa para ella. */
let keAudioPrecargando = false;
async function kePrecargarGrupo(grupo) {
  if (!grupo || keAudioPrecargando) return;
  keAudioPrecargando = true;
  const cat = grupo === 'totes' ? (window.KARAOKE_CANCIONES || [])
    : (window.KARAOKE_CANCIONES || []).filter((c) => c.idioma === grupo);
  const barra = $('#ke-carga'), dentro = $('#ke-carga-dentro');
  const mia = barra && barra.hidden;
  try {
    if (mia) { barra.hidden = false; if (dentro) dentro.style.width = '0%'; }
    const n = Math.min(6, cat.length);
    for (let i = 0; i < n; i++) {
      if ($('#karaoke-elegir').hidden) return;
      await kePrecargarAudio(cat[i]);
      if (mia && dentro) dentro.style.width = Math.round(((i + 1) / n) * 100) + '%';
    }
    if (mia) setTimeout(() => { barra.hidden = true; }, 900);
  } finally { keAudioPrecargando = false; }
}

async function keCantar(c) {
  diEstado(t('cargarLetra'));
  const video = await keBuscarVideo(c);
  if (!video) { diEstado(t('keAvisa')); return; }
  const f = fichaDe({ video, titulo: c.titulo, artista: c.artista });
  f._karaoke = { titulo: c.titulo, artista: c.artista };
  cola = [f]; indice = 0;
  reproducir(f);
  await arrancarKaraokeCon(f);
}

async function abrirKaraoke() {
  keAbrir();
}


/* Abre el karaoke con una canción CONCRETA (elegida en la pantalla nueva
   o la que ya estaba sonando en la aplicación). */
/* Desfase de la letra (Albert, 17/12/2026): «la letra va como 4 frases
   antes que la música». La letra de lrclib es del tema de estudio y el
   vídeo de YouTube casi siempre lleva una intro más larga: la letra se
   RETRASA KE_AJUSTE_SEGUNDOS para que coincida con lo que suena. Solo
   afecta al karaoke de catálogo (los ficheros de la biblioteca van con su
   letra, que ya cuadra). Ajustable aquí si alguna canción se desvía. */
const KE_AJUSTE_SEGUNDOS = 8;
let keAjuste = 0;

async function arrancarKaraokeCon(f) {
  if (!f || !f.id) {
    const cand = await cancionConLetra();
    if (!cand) { diEstado(t('ponCancion')); return; }
    f = fichaDe(cand);
    cola = [f]; indice = 0;
    reproducir(f);
  }
  diEstado(t('cargarLetra'));
  let r;
  try {
    /* Canción elegida en la pantalla nueva: su letra está en lrclib, no en
       la biblioteca. Las de la aplicación se leen como siempre. */
    const url = f._karaoke
      ? '/api/letra-karaoke?titulo=' + encodeURIComponent(f._karaoke.titulo) +
        '&artista=' + encodeURIComponent(f._karaoke.artista || '')
      : '/api/letra?cancion=' + encodeURIComponent(f.id);
    r = await api(url);
  } catch (e) { return; }
  diEstado('');
  karaokeLineas = parseLRC(r && r.letra);
  keAjuste = f._karaoke ? KE_AJUSTE_SEGUNDOS : 0;
  $('#karaoke-elegir').hidden = true;
  $('#karaoke-tv').hidden = false;
  $('#pan-juegos').hidden = true;
  $('#juego-tv').hidden = true;
  $('#karaoke-tv-salir').focus();
  // Cabecera y fondo con la carátula de la canción.
  $('#k-titulo').textContent = f.titulo || '';
  $('#k-artista').textContent = f.artista || '';
  const cara = caratulaDe(f);
  const por = $('#k-portada');
  if (por) { por.src = cara || ''; por.hidden = !cara; }
  const fondo = $('#k-fondo');
  if (fondo) fondo.style.backgroundImage = cara ? `url("${cara}")` : 'none';
  if (!karaokeLineas.length) {
    $('#k-prev').textContent = '';
    $('#k-activa').textContent = f.titulo || '';
    $('#k-activa').className = 'k-linea activa k-sin';
    $('#k-sig').textContent = t('sinLetra');
    return;
  }
  $('#k-activa').className = 'k-linea activa';
  kLineaPintada = -2;
  clearInterval(karaokeTimer);
  /* La letra puede llegar ANTES de que el audio empiece a sonar de verdad:
     si el intervalo arranca con audio.currentTime = 0, pinta la primera
     línea y cuando el audio por fin suena (buffering de 3-8 s en la tele)
     la letra va DESINCRONIZADA. Aquí se espera al arranque real. */
  const esperarAudio = () => new Promise((res) => {
    const t0 = Date.now();
    const mira = () => {
      if (!audio.paused && audio.currentTime > 0.1) return res(true);
      if (Date.now() - t0 > 15000) return res(false);
      setTimeout(mira, 200);
    };
    mira();
  });
  esperarAudio().then(() => {
    karaokeTimer = setInterval(pintarKaraoke, 120);
    pintarKaraoke();
  });
  pintarKaraoke();
}

/* Karaoke palabra a palabra (21/12/2026, como la muestra que aprobó
   Albert): la línea actual grande y centrada, el color avanzando dentro
   de la línea interpolando entre su inicio y el de la siguiente (la
   letra trae tiempos por línea, no por palabra). Cada palabra se reparte
   el tiempo según su longitud. Solo se toca el DOM cuando cambia la
   línea o la palabra: ligero para el FireTV viejo. */
let kLineaPintada = -2, kPalabraPintada = -2;
function pintarKaraoke() {
  const pos = Math.max(0, (audio.currentTime || 0) - keAjuste);
  let i = -1;
  for (let j = 0; j < karaokeLineas.length; j++) {
    if (karaokeLineas[j].t <= pos + 0.2) i = j; else break;
  }
  // Antes de la primera línea se enseña la que va a sonar, no un hueco.
  const actual = i >= 0 ? i : 0;
  const linea = karaokeLineas[actual];
  if (!linea) return;
  if (actual !== kLineaPintada) {
    kLineaPintada = actual;
    kPalabraPintada = -2;
    $('#k-prev').textContent = actual > 0 ? karaokeLineas[actual - 1].texto : '';
    $('#k-sig').textContent =
      actual + 1 < karaokeLineas.length ? karaokeLineas[actual + 1].texto : '';
    const caja = $('#k-activa');
    caja.innerHTML = linea.texto.split(/\s+/).filter(Boolean)
      .map((w) => '<span class="k-palabra">' + esc(w) + '</span>').join(' ');
  }
  /* Progreso dentro de la línea: de su marca a la de la siguiente
     (o +4 s si es la última). Antes de que empiece, 0. */
  const t0 = linea.t;
  const t1 = actual + 1 < karaokeLineas.length ? karaokeLineas[actual + 1].t : t0 + 4;
  const avance = t1 > t0 ? Math.min(1, Math.max(0, (pos - t0) / (t1 - t0))) : 1;
  const palabras = $('#k-activa').children;
  const pesos = [];
  let total = 0;
  for (let j = 0; j < palabras.length; j++) {
    const w = palabras[j].textContent.length + 1;
    pesos.push(w); total += w;
  }
  let acumulado = 0, palabraActual = -1;
  for (let j = 0; j < palabras.length; j++) {
    const ini = acumulado / total, finP = (acumulado + pesos[j]) / total;
    acumulado += pesos[j];
    if (avance >= finP) {
      if (!palabras[j].classList.contains('cantada')) {
        palabras[j].classList.add('cantada');
        palabras[j].classList.remove('cantando');
        palabras[j].style.backgroundSize = '';
      }
    } else if (avance > ini) {
      palabraActual = j;
      const dentro = Math.round(((avance - ini) / (finP - ini)) * 100);
      palabras[j].classList.add('cantando');
      palabras[j].style.backgroundSize = dentro + '% 100%';
    } else if (palabras[j].classList.contains('cantada') ||
               palabras[j].classList.contains('cantando')) {
      palabras[j].classList.remove('cantada', 'cantando');
      palabras[j].style.backgroundSize = '';
    }
  }
  kPalabraPintada = palabraActual;
  const barra = $('#k-barra');
  if (barra) {
    const d = audio.duration || 0;
    barra.style.width = (d > 0 ? Math.min(100, (pos / d) * 100) : 0) + '%';
  }
}
function cerrarKaraoke() {
  clearInterval(karaokeTimer);
  /* Parar la canción: salir del karaoke deja de sonar, como en cualquier
     app de música (fallo cazado en la tele: seguía sonando hasta el final). */
  try { audio.pause(); } catch (e) {}
  $('#sonando').hidden = true;
  $('#karaoke-tv').hidden = true;
  $('#karaoke-elegir').hidden = true;
  $('#pan-juegos').hidden = false;
  $('#pan-juegos').querySelector('button').focus();
}
$('#karaoke-tv-salir').onclick = cerrarKaraoke;
$('#karaoke-elegir-salir').onclick = keCerrar;

/* ===== LOGIN ===== */
function diEstado(texto) { $('#estado').textContent = texto; }
function mostrarLogin() {
  $('#login').hidden = false;
  $('#app').hidden = true;
  $('#login-usuario').focus();
}
$('#login-ver-clave').addEventListener('click', () => {
  const campo = $('#login-clave');
  const mostrar = campo.type === 'password';
  campo.type = mostrar ? 'text' : 'password';
  $('#login-ver-clave').setAttribute('aria-pressed', String(mostrar));
  $('#login-ver-clave').setAttribute('aria-label', mostrar ? t('ocultarClave') : t('verClave'));
  campo.focus();
});
let loginEnCurso = false;
$('#login-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  if (loginEnCurso) return;
  const usuario = $('#login-usuario').value.trim();
  const clave = $('#login-clave').value;
  if (!usuario || !clave) return;
  loginEnCurso = true;
  $('#login-boton').disabled = true;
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
    } else if (d && d.clave === 'err.esperaLogin') {
      $('#login-error').textContent = t('errorEspera').replace('{n}', String(d.espera || 1));
    } else if (d && d.clave === 'acceso.pruebaVencida') {
      $('#login-error').textContent = t('errorPrueba');
    } else {
      $('#login-error').textContent = t('errorClave');
    }
  } catch (err) { $('#login-error').textContent = t('errorRed'); }
  loginEnCurso = false;
  $('#login-boton').disabled = false;
});
/* Entrar amb codi: la tele mostra 6 dígits, el mòbil (ja dins) aprova a
   /tv-codi.html i la tele entra sola. Sense teclejar la contrasenya. */
let codiTvTimer = null;
$('#login-codi-boton').addEventListener('click', async () => {
  clearInterval(codiTvTimer);
  try {
    const r = await fetch('/api/tv-entrar/codi', { method: 'POST',
      headers: { 'Content-Type': 'application/json' }, body: '{}' });
    const d = await r.json();
    if (!d.ok) throw new Error('codi');
    $('#login-codi-num').textContent = d.codi;
    $('#login-codi').hidden = false;
    $('#login-error').textContent = '';
    const fi = Date.now() + (d.segons || 600) * 1000;
    codiTvTimer = setInterval(async () => {
      if (Date.now() > fi) {
        clearInterval(codiTvTimer);
        $('#login-codi').hidden = true;
        $('#login-error').textContent = t('codiCaducat');
        return;
      }
      try {
        const r2 = await fetch('/api/tv-entrar/estat', { method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          credentials: 'same-origin',
          body: JSON.stringify({ id: d.id }) });
        const d2 = await r2.json();
        if (d2.ok && d2.usuario) {
          clearInterval(codiTvTimer);
          token = d2.usuario;
          localStorage.setItem('soundds.tv.cred',
            JSON.stringify({ usuario: d2.usuario }));
          $('#login').hidden = true;
          $('#app').hidden = false;
          arrancar();
        } else if (!d2.ok) {
          clearInterval(codiTvTimer);
          $('#login-codi').hidden = true;
          $('#login-error').textContent = t('codiCaducat');
        }
      } catch (e) { /* xarxa: seguir preguntant */ }
    }, 2500);
  } catch (e) { $('#login-error').textContent = t('errorRed'); }
});

/* ===== arranque ===== */
async function arrancar() {
  /* OJO: al volver a abrir la app con la sesión recordada (localStorage),
     el login NO pasa por el formulario y esta caja seguía oculta: la tele
     se quedaba en negro (cazada el 15/12/2026 probando como una tele). */
  $('#app').hidden = false;
  /* Al salir y volver a entrar se quedaba el inicio ESCONDIDO (heroMostrar
     false de la última búsqueda) y el buscador con el texto puesto: la tele
     arrancaba con solo el menú y el buscador (Albert, 16/12/2026). */
  heroMostrar(true);
  $('#buscador').value = '';
  $('#resultados').innerHTML = '';
  diEstado('');
  pintarTextos();
  cargarListas();
  presentadorMostrar();
  presentadorPrecargar();
  cargarInicio();
  cargarArtistas();
  irA('buscar');
  /* Arriba del todo y con el foco en el botón grande del banner, no en el
     buscador: si se enfoca un elemento de más abajo, el navegador se
     desplaza para mostrarlo y la tele parece que empieza a medias. */
  arribaDelTodo();
  const botonEntrada = $('#hero-jugar') || $('#nav-buscar');
  if (botonEntrada) focoPosar(botonEntrada);
  /* webOS pot treure el focus en aparèixer el punter: reintents suaus
     només si res no té el focus. */
  setTimeout(focoInicialAutomatic, 400);
  setTimeout(focoInicialAutomatic, 1200);
}
if (token) arrancar(); else mostrarLogin();
