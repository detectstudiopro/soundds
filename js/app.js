let _notifUltimaId = null;   // última canción notificada (globo, 1 vez)

/* ================= SALTA LAS INTROS DE LOS VÍDEOS (4.0.4) =================
 * Los vídeos de YouTube arrancan muchas veces con ESCENA antes de la música
 * (Albert: «quitar la intro del vídeo, empezar donde empieza la música»).
 *
 * Cómo se hace SIN tocar nada:
 *   1. mientras suena el PRINCIPIO de la canción, se apunta la energía del
 *      analizador cada 500 ms (la misma señal que ya usa la lava);
 *   2. si los primeros segundos van por debajo del 35 % de la energía que
 *      llega después, es intro: se guarda el SEGUNDO donde sube;
 *   3. la próxima vez que suene, `reanudarEn()` la arranca directamente ahí.
 *
 * Redes de seguridad (cada una con su test):
 *   · solo se acepta un salto de 2 a 25 s (lo que no quepa ahí no es intro);
 *   · OFF por defecto: en Configuración, «Saltar intros» (auto/sí/no);
 *   · solo VÍDEOS de YouTube: lo de casa empieza cuando tiene que empezar;
 *   · si la medida ya está guardada igual o mejor, no se re-mide. */
let _introMuestra = [];        // [{t: segundo, nivel: 0..1}] del principio
let _introCancion = '';        // id de la canción que se está midiendo
let _introHecha = false;       // ¿ya se decidió esta canción?

function introActivada() {
  const u = usuario;
  const pref = (u && u.pref && u.pref.intro) || 'auto';
  if (pref === 'no') return false;
  if (pref === 'si') return true;
  /* auto: solo VÍDEOS de YouTube (fuente youtube); lo de casa se respeta */
  const c = sonandoAhora;
  return !!(c && (c.fuente === 'youtube'
                  || String(c.id || '').startsWith('yt_')
                  || String(c.id_externo || '').startsWith('yt')));
}

function introArrancar(ficha) {
  _introMuestra = [];
  _introHecha = false;
  _introCancion = (ficha && ficha.id) ? String(ficha.id) : '';
  if (!introActivada() || !_introCancion) return;
  /* ¿ya está guardada? Si lo está, SALTAR directamente (no medir): es el
     beneficio de verdad — la canción arranca donde empieza la música. */
  api('/api/cancion-intro?id=' + encodeURIComponent(_introCancion))
    .then(r => {
      if (!r || !r.ok || r.inicio == null) return;
      const inicio = parseFloat(r.inicio);
      if (inicio >= 2 && inicio <= 25 && audio.readyState >= 2) {
        try { reanudarEn(inicio); } catch (e) {}
        aviso(t('intro.saltada', { s: Math.round(inicio) }));
        _introHecha = true;
      }
    })
    .catch(() => {});
}

/* Un punto de medida del principio de la canción. Lo llama el reloj de la
 * lava (que ya corre a 4 Hz); guarda hasta 30 segundos de muestra. */
function introPunto() {
  if (_introHecha || !introActivada() || !_introCancion) return;
  if (audio.paused || audio.currentTime > 30) { introDecidir(); return; }
  _introMuestra.push({ t: audio.currentTime, nivel: window.nivelMusica() });
  if (audio.currentTime >= 25) introDecidir();
}

function introDecidir() {
  if (_introHecha) return;
  _introHecha = true;
  const m = _introMuestra;
  _introMuestra = [];
  /* Criterios para NO tocar nada (la seguridad manda): */
  if (m.length < 8) return;                    // menos de 4 s de muestra
  const niveles = m.map(x => x.nivel);
  const media = niveles.reduce((a, b) => a + b, 0) / niveles.length;
  if (media < 0.08) return;                    // canción casi silenciosa
  const primeros = m.filter(x => x.t <= 10).map(x => x.nivel);
  if (primeros.length < 4) return;
  const mediaPrincipio = primeros.reduce((a, b) => a + b, 0) / primeros.length;
  if (mediaPrincipio > media * 0.35) return;   // empieza con fuerza: no es intro
  /* ¿CUÁNDO sube? El primer punto (después del segundo 4) que supera el
     70 % de la media de la muestra entera. */
  let inicio = -1;
  for (const x of m) {
    if (x.t < 4) continue;
    if (x.nivel >= media * 0.7) { inicio = x.t; break; }
  }
  if (inicio < 2 || inicio > 25) return;       // fuera de rango: no se toca
  try {
    api('/api/cancion-intro', { id: _introCancion, inicio: inicio,
                                confianza: 0.6 });
    aviso(t('intro.guardada', { s: Math.round(inicio) }));
  } catch (e) {}
}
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
import { moverIndice, quitarIndice, siguienteMuestra } from './cola.js?v=__VERSION__';
import { ventanaCarrusel, transformacionCarrusel, accionToqueCarrusel,
         pasoSwipeCarrusel, indiceConVuelta } from './carrusel.js?v=__VERSION__';
import { Lava, ESCENAS } from './lava.js?v=__VERSION__';
import { MedidorTempo } from './medir-tempo.js?v=__VERSION__';
import { LavaGL } from './lava-gl.js?v=__VERSION__';
import { wrappedAbrir } from './wrapped.js?v=__VERSION__';
import { cieloArrancar, cieloParar, cieloAlCambiarTema } from './cielo.js?v=__VERSION__';
import { inicioV3 } from './inicio-v3.js?v=__VERSION__';
import { buscarV3 } from './buscar-v3.js?v=__VERSION__';
import { bibliotecaV3 } from './biblioteca-v3.js?v=__VERSION__';
import { resumenV3 } from './resumen-v3.js?v=__VERSION__';
import { podcastsV3 } from './podcasts-v3.js?v=__VERSION__';

/* La versión que lleva ESTE fichero. El servidor sustituye `__VERSION__` al
   servirlo, así que esta constante dice la versión del app.js que se está
   EJECUTANDO de verdad, no la que la página pidió.

   Hace falta porque el autocontrol de index.html solo mira la versión de la
   página (el `?v=` de sus <link>). Cuando el service worker del navegador
   sirve app.js GUARDADO de otra versión, la página parece correcta y el
   código que corre es el viejo: fue lo que dejó a Albert con el TypeError de
   `letraMarcada` (app.js:9685, que ya no existe en 1.6.5) viendo el aviso
   rojo nuevo. */
const VERSION_APP = '__VERSION__';
/* El karaoke puntuado, el juego, el sincronizador y el ecualizador se cargan
   como scripts NORMALES (sin `type="module"`) y dejan su objeto en `window`.
   No se pueden importar de aquí: un `import` de un fichero que no tiene
   `export` es un SyntaxError que mata el módulo ENTERO — y sin app.js el
   formulario de acceso hacía su envío nativo, la página se recargaba y
   volvía a salir el acceso sin ningún mensaje (incidente del 29/11/2026). */
const KaraokePuntos = window.KaraokePuntos;

const API = '';
const audio = document.getElementById('audio');

/* ================= SESIÓN ================= */
let usuario = null;          // {usuario, rol, pref}
let biblioteca = [];
let favoritos = new Set();
let modoVista = localStorage.getItem('soundds.vista') || 'iconos';

const estado = { cola: [], indice: -1, aleatorio: false, repeticion: 'no' };
/* Repetir (23/12/2026): MediaSession NO tiene acción de repetir ni de
   aleatorio para la web, así que CarPlay y la pantalla de bloqueo no
   pueden enseñar ese botón en una webapp. El máximo real: botón en la
   app (sin repetir → lista → esta canción), guardado en el aparato, y
   `siguienteAutomatico` lo respeta al acabar también bloqueado/CarPlay,
   porque el fin de canción lo lleva la app, no el sistema. */
try {
  const _rep = localStorage.getItem('soundds.repeticion');
  if (_rep === 'toda' || _rep === 'una') estado.repeticion = _rep;
} catch (e) {}
function pintarRepetir() {
  const b = $('esc-repetir'); if (!b) return;
  const uno = $('esc-repetir-uno');
  b.setAttribute('aria-pressed', estado.repeticion !== 'no' ? 'true' : 'false');
  b.title = t('repetir.' + estado.repeticion);
  b.setAttribute('aria-label', t('repetir.' + estado.repeticion));
  b.style.opacity = estado.repeticion === 'no' ? '.55' : '1';
  b.style.color = estado.repeticion === 'no' ? '' : 'var(--acento, #ff2e63)';
  if (uno) uno.hidden = estado.repeticion !== 'una';
}
function cicloRepetir() {
  estado.repeticion = estado.repeticion === 'no' ? 'toda'
    : estado.repeticion === 'toda' ? 'una' : 'no';
  try { localStorage.setItem('soundds.repeticion', estado.repeticion); } catch (e) {}
  pintarRepetir();
  aviso(t('repetir.' + estado.repeticion));
}
/* La canción que está SONANDO, guardada aquí en cuanto empieza. No es lo mismo
   que `estado.cola[estado.indice]`: al darle a una canción desde una búsqueda,
   una lista o el DJ, la cola puede ser otra, y la lava enseñaba la carátula de
   la canción ANTERIOR. Todo lo que necesite saber qué suena (carátula del
   disco, lava, títulos) viene de aquí. */
let sonandoAhora = null;
const $ = (id) => document.getElementById(id);

/* ================= PRECARGA DEL SIGUIENTE =================
 * El silencio entre canción y canción no estaba en el reproductor: estaba en
 * los segundos que tarda el servidor en resolver la dirección de la siguiente.
 * Mientras suena una canción se resuelve LA QUE VIENE, y cuando toca ya está
 * lista: «siguiente» es instantáneo. Es media mezcla continua (el crossfade
 * llegará), y hoy ya quita el hueco que se notaba. */
let precarga = null;            // {id, url, tipo, mime, parcial, nota}
let precargaT = 0;
/* Varias direcciones preparadas a la vez, guardadas por id: la PRIMERA de lo
   que se acaba de abrir (lista, búsqueda, década, biblioteca) y las
   candidatas de un aleatorio. Misma forma que `precarga`. */
let precargas = new Map();
let precargando = new Set();     // ids que ya se están resolviendo (sin repetir)
/* El AUDIO de la siguiente, bajado entero mientras suena la actual
   (23/12/2026, Albert: al salir de casa hay una zona sin cobertura justo
   cuando cambia la canción; la dirección estaba resuelta pero los bytes
   no, y la siguiente se veía con el tiempo corriendo y sin sonar).
   La siguiente segura y, en aleatorio, las TRES candidatas (Albert,
   24/12/2026: sin cobertura se paraba; una a una, máximo tres enteras),
   con tope de tamaño y respetando el
   ahorro de datos del navegador. La canción se iba a bajar igual al
   sonar; el único gasto extra es si se salta antes de que llegue. */
let precargaAudio = null;        // {id, url(blob:), bytes} (la última)
let precargasAudio = new Map();  // id -> {id, url(blob:), bytes}, máximo 3
let _precargandoAudioIds = new Set();
const PRECARGA_AUDIO_MAX = 30 * 1024 * 1024;

/* La dirección que oye el navegador: SIEMPRE por el paso de audio del
   servidor (/api/audio-remoto), nunca la de la fuente, que caduca en minutos
   y además lleva claves. Se envuelve AQUÍ y en ningún otro sitio.

   OJO, que este fallo costó una noche entera (03/12/2026): la precarga
   envolvía la dirección y luego `sonarFicha` la envolvía OTRA vez, así que
   al acabar cada canción el navegador pedía
   «/api/audio-remoto?url=/api/audio-remoto?url=…» y el servidor respondía
   403 («dirección no permitida»): la siguiente canción no sonaba NUNCA a la
   primera, y con la pantalla bloqueada (temporizadores suspendidos) ni
   siquiera al reintento. La precarga guarda ahora la dirección LIMPIA del
   resolvedor y esto la envuelve UNA sola vez. */
function urlDeAudio(r) {
  if (!r) return '';
  if (r.tipo !== 'remoto') return r.url || '';
  return '/api/audio-remoto?url=' + encodeURIComponent(r.url) +
    (r.mime ? '&mime=' + encodeURIComponent(r.mime) : '');
}

async function precargarAudioDe(p) {
  if (!p || !p.id || !p.url || p.tipo !== 'remoto') return;
  if (precargasAudio.has(p.id)) return;
  if (_precargandoAudioIds.has(p.id)) return;
  if (typeof navigator !== 'undefined') {
    if (navigator.onLine === false) return;
    const con = navigator.connection;
    if (con && con.saveData) return;   /* ahorro de datos: no se precarga */
  }
  _precargandoAudioIds.add(p.id);
  try {
    const r = await fetch(urlDeAudio(p));
    if (!r.ok) return;
    const total = Number(r.headers.get('content-length')) || 0;
    if (total > PRECARGA_AUDIO_MAX) {
      try { r.body && r.body.cancel(); } catch (e) {}
      return;
    }
    const blob = await r.blob();
    if (!blob || !blob.size || blob.size > PRECARGA_AUDIO_MAX) return;
    if (total && blob.size < total * 0.98) return;
    /* MP4 fragmentado en blob: Safari lo rechaza; mejor resolver por
       rangos al tocarla que precargarla muda (29/12/2026). */
    if (typeof offline !== 'undefined' && offline.esAudioFragmentado
        && await offline.esAudioFragmentado(blob)) return;
    precargaAudio = { id: p.id, url: URL.createObjectURL(blob),
                      bytes: blob.size, blob: blob };
    precargasAudio.set(p.id, precargaAudio);
    while (precargasAudio.size > 3) {
      const vieja = precargasAudio.keys().next().value;
      const fuera = precargasAudio.get(vieja);
      precargasAudio.delete(vieja);
      if (fuera && fuera.url) {
        try { URL.revokeObjectURL(fuera.url); } catch (e) {}
      }
    }
  } catch (e) { /* sin precarga: sonará por red, como antes */ }
  finally { _precargandoAudioIds.delete(p.id); }
}

/* ¿Es un fallo de RED (sin cobertura) y no de la fuente? Sin red no se
   salta ni se finge: se espera y se reintenta solo al volver. */
function esFalloDeRed(e) {
  if (typeof navigator !== 'undefined' && navigator.onLine === false) return true;
  return !!e && (e.name === 'TypeError' || /fetch|network|load failed/i.test(String(e.message || e)));
}
/* Espera entre reintentos sin cobertura: 5, 10, 20 y luego 30 s. */
function esperaRedSegundos(intentos) {
  return Math.min(30, 5 * Math.pow(2, Math.max(0, intentos || 0)));
}


/* La ficha tal como la espera /api/resolver (nada más). */
function fichaParaResolver(f) {
  return { id: f.id, fuente: f.fuente, archivo: f.archivo,
           referencia: f.referencia, previa: f.previa,
           id_externo: f.id_externo, titulo: f.titulo,
           artista: f.artista, duracion: f.duracion,
           version_album: !!f.version_album,
           preferir_album: typeof preferirAlbum !== 'undefined' && !!preferirAlbum };
}

/* QUIÉN se prepara: la que viene; y con el modo aleatorio puesto, TRES
   candidatas al azar. Antes solo se preparaba la de al lado, y en aleatorio
   sonaba OTRA: todas esperaban los ~6,5 s de YouTube (18/12/2026). */
function candidatosPrecarga() {
  const hay = typeof estado !== 'undefined' && estado && estado.cola
    && estado.cola.length && estado.indice >= 0;
  if (!hay) {
    const sig = typeof siguienteFicha === 'function' ? siguienteFicha() : null;
    return sig ? [sig] : [];
  }
  if (!estado.aleatorio) {
    const sig = siguienteFicha();
    return sig ? [sig] : [];
  }
  const otros = [];
  for (let n = 0; n < estado.cola.length; n++) {
    const c = estado.cola[n];
    if (n !== estado.indice && c && c.id) otros.push(c);
  }
  /* Las ya bajadas enteras o resueltas primero: al volver la cobertura el
     reintento completa ESAS, no elige tres nuevas y gasta datos otra vez. */
  const yaAudio = otros.filter(c => precargasAudio.has(c.id));
  const yaResueltas = otros.filter(c => !precargasAudio.has(c.id)
    && precargas.has(c.id));
  const nuevas = otros.filter(c => !precargas.has(c.id));
  for (let n = nuevas.length - 1; n > 0; n--) {
    const k = Math.floor(Math.random() * (n + 1));
    const t = nuevas[n]; nuevas[n] = nuevas[k]; nuevas[k] = t;
  }
  return yaAudio.concat(yaResueltas, nuevas).slice(0, 3);
}

/* Resuelve estas fichas EN PARALELO y las guarda por id. Lo que ya está en
   vuelo o resuelto no se vuelve a pedir (así pintar otra vez una lista no
   dispara otra ronda de peticiones). */
async function resolverCandidatas(cands) {
  const porHacer = (cands || []).filter(c => c && c.id
    && !precargando.has(c.id) && !(precargas.get(c.id) || {}).url);
  await Promise.all(porHacer.map(async sig => {
    precargando.add(sig.id);
    try {
      const r = await api('/api/resolver', { ficha: fichaParaResolver(sig) });
      if (!r || !r.ok) return;
      /* La dirección se guarda LIMPIA (la de la fuente): `urlDeAudio` la
         envolverá cuando toque sonar, una sola vez. */
      const p = { id: sig.id, url: r.url, mime: r.mime, parcial: r.parcial,
                  nota: r.nota, tipo: r.tipo, capitulos: r.capitulos || [] };
      precargas.set(sig.id, p);
      precarga = p;                 // la última resuelta (se lee igual)
      while (precargas.size > 60) {
        precargas.delete(precargas.keys().next().value);
      }
    } catch (e) { /* sin dirección: que lo reintente quien la vaya a sonar */ }
    finally { precargando.delete(sig.id); }
  }));
}

/* `inmediato` = sin esperar los 2,5 s: se usa al arrancar una canción, para
   que la que viene se resuelva JUNTO con la actual y no 16 s después. */
function precargarSiguiente(inmediato) {
  clearTimeout(precargaT);
  precargaT = setTimeout(async () => {
    const cands = candidatosPrecarga();
    await resolverCandidatas(cands);
    /* Y el audio ENTERO de cada candidata (la siguiente segura o las tres
       del aleatorio), UNA A UNA para no competir con la que suena: si al
       cambiar no hay cobertura, suena desde el aparato (24/12/2026). Si la
       bajada falla por cobertura, al volver la red `online` vuelve aquí y
       se completa, porque la candidata sigue en la lista. */
    for (const c of cands) {
      const p = precargas.get(c.id);
      if (p) await precargarAudioDe(p);
    }
  }, inmediato ? 0 : 2500);
}

/* Las PRIMERAS de lo que se acaba de pintar (lista, búsqueda, década,
   biblioteca): así el primer play no espera los ~6,5 s de YouTube. */
function precargarPrimeras(canciones, n) {
  const cs = (canciones || []).slice(0, n || 3)
    .filter(c => c && c.id && (c.fuente || c.referencia) && !c.archivo);
  if (!cs.length) return;
  /* UNA a una, no las tres a la vez: en paralelo llenaban la cola de la
     Pi (máximo 3) y la canción que el usuario tocaba esperaba detrás de
     las precargas (15 s la primera, Albert 24/12/2026). Si el usuario
     pone algo a sonar, las precargas que quedan se paran. */
  (async () => {
    for (const c of cs) {
      if (typeof _resolviendo !== 'undefined' && _resolviendo) return;
      await resolverCandidatas([c]);
    }
  })();
}

/* La que viene, si ya está ENTERA en el aparato (precargada o copia sin
   conexión): {ficha, indice} o null. En aleatorio vale cualquiera de las
   candidatas bajadas. Sirve para no parar sin cobertura (24/12/2026). */
function siguienteEnteraEnAparato() {
  if (typeof estado === 'undefined' || !estado.cola || estado.indice < 0) {
    return null;
  }
  const entera = (c) => !!(c && c.id && (precargasAudio.has(c.id)
    || (typeof offline !== 'undefined' && offline.claveDescarga
        && offline.claveDescarga(c))));
  if (estado.aleatorio) {
    for (let n = 0; n < estado.cola.length; n++) {
      if (n !== estado.indice && entera(estado.cola[n])) {
        return { ficha: estado.cola[n], indice: n };
      }
    }
    return null;
  }
  const sig = siguienteFicha();
  if (!entera(sig)) return null;
  const indice = estado.cola.findIndex(c => c && c.id === sig.id);
  return indice >= 0 ? { ficha: sig, indice } : null;
}

/* La ficha que sonará después, con la cola que haya (biblioteca, lista,
   resultados, muestras…). Es la misma que mira «siguiente». */
/* ¿Cuántas posiciones hay que saltar para que suene la que el modo mix ha
   elegido por tempo? 1 = la siguiente normal (que es lo que pasa cuando el
   modo mix está apagado o no hay tempo medido).

   Reglas, para que nunca dé un salto raro:
     · solo se miran las CINCO que vienen después;
     · solo se considera una canción con tempo MEDIDO (no se inventa);
     · y solo si está a 10 BPM o menos del que suena. */
/* El tempo medido de una canción: en la propia ficha si viene (la
   biblioteca lo trae) o buscándola en la biblioteca de memoria. Las fichas
   que llegaban de una lista no lo traían, y así el modo mix se quedaba ciego
   justo donde más se usa. Si no se sabe, se devuelve 0 y no se inventa nada. */
/* El sello «Hi-Res», con lo que lo sostiene al lado.

   Solo sale cuando hay DATOS de verdad: más de 16 bits o más de 44 100 Hz, y
   el servidor los ha leído de la cabecera del fichero. Las canciones de
   internet no traen bits (nunca se inventa un número para poner una etiqueta),
   así que no llevan sello Y ESTÁ BIEN: un mp3 de 320 kbps suena muy bien pero
   no es Hi-Res.

   Devuelve null cuando no toca, para que quien no lo tenga no vea nada. */
function calidadSello(c) {
  if (!c) return null;
  const bits = Number(c.bits) || 0, hertz = Number(c.hertz) || 0;
  if (bits > 16 || hertz > 44100) {
    const partes = [];
    if (bits) partes.push(bits + ' ' + t('calidad.bits'));
    if (hertz) partes.push((hertz % 1000 ? (hertz / 1000).toFixed(1) : hertz / 1000) + ' kHz');
    return { nota: partes.join(' · ') };
  }
  return null;
}

/* Pintarlo (o quitarlo) en la cabecera de la escucha. */
function calidadPintar(c) {
  const mar = $('esc-hires');
  if (!mar) return;
  const sello = calidadSello(c);
  if (sello) {
    mar.textContent = t('calidad.hires');
    mar.title = t('calidad.sello').replace('{n}', sello.nota);
    mar.hidden = false;
  } else {
    mar.hidden = true;
  }
}

function bpmDe(c) {
  if (!c) return 0;
  const b = Number(c.bpm);
  if (b > 0) return b;
  if (!biblioteca.length || !c.id) return 0;
  const otra = biblioteca.find(x => x && x.id === c.id);
  const b2 = otra ? Number(otra.bpm) : 0;
  return b2 > 0 ? b2 : 0;
}

function mixSalto() {
  if (!modoMix || estado.aleatorio || enMuestras()) return 1;
  if (!estado.cola || estado.indice < 0) return 1;
  const actual = cancionSonando();
  const bpmActual = bpmDe(actual);
  if (!bpmActual) return 1;
  let mejorK = 1, mejorDif = Infinity;
  for (let k = 1; k <= 5 && estado.indice + k < estado.cola.length; k++) {
    const b = bpmDe(estado.cola[estado.indice + k]);
    if (!b) continue;
    const dif = Math.abs(b - bpmActual);
    if (dif <= 10 && dif < mejorDif) { mejorDif = dif; mejorK = k; }
  }
  return mejorK;
}

function siguienteFicha() {
  if (enMuestras()) {
    const s = siguienteMuestra(estado.cola, estado.indice);
    return s || null;
  }
  if (estado.indice < 0 || estado.indice + 1 >= estado.cola.length) return null;
  const k = mixSalto();
  if (k > 1 && estado.indice + k < estado.cola.length &&
      !(typeof esconderExplicitas !== 'undefined' && esconderExplicitas && esExplicita(estado.cola[estado.indice + k]))) {
    return estado.cola[estado.indice + k];
  }
  for (let i = estado.indice + 1; i < estado.cola.length; i++) {
    if (typeof esconderExplicitas !== 'undefined' && esconderExplicitas && esExplicita(estado.cola[i])) continue;
    return estado.cola[i];
  }
  return null;
}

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

/* ================= PANTALLA ENCENDIDA =================
 * En el iPhone, si la pantalla se bloquea a mitad de una importación, el
 * navegador CONGELA la pestaña: la lista deja de cargar y solo se reanuda
 * cuando se vuelve a abrir la app. La API de bloqueo de pantalla (Wake Lock)
 * le pide al sistema que no se apague mientras dura la tarea; Safari la
 * tiene desde 16.4. También hay que volver a pedirla cuando la pestaña se
 * vuelve a ver, porque el sistema la suelta al esconderla. */
let _wlock = null;        // el «sentinel» puesto, si lo está
let _wlockEsperas = 0;    // cuántas tareas lo están usando a la vez

function _wlockPedir() {
  if (document.visibilityState !== 'visible') return;
  navigator.wakeLock.request('screen').then(s => {
    _wlock = s;
    s.addEventListener('release', () => { _wlock = null; });
  }).catch(() => { _wlockEsperas--; });
}

function pantallaDespierta() {
  if (!('wakeLock' in navigator)) return;
  _wlockEsperas++;
  if (_wlock) return;               // ya estaba puesta
  _wlockPedir();
}

function pantallaDormir() {
  if (_wlockEsperas > 0) _wlockEsperas--;
  if (_wlockEsperas > 0) return;    // otra tarea la sigue usando
  if (_wlock) {
    _wlock.release().catch(() => {});
    _wlock = null;
  }
}

/* Al volver a ver la pestaña se pide otra vez: el sistema la había soltado. */
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible'
      && _wlockEsperas > 0 && !_wlock) {
    _wlockPedir();
  }
});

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

/* Como `aviso`, pero SIN tiempo de caducidad: se queda hasta que alguien
   lo oculta con `avisoLargoCerrar()` o lo sustituye otro aviso. Para el
   «Espera: la primera canción puede tardar…», que debe verse MIENTRAS se
   resuelve (a veces 30 s, mucho más que los 3,2 s del aviso normal). */
function avisoLargo(texto) {
  const a = $('aviso');
  a.textContent = texto;
  a.hidden = false;
  a.style.borderColor = 'var(--borde)';
  clearTimeout(_avisoT);
}

function avisoLargoCerrar() {
  clearTimeout(_avisoT);
  $('aviso').hidden = true;
}

/* `sinAcceso` es para las rutas donde un 401 NO significa «sesión caducada»
 * sino «esa credencial no vale»: /api/entrar. Sin esta opción, escribir mal la
 * contraseña sacaba al acceso sin explicar nada y el formulario no podía leer
 * el cuerpo con el motivo real. */
/* Token de sesión externo (Google/Microsoft): guardado en localStorage
   cuando la cookie del redirect no la acepta el navegador. Cada llamada lo
   manda como header y el servidor lo acepta como alternativa a la cookie. */
let _tokenExterno = null;
try { _tokenExterno = localStorage.getItem('soundds.token'); } catch (x) {}
function api_token_activar(token) {
  _tokenExterno = token;
  try { localStorage.setItem('soundds.token', token); } catch (x) {}
}

async function api(ruta, datos, { sinAcceso = false } = {}) {
  const opciones = { method: datos === undefined ? 'GET' : 'POST',
                     headers: { 'Content-Type': 'application/json' } };
  if (_tokenExterno) opciones.headers['X-Sesion'] = _tokenExterno;
  if (datos !== undefined) opciones.body = JSON.stringify(datos);
  const r = await fetch(API + ruta, opciones);
  if (!r.ok && r.status !== 401 && typeof reportarFallo === 'function') {
    reportarFallo('api', ruta + ' -> ' + r.status, null);
  }
  if (r.status === 401 && !sinAcceso) {
    mostrarAcceso(t('err.sesion'));
    throw new Error(t('err.sesion'));
  }
  return r.json();
}

/* ================= ACCESO ================= */
/* `motivo` se enseña al usuario cuando la vuelta al acceso es por algo que le
 * importa (sesión caducada). Sin motivo (por ejemplo al cerrar sesión a
 * propósito) no se avisa de nada: no hay nada que explicar. */
function mostrarAcceso(motivo) {
  usuario = null;
  /* SE BORRA LA MEMORIA DE LA CUENTA ANTERIOR. Todo esto vive en variables
     del módulo, así que si no se vacían aquí se quedan con los datos de
     quien estaba dentro. La pantalla de inicio las REAPROVECHA si no están
     vacías (`if (!xMemoria) await cargarMemoria()`), así que al entrar la
     cuenta siguiente se quedaba con la memoria musical, los gustos, la
     biblioteca y el historial de la anterior: es lo que vio Albert el
     02/12/2026 («usuario nuevo y le sale mi memoria musical»). */
  xMemoria = null;
  gustos = null;
  xJoyas = null;
  xSemana = null;
  xRadar = null;
  biblioteca = [];
  favoritos = new Set();
  historial = [];
  $('app').hidden = true;
  $('acceso').hidden = false;
  $('registro').hidden = true;
  $('recordar').hidden = true;
  if (motivo) aviso(motivo, true);
}

async function comprobarSesion() {
  try {
    const e = await api('/api/estado');
    if (e.conectado) {
      /* El código que corre no es el que toca: el navegador (suele ser el
         service worker) está sirviendo un app.js GUARDADO de otra versión.
         Entonces la interfaz sale a medias y ningún arreglo nuevo llega.
         Se recarga UNA vez, como máximo dos por sesión, para no entrar en
         bucle: si sigue pasando, se avisa de qué ocurre.

         `VERSION_APP` es la constante que lleva ESTE fichero con la versión
         que el servidor le puso al servirlo; `e.version` la del servidor
         ahora mismo. Si el fichero se sirvió desde una caché vieja, la
         constante dice la versión vieja y salta. */
      if (e.version && VERSION_APP && VERSION_APP !== e.version) {
        let recargas = 0;
        try { recargas = Number(sessionStorage.getItem('soundds.recarga') || 0); } catch (x) {}
        try {
          if (recargas < 2) sessionStorage.setItem('soundds.recarga', String(recargas + 1));
        } catch (x) {}
        if (recargas < 2) { location.reload(); return; }
        /* Si después de recargar sigue sin cuadrar, NO se deja a la persona
           con la app bloqueada en la pantalla de acceso: se entra igual y se
           avisa. Antes, con dos recargas y sigue el disparo, la página se
           quedaba en el login para siempre aunque la sesión fuera válida
           (Albert, 08/12/2026: pasó al desplegar 2.2.0). */
        if ($('aviso')) {
          $('aviso').textContent = t('comun.versionDispar');
          $('aviso').hidden = false;
          setTimeout(() => { $('aviso').hidden = true; }, 9000);
        }
      }
      usuario = e;
      /* El fallo de entrar() NO se traga: si se traga, la app queda a medias
         (biblioteca vacía, reproductor mudo) y nadie sabe por qué. Los fallos
         de RED de /api/estado sí se dejan pasar al catch de abajo. */
      try {
        entrar();
      } catch (errEntrar) {
        console.error('[SoundDS] entrar() falló:', errEntrar);
        aviso('Error al abrir la app: ' + (errEntrar && errEntrar.message || errEntrar), true);
      }
    }
  } catch (err) {
    /* Solo se avisa cuando de verdad no hay conexión: si no, al abrir la
       página salía un segundo un «No se ha podido conectar con el servidor»
       que asustaba y no significaba nada (suele ser /api/estado sin sesión). */
    if (navigator.onLine === false) aviso(t('err.red'), true);
  }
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
  /* El tema, antes de pintar: si no, la app parpadea en el tema de siempre
     antes de ponerse el suyo. */
  temaAlEntrar();
  /* La preferencia guardada solo puede ser «iconos» o «lista»: «Descargas»
   * es una vista temporal, y si se colara como preferencia la biblioteca se
   * abriría siempre en el apartado de descargas. */
  const vistaGuardada = usuario.pref && usuario.pref.vista;
  if (['lista','iconos','carrusel'].includes(vistaGuardada)) modoVista = vistaGuardada;
  viendoDescargas = false;
  /* Administración: se ve desde TRES sitios y los tres se esconden igual. Con
   uno solo que fallara, bastaría para colar la puerta. */
  const esAdmin = usuario.rol === 'admin';
  $('btn-admin').hidden = !esAdmin;
  $('mas-admin').hidden = !esAdmin;
  /* La Ayuda tampoco puede describir la administración a quien no la tiene:
     sería explicar una puerta que no se le abre. Los dos bloques van con
     `hidden` en el HTML. */
  if ($('ayuda-admin-tit')) $('ayuda-admin-tit').hidden = !esAdmin;
  if ($('ayuda-admin-txt')) $('ayuda-admin-txt').hidden = !esAdmin;
  if ($('perfil-radio')) {
    $('perfil-radio').value =
      (usuario.pref && usuario.pref.radio_continua) ? '1' : '0';
  }
  radioContinua = !!(usuario.pref && usuario.pref.radio_continua);
  if ($('perfil-experiencia')) {
    $('perfil-experiencia').value =
      (usuario.pref && usuario.pref.experience_registro === false) ? '0' : '1';
  }
  if ($('perfil-captura')) {
    $('perfil-captura').value =
      (usuario.pref && usuario.pref.captura_musica === false) ? '0' : '1';
  }
  /* Volumen equilibrado: encendido salvo que la cuenta lo haya apagado. */
  _eqActivado = !(usuario.pref && usuario.pref.equilibrio_volumen === false);
  if ($('perfil-equilibrio')) {
    $('perfil-equilibrio').value = _eqActivado ? '1' : '0';
  }
  if (!_eqActivado) eqSubirA(1, 0);
  /* Modo mix (elegir la siguiente por tempo): encendido salvo que se haya
     apagado. */
  modoMix = !(usuario.pref && usuario.pref.modo_mix === false);
  if ($('perfil-mix')) {
    $('perfil-mix').value = modoMix ? '1' : '0';
  }
  if (typeof crossfadeAplicar === 'function') {
    crossfadeAplicar(usuario.pref && usuario.pref.crossfade_segundos);
  }
  if (typeof aeriAplicarPrefs === 'function') aeriAplicarPrefs(usuario.pref || {});
  /* Los dos desplegables de abajo se restauran AQUÍ, al entrar, y no solo al
     abrir el panel: si no, el desplegable se queda con su valor del HTML
     aunque la persona haya cambiado el ajuste. Incidencia del 29/11/2026. */
  if ($('perfil-bloqueo')) {
    $('perfil-bloqueo').value =
      (usuario.pref && usuario.pref.bloqueo) || 'canciones';
  }
  if ($('perfil-notif')) {
    $('perfil-notif').value =
      (usuario.pref && usuario.pref.notif === '1') ? '1' : '0';
  }
  if ($('perfil-intro')) {
    $('perfil-intro').value =
      (usuario.pref && usuario.pref.intro) || 'auto';
  }
  proEstado();                       // por si toca pedir la cuenta Pro
  /* El panel familiar lo enciende o apaga quien administra, cuenta por
     cuenta: si está apagado, el botón ni aparece. */
  if ($('fam-ver')) {
    $('fam-ver').hidden = usuario.panel_familiar === false;
  }

  $('perfil-nombre').textContent = usuario.usuario;
  $('perfil-rol').textContent = usuario.rol === 'admin' ? t('perfil.rolAdmin') : t('perfil.rolFamiliar');
  /* El número de versión viene del servidor (version.txt): así no pueden
   * discrepar lo que ve el usuario y lo que responde la API. */
  const v = usuario.version || '';
  if ($('sistema-version')) $('sistema-version').textContent = v ? 'SoundDS ' + v : '—';
  casaEstado();                       // el resolvedor de casa, si está puesto
  if ($('ayuda-version')) $('ayuda-version').textContent = v ? 'SoundDS ' + v : 'SoundDS';
  if ($('cab-version')) $('cab-version').textContent = v ? 'v' + v : 'v—';
  pintarTodo();
  enlaceCompartidoAlEntrar();
  comprobarNovedades();
  experienceEstado();
  recordarVelocidad();          // el ritmo guardado, ya con la interfaz lista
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

/* ---- puentes del «Tu año musical» (05/12/2026) ----
   El visor vive en su propio módulo; estos puentes le dejan usar lo que solo
   la app tiene: el reproductor y el analizador de audio. */

/* Reproducir una canción por su id (el botón «escucharla otra vez»). */
/* La función de avisar, con nombre que NO choque con el <div id="aviso">:
   el visor del «año musical» la usa para sus avisos (05/12/2026). */
window.avisoSoundDS = aviso;

window.wrappedEscucharCancion = (id) => {
  const i = biblioteca.findIndex((c) => c.id === id);
  if (i < 0) { aviso(t('err.red'), true); return; }
  reproducir(i);
};

/* La portada v3 y la pantalla de Buscar v3 hablan con la app por estos
   puentes. Sin ellos los botones nuevos no hacían NADA al tocarlos (los
   nombres se quedaban en `window.desdeInicio` / `window.buscarArtista`, que
   no existían) — Albert, 06/12/2026. */
window.desdeInicio = window.wrappedEscucharCancion;   // tocar una canción
window.buscarArtista = (texto) => {                   // buscar un artista
  irA('buscar');
  const c = $('campo-buscar');
  if (!c) return;
  c.value = texto || '';
  c.dispatchEvent(new Event('input', { bubbles: true }));
  setTimeout(() => c.focus(), 200);
};
window.irA = irA;                                    // cambiar de pestaña
/* BUSCAR DESDE EL INICIO (23/12/2026, Albert): el cuadro «¿Qué te apetece
   escuchar?» es un campo de verdad, se escribe y se ven los resultados
   allí mismo, SIN saltar a la pestaña Buscar (antes era un div que
   navegaba y en el móvil el foco quedaba abajo, tras scroll). Misma API
   y misma reproducción que la pestaña de siempre. */
window.buscarDesdeInicio = async (texto) => {
  const txt = (texto || '').trim();
  if (txt.length < 2) return [];
  const r = await api('/api/buscar', { texto: txt });
  const resultados = (r && r.resultados) || [];
  resultadosBusqueda = filtrarExplicitas(resultados);
  paginaBusqueda = 1;
  ultimaBusqueda = txt;
  try { precargarPrimeras(resultadosBusqueda, 3); } catch (e) {}
  return resultados;
};
window.oirDesdeInicio = (ficha, lista) => oirResultado(ficha, null, lista);
/* El «+» de cada resultado de búsqueda (inicio y Cercar, 25/12/2026):
   abre el menú «Añadir a una lista» sin poner la canción a sonar. */
window.anadirAListaDesdeInicio = (ficha) => anadirCancionALista(ficha);
/* Más puentes para la Biblioteca v3 (pestañas Canciones / Listas / Artistas):
   la pestaña de listas y la de artistas reutilizan el pintado de siempre. */
window.pintarBiblioteca = pintarBiblioteca;   // volver a la lista de canciones
window.pintarListas = pintarListas;           // la pantalla de listas
window.abrirLista = abrirLista;               // abrir una lista concreta
window.sonarFicha = sonarFicha;                   // poner una ficha (pódcasts)
/* Posición de los episodios de pódcast: se guarda sola mientras suena,
   para que «segueixes per…» funcione la próxima vez (cada 15 s). */
window.podActual = null;
/* ---------- pódcasts: saltar 30 s, bajar el episodio y oírlo sin red ---------- */
window.podSaltar = (segundos) => {
  const a = document.querySelector('audio');
  if (!a) return;
  const destino = Math.max(0, (a.currentTime || 0) + segundos);
  try { player.seekTo(destino); } catch (e) {}
  try { a.currentTime = destino; } catch (e) {}
};

window.podUrlOffline = (clave) => offline.urlOffline(clave);

window.descargarEpisodio = (ficha, boton) => descargarOffline(ficha, boton);

/* Oír un episodio YA DESCARGADO (sin red): la ficha se toca igual que una
   canción, pero el audio es el blob del dispositivo. */
window.podSonarLocal = (ficha, urlLocal, desde) => {
  sonandoAhora = ficha;
  callejonAnotar(ficha);
  player.selectTrack({
    id: ficha.id, titulo: ficha.titulo, artista: ficha.artista,
    album: ficha.album, audioUrl: urlLocal, portada: portada(ficha)
  });
  pintarPlayer(ficha);
  if (!$('escucha').hidden) actualizarEscucha(ficha);
  publicarMediaSession(ficha);
  musicaEvento('inicio', ficha.id, desde || 0, 'podcast');
  programarGuardado();
  if ((desde || 0) > 1) {
    let intentos = 0;
    const saltar = () => {
      if (audio.readyState >= 2 && audio.duration > 0) {
        try { player.seekTo(desde); } catch (e) {}
        return true;
      }
      return false;
    };
    if (!saltar()) {
      const rel = setInterval(() => {
        intentos += 1;
        if (saltar() || intentos > 25) clearInterval(rel);
      }, 200);
    }
  }
  if (window.vigiaPodcastIniciar) window.vigiaPodcastIniciar(ficha);
};

window.vigiaPodcastIniciar = (ficha) => {
  window.podActual = ficha;
  if (window._vigiaPodT) return;
  window._vigiaPodT = setInterval(() => {
    if (!window.podActual || !window.podActual.podcast || audio.paused) return;
    fetch('/api/podcasts/estado', {
      method: 'POST', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ podcast: window.podActual.podcast,
                             guid: window.podActual.guid,
                             posicion: Math.round(audio.currentTime) })
    }).catch(() => {});
  }, 15000);
};

/* Cola de pódcasts: la lista visible manda; al acabar un episodio suena el
   siguiente de la misma lista (y el descargado suena desde el aparato). */
window.ponerColaPodcasts = (fichas, indice) => {
  estado.cola = fichas;
  estado.indice = indice;
};

window.sonarFichaPublica = (ficha, opciones) => {  // desde fuera, con reanudar
  const desde = (opciones && opciones.desde) || 0;
  return sonarFicha(ficha).then(() => {
    /* `sonarFicha` no sabía reanudar (las fichas remotas empezaban siempre en
       0: era un fallo viejo). Para los episodios de pódcast hace falta, así
       que aquí se busca el sitio en cuanto el audio está listo. */
    if (desde <= 1) return;
    let intentos = 0;
    const saltar = () => {
      if (audio.readyState >= 2 && audio.duration > 0) {
        try { player.seekTo(desde); } catch (e) {}
        return true;
      }
      return false;
    };
    if (saltar()) return;
    const t = setInterval(() => {
      intentos += 1;
      if (saltar() || intentos > 25) clearInterval(t);   // hasta 5 segundos
    }, 200);
  });
};
window.wrappedAbrir = wrappedAbrir;           // abrir el «año musical»

/* Nivel de audio 0..1: con esto el fondo del visor LATE con la música que
   está sonando. Sin analizador o sin sonido, devuelve 0 y el fondo se mueve
   solo, como siempre. */
window.nivelMusica = () => {
  if (!analizador) return 0;
  try {
    analizador.getByteFrequencyData(freq);
    let s = 0;
    for (let i = 0; i < freq.length; i++) s += freq[i];
    return Math.min(1, (s / Math.max(1, freq.length)) / 130);
  } catch (e) { return 0; }
};

async function experienceEstado() {
  try {
    const r = await api('/api/experience/estado');
    experienciaRegistro = r.registro !== false;
    actividadActiva = r.actividad || null;
    actividadDesde = r.desde || null;
  } catch (e) { /* sin red: se ve la rejilla igual */ }
  /* «Tu año musical»: la memoria de la casa contada como una historia. */
  const bw = $('exp-wrapped');
  if (bw && !bw.onclick) {
    bw.onclick = async () => {
      bw.disabled = true;
      try {
        const r = await api('/api/musica/resumen-anual', {});
        const d = (r && r.ok) ? r : null;
        wrappedAbrir(d || {});
      } catch (e) {
        aviso(t('err.red'), true);
      } finally {
        bw.disabled = false;
      }
    };
  }
  // La captura general se lee de las preferencias del usuario. Esta función
  // corre también al abrir la página, cuando todavía no se sabe si hay
  // sesión: sin usuario no hay preferencias que leer (y el error de antes
  // rompía el arranque de la interfaz).
  capturaMusica = !(usuario && usuario.pref &&
                    usuario.pref.captura_musica === false);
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
  // Las gráficas 5.3–5.6 se pintan con datos del servidor (ver
  // graficasCargar y pintarCalendario/pintarHabitos/...).
  graficasCargar();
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
    _radarLimpiar(t('est.error'));
    return;
  }
  if (!r.ok) {
    [caja, cajaAnio, topMes, topAnio, artMes, compMes, actMes, evoAnio, adn].forEach(c => {
      if (c) c.innerHTML = `<p class="ayuda">${r.error || t('est.error')}</p>`;
    });
    _radarLimpiar(r.error || t('est.error'));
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
  pintarRadar(mem.radar);
  // Gráficas: el servidor manda los números; aquí solo se pintan. Se piden
  // aparte para que un fallo de este bloque no deje sin resumen a nadie.
  graficasCargar();
  resumenConectarBotones();
}

/* ============ GRÁFICAS DEL RESUMEN MUSICAL (tarea 5) ============
 * Cinco bloques, todos con datos de /api/musica/graficas. Regla única:
 * SI EL SERVIDOR NO MANDA UN NÚMERO, NO SE PINTA NADA (se dice el hueco).
 * Ninguno de estos cálculos se hace en el navegador. */
let graficasVista = 'semana';     // 'semana' (8 semanas) o 'anio'

async function graficasCargar() {
  let r;
  try { r = await api('/api/musica/graficas'); } catch (e) {
    _graficasLimpiar(t('est.error'));
    return;
  }
  if (!r.ok) { _graficasLimpiar(r.error || t('est.error')); return; }
  pintarCalendario(r.graficas && r.graficas.intensidad);
  pintarHabitos(r.graficas && r.graficas.habitos);
  pintarComparativa(r.graficas && r.graficas.comparativa);
  pintarRadarDescubrimientos(r.radar_descubrimientos);
}

function _graficasLimpiar(motivo) {
  ['cal-rejilla', 'hab-horas', 'hab-dias', 'comp-caja'].forEach(id => {
    const c = $(id);
    if (c) c.innerHTML = `<p class="ayuda">${motivo}</p>`;
  });
  ['cal-vacio', 'hab-horas-vacio', 'hab-dias-vacio'].forEach(id => {
    const c = $(id);
    if (c) { c.hidden = false; c.textContent = motivo; }
  });
}

/* ---- 5.3 · calendario de intensidad (estilo «cuadraditos») ---- */
function _calNivel(segundos, max) {
  if (!segundos || !max) return 0;
  const f = segundos / max;
  if (f < 0.25) return 1;
  if (f < 0.5) return 2;
  if (f < 0.75) return 3;
  return 4;
}

function pintarCalendario(b) {
  const rejilla = $('cal-rejilla');
  const meses = $('cal-meses');
  const vacio = $('cal-vacio');
  const etiqueta = $('cal-etiqueta');
  const texto = $('cal-leyenda-texto');
  if (!rejilla) return;
  const dias = (b && b.dias) || [];
  if (!dias.length) {
    rejilla.innerHTML = '';
    if (meses) meses.innerHTML = '';
    if (vacio) { vacio.hidden = false; vacio.textContent = t('graf.sinDatos'); }
    return;
  }
  if (vacio) vacio.hidden = true;
  const max = b.max_segundos || 0;
  // cabecera de meses: solo los que cambian, sin repetir el nombre
  if (meses) {
    const nombres = [];
    let ultimo = '';
    dias.forEach((d, i) => {
      const m = d.fecha.slice(0, 7);
      if (m !== ultimo) { nombres.push({ i: i, m: m }); ultimo = m; }
    });
    meses.innerHTML = nombres.map(n =>
      `<span class="cal-mes" style="--col:${n.i}">${
        esc(_mesCorto(n.m))}</span>`).join('');
  }
  rejilla.innerHTML = dias.map(d => {
    const nivel = _calNivel(d.segundos, max);
    const min = Math.round((d.segundos || 0) / 60);
    /* El número del día, dentro del cuadro. Antes el cuadro iba VACÍO y no
       se sabía qué día era cada uno (Albert, 05/12/2026). */
    const diaMes = (d.fecha || '').slice(8, 10).replace(/^0/, '');
    return `<div class="cal-dia cal-n${Math.min(1, nivel)}"
      data-nivel="${nivel}" title="${
        esc(d.fecha + ' · ' + min + ' min · ' + (d.reproducciones || 0)
            + ' ' + t('graf.rep'))}"><span class="cal-num">${
        esc(diaMes)}</span></div>`;
  }).join('');
  if (etiqueta) {
    /* El nombre accesible del calendario. Antes eran los 56 días uno a uno
       («2026-10-07: 0 min, 2026-10-08: 0 min…»): un párrafo larguísimo que,
       como la clase `.sr` no estaba definida en ningún CSS, SE VEÍA en
       pantalla y desbordaba la ventana (Albert, 01/12/2026). Un resumen dice
       lo mismo y cabe. */
    const primero = dias.length ? dias[0].fecha : '';
    const ultimoD = dias.length ? dias[dias.length - 1].fecha : '';
    const totalMin = Math.round((max || 0) / 60);
    etiqueta.textContent = t('graf.calendarioAccesible')
      .replace('{dias}', String(dias.length))
      .replace('{desde}', primero)
      .replace('{hasta}', ultimoD)
      .replace('{min}', String(totalMin));
    etiqueta.hidden = false;
  }
  if (texto) texto.textContent = t('graf.calendarioLeyenda')
    .replace('{dias}', String(b.dias_sin_escuchar || 0));
}

/* Mes en dos letras, traducible: el calendario no depende del locale. */
function _mesCorto(claveMes) {
  const m = Number((claveMes || '').slice(5, 7));
  /* En el idioma de la persona: estaban fijos en español y con la app en
     catalán seguían saliendo «dic» en vez de «des» (Albert, 05/12/2026). */
  const es = ['ene', 'feb', 'mar', 'abr', 'may', 'jun',
              'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
  const ca = ['gen', 'feb', 'mar', 'abr', 'mai', 'juny',
              'jul', 'ag', 'set', 'oct', 'nov', 'des'];
  const n = (typeof idioma === 'function' && idioma() === 'ca') ? ca : es;
  return n[m - 1] || '';
}

/* ---- 5.6 · hábitos: barras por hora y por día de la semana ---- */
const _DIAS_SEMANA = ['lunes', 'martes', 'miercoles', 'jueves', 'viernes',
                      'sabado', 'domingo'];

function _pintarBarras(caja, valores, etiquetas, vacioId) {
  if (!caja) return;
  if (!valores || !valores.some(v => v > 0)) {
    caja.innerHTML = '';
    const v = vacioId ? $(vacioId) : null;
    if (v) { v.hidden = false; v.textContent = t('graf.sinDatos'); }
    return;
  }
  const v = vacioId ? $(vacioId) : null;
  if (v) v.hidden = true;
  const max = Math.max.apply(null, valores) || 1;
  caja.innerHTML = valores.map((n, i) => `
    <div class="hab-fila" title="${esc(etiquetas[i] + ': ' + n)}">
      <span class="hab-etq">${esc(etiquetas[i])}</span>
      <span class="hab-pista"><i class="hab-relleno" style="width:${
        Math.round((n / max) * 100)}%"></i></span>
      <b class="hab-num">${n}</b>
    </div>`).join('');
}

function pintarHabitos(h) {
  if (!h) { _pintarBarras($('hab-horas'), [], [], 'hab-horas-vacio'); return; }
  const horas = [];
  for (let i = 0; i < 24; i++) {
    horas.push((i < 10 ? '0' : '') + i + ':00');
  }
  _pintarBarras($('hab-horas'), h.horas || [], horas, 'hab-horas-vacio');
  const dias = _DIAS_SEMANA.map((d, i) => t('graf.dia.' + d));
  _pintarBarras($('hab-dias'), h.dias_semana || [], dias, 'hab-dias-vacio');
}

/* ---- 5.5 · comparativa de periodos ---- */
function pintarComparativa(c) {
  const caja = $('comp-caja');
  if (!caja) return;
  if (!c || !c.mes) {
    caja.innerHTML = `<p class="ayuda">${t('graf.sinDatos')}</p>`;
    return;
  }
  if (!c.dif) {
    // un solo mes con datos: no se compara con nada y se dice
    caja.innerHTML = `<div class="comp-tarjeta">
      <p class="comp-etq">${esc(c.mes.mes)}</p>
      <p class="comp-num">${c.mes.reproducciones}</p>
      <p class="comp-etq">${t('graf.rep')}</p>
      <p class="ayuda">${t('graf.sinComparar')}</p>
    </div>`;
    return;
  }
  const delta = (n, sufijo) => {
    const signo = n > 0 ? '+' : '';
    const clase = n > 0 ? 'sube' : (n < 0 ? 'baja' : 'igual');
    return `<b class="comp-delta ${clase}">${signo}${n}${sufijo || ''}</b>`;
  };
  caja.innerHTML = `
    <div class="comp-tarjeta">
      <p class="comp-etq">${esc(c.anterior ? c.anterior.mes : '')}</p>
      <p class="comp-num pequeño">${c.anterior ? c.anterior.reproducciones : 0}</p>
      <p class="comp-etq">${t('graf.rep')}</p>
    </div>
    <div class="comp-flecha" aria-hidden="true">→</div>
    <div class="comp-tarjeta fuerte">
      <p class="comp-etq">${esc(c.mes.mes)}</p>
      <p class="comp-num">${c.mes.reproducciones}</p>
      <p class="comp-etq">${t('graf.rep')}</p>
      ${delta(c.dif.reproducciones)}
    </div>
    <div class="comp-tarjeta">
      <p class="comp-etq">${t('graf.segundos')}</p>
      <p class="comp-num">${Math.round((c.mes.segundos || 0) / 60)}</p>
      <p class="comp-etq">${t('graf.minutos')}</p>
      ${delta(Math.round((c.dif.segundos || 0) / 60))}
    </div>
    <div class="comp-tarjeta">
      <p class="comp-etq">${t('graf.cancionesMes')}</p>
      <p class="comp-num">${c.mes.canciones}</p>
      ${delta(c.dif.canciones)}
    </div>`;
}

/* ---- 5.4 · radar de descubrimientos ---- */
/* Misma malla que el radar de perfil: mismos seis lados, mismos ejes de
   cálculo, OTROS seis ejes que cuentan cómo de lejos llega esta cuenta más
   allá de lo que ya conocía. Se pinta con el mismo contrato: lo que no se
   puede calcular se declara con su motivo. */
function pintarRadarDescubrimientos(radar) {
  if (!radar) return;
  pintarRadarEn(radar, {
    svg: $('radar-desc-svg'),
    leyenda: $('radar-desc-leyenda'),
    faltan: $('radar-desc-faltan'),
    vacio: $('radar-desc-vacio'),
    boton: $('radar-desc-explicar'),
    caja: $('radar-desc-explicacion')
  });
}

// Tarjetas de métricas resumen (totales, minutos, canciones, descubrimientos…)
function pintarResumenCards(caja, res) {
  if (!caja) return;
  // Etiquetas traducidas (es/ca) y con significado propio: la primera salía
  // de `t('resumen.titulo').split(' ')[0]`, que devuelve «SoundDS».
  const cards = [
    { clave: 'total_minutos', etiqueta: t('resumen.minutosTotales'), sufijo: ' min', valor: (res && res.total_minutos !== undefined) ? res.total_minutos : 0 },
    { clave: 'canciones_distintas', etiqueta: t('resumen.cancionesDistintas'), sufijo: '', valor: (res && res.canciones_distintas !== undefined) ? res.canciones_distintas : 0 },
    { clave: 'completas', etiqueta: t('resumen.completas'), sufijo: '', valor: (res && res.completas !== undefined) ? res.completas : 0 },
    { clave: 'descubrimientos', etiqueta: t('resumen.descubrimientos'), sufijo: '', valor: (res && res.descubrimientos !== undefined) ? res.descubrimientos : 0 },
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
  if (comp.completas) filas.push([t('resumen.completas'), comp.completas]);
  if (comp.repeticiones) filas.push([t('resumen.repeticiones'), comp.repeticiones]);
  if (comp.saltos) filas.push([t('resumen.saltos'), comp.saltos]);
  if (!filas.length) {
    caja.innerHTML = `<p class="ayuda">${t('resumen.sinComportamiento')}</p>`;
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
  // Etiquetas traducidas (es/ca), no palabras fijas en español.
  const bloques = [
    { clave: 'genero', etiqueta: t('adn.generos') },
    { clave: 'decada', etiqueta: t('adn.decadas') },
    { clave: 'album', etiqueta: t('adn.albumes') },
  ];
  let html = '';
  bloques.forEach(b => {
    const pares = Object.entries(afin[b.clave] || {}).slice(0, 4);
    html += `<div class="adn-bloque">
      <div class="adn-tit">${esc(b.etiqueta)}</div>
      ${pares.map(([n, p]) => `<div class="adn-item"><span>${esc(n)}</span><span>${Math.round(p * 100)} %</span></div>`).join('') || `<div class="adn-vacio">${esc(t('adn.sinDatos'))}</div>`}
    </div>`;
  });
  caja.innerHTML = html;
}

/* ============ RADAR MUSICAL ============
 * El radar lo calcula el SERVIDOR (motor/radar.py): aquí solo se pinta el
 * SVG y se explican los ejes. Ni un número se inventa en el navegador.
 *
 * Un eje que el servidor no pudo calcular se dice que FALTA en lugar de
 * dibujarse con valor 0: un cero sería afirmar «nunca repites una canción»,
 * y condena los datos no lo sostienen. Se ve en el aviso de «faltan» y en la
 * propia leyenda.
 *
 * SVG a mano, sin bibliotecas: un polígono de seis vértices no justifica una
 * dependencia. */
const _RADAR = { cx: 160, cy: 152, r: 98, anillos: 4 };

/* Si la memoria no se pudo calcular, el radar se vacía DICIENDO por qué: no
   se deja el último polígono pintado, que sería información falsa. */
function _radarLimpiar(motivo) {
  const svg = $('radar-svg');
  const leyenda = $('radar-leyenda');
  const vacio = $('radar-vacio');
  const boton = $('radar-explicar');
  const caja = $('radar-explicacion');
  const faltan = $('radar-faltan');
  if (svg) { svg.hidden = true; svg.innerHTML = ''; }
  if (leyenda) leyenda.innerHTML = '';
  if (faltan) faltan.hidden = true;
  if (caja) caja.hidden = true;
  if (boton) boton.hidden = true;
  if (vacio) { vacio.hidden = false; vacio.textContent = motivo; }
}

/* Punto de la malla: el vértice i de n, a cierta fracción del radio. */
function _radarPunto(i, n, fraccion) {
  const ang = (-Math.PI / 2) + (2 * Math.PI * i) / n;
  const radio = _RADAR.r * Math.max(0.04, Math.min(1, fraccion));
  return [_RADAR.cx + radio * Math.cos(ang),
          _RADAR.cy + radio * Math.sin(ang)];
}

/* Dónde va el texto del eje, un poco más afuera que la malla. */
function _radarEtiqueta(i, n) {
  const ang = (-Math.PI / 2) + (2 * Math.PI * i) / n;
  const radio = _RADAR.r + 24;
  return [_RADAR.cx + radio * Math.cos(ang),
          _RADAR.cy + radio * Math.sin(ang)];
}

/* OJO con el `||` de emergencia: `t()` NUNCA devuelve vacío ni falso. Si la
   clave no está, devuelve la propia clave (`radar.eje.novedad`), así que
   `t(A) || t(B)` se quedaba SIEMPRE con A y el radar de descubrimientos se
   veía con las claves crudas en pantalla (Albert, 01/12/2026). Hay que
   comparar con la clave pedida para saber si ha fallado. */
function _radarNombreEje(clave) {
  const a = 'radar.eje.' + clave;
  let n = t(a);
  if (n === a) {                       // no estaba: se prueba la otra familia
    const b = 'radarDesc.eje.' + clave;
    n = t(b);
    if (n === b) return clave;         // tampoco: se muestra la clave
  }
  return n || clave;
}

function _radarExplica(clave) {
  const a = 'radar.eje.' + clave + '.explica';
  let n = t(a);
  if (n === a) {
    const b = 'radarDesc.eje.' + clave + '.explica';
    n = t(b);
    if (n === b) return '';
  }
  return n || '';
}

/* El nombre accesible del gráfico, para quien no ve el polígono. */
function _radarDescripcion(ejes) {
  const partes = ejes.map(e =>
    _radarNombreEje(e.clave) + ': ' + Math.round(e.valor * 100) + ' %');
  return t('radar.descripcion').replace('{ejes}', partes.join(', '));
}

function pintarRadar(radar) {
  pintarRadarEn(radar, {
    svg: $('radar-svg'),
    leyenda: $('radar-leyenda'),
    faltan: $('radar-faltan'),
    vacio: $('radar-vacio'),
    boton: $('radar-explicar'),
    caja: $('radar-explicacion')
  });
}

/* Pinta un radar en los elementos que se le pasen. La usan los dos: el de
   perfil y el de descubrimientos, que comparten malla y contrato. */
function pintarRadarEn(radar, els) {
  const svg = els.svg;
  const leyenda = els.leyenda;
  const faltan = els.faltan;
  const vacio = els.vacio;
  const boton = els.boton;
  const cajaExplica = els.caja;
  if (!svg || !leyenda) return;

  const listos = (radar && radar.ejes) || [];
  const disponibles = listos.filter(e => e.disponible);

  // --- estado vacío: sin datos suficientes se explica qué falta
  if (!radar || !radar.suficiente) {
    svg.hidden = true;
    leyenda.innerHTML = '';
    if (faltan) faltan.hidden = true;
    if (vacio) {
      vacio.hidden = false;
      const cuantas = radar && radar.canciones_distintas !== undefined
        ? radar.canciones_distintas : 0;
      const minimo = (radar && radar.minimo_canciones) || 3;
      vacio.textContent = t('radar.vacio')
        .replace('{n}', String(cuantas))
        .replace('{minimo}', String(minimo));
    }
    if (boton) boton.hidden = true;
    if (cajaExplica) cajaExplica.hidden = true;
    return;
  }

  if (vacio) vacio.hidden = true;
  if (boton) boton.hidden = false;

  // --- ejes que no se pudieron calcular
  if (faltan) {
    const que = (radar.faltan || []).map(f => _radarNombreEje(f.clave));
    if (que.length) {
      faltan.hidden = false;
      faltan.textContent = t('radar.faltan').replace('{ejes}', que.join(', '));
    } else {
      faltan.hidden = true;
    }
  }

  // --- con menos de tres ejes un polígono no significa nada
  if (!radar.dibujable || disponibles.length < 3) {
    svg.hidden = true;
    leyenda.innerHTML = disponibles.map(e => {
      const puntos = `data-radar-eje="${esc(e.clave)}"`;
      return `<div class="radar-fila" ${puntos}>
        <span>${esc(_radarNombreEje(e.clave))}</span>
        <b>${Math.round(e.valor * 100)} %</b>
      </div>`;
    }).join('');
    return;
  }
  svg.hidden = false;

  // --- malla
  const n = disponibles.length;
  let malla = '';
  for (let a = 1; a <= _RADAR.anillos; a++) {
    const frac = a / _RADAR.anillos;
    const pts = disponibles.map((_, i) => _radarPunto(i, n, frac)
      .map(v => v.toFixed(1)).join(',')).join(' ');
    malla += `<polygon points="${pts}" class="radar-anillo"></polygon>`;
  }
  // radios
  const radios = disponibles.map((_, i) => {
    const [x, y] = _radarPunto(i, n, 1);
    return `<line x1="${_RADAR.cx}" y1="${_RADAR.cy}"
             x2="${x.toFixed(1)}" y2="${y.toFixed(1)}" class="radar-eje"></line>`;
  }).join('');
  // polígono de valores
  const puntos = disponibles.map((e, i) =>
    _radarPunto(i, n, e.valor).map(v => v.toFixed(1)).join(',')).join(' ');
  const etiquetas = disponibles.map((e, i) => {
    const [x, y] = _radarEtiqueta(i, n);
    return `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}"
             class="radar-txt" text-anchor="middle"
             dominant-baseline="middle">${esc(_radarNombreEje(e.clave))}
             <tspan class="radar-pct" x="${x.toFixed(1)}"
                    dy="13">${Math.round(e.valor * 100)} %</tspan></text>`;
  }).join('');

  svg.setAttribute('aria-label', _radarDescripcion(disponibles));
  svg.innerHTML = malla + radios
    + `<polygon points="${puntos}" class="radar-area"></polygon>`
    + `<circle cx="${_RADAR.cx}" cy="${_RADAR.cy}" r="2.5"
             class="radar-centro"></circle>`
    + etiquetas;

  // --- leyenda: cada eje con su valor y su explicación
  leyenda.innerHTML = disponibles.map(e => `<div class="radar-fila">
      <span>${esc(_radarNombreEje(e.clave))}</span>
      <b>${Math.round(e.valor * 100)} %</b>
      <em>${esc(_radarExplica(e.clave))}</em>
    </div>`).join('');

  // --- explicación, a demanda
  if (boton && cajaExplica) {
    cajaExplica.innerHTML = listos.map(e => `<p><strong>${
      esc(_radarNombreEje(e.clave))}</strong>: ${
      esc(_radarExplica(e.clave))}</p>`).join('');
    boton.onclick = () => {
      const abierto = !cajaExplica.hidden;
      cajaExplica.hidden = abierto;
      boton.setAttribute('aria-expanded', String(!abierto));
    };
  }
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
      if (r.ok) { aviso(t('est.memoriaReiniciada')); pintarResumenMusical(); }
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

/* Aviso de FALLO al servidor, sin molestar al usuario y sin depender de la
 * captura de música. Sirve para leer en el log de producción qué le pasa al
 * iPhone cuando no suena nada (Albert, 12/12/2026: «no arranca ni reproduce
 * nada»): aquí queda el motivo real del aparato, no una suposición. */
const _fallosReportados = new Set();
function reportarFallo(motivo, detalle, ficha) {
  // Freno: máximo 10 por sesión y sin repetir el mismo fallo, para que un
  // bucle de errores no inunde el servidor (21/12/2026, auditoría).
  const clave = String(motivo) + '|' + String(detalle).slice(0, 80);
  if (_fallosReportados.has(clave) || _fallosReportados.size >= 10) return;
  _fallosReportados.add(clave);
  try {
    fetch(API + '/api/reporte-fallo', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        motivo: String(motivo || '').slice(0, 60),
        detalle: String(detalle || '').slice(0, 140),
        cancion: String((ficha && ficha.id) || '').slice(0, 40),
      }),
    }).catch(() => {});
  } catch (_) {}
}

/* Ningún error en silencio (auditoría 21/12/2026): lo que reviente en la
 * página se reporta al servidor en vez de morir en la consola que nadie
 * ve en el móvil. Es la causa raíz de «no sona i calla». */
window.addEventListener('error', (e) => {
  reportarFallo('js', (e.message || 'error') + ' @' + String(e.filename || '').split('/').pop() + ':' + (e.lineno || 0), null);
});
window.addEventListener('unhandledrejection', (e) => {
  const r = e.reason;
  reportarFallo('promesa', (r && r.message) || String(r || 'rechazo'), null);
});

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

  // Estado de la IA central: OCULTO hasta que haya una respuesta de verdad.
  // Antes se pintaba «IA central no disponible» SIEMPRE al entrar, aunque no
  // se hubiera preguntado nada (Albert, 11/12/2026). El estado real lo pinta
  // estadoIAPintar() cuando el servidor contesta.
  const estadoIA = $('experience-ia-estado');
  if (estadoIA) estadoIA.hidden = true;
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
          /* Igual que en el radar: `t()` no devuelve falso cuando la clave
             falta, así que el `||` de emergencia no llegaba a saltar nunca. */
          const kAj = 'experience.ajuste.' + ajuste;
          const txtAj = t(kAj);
          aviso(txtAj === kAj ? t('experience.ajuste.titulo') : txtAj);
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

  // Desactivar el botón mientras se procesa, y decirlo BONITO: la IA puede
  // tardar (el router prueba modelos) y un «cargando» pelado asusta.
  const btn = $('experience-peticion-enviar');
  if (btn) { btn.disabled = true; btn.textContent = t('esc.cargandoCanciones'); }
  const estadoEspera = $('experience-ia-estado');
  if (estadoEspera) {
    estadoEspera.textContent = t('ia.esperando');
    estadoEspera.className = 'ayuda';
    estadoEspera.hidden = false;
  }

  try {
    /* Cuadro flotante de selección (Albert, 12/12/2026): la búsqueda llena
       el panel con el mensaje y las canciones; «No me gusta» vuelve a
       buscar excluyendo las ya enseñadas. */
    _expSel = { canciones: [], excluidos: [],
                peticion: texto,
                actividad: actividadActiva || 'ninguna' };
    await expSelBuscar(true);
  } catch (e) {
    aviso(t('err.red'), true);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = t('experience.ajuste.peticion'); }
    input.value = '';
  }
}

/* ===== Cuadro flotante de la selección (Albert, 12/12/2026) =====
   Tras pedir con el texto («Digues el que vulguis») se abre una hoja con el
   mensaje del ánimo y las canciones elegidas: tocar una la pone (la cola es
   la selección, en su orden), «Modo aleatorio» la pone al azar, «Crear
   lista» guarda la selección como «Lista personalizada N» y «No me gusta»
   busca otra vez excluyendo las ya enseñadas. */
let _expSel = { canciones: [], excluidos: [], peticion: '', actividad: 'ninguna' };

/* El texto que va en el cuadro: el mismo que bajo el campo, fallo incluido. */
function textoEstadoIA(r, arranco) {
  if (arranco === false) return t('err.reproducir');
  const msg = animoMensaje(r);
  if (msg) return msg;
  if (r && r.ia_usada) {
    return t('experience.iaUsada')
      + (r.ia_proveedor ? ' · ' + r.ia_proveedor : '');
  }
  return t('experience.iaNoDisponible')
    + (r && r.ia_motivo ? ' (' + String(r.ia_motivo).slice(0, 70) + ')' : '');
}

async function expSelBuscar(esPrimera) {
  const r = await api('/api/musica/recomendar', {
    actividad: _expSel.actividad,
    limite: 10,
    peticion: _expSel.peticion,
    excluir_ids: _expSel.excluidos,
  });
  if (!r.ok || !r.recomendaciones.length) {
    if (esPrimera) { aviso(t('buscar.sinResultados'), true); return; }
    /* No quedan otras: se mantiene la lista enseñada y se dice la verdad. */
    expSelAbrir(r, null, true);
    return;
  }
  estado.cola = r.recomendaciones;
  estado.indice = 0;
  ajusteActual = null;
  pintarAjustes();
  _expSel.canciones = r.recomendaciones;
  const arranco = await sonarFicha(estado.cola[0]);
  expSelAbrir(r, arranco, false);
  estadoIAPintar(r, arranco);
  if (arranco) aviso(t('experience.elegida'));
}

function expSelAbrir(r, arranco, mantener) {
  const panel = $('experience-seleccion');
  if (!panel) return;
  /* Se guarda la última respuesta: si se cambia de idioma con el cuadro
     abierto, el mensaje se repinta en el idioma nuevo (sin mezcla). */
  _expSel.ultimo = { r: r, arranco: arranco, mantener: mantener };
  const msg = $('experience-seleccion-msg');
  const lista = $('experience-seleccion-lista');
  if (msg) {
    if (mantener) {
      msg.textContent = t('experience.selVacia');
      msg.className = 'exp-sel-msg';
    } else {
      msg.textContent = textoEstadoIA(r, arranco);
      msg.className = 'exp-sel-msg' + (arranco === false ? ' error' : '');
    }
  }
  const canciones = _expSel.canciones || [];
  lista.innerHTML = canciones.map((c, i) => `
    <button type="button" class="exp-sel-fila" data-exp-i="${i}">
      <img src="${portada(c)}" alt="" ${FALLA_CARATULA}>
      <span class="exp-sel-info">
        <span class="exp-sel-tit">${esc(c.titulo || '')}</span>
        <span class="exp-sel-sub">${esc(c.artista || '')}</span>
      </span>
      <span class="exp-sel-ind" aria-hidden="true">▶</span>
    </button>`).join('');
  lista.querySelectorAll('.exp-sel-fila').forEach(f => {
    f.onclick = () => expSelPoner(Number(f.dataset.expI));
  });
  panel.hidden = false;
  expSelResaltar();
}

function expSelPoner(i) {
  const c = (_expSel.canciones || [])[i];
  if (!c) return;
  estado.cola = _expSel.canciones;
  estado.indice = i;
  sonarFicha(c);
  expSelResaltar();
}

function expSelResaltar() {
  const lista = $('experience-seleccion-lista');
  if (!lista) return;
  const id = sonandoAhora && sonandoAhora.id;
  lista.querySelectorAll('.exp-sel-fila').forEach((f, i) => {
    const c = (_expSel.canciones || [])[i];
    const toca = !!(c && id && c.id === id);
    f.classList.toggle('tocando', toca);
    const ind = f.querySelector('.exp-sel-ind');
    if (ind) ind.textContent = toca ? '⏸' : '▶';
  });
}

function expSelRepintar() {
  const u = _expSel.ultimo;
  const panel = $('experience-seleccion');
  const msg = $('experience-seleccion-msg');
  if (!u || !panel || panel.hidden || !msg) return;
  if (u.mantener) {
    msg.textContent = t('experience.selVacia');
    msg.className = 'exp-sel-msg';
  } else {
    msg.textContent = textoEstadoIA(u.r, u.arranco);
    msg.className = 'exp-sel-msg' + (u.arranco === false ? ' error' : '');
  }
}
try {
  new MutationObserver(() => {
    expSelRepintar();
    escMenusPintar();
    suenoPintarEtiqueta();
  }).observe(document.documentElement,
    { attributes: true, attributeFilter: ['lang'] });
} catch (e) {}

$('exp-sel-cerrar').onclick = () => {
  const p = $('experience-seleccion');
  if (p) p.hidden = true;
};
$('exp-sel-aleatorio').onclick = () => {
  const cs = _expSel.canciones || [];
  if (!cs.length) return;
  estado.aleatorio = true;
  const b = $('exp-sel-aleatorio');
  if (b) { b.classList.add('activo'); b.setAttribute('aria-pressed', 'true'); }
  let n; do { n = Math.floor(Math.random() * cs.length); }
  while (n === estado.indice && cs.length > 1);
  expSelPoner(n);
};
$('exp-sel-crear').onclick = async () => {
  const canciones = (_expSel.canciones || []).filter(c => c && c.id);
  if (!canciones.length) return;
  try {
    const rl = await api('/api/listas');
    const base = t('experience.selNombreBase');
    const escRe = base.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    let max = 0;
    for (const l of (rl.listas || [])) {
      const mm = String(l.nombre || '').match(new RegExp('^' + escRe + ' (\\d+)$'));
      if (mm) max = Math.max(max, Number(mm[1]));
    }
    const nombre = base + ' ' + (max + 1);
    const r = await api('/api/listas', { nombre });
    if (!r.ok || !r.lista) { aviso((r && r.error) || t('err.red'), true); return; }
    let bien = 0;
    for (const c of canciones) {
      const rr = await api('/api/lista-anadir',
        { lista: r.lista.id, cancion: c.id }).catch(() => null);
      if (rr && rr.ok) bien++;
    }
    if (bien) aviso(t('experience.selCreada', { nombre }));
    else aviso(t('err.red'), true);
    if (typeof pintarListas === 'function') pintarListas();
  } catch (e) {
    aviso(t('err.red'), true);
  }
};
$('exp-sel-no').onclick = async () => {
  const b = $('exp-sel-no');
  _expSel.excluidos = Array.from(new Set([
    ..._expSel.excluidos,
    ...(_expSel.canciones || []).map(c => c && c.id).filter(Boolean),
  ]));
  if (b) b.disabled = true;
  const msg = $('experience-seleccion-msg');
  if (msg) { msg.textContent = t('ia.esperando'); msg.className = 'exp-sel-msg'; }
  try {
    await expSelBuscar(false);
  } catch (e) {
    if (msg) msg.textContent = t('err.red');
  } finally {
    if (b) b.disabled = false;
  }
};

/* El mensaje del ánimo (4.0): lo que el motor supo de ti, en frases con
   NÚMEROS REALES (veces escuchada, género medido). Nada inventado. */
function animoMensaje(r) {
  /* El mensaje es CÁLIDO y CORTO (Albert: «me tiene que decir: he escogido
     esto con mucho mimo, según tus gustos… ahí va»): nada de números
     técnicos ni firmas de proveedores. La cola ya está sonando. */
  if (!r || !r.animo || r.animo === 'neutro') return '';
  const canciones = r.recomendaciones || [];
  if (!canciones.length) return t('buscar.sinResultados');

  /* Lo que pidió, LITERAL y entre comillas (Albert, 12/12/2026: «para
     "[lo que pido]", como pedías»): sus propias palabras, limpias y cortas.
     Sin petición escrita (botones de ajuste) se dice QUÉ MÚSICA es («algo
     con energía»), no un diagnóstico («animarte»); y en el idioma de la
     interfaz — antes la frase era español fijo y en catalán se leía
     «per a animarte». */
  const pedida = String(r.peticion || '')
    .replace(/\s+/g, ' ')
    .replace(/"/g, "'")
    .trim()
    .slice(0, 80);
  const claveFrase = 'animo.frase.' + r.animo;
  const fraseAnimo = t(claveFrase);
  const que = pedida
    || ((r.animo === 'pedido' && r.animo_palabra)
      ? r.animo_palabra
      : (fraseAnimo !== claveFrase ? fraseAnimo : ''));
  const claveMensaje = que ? 'animo.mensaje' : 'animo.mensajeSinPedir';
  return t(claveMensaje, { que: que });
}

/* La razón de UNA canción, traducida, sin adornos. */
function razonTexto(razon) {
  const k = 'animo.razon.' + (razon.tipo || 'biblioteca');
  const p = { n: razon.veces || 0, artista: razon.artista || '',
              genero: razon.genero || '' };
  const txt = t(k, p);
  return txt === k ? t('animo.razon.biblioteca') : txt;
}

/* El estado de la IA, tras una respuesta real (o sin ella).
   `arranco` es false cuando la canción NO ha podido arrancar: en ese caso se
   cuenta la verdad en lugar del mensaje de ánimo. */
function estadoIAPintar(r, arranco) {
  const estadoIA = $('experience-ia-estado');
  if (!estadoIA) return;
  if (arranco === false) {
    estadoIA.textContent = t('err.reproducir');
    estadoIA.className = 'ayuda error';
    estadoIA.hidden = false;
    return;
  }
  /* Con estado reconocido, el mensaje cálido es TODO lo que se ve: nada de
     firmas técnicas («freellmapi»), nada de listas de números (Albert:
     «lo que tiene que poner no es cuántas veces he escuchado una música»).
     La selección ya está sonando — no hay nada que buscar. */
  const msg = animoMensaje(r);
  if (msg) {
    estadoIA.textContent = msg;
    estadoIA.className = 'ayuda ok';
    estadoIA.hidden = false;
    return;
  }
  if (r && r.ia_usada) {
    estadoIA.textContent = t('experience.iaUsada')
      + (r.ia_proveedor ? ' · ' + r.ia_proveedor : '');
    estadoIA.className = 'ayuda ok';
  } else {
    estadoIA.textContent = t('experience.iaNoDisponible')
      + (r && r.ia_motivo ? ' (' + String(r.ia_motivo).slice(0, 70) + ')' : '');
    estadoIA.className = 'ayuda';
  }
  estadoIA.hidden = false;
}

/* Conectar controles de ajustes */
document.querySelectorAll('.ajuste-btn').forEach(b => {
  b.onclick = () => aplicarAjuste(b.dataset.ajuste);
});

/* Botones de ÁNIMO (4.0): escriben la frase en el campo y envían, que es lo
   mismo que si Albert la escribe a mano. */
document.querySelectorAll('.animo-btn').forEach(b => {
  b.onclick = () => {
    const caja = $('experience-peticion');
    if (!caja) return;
    caja.value = (t(b.dataset.frase) === b.dataset.frase)
      ? b.textContent : t(b.dataset.frase);
    enviarPeticionIA();
  };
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
  const usados = await offline.espacioUsado();
  const queda = offline.cuantoQueda(descargas);
  caja.innerHTML = `
    <p class="ayuda">${t('descargas.temporal')}</p>
    <p class="ayuda">${t('descargas.espacio')}: <b>${offline.textoBytes(usados)}</b>
      · ${t('descargas.queda')}: <b>${queda.canciones}</b>
      ${t('descargas.canciones')} / ${queda.megas} MB
      · ${t('descargas.limite')}</p>
    <div class="fila">
      <button class="ancho primario" id="descargas-preparar">${t(_prepararActivo ? 'descargas.pararPreparar' : 'descargas.prepararBiblioteca')}</button>
      <button class="ancho" id="descargas-preparar-cola">${t('descargas.prepararCola')}</button>
      <button class="ancho peligro" id="descargas-borrar-todo">${t('descargas.borrarTodo')}</button>
    </div>
    <p class="ayuda" id="descargas-progreso" ${_prepararActivo ? '' : 'hidden'}>${esc(_prepararTexto)}</p>
    ${descargas.length
      ? `<div class="lista-descargas">${descargas.map(tarjetaDescargaHTML).join('')}</div>`
      : `<div class="vacio">${t('descargas.vacia')}</div>`}`;
  const bp = $('descargas-preparar');
  if (bp) bp.onclick = () => {
    if (_prepararActivo) { pararPreparar(); return; }
    prepararSinCobertura(biblioteca.slice());
  };
  const bc = $('descargas-preparar-cola');
  if (bc) bc.onclick = () => prepararSinCobertura((estado.cola || []).slice());
  const bt = $('descargas-borrar-todo');
  if (bt) bt.onclick = async () => {
    if (!descargas.length) return;
    if (!confirm(t('descargas.borrarTodoSeguro'))) return;
    pararPreparar();
    await offline.borrarTodas();
    aviso(t('descargas.borradasTodas'));
    refrescarDescargas();
  };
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

/* PREPARAR PARA SIN COBERTURA (24/12/2026, Albert): copia temporal en el
   dispositivo, una a una y SIN competir nunca con la canción tocada.
   En estrangulamiento la Pi tiene cola de 3: una preparación en vuelo
   ocuparía un sitio y ancho de banda, y la primera canción volvería a
   pagar segundos. Por eso: (1) no se empieza ninguna mientras algo se
   resuelve o se precarga la siguiente, y (2) si la persona toca una
   canción, la preparación en vuelo se ABORTA al momento y vuelve a la
   cola para cuando haya calma. La tocada manda, siempre. */
let _prepararActivo = false;
let _prepararParar = false;
let _prepararControl = null;
let _prepararTexto = '';

function pararPreparar() {
  _prepararParar = true;
  if (_prepararControl) { try { _prepararControl.abort(); } catch (e) {} }
}

async function _esperarCalma() {
  for (;;) {
    if (_prepararParar) return false;
    const ocupado = (typeof _resolviendo !== 'undefined' && _resolviendo)
      || (typeof precargando !== 'undefined' && precargando.size)
      || (typeof _precargandoAudioId !== 'undefined' && _precargandoAudioId);
    if (!ocupado) return true;
    await new Promise(r => setTimeout(r, 500));
  }
}

async function prepararSinCobertura(canciones) {
  if (_prepararActivo) return;
  const ya = new Set((await offline.listarDescargas()).map(d => d.id));
  const cola = (canciones || []).filter(c => {
    const clave = offline.claveDescarga(c);
    return clave && !ya.has(clave);
  });
  if (!cola.length) { aviso(t('descargas.nadaQuePreparar')); return; }
  _prepararActivo = true;
  _prepararParar = false;
  let hechas = 0;
  const total = cola.length;
  const pintar = () => {
    _prepararTexto = t('descargas.preparando')
      .replace('{n}', String(hechas)).replace('{total}', String(total));
    const p = $('descargas-progreso');
    if (p) { p.hidden = false; p.textContent = _prepararTexto; }
    const b = $('descargas-preparar');
    if (b) b.textContent = t('descargas.pararPreparar');
  };
  pintar();
  while (cola.length && !_prepararParar) {
    if (!(await _esperarCalma())) break;
    const ficha = cola[0];
    const limite = offline.limiteDeDescarga(await offline.listarDescargas(), ficha);
    if (!limite.ok) { aviso(t(limite.motivo), true); break; }
    _prepararControl = (typeof AbortController !== 'undefined')
      ? new AbortController() : null;
    try {
      await offline.descargar(ficha, null,
        _prepararControl ? _prepararControl.signal : null);
      cola.shift();
      hechas += 1;
      pintar();
    } catch (e) {
      if (e && e.name === 'AbortError' && !_prepararParar) {
        /* La tocada mandó: esta vuelve a la cola y se espera calma. */
        continue;
      }
      if (_prepararParar) break;
      cola.shift();   // esta no se pudo: se sigue con la siguiente
    } finally {
      _prepararControl = null;
    }
  }
  _prepararActivo = false;
  _prepararTexto = '';
  aviso(t('descargas.preparadas').replace('{n}', String(hechas)));
  refrescarDescargas();
}

async function descargarOffline(ficha, boton) {
  /* Primero los límites: si está lleno o la canción es enorme, se dice y no
     se descarga (Albert, 08/12/2026: que el móvil no se llene sin avisar). */
  const descargas = await offline.listarDescargas();
  const limite = offline.limiteDeDescarga(descargas, ficha);
  if (!limite.ok) {
    aviso(t(limite.motivo), true);
    return;
  }
  /* Y el espacio del MÓVIL: si queda poco, se avisa antes de llenarlo
     (Albert, 08/12/2026). Por debajo del mínimo, no se deja. */
  const movil = await offline.espacioDelMovil();
  const avisoEsp = offline.avisoEspacio(movil.libre);
  if (avisoEsp.nivel === 'lleno') {
    aviso(t('descargas.movilLleno') + ' ('
          + offline.textoBytes(movil.libre) + ')', true);
    return;
  }
  if (avisoEsp.nivel === 'poco'
      && !confirm(t('descargas.movilPoco') + ' ('
                  + offline.textoBytes(movil.libre) + ')')) {
    return;
  }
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
  const sel = $('tm-selector');
  if (sel) { sel.innerHTML = selectorVistaHTML();
             enlazarSelectorBusqueda(sel, pintarTuMusica); }
  const seccion = (caja, canciones, filaFn) => {
    if (!canciones.length) {
      caja.innerHTML = `<div class="vacio">${t('tumusica.vacioHistorial')}</div>`;
      return;
    }
    if (modoVista === 'carrusel') {
      coverflowMontar(caja, canciones, (c) => {
        const i = biblioteca.findIndex(x => x.id === c.id);
        if (i >= 0) reproducir(i);
      });
    } else if (modoVista === 'iconos') {
      caja.className = 'rejilla';
      caja.innerHTML = canciones.map(c =>
        tarjetaHTML(c, biblioteca.findIndex(x => x.id === c.id))).join('');
      enlazar(caja);
    } else {
      caja.className = 'tm-lista';
      caja.innerHTML = canciones.map(filaFn).join('');
      enlazar(caja);
    }
  };
  seccion($('tm-recientes'), r.recientes, filaHistorialHTML);
  seccion($('tm-mas'), r.mas_escuchadas, filaMasHTML);
  try {
    const top = await api('/api/top10');
    const cajaTop = $('tm-top10');
    if (!top.resultados.length) {
      cajaTop.innerHTML = `<div class="vacio">${t('tumusica.sinTop')}</div>`;
    } else if (modoVista === 'carrusel') {
      coverflowMontar(cajaTop, top.resultados,
        (c) => oirResultado(c, cajaTop, top.resultados),
        (c) => `<span data-res='${esc(JSON.stringify(c))}'>`
          + `<button class="mini" data-guardar="1" title="${t('ayuda.guardarFicha')}">${t('tumusica.guardarTop')}</button> `
          + `<button class="mini lista anadir-lista" data-lista="1" title="${t('ayuda.anadirALista')}" aria-label="${t('listas.anadirA')}">${t('buscar.anadirListaCorto')}</button></span>`);
    } else if (modoVista === 'iconos') {
      cajaTop.className = 'rejilla';
      cajaTop.innerHTML = top.resultados.map(c => tarjetaBusquedaHTML(c)).join('');
      enlazar(cajaTop);
    } else {
      cajaTop.className = 'tm-lista';
      cajaTop.innerHTML = top.resultados.map((c, i) => filaTopHTML(c, i)).join('');
      enlazar(cajaTop);
    }
  } catch (e) {
    $('tm-top10').innerHTML = `<div class="vacio">${t('tumusica.sinTop')}</div>`;
  }
}

function filaHistorialHTML(c) {
  const i = biblioteca.findIndex(x => x.id === c.id);
  return `<div class="fila tm-fila" data-i="${i}" title="${t('inicio.reanudar')} ${fmtTiempo(c.seg || 0)}">
    <img src="${portada(c)}" alt="" ${FALLA_CARATULA}>
    <div class="fila-info">
      <div class="fila-tit">${esc(c.titulo)}</div>
      <div class="fila-sub">${esc(c.artista)}${haceCuanto(c.cuando) ? ' · ' + haceCuanto(c.cuando) : ''}</div>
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
/* Ordenar la cola por TEMPO (BPM): las canciones que van seguidas suenan
   mejor si el tempo no salta. Se hace una a una: de la que suena se busca la
   más parecida de las que quedan. Las que no tienen análisis (aún) se quedan
   al final, en su orden de siempre: nunca se pierde ninguna. */
/* MEZCLAR POR TEMPO: pensado para EMPEZAR una mezcla desde cero (una lista,
   un aleatorio). En vez de colgarse de la que está sonando, se empieza por la
   MÁS LENTA y se sube: así la sesión arranca suave y va subiendo de energía,
   que es como se hace una mezcla. Al final quedan las que no tienen medida. */
/* La razón de una recomendación, en lenguaje de persona.
 *  El servidor manda {clave, params}; aquí se traduce (español/catalán).
 *  Si no hay razón, se dice que no hay: nunca se inventa. */
function sorpRazon(porque) {
  if (!porque || !porque.clave) return '';
  /* La clave ya viene completa («rec.porArtista», «sorp.comunidad»): lo de
     recortar y volver a pegarla era un lío que además rompía con las claves
     nuevas. Si la traducción no existe, no se dice nada. */
  const txt = t(porque.clave, porque.params || {});
  return txt && txt !== porque.clave ? txt : '';
}

/* Pinta la lista de «Sorpréndeme» y engancha el clic de cada canción.
 * Se llama dos veces: primero con lo de dentro (al instante) y luego con la
 * música de fuera cuando llega. */
function pintarSorp(lista) {
  const caja = $('sorp-cuerpo');
  if (!lista.length) {
    caja.innerHTML = `<p class="ayuda">${t('sorp.vacia')}</p>`;
    return;
  }
  window._sorpLista = lista;
  const confirmar = async (c, i) => {
    $('sorprendeme').hidden = true;
    estado.cola = lista.slice(i).concat(lista.slice(0, i));
    estado.indice = 0;
    colaOrigen = null;
    notifListaActual = t('nav.sorprendeme');
    await sonarFicha(estado.cola[0]);
    pintarSiguiente();
  };
  if (modoVista === 'carrusel') {
    caja.innerHTML = selectorVistaHTML() + '<div id="sorp-cf"></div>';
    enlazarSelectorBusqueda(caja, () => pintarSorp(lista));
    coverflowMontar($('sorp-cf'), lista, confirmar);
    return;
  }
  if (modoVista === 'iconos') {
    caja.innerHTML = selectorVistaHTML() + '<div class="rejilla">'
      + lista.map((c, i) => `<div class="tarjeta" data-sorp="${c.id}">
          <img src="${portada(c)}" alt="">
          <div class="tarjeta-cuerpo"><div class="tarjeta-tit">${esc(c.titulo)}</div>
          <div class="tarjeta-sub">${esc(c.artista || '')}</div></div></div>`).join('')
      + '</div>';
    enlazarSelectorBusqueda(caja, () => pintarSorp(lista));
    caja.querySelectorAll('[data-sorp]').forEach(f => {
      f.onclick = () => {
        const i = lista.findIndex(c => String(c.id) === String(f.dataset.sorp));
        if (i >= 0) confirmar(lista[i], i);
      };
    });
    return;
  }
  caja.innerHTML = selectorVistaHTML() + lista.map((c) => {
    const razon = sorpRazon(c.porque);
    return `<div class="fila sorp-fila" data-sorp="${c.id}">
      <img src="${portada(c)}" alt="">
      <div class="fila-info">
        <div class="fila-tit">${esc(c.titulo)}</div>
        <div class="fila-sub">${esc(c.artista || '')}</div>
        ${razon ? `<div class="sorp-razon">✨ ${esc(razon)}</div>` : ''}
      </div>
    </div>`;
  }).join('');
  enlazarSelectorBusqueda(caja, () => pintarSorp(lista));
  caja.querySelectorAll('[data-sorp]').forEach(f => {
    f.onclick = () => {
      const i = lista.findIndex(c => String(c.id) === String(f.dataset.sorp));
      if (i >= 0) confirmar(lista[i], i);
    };
  });
}

/* Carga «Sorpréndeme».
 *
 *  1) Si en los últimos 30 días no has escuchado nada, se dice y punto
 *     (Albert, 08/12/2026: «entonces sí, no hay datos suficientes»).
 *  2) Se pinta AL INSTANTE lo de dentro que no has oído: resolver la música
 *     de fuera tarda medio minuto y no se deja la pantalla en blanco
 *     mientras tanto.
 *  3) Cuando llega la música de fuera (canciones que NO tienes, con su
 *     origen como razón), sustituye a la lista: es la sorpresa de verdad. */
async function abrirSorprendeme() {
  const caja = $('sorp-cuerpo');
  $('sorprendeme').hidden = false;
  caja.innerHTML = `<p class="ayuda">${t('comun.buscando')}</p>`;

  let r = null;
  try {
    r = await api('/api/musica/recomendar', { excluir_conocidas: true, limite: 12 });
  } catch (e) { r = null; }
  if (r && r.datos_suficientes === false) {
    caja.innerHTML = `<p class="ayuda">${t('sorp.sinDatos', { dias: r.ventana_dias || 30 })}</p>`;
    return;
  }
  const dentro = (r && r.recomendaciones) || [];
  if (dentro.length) {
    pintarSorp(dentro);
    /* Resolver la música de fuera tarda medio minuto: se avisa de que sigue
       buscando, para que la espera no parezca un fallo. */
    const nota = document.createElement('p');
    nota.className = 'ayuda';
    nota.id = 'sorp-nota';
    nota.textContent = t('sorp.buscandoFuera');
    $('sorp-cuerpo').appendChild(nota);
  }

  let fuera = [];
  try {
    const d = await api('/api/musica/descubrir', { limite: 12 });
    fuera = (d && d.canciones) || [];
  } catch (e) { fuera = []; }
  const lista = fuera.map(normalizarSorp);
  if (lista.length) {
    pintarSorp(lista);
    return;
  }
  if (!dentro.length) {
    caja.innerHTML = `<p class="ayuda">${t('sorp.sinDatos', { dias: (r && r.ventana_dias) || 30 })}</p>`;
  }
}

/* «Sorpréndeme» y «Novedades» salieron del menú «+» y viven dentro de
   Experience (2.2.0). Los dos botones se buscan con cuidado: si el elemento
   no está, no se asigna nada. Antes se colgaba del botón del menú «+» y, al
   quitarse esa fila del HTML, el módulo ENTERO fallaba al cargar y la app se
   quedaba en blanco (por eso se comprueba antes). */
/* Y la tercera del bloque «Descobrir»: las radios de España. */
const _expRad = $('exp-radios');
if (_expRad) _expRad.onclick = () => { irA('radios'); };

/* ================= RADIOS DE ESPAÑA =================
 * Las emisoras vienen del directorio (Radio Browser) por /api/radios/emisoras.
 * De ahí solo sale lo que se enseña: nombre, logo, etiquetas y un uuid. La
 * dirección del stream NO sale del servidor: se pide por
 * /api/radio/audio?u=<uuid>, que es quien la conoce. Así nadie puede usar
 * este reproductor para alcanzar una dirección cualquiera.
 *
 * El audio vive en su propio <audio>, aparte del de la biblioteca: una radio
 * en directo no tiene «siguiente canción» y no debe tocar la cola. */
let radDatos = null;
let radCategoria = 'todas';
/* España o Mundo (Albert, 08/12/2026: «radios nacionales e internacionales»).
   Se recuerda: quien vive fuera de España no tiene por qué elegirlo cada vez. */
let radAmbito = 'es';
/* País elegido cuando se está en el MUNDO (Albert, 10/12/2026: con mil
   emisoras de cien países, encontrar las de Francia era misión imposible). */
let radPais = '';
let radAudio = null;
let radExpandidas = {};
/* Cuántas emisoras se ven de cada categoría antes de pedir «ver más». */
const RAD_POR_CATEGORIA = 40;
/* Los uuid de las emisoras guardadas. Se rellenan al entrar en la pantalla. */
let radFavoritas = new Set();
let radFavDatos = [];
/* La ficha de cada emisora, por uuid: hace falta para oírla DIRECTA cuando
   va en https (sin pasar por nuestro servidor). */
let radFichas = {};
/* Categorías abiertas. Con mil emisoras, tener las cinco abiertas es una
   pantalla que no acaba: se abren cuando la persona quiere (Albert, 09/12/2026). */
let radAbiertas = new Set();

function radCerrarAudio() {
  radVigilar(false);
  if (radAudio) radAudio.dataset.parado = '1';
  radAhoraParar();
  const cajaA = $('rad-ahora');
  if (cajaA) cajaA.hidden = true;
  const pista = $('rad-dial-pista');
  if (pista) pista.textContent = t('rad.pista');
  if ($('rad-dial') && !$('rad-dial').hidden) {
    const volver = $('rad-dial-logo');
    if (volver && radDialUuid) {
      const e = radDialLista.find(x => String(x.uuid) === String(radDialUuid));
      if (e) { volver.src = e.logo || SIN_CARATULA;
               $('rad-dial-nombre').textContent = e.nombre || '';
               $('rad-dial-etq').textContent = [e.etiquetas, e.codec].filter(Boolean).join(' · '); }
    }
  }
  if (radAudio) {
    try { radAudio.pause(); } catch (e) {}
    try { radAudio.src = ''; } catch (e) {}
  }
  const caja = $('rad-sonando');
  if (caja) caja.hidden = true;
  document.querySelectorAll('.rad-emo.sonando').forEach(b =>
    b.classList.remove('sonando'));
  /* Se apaga también la sesión del sistema: si no, la pantalla de bloqueo
     se queda diciendo que suena una emisora que ya está callada. */
  try {
    if ('mediaSession' in navigator) {
      navigator.mediaSession.playbackState = 'none';
      navigator.mediaSession.metadata = null;
    }
  } catch (e) {}
}

function radPintarFiltros() {
  const caja = $('rad-filtros');
  if (!caja || !radDatos) return;
  /* El nombre de cada categoría se traduce AQUÍ: el servidor manda solo la
     clave. Si no, un usuario en català veía «De comunidades» en castellano
     (Albert, 09/12/2026). */
  const cats = [{clave: 'todas', nombre: t('rad.todas'), n: radDatos.total},
                {clave: 'favoritas', nombre: t('rad.favoritas'),
                 n: radFavoritas.size}]
    .concat(radDatos.categorias.map(c => ({clave: c.clave,
                                           nombre: t('rad.cat.' + c.clave, c.nombre),
                                           n: c.emisoras.length})));
  caja.innerHTML = cats.map(c => `
    <button class="mini${radCategoria === c.clave ? ' primario' : ''}"
            data-rad-cat="${c.clave}">${esc(c.nombre)}
      <span class="rad-cuenta">${c.n}</span></button>`).join('');
  caja.querySelectorAll('[data-rad-cat]').forEach(b => {
    b.onclick = () => { radCategoria = b.dataset.radCat; radPintar(); };
  });
}

function radPintar() {
  const caja = $('rad-lista');
  if (!caja) return;
  radPintarFiltros();
  if (!radDatos) {
    caja.innerHTML = `<p class="ayuda">${t('comun.buscando')}</p>`;
    return;
  }
  /* Si hay algo escrito en la caja de filtrar, se estrecha la lista: las
     emisoras cuyo nombre (o etiquetas) coinciden, de todas las categorías.
     Con mil emisoras en el directorio, sin esto encontrar una por la vista
     era misión imposible (Albert, 09/12/2026). */
  if (radFiltrarTexto()) {
    const q = radFiltrarTexto();
    const base = radCategoria === 'favoritas'
      ? radFavDatos
      : todasLasEmisoras(radCategoria)
          .filter(e => !radPais || radPaisNombre(e) === radPais);
    const encontradas = base
      .filter(e => _radCoincide(e, q))
      .sort((a, b) => (b.votos || 0) - (a.votos || 0));
    if (!encontradas.length) {
      caja.innerHTML = `<p class="ayuda">${t('rad.filtrarNada', { q: q })}</p>`;
      return;
    }
    caja.innerHTML = `<h3 class="rad-tit">${esc(t('rad.filtrarTit', { q: q }))}
        <span class="rad-cuenta">${encontradas.length}</span></h3>
      <div class="rad-grupo">${encontradas.map(e => radFilaHTML(e)).join('')}</div>`;
    radEnganchar(caja);
    return;
  }
  if (!radDatos.total) {
    caja.innerHTML = `<p class="ayuda">${t('rad.sinEmisoras')}</p>`;
    return;
  }
  /* Si está el filtro de favoritas, se pintan las guardadas (que el
     directorio puede no tener) y sanseacabó. */
  if (radCategoria === 'favoritas') {
    if (!radFavDatos.length) {
      caja.innerHTML = `<p class="ayuda">${t('rad.sinFavoritas')}</p>`;
      return;
    }
    caja.innerHTML = radFichaHTML(radFavDatos, 'favoritas');
    radEnganchar(caja);
    return;
  }

  radPintarPaises();
  let grupos = radDatos.categorias;
  if (radCategoria !== 'todas') {
    grupos = grupos.filter(c => c.clave === radCategoria);
  }
  if (radPais) {
    grupos = grupos
      .map(c => ({
        clave: c.clave,
        nombre: c.nombre,
        emisoras: c.emisoras.filter(e => radPaisNombre(e) === radPais),
      }))
      .filter(c => c.emisoras.length);
  }
  caja.innerHTML = grupos.map(c => {
    const abierta = radAbiertas.has(c.clave);
    /* El directorio tiene MIL emisoras de España: cada categoría es un
       desplegable. Cerrada solo se ve su nombre y cuántas tiene (Albert,
       09/12/2026: «hay muchas radios, podrían estar dentro de desplegables?»). */
    const cuantas = radExpandidas[c.clave] ? c.emisoras.length : RAD_POR_CATEGORIA;
    const filas = abierta
      ? c.emisoras.slice(0, cuantas).map(e => radFilaHTML(e)).join('')
      : '';
    const mas = (abierta && c.emisoras.length > cuantas)
      ? `<button class="mini rad-mas" data-rad-mas="${c.clave}">
           ${esc(t('rad.verMas', { n: c.emisoras.length - cuantas }))}</button>`
      : '';
    return `<button class="rad-tit${abierta ? ' abierta' : ''}"
              data-rad-desplegar="${c.clave}" aria-expanded="${abierta ? 'true' : 'false'}">
        <span class="rad-tit-flecha" aria-hidden="true">${abierta ? '▾' : '▸'}</span>
        <span class="rad-tit-nom">${esc(t('rad.cat.' + c.clave, c.nombre))}</span>
        <span class="rad-cuenta">${c.emisoras.length}</span>
      </button>
      <div class="rad-grupo"${abierta ? '' : ' hidden'}>${filas}${mas}</div>`;
  }).join('');
  radEnganchar(caja);
}

/* Una emisora, en HTML. El corazón va a parte: así no se enciende la emisora
   al darle a guardarla (que es justo lo que pasaba si iba dentro del botón). */
function radFilaHTML(e) {
  const favorita = radFavoritas.has(e.uuid);
  if (e.uuid) radFichas[e.uuid] = e;
  return `<button class="rad-emo" data-rad="${esc(e.uuid)}">
      <img src="${esc(e.logo) || SIN_CARATULA}" alt=""
           onerror="this.onerror=null;this.src='${SIN_CARATULA}';this.classList.add('rad-sin-logo')">
      <span class="rad-emo-txt">
        <b>${esc(e.nombre)}</b>
        <em>${esc([e.etiquetas, e.codec].filter(Boolean).join(' · '))}</em>
      </span>
      <span class="rad-fav${favorita ? ' activo' : ''}" role="button" tabindex="-1"
            data-rad-fav="${esc(e.uuid)}"
            title="${esc(t(favorita ? 'rad.quitarFav' : 'rad.ponerFav'))}"
            aria-pressed="${favorita ? 'true' : 'false'}">♥</span>
      ${e.por_servidor ? '<span class="rad-punto" title="'
        + esc(t('rad.porServidor')) + '"></span>' : ''}
    </button>`;
}

function radFichaHTML(lista, clave) {
  const titulo = clave === 'favoritas' ? t('rad.favoritas')
                                       : t('rad.cat.' + clave, clave);
  return `<h3 class="rad-tit">${esc(titulo)}
      <span class="rad-cuenta">${lista.length}</span></h3>
    <div class="rad-grupo">${lista.map(e => radFilaHTML(e)).join('')}</div>`;
}

/* Engancha los clics de una lista de emisoras ya pintada. */
function radEnganchar(caja) {
  caja.querySelectorAll('[data-rad]').forEach(b => {
    b.onclick = (ev) => {
      /* El corazón manda aparte: si el clic viene de él, no se enciende la
         radio, se guarda o se quita de favoritas. */
      if (ev.target && ev.target.closest('[data-rad-fav]')) {
        const cor = ev.target.closest('[data-rad-fav]');
        ev.stopPropagation();
        radFavorita(cor.dataset.radFav, cor.closest('.rad-emo'));
        return;
      }
      radEscuchar(b.dataset.rad, b);
    };
  });
  caja.querySelectorAll('[data-rad-mas]').forEach(b => {
    b.onclick = () => {
      radExpandidas[b.dataset.radMas] = true;
      radPintar();
    };
  });
  /* La cabecera de cada categoría abre y cierra su desplegable. OJO: es
     «data-rad-desplegar», no «data-rad-cat» (ese es de los filtros de arriba).
     Compartirlos fue un lío: los dos vivían en la misma pantalla. */
  caja.querySelectorAll('[data-rad-desplegar]').forEach(b => {
    b.onclick = () => {
      const clave = b.dataset.radDesplegar;
      if (radAbiertas.has(clave)) radAbiertas.delete(clave);
      else radAbiertas.add(clave);
      radPintar();
    };
  });
  radMarcarCorazones();
}


async function radCargar() {
  const caja = $('rad-lista');
  if (caja) caja.innerHTML = `<p class="ayuda">${t('comun.buscando')}</p>`;
  let r;
  try { r = await api('/api/radios/emisoras', { ambito: radAmbito }); }
  catch (e) { r = null; }
  if (!r || !r.ok) {
    if (caja) caja.innerHTML = `<p class="ayuda">${t('err.red')}</p>`;
    return;
  }
  /* Si el servidor contesta «no hay ninguna» pero ya teníamos una lista
     buena en pantalla, NO se tira: puede ser un fallo de pasada del
     directorio (09/12/2026: a Albert le dejó la pantalla de Radios vacía
     teniendo mil emisoras). */
  if (!r.total && radDatos && radDatos.total) {
    aviso(t('rad.sinNuevas'), true);
    return;
  }
  radDatos = r;
  await radCargarFavoritas();
  radPintar();
}

/* Las emisoras guardadas. Se piden aparte para no retrasar la lista. */
/* ============ FILTRAR LA LISTA DE EMISORAS ============
 * La caja que estrecha la lista por nombre. Las emisoras viven en
 * `radDatos.categorias`; aquí se juntan todas (o solo la categoría elegida)
 * en una lista plana para poder filtrarlas de golpe. */
function todasLasEmisoras(categoria) {
  const salida = [];
  for (const c of (radDatos.categorias || [])) {
    if (categoria && categoria !== 'todas' && c.clave !== categoria) continue;
    for (const e of c.emisoras) salida.push(e);
  }
  return salida;
}

function radFiltrarTexto() {
  const caja = $('rad-filtrar');
  if (!caja) return '';
  return (caja.value || '').trim();
}

/* ¿Coincide esta emisora con lo que se ha escrito? Sin acentos y en
   minúsculas: quien escribe «catalunya» tiene que encontrar «Catalunya». */
function _radCoincide(e, q) {
  const busca = q.toLowerCase()
    .normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  const nombre = (e.nombre || '').toLowerCase()
    .normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  const etiquetas = (e.etiquetas || '').toLowerCase()
    .normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  return nombre.includes(busca) || etiquetas.includes(busca);
}

const _radFiltrar = $('rad-filtrar');
if (_radFiltrar) _radFiltrar.addEventListener('input', () => {
  /* Al escribir se repinta la lista; al borrar, vuelve la de siempre. */
  radPintar();
});

/* España o Mundo. Al cambiar se pide la otra lista y se vuelve a pintar. */
/* Los países que hay en la lista del MUNDO. Se cuentan y se ordenan por
   cuántas emisoras tienen: los que no traen ninguna no aparecen. */
function radPintarPaises() {
  const caja = $('rad-paises');
  if (!caja) return;
  if (radAmbito !== 'mundo' || !radDatos) {
    caja.hidden = true;
    return;
  }
  const cuenta = {};
  for (const c of radDatos.categorias) {
    for (const e of c.emisoras) {
      const nombre = radPaisNombre(e);
      if (!nombre) continue;
      cuenta[nombre] = (cuenta[nombre] || 0) + 1;
    }
  }
  const nombres = Object.keys(cuenta).sort((a, b) =>
    cuenta[b] - cuenta[a] || a.localeCompare(b, 'es', {sensitivity: 'base'}));
  caja.hidden = false;
  caja.innerHTML = `<label class="rad-pais-etq" for="rad-pais-sel" data-i18n="rad.pais">País</label>
    <select class="ancho" id="rad-pais-sel">
      <option value="">${esc(t('rad.todosPaises'))}</option>
      ${nombres.map(n => `<option value="${esc(n)}"${radPais === n ? ' selected' : ''}>${esc(n)} · ${cuenta[n]}</option>`).join('')}
    </select>`;
  const sel = $('rad-pais-sel');
  if (sel) sel.onchange = () => { radPais = sel.value; radPintar(); };
}

/* El nombre del país, con los largos de la base de datos acortados. */
function radPaisNombre(e) {
  const nombre = (e.pais_nombre || '').trim();
  const cortos = {
    'The United States Of America': 'Estados Unidos',
    'The United Kingdom Of Great Britain And Northern Ireland': 'Reino Unido',
    'The Russian Federation': 'Rusia',
    'Islamic Republic Of Iran': 'Irán',
    'The Netherlands': 'Países Bajos',
    'Czech Republic': 'República Checa',
    'Korea, Republic Of': 'Corea del Sur',
    'Bolivia, Plurinational State Of': 'Bolivia',
    'Venezuela, Bolivarian Republic Of': 'Venezuela',
  };
  if (nombre in cortos) return cortos[nombre];
  return nombre || (e.pais || '').toUpperCase();
}


function radAmbitoPintar() {
  document.querySelectorAll('[data-rad-ambito]').forEach(b => {
    b.classList.toggle('primario', b.dataset.radAmbito === radAmbito);
  });
  const sub = $('rad-ambito-nota');
  if (sub) {
    sub.textContent = radAmbito === 'mundo'
      ? t('rad.ambitoMundoNota') : t('rad.ambitoEsNota');
  }
}
document.querySelectorAll('[data-rad-ambito]').forEach(b => {
  b.onclick = () => {
    const nuevo = b.dataset.radAmbito;
    if (nuevo === radAmbito) return;
    radAmbito = nuevo;
    /* Al cambiar de ámbito las categorías abiertas ya no tienen sentido. */
    radAbiertas = new Set();
    radExpandidas = {};
    if (nuevo !== 'mundo') radPais = '';
    radAmbitoPintar();
    radCargar();
  };
});
radAmbitoPintar();

/* ============ EMISORAS POR ARTISTA ============
 * Albert (08/12/2026): «emissores per artista». Se llega desde la ficha de
 * un artista o desde cualquier tarjeta que lleve su nombre, y se abre dentro
 * de la pantalla de Radios, encima de la lista de siempre. Las emisoras las
 * da el directorio comunitario: no se inventa ninguna, y si no hay para ese
 * artista, se dice. */
let radArtistaNombre = '';

async function radArtistaAbrir(artista) {
  if (!artista) return;
  radArtistaNombre = artista;
  irA('radios');
  const caja = $('rad-artista');
  const nota = $('rad-artista-nota');
  const lista = $('rad-artista-lista');
  if (!caja || !nota || !lista) return;
  caja.hidden = false;
  caja.dataset.artista = artista;
  const tit = $('rad-artista-tit');
  if (tit) tit.textContent = t('rad.artistaTit', { artista: artista });
  nota.textContent = t('comun.buscando');
  lista.innerHTML = '';
  let r = null;
  try { r = await api('/api/radios/artista', { artista: artista }); }
  catch (e) { r = null; }
  /* Si mientras cargaba se pidió otro artista, esta respuesta ya no vale. */
  if (radArtistaNombre !== artista) return;
  if (!r || !r.ok) {
    nota.textContent = t('err.red');
    return;
  }
  if (!r.total) {
    nota.textContent = t('rad.artistaNada', { artista: artista });
    return;
  }
  nota.textContent = t('rad.artistaCuantas', { n: r.total });
  lista.innerHTML = '<div class="rad-grupo">'
    + r.emisoras.map(e => radFilaHTML(e)).join('') + '</div>';
  radEnganchar(lista);
}

function radArtistaCerrar() {
  radArtistaNombre = '';
  const caja = $('rad-artista');
  if (caja) { caja.hidden = true; caja.dataset.artista = ''; }
  const lista = $('rad-artista-lista');
  if (lista) lista.innerHTML = '';
  const nota = $('rad-artista-nota');
  if (nota) nota.textContent = '';
}

/* «No es esta letra»: la quita y no vuelve a buscarla en esta canción. Si ya
   estaba quitada, el mismo botón la RESTAURA (deshacer). */
const _letraNoEs = $('letra-no-es');
if (_letraNoEs) _letraNoEs.onclick = () => {
  const c = cancionSonando() || {};
  if (letraEstaBloqueada(c)) {
    letraDesbloquear(c);
    aviso(t('letra.restaurada'));
    cargarLetra(c);
  } else {
    letraNoEsEsta(c);
  }
};

/* 🌐 Traducir la letra (4.2.0): línea a línea con la IA de la casa, solo al
   pulsar. Se intercambian los textos de los <p> ya pintados (los tiempos y
   el marcado por línea siguen); «Ver original» restaura el HTML guardado. */
const _escTraducir = $('esc-traducir');
if (_escTraducir) _escTraducir.onclick = async () => {
  const c = cancionSonando();
  const caja = $('esc-letra');
  if (!c || !caja) return;
  if (_tradDe === c.id && _tradBackup !== null) {
    caja.innerHTML = _tradBackup;
    _tradBackup = null;
    _tradDe = null;
    letraNoEsPintar(c);
    resaltarLetra();
    return;
  }
  const ps = [...caja.querySelectorAll('p')];
  const lineas = ps.map(p => p.textContent.trim()).filter(Boolean);
  if (!lineas.length || lineas.length !== ps.length) return;
  const btn = _escTraducir;
  btn.disabled = true;
  btn.textContent = t('esc.traduciendo');
  try {
    const destino = (typeof idiomaActual === 'function' && idiomaActual()) || 'es';
    const r = await api('/api/letra-traducir',
      { cancion: c.id, lineas: lineas, destino: destino });
    if (r.ok && Array.isArray(r.lineas) && r.lineas.length === ps.length) {
      _tradBackup = caja.innerHTML;
      _tradDe = c.id;
      ps.forEach((p, i) => { p.textContent = r.lineas[i]; });
      aviso(t('esc.traducida'));
      resaltarLetra();
    } else {
      aviso(t('esc.traducirError'), true);
    }
  } catch (e) {
    aviso(t('esc.traducirError'), true);
  } finally {
    btn.disabled = false;
    letraNoEsPintar(c);
  }
};

/* Compartir versos: el botón de la barra hace la imagen con lo marcado. */
const _versosCompartir = $('versos-compartir');
if (_versosCompartir) _versosCompartir.onclick = () => versosImagen();

const _radArtistaCerrar = $('rad-artista-cerrar');
if (_radArtistaCerrar) _radArtistaCerrar.onclick = radArtistaCerrar;

/* ================= EL DIAL DE LA RADIO =================
 * Pantalla completa: la emisora grande, el sonido dibujado en vivo y se cambia
 * de emisora deslizando (o con las flechas). Es la pieza que hace que oír la
 * radio se vea ESPECTACULAR, y sale casi gratis: el analizador de sonido ya
 * existe en la app.
 *
 * El sonido se COPIANTE del reproductor (captureStream) cuando se puede, igual
 * que hace el reproductor de la biblioteca: así la radio no se para al bloquear
 * la pantalla en el coche (la incidencia del 29/11/2026). */
let radDialUuid = null;
let radDialLista = [];
let radAudioCtx = null, radAnalizador = null, radFreq = null, radReloj = null;

function radDialAbrir(uuid) {
  if (!uuid) return;
  /* La lista por la que se desliza: la que se está viendo, en el orden que
     esté puesta. Si está el filtro de favoritas, se desliza por las guardadas. */
  if (radCategoria === 'favoritas') {
    radDialLista = radFavDatos.slice();
  } else {
    radDialLista = [];
    for (const c of radDatos.categorias) {
      if (radCategoria !== 'todas' && c.clave !== radCategoria) continue;
      for (const e of c.emisoras) radDialLista.push(e);
    }
  }
  if (!radDialLista.length) return;
  const i = radDialLista.findIndex(x => String(x.uuid) === String(uuid));
  radDialUuid = uuid;
  $('rad-dial').hidden = false;
  radDialPintar(i < 0 ? 0 : i);
}

function radDialCerrar() {
  $('rad-dial').hidden = true;
  radDialPararViz();
  radDialUuid = null;
}

function radDialPintar(indice) {
  const e = radDialLista[indice];
  if (!e) return;
  radDialUuid = e.uuid;
  const cuerpo = $('rad-dial-cuerpo');
  cuerpo.classList.add('cambiando');
  setTimeout(() => cuerpo.classList.remove('cambiando'), 220);

  const logo = e.logo || SIN_CARATULA;
  const img = $('rad-dial-logo');
  img.src = logo;
  img.onerror = () => { img.onerror = null; img.src = SIN_CARATULA; };
  $('rad-dial-fondo').style.backgroundImage = 'url("' + logo.replace(/"/g, '%22') + '")';
  $('rad-dial-nombre').textContent = e.nombre || '';
  $('rad-dial-etq').textContent = [e.etiquetas, e.codec].filter(Boolean).join(' · ');
  const esFav = radFavoritas.has(e.uuid);
  const fav = $('rad-dial-fav');
  fav.setAttribute('aria-pressed', esFav ? 'true' : 'false');
  fav.onclick = () => {
    radFavorita(e.uuid, { querySelector: () => ({
      textContent: e.nombre || '' }) });
    const ahora = radFavoritas.has(e.uuid);
    fav.setAttribute('aria-pressed', ahora ? 'true' : 'false');
  };
  const play = $('rad-dial-play');
  play.textContent = '❚❚';
  play.classList.add('sonando');
  play.onclick = () => radDialParar();

  radEscuchar(e.uuid, { querySelector: () => ({ textContent: e.nombre || '' }) });
  /* El nombre que se ve en la barra de «suena ahora» es el de la emisora. */
  radDialIndice = indice;
  radDialArrancarViz();
}

let radDialIndice = 0;

function radDialMover(delta) {
  const n = radDialLista.length;
  if (!n) return;
  radDialPararViz();
  radDialPintar((radDialIndice + delta + n) % n);
}

function radDialParar() {
  radCerrarAudio();
  const play = $('rad-dial-play');
  if (play) { play.textContent = '▶'; play.classList.remove('sonando'); }
  radDialPararViz();
}

/* ---------- el sonido dibujado ---------- */

function radDialArrancarViz() {
  if (!radAudio) return;
  try {
    if (!radAudioCtx) {
      radAudioCtx = new (window.AudioContext || window.webkitAudioContext)();
    }
    if (radAudioCtx.state === 'suspended') radAudioCtx.resume();
    if (!radAnalizador) {
      let fuente = null;
      if (typeof radAudio.captureStream === 'function') {
        try {
          fuente = radAudioCtx.createMediaStreamSource(radAudio.captureStream());
          /* El sonido se COPIÓ: la salida va al silencio o sonaría dos veces. */
          const muda = radAudioCtx.createGain();
          muda.gain.value = 0;
          fuente.connect(muda);
          muda.connect(radAudioCtx.destination);
        } catch (e) { fuente = null; }
      }
      if (!fuente) fuente = radAudioCtx.createMediaElementSource(radAudio);
      radAnalizador = radAudioCtx.createAnalyser();
      radAnalizador.fftSize = 1024;
      radAnalizador.smoothingTimeConstant = 0.7;
      radAnalizador.minDecibels = -80;
      radAnalizador.maxDecibels = -10;
      fuente.connect(radAnalizador);
      radFreq = new Uint8Array(radAnalizador.frequencyBinCount);
    }
    radDialArrancarReloj();
  } catch (e) {
    /* Sin analizador el dial se ve igual: solo no late. */
    radAnalizador = null;
  }
}

/* El reloj que mueve las barras. NO es requestAnimationFrame: cuando la
   ventana no está a la vista (el navegador detrás de otra ventana, o la
   pantalla del móvil a punto de apagarse) RAF deja de disparar y el
   visualizador se quedaba CONGELADO sin decir nada (08/12/2026). Con un
   temporizador funciona siempre. */
function radDialArrancarReloj() {
  if (radReloj) return;
  radReloj = setInterval(radDialDibujar, 50);   // 20 por segundo: basta
}

function radDialPararReloj() {
  if (radReloj) { clearInterval(radReloj); radReloj = null; }
}

/* El fondo respira con el nivel del sonido. */
function radDialFondoNivel() {
  if (!radAnalizador || !radFreq) return 0;
  try {
    radAnalizador.getByteFrequencyData(radFreq);
    let s = 0;
    for (let i = 0; i < radFreq.length; i++) s += radFreq[i];
    return Math.min(1, (s / Math.max(1, radFreq.length)) / 120);
  } catch (e) { return 0; }
}

function radDialDibujar() {
  const lona = $('rad-dial-viz');
  if (!lona || !radAnalizador || !radFreq) return;
  const g = lona.getContext('2d');
  const W = lona.width, H = lona.height;
  g.clearRect(0, 0, W, H);
  radAnalizador.getByteFrequencyData(radFreq);
  /* 28 barras, repartidas por el espectro. En el centro van las graves (donde
     está la fuerza de la música) y a los lados las agudas. */
  const N = 28;
  const bw = W / N;
  const fondo = $('rad-dial-fondo');
  for (let i = 0; i < N; i++) {
    const desde = Math.floor(Math.pow(i / N, 1.6) * radFreq.length);
    const hasta = Math.max(desde + 1,
        Math.floor(Math.pow((i + 1) / N, 1.6) * radFreq.length));
    let v = 0;
    for (let j = desde; j < hasta; j++) v += radFreq[j];
    v = Math.min(255, v / (hasta - desde));
    const alto = Math.max(3, (v / 255) * (H - 12));
    const x = i * bw + 2;
    const ancho = bw - 4;
    const grad = g.createLinearGradient(0, H - alto, 0, H);
    grad.addColorStop(0, '#8f5cff');
    grad.addColorStop(1, '#ff2e88');
    g.fillStyle = grad;
    /* barra redondeada por arriba */
    const r = Math.min(6, ancho / 2);
    g.beginPath();
    g.moveTo(x, H);
    g.lineTo(x, H - alto + r);
    g.quadraticCurveTo(x, H - alto, x + r, H - alto);
    g.lineTo(x + ancho - r, H - alto);
    g.quadraticCurveTo(x + ancho, H - alto, x + ancho, H - alto + r);
    g.lineTo(x + ancho, H);
    g.closePath();
    g.fill();
    /* el brillo de arriba, que es lo que hace que baile */
    g.fillStyle = 'rgba(255,255,255,' + (0.35 * (v / 255)).toFixed(3) + ')';
    g.fillRect(x, H - alto, ancho, 2);
  }
  if (fondo) {
    const nivel = radDialFondoNivel();
    fondo.style.opacity = (0.35 + 0.4 * nivel).toFixed(3);
    fondo.style.transform = 'scale(' + (1.04 + 0.05 * nivel).toFixed(3) + ')';
  }

}

/* Para depurar (y para quien venga detrás): cómo está el visualizador. */
window.radDialEstado = () => ({
  audio: !!radAudio, ctx: !!radAudioCtx,
  ctxEstado: radAudioCtx ? radAudioCtx.state : null,
  analizador: !!radAnalizador, freq: !!radFreq, reloj: !!radReloj,
  sonando: radAudio ? !radAudio.paused : null,
});

function radDialPararViz() {
  radDialPararReloj();
  const lona = $('rad-dial-viz');
  if (lona) {
    const g = lona.getContext('2d');
    g.clearRect(0, 0, lona.width, lona.height);
  }
}

/* Deslizar para cambiar de emisora, como la rueda de una radio. */
(function radDialGestos() {
  let x0 = null, y0 = null;
  const caja = () => $('rad-dial');
  document.addEventListener('touchstart', (ev) => {
    const d = caja();
    if (!d || d.hidden || !ev.touches.length) return;
    x0 = ev.touches[0].clientX;
    y0 = ev.touches[0].clientY;
  }, { passive: true });
  document.addEventListener('touchend', (ev) => {
    const d = caja();
    if (!d || d.hidden || x0 === null) return;
    const t = ev.changedTouches && ev.changedTouches[0];
    if (!t) { x0 = null; return; }
    const dx = t.clientX - x0;
    const dy = t.clientY - y0;
    /* Solo si el gesto es claramente horizontal: si no, sería el scroll. */
    if (Math.abs(dx) > 60 && Math.abs(dx) > Math.abs(dy) * 1.5) {
      radDialMover(dx < 0 ? 1 : -1);
    }
    x0 = null;
  }, { passive: true });
})();

const _radDialVolver = $('rad-dial-volver');
if (_radDialVolver) _radDialVolver.onclick = radDialCerrar;
const _radDialPrev = $('rad-dial-prev');
if (_radDialPrev) _radDialPrev.onclick = () => radDialMover(-1);
const _radDialNext = $('rad-dial-next');
if (_radDialNext) _radDialNext.onclick = () => radDialMover(1);

/* ================= LA RADIO DE LA CASA =================
 * Una cola COMPARTIDA con un «suena ahora». Aquí no se emite audio: cada
 * persona lo oye en su móvil siguiendo la misma cola. Así funciona en el coche,
 * en el salón y en cualquier aparato sin gastar nada del servidor. */
let casaCola = [];
let casaIndice = 0;
let casaOyentes = 0;
let casaVotos = 0, casaUmbral = 1;   /* votos para saltar la que suena */
let casaOyendo = false;            /* ¿estoy escuchando la radio de la casa? */
let casaEtapas = [], casaEtapa = null, casaEtapaSig = null, casaEnlaceEquipo = '';

const _muroTarjeta = $('exp-casa-muro');
if (_muroTarjeta) _muroTarjeta.onclick = () => { irA('casa-muro'); };

async function muroCargar() {
  let r;
  try { r = await api('/api/casa-muro'); } catch (e) { r = null; }
  if (!r || !r.ok) {
    ['muro-artistas', 'muro-canciones', 'muro-generos'].forEach(id => {
      const c = $(id);
      if (c) c.innerHTML = `<p class="ayuda">${t('err.red')}</p>`;
    });
    return;
  }
  /* Artistas nuevos, sin decir de quién. */
  const ca = $('muro-artistas');
  if (ca) {
    ca.innerHTML = (r.artistas || []).length
      ? r.artistas.map(a => `
        <span class="muro-artista">${esc(a.artista)}
          <em>${t('muro.nVeces', { n: a.veces })}</em></span>`).join('')
      : `<p class="ayuda">${t('muro.vacio')}</p>`;
  }
  /* Canciones de la semana, con «quiero oír eso». */
  const cc = $('muro-canciones');
  if (cc) {
    cc.innerHTML = (r.canciones || []).length
      ? r.canciones.map((c, i) => `
        <div class="fila muro-fila">
          <span class="muro-pos">${i + 1}</span>
          <img src="${portada(c)}" alt="">
          <div class="fila-info">
            <div class="fila-tit">${esc(c.titulo)}</div>
            <div class="fila-sub">${esc([c.artista, c.album].filter(Boolean).join(' · '))}</div>
          </div>
          <button class="mini muro-quiero" data-muro-cancion="${i}"
                  title="${esc(t('muro.quiero'))}">＋</button>
        </div>`).join('')
      : `<p class="ayuda">${t('muro.vacio')}</p>`;
    cc.querySelectorAll('[data-muro-cancion]').forEach(b => {
      b.onclick = async () => {
        const c = (r.canciones || [])[Number(b.dataset.muroCancion)];
        if (!c) return;
        await casaAnadir(c);
      };
    });
  }
  /* Géneros estrenados. */
  const cg = $('muro-generos');
  if (cg) {
    cg.innerHTML = (r.generos || []).length
      ? r.generos.map(g => `<span class="muro-genero">${esc(generoVisible(g.genero))}</span>`).join('')
      : `<p class="ayuda">${t('muro.vacio')}</p>`;
  }
}

const _bsTarjeta = $('exp-banda-sonora');
if (_bsTarjeta) _bsTarjeta.onclick = () => { irA('banda-sonora'); };

/* ---- SALTO DE DÉCADA: la música de una década que no tienes ----
   Idea de la cola de mejoras (09/12/2026). Se elige la década con botones
   y se busca lo de casa que encaja y lo de tus artistas de entonces. */
const DECADAS = [1970, 1980, 1990, 2000, 2010, 2020];
let saltoDecadaElegida = 0;      // 0 = ninguna todavía

function saltoDecadasPintar() {
  const caja = $('salto-decadas');
  if (!caja) return;
  caja.innerHTML = DECADAS.map(d => `
    <button class="mini${saltoDecadaElegida === d ? ' primario' : ''}"
            data-salto="${d}">${d}s</button>`).join('');
  caja.querySelectorAll('[data-salto]').forEach(b => {
    b.onclick = () => { saltoDecadaElegida = Number(b.dataset.salto); saltoDecada(); };
  });
}

async function saltoDecada() {
  const caja = $('salto-canciones');
  if (!caja) return;
  const decada = saltoDecadaElegida;
  if (!decada) {
    caja.innerHTML = `<p class="ayuda">${t('salto.elige')}</p>`;
    return;
  }
  saltoDecadasPintar();
  caja.innerHTML = `<p class="ayuda">${t('salto.buscando')}</p>`;
  let r;
  try { r = await api('/api/salto-decada?decada=' + decada); }
  catch (e) { r = null; }
  if (!r || !r.ok) { aviso(t('err.red'), true); return; }
  if (!r.canciones.length) {
    caja.innerHTML = `<p class="ayuda">${t('salto.nada', { decada: decada })}</p>`;
    return;
  }
  /* Las TRES primeras de la década, ya resueltas: el primer play no espera. */
  try { precargarPrimeras(r.canciones, 3); } catch (e) {}
  const deCasa = r.canciones.filter(c => !c.de_fuera).length;
  caja.innerHTML = (deCasa === 0
      ? `<p class="ayuda bs-de">${esc(t('salto.deFuera', { decada: decada, n: r.canciones.length }))}</p>`
      : `<p class="ayuda bs-de">${esc(t('salto.mezcla', { casa: deCasa, fuera: r.canciones.length - deCasa }))}</p>`)
    + r.canciones.map(c => `
    <div class="fila">
      <img src="${portada(c)}" alt="" ${FALLA_CARATULA}>
      <div class="fila-info">
        <div class="fila-tit">${esc(c.titulo)}</div>
        <div class="fila-sub">${esc([c.artista, c.album, c.anio && Number(c.anio) ? c.anio : ''].filter(Boolean).join(' · '))}</div>
        ${c.de_fuera ? `<div class="bs-fuera">${esc(c.de_exitos ? t('bs.exitos') : t('bs.fuera'))}</div>` : ''}
      </div>
      <span class="fila-play">›</span>
    </div>`).join('');
  caja.querySelectorAll('.fila').forEach((el, i) => {
    el.onclick = () => {
      estado.cola = r.canciones;
      estado.indice = i;
      notifListaActual = t('salto.de').replace('{decada}', decada + 's');
      sonarFicha(r.canciones[i]);
    };
  });
}

const _saltoTarjeta = $('exp-salto-decada');
if (_saltoTarjeta) _saltoTarjeta.onclick = () => {
  irA('salto-decada');
  saltoDecadasPintar();
  const caja = $('salto-canciones');
  if (caja) caja.innerHTML = `<p class="ayuda">${t('salto.elige')}</p>`;
};

/* «Sorpréndeme con una década»: elige una al azar y salta a ella.
   Es el mismo espíritu que el «Sorpréndeme» de las canciones, pero para
   épocas (Albert, 10/12/2026). */
function saltoSorprendeme() {
  const decada = DECADAS[Math.floor(Math.random() * DECADAS.length)];
  saltoDecadaElegida = decada;
  saltoDecadasPintar();
  aviso(t('salto.sorpresa').replace('{decada}', decada + 's'));
  saltoDecada();
}

const _saltoSorp = $('salto-sorpresa');
if (_saltoSorp) _saltoSorp.onclick = () => saltoSorprendeme();

const _casaRadioTarjeta = $('exp-casa-radio');
if (_casaRadioTarjeta) _casaRadioTarjeta.onclick = () => { irA('casa-radio'); };

async function casaCargar(avisar) {
  let r;
  try { r = await api('/api/casa-radio'); } catch (e) { r = null; }
  if (!r || !r.ok) {
    const caja = $('casa-cola');
    if (caja) caja.innerHTML = `<p class="ayuda">${t('err.red')}</p>`;
    return;
  }
  casaCola = r.cola || [];
  casaIndice = r.indice || 0;
  casaOyentes = r.oyentes || 0;
  casaVotos = r.votos || 0;
  casaUmbral = r.umbral || 1;
  casaEtapas = r.etapas || []; casaEtapa = r.etapa || null;
  casaEtapaSig = r.etapa_siguiente || null;
  casaEnlaceEquipo = r.enlace_equipo || '';
  casaPintar();
  if (avisar) aviso(t('casa.alDia'));
}

function casaPintar() {
  const actual = casaCola[casaIndice];
  const img = $('casa-ahora-portada');
  if (actual) {
    img.src = portada(actual);
    $('casa-ahora-titulo').textContent = actual.titulo || '';
    $('casa-ahora-artista').textContent = actual.artista || '';
    $('casa-ahora-meta').textContent =
      [casaOyentes === 1 ? t('casa.unOyente') : t('casa.nOyentes', { n: casaOyentes })].join(' · ');
    $('casa-ahora').hidden = false;
  } else {
    $('casa-ahora').hidden = true;
  }
  const cajaEt = $('casa-etapas');
  if (cajaEt) {
    cajaEt.innerHTML = casaEtapas.length ? casaEtapas.map(e => `
      <div class="fila"><span class="casa-pos">${esc(e.hora)}</span>
      <div class="fila-info"><div class="fila-tit">${esc(e.nombre)}</div>
      <div class="fila-sub">${esc(e.filtro || '')}</div></div>
      <button class="mini" data-etapa-quitar="${e.id}">✕</button></div>`).join('')
      : `<p class="ayuda">${t('casa.etapasVacio')}</p>`;
    cajaEt.querySelectorAll('[data-etapa-quitar]').forEach(b => {
      b.onclick = async () => {
        await api('/api/casa-radio', { accion: 'etapa-quitar', id: Number(b.dataset.etapaQuitar) });
        casaCargar();
      };
    });
  }
  const ahoraEt = $('casa-etapa-ahora');
  if (ahoraEt) ahoraEt.textContent = casaEtapa
    ? t('casa.etapaAhora', { nombre: casaEtapa.nombre,
        siguiente: casaEtapaSig ? casaEtapaSig.hora + ' ' + casaEtapaSig.nombre : '—' }) : '';
  const enlaceEt = $('casa-equipo-enlace');
  if (enlaceEt && casaEnlaceEquipo) enlaceEt.value = location.origin + casaEnlaceEquipo + '&lang=' + idioma();
  const caja = $('casa-cola');
  if (!caja) return;
  if (!casaCola.length) {
    caja.innerHTML = `<p class="ayuda">${t('casa.vacia')}</p>`;
    return;
  }
  caja.innerHTML = casaCola.map((c, i) => `
    <div class="fila casa-fila${i === casaIndice ? ' sonando' : ''}">
      <span class="casa-pos">${i + 1}</span>
      <img src="${portada(c)}" alt="">
      <div class="fila-info">
        <div class="fila-tit">${esc(c.titulo)}</div>
        <div class="fila-sub">${esc(c.artista || '')}</div>
      </div>
      ${i === casaIndice ? `<span class="casa-marca">${t('casa.ahora')}</span>` :
        `<button class="mini casa-quitar" data-casa-quitar="${i}"
                 title="${esc(t('casa.quitar'))}">✕</button>`}
    </div>`).join('');
  caja.querySelectorAll('[data-casa-quitar]').forEach(b => {
    b.onclick = async () => {
      await api('/api/casa-radio', { accion: 'quitar', pos: Number(b.dataset.casaQuitar) });
      casaCargar();
    };
  });
  casaVotosPintar();
}

/* El recuento de votos para saltar, bajo los botones. Sin votos no se molesta. */
function casaVotosPintar() {
  const p = $('casa-votos');
  if (!p) return;
  if (!casaVotos) { p.hidden = true; p.textContent = ''; return; }
  p.hidden = false;
  p.textContent = t('casa.voto', { v: casaVotos, n: casaUmbral });
}

/* Echar una canción a la cola de la casa. Se puede llamar desde el menú de
   cualquier canción. */
async function casaAnadir(cancion) {
  if (!cancion || !cancion.id) return;
  try {
    await api('/api/casa-radio', { accion: 'anadir', cancion: cancion.id });
  } catch (e) { aviso(t('err.red'), true); return; }
  aviso(t('casa.anadida').replace('{titulo}', cancion.titulo || ''));
}

const _casaOir = $('casa-oir');
if (_casaOir) _casaOir.onclick = async () => {
  const actual = casaCola[casaIndice];
  if (!actual) { aviso(t('casa.vacia'), true); return; }
  /* Se pone la cola ENTERA: quien le da a «oírlo ahora» se une a la radio de
     la casa, con su «siguiente canción» incluido. */
  estado.cola = casaCola.slice(casaIndice).concat(casaCola.slice(0, casaIndice));
  estado.indice = 0;
  colaOrigen = null;
  notifListaActual = t('casa.titulo');
  casaOyendo = true;              /* se mira la radio cada 15 s (abajo) */
  await sonarFicha(estado.cola[0]);
  pintarSiguiente();
  try { await api('/api/casa-radio', { accion: 'oyente' }); } catch (e) {}
  aviso(t('casa.unido'));
};

const _casaSig = $('casa-siguiente');
if (_casaSig) _casaSig.onclick = async () => {
  await api('/api/casa-radio', { accion: 'siguiente' });
  casaCargar();
  aviso(t('casa.pasada'));
};

/* VOTAR PARA SALTAR (2.2.29, de Prisma): quien está en la radio vota y con
   los votos de la MITAD de los oyentes la canción salta para todos. Nadie
   manda solo sobre la de todos. */
const _casaVotar = $('casa-votar');
if (_casaVotar) _casaVotar.onclick = async () => {
  let r = null;
  try { r = await api('/api/casa-radio', { accion: 'votar-saltar' }); }
  catch (e) { aviso(t('err.red'), true); return; }
  if (!r || !r.ok) {
    aviso(r && r.error === 'no hay nada sonando' ? t('casa.vacia')
                                                  : t('err.red'), true);
    return;
  }
  casaVotos = r.votos || 0;
  casaUmbral = r.umbral || 1;
  casaVotosPintar();
  if (r.saltar) { aviso(t('casa.saltando')); casaCargar(); }
  else aviso(t('casa.voto', { v: casaVotos, n: casaUmbral }));
};

/* La radio de la casa se mira cada 15 s mientras se esté oyendo: así el
   recuento de votos se ve sin tocar nada, se manda el latido (para que el
   número de oyentes sea cierto) y si ALGUIEN ha saltado la canción, aquí
   se salta también. */
setInterval(async () => {
  if (!casaOyendo) return;
  const antes = casaIndice;
  try { await api('/api/casa-radio', { accion: 'oyente' }); } catch (e) {}
  await casaCargar();
  const actual = casaCola[casaIndice];
  if (casaIndice !== antes && actual && (!sonandoAhora || sonandoAhora.id !== actual.id)) {
    await sonarFicha(actual);
    aviso(t('casa.saltando'));
  }
}, 15000);

const _casaComp = $('casa-compartir');
if (_casaComp) _casaComp.onclick = async () => {
  const texto = t('casa.textoCompartir').replace('{n}', String(casaCola.length));
  const enlace = location.origin + location.pathname + '?casa=1';
  try {
    if (navigator.share) {
      await navigator.share({ title: t('casa.titulo'), text: texto, url: enlace });
      return;
    }
  } catch (e) { /* se ha cancelado: no pasa nada */ }
  try {
    await navigator.clipboard.writeText(texto + ' ' + enlace);
    aviso(t('casa.enlaceCopiado'));
  } catch (e) { aviso(texto + ' ' + enlace); }
};

if ($('casa-etapa-anadir')) $('casa-etapa-anadir').onclick = async () => {
  const r = await api('/api/casa-radio', { accion: 'etapa-anadir',
    hora: $('casa-etapa-hora').value, nombre: $('casa-etapa-nombre').value,
    filtro: $('casa-etapa-filtro').value }).catch(() => null);
  if (!r || !r.ok) { aviso((r && r.clave && t(r.clave)) || t('casa.etapaInvalida'), true); return; }
  $('casa-etapa-nombre').value = ''; $('casa-etapa-filtro').value = '';
  casaCargar();
};
if ($('casa-equipo-copiar')) $('casa-equipo-copiar').onclick = async () => {
  try { await navigator.clipboard.writeText($('casa-equipo-enlace').value); } catch (e) {}
  aviso(t('casa.equipoCopiado'));
};
if ($('casa-equipo-rotar')) $('casa-equipo-rotar').onclick = async () => {
  const r = await api('/api/casa-radio', { accion: 'secreto-rotar' }).catch(() => null);
  if (r && r.ok) { casaEnlaceEquipo = r.enlace_equipo; casaPintar(); aviso(t('casa.equipoCambiado')); }
};

async function radCargarFavoritas() {
  try {
    const f = await api('/api/radios/favoritas');
    radFavoritas = new Set((f.favoritas || []).map(x => x.uuid));
    radFavDatos = f.favoritas || [];
  } catch (e) {
    radFavoritas = new Set();
  }
}

/* Guardar o quitar una emisora. El corazón se mueve YA, sin esperar al
   servidor: si falla, se vuelve a donde estaba y se avisa. */
async function radFavorita(uuid, boton) {
  if (!uuid) return;
  const emisora = {
    uuid: uuid,
    nombre: (boton.querySelector('b') || {}).textContent || '',
    logo: (boton.querySelector('img') || {}).getAttribute('src') || '',
    etiquetas: (boton.querySelector('em') || {}).textContent || '',
    codec: '',
    por_servidor: !!boton.querySelector('.rad-punto'),
  };
  const estaba = radFavoritas.has(uuid);
  if (estaba) radFavoritas.delete(uuid); else radFavoritas.add(uuid);
  radMarcarCorazones();
  aviso(t(estaba ? 'rad.quitada' : 'rad.guardada').replace('{nombre}', emisora.nombre));
  try {
    await api('/api/radios/favoritas', {
      accion: estaba ? 'quitar' : 'anadir',
      uuid: uuid,
      emisora: emisora,
    });
    if (estaba) {
      radFavDatos = radFavDatos.filter(x => x.uuid !== uuid);
    } else {
      radFavDatos = radFavDatos.concat([emisora]);
    }
    if (radCategoria === 'favoritas') radPintar();
  } catch (e) {
    if (estaba) radFavoritas.add(uuid); else radFavoritas.delete(uuid);
    radMarcarCorazones();
    aviso(t('err.red'), true);
  }
}

function radMarcarCorazones() {
  document.querySelectorAll('[data-rad-fav]').forEach(b => {
    const es = radFavoritas.has(b.dataset.radFav);
    b.classList.toggle('activo', es);
    b.setAttribute('aria-pressed', es ? 'true' : 'false');
  });
}

function radEscuchar(uuid, boton) {
  if (!uuid) return;
  /* Su propia pista de audio: si ya suena otra emisora, se para antes. */
  if (!radAudio) {
    radAudio = new Audio();
    /* OJO: sin crossOrigin. Poniéndolo, una emisora que no mande cabeceras CORS
       hace fallar la carga ENTERA (y nuestro paso de audio tampoco las manda).
     Para el análisis da igual: si el sonido es de otro dominio, el analizador
       recibe silencio y las barras no se mueven, pero la emisora suena. */
    radAudio.preload = 'none';
    /* Una emisora en directo no tiene «fin»: si la conexión se cae (pasa al
       rato: el servidor de la emisora cierra, o el móvil cambia de red), el
       <audio> se queda mudo sin decir nada. Aquí se reconecta solo. */
    radAudio.addEventListener('error', radReconectar);
    radAudio.addEventListener('stalled', radReconectar);
    radAudio.addEventListener('abort', radReconectar);
    /* Cuando vuelve a sonar, se le perdonan los cortes anteriores: si no, una
       emisora que se corta dos veces en dos horas acabaría dando por perdida
       la tercera aunque suene perfectamente. */
    radAudio.addEventListener('playing', () => { radReintentos = 0; });
  }
  if (radAudio && radAudio.dataset) delete radAudio.dataset.parado;
  radReintentos = 0;
  /* En el iPhone, sin esto el sistema puede suspender el sonido de la radio
     cuando se bloquea la pantalla. */
  try { if (navigator.audioSession) navigator.audioSession.type = 'playback'; }
  catch (e) {}
  const caja = $('rad-sonando');
  const nombre = (boton.querySelector('b') || {}).textContent || '';
  const etq = (boton.querySelector('em') || {}).textContent || '';
  /* Si la emisora va en https, se oye DIRECTA: no pasa por nuestro servidor,
     así que un fallo nuestro no la deja muda (Albert, 09/12/2026: «mira los
     errores»). Las que van sin candado pasan por el paso del servidor. */
  const ficha = radFichas[uuid] || {};
  const src = (ficha.url_directa || ('/api/radio/audio?u=' + encodeURIComponent(uuid)));
  try {
    radAudio.src = src;
    const p = radAudio.play();
    if (p && p.catch) p.catch(() => aviso(t('rad.noSuena'), true));
  } catch (e) {
    aviso(t('rad.noSuena'), true);
    return;
  }
  if (caja) {
    $('rad-sonando-nombre').textContent = nombre;
    $('rad-sonando-etiquetas').textContent = etq;
    caja.hidden = false;
  }
  /* La emisora que suena se marca, para saber dónde se está. */
  document.querySelectorAll('[data-rad]').forEach(b =>
    b.classList.toggle('sonando', b === boton));
  /* Cada 30 s se pregunta QUÉ suena en la emisora. El navegador no puede leer
   los metadatos que van dentro del audio entre dominios: los lee el servidor
   y nos los da con su portada. Si la emisora no los da, no se inventa nada. */
  /* Cada 30 s se pregunta QUÉ suena en la emisora. El navegador no puede
     leer los metadatos que van dentro del audio entre dominios: los lee el
     servidor y nos los da con su portada. Si no los da, no se inventa. */
  /* El logo de la emisora, para la pantalla de bloqueo y el coche: sin esto
     el sistema enseña el icono de la app (Albert, 09/12/2026: «no se ve la
     carátula en bloqueo de pantalla»). */
  const logoEmi = (radFichas[uuid] || {}).logo || '';
  radPublicarSesion(nombre, etq, logoEmi);
  aviso(t('rad.sonando').replace('{nombre}', nombre));
  radAhoraUltimo = '';
  radVigilar(true);
  radAhoraArrancar();
}

/* ---- RECONECTAR: una emisora en directo no debe quedarse muda ----
 * Si la conexión se cae (el servidor de la emisora cierra, el móvil cambia de
 * red, el sistema se queda sin memoria), el <audio> se para sin más. Se espera
 * un segundo y se vuelve a pedir la misma emisora. Sin avisar a gritos: si a la
 * tercera no hay manera, se dice. */
let radReintentos = 0;
let radUltimoAvance = -1;      /* último currentTime visto */
let radUltimoCambio = 0;       /* cuándo cambió por última vez (Date.now) */
let radUltimaReconexion = 0;   /* cuándo se reconectó por última vez */
let radVigilante = null;

/* Para depurar (y para quien venga detrás): el elemento de audio de la radio.
   Con él se puede comprobar si suena y simular una caída. */
window.radElemento = () => radAudio || null;

function radReconectar() {
  if (!radAudio || !radAudio.src) return;
  /* Si se ha parado a propósito (botón Parar), no se reconecta. */
  if (radAudio.dataset && radAudio.dataset.parado === '1') return;
  /* Candado: si hace menos de 5 s que se reconectó, es el MISMO corte
     protestando otra vez. Se espera a ver si con esa vale. */
  if (radUltimaReconexion && Date.now() - radUltimaReconexion < 5000) return;
  radUltimaReconexion = Date.now();
  radReintentos += 1;
  if (radReintentos > 3) {
    aviso(t('rad.seCorto'), true);
    radCerrarAudio();
    return;
  }
  aviso(t('rad.reconectando'));
  setTimeout(() => {
    if (!radAudio || !radAudio.src) return;
    const mismo = radAudio.src;
    radAudio.src = mismo;
    const p = radAudio.play();
    if (p && p.catch) p.catch(() => {});
    radUltimoCambio = Date.now();
  }, 1200);
}

/* Vigilante: aunque el <audio> no de error, una emisora puede quedarse
   colgada (el sonido no avanza). Si en 40 s no ha avanzado nada, se reconecta. */
function radVigilar(si) {
  if (radVigilante) { clearInterval(radVigilante); radVigilante = null; }
  if (!si) return;
  radUltimoAvance = -1;
  radUltimoCambio = Date.now();
  radReintentos = 0;
  radVigilante = setInterval(() => {
    if (!radAudio || radAudio.paused || !radAudio.src) return;
    const t = radAudio.currentTime;
    if (t !== radUltimoAvance) {
      /* El sonido avanza: todo va bien. */
      radUltimoAvance = t;
      radUltimoCambio = Date.now();
      return;
    }
    /* No avanza. Si lleva así 40 s, la emisora se ha quedado colgada. */
    if (Date.now() - radUltimoCambio > 40000) radReconectar();
  }, 5000);
}

let radAhoraReloj = null;

function radAhoraArrancar() {
  if (radAhoraReloj) return;
  radPreguntarAhora();
  radAhoraReloj = setInterval(radPreguntarAhora, 30000);
}

function radAhoraParar() {
  if (radAhoraReloj) { clearInterval(radAhoraReloj); radAhoraReloj = null; }
}

async function radPreguntarAhora() {
  const uuid = radDialUuid || (document.querySelector('.rad-emo.sonando') || {}).dataset;
  const U = radDialUuid || ((document.querySelector('.rad-emo.sonando') || {}).dataset || {}).rad;
  if (!U) return;
  let r;
  try { r = await api('/api/radio/ahora?u=' + encodeURIComponent(U)); }
  catch (e) { return; }
  if (!r || !r.ok || !r.hay) return;
  const texto = r.texto || '';
  if (!texto || texto === radAhoraUltimo) return;
  radAhoraUltimo = texto;
  radPintarAhora(r);
}

function radPintarAhora(r) {
  const etiquetasAhora = ((radFichas[radDialUuid] || {}).etiquetas || '');
  /* En la barra de «suena ahora»: debajo del nombre de la emisora. */
  const caja = $('rad-ahora');
  if (caja) {
    caja.innerHTML = r.portada
      ? `<img src="${esc(r.portada)}" alt="" onerror="this.remove()">
         <span class="rad-ahora-txt"><b>${esc(r.titulo || r.texto)}</b>
         <em>${esc(r.artista || '')}</em></span>`
      : `<span class="rad-ahora-txt"><b>${esc(r.texto)}</b></span>`;
    caja.hidden = false;
  }
  /* Y en el dial: la portada de lo que suena, si la conocemos. */
  /* La pantalla de bloqueo y el coche tambien se enteran: la portada de la
     CANCIÓN es más interesante que el logo de la emisora. */
  if (r.portada && 'mediaSession' in navigator) {
    try {
      navigator.mediaSession.metadata = new MediaMetadata({
        title: r.titulo || r.texto,
        artist: r.artista || t('rad.titulo'),
        album: etiquetasAhora || '',
        artwork: [{ src: r.portada, sizes: '512x512', type: 'image/jpeg' }],
      });
      navigator.mediaSession.playbackState = 'playing';
    } catch (e) { /* sin MediaSession no se puede: no es un fallo */ }
  }
  if ($('rad-dial') && !$('rad-dial').hidden && r.portada) {
    const img = $('rad-dial-logo');
    if (img) { img.onerror = null; img.src = r.portada; }
    $('rad-dial-fondo').style.backgroundImage = 'url("' + r.portada.replace(/"/g, '%22') + '")';
    if (r.titulo) $('rad-dial-nombre').textContent = r.titulo;
    if (r.artista) $('rad-dial-etq').textContent = r.artista;
    $('rad-dial-pista').textContent = t('rad.suenaAhora');
  }
}

let radAhoraUltimo = '';

/* Y se dice a la pantalla de bloqueo y al coche QUÉ suena. Sin esto, la
     radio se oía pero el sistema seguía enseñando la última canción de la
     biblioteca, con su carátula y su barra de progreso: parecía que la radio
     no estaba sonando (Albert, 09/12/2026). */

/* La radio en la pantalla de bloqueo, en Android Auto y en CarPlay. */
function radPublicarSesion(nombre, etq, logo) {
  if (!('mediaSession' in navigator)) return;
  try {
    navigator.mediaSession.metadata = new MediaMetadata({
      title: nombre,
      artist: t('rad.titulo'),
      album: etq,
      /* El logo de la emisora, si lo tiene: en el coche es lo que más se ve. */
      artwork: logo ? [{ src: logo, sizes: '512x512', type: 'image/png' }] : []
    });
    /* Una emisora en directo no tiene final: se dice el estado y ya. Si se
       pusiera una duración, la barra del coche avanzaría hacia un final que
       no existe. */
    navigator.mediaSession.playbackState = 'playing';
    try { navigator.mediaSession.setPositionState(null); } catch (e) {}
    navigator.mediaSession.setActionHandler('play', () => {
      if (radAudio) { const p = radAudio.play(); if (p && p.catch) p.catch(() => {}); }
    });
    navigator.mediaSession.setActionHandler('pause', () => {
      if (radAudio) radAudio.pause();
      try { navigator.mediaSession.playbackState = 'paused'; } catch (e) {}
    });
    /* «Parar» desde la pantalla de bloqueo: apaga la emisora y limpia para
       que no se quede un fantasma sonando (la incidencia del 29/11/2026). */
    try {
      navigator.mediaSession.setActionHandler('stop', () => radCerrarAudio());
    } catch (e) { /* navegadores viejos: no pasa nada */ }
    /* Una emisora no tiene siguiente/anterior ni ±10: se borran los
       handlers que dejara la última canción (y los ±10 por omisión de
       Chrome), para que el coche no enseñe botones que no hacen lo que
       dicen (Android Auto 01/01/2027). Y se anota como lo último
       publicado: al volver a una canción, el «playing» republica su
       metadata en vez de quedarse con la emisora. */
    ['previoustrack', 'nexttrack', 'seekbackward', 'seekforward', 'seekto']
      .forEach(n => {
        try { navigator.mediaSession.setActionHandler(n, null); } catch (e) {}
      });
    if (typeof publicarMediaSession === 'function') {
      publicarMediaSession._ultima = { clave: 'radio:' + nombre, estado: 'playing' };
    }
  } catch (e) { /* sin MediaSession no se puede enseñar: no es un fallo */ }
}

/* El botón que abre el dial con la emisora que suena (o con la primera). */
const _radDialPuerta = $('rad-abrir-dial');
if (_radDialPuerta) _radDialPuerta.onclick = async () => {
  /* Con las categorías cerradas no hay ningún .rad-emo en pantalla y el
     dial decía «no consigo hablar con el directorio» teniendo mil emisoras
     cargadas (auditoría 21/12/2026). La primera sale de los DATOS, no del
     DOM; y si aún no han llegado, se piden y se abre al llegar. */
  let uuid = radDialUuid
    || (document.querySelector('.rad-emo') || {}).dataset?.rad
    || (radFavDatos[0] && radFavDatos[0].uuid)
    || (radDatos && radDatos.categorias
        && radDatos.categorias.flatMap(c => c.emisoras)[0]?.uuid);
  if (!uuid) {
    await radCargar();
    uuid = radDatos && radDatos.categorias
      && radDatos.categorias.flatMap(c => c.emisoras)[0]?.uuid;
  }
  if (!uuid) { aviso(t('rad.sinEmisoras'), true); return; }
  radDialAbrir(uuid);
};

/* «Sorpréndeme con una radio»: una emisora que NO has escuchado. */
const _radSorpresa = $('rad-sorpresa');
if (_radSorpresa) _radSorpresa.onclick = async () => {
  let r;
  try { r = await api('/api/radios/sorpresa'); } catch (e) { r = null; }
  if (!r || !r.ok || !r.emisora) { aviso(t('rad.sinSorpresa'), true); return; }
  const e = r.emisora;
  aviso(t('rad.sorpresa').replace('{nombre}', e.nombre));
  radDialAbrir(e.uuid);
};

/* Cada vez que una emisora empieza a sonar se apunta: es lo que permite que
   «Sorpréndeme» enseñe una que no has oído. */
const _radOidaOriginal = radEscuchar;
radEscuchar = async function (uuid, boton) {
  await _radOidaOriginal(uuid, boton);
  try { await api('/api/radios/oida', { uuid: uuid }); } catch (e) {}
};

const _radParar = $('rad-parar');
if (_radParar) _radParar.onclick = () => { radCerrarAudio(); radCargar(); };

const _expSorp = $('exp-sorprendeme');
if (_expSorp) _expSorp.onclick = () => abrirSorprendeme();
const _expNov = $('exp-novedades');
if (_expNov) _expNov.onclick = () => { irA('novedades'); };

/* ============ EL TEU ANY EN 30 SEGONS ============
 * Albert (09/12/2026). El año contado en UNA pantalla: números grandes, el
 * artista que manda, la canción más repetida y un botón para compartirlo.
 *
 * No es el «año musical» (ese es la historia larga con sus tarjetas y su
 * confeti): este es el resumen rápido, el que se mira un martes cualquiera.
 * Y es HONESTO: los minutos son solo de las canciones que se acabaron. */
async function any30Pintar() {
  const caja = $('any30-caja');
  if (!caja) return;
  caja.innerHTML = `<p class="ayuda">${t('comun.buscando')}</p>`;
  let r = null;
  try { r = await api('/api/mi-any-30s', {}); } catch (e) { r = null; }
  if (!r || !r.ok) {
    caja.innerHTML = `<p class="ayuda">${t('err.red')}</p>`;
    return;
  }
  if (r.vacio || !r.datos) {
    caja.innerHTML = `<p class="ayuda">${t('any30.vacio', { anio: r.anio })}</p>`;
    return;
  }
  const d = r.datos;
  const anio = r.anio;
  /* Un número con su etiqueta. Si el número es 0, la tarjeta no se pone: una
     pantalla llena de ceros parece un error, no un resumen. */
  const tarjeta = (icono, clave, n, texto) => (n > 0 ? `
    <div class="any30-num">
      <span class="any30-num-ico" aria-hidden="true">${icono}</span>
      <b>${n}</b>
      <em>${esc(texto)}</em>
    </div>` : '');
  const partes = [];
  const artista = d.artista_top
    ? `<div class="any30-doble">
        <div>
          <em>${esc(t('any30.artistaTop'))}</em>
          <b>${esc(d.artista_top.nombre)}</b>
          <span>${esc(t('any30.veces', { n: d.artista_top.n }))}</span>
        </div>
      </div>`
    : '';
  const cancion = (d.cancion_top && d.cancion_top.titulo)
    ? `<div class="any30-cancion">
        <img src="${esc(d.cancion_top.portada) || SIN_CARATULA}" alt=""
             onerror="this.onerror=null;this.src='${SIN_CARATULA}'">
        <div>
          <em>${esc(t('any30.cancionTop'))}</em>
          <b>${esc(d.cancion_top.titulo)}</b>
          <span>${esc(d.cancion_top.artista)} ·
            ${esc(t('any30.veces', { n: d.cancion_top.veces }))}</span>
        </div>
      </div>`
    : '';
  if (artista) partes.push(artista);
  if (cancion) partes.push(cancion);
  partes.push('<div class="any30-nums">'
    + tarjeta('🎵', 'canciones', d.canciones, t('any30.canciones'))
    + tarjeta('▶️', 'empezadas', d.empezadas, t('any30.empezadas'))
    + tarjeta('✅', 'completas', d.completas, t('any30.completas'))
    + tarjeta('⏱️', 'minutos', d.minutos, t('any30.minutos'))
    + tarjeta('📅', 'dias', d.dias, t('any30.dias'))
    + tarjeta('🔥', 'racha', d.racha, t('any30.racha'))
    + tarjeta('📻', 'emisoras', d.emisoras, t('any30.emisoras'))
    + tarjeta('✨', 'nuevas', d.nuevas, t('any30.nuevas'))
    + tarjeta('🧳', 'nuevasFuera', d.nuevas_fuera, t('any30.nuevasFuera'))
    + tarjeta('♥', 'favoritos', d.favoritos, t('any30.favoritos'))
    + tarjeta('📋', 'listas', d.listas, t('any30.listas'))
    + '</div>');
  if (d.karaoke && d.karaoke.puntos) {
    partes.push(`<div class="any30-nums">${tarjeta('🎤', 'karaoke',
      d.karaoke.puntos, t('any30.karaoke'))}</div>`);
  }
  /* Lo que no se puede contar se dice, no se rellena con otra cosa. */
  partes.push(`<p class="ayuda">${t('any30.notaHonesta')}</p>`);
  partes.push(`<div class="any30-pie">
      <button class="primario" id="any30-compartir">${t('any30.compartir')}</button>
      <button class="mini" data-ir="resumen-musical">${t('any30.verResumen')}</button>
    </div>`);
  caja.innerHTML = partes.join('');
  const boton = $('any30-compartir');
  if (boton) boton.onclick = () => any30Compartir(r);
}

/* Compartir el resumen: un texto ya escrito, que es lo que funciona en
   cualquier móvil sin instalar nada. */
async function any30Compartir(r) {
  const d = (r && r.datos) || {};
  const artista = d.artista_top ? d.artista_top.nombre : '';
  const cancion = (d.cancion_top && d.cancion_top.titulo) || '';
  const lineas = [
    t('any30.compartirTitulo', { anio: r.anio }),
    '',
    t('any30.compartirCuerpo', {
      canciones: d.canciones || 0,
      minutos: d.minutos || 0,
      dias: d.dias || 0,
      artista: artista || '—',
      cancion: cancion || '—',
      emisoras: d.emisoras || 0,
    }),
  ];
  const texto = lineas.join('\n');
  try {
    await navigator.clipboard.writeText(texto);
    aviso(t('any30.copiado'));
  } catch (e) {
    /* Sin permiso de portapapeles: se selecciona el texto a mano, que nunca
       falla. */
    const caja = $('any30-caja');
    if (caja) {
      const trozo = document.createElement('p');
      trozo.className = 'any30-texto';
      trozo.textContent = texto;
      caja.appendChild(trozo);
      const rango = document.createRange();
      rango.selectNodeContents(trozo);
      const sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(rango);
    }
    aviso(t('any30.seleccionado'), true);
  }
}

const _expAny30 = $('exp-any30');
if (_expAny30) _expAny30.onclick = () => { irA('any-30s'); any30Pintar(); };

/* Las canciones de fuera vienen con su «origen» (comunidad, deezer,
   artistas): eso ES la razón por la que te las pongo. */
function normalizarSorp(c) {
  if (!c) return c;
  const razones = { comunidad: 'sorp.comunidad', deezer: 'sorp.deezer',
                    artistas: 'sorp.artistas' };
  const clave = razones[c.origen];
  const porque = clave
    ? { clave: clave, params: { artista: c.de_donde || c.artista || '' } }
    : (c.porque || null);
  return Object.assign({}, c, { porque: porque });
}
$('sorp-cerrar').onclick = () => { $('sorprendeme').hidden = true; };

/* «Echar a la radio de la casa»: desde el menú de cualquier canción. */
const _escCasa = $('esc-menu-casa');
if (_escCasa) _escCasa.onclick = async () => {
  cerrarMenuEscucha();
  const c = cancionSonando();
  if (!c) { aviso(t('ctx.sinCancion'), true); return; }
  await casaAnadir(c);
};

function mezclarPorTempo(canciones) {
  const lista = (canciones || []).filter(c => c && c.bpm);
  const sin = (canciones || []).filter(c => !c || !c.bpm);
  if (lista.length < 2) return (canciones || []).slice();
  // se empieza por el pulso más lento de la lista
  let mejorI = 0, mejorBpm = Infinity;
  lista.forEach((c, i) => {
    if ((c.bpm || 0) < mejorBpm) { mejorBpm = c.bpm; mejorI = i; }
  });
  const orden = [lista[mejorI]];
  const resto = lista.slice(0, mejorI).concat(lista.slice(mejorI + 1));
  while (resto.length) {
    const ultima = orden[orden.length - 1];
    let i = 0, d = Infinity;
    resto.forEach((c, k) => {
      const dd = Math.abs((c.bpm || 0) - (ultima.bpm || 0));
      if (dd < d) { d = dd; i = k; }
    });
    orden.push(resto.splice(i, 1)[0]);
  }
  return orden.concat(sin);      // las sin medir, al final como siempre
}

function ordenarPorTempo(cola) {
  if (!cola || cola.length < 2) return cola || [];
  const conBpm = cola.filter((c) => c.bpm);
  const sinBpm = cola.filter((c) => !c.bpm);
  if (conBpm.length < 2) return cola.slice();
  // se empieza por la que está sonando (o la primera), para no moverla
  const primera = cola[0];
  const orden = [primera];
  const resto = conBpm.filter((c) => c !== primera);
  while (resto.length) {
    const ultima = orden[orden.length - 1];
    let mejorI = 0;
    let mejorD = Infinity;
    for (let i = 0; i < resto.length; i++) {
      const d = Math.abs((resto[i].bpm || 0) - (ultima.bpm || 0));
      if (d < mejorD) { mejorD = d; mejorI = i; }
    }
    orden.push(resto.splice(mejorI, 1)[0]);
  }
  return orden.concat(sinBpm);
}

$('cola-por-tempo').onclick = () => {
  if (!estado.cola.length) return;
  const sonando = estado.cola[estado.indice];
  const nueva = ordenarPorTempo(estado.cola);
  estado.cola = nueva;
  // la que suena tiene que seguir sonando: se recoloca el índice
  estado.indice = sonando ? nueva.findIndex((c) => c.id === sonando.id) : -1;
  abrirCola();
  pintarSiguiente();
  aviso(t('cola.tempoHecho') || 'Cola ordenada por tempo', false);
};

function abrirCola() {
  const caja = $('cola-cuerpo');
  $('cola').hidden = false;
  /* El título dice de qué lista se trata. Sin esto la ventana se abría con un
     título genérico y no se entendía qué acababa de pasar. */
  const titulo = notifListaActual || t('cola.siguientes');
  const h2 = document.querySelector('#cola .caja-cab-tit h2');
  if (h2) h2.textContent = titulo;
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
        <div class="fila-sub">${dentro ? t(audio.paused ? 'cola.enPausa' : 'cola.siguiente') : t('cola.despues')} · ${esc(c.artista)}</div>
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
  moverCola(indice, destino);
}

function quitarDeCola(indice) {
  const r = quitarIndice(estado.cola, indice, estado.indice);
  estado.cola = r.cola;
  estado.indice = r.indice;
  abrirCola();
  pintarSiguiente();
}

/* En el reproductor se ve siempre qué canción viene después. */
function pintarSiguiente() {
  const el = $('p-siguiente-info');
  if (!el) return;
  const sig = estado.cola[estado.indice + 1];
  if (sig) {
    el.textContent = t('cola.despues') + ': ' + sig.titulo;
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

/* El importador general se engancha AQUÍ, a nivel alto: el botón vive en
   la pantalla de listas (junto al de crear). Si el enganche está dentro de
   abrirLista(), solo se activa al abrir una lista y el botón no responde
   (incidencia de Albert, 26/11). */
$('lista-importar-general').onclick = abrirImportarListas;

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
    return;   // sin esto, el map de abajo borraba el mensaje y la caja quedaba en blanco
  }
  /* La pantalla de listas muestra SOLO las listas. El importador se abre
     desde su propio botón, junto al de crear (lo pidió Albert el 26/11:
     «lo substituiría por mis listas»). */
  /* 5.0.17: la mateixa llista personalitzada creada en es/ca sortia
     duplicada («Lista personalizada 1» + «Llista personalitzada 1»):
     es mostra una sola, amb el nom en l'idioma actiu. No s'esborra res
     del servidor: només no es pinta el duplicat buit/equivalent. */
  const _normLista = (n) => String(n || '').toLowerCase()
    .replace(/lista personalizada|l\u006cista personalitzada/g, 'personal')
    .trim();
  const _vistas = new Set();
  const listasPintar = r.listas.filter(l => {
    const k = _normLista(l.nombre);
    if (!/^personal\s*\d*$/.test(k)) return true;
    if (_vistas.has(k)) return false;
    _vistas.add(k); return true;
  }).map(l => /^personal\s*\d*$/.test(_normLista(l.nombre))
    ? Object.assign({}, l, { nombre: t('listas.personalizada')
        + (String(l.nombre).match(/\d+/) ? ' ' + String(l.nombre).match(/\d+/)[0] : '') })
    : l);
  caja.innerHTML = listasPintar.map(l => {
    const mia = l.usuario_id === (usuario && usuario.id);
    return `<div class="fila lista-fila" data-lista="${l.id}">
      <div class="fila-info">
        <div class="fila-tit">${esc(l.nombre)}</div>
        <div class="fila-sub">${l.publica ? t('listas.publica') : (l.compartida ? t('listas.compartidaConmigo') : t('listas.privada'))}${l.n_canciones != null ? ' · ' + t('listas.cancionesN').replace('{n}', String(l.n_canciones)) : ''}${l.regla ? ' · ' + t('intel.seActualizaSola') : ''}${mia ? ' · ' + t('listas.mia') : ''}</div>
      </div>
      <div class="fila-acciones">
        <button class="mini" id="lista-expandir-${l.id}" data-lista="${l.id}" aria-label="${t('listas.verContenido')}">▼ ${t('listas.verContenido')}</button>
        <button class="mini" id="lista-reproducir-${l.id}" data-lista="${l.id}" data-i18n-title="ayuda.reproducirLista" title="${t('ayuda.reproducirLista')}">▶ ${t('listas.ponerLista')}</button>
        ${mia ? `<button class="mini" id="lista-renombrar-${l.id}" data-lista="${l.id}" data-i18n-title="listas.renombrar" title="${t('listas.renombrar')}" aria-label="${t('listas.renombrar')}">✎ ${t('listas.renombrar')}</button>
        <button class="mini peligro" id="lista-borrar-${l.id}" data-lista="${l.id}" data-i18n-title="listas.borrar" title="${t('listas.borrar')}" aria-label="${t('listas.borrar')}">🗑 ${t('listas.borrar')}</button>` : ''}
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

  /* Renombrar la lista desde su propia fila (lo pidió Albert el 28/11):
     antes solo se podía cambiar el nombre abriendo la lista entera. */
  caja.querySelectorAll('[id^="lista-renombrar-"]').forEach(btn => {
    btn.onclick = async (ev) => {
      ev.stopPropagation();
      const lid = btn.dataset.lista;
      const fila = btn.closest('.lista-fila');
      const actual = ((fila && fila.querySelector('.fila-tit')) || {}).textContent || '';
      const nombre = await pedirNombre(t('listas.phNombre'), actual);
      if (!nombre || nombre === actual) return;
      const r = await api('/api/lista-renombrar', { lista: lid, nombre: nombre })
        .catch(() => ({ ok: false }));
      if (!r || !r.ok) { aviso(t('err.red'), true); return; }
      aviso(t('est.guardado'));
      if (listaAbierta === lid) { listaAbierta = null; await abrirLista(lid); }
      pintarListas();
    };
  });

  /* Borrar la lista desde su propia fila (lo pidió Albert el 27/11: «falta el
     botón de eliminar lista, al lado»). Antes había que abrir la lista para
     llegar al botón de borrar. Con confirmación: borrar no se deshace. */
  caja.querySelectorAll('[id^="lista-borrar-"]').forEach(btn => {
    btn.onclick = async (ev) => {
      ev.stopPropagation();
      const listaId = btn.dataset.lista;
      const fila = btn.closest('.lista-fila');
      const nombre = ((fila && fila.querySelector('.fila-tit')) || {}).textContent || '';
      if (!window.confirm(t('listas.confirmarBorrada').replace('{n}', nombre))) return;
      const r = await api('/api/lista-borrar', { lista: listaId }).catch(() => null);
      if (!r || !r.ok) { aviso(t('err.red'), true); return; }
      aviso(t('listas.borrada'));
      if (listaAbierta === listaId) {
        listaAbierta = null;
        $('lista-detalle').hidden = true;
        $('listas-caja').hidden = false;
      }
      pintarListas(); pintarTodo();
    };
  });
}

// Función para reproducir una lista completa
/* La lista que se va a reproducir, mientras se elige el orden. */
let listaParaOrden = null;

/* Filtros del inicio 1.x. */
/* Los filtros llevan clave de traducción: estaban en español fijo y en un
   móvil en catalán se veía «Popular / Tendencias / Novedades» entre medias de
   textos catalanes. */
const X_FILTROS = [
  { id: 'todo',      clave: 'x.filtroTodo' },
  { id: 'popular',   clave: 'x.filtroPopular' },
  { id: 'tendencia', clave: 'x.filtroTendencia' },
  { id: 'novedad',   clave: 'x.filtroNovedad' },
];

let lava = null;                 /* el motor de la lava (modo disco 1.x) */
let lavaGL = null;               /* la lava de verdad (WebGL), si se puede */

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
  else if (orden === 'tempo') cola = mezclarPorTempo(canciones);
  estado.cola = cola;
  estado.indice = 0;
  await sonarFicha(cola[0]);
  aviso(r.lista && r.lista.nombre
    ? t('listas.reproduciendoLista') + ' · ' + r.lista.nombre
    : t('listas.reproduciendoLista'));
}

/* El botón ▶ de una lista la reproduce DIRECTAMENTE, en el orden en que está
   guardada. Antes abría siempre la ventana de «¿cómo quieres reproducir?», y
   para escuchar una lista había que pasar por ese diálogo cada vez (Albert,
   01/12/2026: «debería ponerse automático, solo pongo en cola con el botón si
   quiero un orden personalizado»).

   Elegir el orden es la EXCEPCIÓN, no el camino: se hace desde su propio botón
   en la lista abierta. */
async function reproducirLista(listaId) {
  let r;
  try {
    r = await api(`/api/lista?id=${encodeURIComponent(listaId)}`);
  } catch (e) { aviso(t('err.red'), true); return; }
  const canciones = r.canciones || [];
  if (!canciones.length) { aviso(t('listas.sinCanciones'), true); return; }
  estado.cola = canciones;
  estado.indice = 0;
  notifListaActual = (r.lista && r.lista.nombre) ? r.lista.nombre : '';
  /* Se recuerda la lista TAL CUAL era al empezar. Si algo la sustituye por
     el camino (una recomendación, un ajuste, la biblioteca entera), al dar
     al siguiente se vuelve a ella en vez de sonar cualquiera (Albert,
     05/12/2026). */
  colaOrigen = { nombre: notifListaActual, canciones: canciones.slice(),
                 indice: 0 };
  await sonarFicha(canciones[0]);
  pintarSiguiente();
  aviso((r.lista && r.lista.nombre
    ? t('listas.reproduciendoLista') + ' · ' + r.lista.nombre
    : t('listas.reproduciendoLista')));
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
    notifListaActual = (r.lista && r.lista.nombre) ? r.lista.nombre : '';
    /* También se recuerda la lista aquí: es la ruta de «abrir la lista y
       tocar una canción», la más usada, y sin este recuerdo el «siguiente»
       se volvía a perder (Albert, 05/12/2026). */
    colaOrigen = { nombre: notifListaActual, canciones: canciones.slice(),
                   indice: indiceEnLista };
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
  /* Las TRES primeras se resuelven ya, mientras se pinta la lista: así el
     primer play (lo normal: ▶ o la primera fila) no espera los ~6,5 s de
     YouTube (18/12/2026: «tarda en cargar la 1.ª canción»). */
  try { precargarPrimeras(canciones, 5); } catch (e) {}
  notifListaActual = l && l.nombre ? l.nombre : '';
  $('listas-caja').hidden = true;
  caja.hidden = false;
  caja.innerHTML = `
    <div class="lista-cab">
      <button class="mini" id="lista-volver">‹ ${t('comun.volver')}</button>
      <h3>${esc(l.nombre)}</h3>
      <span class="suave">${canciones.length} ${t('listas.canciones')} · ${l.publica ? t('listas.publica') : (l.compartida ? t('listas.compartidaConmigo') : t('listas.privada'))}${l.regla ? ' · ' + t('intel.seActualizaSola') : ''}</span>
    </div>
    ${r.puedoEditar ? `<div class="lista-acciones">
      <button class="mini" id="lista-anadir">+ ${t('listas.anadirCanciones')}</button>
      <button class="mini" id="lista-orden">${t('listas.elegirOrden')}</button>
      <button class="mini" id="lista-importar">${t('listas.importar')}</button>
      ${l.regla ? `<button class="mini primario" id="lista-actualizar">${t('intel.actualizar')}</button>` : ''}
      <button class="mini" id="lista-renombrar">${t('listas.renombrar')}</button>
      <button class="mini peligro" id="lista-borrar">${t('listas.borrar')}</button>
    </div>` : ''}
    <div class="lista-vista-toggle">
      <button class="toggle ${modoVista === 'iconos' ? 'activo' : ''}" data-lista-vista="iconos">${t('bib.iconos')}</button>
      <button class="toggle ${modoVista === 'lista' ? 'activo' : ''}" data-lista-vista="lista">${t('bib.lista')}</button>
      <button class="toggle ${modoVista === 'carrusel' ? 'activo' : ''}" data-lista-vista="carrusel">${t('bib.carrusel')}</button>
    </div>
    <div id="lista-canciones" class="${modoVista === 'lista' ? 'lista' : 'rejilla'}">
      ${canciones.length && modoVista !== 'carrusel'
        ? canciones.map(c => modoVista === 'lista' ? filaListaHTML(c)
                                                   : tarjetaListaHTML(c)).join('')
        : (canciones.length ? '' : `<div class="vacio">${t('listas.sinCanciones')}</div>`)}
    </div>`;
  if (canciones.length && modoVista === 'carrusel') {
    coverflowMontar($('lista-canciones'), canciones,
      (c) => reproducirDesdeLista(id, c.id));
  }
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
  if ($('lista-anadir')) $('lista-anadir').onclick = () => elegirCanciones(id);
  /* Elegir el orden es la EXCEPCIÓN (lo normal es que ▶ la reproduzca tal
     cual). Este botón abre la ventana del orden para esta lista. */
  if ($('lista-orden')) $('lista-orden').onclick = () => abrirOrdenLista(id);
  if ($('lista-importar')) $('lista-importar').onclick = () => abrirImportarALista(id);
  /* Las listas que se actualizan solas tienen su botón: la recalcule AHORA,
     no cuando toque (Albert, 04/12/2026: «listas inteligentes que se
     actualicen solas… esta tb YA»). */
  const btActualizar = $('lista-actualizar');
  if (btActualizar) {
    btActualizar.onclick = async () => {
      btActualizar.disabled = true;
      btActualizar.textContent = t('intel.actualizando');
      try {
        const r = await api('/api/lista-refrescar', { lista: id });
        if (!r || !r.ok) { aviso(t('intel.vacia'), true); return; }
        aviso(t('intel.actualizada').replace('{n}', r.total || 0));
        await abrirLista(id);
      } catch (e) { aviso(t('err.red'), true); }
      finally { btActualizar.disabled = false; }
    };
  }
  if ($('lista-borrar')) $('lista-borrar').onclick = async () => {
    // Borrar una lista no se deshace: se pregunta siempre con el nombre.
    if (!window.confirm(t('listas.confirmarBorrada').replace('{n}', l.nombre))) return;
    const r = await api('/api/lista-borrar', { lista: id }).catch(() => null);
    if (!r || !r.ok) { aviso(t('err.red'), true); return; }
    aviso(t('listas.borrada'));
    listaAbierta = null; caja.hidden = true; $('listas-caja').hidden = false;
    pintarListas();
  };
  if ($('lista-renombrar')) $('lista-renombrar').onclick = async () => {
    const nombre = await pedirNombre(t('listas.phNombre'), l.nombre);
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
  /* Las canciones que NO están en tu biblioteca (data-i=-1) se reproducen
     directamente desde la lista al hacer click en su tarjeta. */
  caja.querySelectorAll('[data-i="-1"]').forEach(el => {
    el.onclick = (ev) => {
      if (ev.target.closest('[data-quitar]')) return;
      reproducirDesdeLista(id, el.dataset.listaCancion);
    };
  });
  /* Botón ▶ de cada canción de la lista (se salta el click de la tarjeta). */
  caja.querySelectorAll('[data-play-lista]').forEach(b => {
    b.onclick = (ev) => {
      ev.stopPropagation();
      reproducirDesdeLista(id, b.dataset.playLista);
    };
  });
}

function tarjetaListaHTML(c) {
  const i = biblioteca.findIndex(x => x.id === c.id);
  return `<div class="tarjeta" data-i="${i}" data-lista-cancion="${c.id}">
    <img src="${portada(c)}" alt="" ${FALLA_CARATULA}>
    <div class="tarjeta-cuerpo">
      <div class="tarjeta-tit">${esc(c.titulo)}</div>
      <div class="tarjeta-sub">${esc(c.artista)}</div>
    </div>
    <button class="mini-cancion-play" data-play-lista="${c.id}" aria-label="${t('ayuda.reproducirCancion')}">▶</button>
    <button class="tarjeta-quitar" data-quitar="${c.id}" aria-label="${t('listas.quitar')}">✕</button>
  </div>`;
}

/* La misma canción en vista de lista (filas), para que la ventana de una
   lista respete la vista elegida en Biblioteca: iconos o lista. */
function filaListaHTML(c) {
  const i = biblioteca.findIndex(x => x.id === c.id);
  return `<div class="fila" data-i="${i}" data-lista-cancion="${c.id}">
    <img src="${portada(c)}" alt="" ${FALLA_CARATULA}>
    <div class="fila-info">
      <div class="fila-tit">${esc(c.titulo)}</div>
      <div class="fila-sub">${esc(c.artista)}</div>
    </div>
    <button class="mini-cancion-play" data-play-lista="${c.id}" aria-label="${t('ayuda.reproducirCancion')}">▶</button>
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

/* Lista inteligente: el servidor calcula las canciones con lo que esa cuenta
 * ha escuchado de verdad. La lista nace privada y luego es una lista normal. */
if ($('intel-criterio')) $('intel-criterio').onchange = () => {
  const caja = $('intel-reglas');
  if (caja) caja.hidden = $('intel-criterio').value !== 'reglas';
};
$('intel-crear').onclick = async () => {
  const info = $('intel-info');
  const boton = $('intel-crear');
  const criterio = $('intel-criterio').value;
  const nombre = $('intel-nombre').value.trim();
  boton.disabled = true;
  info.hidden = false;
  info.textContent = t('intel.preparando');
  try {
    const cuerpo = { criterio, nombre };
    if (criterio === 'reglas') {
      cuerpo.reglas = {
        genero: $('intel-genero').value, artista: $('intel-artista-regla').value,
        anio_desde: Number($('intel-anio-desde').value) || 0,
        anio_hasta: Number($('intel-anio-hasta').value) || 0,
        min_veces: Number($('intel-min-veces').value) || 0,
        sin_escuchar_dias: Number($('intel-sin-dias').value) || 0,
        solo_favoritas: $('intel-solo-fav').checked,
        orden: $('intel-orden').value
      };
    }
    const r = await api('/api/lista-inteligente', cuerpo);
    if (!r.ok) {
      info.textContent = t('intel.vacia');
      return;
    }
    $('intel-nombre').value = '';
    info.textContent = t('intel.hecha').replace('{n}', r.total);
    aviso(t('intel.hecha').replace('{n}', r.total));
    await pintarListas();
  } catch (e) {
    info.textContent = t('intel.vacia');
  } finally {
    boton.disabled = false;
  }
};

/* ================= BIBLIOTECA ================= */
async function cargarBiblioteca() {
  const r = await api('/api/biblioteca');
  biblioteca = r.canciones || [];
  favoritos = new Set();
  const f = await api('/api/favoritos');
  (f.ids || []).forEach(id => favoritos.add(id));
  /* «Favoritos» ya no está en la barra de abajo (no cabía): vive en la hoja
     del «+» y solo se muestra cuando hay alguno. Antes se ocultaba por CSS en
     pantallas estrechas, así que sin esta línea no habría forma de llegar a
     los favoritos desde el móvil. */
  if ($('mas-favoritos')) $('mas-favoritos').hidden = favoritos.size === 0;
}

/* ============ SEGUID ESCUCHANDO (historial) ============ */
let historial = [];          // lo último que se escuchó, con la posición

async function cargarHistorial() {
  try {
    historial = (await api('/api/historial')).canciones || [];
    /* Incidencia del 29/11/2026: al reabrir la app desde el minirreproductor
       del iPhone, la sesion multimedia arrancaba VACIA: se veian los botones
       pero ni el titulo ni la caratula. Se publica la ultima cancion oida
       (en pausa, porque no suena todavia) para que el reproductor del sistema
       la ensene. La caratula va por nuestro servidor (/api/caratula), asi que
       la direccion es nuestra y iOS no se va a otra app. */
    const ultima = historial.find(c => c.id);
    if (ultima) publicarMediaSession(ultima);
  } catch (e) {
    historial = [];
  }
}

/* mm:ss, para las marcas de "seguir desde". */
/* «hace 5 min», «hace 3 h», «ayer», «hace 4 d»: para las filas de la
   pantalla Tu música, donde la fecha entera no deja leer el resto. */
function haceCuanto(cuando) {
  if (!cuando) return '';
  const t = Date.parse(cuando.replace(' ', 'T') + (cuando.length === 19 ? '' : ''));
  if (!t || isNaN(t)) return String(cuando).slice(0, 10);
  const seg = Math.max(0, (Date.now() - t) / 1000);
  if (seg < 60) return 'ahora';
  const min = Math.floor(seg / 60);
  if (min < 60) return 'hace ' + min + ' min';
  const hor = Math.floor(min / 60);
  if (hor < 24) return 'hace ' + hor + ' h';
  const dias = Math.floor(hor / 24);
  if (dias === 1) return 'ayer';
  if (dias < 30) return 'hace ' + dias + ' d';
  return new Date(t).toLocaleDateString();
}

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
    <button class="tarjeta-fav ${fav ? 'on' : ''}" data-fav="${c.id}" aria-label="${t('nav.fav')}">♥</button>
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
    const sub = (l.compartida ? t('listas.compartidaConmigo') : t('listas.privada'))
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
    .then(() => {
      // La experiencia 1.x se intenta primero: si la cuenta tiene algo que
      // enseñar, manda ella; si no, se ve la vista clásica de siempre.
      pintarInicio1x().then(() => {
        pintarInicio();      // la clásica se mantiene al día por si se vuelve a ella
      });
      pintarBiblioteca(); pintarFavoritos(); pintarListas();
    });
}

function tarjetaHTML(c, i) {
  const fav = favoritos.has(c.id);
  return `<div class="tarjeta" data-i="${i}">
    <img src="${portada(c)}" alt="" ${FALLA_CARATULA}>
    <div class="tarjeta-cuerpo">
      <div class="tarjeta-tit">${esc(c.titulo)}</div>
      <div class="tarjeta-sub">${
        c.artista ? `<button class="enlace-ir" data-artista="${esc(c.artista)}"
            data-i18n-title="fichas.verArtista" title="${t('fichas.verArtista')}">${esc(c.artista)}</button>`
          : ''}</div>
    </div>
    <button class="tarjeta-fav ${fav ? 'on' : ''}" data-fav="${c.id}" aria-label="${t('nav.fav')}">♥</button>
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
      <div class="fila-sub">${
        c.artista ? `<button class="enlace-ir" data-artista="${esc(c.artista)}"
            data-i18n-title="fichas.verArtista" title="${t('fichas.verArtista')}">${esc(c.artista)}</button>` : ''
      }${
        c.album ? ` · <button class="enlace-ir" data-album="${esc(c.album)}"
            data-artista-album="${esc(c.artista || '')}"
            data-i18n-title="fichas.verAlbum" title="${t('fichas.verAlbum')}">${esc(c.album)}</button>`
          : ''}</div>
    </div>
    <button class="fila-fav ${fav ? 'on' : ''}" data-fav="${c.id}" aria-label="${t('nav.fav')}">♥</button>
    ${c.puedoQuitar ? `<button class="fila-quitar" data-quitar-bib="${c.id}" title="${t('bib.quitar')}" aria-label="${t('bib.quitar')}">✕</button>` : ''}
  </div>`;
}

/* ---- BUSCADOR DE LA BIBLIOTECA (Albert, 03/12/2026: «con 10 canciones
   bien, con 200 es inviable») ----
   Filtra sobre lo que YA está cargado en el aparato: ni gasta internet ni
   tarda nada. Busca por título, artista y álbum, sin distinguir mayúsculas
   ni acentos ni signos, así «rosalia» encuentra «ROSALÍA». */
let bibFiltro = "";

function _bibClave(texto) {
  return (texto || "")
    .toString().normalize("NFD").replace(/[\u0300-\u036f]/g, "")
    .toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
}

function bibCoincide(c, q) {
  if (!q) return true;
  const k = _bibClave(q);
  return _bibClave(c.titulo).includes(k) || _bibClave(c.artista).includes(k) ||
         _bibClave(c.album).includes(k);
}

function pintarBiblioteca() {
  const caja = $('biblioteca-lista');
  /* La marca de la pestaña activa se pinta ANTES de nada: «Descargas» es
     una vista temporera y, si se hiciera después de pintarla, el botón se
     quedaba sin marcar y no se sabía dónde se estaba. */
  const viendo = modoVista;
  document.querySelectorAll('.vistas-toggle .toggle[data-modo]').forEach(b =>
    b.classList.toggle('activo', !viendoDescargas && b.dataset.modo === viendo));
  if (viendoDescargas) { pintarDescargas(); return; }
  const fn = modoVista === 'lista' ? filaHTML : tarjetaHTML;
  caja.className = modoVista === 'lista' ? 'lista' : 'rejilla';
  /* El buscador atenúa la lista, pero NUNCA cambia los índices: cada
     canción guarda su sitio real en la biblioteca para que «reproducir»
     toque la que es. */
  const indices = [];
  biblioteca.forEach((c, i) => { if (bibCoincide(c, bibFiltro)) indices.push(i); });
  if (indices.length && modoVista === 'carrusel') {
    coverflowMontar(caja, indices.map(i => biblioteca[i]),
      (c, k) => reproducir(indices[k]));
  } else if (indices.length) {
    caja.innerHTML = indices.map(i => fn(biblioteca[i], i)).join('');
  } else if (bibFiltro) {
    const limpia = t('bib.sinResultado').replace('{q}', bibFiltro);
    caja.innerHTML = `<div class="vacio">${esc(limpia)}</div>`;
  } else {
    caja.innerHTML = `<div class="vacio">${t('est.vacio')}</div>`;
  }
  /* El botón de «ver todo» solo aparece cuando hay algo que quitar. */
  const limpiar = $('bib-buscar-limpiar');
  if (limpiar) limpiar.hidden = !bibFiltro;
  /* Las TRES primeras visibles, ya resueltas: pulsar una de arriba no espera
     a YouTube. Solo SIN filtro: al escribir se repinta a cada tecla y eso
     dispararía rondas de peticiones nuevas (18/12/2026). */
  if (!bibFiltro && indices.length) {
    try { precargarPrimeras(indices.slice(0, 3).map(i => biblioteca[i]), 3); }
    catch (e) {}
  }
  if (modoVista !== 'carrusel') enlazar(caja);
}

/* El campo de la biblioteca: filtra mientras se escribe. */
function bibBuscarEnlazar() {
  const campo = $('bib-buscar-campo');
  if (!campo) return;
  campo.addEventListener('input', () => {
    bibFiltro = campo.value;
    if (viendoDescargas) return;         // en descargas no se filtra
    pintarBiblioteca();
  });
  const limpiar = $('bib-buscar-limpiar');
  if (limpiar) limpiar.onclick = () => {
    bibFiltro = "";
    campo.value = "";
    campo.focus();
    pintarBiblioteca();
  };
}

function pintarFavoritos() {
  const lista = biblioteca.filter(c => favoritos.has(c.id));
  const caja = $('favoritos-lista');
  caja.className = modoVista === 'lista' ? 'lista' : 'rejilla';
  if (lista.length && modoVista === 'carrusel') {
    coverflowMontar(caja, lista, (c) => reproducir(biblioteca.indexOf(c)));
    return;
  }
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
      if (ev.target.closest('[data-play-lista]')) return;
      /* Si la tarjeta trae data-seg, es de "seguid escuchando": se
       * reanuda por donde se dejó la canción. */
      const opciones = el.dataset.seg !== undefined
        ? { reanudar: Number(el.dataset.seg) } : undefined;
      reproducir(parseInt(el.dataset.i, 10), opciones);
    };
  });

  /* El botón «+ Lista» de las tarjetas (biblioteca y resultados): abre el menú de
     «añadir a lista». Este bloque se perdió con el arreglo de las llaves
     (19/12/2026) y las ≡ quedaron muertas: al tocar, el click se iba a la
     tarjeta y ponía la canción a sonar. Se RESTAURA tal cual era, con la
     mejora de guardar la ficha si no está en la biblioteca. */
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
      anadirCancionALista(c);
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
/* 12 por página: enseñar 20 de golpe hace una pared de carátulas y cuesta
   leer lo que se busca. Con «Ver más» se hojea el resto. */
const POR_PAGINA = 12;
let resultadosBusqueda = [];
let paginaBusqueda = 1;

function selectorVistaHTML() {
  return '<div class="vistas-toggle cf-selector">'
    + ['iconos','lista','carrusel'].map(m =>
        '<button class="toggle' + (modoVista === m ? ' activo' : '')
        + '" data-vista-busqueda="' + m + '">' + t('bib.' + m) + '</button>'
      ).join('') + '</div>';
}
function enlazarSelectorBusqueda(caja, repintar) {
  caja.querySelectorAll('[data-vista-busqueda]').forEach(b => {
    b.onclick = () => {
      modoVista = b.dataset.vistaBusqueda;
      try { localStorage.setItem('soundds.vista', modoVista); } catch (e) {}
      if (usuario) {
        usuario.pref = Object.assign({}, usuario.pref, { vista: modoVista });
        api('/api/preferencias', { pref: { vista: modoVista } }).catch(() => {});
      }
      pintarPaginaBusqueda(); pintarBiblioteca(); pintarFavoritos();
      if (repintar) repintar();
    };
  });
}
function filaBusquedaHTML(c) {
  const deCasa = c.fuente === 'local';
  return `<div class="fila resultado ${deCasa ? '' : 'remoto'}" data-res='${esc(JSON.stringify(c))}'>
    <img src="${portada(c)}" alt="" ${FALLA_CARATULA}>
    <div class="fila-info"><div class="fila-tit">${esc(c.titulo)}</div>
    <div class="fila-sub">${esc(c.artista)}</div></div>
    ${deCasa ? '' : `<button class="mini guardar" data-guardar="1" title="${t('ayuda.guardarFicha')}">${t('buscar.guardar')}</button>`}
    <button class="mini lista anadir-lista" data-lista="1" title="${t('ayuda.anadirALista')}" aria-label="${t('listas.anadirA')}">${t('buscar.anadirListaCorto')}</button>
  </div>`;
}
function pintarPaginaBusqueda() {
  const caja = $('resultados');
  const hasta = paginaBusqueda * POR_PAGINA;
  const trozo = resultadosBusqueda.slice(0, hasta);
  if (modoVista === 'carrusel' && trozo.length) {
    caja.className = '';
    caja.innerHTML = selectorVistaHTML() + '<div id="resultados-cf"></div>'
      + `<p class="credito-fuentes">${t('buscar.credito')}</p>`
      + (resultadosBusqueda.length > hasta
          ? `<button class="mini ancho" id="ver-mas-resultados">${t('buscar.verMas')} (${resultadosBusqueda.length - hasta})</button>` : '');
    enlazarSelectorBusqueda(caja);
    /* «+ Llista» a cada resultado también en carrusel: va en la central,
       que es la que se está mirando, con su ficha en data-res. */
    coverflowMontar($('resultados-cf'), trozo,
      (c) => oirResultado(c, caja, resultadosBusqueda),
      (c) => `<span data-res='${esc(JSON.stringify(c))}'>`
        + (c.fuente === 'local' ? ''
           : `<button class="mini guardar" data-guardar="1" title="${t('ayuda.guardarFicha')}">${t('buscar.guardar')}</button> `)
        + `<button class="mini lista anadir-lista" data-lista="1" title="${t('ayuda.anadirALista')}" aria-label="${t('listas.anadirA')}">${t('buscar.anadirListaCorto')}</button></span>`);
    const b = $('ver-mas-resultados');
    if (b) b.onclick = () => { paginaBusqueda++; pintarPaginaBusqueda(); };
    return;
  }
  caja.className = '';
  caja.innerHTML = selectorVistaHTML()
    + '<div class="' + (modoVista === 'lista' ? 'lista' : 'rejilla') + '">'
    + trozo.map(c => modoVista === 'lista' ? filaBusquedaHTML(c)
                                           : tarjetaBusquedaHTML(c)).join('')
    + '</div>'
    + `<p class="credito-fuentes">${t('buscar.credito')}</p>`
    + (resultadosBusqueda.length > hasta
        ? `<button class="mini ancho" id="ver-mas-resultados">`
          + `${t('buscar.verMas')} (${resultadosBusqueda.length - hasta})`
          + `</button>`
        : '');
  enlazar(caja);
  enlazarSelectorBusqueda(caja);
  const b = $('ver-mas-resultados');
  if (b) b.onclick = () => {
    paginaBusqueda++;
    pintarPaginaBusqueda();
  };
}

async function buscar(q, numero) {
  const caja = $('resultados');
  const txt = (q || '').trim();
  /* 5.0.17: cercant, vista neta: fora vibracions/gent/panells de sota. */
  const vistaBuscar = document.querySelector('[data-vista="buscar"]');
  if (vistaBuscar) vistaBuscar.classList.toggle('buscando', txt.length >= 2);
  /* Si mientras llegaba la respuesta se escribió otra cosa, esta ya no
     cuenta: se tira y no se pinta encima de lo nuevo. */
  if (numero !== undefined && numero !== _buscaN) return;
  if (txt.length < 2) {
    caja.innerHTML = `<div class="vacio">${t('buscar.pista')}</div>`;
    return;
  }
  caja.className = 'rejilla';
  caja.innerHTML = `<div class="vacio">${t('buscar.buscando')}</div>`;
  /* Se recuerda la última consulta: al cambiar de idioma hay que repintar
     estos resultados, que están hechos con texto del idioma anterior. */
  ultimaBusqueda = txt;
  let r;
  try {
    r = await api('/api/buscar', { texto: txt });
  } catch (e) {
    caja.innerHTML = `<div class="vacio">${t('err.red')}</div>`;
    return;
  }
  if (numero !== undefined && numero !== _buscaN) return;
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
  resultadosBusqueda = filtrarExplicitas(r.resultados);
  paginaBusqueda = 1;
  pintarPaginaBusqueda();
  /* Las TRES primeras, ya resueltas: quien las pinta y pulsa la primera no
     espera a YouTube (18/12/2026). */
  try { precargarPrimeras(resultadosBusqueda, 3); } catch (e) {}
}

/* Oír un resultado de búsqueda SIN guardarlo y SIN descargarlo. Los
 * resultados visibles hacen de cola, así que siguiente y anterior recorren
 * la búsqueda en lugar de la biblioteca. */
/* Posición de una ficha en una lista pintada: la ficha tocada y las de la
   lista salen de JSON.parse distintos, así que indexOf (identidad) siempre
   daba -1 y la cola arrancaba en la primera: en «Les 10 d'avui» la
   siguiente no era la de la lista (Albert, 24/12/2026). Se casa por id,
   o por referencia, o por título+artista. */
function indiceEnLista(lista, ficha) {
  if (!ficha) return -1;
  let i = lista.indexOf(ficha);
  if (i >= 0) return i;
  if (ficha.id) {
    i = lista.findIndex(c => c && c.id === ficha.id);
    if (i >= 0) return i;
  }
  const ref = ficha.referencia || ficha.id_externo;
  if (ref) {
    i = lista.findIndex(c => c && (c.referencia || c.id_externo) === ref);
    if (i >= 0) return i;
  }
  return lista.findIndex(c => c && c.titulo === ficha.titulo
    && (c.artista || '') === (ficha.artista || ''));
}

async function oirResultado(ficha, caja, listaPrevia) {
  if (ficha.fuente === 'local') {
    const i = biblioteca.findIndex(x => x.id === ficha.id);
    if (i >= 0) { estado.cola = biblioteca.slice(); reproducir(i); return; }
  }
  /* listaPrevia: la búsqueda del Inicio (23/12/2026) pinta sus resultados
     allí mismo y pasa la lista en la mano, sin depender del DOM de la
     pestaña Buscar. */
  const lista = (listaPrevia && listaPrevia.length) ? listaPrevia.slice()
    : [...caja.querySelectorAll('[data-res]')].map(el => {
        try { return JSON.parse(el.dataset.res); } catch (e) { return null; }
      }).filter(Boolean);
  /* Si la canción es de una fuente que solo deja 30 segundos (el top de
     Deezer, por ejemplo), se busca la versión ENTERA antes de sonar: es lo
     que Albert pidió. La cola se queda con la original resuelta para que
     «siguiente» siga llevando a la versión larga. */
  if (ficha && ficha.fuente && ficha.fuente !== 'youtube' && ficha.fuente !== 'local') {
    try {
      const r = await api('/api/musica/entera', {
        artista: ficha.artista || '', titulo: ficha.titulo || '',
        duracion: ficha.duracion || 0
      });
      if (r.ok && r.cancion) {
        const entera = r.cancion;
        const i = indiceEnLista(lista, ficha);
        if (i >= 0) lista[i] = entera;
        ficha = entera;
      }
    } catch (e) { /* si no se encuentra, suena lo que haya: se avisa */ }
  }
  estado.cola = lista;
  estado.indice = Math.max(0, indiceEnLista(lista, ficha));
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
      ? `<button class="tarjeta-fav ${fav ? 'on' : ''}" data-fav="${c.id}" aria-label="${t('nav.fav')}">♥</button>
         <button class="mini lista anadir-lista" data-lista="1" data-i18n-title="ayuda.anadirALista" title="${t('ayuda.anadirALista')}" aria-label="${t('listas.anadirA')}">${t('buscar.anadirListaCorto')}</button>`
      : `<button class="mini guardar" data-guardar="1" data-i18n-title="ayuda.guardarFicha" title="${t('ayuda.guardarFicha')}">${t('buscar.guardar')}</button>
         <button class="mini lista anadir-lista" data-lista="1" data-i18n-title="ayuda.anadirALista" title="${t('ayuda.anadirALista')}" aria-label="${t('listas.anadirA')}">${t('buscar.anadirListaCorto')}</button>`}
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
  mediaSession: false,   /* la MediaSession la lleva app.js, un solo dueño */
  onStateChange: () => actualizarBotonPlay(),
  onTrackEnded: () => siguienteAutomatico(),
  onError: (e) => falloDeAudio(e)
});

/* Interrupción del sistema (llamada en el coche, 31/12/2026): Albert
   escuchaba música en CarPlay, le llamaban y la música NO paraba; la
   paraba a mano y al colgar tenía que darle al play otra vez. Dos
   causas: nadie escuchaba la interrupción (audioSession/AudioContext
   «interrupted», ni la pausa que impone el sistema), y la vigía de
   cobertura resucitaba la canción pausada a los ~8 s, encima de la
   llamada. Ahora: interrupción = pausa automática SIN perder la
   intención de sonar, ninguna vigía resucita mientras dure, y al
   volver la sesión a «active» se reanuda sola donde iba. La pausa a
   mano (pausarYGuardar) sigue mandando: cancela la reanudación. */
let _interrupcionSistema = false;  /* llamada/otra app nos quitó el audio */
let _pausaNuestraEn = 0;           /* cuándo pausamos NOSOTROS (no el sistema) */
let _ctxEstuvoInterrumpido = false; /* un AudioContext llegó a «interrupted» */
function pausaNuestra() {
  _pausaNuestraEn = Date.now();
  try { audio.pause(); } catch (e) {}
}

/* Cuando el audio falla, se reintenta la canción: la fuente (YouTube, Deezer)
   rechaza peticiones sueltas de vez en cuando y la dirección conseguida ya no
   vale. Antes nos quedábamos en silencio con «Error de audio: The operation is
   not supported.» y la canción no sonaba (incidencia del 29/11/2026). */
let _reintentosAudio = 0;
let _saltosPorError = 0;   /* saltos seguidos por error: tope, sin bucle (21/12/2026) */
/* Lo que se está RESOLVIENDO ahora mismo, para poder seguir cuando la
   pantalla estaba bloqueada. Con el móvil bloqueado iOS suspende los
   temporizadores y la red de la app: la petición de la siguiente canción se
   quedaba parada hasta desbloquear, y en la pantalla de bloqueo no quedaba
   nada que mostrar («Sin contenido»). */
let _resolviendo = null;          // {ficha, opciones, quedaba}
/* ESPERA SIN COBERTURA (23/12/2026): la siguiente canción no se puede
   cargar porque no hay red. Nada de fingir reproducción (tiempo y barra
   corriendo en silencio, como le pasaba a Albert al salir de casa): se
   enseña la canción, el tiempo queda parado en 0:00 (o donde se cortó),
   el sistema la ve en pausa y se reintenta solo al volver la cobertura
   (evento online + reintentos con espera), sin tirar atrás a mano. */
let _esperaRed = null;            // {ficha, opciones, intentos, timer}
function salirEsperaRed() {
  if (_esperaRed && _esperaRed.timer) clearTimeout(_esperaRed.timer);
  _esperaRed = null;
  avisoLargoCerrar();
}
function programarReintentoRed() {
  if (!_esperaRed) return;
  clearTimeout(_esperaRed.timer);
  _esperaRed.timer = setTimeout(reintentarEsperaRed,
    esperaRedSegundos(_esperaRed.intentos) * 1000);
}
function reintentarEsperaRed() {
  if (!_esperaRed) return;
  if (typeof navigator !== 'undefined' && navigator.onLine === false) {
    _esperaRed.intentos++;
    programarReintentoRed();
    return;
  }
  const { ficha, opciones } = _esperaRed;
  _esperaRed.intentos++;
  sonarFicha(ficha, Object.assign({}, opciones,
    { reintento: true, desdeEspera: true }));
}
function entrarEsperaRed(ficha, opciones) {
  if (!ficha) return;
  const intentos = (_esperaRed && _esperaRed.ficha
    && _esperaRed.ficha.id === ficha.id) ? _esperaRed.intentos : 0;
  if (_esperaRed && _esperaRed.timer) clearTimeout(_esperaRed.timer);
  _esperaRed = { ficha, opciones: opciones || {}, intentos, timer: null };
  _quiereSonar = true;
  _resolviendo = null;
  pararSonido();                 /* el reloj no corre en silencio */
  sonandoAhora = ficha;
  pintarPlayer(ficha);
  pintarPlayerVaciaTiempos();
  const pos = (opciones && opciones.reanudar) || 0;
  if (pos > 0) {
    const txt = fmtTiempo(pos) + ' / '
      + (ficha.duracion ? fmtTiempo(ficha.duracion) : '0:00');
    if ($('p-tiempo')) $('p-tiempo').textContent = txt;
    if ($('esc-tiempo')) $('esc-tiempo').textContent = txt;
  }
  actualizarBotonPlay();
  avisoLargo(t('esc.esperandoCobertura'));
  publicarMediaSession(ficha, 'paused');   /* el sistema: en pausa, verdad */
  programarReintentoRed();
}
let _primeraResolucion = true;
let _origenSonando = '';  /* 'memoria'|'descarga'|'red': de dónde suena */
let _sonarGen = 0;   /* generación de sonarFicha: solo la última manda */    // ¿aún no se ha sonado nada en la sesión?
let _resolverOtraVez = null;      // forma de volver a intentarlo

function falloDeAudio(e) {
  const nombre = (e && e.name) || '';
  const corto = ((e && e.message) || String(e || '')).slice(0, 90);
  console.warn('[SoundDS] fallo de audio:', nombre, corto);
  /* AbortError es nuestro propio «cambia de canción»: no es un fallo. */
  if (nombre === 'AbortError') return;
  /* El navegador (iPhone) no deja arrancar el audio sin un toque: NO se
     reintenta (reintentar daría el mismo portazo) — se avisa y se espera a
     que se pulse ▶, que eso sí es un gesto del usuario. */
  if (nombre === 'NotAllowedError') {
    aviso(t('esc.pulsaPlay'), true);
    reportarFallo('not-allowed', corto, sonandoAhora);
    return;
  }
  reportarFallo('audio', nombre + ': ' + corto, sonandoAhora);
  const c = sonandoAhora || cancionSonando();
  /* Sin cobertura no se salta a la siguiente ni se finge: se espera a que
     vuelva la red y la canción arranca sola (23/12/2026). */
  if (c && esFalloDeRed(e)) {
    /* Si la que viene ya está entera en el aparato, la música no para:
       se pasa a ella en vez de esperar cobertura (24/12/2026). */
    const entera = siguienteEnteraEnAparato();
    if (entera && estado.repeticion !== 'una') { mover(entera.indice); return; }
    entrarEsperaRed(c, { reanudar: audio.currentTime || 0 });
    return;
  }
  if (c && (_origenSonando === 'memoria' || _origenSonando === 'descarga'
            || _origenSonando === 'precarga')
      && _reintentosAudio < 1) {
    /* La copia del aparato no suena (p. ej. MP4 fragmentado de YouTube en
       blob: Safari da NotSupportedError y el tiempo corría en silencio,
       «Viva la Vida» 29/12/2026). Fuera la copia y a resolver de red SIN
       pasar otra vez por la memoria: antes el reintento caía en el mismo
       blob muerto y acababa saltando a otra canción. */
    _reintentosAudio++;
    const eraMemoria = _origenSonando === 'memoria';
    const eraDescarga = _origenSonando === 'descarga';
    _origenSonando = '';
    aviso(t('esc.reintentando'), true);
    const donde = audio.currentTime || 0;
    const idFallo = c.id;
    (async () => {
      try {
        if (eraMemoria) await offline.borrarMemoria(c);
        else if (eraDescarga) await offline.borrarDescarga(offline.claveDescarga(c));
      } catch (e) {}
      if (!sonandoAhora || sonandoAhora.id !== idFallo) return;
      const p = sonarFicha(c, { reintento: true, forzar: true, sinMemoria: true });
      if (p && p.then) p.then(ok => { if (ok && donde > 2) reanudarEn(donde); });
    })();
    return;
  }
  if (c && c.fuente && !c.archivo && _reintentosAudio < 1) {
    _reintentosAudio++;
    precarga = null;                 // la dirección guardada ya no vale
    if (c) precargas.delete(c.id);   // y la preparada para ESTA canción
    aviso(t('esc.reintentando'), true);
    /* Por dónde iba: si la dirección recién resuelta falla a mitad de
       canción (típico en la primera resolución de YouTube), el reintento
       NO debe empezar de cero (Albert, 18/12/2026: «a los 3 segundos se
       para y vuelve a empezar»). Se reanuda en el mismo punto, sin
       mínimo: el corte llega justo a los 3 s. */
    const donde = audio.currentTime || 0;
    _resolverOtraVez = () => {
      const p = sonarFicha(c, { reintento: true, forzar: true });
      if (p && p.then) p.then(ok => { if (ok && donde) reanudarEn(donde); });
    };
    const idFallo = c.id;
    setTimeout(() => {
      const f = _resolverOtraVez;
      _resolverOtraVez = null;
      /* Si ya se cambió de canción, este reintento es de otra época:
         ejecutarlo resucitaba la anterior y rompía la cadena (29/12/2026). */
      if (f && sonandoAhora && sonandoAhora.id === idFallo) f();
    }, 800);
    return;
  }
  _reintentosAudio = 0;
  /* Sin recuperación posible (fichero propio roto, o el reintento ya falló):
     NO quedarse en pausa con el título/tiempo de otra canción (auditoría
     21/12/2026: «—», 1:07 heredado y la cola diciendo «Sonant ara»). Se
     salta a la siguiente de la cola, con tope de saltos seguidos; si no hay
     siguiente o se llega al tope, parada coherente: título real, 0:00 y ▶. */
  /* Nunca el error crudo del navegador en inglés («The operation is not
     supported», Albert 22/12/2026): aviso claro en su idioma. El detalle
     técnico ya va en reportarFallo, que es donde sirve. */
  aviso(t('err.noSuena'), true);
  _quiereSonar = false;
  const haySiguiente = estado.cola && estado.indice >= 0
    && estado.indice + 1 < estado.cola.length;
  if (haySiguiente && _saltosPorError < 3) {
    _saltosPorError++;
    mover(estado.indice + 1);
    return;
  }
  _saltosPorError = 0;
  if (c) pintarPlayer(c);
  pintarPlayerVaciaTiempos();
  actualizarBotonPlay();
}

function reproducir(i, opciones) {
  if (enMuestras()) pararMuestras();
  if (i < 0 || i >= biblioteca.length) return;
  _reintentosAudio = 0;           // canción nueva: reintentos desde cero
  _saltosPorError = 0;
  _reintentosRedSeguidos = 0;     // y la vigía de cobertura también empieza de cero
  const c = biblioteca[i];
  /* La canción que suena, apuntada aquí también: este camino (canciones con
     audio propio) no pasa por sonarFicha y el disco y la tarjeta de «Suena
     ahora» se quedaban con la canción anterior. */
  sonandoAhora = c;
  callejonAnotar(c);          // para el callejón sin salida
  /* Este camino NO pasa por sonarFicha (las canciones con audio propio van
     directas al reproductor), así que el tempo se mide aquí también: si no,
     solo se medía al abrir la vista de escucha y el modo mix no tenía datos
     de las canciones que se escuchan de verdad. */
  if (modoMix) tempoMedirSiCabe(c, true);    // suave: sin encender el grafo
  /* Se va a la biblioteca a propósito: la lista recordada ya no manda. */
  colaOrigen = null;
  fundidoReset();   /* la nueva nunca hereda el fundido */
  /* Si esta canción ya está en la cola que suena (una lista, una búsqueda),
     la cola se RESPETA y solo cambia el índice. Antes se sustituía por la
     biblioteca entera y una lista se convertía sin avisar en el catálogo
     completo: al acabar la canción sonaba CUALQUIERA, no la siguiente de la
     lista (Albert, 05/12/2026). */
  if (estado.cola !== biblioteca && estado.cola && estado.cola.length) {
    const j = estado.cola.findIndex(x => (x.id && x.id === c.id) || x === c);
    if (j >= 0) { estado.indice = j; }
    else { estado.cola = biblioteca.slice(); estado.indice = i; }
  } else {
    estado.cola = biblioteca.slice();
    estado.indice = i;
  }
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
  _quiereSonar = true;   /* como en sonarFicha: la vigía puede resucitarla */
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
  _pausaNuestraEn = Date.now();
  try { player.pause(); } catch (e) {}
  try { pausaNuestra(); } catch (e) {}
}

/* Volver a mostrar la canción anterior cuando la nueva no ha podido sonar. */
function volverAPrevia(previa) {
  if (!previa) return;
  _resolviendo = null;
  avisoLargoCerrar();   // falló la resolución: fuera el «Espera…»
  sonando = previa;
  pintarPlayer(previa);
  actualizarBotonPlay();
  pintarTiempos();
  /* La pantalla de bloqueo vuelve a la canción que SÍ sonaba: sin esto se
     quedaba con los datos de la que no se pudo resolver. */
  publicarMediaSession(previa);
}

/* Memoria automática: guardar DESPUÉS de arrancar, nunca antes. La
   primera reproducción paga exactamente lo mismo que sin memoria; el
   guardado va en segundo plano a los 15 s, se aborta si se cambia de
   canción y respeta sin conexión / ahorro de datos. */
let _memoriaT = null;
let _memoriaAbort = null;
function programarMemoriaAutomatica(ficha, url, blobYa) {
  clearTimeout(_memoriaT);
  if (_memoriaAbort) { try { _memoriaAbort.abort(); } catch (e) {} }
  _memoriaAbort = null;
  if (!ficha || !offline.memoriaActivada()) return;
  if (blobYa) {
    /* Ya bajada entera por la precarga: persistir sin red extra. */
    offline.guardarMemoria(ficha, blobYa).catch(() => {});
    return;
  }
  if (!url || url.startsWith('blob:') || url.startsWith('data:')) return;
  const clave = offline.claveMemoria(ficha);
  if (!clave) return;
  _memoriaT = setTimeout(async () => {
    try {
      if (!offline.memoriaActivada()) return;
      if (typeof navigator !== 'undefined') {
        if (navigator.onLine === false) return;
        const con = navigator.connection;
        if (con && con.saveData) return;
      }
      if (!sonandoAhora || offline.claveMemoria(sonandoAhora) !== clave) return;
      if (await offline.leerMemoria(ficha)) return;
      _memoriaAbort = typeof AbortController !== 'undefined'
        ? new AbortController() : null;
      const r = await fetch(url, {
        credentials: 'same-origin',
        signal: _memoriaAbort ? _memoriaAbort.signal : undefined,
        priority: 'low'
      });
      if (!r.ok) return;
      const total = Number(r.headers.get('content-length')) || 0;
      if (total > 30 * 1024 * 1024) {
        try { r.body && r.body.cancel(); } catch (e) {}
        return;
      }
      const blob = await r.blob();
      if (!blob || !blob.size || blob.size > 30 * 1024 * 1024) return;
      if (total && blob.size < total * 0.98) return;  /* incompleto: no */
      if (blob.type && !blob.type.startsWith('audio/')) return;
      /* MP4 fragmentado (ftypdash, el de YouTube itag 140): en blob Safari
         lo rechaza (NotSupportedError) y la repetición salía muda con el
         tiempo corriendo. No se guarda; al repetir se resuelve de red,
         que sí suena por rangos (29/12/2026, «Viva la Vida»). */
      if (typeof offline !== 'undefined' && offline.esAudioFragmentado
        && await offline.esAudioFragmentado(blob)) return;
      await offline.guardarMemoria(ficha, blob);
    } catch (e) { /* sin memoria esta vez: la música no se entera */ }
  }, 15000);
}

/* Salto por error con tope: una que falla de verdad no para la música;
   se pasa a la siguiente UNA vez por fallo y la siguiente tiene que sonar.
   El contador se olvida en cuanto algo suena (listener 'playing'). */
function saltarPorErrorSiCabe() {
  const haySiguiente = estado.cola && estado.indice >= 0
    && estado.indice + 1 < estado.cola.length;
  if (!haySiguiente || _saltosPorError >= 3) return false;
  _saltosPorError++;
  mover(estado.indice + 1);
  return true;
}

async function sonarFicha(ficha, opciones) {
  const gen = ++_sonarGen;
  const vigente = () => gen === _sonarGen;
  _resolverOtraVez = null;   /* un cambio nuevo cancela el reintento viejo */
  /* La tocada manda: si se estaba preparando copia temporal, se aborta
     en el acto para no competir por la Pi ni por la red (24/12/2026). */
  if (_prepararControl) { try { _prepararControl.abort(); } catch (e) {} }
  /* Elegir otra canción cancela la espera sin cobertura de la anterior. */
  if (_esperaRed && !(opciones && opciones.desdeEspera)
      && _esperaRed.ficha && _esperaRed.ficha.id !== ficha.id) salirEsperaRed();
  /* Aviso ANTES de resolver: la primera canción de la sesión puede tardar
     unos segundos (sobre todo YouTube). Si se muestra al final ya sonó y
     no explica nada (Albert, 18/12/2026: «sale al final de todo»). Se
     quita cuando el audio de verdad arranca (ver «playing» abajo). */
  if (_primeraResolucion && ficha.fuente && ficha.fuente !== 'local') {
    avisoLargo(t('esc.primeraVez'));
  }
  /* Desbloqueo iOS en el MISMO gesto: el resolver tarda segundos y el gesto
     caduca; si el <audio> suena (o suena el silencio) justo al tocar, queda
     desbloqueado y el play() tras resolver ya no lo rechaza. Sin esto,
     desde la 4.0.8 el iPhone enseñaba «pulsa ▶» en vez de sonar solo. */
  try {
    if (!audio.src) audio.src = 'data:audio/wav;base64,' + SILENCIO_WAV;
    const pUnlock = audio.play();
    if (pUnlock && pUnlock.catch) pUnlock.catch(() => {});
  } catch (e) {}
  try { if (typeof abQuitar === 'function') abQuitar(); } catch (e) {}
  callejonAnotar(ficha);      // para el callejón sin salida
  /* Se anota YA, antes de resolver: si el disco o la lava preguntan mientras
     se busca la dirección de audio, tienen la canción buena. */
  fundidoReset();   /* la nueva nunca hereda el fundido */
  sonandoAhora = ficha;
  /* La cola manda en siguiente/anterior, en el salto por error y en el
     carrusel: si esta ficha no es la que la cola dice que suena (hero de
     inicio y otros lanzamientos sueltos no ponen cola), se sincroniza
     aquí, una sola vez para todos los caminos. Si ya está en la cola se
     respeta; si está en la biblioteca, la cola es la biblioteca; si no,
     cola de una. Sin esto, un fallo dejaba la canción muerta en 0:00 sin
     saltar a la siguiente y el carrusel salía vacío (29/12/2026). */
  try {
    const enCola = estado.cola && estado.cola[estado.indice];
    if (!enCola || (enCola.id !== ficha.id && enCola !== ficha)) {
      const j = (estado.cola || []).findIndex(x => x && ((x.id && x.id === ficha.id) || x === ficha));
      if (j >= 0) estado.indice = j;
      else {
        const i = biblioteca.findIndex(x => x && ((x.id && x.id === ficha.id) || x === ficha));
        if (i >= 0) { estado.cola = biblioteca.slice(); estado.indice = i; }
        else { estado.cola = [ficha]; estado.indice = 0; }
      }
    }
  } catch (e) {}
  eqEmpezar(ficha);          // el volumen equilibrado de ESTA canción
  /* El tempo se mide en cuanto SUENA, si el modo mix está puesto. Antes solo
     se medía al abrir la vista de escucha, así que el modo mix (elegir la
     siguiente por tempo parecido) se quedaba sin datos: casi ninguna canción
     los tenía. Con el modo mix apagado no se mide nada. */
  if (modoMix) tempoMedirSiCabe(ficha, true);  // suave: sin encender el grafo
  /* Si la canción no es de la radio de la casa, ya no se está en la radio:
     alguien ha puesto algo a mano y el seguimiento se apaga. */
  if (casaOyendo && !casaCola.some(c => c && c.id === ficha.id)) casaOyendo = false;
  /* Canción nueva: se empieza a contar los reintentos desde cero. */
  if (!(opciones && opciones.reintento)) _reintentosAudio = 0;
  /* La que viene NO se resuelve mientras esta espera: competía por la
     cola de la Pi (máximo 3) y por la VPS, y la primera canción pagaba
     15 s (Albert, 24/12/2026). Se precarga al arrancar esta, con el
     retardo normal de precargarSiguiente() de más abajo. */
  /* Detector de intros: se prepara para ESTA canción (si ya tiene el punto
     guardado y está activado, la arranca directamente ahí). */
  try { introArrancar(ficha); } catch (e) {}
  if (enMuestras() && !(opciones && opciones.muestra)) pararMuestras();
  const previa = sonando;
  /* Capçalera, reproductor i carrusel diuen la mateixa cançó DES DEL
     PRIMER MOMENT, també mentre es resol o si falla: abans la capçalera
     es quedava amb l'anterior i la central del carrusel ja era la nova
     (29/12/2026). */
  pintarPlayer(ficha);
  if ($('esc-titulo')) $('esc-titulo').textContent = ficha.titulo || '';
  if ($('esc-artista')) $('esc-artista').textContent =
    [ficha.artista, ficha.album].filter(Boolean).join(' · ');
  if (typeof escModo !== 'undefined' && escModo === 'carrusel') carruselPintar();
  olaLimpiar();
  pararSonido();                // el sonido se para AL MISMO tiempo que la vista
  /* Los datos de la canción NUEVA se publican YA, antes de resolver: así la
     pantalla de bloqueo y CarPlay enseñan su título y su artista mientras se
     busca, en vez de quedarse en «Sin contenido» (Albert, 02/12/2026). El
     estado es 'paused' porque todavía no suena. */
  _resolviendo = { ficha: ficha, previa: previa };
  publicarMediaSession(ficha, 'paused');
  pintarPlayerVaciaTiempos();   // tiempos a cero; el título ya es el nuevo
  /* Si esta canción ya está descargada en el aparato, suena DESDE AHÍ: no
     hace falta conexión y no se gasta ni un mega de datos. Es también lo
     que hace funcionar «siguiente» y «anterior» dentro de las descargas
     cuando no hay cobertura. */
  const clave = (opciones && opciones.sinMemoria)
    ? '' : offline.claveDescarga(ficha);
  if (clave) {
    const d = await offline.leerDescarga(clave);
    if (!vigente()) return false;
    if (d && d.audio) {
      _origenSonando = 'descarga';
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
      vigiaArrancar();
      precargarSiguiente();   /* la que viene también desde copia (24/12/2026) */
      djPresentarSiToca(ficha);   /* el DJ presenta AQUÍ también: sin esto,
                                     lanzar por API sin abrir la escucha
                                     callaba la presentación (22:45) */
      _quiereSonar = true;
      salirEsperaRed();
      return true;              // suena desde el aparato: todo en orden
    }
  }
  /* Memoria automática: si ya sonó antes en este aparato, suena desde
     ahí sin resolver ni tocar la red (mañana, casi al instante). */
  const enMemoria = (opciones && opciones.sinMemoria)
    ? null : await offline.leerMemoria(ficha);
  if (!vigente()) return false;
  if (enMemoria && enMemoria.audio) {
    _origenSonando = 'memoria';
    const urlMem = URL.createObjectURL(enMemoria.audio);
    player.selectTrack({
      id: ficha.id || offline.claveMemoria(ficha), titulo: ficha.titulo,
      artista: ficha.artista, album: ficha.album,
      audioUrl: urlMem, portada: portada(ficha)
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
    vigiaArrancar();
    precargarSiguiente();
    djPresentarSiToca(ficha);
    _quiereSonar = true;
    salirEsperaRed();
    return true;
  }
  let r;
  /* Si el audio entero ya se bajó mientras sonaba la anterior, suena desde
     el aparato: ni resolver ni red, aunque justo ahora no haya cobertura. */
  const audioEntero = precargasAudio.get(ficha.id);
  const blobPrecargado = audioEntero && audioEntero.blob;
  if (audioEntero && audioEntero.url) {
    r = { ok: true, url: audioEntero.url, tipo: 'blob', mime: null };
    precargasAudio.delete(ficha.id);   /* sin revocar: está sonando */
    if (precargaAudio && precargaAudio.id === ficha.id) precargaAudio = null;
    precargas.delete(ficha.id);
  }
  /* Si esta canción ya estaba precargada (se resolvió mientras sonaba la
     anterior, o al abrir la lista/búsqueda/década), se usa esa dirección:
     así no hay silencio entre canciones. */
  const ya = precargas.get(ficha.id)
    || (precarga && precarga.id === ficha.id ? precarga : null);
  if (!r && ya && ya.url) {
    r = { ok: true, url: ya.url, mime: ya.mime, tipo: ya.tipo,
          parcial: ya.parcial, nota: ya.nota, capitulos: ya.capitulos || [] };
    precarga = null;
    precargas.delete(ficha.id);
  }
  if (!r) {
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
        id_externo: ficha.id_externo,
        titulo: ficha.titulo, artista: ficha.artista,
        duracion: ficha.duracion, version_album: !!ficha.version_album,
        /* Reintento tras fallo de audio: SIN caché. Antes el servidor
           devolvía la misma dirección muerta cacheada y el reintento
           fallaba igual («Me Vuelves Puto Loco», 29/12/2026). */
        forzar: !!(opciones && opciones.forzar),
        preferir_album: typeof preferirAlbum !== 'undefined' && !!preferirAlbum } });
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
  if (!vigente()) return false;
  if (ultimoError) {
    reportarFallo('resolver', (ultimoError && ultimoError.message) || ultimoError, ficha);
    /* Sin cobertura: espera honesta y reintento solo, no volver a la
       anterior ni dejar el tiempo corriendo en silencio. */
    if (esFalloDeRed(ultimoError)) {
      entrarEsperaRed(ficha, opciones);
      return false;
    }
    aviso(t('err.reproducir'), true);
    if (saltarPorErrorSiCabe()) return false;
    volverAPrevia(previa);
    return false;               // NO ha arrancado: que no se pinte la victoria
  }
  }
  if (!r || !r.ok) {
    aviso(r && r.error ? r.error : t('buscar.sinFuente'), true);
    reportarFallo('resolvedor', (r && r.error) || 'sin dirección', ficha);
    if (saltarPorErrorSiCabe()) return false;
    volverAPrevia(previa);
    return false;
  }
  /* El paso de audio del servidor (y no la dirección de la fuente) es lo que
   * oye el navegador: así la referencia no caduca en cuanto cambia la fuente.
   * `urlDeAudio` envuelve UNA sola vez, venga la dirección del resolvedor o
   * de la precarga (ver el comentario de `urlDeAudio`). */
  let url = urlDeAudio(r);
  /* Verificación POR DEBAJO: YouTube rechaza a rachas los tramos de audio
     (502 medidos 18/12/2026: la mitad). Si pedimos un primer tramo GRANDE
     (64 KB, como pide el navegador al arrancar) y va bien, arrancamos; si
     va mal, se re-resuelve ANTES. Con bytes=0-1 YouTube a veces sirve el
     principio y luego rechaza el resto: la canción moría a los 3 s. */
  /* Si la dirección viene fresca de la Pi (via_casa), el probe sobra: la
     casa acaba de resolverla y sirve el audio ella misma; pedir 64 KB
     antes solo añade una vuelta y otra petición a la Pi (24/12/2026). */
  if (url.startsWith('/api/audio-remoto') && !r.via_casa) {
    const fichaResolver = fichaParaResolver(ficha);
    for (let v = 0; v < 2; v++) {
      let va = false;
      try {
        const rr = await fetch(url, { headers: { Range: 'bytes=0-65535' } });
        va = rr.ok;
        /* IMPORTANTE: cerrar la conexión del probe. Si queda abierta, Safari
           ve dos streams del mismo recurso (probe + <audio>) y mata el del
           reproductor: la canción se corta a los pocos segundos y salta
           (Albert, 19/12/2026). */
        try { rr.body && rr.body.cancel(); } catch (x) {}
      } catch (e) { va = false; }
      if (!vigente()) return false;
      if (va) break;
      precargas.delete(ficha.id); precarga = null;
      aviso(t('esc.reintentando'));
      fichaResolver.forzar = true;
      const r2 = await api('/api/resolver', { ficha: fichaResolver }).catch(() => null);
      if (!r2 || !r2.ok) break;
      url = urlDeAudio(r2);
    }
  }
  _primeraResolucion = false;
  _resolviendo = null;
  _origenSonando = (r && r.tipo === 'blob') ? 'precarga' : 'red';
  player.selectTrack({
    id: ficha.id || (ficha.fuente + ':' + ficha.id_externo),
    titulo: ficha.titulo, artista: ficha.artista, album: ficha.album,
    audioUrl: url, portada: portada(ficha)
  }, opciones || {});
  pintarPlayer(ficha);
  if (!$('escucha').hidden) actualizarEscucha(ficha);
  publicarMediaSession(ficha);
  cargarSegmentosSaltar(ficha, r);   // intro/sponsor fuera, sin esperar
  avisoLargoCerrar();   // la canción ya va a sonar: fuera el «Espera…»
  if (r.parcial) aviso(t('buscar.fragmento'), true);
  if (ficha.id) api('/api/historial', { cancion: ficha.id, segundos: 0 }).catch(() => {});
  /* El botón de «usar sin conexión» refleja si esta canción ya está en el
   * dispositivo (las fichas resueltas también pasan por aquí). */
  botonOffline(ficha, $('esc-descarga'));
  musicaEvento('inicio', ficha.id, 0, ficha.origen || 'directo');
  programarGuardado();
  pintarSiguiente();
  vigiaArrancar();
  precargarSiguiente();          // la que viene, resuelta ya
  djPresentarSiToca(ficha);      /* el DJ presenta AQUÍ también: sin esto,
                                    lanzar por API sin abrir la escucha
                                    callaba la presentación (22:45) */
  _quiereSonar = true;
  salirEsperaRed();              /* ya suena: fuera el «sin cobertura» */
  programarMemoriaAutomatica(ficha, url, blobPrecargado);
  if (opciones && opciones.reanudar > 2) reanudarEn(opciones.reanudar);
  return true;                   // resuelta y en marcha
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

/* ================= LA PANTALLA DE BLOQUEO AL DÍA =================
 * iOS calcula la posición que enseña a partir de la última que se le dio: si
 * no se la refrescas, su reloj se separa del de verdad y sigue contando
 * cuando la canción ya acabó (Albert, 04/12/2026: «acaba la canción y sigue el
 * tiempo corriendo»). Cada 5 segundos, y al parar, se le dice la verdad. */
let _sesionT = null;
function sesionRefrescar() {
  /* NO republicar metadatos/handlers cada 5 s: recrear la metadata hace que
     iOS redibuje el Now Playing y la barra salte. iOS extrapola la posición
     solo; solo se le corrige en play/pausa/seek/cambio de velocidad. */
  publicarPosicionSistema();
}
function sesionAlDia() {
  clearInterval(_sesionT);
  _sesionT = setInterval(() => {
    if (!audio || audio.paused) return;
    audioCtxDespertar();          // y que el sonido no se quede dormido
  }, 5000);
}

/* Al acabar la canción la sesión se pone en pausa YA: si no, la pantalla de
   bloqueo se queda con el reloj en marcha sobre una canción que terminó. */
audio.addEventListener('ended', () => {
  try { navigator.mediaSession.playbackState = 'paused'; } catch (e) {}
  publicarPosicionSistema(); /* final = duración, nunca cero en CarPlay */
  pintarTiempos();
});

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
  sesionAlDia();                 // la pantalla de bloqueo, al día también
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

/* Cuándo saltó por última vez: hay móviles (el iPhone con la pantalla
   bloqueada) donde el «ended» no llega y la lista se quedaba en la misma
   canción para siempre. Con el respaldo del «timeupdate» hay dos caminos que
   pueden saltar casi a la vez: esta guarda hace que solo salte una vez. */
let _ultimoSaltoAuto = 0;

async function siguienteAutomatico() {
  const ahora = Date.now();
  if (ahora - _ultimoSaltoAuto < 2500) return;        // ya se saltó hace poco
  _ultimoSaltoAuto = ahora;
  /* Temporizador de sueño «al terminar esta canción»: se para AQUÍ, antes
     de saltar a la siguiente (y antes que la repetición de una). */
  if (_suenoAlAcabar) { suenoApagar(true); return; }
  _suenoAviso5 = false;     /* al terminar la canción, el aviso se resetea */
  /* Si la cola se perdió por el camino (algo la sustituyó), se vuelve a la
     lista con la que se empezó: es lo que el usuario espera oír. */
  if (colaOrigen && colaOrigen.canciones.length && estado.cola !== colaOrigen.canciones) {
    estado.cola = colaOrigen.canciones;
    if (estado.indice < 0 || estado.indice >= estado.cola.length) estado.indice = 0;
    aviso(t('listas.reproduciendoLista') + (colaOrigen.nombre ? ' · ' + colaOrigen.nombre : ''));
  }
  if (estado.repeticion === 'una') {
    experienceCerrar('repeticion');       // la misma canción, otra vez
    musicaCerrar('repeticion', 'directo');
    if (estado.cola === biblioteca) reproducir(estado.indice);
    else sonarFicha(estado.cola[estado.indice]);
    return;
  }
  experienceCerrar('fin');                // llegó al final por sí sola
  musicaCerrar('fin', 'directo');
  const ultimo = estado.indice >= estado.indice >= 0
              && estado.indice >= estado.cola.length - 1;
  if (ultimo && estado.repeticion === 'no') {
    /* Radio continua: si la cuenta la tiene puesta, se sigue con canciones
       parecidas en vez de parar (Albert, 08/12/2026). */
    if (radioContinua && _radioIntentos < 3) {
      const puso = await radioEncadenar();
      if (puso) { _radioIntentos += 1; siguiente(); return; }
    }
    pausaNuestra();
    return;
  }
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

/* ================= RADIO CONTINUA =================
 * Que la música NO pare al acabar la cola: se sigue con canciones parecidas
 * de la propia biblioteca (nunca se busca nada fuera, y nunca se repite lo
 * que ya ha sonado).
 *
 * `colaRadioElegir` es PURA (se prueba con node sin navegador): decide qué
 * canciones de las que propone el servidor entran y cuáles no.
 */
const RADIO_CONTINUA_LIMITE = 20;      /* cuantas se piden de golpe */
let radioContinua = false;              /* la preferencia de la cuenta */
let _radioYaPuestas = new Set();        /* ids que la radio ya ha añadido */
let _radioIntentos = 0;                 /* para no entrar en bucle */

/** Elige, de las propuestas, las que no están ya en la cola ni ha puesto la
 *  radio antes. Devuelve {nuevas, agotada}. */
/* Pide canciones parecidas al servidor y las ENCOLADAS. Devuelve true si
   logró poner al menos una. */
async function radioEncadenar() {
  const actual = cancionSonando() || sonandoAhora;
  const semilla = actual && actual.id ? String(actual.id) : '';
  if (!semilla) return false;               // solo biblioteca: sin id no hay radio
  /* Lo que ya está en la cola, para que no repita */
  const salto = estado.cola.map((c) => c.id).concat([..._radioYaPuestas]);
  try {
    const r = await api('/api/radio?cancion=' + encodeURIComponent(semilla)
                        + '&limite=' + RADIO_CONTINUA_LIMITE
                        + '&salto=' + encodeURIComponent(salto.join(',')));
    if (!r || !r.ok) return false;
    const { nuevas, agotada } = colaRadioElegir(r.canciones || [], estado.cola,
                                               _radioYaPuestas);
    if (agotada) return false;
    /* La cola puede SER la biblioteca: entonces se hace una copia para no
       tocar el orden de siempre. */
    if (estado.cola === biblioteca) {
      estado.cola = biblioteca.slice();
      colaOrigen = biblioteca;
    }
    nuevas.forEach((c) => { _radioYaPuestas.add(String(c.id)); });
    estado.cola = estado.cola.concat(nuevas);
    if (!$('cola').hidden) abrirCola();     // que se vea lo que se ha añadido
    aviso(t('radio.siguiendo').replace('{n}', String(nuevas.length)), false);
    return true;
  } catch (e) {
    return false;
  }
}

function colaRadioElegir(propuestas, cola, yaPuestas, limite) {
  const enCola = new Set((cola || []).map((c) => String(c.id)));
  const puestas = yaPuestas instanceof Set ? yaPuestas : new Set(yaPuestas || []);
  const nuevas = [];
  for (const c of (propuestas || [])) {
    if (!c || !c.id) continue;
    const id = String(c.id);
    if (enCola.has(id) || puestas.has(id)) continue;
    nuevas.push(c);
    if (nuevas.length >= (limite || RADIO_CONTINUA_LIMITE)) break;
  }
  return { nuevas: nuevas, agotada: nuevas.length === 0 };
}

/* CALLEJÓN SIN SALIDA (idea de diciembre de 2026): si llevas TRES canciones
   seguidas del mismo artista, el automático salta a otro. Rompe el bucle de
   «ponme al artista ese en bucle» sin decirte nada: simplemente cambia. */
const CALLEJON_SEGUIDAS = 3;
let colaOrigen = null;   /* la lista con la que se empezó */
let _volUsuario = 1;      /* el volumen de la persona, para el fundido */
let _enFundido = false;
let _fundidoFactor = 1;   /* factor del fundido de final/automix: compone
                             dentro de volPoner() SIN tocar el volumen de
                             la persona. Antes el fundido llamaba
                             volPoner(0,06) y eso ESCRIBÍA _volPuro=0,06:
                             si la restauración no llegaba (rampa rAF
                             congelada con la pantalla bloqueada/CarPlay,
                             cruce interrumpido por el salto automático),
                             la canción siguiente entraba muda corriendo
                             minutos hasta reiniciarla a mano (Albert,
                             vídeo CarPlay 02/01/2027: primera suena, la
                             segunda muda, tirar atrás la hace sonar). */
let _ultimosArtistas = [];

/* ============ VOLUMEN EQUILIBRADO (idea de diciembre de 2026) ============
   En una lista hay canciones que suenan el doble de fuerte que otras y hay
   que subir y bajar el volumen a mano. Aquí se MIDE cada canción mientras
   suena (el analizador ya está en el camino del sonido) y se le pone un
   ajuste para que todas salgan parecidas.

   · El ajuste se guarda en el móvil por canción: la próxima vez ya viene
     aplicado al instante, sin esperar a medir.
   · TODA la app pasa por volPoner(): así el ajuste no se pierde con los
     fundidos ni se come el volumen que pone la persona.
   · Se puede apagar en Configuración («Que todas suenen igual de fuerte»). */
let _equilibrio = 1;          /* la ganancia de ajuste: 1 = sin tocar */
let _volPuro = 1;             /* el volumen SIN ajuste (el de la persona) */
let _eqActivado = true;       /* preferencia de la cuenta */
let _eqTemporizador = null;   /* cuándo se mide la canción que acaba de empezar */
/* MODO MIX (la mejora grande de la cola, idea de Prisma): elegir la siguiente
   canción por TEMPO —la más cercana al que suena— y que entre a la misma
   velocidad sin cambiar de tono. Solo salta dentro de las cinco que vienen
   después y solo si alguna tiene el tempo medido y está a10 BPM o menos:
   si no, sigue el orden de siempre. Se apaga en Configuración. */
let modoMix = true;

const EQ_OBJETIVO = 0.13;     /* rms al que queremos que suene todo (-18 dB) */
const EQ_MIN = 0.55, EQ_MAX = 1.8;
const EQ_CACHE = 'soundds-equilibrio-v1';

/* ================= TEMPORIZADOR DE SUEÑO (4.1.0) =================
   Para la música a los 15/30/45/60 minutos o al terminar la canción actual,
   con el volumen desvaneciéndose en los últimos 30 segundos. El factor se
   aplica DENTRO de volPoner(): así compone con el volumen equilibrado y con
   el fundido entre canciones sin pisarse ninguno de los tres. */
let _suenoHasta = 0;          /* momento (Date.now) en que toca parar */
let _suenoAlAcabar = false;   /* parar al acabar la canción actual */
let _suenoEtiqueta = '';      /* último texto puesto en la fila del menú */
let _juegoFundido = 1;        /* fundido del fragmento de juego (4.3.0):
                                 factor 1 = normal, 0 = mudo al cortar */

/* Factor según los segundos que quedan: 1 hasta los 30 últimos, 0 al llegar. */
function suenoFactor(restanSeg) {
  if (restanSeg === null || restanSeg === undefined) return 1;
  if (restanSeg <= 0) return 0;
  if (restanSeg >= 30) return 1;
  return restanSeg / 30;
}
function suenoRestan() {
  if (_suenoAlAcabar || !_suenoHasta) return null;
  return (_suenoHasta - Date.now()) / 1000;
}
function suenoFactorActual() {
  return suenoFactor(suenoRestan());
}
function suenoPintarEtiqueta() {
  const fila = $('esc-menu-sueno');
  if (!fila) return;
  let texto = t('esc.menuSueno');
  const r = suenoRestan();
  if (_suenoAlAcabar) texto += ' · ' + t('esc.suenoAlAcabarCorto');
  else if (r !== null && r > 0) texto += ' · ' + Math.ceil(r / 60) + ' min';
  if (texto !== _suenoEtiqueta) { fila.textContent = texto; _suenoEtiqueta = texto; }
}
let _suenoAviso5 = false;   /* el aviso «quedan cinco minutos» suena UNA vez */
function suenoPoner(minutos) {
  _suenoHasta = Date.now() + minutos * 60000;
  _suenoAlAcabar = false;
  _suenoAviso5 = false;
  volPoner(_volPuro);
  suenoPintarEtiqueta();
  aviso(t('esc.suenoPuesto', { n: minutos }));
}
function suenoAlAcabarPoner() {
  _suenoHasta = 0;
  _suenoAlAcabar = true;
  suenoPintarEtiqueta();
  aviso(t('esc.suenoFin'));
}
function suenoApagar(parar) {
  const habia = !!(_suenoHasta || _suenoAlAcabar);
  _suenoHasta = 0;
  _suenoAlAcabar = false;
  volPoner(_volPuro);          /* el factor vuelve a 1: volumen restaurado */
  suenoPintarEtiqueta();
  if (parar) {
    /* Buenas noches con voz real (si el DJ está activo) y a dormir. */
    djPizarra('sue', 1, () => { try { pausarYGuardar(); } catch (e) {} });
  }
  else if (habia) aviso(t('esc.suenoApagado'));
}
/* Corre cada 250 ms desde vigiaDelFinal(): desvanecer y parar a su hora. */
function suenoTick() {
  if (!_suenoHasta && !_suenoAlAcabar) return;
  const r = suenoRestan();
  if (r !== null && r <= 0) { suenoApagar(true); return; }
  /* Aviso con voz real a los 5 minutos, UNA sola vez. */
  if (r !== null && r <= 305 && r > 295 && !_suenoAviso5) {
    _suenoAviso5 = true;
    djPizarra('sueno5', 1);
  }
  if (r !== null && r < 30) volPoner(_volPuro);   /* reaplica el factor cayendo */
  suenoPintarEtiqueta();
}

/* El único sitio que toca audio.volume. v es el volumen de la persona. */
function volPoner(v) {
  _volPuro = Math.max(0, Math.min(1, Number(v) || 0));
  const total = (_eqActivado ? _volPuro * _equilibrio : _volPuro)
    * suenoFactorActual() * _juegoFundido * _fundidoFactor;
  try { audio.volume = Math.max(0, Math.min(1, total)); } catch (e) {}
}

/* Fin del fundido, venga por donde venga (canción nueva, pausa, emptied,
   cruce interrumpido): factor a 1 y volumen de la persona restaurado.
   La siguiente canción NUNCA hereda el volumen del fundido. */
function fundidoReset() {
  _enFundido = false;
  _fundidoFactor = 1;
  volPoner(_volUsuario || _volPuro || 1);
}

/* Cambiar el ajuste despacio: un salto de volumen se nota muchísimo. */
function eqSubirA(nuevo, ms) {
  nuevo = Math.max(EQ_MIN, Math.min(EQ_MAX, nuevo));
  if (!_eqActivado) nuevo = 1;
  const desde = _equilibrio;
  if (Math.abs(desde - nuevo) < 0.01) { _equilibrio = nuevo; volPoner(_volPuro); return; }
  const t0 = performance.now(), dur = ms || 500;
  const paso = () => {
    const k = Math.min(1, (performance.now() - t0) / dur);
    _equilibrio = desde + (nuevo - desde) * k;
    volPoner(_volPuro);
    if (k < 1) requestAnimationFrame(paso);
    else { _equilibrio = nuevo; volPoner(_volPuro); }
  };
  paso();
}

function eqCacheLeer() {
  try { return JSON.parse(localStorage.getItem(EQ_CACHE) || '{}'); }
  catch (e) { return {}; }
}

function eqCachePoner(id, ajuste) {
  try {
    const c = eqCacheLeer();
    c[id] = Math.round(ajuste * 100) / 100;
    const claves = Object.keys(c);
    if (claves.length > 400) delete c[claves[0]];   /* que no crezca sin límite */
    localStorage.setItem(EQ_CACHE, JSON.stringify(c));
  } catch (e) { /* sin espacio: se vuelve a medir la próxima vez */ }
}

/* Empieza una canción: si ya la medimos, el ajuste sale ya; si no, se mide
   a los 3,5 s (que la canción haya arrancado de verdad). */
function eqEmpezar(c) {
  if (_eqTemporizador) { clearTimeout(_eqTemporizador); _eqTemporizador = null; }
  if (!_eqActivado) { eqSubirA(1, 300); return; }
  const id = c && c.id ? String(c.id) : null;
  if (!id) return;
  const guardado = eqCacheLeer()[id];
  if (guardado) { eqSubirA(guardado, 400); return; }
  _eqTemporizador = setTimeout(() => { _eqTemporizador = null; eqMedir(id); }, 3500);
}

/* Dos segundos de muestras del volumen REAL de la canción. */
function eqMedir(id) {
  try { if (!analizador) asegurarAnalizador(true); } catch (e) {}
  if (!analizador || audio.paused || !id) return;
  let buf = null;
  try { buf = new Uint8Array(analizador.fftSize); } catch (e) { return; }
  const muestras = [];
  const t = setInterval(() => {
    if (audio.paused || muestras.length >= 8) {
      clearInterval(t);
      if (muestras.length < 4) return;
      const rms = muestras.reduce((a, b) => a + b, 0) / muestras.length;
      /* normalizado al volumen de la persona: así la medición vale igual
         tenga el móvil a media o a tope */
      const pleno = rms / Math.max(0.08, _volPuro);
      if (!(pleno > 0.004)) return;              /* casi muda: no se toca */
      const ajuste = EQ_OBJETIVO / pleno;
      eqCachePoner(id, ajuste);
      eqSubirA(ajuste, 700);
      return;
    }
    try {
      analizador.getByteTimeDomainData(buf);
      let s = 0;
      for (let i = 0; i < buf.length; i++) {
        const v = (buf[i] - 128) / 128;
        s += v * v;
      }
      muestras.push(Math.sqrt(s / buf.length));
    } catch (e) { clearInterval(t); }
  }, 250);
}

/* Espejo del tempo, para el arnés: ver si la medición va o no. */
window.__sounddsTempo = () => ({
  mide: tempoMidiendo,
  segundos: Math.round(segundosDeMedida()),
  confianza: tempoMedidor ? tempoMedidor.resultado().confianza_bpm : null,
  bpm: tempoMedidor ? tempoMedidor.resultado().bpm : null,
  analizador: !!analizador,
  pausado: audio.paused,
  tiempo: Math.round(audio.currentTime)
});

/* Espejo para las pruebas del arnés: ver el estado del equilibrio sin
   tener que adivinarlo desde fuera (los let de un módulo no se ven). */
window.__sounddsEq = () => ({
  activado: _eqActivado,
  equilibrio: Math.round(_equilibrio * 100) / 100,
  volPuro: Math.round(_volPuro * 100) / 100,
  volReal: Math.round(audio.volume * 100) / 100,
  analizador: !!analizador,
  cache: eqCacheLeer()
});

function artistaDe(f) {
  return (f && (f.artista || '')).toString().trim().toLowerCase();
}

function callejonAnotar(f) {
  const a = artistaDe(f);
  if (!a) return;
  _ultimosArtistas.push(a);
  if (_ultimosArtistas.length > CALLEJON_SEGUIDAS) _ultimosArtistas.shift();
}

/* ¿Las TRES últimas canciones eran del mismo artista? */
function callejonTocado() {
  return _ultimosArtistas.length === CALLEJON_SEGUIDAS &&
         _ultimosArtistas.every(x => x === _ultimosArtistas[0]);
}

/* La siguiente canción que NO sea del artista que llevo de fondo. Devuelve -1
   si no hay ninguna otra (lista de un solo artista: ahí no se puede hacer
   nada, y se sigue con la misma). */
function siguienteSinArtista(evitar) {
  const cola = estado.cola;
  if (!cola || cola.length < 2) return -1;
  const deOtros = [];
  for (let i = 0; i < cola.length; i++) {
    if (i === estado.indice) continue;
    if (artistaDe(cola[i]) !== evitar) deOtros.push(i);
  }
  if (!deOtros.length) return -1;
  return deOtros[Math.floor(Math.random() * deOtros.length)];
}

function siguiente() {
  if (estado.indice < 0) return;
  const ahora = estado.cola[estado.indice];
  /* El callejón sin salida solo funciona en el AUTOMÁTICO: si la persona le da
     a «siguiente» a mano, manda ella. */
  if (ahora && callejonTocado()) {
    const otro = siguienteSinArtista(artistaDe(ahora));
    if (otro >= 0) {
      _ultimosArtistas = [];
      aviso(t('esc.callejon'));
      mover(otro);
      return;
    }
  }
  if (estado.aleatorio) {
    const candidatas = estado.cola.map((c, i) => i).filter(i =>
      i !== estado.indice &&
      !(esconderExplicitas && esExplicita(estado.cola[i])));
    if (!candidatas.length) return;
    mover(candidatas[Math.floor(Math.random() * candidatas.length)]);
  } else if (esconderExplicitas) {
    for (let paso = 1; paso <= estado.cola.length; paso++) {
      const n = (estado.indice + paso) % estado.cola.length;
      if (!esExplicita(estado.cola[n])) { mover(n); return; }
    }
  } else {
    /* MODO MIX: si entre las que vienen hay una con un tempo más cercano
       (y a menos de 10 BPM), es esa la que suena. Se avisa con un aviso
       corto, para que no parezca un fallo del orden. */
    const k = mixSalto();
    if (k > 1) {
      aviso(t('mix.salta').replace('{n}', String(k)));
      mover((estado.indice + k) % estado.cola.length);
      return;
    }
    mover((estado.indice + 1) % estado.cola.length);
  }
}

function anterior() {
  if (estado.indice < 0 || !estado.cola.length) return;
  /* Albert, vídeo CarPlay 02/01/2027: «Volverá» a 2:24, pulsa anterior y
     vuelve a 0:03 de la MISMA canción. «Anterior» es la canción anterior
     de la cola, SIEMPRE, lleve lo que lleve sonando: nunca reinicia la
     actual (eso era el comportamiento «como Spotify» de 22/12/2026, que
     Albert ha corregido). Vale igual para el botón de la app y para
     MediaSession previoustrack (CarPlay/Android Auto/bloqueo): misma
     función, un solo dueño en app.js. Con una sola canción en la cola,
     anterior es ella misma; en la primera, envuelve a la última, como
     «siguiente» envuelve a la primera. */
  mover((estado.indice - 1 + estado.cola.length) % estado.cola.length);
}

/* Se vacía el reproductor en cuanto se pide una canción nueva. Así, si la
 * nueva tarda en resolverse (o no se puede reproducir), nunca se queda visible
 * la portada y el título de la pista anterior. */
function pintarPlayerVaciaTiempos() {
  /* Tiempos y barra a cero: sin esto la canción nueva heredaba el 1:07 de
     la anterior mientras cargaba o si fallaba (auditoría 21/12/2026). */
  for (const id of ['p-tiempo', 'esc-tiempo']) {
    if ($(id)) $(id).textContent = '0:00 / 0:00';
  }
  for (const id of ['p-progreso', 'esc-progreso']) {
    if ($(id)) $(id).style.width = '0%';
  }
  if (typeof _durFija !== 'undefined') { _durFija = 0; _durDe = ''; }
}

function pintarPlayerVacia() {
  pintarPlayerVaciaTiempos();
  if ($('p-play')) $('p-play').textContent = '▶';
  if ($('esc-play')) $('esc-play').textContent = '▶';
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
  expSelResaltar();      /* el cuadro de selección sigue a la que suena */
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
  /* La interfaz se tiñe con los colores de la portada (mejora 10). Se manda la
     misma direccion que va al reproductor del sistema: la nuestra si la
     caratula es de casa, la del servidor si es de fuera. Los SVG no: no se
     pueden leer en un lienzo. */
  versosBarraPintar();
  if (window.ColorPortada) {
    const _url = portada(c);
    /* color-portada.js pide las de fuera por el proxy con CORS (11/12/2026)
       y si un SVG no se deja leer, se queda el color anterior: inofensivo. */
    ColorPortada.aplicar(_url);
  }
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
  /* Sin caratula, o una que no es imagen de mapa de bits (iOS no carga SVG
     en MediaMetadata): el icono de la app. */
  if (!p || /\.svg$/i.test(p)) {
    return [{ src: 'img/icono-512.png', sizes: '512x512', type: 'image/png' }];
  }
  /* La caratula de las fuentes es una direccion de internet. Mandada tal cual
     al reproductor del sistema, iPhone intenta ABRIRLA y se va a otra app en
     lugar de volver a SoundDS (incidencia del 29/11/2026, dos iPhone). Se
     pasa por NUESTRO servidor: la direccion es nuestra, iOS abre SoundDS, y se
     ve la portada de verdad en lugar de nuestro icono. */
  if (/^https?:\/\//.test(p)) {
    return [{ src: '/api/caratula?url=' + encodeURIComponent(p),
              sizes: '512x512', type: 'image/jpeg' }];
  }
  /* Las nuestras son rutas relativas («img/…», «musica/…»): valen TAL CUAL,
     se resuelven contra nuestro servidor y la direccion es nuestra. Antes se
     devolvia el icono de la app para todo lo que no empezara por «/», que es
     justo todo lo nuestro: por eso no se veia ninguna caratula.
     Incidencia del 29/11/2026. */
  const tipo = /\.png$/i.test(p) ? 'image/png' : 'image/jpeg';
  return [{ src: p, sizes: '512x512', type: tipo }];
}

function publicarMediaSession(c, estado) {
  if (!('mediaSession' in navigator)) return;
  try {
    navigator.mediaSession.metadata = new MediaMetadata({
      title: c.titulo, artist: c.artista, album: c.album,
      artwork: obraMediaSession(c)
    });
    /* El estado dice la VERDAD. Antes se ponia siempre 'playing': cuando la
       cancion no sonaba (app reabierta desde el minirreproductor, donde iOS no
       deja reproducir sola), quedaba una sesion fantasma que era justo lo que
       liaba al sistema y abria otra app al tocar el reproductor.
       Incidencia del 29/11/2026.
       Si quien llama dice el estado («paused» mientras se resuelve la
       siguiente canción, para que la pantalla de bloqueo no enseñe «en
       marcha» algo que todavía no suena), manda ESE. */
    let _estadoSesion = 'playing';
    if (typeof player !== 'undefined' && player && typeof SoundDSState !== 'undefined'
        && player.state !== SoundDSState.PLAYING) _estadoSesion = 'paused';
    const estadoFinal = estado || _estadoSesion;
    navigator.mediaSession.playbackState = estadoFinal;
    /* La notificación SOLO cuando suena. Al abrir la app se publica la última
       canción para que la pantalla del sistema no salga vacía, pero EN PAUSA:
       enseñar además la notificación «ahora» parecía que algo estaba sonando
       cuando no (Albert, 11/12/2026). */
    /* La notificación solo si es una canción DISTINTA de la última avisada:
       publicarMediaSession se llama muchas veces mientras suena (cada cambio
       de cola, cada ajuste) y repetirla cada vez hacía que el globo saltara
       constantemente (Albert, 11/12/2026). */
    /* La última canción avisada. Está AQUÍ, al lado de donde se usa, para que
       el módulo no dependa del orden de las declaraciones (un fallo real que
       cazó la suite: ReferenceError al publicar la sesión). */
    if (typeof _notifUltimaId === 'undefined') _notifUltimaId = null;
    const misma = _notifUltimaId && _notifUltimaId === (c && c.id);
    if (estadoFinal === 'playing' && !misma) {
      notifMostrar(c);
      _notifUltimaId = (c && c.id) || null;
    } else if (estadoFinal !== 'playing') {
      notifQuitar();
      _notifUltimaId = null;
    }
    navigator.mediaSession.setActionHandler('play', () => { _quiereSonar = true; player.resume(); });
    /* Al pausar desde la pantalla de bloqueo también se guarda el punto. */
    navigator.mediaSession.setActionHandler('pause', () => pausarYGuardar());
    /* «stop» es de Android: iOS no lo muestra, pero Android Auto y la
       pantalla de bloqueo de Android sí. No pausar y ya está: para el sistema
       es un alto completo y así no se queda la notificación colgada. */
    try { navigator.mediaSession.setActionHandler('stop', () => pararSonido()); }
    catch (e) { /* navegadores viejos: no pasa nada */ }
    /* «seekto» (pulsar un punto de la barra desde el coche o la pantalla de
       bloqueo) es del estándar; en iOS se ignora. En Android NO se registra
       (Albert/Estela, Android Auto 01/01/2027): con seekto presente, la
       tarjeta de medios de Chrome en Android Auto enseña los botones
       «−10/+10» en vez de anterior/siguiente, que es justo lo que se
       reportó dos veces. Sin seekto ni seek±, el único juego direccional
       que queda es canción anterior/siguiente. La barra de progreso se
       sigue publicando (setPositionState) y dentro de la app el ±10 s y
       la barra siguen funcionando igual; lo que se pierde en Android es
       solo arrastrar la barra DESDE la pantalla de bloqueo/coche. */
    const _esAndroid = /android/i.test(navigator.userAgent || '');
    /* 5.0.27 (Albert, foto cotxe 01/01/2027: 5.0.26 segueix ±10 i
       barra ondulada sense temps): la combinació comunitat (posició +
       seekto + prev/next) NO ha funcionat al seu Android Auto. Variant
       següent: a Android seekto també a null, només anterior/següent
       com a joc direccional, i la posició es continua publicant perquè
       el temps corri a la targeta. iOS/CarPlay conserva seekto. */
    try {
      if (_esAndroid) {
        navigator.mediaSession.setActionHandler('seekto', null);
      } else {
        navigator.mediaSession.setActionHandler('seekto', (d) => {
          if (d && typeof d.seekTime === 'number' && audio.duration) {
            audio.currentTime = Math.max(0, Math.min(d.seekTime,
                                                     audio.duration - 0.2));
          }
        });
      }
    } catch (e) { /* no pasa nada */ }
    /* iOS solo muestra UN juego de botones en la pantalla de bloqueo: o los de
       canción anterior/siguiente, o los de saltar 10 segundos. Si se registran
       los dos, se queda solo con los de saltar (por eso desaparecieron
       «anterior» y «siguiente» al añadir el ±10). Se registra el que la persona
       haya elegido en su Configuración; por omisión, el de canción. */
    /* Solo canción anterior/siguiente.
       El «saltar 10 segundos» (`seekforward`/`seekbackward`) se ha quitado del
       sistema (incidencia del 29/11/2026): iOS se quedaba con los dos juegos y
       enseñaba siempre el de saltar, aunque en Configuración se eligiera otro,
       y no había forma de cambiarlo sin recargar la app. Quitando uno, el
       minirreproductor enseña siempre el que funciona.

       Si algún día se quiere recuperar el ±10 s: se descomenta este bloque y
       se vuelve a poner la opción en el perfil. */
    /* Los de saltar se borran SIEMPRE, en cada publicación, no una sola vez
       (Android Auto 01/01/2027): antes solo se borraban si una versión
       anterior los había registrado en esta sesión (`_juego === 'saltos'`,
       que ya nadie pone), así que en una sesión nueva nunca se tocaban y
       Chrome conservaba sus acciones de seek ±10 por omisión para el
       elemento de audio. Android Auto se quedaba con ese juego y no
       enseñaba anterior/siguiente (Estela 24/12/2026, Albert 01/01/2027).
       Ponerlos a null es idempotente y barato. */
    ['seekbackward', 'seekforward'].forEach(n => {
      try { navigator.mediaSession.setActionHandler(n, null); } catch (e) {}
    });
    /* Anterior/siguiente se registran EN ÚLTIMO LUGAR, tras borrar seek. */
    navigator.mediaSession.setActionHandler('previoustrack', anterior);
    navigator.mediaSession.setActionHandler('nexttrack', siguiente);
    publicarMediaSession._juego = 'canciones';
    /* Qué se ha publicado por última vez (canción y estado): el listener
       «playing» lo usa para republicar la metadata cuando la canción nueva
       suena de verdad (ver ahí el porqué, Android Auto 01/01/2027). */
    publicarMediaSession._ultima = {
      clave: (c && c.id) || ((c && c.titulo || '') + '|' + (c && c.artista || '')),
      estado: estadoFinal
    };
    /* La barra de progreso del coche (y la pantalla de bloqueo) necesita
       saber dónde estamos y cuánto dura la canción.

       La duración se coge de la FICHA, no del elemento de audio: en los
       directos (HLS) Safari cuenta lo que cuenta la lista de segmentos, que
       poco tiene que ver con la canción —Albert veía «0:24 … -8:07» y «8:31»
       para una canción de 4:44—. Solo si la ficha no trae duración se mira el
       elemento, y nunca un valor imposible (04/12/2026). */
    let durSesion = duracionSesionReal(c);
    if (durSesion && navigator.mediaSession.setPositionState) {
      try {
        navigator.mediaSession.setPositionState({
          duration: durSesion,
          playbackRate: audio.playbackRate || 1,
          position: Math.max(0, Math.min((typeof posicionVisible === 'function' ? posicionVisible() : audio.currentTime) || 0, durSesion))
        });
      } catch (e) {}
    }
    /* Ya NO se publica `setQueue` con la cola VACÍA (Android Auto
       01/01/2027): era experimental de Chrome y decirle al sistema «cola
       de cero canciones» es justo lo contrario de lo que queremos enseñar
       en el coche, donde anterior/siguiente recorren la lista o la
       búsqueda que suena. Sin setQueue, Chrome usa los handlers
       nexttrack/previoustrack tal cual. La etiqueta de lista sigue
       viajando en la notificación propia (notifListaActual). */
  } catch (err) { console.warn('[SoundDS] MediaSession:', err); }
}

/* Duración para sistema/CarPlay, LA MISMA que enseña la app
   (duracionFiable). Asimétrica a propósito:
   - audio.duration MUCHO mayor que la ficha = estimación inflada del
     MP4 fragmentado/HLS en Safari (Albert 30/12/2026: app 0:23/4:03,
     CarPlay 0:40/-7:25): manda la FICHA.
   - audio.duration MUCHO menor = el audio acaba antes que la ficha
     (Albert 28/12/2026: 5:20/7:42 y CarPlay a cero al acabar):
     manda el AUDIO, que es cuando de verdad termina.
   Diferencias pequeñas: ficha, anti-HLS. */
function duracionSesionReal(c) {
  const ficha = (c && typeof c.duracion === 'number' && isFinite(c.duracion)
                 && c.duracion > 5) ? c.duracion : 0;
  const real = (audio.duration && isFinite(audio.duration)
                && audio.duration > 5) ? audio.duration : 0;
  if (ficha > 20 && real && real > ficha * 1.12) return ficha;
  if (ficha > 20 && real && real < ficha * 0.85) return real;
  return ficha || real || (typeof duracionFiable === 'function' ? duracionFiable() : 0) || 0;
}

/* La línea de tiempo de la pantalla de bloqueo y del coche.
   `setPositionState` es lo que hace que el sistema dibuje la barra con el
   tiempo que lleva y el total: sin esto, la pantalla bloqueada enseña solo
   título y botones.

   Se llama en cada «timeupdate» y además en cuanto se sabe la duración (las
   canciones por streaming a veces la dan un par de segundos después de
   empezar): sin eso, la línea de tiempo no aparecía hasta el primer aviso de
   progreso. Los valores raros (duración infinita, velocidad 0) se descartan:
   el sistema los rechaza en silencio y sin ellos no hay barra. */
function publicarPosicionSistema() {
  try {
    if (!('mediaSession' in navigator)
        || !navigator.mediaSession.setPositionState) return;
    /* 5.0.26: posición publicada también en Android (Albert quiere
       tiempo/barra Y anterior/siguiente). El ±10 lo crea el par
       seekbackward/seekforward registrado, no la posición: esos van
       a null siempre y seekto da la barra arrossegable. */
    const c = (typeof cancionSonando === 'function' && cancionSonando()) || sonandoAhora;
    let dur = duracionSesionReal(c);
    if (!dur || !isFinite(dur) || dur <= 0) return;
    const vel = Number(audio.playbackRate) || 1;
    navigator.mediaSession.setPositionState({
      duration: dur,
      playbackRate: vel > 0 ? vel : 1,
      position: audio.ended ? dur
        : Math.max(0, Math.min(posicionVisible(), dur))
    });
  } catch (e) { /* navegadores que no lo aceptan: no pasa nada */ }
}

/* Cuando la canción por fin dice cuánto dura (streaming), se publica ya:
   la barra de la pantalla bloqueada aparece desde el principio. */
audio.addEventListener('durationchange', publicarPosicionSistema);
audio.addEventListener('loadedmetadata', publicarPosicionSistema);
audio.addEventListener('play', () => {
  try { navigator.mediaSession.playbackState = 'playing'; } catch (e) {}
  publicarPosicionSistema();
});
audio.addEventListener('pause', () => {
  try { navigator.mediaSession.playbackState = 'paused'; } catch (e) {}
  publicarPosicionSistema();
});
audio.addEventListener('playing', () => {
  _saltosPorError = 0;   /* suena: los saltos por error se olvidan */
  publicarPosicionSistema();   /* posición real al sonar: sin desfase en CarPlay */
  if (!('mediaSession' in navigator)) return;
  try {
    navigator.mediaSession.setActionHandler('play', () => { _quiereSonar = true; player.resume(); });
    navigator.mediaSession.setActionHandler('pause', () => pausarYGuardar());
    /* Y los de saltar, fuera también aquí: Chrome puede reponer sus
       acciones ±10 por omisión al cambiar el src del elemento, y Android
       Auto se quedaba con ese juego en vez de anterior/siguiente
       (01/01/2027). En Android, fuera también seekto por lo mismo. */
    ['seekbackward', 'seekforward'].forEach(n => {
      try { navigator.mediaSession.setActionHandler(n, null); } catch (e) {}
    });
    try {
      if (/android/i.test(navigator.userAgent || '')) {
        navigator.mediaSession.setActionHandler('seekto', null);
      } else {
        navigator.mediaSession.setActionHandler('seekto', (d) => {
          if (d && typeof d.seekTime === 'number' && audio.duration) {
            audio.currentTime = Math.max(0, Math.min(d.seekTime,
                                                     audio.duration - 0.2));
          }
        });
      }
    } catch (e) {}
    navigator.mediaSession.setActionHandler('previoustrack', anterior);
    navigator.mediaSession.setActionHandler('nexttrack', siguiente);
  } catch (e) {}
  /* Metadata republicada AL SONAR (Android Auto 01/01/2027): al cambiar de
     canción desde la búsqueda mientras sonaba una lista, la nueva sonaba
     («Tramuntana») pero la tarjeta del coche se quedaba con la anterior
     («Confia en mi»). La metadata nueva se publicaba en pausa —antes de
     resolver y justo al seleccionar, cuando el reproductor aún no está en
     PLAYING— y al arrancar solo se cambiaba playbackState: Chrome/Android
     Auto no refrescaba la tarjeta. Ahora, si lo que suena no es lo último
     publicado como «playing», se republica entero (metadata, handlers y
     posición) ya sonando. Misma canción ya publicada en playing (p. ej.
     tras un buffering): no se toca nada, sin parpadeo en CarPlay. Nunca
     encima de una interrupción del sistema (llamada, 5.0.21). */
  try {
    if (typeof _interrupcionSistema !== 'undefined' && _interrupcionSistema) return;
    const c = sonandoAhora
      || (typeof cancionSonando === 'function' && cancionSonando());
    if (!c) return;
    const clave = c.id || ((c.titulo || '') + '|' + (c.artista || ''));
    const ult = publicarMediaSession._ultima;
    if (!ult || ult.clave !== clave || ult.estado !== 'playing') {
      publicarMediaSession(c, 'playing');
    }
  } catch (e) {}
});
audio.addEventListener('seeked', publicarPosicionSistema);

/* ================= APK ANDROID / ANDROID AUTO (5.0.30) =================
   Dins l'APK nativa (WebView), window.SoundDSAndroid rep l'estat i el
   servei de mitjans natiu el publica a Android Auto a pantalla completa:
   caràtula gran, anterior/següent, play/pausa, línia i temps JUNTS,
   mai ±10, i botons extra repetir/aleatori/m'agrada/cua/llista.
   L'àudio el continua fent AQUESTA web (única font, mai doble àudio):
   el natiu només envia ordres que criden les mateixes funcions de
   sempre (anterior/siguiente/cicloRepetir/marcarFavorito...).
   Fora de l'APK (iPhone/CarPlay, navegador) no existeix el pont i
   res canvia: CarPlay intacte. */
const _esApkAndroid = !!(window.SoundDSAndroid
  && typeof window.SoundDSAndroid.onState === 'function');
let _autoUltimoEnvio = 0, _autoUltimaClave = '';
function autoPublicar(forzar) {
  if (!_esApkAndroid) return;
  try {
    const c = (typeof cancionSonando === 'function' && cancionSonando())
      || sonandoAhora || {};
    const dur = duracionSesionReal(c) || 0;
    const pos = Math.max(0, Math.min(posicionVisible() || 0, dur || 1e9));
    const clave = [c.id || c.titulo || '', audio.paused ? 'p' : 's',
      estado.repeticion, estado.aleatorio ? 1 : 0,
      c.id && favoritos.has(c.id) ? 1 : 0, estado.indice,
      estado.cola.length].join('|');
    const ahora = Date.now();
    /* Posició: el natiu extrapola; aquí es corregeix com a molt cada
       segon i sempre que canvia cançó/estat/botons. Mai salts: la
       posició enviada és la visible real, retallada a la durada real. */
    if (!forzar && clave === _autoUltimaClave
        && ahora - _autoUltimoEnvio < 1000) return;
    _autoUltimaClave = clave; _autoUltimoEnvio = ahora;
    const arte = (obraMediaSession(c)[0] || {}).src || '';
    window.SoundDSAndroid.onState(JSON.stringify({
      id: String(c.id || ''), title: c.titulo || 'SoundDS',
      artist: c.artista || '', album: c.album || '',
      artwork: arte ? new URL(arte, location.href).href : '',
      durationMs: Math.round(dur * 1000),
      positionMs: Math.round(pos * 1000),
      playing: !audio.paused && !audio.ended,
      repeat: estado.repeticion, shuffle: !!estado.aleatorio,
      liked: !!(c.id && favoritos.has(c.id)),
      listName: notifListaActual || '', index: estado.indice,
      queue: (estado.cola || []).slice(0, 500).map(x => ({
        id: String(x.id || ''), title: x.titulo || '',
        artist: x.artista || '',
        artwork: (() => { const a = (obraMediaSession(x)[0] || {}).src || '';
          return a ? new URL(a, location.href).href : ''; })()
      }))
    }));
  } catch (e) { /* el pont mai ha de trencar la reproducció */ }
}
if (_esApkAndroid) {
  window.__sounddsAuto = {
    command: (accion, arg) => {
      try {
        if (accion === 'play') { _quiereSonar = true; player.resume(); }
        else if (accion === 'pause') pausarYGuardar();
        else if (accion === 'toggle') {
          if (audio.paused) { _quiereSonar = true; player.resume(); }
          else pausarYGuardar();
        }
        else if (accion === 'stop') pararSonido();
        else if (accion === 'next') siguiente();
        else if (accion === 'prev') anterior();
        else if (accion === 'seek') {
          const d = duracionSesionReal(cancionSonando() || sonandoAhora);
          if (d) player.seekTo(Math.max(0,
            Math.min((Number(arg) || 0) / 1000, Math.max(0, d - 0.2))));
        }
        else if (accion === 'repeat') cicloRepetir();
        else if (accion === 'shuffle') {
          estado.aleatorio = !estado.aleatorio;
          aviso(t(estado.aleatorio ? 'auto.aleatorioSi' : 'auto.aleatorioNo'));
          if (typeof precargarSiguiente === 'function') precargarSiguiente();
        }
        else if (accion === 'like') {
          const c = cancionSonando() || sonandoAhora;
          if (c) marcarFavorito(c);
        }
        else if (accion === 'queueItem') {
          const i = Number(arg);
          if (Number.isInteger(i) && i >= 0 && i < estado.cola.length) mover(i);
        }
        else if (accion === 'queue' || accion === 'list') abrirCola();
        else if (accion === 'duck') { audio.volume = Math.min(audio.volume, 0.2); }
        else if (accion === 'unduck') {
          if (typeof volPoner === 'function') volPoner(_volPuro);
        }
      } catch (e) { /* ordre del cotxe mai trenca la web */ }
      setTimeout(() => autoPublicar(true), 60);
    },
    state: () => autoPublicar(true)
  };
  ['play', 'pause', 'playing', 'seeked', 'durationchange',
   'loadedmetadata', 'ended'].forEach(ev =>
    audio.addEventListener(ev, () => autoPublicar(true)));
  setInterval(() => autoPublicar(false), 1000);
  setTimeout(() => autoPublicar(true), 300);
}
audio.addEventListener('ratechange', publicarPosicionSistema);

/* Escapar para meter texto en HTML.
 *
 * FALTABA la comilla simple, y eso rompía las canciones catalanas: los
 * atributos van con comillas simples (data-res='…') y un título como
 * «Ja t'ho diré» cortaba el atributo, con lo que el JSON de dentro quedaba
 * inválido. El resultado: al darle a play salía «No se ha podido conectar con
 * el servidor» y al darle a «Desar», «falta título o fuente». Los dos errores
 * eran este. */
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

/* El género viene del servidor en castellano («Rock y Alternativo»,
   «Electrónica»…): al pintarlo se traduce si hay clave; si no, tal cual
   (21/12/2026, castellano residual con CA seleccionado). */
function generoVisible(g) {
  const clave = 'genero.' + String(g || '').toLowerCase()
    .normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
  const v = t(clave);
  return v === clave ? g : v;
}


/* ================= VISTAS ================= */
/* ================= VELOCIDAD Y TONO =================
 * Se aplican al elemento <audio> de verdad, que es el que suena. No se toca
 * la máquina de estados del reproductor (lab/SoundDSPlayer.js): solo se le
 * pide que vuelva a aplicar el ritmo cada vez que cambia la canción.
 *
 * «preservesPitch» es lo que decide si el tono se mantiene o no: con él en
 * true, subir la velocidad no convierte a la familia en ardillas. */
const VELOCIDADES = [0.75, 0.9, 1, 1.1, 1.25, 1.5];
let velocidad = 1;
let tonoConservado = true;

function aplicarVelocidad() {
  try {
    audio.playbackRate = velocidad;
    audio.preservesPitch = tonoConservado;
    if ('mozPreservesPitch' in audio) audio.mozPreservesPitch = tonoConservado;
    if ('webkitPreservesPitch' in audio) audio.webkitPreservesPitch = tonoConservado;
  } catch (e) { /* navegadores muy viejos: simplemente no cambia */ }
  const etiqueta = $('vel-actual');
  if (etiqueta) {
    etiqueta.textContent = velocidad === 1
      ? t('vel.normal')
      : t('vel.veces').replace('{n}', String(velocidad).replace('.', ','));
  }
  document.querySelectorAll('#esc-velocidad [data-vel]').forEach(b =>
    b.classList.toggle('activo', Number(b.dataset.vel) === velocidad));
  const cajaTono = $('tono-caja');
  if (cajaTono) cajaTono.hidden = false;
  const interruptor = $('esc-tono');
  if (interruptor) interruptor.checked = tonoConservado;
  try {
    localStorage.setItem('soundds.velocidad', String(velocidad));
    localStorage.setItem('soundds.tono', tonoConservado ? '1' : '0');
  } catch (e) { /* sin localStorage, no pasa nada */ }
  /* Al cambiar la velocidad cambia el ritmo de la barra: se republica. */
  publicarPosicionSistema();
}

function recordarVelocidad() {
  try {
    const v = parseFloat(localStorage.getItem('soundds.velocidad') || '1');
    if (VELOCIDADES.indexOf(v) >= 0) velocidad = v;
    tonoConservado = localStorage.getItem('soundds.tono') !== '0';
  } catch (e) { velocidad = 1; tonoConservado = true; }
  aplicarVelocidad();
}

/* Cada vez que empieza una canción se vuelve a aplicar: el elemento <audio>
   conserva el ritmo, pero una fuente nueva o un móvil raro pueden olvidarse.
   Se engancha a los dos sitios por donde entra una canción: `reproducir` (la
   biblioteca) y `sonarFicha` (resultados, muestras, listas). */
const _reproducirOriginal = window.aplicarVelocidadTrasCargar;
function velTrasCargar() {
  aplicarVelocidad();
}

/* El envoltorio: llama a la función original y luego reaplica el ritmo. */
function envoltorioVelocidad(original) {
  return function () {
    const r = original.apply(this, arguments);
    try { aplicarVelocidad(); } catch (e) { /* si algo va mal, no rompe el play */ }
    return r;
  };
}

/* El ritmo se reaplica cada vez que el elemento cambia de canción o arranca:
   el elemento lo guarda, pero una fuente nueva o un móvil raro pueden
   olvidarlo. */
audio.addEventListener('loadedmetadata', () => {
  try { aplicarVelocidad(); } catch (e) { /* si falla, no rompe nada */ }
});
audio.addEventListener('play', () => {
  try { aplicarVelocidad(); } catch (e) { /* si falla, no rompe nada */ }
});

/* Los botones de velocidad se pintan una vez y se marcan solos. */
function pintarBotonesVelocidad() {
  const caja = $('esc-vel-botones');
  if (!caja) return;
  caja.innerHTML = VELOCIDADES.map(v =>
    `<button class="mini esc-vel" data-vel="${v}"
        aria-label="${t('vel.poner').replace('{n}', String(v))}">${
          v === 1 ? t('vel.normal') : String(v).replace('.', ',') + '×'}</button>`).join('');
  caja.querySelectorAll('[data-vel]').forEach(b => {
    b.onclick = (ev) => {
      ev.stopPropagation();
      velocidad = Number(b.dataset.vel);
      aplicarVelocidad();
    };
  });
}
pintarBotonesVelocidad();

$('esc-tono') && ($('esc-tono').onchange = () => {
  tonoConservado = $('esc-tono').checked;
  aplicarVelocidad();
});

/* ================= SALTAR INTRO / SPONSOR =================
 * Idea de Tamplay (Albert, 24/12/2026): SponsorBlock (gratis) dice dónde
 * están la intro hablada, el sponsor y la autopromoción del vídeo; se
 * empieza después y se saltan durante la reproducción. Si el vídeo trae
 * capítulos y el primero es «Intro», también se salta. Se puede apagar
 * con el interruptor; la preferencia se guarda en este aparato.
 * Los segmentos se piden DESPUÉS de arrancar: la música nunca espera. */
let saltarIntro = true;
try { saltarIntro = localStorage.getItem('soundds.saltarIntro') !== '0'; }
catch (e) { saltarIntro = true; }
let _segmentosSaltar = [];      // [{inicio, fin, categoria}] de esta canción
let _segmentosDe = '';          // id de vídeo al que pertenecen

function pintarInterruptorSaltar() {
  const caja = $('esc-saltar-intro');
  if (caja) caja.checked = saltarIntro;
}
pintarInterruptorSaltar();
$('esc-saltar-intro') && ($('esc-saltar-intro').onchange = () => {
  saltarIntro = $('esc-saltar-intro').checked;
  try {
    localStorage.setItem('soundds.saltarIntro', saltarIntro ? '1' : '0');
  } catch (e) { /* sin localStorage, vale para esta sesión */ }
  if (saltarIntro) aplicarSaltoSegmento();
});

function _idVideoDe(ficha) {
  const ref = String((ficha && (ficha.referencia || ficha.id_externo)) || '');
  if (/^[A-Za-z0-9_-]{11}$/.test(ref)) return ref;
  const m = ref.match(/(?:v=|youtu\.be\/|\/shorts\/|\/embed\/)([A-Za-z0-9_-]{11})/);
  return m ? m[1] : '';
}

function _segmentosDeCapitulos(capitulos) {
  const salida = [];
  for (const c of capitulos || []) {
    const titulo = String(c.titulo || '').trim().toLowerCase();
    if (/^(intro|introducción|introducció|opening)\b/.test(titulo)
        && Number(c.fin) > Number(c.inicio)) {
      salida.push({ inicio: Number(c.inicio) || 0, fin: Number(c.fin),
                    categoria: 'intro' });
    }
  }
  return salida;
}

async function cargarSegmentosSaltar(ficha, resuelto) {
  _segmentosSaltar = _segmentosDeCapitulos(resuelto && resuelto.capitulos);
  const vid = (ficha && ficha.fuente === 'youtube') ? _idVideoDe(ficha) : '';
  _segmentosDe = vid;
  aplicarSaltoSegmento();
  if (!vid || (!saltarIntro && !saltarSilencioFinal)) return;
  try {
    const r = await api('/api/segmentos', { video: vid });
    if (_segmentosDe !== vid) return;      // ya suena otra canción
    const deSponsor = (r && r.segmentos) || [];
    const todos = _segmentosSaltar.concat(deSponsor)
      .sort((a, b) => a.inicio - b.inicio);
    _segmentosSaltar = todos;
    aplicarSaltoSegmento();
  } catch (e) { /* sin segmentos: suena tal cual */ }
}

function aplicarSaltoSegmento() {
  if ((!saltarIntro && !saltarSilencioFinal) || !audio || audio.paused) {
    return false;
  }
  const ahora = audio.currentTime || 0;
  for (const s of _segmentosSaltar) {
    if (s.categoria === 'outro') {
      /* Outro marcado de SponsorBlock, SOLO opt-in (apagado por defecto):
         nunca se salta por la vía genérica de abajo, que buscaría el fin
         del segmento y cortaría la canción igual (24/12/2026). */
      if (saltarSilencioFinal && ahora >= s.inicio - 0.3 && audio.duration &&
          s.fin >= audio.duration - 1.5) {
        siguienteAutomatico();   // créditos marcados: entra la siguiente
        return true;
      }
      continue;
    }
    if (!saltarIntro) continue;
    if (ahora >= s.inicio - 0.3 && ahora < s.fin - 0.5) {
      try { player.seekTo(s.fin + 0.05); } catch (e) { return false; }
      return true;
    }
  }
  return false;
}
audio.addEventListener('timeupdate', () => { aplicarSaltoSegmento(); });

/* Muestras de 10 segundos sobre la cola que haya ahora mismo. */
$('esc-muestras') && ($('esc-muestras').onclick = async () => {
  if (enMuestras()) { pararMuestras(); return; }
  const canciones = (estado.cola && estado.cola.length)
    ? estado.cola.slice()
    : biblioteca.slice();
  await empezarMuestras(canciones, 'cola');
});

/* ================= MUESTRAS DE 10 SEGUNDOS =================
 * Recorrer una lista oyendo 10 segundos de cada canción. La cola de siempre
 * se guarda y se recupera al terminar: nadie pierde lo que estaba sonando. */
const MUESTRA_SEGUNDOS = 10;
let muestras = null;           // {cola:[...], indice, de:quien} o null
let _muestraT = null;

function enMuestras() { return !!muestras; }

async function empezarMuestras(canciones, desde) {
  if (enMuestras()) { pararMuestras(); return; }
  if (!canciones || !canciones.length) { aviso(t('muestras.vacia'), true); return; }
  muestras = { cola: estado.cola.slice(), indice: estado.indice, fuente: desde };
  estado.cola = canciones.slice();
  notifListaActual = '';
  estado.indice = 0;
  aviso(t('muestras.empiezan'));
  await sonarFicha(estado.cola[0], { muestra: true });
  _programarMuestra();
}

/* El paso de muestras se programa con un temporizador que se limpia SIEMPRE
   antes de programar el siguiente: si no, dos pulsaciones rápidas dejan dos
   temporizadores vivos y la muestra salta de dos en dos. */
function _programarMuestra() {
  clearTimeout(_muestraT);
  if (!enMuestras()) return;
  _muestraT = setTimeout(async () => {
    if (!enMuestras()) return;
    const sig = siguienteMuestra(estado.indice, estado.cola.length);
    if (sig < 0) {
      aviso(t('muestras.acaban'));
      pararMuestras();
      return;
    }
    estado.indice = sig;
    await sonarFicha(estado.cola[sig], { muestra: true });
    _programarMuestra();
  }, MUESTRA_SEGUNDOS * 1000);
}

function pararMuestras() {
  if (clearTimeout) clearTimeout(_muestraT);
  if (!muestras) return;
  const viejo = muestras;
  muestras = null;
  estado.cola = viejo.cola;
  estado.indice = viejo.indice >= 0 ? viejo.indice : 0;
  aviso(t('muestras.paradas'));
  if (viejo.cola.length) sonarFicha(estado.cola[estado.indice]);
  else { pararSonido(); pintarPlayerVacia(); }
  pintarSiguiente();
}

/* ================= HITOS Y CALENDARIO MUSICAL (fase 2) =================
 * Todo sale del servidor, que solo devuelve lo que se puede afirmar con los
 * eventos reales de esta cuenta. Si no hay datos, se dice: no se inventa. */
async function pintarHitos() {
  const lista = $('hitos-lista');
  const cal = $('hitos-calendario');
  const vacio = $('hitos-vacio');
  if (!lista || !cal) return;
  lista.innerHTML = `<div class="vacio">${t('buscar.buscando')}</div>`;
  cal.innerHTML = '';
  let r, c;
  try {
    r = await api('/api/experience/hitos');
    c = await api('/api/experience/calendario');
  } catch (e) {
    lista.innerHTML = '';
    return;
  }
  const hitos = (r && r.hitos) || [];
  if (!hitos.length) {
    lista.innerHTML = '';
    vacio.hidden = false;
  } else {
    vacio.hidden = true;
    lista.innerHTML = hitos.map(h => {
      const texto = t('hitos.' + h.tipo) || '';
      const detalle = h.titulo
        ? esc(h.titulo) + (h.artista ? ' · ' + esc(h.artista) : '')
        : (h.artista ? esc(h.artista) : '');
      return `<div class="hito">
        <strong class="hito-tit">${esc(texto)}</strong>
        ${detalle ? `<span class="hito-detalle">${detalle}</span>` : ''}
        <span class="ayuda">${_hitoHuella(h)}</span>
      </div>`;
    }).join('');
  }
  const dias = (c && c.calendario && c.calendario.dias) || [];
  if (!dias.length) {
    cal.innerHTML = `<div class="vacio">${t('hitos.sinCalendario')}</div>`;
    return;
  }
  const porMes = {};
  dias.forEach(d => {
    const k = d.fecha.slice(0, 7);
    const m = porMes[k] || (porMes[k] = { minutos: 0, dias: 0, alturas: [] });
    m.minutos += d.minutos;
    m.dias += 1;
    m.alturas.push(d.minutos);
  });
  cal.innerHTML = Object.keys(porMes).sort().map(k => {
    const m = porMes[k];
    const barras = m.alturas.map(min =>
      `<span class="barra-dia" style="height:${
          Math.max(5, Math.min(100, Math.round(min * 3)))}%"></span>`).join('');
    return `<div class="mes-musical">
      <strong>${k}</strong>
      <span class="ayuda">${t('hitos.diasConMusica').replace('{n}', m.dias)}
        · ${t('hitos.minutos').replace('{n}', String(Math.round(m.minutos)))}</span>
      <div class="mes-barras" aria-hidden="true">${barras}</div>
    </div>`;
  }).join('');
}

function _hitoHuella(h) {
  const hh = h.huella || {};
  if (h.tipo === 'horas_de_musica' && hh.horas) {
    return t('hitos.hhoras').replace('{n}', String(Math.round(hh.horas)));
  }
  if (hh.veces) return t('hitos.hveces').replace('{n}', hh.veces);
  if (hh.minutos) return t('hitos.hminutos').replace('{n}',
                                                    String(Math.round(hh.minutos)));
  return '';
}

/* ================= LA COLA: QUITAR Y REORDENAR =================
 * Quitar ya existía. Reordenar es mover una canción dentro de la cola, y
 * tiene que reflejarse en la siguiente/anterior y en lo que se ve. */
function moverCola(de, a) {
  if (!estado.cola.length) return;
  // La cuenta de los índices está en js/cola.js, que se prueba con node.
  const r = moverIndice(estado.cola, de, a, estado.indice);
  estado.cola = r.cola;
  estado.indice = r.indice;
  abrirCola();
  pintarSiguiente();
}

/* ================= FICHAS DE ARTISTA Y DE ÁLBUM =================
 * Se llega tocando el artista o el álbum de una tarjeta. Todo se pide al
 * servidor, que responde con lo de casa y (si encaja) un poco de fuera. */
let fichaArtista = null;      // nombre del artista abierto
let fichaAlbum = null;        // {artista, album}

async function abrirArtista(nombre) {
  if (!nombre) return;
  fichaArtista = nombre;
  fichaAlbum = null;
  irA('artista');
  const caja = $('artista-contenido');
  const cab = $('ficha-cabecera');
  cab.innerHTML = '';
  caja.innerHTML = `<div class="vacio">${t('buscar.buscando')}</div>`;
  let r;
  try { r = await api('/api/artista?nombre=' + encodeURIComponent(nombre)); }
  catch (e) { caja.innerHTML = ''; return; }
  if (fichaArtista !== nombre) return;      // se abrió otra ficha mientras
  cab.innerHTML = fichaCabeceraArtista(r.artista);
  caja.innerHTML = fichaCuerpoArtista(r.artista);
  enlazarFichas(caja);
  bioPoner(nombre);
}

function fichaCabeceraArtista(a) {
  if (!a.total) {
    return `<h2 class="vista-tit">${esc(a.nombre)}</h2>
      <p class="ayuda">${t('fichas.sinCanciones')}</p>`;
  }
  const ext = a.externo
    ? `<p class="ayuda">${esc([a.externo.pais, a.externo.tipo,
        a.externo.desde && a.externo.desde !== '' ? a.externo.desde : '',
        a.externo.desde && a.externo.hasta ? '–' : '',
        a.externo.hasta].filter(Boolean).join(' · '))}</p>`
    : `<p class="ayuda">${t('fichas.sinDatosFuera')}</p>`;
  /* Las emisoras de este artista, si el directorio comunitario las tiene
     (Albert, 08/12/2026: «emissores per artista»). */
  const radio = `<button class="mini" data-rad-artista="${esc(a.nombre)}"
      data-i18n-title="fichas.emisorasArtista">📻 ${t('fichas.emisorasArtista')}</button>`;
  return `<h2 class="vista-tit">${esc(a.nombre)}</h2>
    <p class="ayuda">${t('fichas.cancionesN').replace('{n}', a.total)}</p>
    ${ext}
    <p class="ficha-acciones">${radio}</p>`;
}

function fichaCuerpoArtista(a) {
  if (!a.total) return '';
  const partes = [];
  if (a.albumes.length) {
    partes.push(`<h3 class="vista-sub">${t('fichas.albumes')}</h3>
      <div class="rejilla">${a.albumes.map(d => `
        <div class="tarjeta" data-album="${esc(d.album)}"
             data-artista-album="${esc(a.nombre)}">
          <img src="${portada({ portada: d.portada })}" alt="" ${FALLA_CARATULA}>
          <div class="tarjeta-cuerpo">
            <div class="tarjeta-tit">${esc(d.album)}</div>
            <div class="tarjeta-sub">${t('fichas.cancionesN').replace('{n}', d.canciones)}</div>
          </div>
        </div>`).join('')}</div>`);
  }
  if (a.albumes_fuera.length) {
    partes.push(`<h3 class="vista-sub">${t('fichas.discografiaFuera')}</h3>
      <ul class="ayuda">${a.albumes_fuera.slice(0, 8).map(g =>
        `<li>${esc(g.titulo)}${g.anio ? ' · ' + esc(g.anio) : ''}</li>`).join('')}</ul>`);
  }
  partes.push(`<h3 class="vista-sub">${t('fichas.canciones')}</h3>`);
  partes.push(`<div id="ficha-canciones" class="rejilla">${
    a.canciones.map(c => tarjetaFichaHTML(c)).join('')}</div>`);
  return partes.join('');
}

async function abrirAlbum(artista, album) {
  if (!artista || !album) return;
  fichaAlbum = { artista: artista, album: album };
  fichaArtista = null;
  irA('album');
  const caja = $('ficha-contenido-b');
  const cab = $('ficha-cabecera-b');
  caja.innerHTML = `<div class="vacio">${t('buscar.buscando')}</div>`;
  cab.innerHTML = '';
  let r;
  try {
    r = await api('/api/album?artista=' + encodeURIComponent(artista) +
                  '&album=' + encodeURIComponent(album));
  } catch (e) { caja.innerHTML = ''; return; }
  if (fichaAlbum && (fichaAlbum.artista !== artista || fichaAlbum.album !== album)) return;
  if (!r.ok) {
    cab.innerHTML = `<h2 class="vista-tit">${esc(album)}</h2>`;
    caja.innerHTML = `<p class="ayuda">${t('fichas.albumNoEsta')}</p>`;
    return;
  }
  cab.innerHTML = `<h2 class="vista-tit">${esc(r.album.album)}</h2>
    <p class="ayuda">${esc(r.album.artista)} ·
      ${t('fichas.cancionesN').replace('{n}', r.album.total)}</p>`;
  caja.innerHTML = `<div class="rejilla">${
    r.album.canciones.map(c => tarjetaFichaHTML(c, r.album.artista)).join('')}</div>`;
  enlazarFichas(caja);
}

/* Tarjeta de canción dentro de una ficha: reproduce y, si no está en la
   biblioteca, primero guarda la ficha (como al añadir a una lista). */
function tarjetaFichaHTML(c, artistaFicha) {
  const i = biblioteca.findIndex(x => x.id === c.id);
  const enCasa = i >= 0;
  const art = artistaFicha || c.artista;
  return `<div class="tarjeta" ${enCasa ? `data-i="${i}"` : 'data-ficha="1"'}
      data-cancion="${esc(c.id)}">
    <img src="${portada(c)}" alt="" ${FALLA_CARATULA}>
    <div class="tarjeta-cuerpo">
      <div class="tarjeta-tit">${esc(c.titulo)}</div>
      <div class="tarjeta-sub">${esc(c.artista || art)}</div>
    </div>
    ${enCasa ? `<button class="tarjeta-fav" data-fav="${c.id}" aria-label="${t('nav.fav')}">♥</button>` : ''}
  </div>`;
}

function enlazarFichas(caja) {
  if (!caja) return;
  caja.querySelectorAll('[data-artista]').forEach(el => {
    el.onclick = (ev) => { ev.stopPropagation(); abrirArtista(el.dataset.artista); };
  });
  caja.querySelectorAll('[data-artista-album]').forEach(el => {
    el.onclick = (ev) => {
      ev.stopPropagation();
      abrirAlbum(el.dataset.artistaAlbum, el.dataset.album);
    };
  });
  enlazar(caja);
}

/* Tocar el artista o el álbum de una tarjeta: se intercepta en CAPTURA para
   que no salte también el «reproducir» de la tarjeta. */
document.addEventListener('click', (ev) => {
  if (!ev.target || !ev.target.closest) return;
  const artista = ev.target.closest('[data-artista]');
  if (artista && artista.dataset.artista) {
    ev.preventDefault(); ev.stopPropagation();
    abrirArtista(artista.dataset.artista);
    return;
  }
  const album = ev.target.closest('[data-album]');
  if (album && album.dataset.artistaAlbum) {
    ev.preventDefault(); ev.stopPropagation();
    abrirAlbum(album.dataset.artistaAlbum, album.dataset.album);
  }
  /* Las emisoras de un artista: desde la ficha o desde cualquier tarjeta. */
  const radios = ev.target.closest('[data-rad-artista]');
  if (radios && radios.dataset.radArtista) {
    ev.preventDefault(); ev.stopPropagation();
    radArtistaAbrir(radios.dataset.radArtista);
  }
}, true);

/* Enriquecer la biblioteca desde administración: primero se ve (modo seco) y
   luego se aplica. Lo escribe el servidor, con las mismas reglas siempre. */
async function enriquecer(seco) {
  const estado = $('bib-enriquecer-estado');
  estado.hidden = false;
  /* «Ver» mira 25 (para leerlo con calma); «Aplicar» recorre TODAS las que
     faltan, de 100 en 100, hasta que no quede ninguna. Antes había que darle
     veinte veces al botón para una biblioteca grande (Albert, 06/12/2026). */
  const limite = seco ? 25 : 100;
  estado.textContent = t('buscar.buscando');
  let r = null;
  try {
    if (!seco) {
      let vueltas = 0;
  let seguidas = 0;
      while (vueltas < 40) {
        vueltas += 1;
        const tanda = await api('/api/admin/biblioteca-enriquecer',
                                { seco: false, limite: limite });
        if (!r) r = tanda;
        else {                      // se suman los totales de cada tanda
          r.revisadas += tanda.revisadas || 0;
          r.completadas += tanda.completadas || 0;
          r.ambiguas += tanda.ambiguas || 0;
          r.sinCoincidencia = (r.sinCoincidencia || 0) + (tanda.sinCoincidencia || 0);
          r.cambios = (r.cambios || []).concat(tanda.cambios || []).slice(0, 60);
        }
        estado.textContent = t('buscar.buscando') + ' ' + (r.revisadas || 0)
          + ' · ' + t('bib.enriquecerQuedan') + ' ' + (tanda.quedaban || 0);
        if (!tanda.quedaban) break;
        /* Tres tandas seguidas sin completar nada: las que quedan no se
           pueden completar. Dar más vueltas no consigue nada. */
        seguidas = tanda.completadas ? 0 : seguidas + 1;
        if (seguidas >= 3) break;
      }
    } else {
      r = await api('/api/admin/biblioteca-enriquecer',
                    { seco: true, limite: limite });
    }
  } catch (e) { estado.textContent = t('err.red'); return; }
  const partes = [
    t('bib.enriquecerRevisadas') + ' ' + (r.revisadas || 0),
    t('bib.enriquecerCompletas') + ' ' + (r.completadas || 0),
    t('bib.enriquecerAmbiguas') + ' ' + (r.ambiguas || 0)
  ];
  if (r.sinCoincidencia) {
    partes.push(t('bib.enriquecerSinHallar') + ' ' + r.sinCoincidencia);
  }
  if (r.quedaban) {
    partes.push(t('bib.enriquecerQuedan') + ' ' + r.quedaban);
  }
  /* La lista de QUÉ cambiaría, canción por canción: sin esto el botón
     «Ver qué cambiaría» solo enseñaba números y no se entendía qué iba a
     pasar (Albert, 06/12/2026: «¿qué cambiará de qué?»). */
  const cambios = (r.cambios || []).filter(c => c && c.campos && Object.keys(c.campos).length);
  let lista = '';
  if (cambios.length) {
    const nombreCampo = (k) => t('bib.enriquecer.campo.' + k) || k;
    lista = '<b class="enr-tit">' + esc(seco ? t('bib.enriquecer.queCambiaria')
                                             : t('bib.enriquecer.aplicado')) + '</b><ul class="enr-lista">'
      + cambios.map((c) => {
          const campos = Object.keys(c.campos).map(nombreCampo).join(', ');
          return '<li><b>' + esc(c.titulo || '') + '</b>'
            + (c.artista ? ' <i>' + esc(c.artista) + '</i>' : '')
            + '<span>' + esc(t(seco ? 'bib.enriquecer.seRellenan' : 'bib.enriquecer.quedo')) + ' ' + esc(campos)
            + (c.fuente ? ' · ' + esc(c.fuente) : '') + '</span></li>';
        }).join('') + '</ul>';
  } else if (r.revisadas && !r.completadas) {
    /* No se pudo completar ninguna: NO es lo mismo que «ya estaba todo
       puesto». Se dice qué pasó (Albert, 07/12/2026). */
    lista = '<b class="enr-tit">' + esc(t('bib.enriquecer.noSePuede')
      .replace('{a}', r.ambiguas || 0)
      .replace('{s}', r.sinCoincidencia || 0)) + '</b>';
  } else if (r.revisadas) {
    lista = '<b class="enr-tit">' + esc(t('bib.enriquecer.nada')) + '</b>';
  }
  estado.innerHTML = partes.join(' · ') + lista;
  aviso(partes.join(' · '));
  if (!seco && r.completadas) {
    await cargarBiblioteca();
    pintarTodo();
  }
}
$('bib-enriquecer-ver') && ($('bib-enriquecer-ver').onclick =
  () => enriquecer(true));
bibBuscarEnlazar();          // el buscador de la biblioteca, conectado
/* ---------- completar metadatos EN SEGUNDO PLANO (servidor) ----------
   Antes el navegador daba vueltas tanda a tanda: si cerrabas la pestaña se
   paraba y te pasabas un cuarto de hora mirando (Albert, 07/12/2026). */
let _loteT = null;

function _loteTexto(r) {
  if (!r) return '';
  const cambia = (s) => s.replace('{r}', r.revisadas || 0)
                           .replace('{c}', r.completadas || 0)
                           .replace('{q}', r.quedan || 0)
                           .replace('{a}', r.ambiguas || 0)
                           .replace('{e}', (r.error || '').slice(0, 120));
  if (r.estado === 'trabajando') return cambia(t('bib.lote.trabajando'));
  if (r.estado === 'acabado') return cambia(t('bib.lote.acabado'));
  if (r.estado === 'error') return cambia(t('bib.lote.error'));
  return cambia(t('bib.lote.parado'));
}

function _lotePararDeMirar() {
  if (_loteT) { clearInterval(_loteT); _loteT = null; }
  const bp = $('bib-enriquecer-parar');
  if (bp) bp.hidden = true;
}

function _loteMirar() {
  api('/api/admin/metadatos-lote', {}).then((r) => {
    if (!r || !r.ok) { _lotePararDeMirar(); return; }
    const estado = $('bib-enriquecer-estado');
    if (estado) { estado.hidden = false; estado.textContent = _loteTexto(r); }
    const bp = $('bib-enriquecer-parar');
    if (bp) bp.hidden = r.estado !== 'trabajando';
    if (r.estado === 'trabajando') {
      api('/api/biblioteca', {}).then((b) => {
        if (b && b.canciones) { biblioteca = b.canciones; }
      }).catch(() => {});
    } else {
      cargarBiblioteca().then(pintarTodo).catch(() => {});
      _lotePararDeMirar();
    }
  }).catch(() => {});
}

if ($('bib-enriquecer-lote')) $('bib-enriquecer-lote').onclick = async () => {
  const boton = $('bib-enriquecer-lote');
  boton.disabled = true;
  try {
    const r = await api('/api/admin/metadatos-lote', { accion: 'empezar' });
    if (r && r.ok) {
      _lotePararDeMirar();
      _loteT = setInterval(_loteMirar, 2500);
      _loteMirar();
      if (r.yaEstaba) aviso(t('bib.lote.trabajando')
        .replace('{r}', r.revisadas || 0).replace('{c}', r.completadas || 0)
        .replace('{q}', r.quedan || 0));
    }
  } catch (e) {
    const est = $('bib-enriquecer-estado');
    if (est) { est.hidden = false; est.textContent = t('err.red'); }
  }
  boton.disabled = false;
};
if ($('bib-enriquecer-parar')) $('bib-enriquecer-parar').onclick = async () => {
  await api('/api/admin/metadatos-lote', { accion: 'parar' }).catch(() => {});
  _lotePararDeMirar();
};

$('bib-enriquecer-aplicar') && ($('bib-enriquecer-aplicar').onclick =
  () => enriquecer(false));

/* ================= SUBIR MÚSICA (panel de admin) =================
 * El HTML llevaba años con la zona de subida y el formulario puestos, y el
 * servidor con su endpoint (`/api/admin/subir-audio`), pero NADA los
 * conectaba: la pestaña «Música» de Administración no hacía nada al pulsarla
 * (Albert, 06/12/2026). Aquí se unen, y de paso se puede poner el GÉNERO a
 * mano, que es lo que alimenta las «Vibraciones» de Buscar.
 */
const musicaSubiendo = { total: 0, hechas: 0 };

/* «Artista - Título.mp3» se separa solo (como hace el servidor al detectar). */
function partirNombre(fichero) {
  const base = String(fichero || '').replace(/\.[^.]+$/, '');
  const sep = base.indexOf(' - ');
  if (sep > 0) return { artista: base.slice(0, sep).trim(), titulo: base.slice(sep + 3).trim() };
  return { artista: '', titulo: base.trim() };
}

async function musicaSubirUno(fichero, campos) {
  const q = new URLSearchParams({
    nombre: fichero.name || 'cancion.mp3',
    titulo: campos.titulo || '',
    artista: campos.artista || '',
    album: campos.album || '',
    genero: campos.genero || '',
    anio: campos.anio || ''
  });
  const r = await fetch('/api/admin/subir-audio?' + q.toString(), {
    method: 'POST', credentials: 'same-origin',
    headers: { 'Content-Type': 'application/octet-stream' },
    body: fichero
  });
  const j = await r.json().catch(() => ({}));
  if (!j.ok) throw new Error(j.error || t('err.red'));
  return j.cancion;
}

function musicaProgreso(texto) {
  const caja = $('musica-progreso');
  if (!caja) return;
  caja.hidden = false;
  caja.textContent = texto;
}

async function musicaSubir(ficheros) {
  const lista = Array.from(ficheros || []);
  if (!lista.length) return;
  const titulo = ($('mu-titulo') || {}).value || '';
  const artista = ($('mu-artista') || {}).value || '';
  const album = ($('mu-album') || {}).value || '';
  const genero = ($('mu-genero') || {}).value || '';
  const anio = ($('mu-anio') || {}).value || '';
  musicaSubiendo.total = lista.length;
  musicaSubiendo.hechas = 0;
  let subidas = 0;
  for (const f of lista) {
    const partes = (lista.length > 1 || !titulo) ? partirNombre(f.name) : { artista: artista, titulo: titulo };
    musicaProgreso(t('buscar.buscando') + ' ' + f.name + ' (' + (musicaSubiendo.hechas + 1)
                   + '/' + musicaSubiendo.total + ')');
    try {
      await musicaSubirUno(f, {
        titulo: (lista.length > 1 ? partes.titulo : titulo) || partes.titulo,
        artista: (lista.length > 1 ? partes.artista : artista) || partes.artista,
        album: album, genero: genero, anio: anio
      });
      subidas += 1;
    } catch (e) {
      aviso(String(e.message || e).slice(0, 120), true);
    }
    musicaSubiendo.hechas += 1;
  }
  musicaProgreso(t('bib.enriquecerCompletas') + ' ' + subidas + '/' + musicaSubiendo.total);
  const campo = $('musica-input');
  if (campo) campo.value = '';
  /* la biblioteca se refresca: lo nuevo tiene que verse ya, no al recargar */
  try { await cargarBiblioteca(); } catch (e) {}
  pintarTodo();
}

if ($('musica-elegir') && $('musica-input')) {
  $('musica-elegir').onclick = () => $('musica-input').click();
  $('musica-input').onchange = (ev) => musicaSubir(ev.target.files);
}
if ($('musica-subir')) {
  /* El botón del formulario sube lo elegido con los campos escritos a mano */
  $('musica-subir').onclick = async (ev) => {
    ev.preventDefault();
    const campo = $('musica-input');
    if (campo && campo.files && campo.files.length) return musicaSubir(campo.files);
    $('musica-input').click();
  };
}
if ($('form-musica')) {
  $('form-musica').onsubmit = (ev) => ev.preventDefault();
}

/* ---------- el resolvedor de casa (panel de Sistema) ----------
   ESTAS TRES DECLARACIONES VAN FUERA DEL `if ($('musica-detectar')` DE
   ABAJO A POSTA. Dentro quedaban en un ámbito de bloque: `entrar()` llama
   a `casaEstado()` y no la veía, así que moría con «casaEstado is not
   defined» justo ANTES de pintar la biblioteca. El `catch` de
   comprobarSesion se lo tragaba en silencio y la app se quedaba con la
   biblioteca vacía sin decir nada (07/12/2026). */
const _casa = (id) => document.getElementById(id);
const _casaAviso = (texto) => {
  const caja = _casa('casa-estado');
  if (!caja) return;
  caja.hidden = !texto;
  caja.textContent = texto || '';
};

async function casaEstado() {
  if (!_casa('casa-url')) return;
  if (!usuario || usuario.rol !== 'admin') return;  /* sin esto: 403 en el log en cada entrada */
  let r = null;
  try {
    /* SIN SEGUNDO ARGUMENTO: `api()` manda GET y el servidor devuelve el
       estado. Con `{}` mandaba POST, el servidor lo interpretaba como
       «guardar» con los campos vacíos y contestaba 400 (tres veces la
       madrugada del 18/12/2026); el panel se tragaba el error y no pintaba
       ni «vivo» ni «configurado». */
    r = await api('/api/admin/resolver-casa');
  } catch (e) { return; }
  if (!r || !r.ok) return;
  if (!r.configurado) {
    _casaAviso(t('casa.sinConfigurar'));
    return;
  }
  _casa('casa-url').value = r.url || '';
  _casaAviso(r.vivo ? t('casa.vivo') : (t('casa.muerto')));
}

if ($('musica-detectar')) {
if (_casa('casa-probar')) _casa('casa-probar').onclick = async () => {
  const url = (_casa('casa-url') || {}).value || '';
  const token = (_casa('casa-token') || {}).value || '';
  _casaAviso(t('buscar.buscando'));
  try {
    const r = await api('/api/admin/resolver-casa',
                        { accion: 'probar', url: url, token: token });
    _casaAviso(r.ok ? t('casa.vivo')
                    : (r.error || t('casa.muerto')));
  } catch (e) { _casaAviso(t('casa.muerto')); }
};
if (_casa('casa-guardar')) _casa('casa-guardar').onclick = async () => {
  const url = (_casa('casa-url') || {}).value || '';
  const token = (_casa('casa-token') || {}).value || '';
  const clave = (_casa('casa-clave') || {}).value || '';
  try {
    const r = await api('/api/admin/resolver-casa',
                        { accion: 'guardar', url: url, token: token,
                          clave: clave });
    _casaAviso(r.ok ? t('casa.guardado') : (r.error || t('err.red')));
  } catch (e) { _casaAviso(t('err.red')); }
};
if (_casa('casa-quitar')) _casa('casa-quitar').onclick = async () => {
  await api('/api/admin/resolver-casa', { accion: 'quitar' }).catch(() => {});
  const c = _casa('casa-token'); if (c) c.value = '';
  _casaAviso(t('casa.quitado'));
};

$('musica-detectar').onclick = async () => {
    musicaProgreso(t('buscar.buscando'));
    try {
      const r = await api('/api/admin/detectar-musica', {});
      const cuantas = Array.isArray(r.nuevas) ? r.nuevas.length : (r.nuevas || 0);
      musicaProgreso(t('admin.musicaDetectar') + ': ' + cuantas);
      await cargarBiblioteca();
      pintarTodo();
    } catch (e) { musicaProgreso(t('err.red')); }
  };
}
/* soltar ficheros en la zona de subida */
if ($('musica-zona')) {
  ['dragover', 'drop'].forEach((tipo) => {
    $('musica-zona').addEventListener(tipo, (ev) => {
      ev.preventDefault();
      if (tipo === 'drop' && ev.dataTransfer && ev.dataTransfer.files.length) {
        musicaSubir(ev.dataTransfer.files);
      }
    });
  });
}

/* ================= ESTADOS DE OAUTH (los cuatro, distinguidos) =======
 * No es lo mismo no haber puesto credenciales que tenerlas puestas sin
 * comprobar. La interfaz lo dice con palabras, no con un punto de color. */
const OAUTH_ESTADOS = {
  no_configurado: ['oauth.eNoConfigurado', 'sin'],
  guardado: ['oauth.eGuardado', 'puesto'],
  verificado: ['oauth.eVerificado', 'ok'],
  verificado_extremo: ['oauth.eVerificadoExtremo', 'ok']
};

function pintarEstadoOAuth(proveedor, est) {
  const badge = $('oauth-' + proveedor + '-estado');
  const detalle = $('oauth-' + proveedor + '-detalle');
  const clave = (OAUTH_ESTADOS[est.estado] || OAUTH_ESTADOS.no_configurado)[0];
  const clase = (OAUTH_ESTADOS[est.estado] || OAUTH_ESTADOS.no_configurado)[1];
  if (badge) {
    badge.className = 'oauth-estado ' + clase;
    badge.textContent = t(clave);
  }
  if (detalle) {
    detalle.textContent = est.estado === 'no_configurado'
      ? t('oauth.sinCredenciales')
      : (t('oauth.pista') + ' ' + (est.pista || '') + ' · ' +
         t('oauth.guardadoEn') + ' ' + (est.guardado_en || '—'));
  }
}

/* Guardar las credenciales de un proveedor. La clave vacía = no cambiar. */
async function oauthGuardar(proveedor) {
  const cid = $('oauth-' + proveedor + '-cid').value.trim();
  const secreto = $('oauth-' + proveedor + '-secreto').value;
  const tenant = $('oauth-' + proveedor + '-tenant');
  const cuerpo = {};
  if (cid) cuerpo.client_id = cid;
  if (secreto) cuerpo.client_secret = secreto;
  if (tenant && tenant.value.trim()) cuerpo.tenant_id = tenant.value.trim();
  if (!cid && !secreto) {
    aviso(t('oauth.nadaQueGuardar'), true);
    return;
  }
  let r;
  try {
    r = await api('/api/admin/oauth/' + proveedor, cuerpo);
  } catch (e) { aviso(t('err.red'), true); return; }
  if (r.ok) {
    aviso(t('oauth.guardado'));
    $('oauth-' + proveedor + '-secreto').value = '';
    pintarEstadoOAuth(proveedor, r.estado);
  } else {
    aviso(r.error || t('err.red'), true);
  }
}

/* Borrar la configuración de un proveedor, con confirmación. */
async function oauthBorrar(proveedor) {
  if (!confirm(t('oauth.confirmarBorrar'))) return;
  let r;
  try { r = await api('/api/admin/oauth/' + proveedor, { borrar: 1 }); }
  catch (e) { aviso(t('err.red'), true); return; }
  if (r.ok) {
    aviso(t('oauth.borrado'));
    $('oauth-' + proveedor + '-cid').value = '';
    $('oauth-' + proveedor + '-secreto').value = '';
    pintarEstadoOAuth(proveedor, r.estado);
  }
}

['google', 'microsoft'].forEach(p => {
  const bG = $('oauth-' + p + '-guardar');
  const bB = $('oauth-' + p + '-borrar');
  if (bG) bG.onclick = () => oauthGuardar(p);
  if (bB) bB.onclick = () => oauthBorrar(p);
});

/* ================= SMTP EN ADMIN ================= */
async function smtpCargar() {
  let r;
  try { r = await api('/api/admin/smtp'); } catch (e) { return; }
  const s = r.smtp || {};
  if ($('smtp-host')) $('smtp-host').value = s.host || '';
  if ($('smtp-puerto')) $('smtp-puerto').value = s.puerto || '';
  if ($('smtp-usuario')) $('smtp-usuario').value = s.usuario || '';
  if ($('smtp-from')) $('smtp-from').value = s.from || '';
  if ($('smtp-tls')) $('smtp-tls').checked = !!s.tls;
  const estado = $('smtp-estado');
  if (estado) {
    if (!s.clave_puesta) {
      estado.textContent = t('smtp.sinClave');
      estado.className = 'ayuda';
    } else if (s.listo) {
      estado.textContent = t('smtp.listo');
      estado.className = 'ayuda ok';
    } else {
      estado.textContent = t('smtp.incompleto');
      estado.className = 'ayuda';
    }
  }
}

async function smtpGuardarDatos() {
  const cuerpo = {
    host: $('smtp-host').value.trim(),
    puerto: parseInt($('smtp-puerto').value || '0', 10),
    usuario: $('smtp-usuario').value.trim(),
    from: $('smtp-from').value.trim(),
    tls: $('smtp-tls').checked ? 1 : 0
  };
  const clave = $('smtp-clave').value;
  if (clave) cuerpo.clave = clave;
  let r;
  try { r = await api('/api/admin/smtp', cuerpo); }
  catch (e) { aviso(t('err.red'), true); return; }
  if (r.ok) {
    aviso(t('smtp.guardado'));
    $('smtp-clave').value = '';
    smtpCargar();
  } else {
    aviso(r.error || t('err.red'), true);
  }
}

/* Comprueba la conexión SIN enviar ningún correo. */
async function smtpProbar() {
  const estado = $('smtp-estado');
  estado.hidden = false;
  estado.textContent = t('smtp.probando');
  let r;
  try { r = await api('/api/admin/smtp-probar', {}); }
  catch (e) { estado.textContent = t('err.red'); return; }
  if (r.ok) {
    estado.textContent = t('smtp.conexionOk');
    estado.className = 'ayuda ok';
    aviso(t('smtp.conexionOk'));
  } else {
    estado.textContent = r.error || t('smtp.conexionMal');
    estado.className = 'ayuda mal';
    aviso(r.error || t('smtp.conexionMal'), true);
  }
}

$('smtp-guardar') && ($('smtp-guardar').onclick = smtpGuardarDatos);
$('smtp-probar') && ($('smtp-probar').onclick = smtpProbar);

/* ================= PROVEEDORES DE IA =================
 * Mismo patrón que el correo: las claves se guardan en el servidor
 * (datos/ia.json), fuera del repositorio y fuera del paquete de despliegue.
 * El navegador NUNCA recibe una clave: solo sabe si está puesta.
 *
 * En cuanto se guarda, el orquestador se recarga en caliente: no hay que
 * reiniciar el contenedor para que un proveedor entre o salga.
 */
const IA_NOMBRES = ['groq', 'nvidia', 'freeinference',
                    'freellmapi', 'runcomputer', 'vireonix'];
const IA_CONOCIDOS = ['groq', 'nvidia', 'freeinference'];

function iaDatos() {
  const filas = {};
  IA_NOMBRES.forEach(n => {
    const fila = $('ia-' + n);
    if (!fila) return;
    filas[n] = {
      url: (fila.querySelector('.ia-url').value || '').trim(),
      modelo: (fila.querySelector('.ia-modelo').value || '').trim(),
      clave: fila.querySelector('.ia-clave').value || ''
    };
  });
  return filas;
}

async function iaCargar() {
  let r;
  try { r = await api('/api/admin/ia-claves'); } catch (e) { return; }
  const d = r.ia || {};
  const provs = d.proveedores || {};
  const caja = $('ia-proveedores');
  if (!caja) return;
  /* El orden guardado manda: los que falten se añaden al final. */
  const orden = (d.orden && d.orden.length ? d.orden.slice() : IA_NOMBRES.slice())
      .concat(IA_NOMBRES.filter(n => (d.orden || []).indexOf(n) < 0));
  const vistos = [];
  caja.innerHTML = orden.map(n => {
    if (vistos.indexOf(n) >= 0) return '';
    vistos.push(n);
    const p = provs[n] || {};
    const conocido = IA_CONOCIDOS.indexOf(n) >= 0;
    const puesto = p.clave_puesta;
    return `
      <div class="ia-fila" id="ia-${n}">
        <div class="ia-cab">
          <b>${n}</b>
          ${conocido ? '<span class="suave" data-i18n="ia.lista">' + t('ia.lista') + '</span>' : ''}
          <span class="${puesto ? 'ok' : 'suave'}" id="ia-${n}-estado">
            ${puesto ? t('ia.clavePuesta') : t('ia.sinClave')}
          </span>
        </div>
        ${conocido ? '' : `<input class="ia-url ancho" type="text" maxlength="200"
            placeholder="${t('ia.phUrl')}" value="${esc(p.url || '')}">`}
        <input class="ia-modelo ancho" type="text" maxlength="80"
            placeholder="${t('ia.phModelo')}" value="${esc(p.modelo || '')}">
        <input class="ia-clave ancho" type="password" maxlength="300" autocomplete="new-password"
            placeholder="${puesto ? t('ia.phClaveHay') : t('ia.phClave')}">
      </div>`;
  }).join('');
}

async function iaGuardarDatos() {
  const cuerpo = { proveedores: iaDatos(),
                   orden: IA_NOMBRES.slice() };
  let r;
  try { r = await api('/api/admin/ia-claves', cuerpo); }
  catch (e) { aviso(t('err.red'), true); return; }
  if (r.ok) {
    aviso(t('ia.guardado'));
    iaCargar();
  } else {
    aviso(r.error || t('err.red'), true);
  }
}

/* Prueba cada proveedor con una pregunta de tres palabras. */
async function iaProbar() {
  const estado = $('ia-estado');
  estado.hidden = false;
  estado.textContent = t('ia.probando');
  let r;
  try { r = await api('/api/admin/ia-probar', {}); }
  catch (e) { estado.textContent = t('err.red'); return; }
  if (r.ok) {
    const bien = (r.resultados || []).filter(x => x.ok);
    estado.textContent = bien.length
      ? t('ia.ok').replace('{n}', String(bien.length))
        .replace('{total}', String((r.resultados || []).length))
        + ' · ' + bien.map(x => x.nombre + ' (' + x.ms + ' ms)').join(', ')
      : t('ia.mal');
    estado.className = 'ayuda ' + (bien.length ? 'ok' : 'mal');
  } else {
    estado.textContent = r.error || t('ia.mal');
    estado.className = 'ayuda mal';
  }
}

$('ia-guardar') && ($('ia-guardar').onclick = iaGuardarDatos);
$('ia-probar') && ($('ia-probar').onclick = iaProbar);
$('smtp-cargar') && ($('smtp-cargar').onclick = smtpCargar);

/* De dónde se vuelve al pulsar «‹ Volver» en una ficha. Si la ficha se abrió
   desde la pantalla de escucha (el menú «⋯»), se vuelve A LA MÚSICA, no a
   Inicio: la canción sigue sonando y quien mira no debe perderla de vista
   (Albert, 04/12/2026). */
let fichaVuelta = null;
const vistaActiva = () => {
  const s = document.querySelector('.vista.activa');
  return (s && s.dataset.vista) || 'inicio';
};
const volverDeFicha = (porDefecto) => {
  const vuelta = fichaVuelta;
  fichaVuelta = null;
  if (vuelta) { irA(vuelta); abrirEscucha(); return; }
  irA(porDefecto);
};

$('ficha-volver').onclick = () => volverDeFicha('biblioteca');
$('ficha-volver-b').onclick = () => volverDeFicha(fichaArtista ? 'artista'
                                                              : 'biblioteca');

function irA(v) {
  /* El inicio se repinta al entrar: así «Suena ahora» está al día (siempre
     enseña lo que suena de verdad) y las secciones nuevas no se quedan con
     los datos de cuando se abrió la sesión. */
  if (v === 'inicio') { pintarInicio1x(); }
  if (v === 'tumusica') { pintarTuMusica(); }
  if (v === 'experience') { experienceEstado(); }
  if (v === 'inicio') { inicioV3(); }
  if (v === 'buscar') { buscarV3(); }
  if (v === 'podcasts') { podcastsV3(); }
  if (v === 'biblioteca') { bibliotecaV3(); }
  if (v === 'resumen-musical') { resumenV3(); }
  if (v === 'resumen-musical') { pintarResumenMusical(); }
  if (v === 'hitos') { pintarHitos(); }
  if (v === 'admin') {
    cargarAdminEstado();
    cargarSolicitudes();
    cargarProSolicitudes();
  }
  if (v === 'listas') { listaAbierta = null; $('lista-detalle').hidden = true;
    $('listas-caja').hidden = false;
    /* Se repinta SIEMPRE al entrar: si no, la pantalla se quedaba con lo de
       la última vez y una lista creada desde otro sitio (el móvil, otra
       pestaña) no se veía hasta recargar la página entera. */
    pintarListas(); }
  document.querySelectorAll('.vista').forEach(s => s.classList.toggle('activa', s.dataset.vista === v));
  /* El destino activo se marca en la barra Y en la hoja del «+» (los mismos
     sitios están en los dos), para que al abrir la hoja se vea dónde estás. */
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.toggle('activo', b.dataset.ir === v));
  document.querySelectorAll('.mas-fila').forEach(b => b.classList.toggle('activo', b.dataset.ir === v));
  /* Ir a un sitio cierra la hoja: si no, se queda abierta tapando la
     sección que acabas de pedir. */
  masCerrada();
  /* Título de la vista. Tiene que cubrir TODOS los destinos, incluidos los que
     solo se alcanzan desde la hoja del «+»: sin el caso de «hitos», la
     cabecera se quedaba en «SoundDS» a secas. */
  const titulos = {
    inicio: t('nav.inicio'), buscar: t('nav.buscar'),
    biblioteca: t('nav.biblio'), listas: t('nav.listas'),
    tumusica: t('nav.tumusica'), favoritos: t('nav.fav'),
    experience: t('nav.experience'), hitos: t('nav.hitos'),
    'resumen-musical': t('nav.resumen'), admin: t('admin.tituloAmplia'),
    juegos: t('nav.juegos'), radios: t('nav.radios'),
    novedades: t('nav.novedades'), podcasts: t('nav.podcasts'),
  };
  /* Las fichas de artista y álbum tienen su propio título grande: el de la
     sección ahí estorba (salen dos títulos, uno encima de otro). */
  const conTitulo = (v !== 'artista' && v !== 'album');
  $('tit-vista').hidden = !conTitulo;
  if (conTitulo) $('tit-vista').textContent = titulos[v] || 'SoundDS';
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
    if ($('admin-est-pro')) $('admin-est-pro').textContent = s.usuarios_pro ?? '—';
    if ($('admin-est-free')) $('admin-est-free').textContent = s.usuarios_free ?? '—';
    if ($('admin-est-prueba')) $('admin-est-prueba').textContent = s.usuarios_prueba_activa ?? '—';
    if ($('admin-est-freebloq')) $('admin-est-freebloq').textContent = s.usuarios_free_bloqueados ?? '—';
  } catch (e) {
    $('admin-est-error').hidden = false;
    $('admin-est-error').textContent = 'No se pudo cargar el estado.';
    console.error('admin estado:', e);
  }
  cargarAlarmaYtdlp();
}

/* LA ALARMA del motor de resolución (yt-dlp). Si la versión que llevamos se
   queda atrás de la publicada, o YouTube está estrangulando la IP del
   servidor (varios fallos en la última hora), la tarjeta se pone ROJA y lo
   dice. Es la «alarma ficticia» que pidió Albert el 02/12/2026: así se
   actualiza cuando toca y no cuando ya no suena nada. */
async function cargarAlarmaYtdlp() {
  const carta = $('admin-card-ytdlp'), valor = $('admin-est-ytdlp'),
        nota = $('admin-est-ytdlp-nota');
  if (!carta || !valor) return;
  let r = null;
  try { r = await api('/api/admin/ytdlp-estado'); } catch (e) { r = null; }
  if (!r || !r.ok) {
    valor.textContent = t('ytdlp.sinRed');
    carta.dataset.alarma = '';
    return;
  }
  valor.textContent = r.alarma ? t('ytdlp.alarma') : t('ytdlp.ok');
  carta.dataset.alarma = r.alarma ? '1' : '';
  if (nota) {
    let txt = '';
    if (r.motivo === 'estrangulamiento') {
      txt = t('ytdlp.notaEstrangulando').replace('{n}', String(r.fallos_hora));
    } else if (r.motivo === 'version') {
      txt = t('ytdlp.notaNueva')
        .replace('{n}', r.nueva)
        .replace('{v}', r.en_uso || r.vendida);
      if (r.en_uso && r.en_uso !== r.vendida) {
        txt += ' ' + t('ytdlp.notaEnUso')
          .replace('{p}', r.vendida).replace('{u}', r.en_uso);
      }
    } else if (r.motivo === 'ambas cosas') {
      txt = t('ytdlp.notaAmbas');
    }
    if (txt) {
      nota.textContent = txt + ' (v' + r.vendida + ')';
      nota.hidden = false;
    } else {
      nota.hidden = true;
    }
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

function pintarResSinDatos() {
  const el = $('admin-res-sin-datos');
  if (!el) return;
  if (resSinDatosAbierto && resSinDatosTodos.length) {
    el.textContent = resSinDatosTodos.join(', ');
  } else if (resSinDatosTodos.length) {
    el.textContent = resSinDatosTodos.length > 4
      ? resSinDatosTodos.slice(0, 4).join(', ') + ' +' + (resSinDatosTodos.length - 4)
      : resSinDatosTodos.join(', ');
  } else {
    el.textContent = '—';
  }
  el.classList.toggle('desplegable', resSinDatosTodos.length > 4);
}

/* La tarjeta entera responde al clic: se abre y se cierra. */
function desplegarResSinDatos() {
  if (!resSinDatosTodos.length) return;
  resSinDatosAbierto = !resSinDatosAbierto;
  pintarResSinDatos();
}

async function cargarAdminResumen() {
  $('admin-res-error').hidden = true;
  try {
    const r = await api('/api/admin/resumen-estado');
    const d = r.resumen || {};
    $('admin-res-con-datos').textContent = d.usuarios_con_datos ?? '—';
    /* La lista de cuentas sin datos puede ser larga: se enseñan cuatro y el
       resto como «+N», para que no se salga del cuadro de la tarjeta. */
    const sinD = String(d.usuarios_sin_datos || '').split(',').map(x => x.trim()).filter(Boolean);
    resSinDatosTodos = sinD;
    resSinDatosAbierto = false;
    pintarResSinDatos();
    $('admin-res-motor').textContent = d.motor_memoria_disponible === true ? 'Sí' : 'No';
  } catch (e) {
    $('admin-res-error').hidden = false;
    $('admin-res-error').textContent = 'No se pudo cargar el resumen.';
    console.error('admin resumen:', e);
  }
}

/* Rellena las seis tarjetas del diagnóstico con lo que responde de verdad.
   Antes se quedaban en «—» para siempre: el HTML traía el guion y nadie lo
   sustituía, así que la administración parecía rota sin estarlo. Ahora cada
   tarjeta dice «Responde» o «No responde» con datos reales del momento.

   La tarjeta de «memoria-reiniciar» NO se prueba a propósito: esa ruta
   reinicia de verdad la memoria musical del usuario. Un diagnóstico no
   borra datos para comprobar que algo responde. */
async function cargarAdminDiagnostico() {
  const pinta = (id, clave) => {
    const el = $(id);
    if (!el) return;
    el.textContent = t(clave);
    el.style.color = (clave === 'admin.diagOk') ? 'var(--exito)' : 'var(--peligro-texto)';
  };
  const responde = async (ruta) => {
    try { const r = await api(ruta); return !!(r && r.ok); } catch (e) { return false; }
  };
  const memoria = await responde('/api/musica/memoria');
  pinta('admin-diag-memoria', memoria ? 'admin.diagOk' : 'admin.diagFallo');
  pinta('admin-diag-api-memoria', memoria ? 'admin.diagOk' : 'admin.diagFallo');
  const mensual = await responde('/api/musica/resumen-mensual');
  pinta('admin-diag-api-mensual', mensual ? 'admin.diagOk' : 'admin.diagFallo');
  const anual = await responde('/api/musica/resumen-anual');
  pinta('admin-diag-api-anual', anual ? 'admin.diagOk' : 'admin.diagFallo');
  /* La ruta real de las estadísticas globales es /api/estadisticas-globales
     (no /api/admin/estadisticas: esa no existe y marcaba «No responde»
     siempre aunque el sistema funcionara). */
  const globales = await responde('/api/estadisticas-globales');
  pinta('admin-diag-api-globales', globales ? 'admin.diagOk' : 'admin.diagFallo');
  pinta('admin-diag-api-reiniciar', 'admin.diagNoProbar');
}

async function probarAPIsAdmin() {
  const out = $('admin-diag-resultado');
  out.textContent = t('smtp.probando') || 'Probando…';
  /* Las rutas REALES que consume la aplicación. Antes se pedían
     `/api/resumen-mensual` y compañía, que no existen: devuelven 404 con
     `{"ok": false}` y `api()` solo lanza excepción en el 401, así que el
     diagnóstico seguía diciendo «OK: 5 | Fallos: 0». Ahora se exige `ok` en
     la respuesta y se dice CUÁL falla.

     `/api/musica/memoria-reiniciar` NO está a propósito: reinicia de verdad
     la memoria musical del usuario. Un diagnóstico no borra datos para
     comprobar que algo responde. */
  const pruebas = [
    ['/api/admin/estado', 'admin.tabEstado'],
    ['/api/musica/memoria', 'admin.tabMemoria'],
    ['/api/musica/resumen-mensual', 'resumen.mensual'],
    ['/api/musica/resumen-anual', 'resumen.anual'],
  ];
  let ok = 0;
  const mal = [];
  for (const [ruta, etiqueta] of pruebas) {
    try {
      const r = await api(ruta);
      if (r && r.ok) ok++;
      else mal.push(t(etiqueta));
    } catch (e) {
      mal.push(t(etiqueta));
    }
  }
  const total = pruebas.length;
  // La tarjeta de «memoria-reiniciar» NO se prueba (esa ruta reinicia de
  // verdad la memoria): se dice para que «4 de 4» no parezca un error.
  const nota = t('admin.diagNoProbarLargo');
  if (!mal.length) {
    out.textContent = t('admin.diagResultado')
      .replace('{ok}', String(ok)).replace('{total}', String(total))
      + ' · ' + nota;
    out.style.color = 'var(--exito)';
  } else if (ok === 0) {
    out.textContent = t('admin.diagNinguna') + ' — ' + mal.join(', ');
    out.style.color = 'var(--peligro-texto)';
  } else {
    out.textContent = t('admin.diagResultado')
      .replace('{ok}', String(ok)).replace('{total}', String(total))
      + '. ' + t('admin.diagFalla').replace('{lista}', mal.join(', '));
    out.style.color = 'var(--peligro-texto)';
  }
}

/* ============ ADMIN: GRÁFICAS DE USO ============
 * Panel nuevo de administración. El servidor calcula TODO sobre los eventos
 * guardados de verdad (`/api/admin/graficas`); aquí solo se PINTA: ni un
 * número se inventa en el navegador. SVG dibujado a mano, sin bibliotecas:
 * estos gráficos no justifican una dependencia. Además:
 *   - cada texto nuevo nace traducido (es/ca) mediante t();
 *   - lo que viene del servidor pasa por esc() antes de tocar el SVG,
 *     incluidos los tooltips <title>. */

const _GRAF_M = { izq: 46, der: 14, arr: 12, aba: 28 };

/* Tamaño del lienzo, leído de su viewBox: el HTML manda. */
function _grafMedidas(el) {
  const vb = (el.getAttribute('viewBox') || '0 0 720 220').split(/\s+/);
  return { w: parseFloat(vb[2]) || 720, h: parseFloat(vb[3]) || 220 };
}

/* Sin datos en el periodo: se dice, no se dibuja una gráfica vacía. */
function _grafVacio(el, mensaje) {
  const m = _grafMedidas(el);
  el.innerHTML = '<text x="' + (m.w / 2) + '" y="' + (m.h / 2) +
    '" text-anchor="middle" dominant-baseline="middle" fill="currentColor"' +
    ' font-size="15" opacity="0.7">' + esc(mensaje) + '</text>';
}

/* Línea horizontal de referencia del eje. */
function _grafEje(x1, y, x2, op) {
  return '<line x1="' + x1 + '" y1="' + y + '" x2="' + x2 + '" y2="' + y +
    '" stroke="currentColor" opacity="' + op + '"/>';
}

/* Enteros tal cual; decimales con un solo decimal (las horas). */
function _grafNum(n) {
  return Number.isInteger(n) ? String(n) : String(Math.round(n * 10) / 10);
}

/* Origen técnico → texto traducido (busqueda, lista, aleatoria…). Si la clave
   no existe se muestra el valor tal cual, nunca la clave interna. */
function _origenTexto(o) {
  const c = 'admin.origen.' + o;
  const v = t(c);
  return v === c ? o : v;
}

/* Igual para las actividades de Experience. */
function _actividadTexto(a) {
  const v = actNombre(a);
  return v === 'experience.act.' + a ? a : v;
}

/* Barras verticales: una por día (o por dato). */
function _grafBarrasV(el, valores, etiquetas, anteriores, unidad) {
  const m = _grafMedidas(el);
  const max = Math.max(0, ...valores);
  if (max <= 0) { _grafVacio(el, t('admin.grafVacio')); return; }
  const g = _GRAF_M;
  const ancho = m.w - g.izq - g.der;
  const alto = m.h - g.arr - g.aba;
  const bw = ancho / Math.max(1, valores.length);
  const base = m.h - g.aba;
  let s = _grafEje(g.izq, base, m.w - g.der, 0.3) +
    _grafEje(g.izq, g.arr, m.w - g.der, 0.12) +
    '<text x="' + (g.izq - 8) + '" y="' + (g.arr + 4) +
    '" text-anchor="end" font-size="11" fill="currentColor" opacity="0.7">' +
    _grafNum(max) + (unidad ? ' ' + unidad : '') + '</text>';
  // periodo anterior, si el servidor lo manda: línea discontinua suave
  let ant = '';
  if (anteriores && anteriores.length) {
    const maxA = Math.max(0, ...anteriores);
    if (maxA > 0) {
      const py = (v) => base - (v / max) * alto;
      const pts = anteriores.map((v, i) =>
        (g.izq + i * bw + bw / 2).toFixed(1) + ',' + py(v).toFixed(1)).join(' ');
      ant = '<g class="ser-anterior"><polyline points="' + pts +
        '" fill="none" stroke="currentColor" stroke-width="1.6" ' +
        'stroke-dasharray="4 3" opacity="0.45"><title>' +
        esc(t('admin.grafAnterior') + ': ' + maxA + (unidad ? ' ' + unidad : '')) +
        '</title></polyline></g>';
    }
  }
  let barras = '';
  for (let i = 0; i < valores.length; i++) {
    const bh = (valores[i] / max) * alto;
    if (bh <= 0) continue;
    const x = g.izq + i * bw;
    barras += '<rect x="' + (x + bw * 0.14).toFixed(1) + '" y="' +
      (base - bh).toFixed(1) + '" width="' +
      Math.max(1, bw * 0.72).toFixed(1) + '" height="' + bh.toFixed(1) +
      '" rx="2" fill="var(--acento)"><title>' +
      esc((etiquetas[i] || '') + ': ' + valores[i] +
          (unidad ? ' ' + unidad : '')) + '</title></rect>';
  }
  s += ant + '<g class="ser-actual">' + barras + '</g>';
  // pocas etiquetas de fecha, para que quepan y se lean
  const paso = Math.max(1, Math.ceil(valores.length / 6));
  for (let i = 0; i < valores.length; i += paso) {
    const x = g.izq + i * bw + bw / 2;
    s += '<text x="' + x + '" y="' + (m.h - 8) +
      '" text-anchor="middle" font-size="11" fill="currentColor" opacity="0.7">' +
      esc((etiquetas[i] || '').slice(5)) + '</text>';
  }
  el.innerHTML = s;
}


/* Línea con puntos: para las horas, que son un continuo. */
function _grafLinea(el, valores, etiquetas, anteriores, unidad) {
  const m = _grafMedidas(el);
  const max = Math.max(0, ...valores);
  if (max <= 0) { _grafVacio(el, t('admin.grafVacio')); return; }
  const g = _GRAF_M;
  const ancho = m.w - g.izq - g.der;
  const alto = m.h - g.arr - g.aba;
  const paso = ancho / Math.max(1, valores.length - 1);
  const base = m.h - g.aba;
  const px = (i) => g.izq + i * paso;
  const py = (v) => base - (v / max) * alto;
  let s = _grafEje(g.izq, base, m.w - g.der, 0.3) +
    _grafEje(g.izq, g.arr, m.w - g.der, 0.12) +
    '<text x="' + (g.izq - 8) + '" y="' + (g.arr + 4) +
    '" text-anchor="end" font-size="11" fill="currentColor" opacity="0.7">' +
    _grafNum(max) + (unidad ? ' ' + unidad : '') + '</text>';
  let ant = '';
  if (anteriores && anteriores.length) {
    const maxA = Math.max(0, ...anteriores);
    if (maxA > 0) {
      ant = '<g class="ser-anterior"><polyline points="' +
        anteriores.map((v, i) => px(i).toFixed(1) + ',' + py(v).toFixed(1)).join(' ') +
        '" fill="none" stroke="currentColor" stroke-width="1.6" ' +
        'stroke-dasharray="4 3" opacity="0.45"><title>' +
        esc(t('admin.grafAnterior') + ': ' +
            Math.round(maxA * 10) / 10 + (unidad ? ' ' + unidad : '')) +
        '</title></polyline></g>';
    }
  }
  let puntos = '';
  for (let i = 0; i < valores.length; i++) {
    if (valores[i] > 0) { puntos += px(i).toFixed(1) + ',' + py(valores[i]).toFixed(1) + ' '; }
  }
  if (puntos) {
    s += ant + '<g class="ser-actual"><polyline points="' + puntos +
      '" fill="none" stroke="var(--acento)" stroke-width="2.4" ' +
      'stroke-linejoin="round" stroke-linecap="round"/></g>';
  }
  for (let i = 0; i < valores.length; i++) {
    if (valores[i] <= 0) continue;
    s += '<g class="ser-actual"><circle cx="' + px(i).toFixed(1) + '" cy="' + py(valores[i]).toFixed(1) +
      '" r="2.6" fill="var(--acento)"><title>' +
      esc((etiquetas[i] || '') + ': ' + (Math.round(valores[i] * 100) / 100) +
          (unidad ? ' ' + unidad : '')) + '</title></circle></g>';
  }
  const salto = Math.max(1, Math.ceil(valores.length / 6));
  for (let i = 0; i < valores.length; i += salto) {
    s += '<text x="' + px(i).toFixed(1) + '" y="' + (m.h - 8) +
      '" text-anchor="middle" font-size="11" fill="currentColor" opacity="0.7">' +
      esc((etiquetas[i] || '').slice(5)) + '</text>';
  }
  el.innerHTML = s;
}

/* Barras horizontales con etiqueta: repartos (uso por función, actividad).
   `items` es [{etiqueta, valor}], ya ordenado por el servidor. */
function _grafBarrasH(el, items, unidad) {
  if (!items.length) { _grafVacio(el, t('admin.grafVacio')); return; }
  const m = _grafMedidas(el);
  const max = Math.max(1, ...items.map(x => x.valor));
  const filas = Math.min(items.length, 8);
  const etiqAncho = 130;
  const filaAlto = (m.h - 16) / filas;
  let s = '';
  s += '<g class="uso">';
  for (let i = 0; i < filas; i++) {
    const it = items[i];
    const y = 8 + i * filaAlto;
    const bh = Math.max(2, filaAlto * 0.6);
    const bw = ((m.w - etiqAncho - 60) * it.valor) / max;
    s += '<text x="' + (etiqAncho - 8) + '" y="' + (y + bh / 2 + 4) +
      '" text-anchor="end" font-size="12" fill="currentColor">' +
      esc(it.etiqueta) + '</text>' +
      '<rect x="' + etiqAncho + '" y="' + y + '" width="' +
      Math.max(1, bw).toFixed(1) + '" height="' + bh.toFixed(1) +
      '" rx="3" fill="var(--acento)"><title>' +
      esc(it.etiqueta + ': ' + it.valor + (unidad ? ' ' + unidad : '')) + '</title></rect>' +
      '<text x="' + (etiqAncho + bw + 8) + '" y="' + (y + bh / 2 + 4) +
      '" font-size="12" fill="currentColor" opacity="0.8">' + it.valor + '</text>';
  }
  s += '</g>';
  if (items.length > filas) {
    // se dice que hay más filas, en vez de esconderlas en silencio
    s += '<text x="' + ((m.w) / 2) + '" y="' + (m.h - 2) +
      '" text-anchor="middle" font-size="11" fill="currentColor"' +
      ' opacity="0.7">' + esc(t('admin.grafMasFilas') + ': ' +
      (items.length - filas)) + '</text>';
  }
  el.innerHTML = s;
}

/* Colores fijos de las series apiladas, en orden de pila. Usa las variables
   del tema: en claro y oscuro se ven bien sin tocar nada más. */
const _GRAF_SERIES = ['s-comp', 's-salt', 's-parc'];
const _GRAF_COLORES = ['var(--exito)', 'var(--peligro-texto)',
                       'var(--texto-suave)'];

/* Barras apiladas: completas + saltos + parciales por día.
   Semántica real del backend (`_series_diarias`): una «completa» es un
   evento 'fin' o un porcentaje >= 100; un «salto» es tipo 'salto'; las
   parciales son el RESTO de inicios que no fueron ninguna de las dos. El
   resto se limita a 0 porque una barra negativa no existe: si el servidor
   mandara números inconsistentes, se vería 0 y no una barra inventada. */
function _grafApiladas(el, series, etiquetas, unidad) {
  const m = _grafMedidas(el);
  const totales = etiquetas.map((_, i) =>
    series.reduce((a, s) => a + ((s[i] || 0)), 0));
  const max = Math.max(0, ...totales);
  if (max <= 0) { _grafVacio(el, t('admin.grafVacio')); return; }
  const g = _GRAF_M;
  const ancho = m.w - g.izq - g.der;
  const alto = m.h - g.arr - g.aba;
  const bw = ancho / Math.max(1, etiquetas.length);
  const base = m.h - g.aba;
  let s = _grafEje(g.izq, base, m.w - g.der, 0.3) +
    _grafEje(g.izq, g.arr, m.w - g.der, 0.12) +
    '<text x="' + (g.izq - 8) + '" y="' + (g.arr + 4) +
    '" text-anchor="end" font-size="11" fill="currentColor" opacity="0.7">' +
    _grafNum(max) + '</text>';
  for (let i = 0; i < etiquetas.length; i++) {
    if (totales[i] <= 0) continue;
    let y = base;
    const x = g.izq + i * bw;
    series.forEach((serie, k) => {
      const v = serie[i] || 0;
      if (v <= 0) return;
      const bh = (v / max) * alto;
      y -= bh;
      s += '<g class="' + _GRAF_SERIES[k] + '"><rect x="' + (x + bw * 0.14).toFixed(1) + '" y="' + y.toFixed(1) +
        '" width="' + Math.max(1, bw * 0.72).toFixed(1) + '" height="' +
        bh.toFixed(1) + '" fill="' + _GRAF_COLORES[k] + '"><title>' +
        esc(etiquetas[i] + ': ' + v + (unidad ? ' ' + unidad : '')) + '</title></rect></g>';
    });
  }
  const paso = Math.max(1, Math.ceil(etiquetas.length / 6));
  for (let i = 0; i < etiquetas.length; i += paso) {
    const x = g.izq + i * bw + bw / 2;
    s += '<text x="' + x.toFixed(1) + '" y="' + (m.h - 8) +
      '" text-anchor="middle" font-size="11" fill="currentColor" opacity="0.7">' +
      esc(etiquetas[i].slice(5)) + '</text>';
  }
  el.innerHTML = s;
}

/* Leyenda de las gráficas: qué serie es cada cosa y en qué unidad. Se puede
   pulsar cada fila para ocultar o mostrar esa serie (filtrar sin recargar). */
/* Lector de la gráfica: al mover el ratón por encima se ve la fecha y el
   valor EXACTOS de ese día (no hace falta acertar con la punta de la barra).
   `clave` es la clave de unidad para traducir («veces», «horas»…). */
function _grafSeguirRaton(el, valores, etiquetas, claveUnidad) {
  if (!el || !valores.length) return;
  let lector = el.parentElement.querySelector('.graf-lector');
  if (!lector) {
    lector = document.createElement('div');
    lector.className = 'graf-lector';
    el.parentElement.insertBefore(lector, el.nextSibling);
  }
  const mostrar = (i) => {
    const fecha = etiquetas[i] || '';
    const v = valores[i] || 0;
    let valor = v;
    if (claveUnidad === 'admin.grafUnHoras') valor = Math.round(v * 100) / 100;
    lector.textContent = fecha + ' · ' + valor + ' ' + t(claveUnidad);
  };
  el.onmousemove = (ev) => {
    const caja = el.getBoundingClientRect();
    const x = (ev.clientX - caja.left) / caja.width;      // 0..1
    const i = Math.max(0, Math.min(valores.length - 1,
               Math.round(x * (valores.length - 1))));
    mostrar(i);
  };
  el.onmouseleave = () => { lector.textContent = ''; };
}

function _grafLeyenda(el, filas) {
  if (!el) return;
  let caja = el.parentElement.querySelector('.graf-leyenda');
  if (!caja) {
    caja = document.createElement('div');
    caja.className = 'graf-leyenda';
    el.parentElement.insertBefore(caja, el.nextSibling);
  }
  caja.innerHTML = filas.map(f => '<span class="graf-ley-fila" data-serie="' + f.serie + '" role="button" tabindex="0">' +
    '<span class="graf-ley-punto" style="background:' + f.color + '"></span>' +
    '<span class="graf-ley-txt">' + esc(f.txt) + '</span>' +
    (f.nota ? '<span class="graf-ley-nota">' + esc(f.nota) + '</span>' : '') +
    '</span>').join('');
  caja.querySelectorAll('.graf-ley-fila').forEach(fila => {
    const alterna = () => {
      const serie = fila.dataset.serie;
      const apagado = fila.classList.toggle('apagado');
      el.querySelectorAll('.' + serie).forEach(n => n.classList.toggle('oculto', apagado));
    };
    fila.onclick = alterna;
    fila.onkeydown = (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); alterna(); } };
  });
}

/* Pide las gráficas al servidor y las pinta: series diarias del periodo
   elegido, la MISMA ventana del periodo anterior (para comparar), reparto por
   origen y por actividad. Todo con leyenda, unidades y tooltips con la fecha
   y el valor exactos. */
async function cargarAdminGraficas() {
  const err = $('graf-error');
  err.hidden = true;
  const sel = $('admin-graf-dias');
  const dias = parseInt((sel && sel.value) || '30', 10) || 30;
  let r;
  try { r = await api('/api/admin/graficas', { dias }); }
  catch (e) {
    err.hidden = false;
    err.textContent = t('admin.grafError');
    return;
  }
  if (!r || r.ok === false) {
    err.hidden = false;
    err.textContent = (r && r.error) || t('admin.grafError');
    return;
  }
  const s = r.series || {};
  /* El periodo anterior lo manda el servidor (misma ventana desplazada). Si
     todavía no lo manda —servidor anterior a 0.26.4—, no se inventa ninguna
     comparación: se pintan solo los datos del periodo elegido. */
  const a = (r.anterior && r.anterior.fechas) ? r.anterior : null;
  const fechas = s.fechas || [];
  const repro = s.reproducciones || [];
  const horas = s.horas || [];
  const activos = s.activos || [];
  const unidad = { veces: t('admin.grafUnVeces'), horas: t('admin.grafUnHoras'),
                   usuarios: t('admin.grafUnUsuarios'), eventos: t('admin.grafUnEventos') };
  const compara = (ahora, antes, un) => {
    const totA = (antes || []).reduce((x, y) => x + (y || 0), 0);
    const totB = (ahora || []).reduce((x, y) => x + (y || 0), 0);
    if (!totA && !totB) return '';
    if (!totA) return t('admin.grafAnterior') + ': 0 → ' + Math.round(totB * 100) / 100;
    const pct = Math.round(((totB - totA) / totA) * 1000) / 10;
    const sentido = pct > 0 ? t('admin.grafSubida') : (pct < 0 ? t('admin.grafBajada') : t('admin.grafIgual'));
    return t('admin.grafAnterior') + ': ' + (Math.round(totA * 100) / 100) +
           (un ? ' ' + un : '') + ' · ' + sentido + ' ' + Math.abs(pct) + ' %';
  };
  _grafBarrasV($('graf-reproducciones'), repro, fechas, a.reproducciones, unidad.veces);
  _grafSeguirRaton($('graf-reproducciones'), repro, fechas, 'admin.grafUnVeces');
  _grafLeyenda($('graf-reproducciones'), [
    { serie: 'ser-actual', color: 'var(--acento)', txt: t('admin.grafActual'),
      nota: a ? compara(repro, a.reproducciones, unidad.veces) : '' },
    ...(a ? [{ serie: 'ser-anterior', color: 'currentColor', txt: t('admin.grafAnterior') }] : [])
  ]);
  _grafLinea($('graf-horas'), horas, fechas, a.horas, unidad.horas);
  _grafSeguirRaton($('graf-horas'), horas, fechas, 'admin.grafUnHoras');
  _grafLeyenda($('graf-horas'), [
    { serie: 'ser-actual', color: 'var(--acento)', txt: t('admin.grafActual') + ' (' + unidad.horas + ')',
      nota: a ? compara(horas, a.horas, unidad.horas) : '' },
    ...(a ? [{ serie: 'ser-anterior', color: 'currentColor', txt: t('admin.grafAnterior') }] : [])
  ]);
  _grafBarrasV($('graf-activos'), activos, fechas, a.activos, unidad.usuarios);
  _grafSeguirRaton($('graf-activos'), activos, fechas, 'admin.grafUnUsuarios');
  _grafLeyenda($('graf-activos'), [
    { serie: 'ser-actual', color: 'var(--acento)', txt: t('admin.grafActual'),
      nota: a ? compara(activos, a.activos, unidad.usuarios) : '' },
    ...(a ? [{ serie: 'ser-anterior', color: 'currentColor', txt: t('admin.grafAnterior') }] : [])
  ]);
  _grafBarrasH($('graf-uso'),
    (r.uso_funciones || []).map(x => ({ etiqueta: _origenTexto(x.origen),
                                        valor: x.veces })), unidad.veces);
  _grafLeyenda($('graf-uso'), [
    { serie: 'uso', color: 'var(--acento)', txt: t('admin.grafUsOrigen'), nota: '( ' + unidad.veces + ' )' }
  ]);
  _grafBarrasH($('graf-experience'),
    (r.experience || []).map(x => ({ etiqueta: _actividadTexto(x.actividad),
                                     valor: x.veces })), unidad.veces);
  _grafLeyenda($('graf-experience'), [
    { serie: 'uso', color: 'var(--acento)', txt: t('admin.grafExpAct'), nota: '( ' + unidad.veces + ' )' }
  ]);
  // parciales = inicios que no fueron ni completos ni salto (ver _grafApiladas)
  const comp = s.completas || [];
  const salt = s.saltos || [];
  const parciales = repro.map((v, i) =>
    Math.max(0, v - (comp[i] || 0) - (salt[i] || 0)));
  _grafApiladas($('graf-eventos'), [comp, salt, parciales], fechas, unidad.eventos);
  _grafLeyenda($('graf-eventos'), [
    { serie: 's-comp', color: _GRAF_COLORES[0], txt: t('admin.grafCompletas') },
    { serie: 's-salt', color: _GRAF_COLORES[1], txt: t('admin.grafSaltos') },
    { serie: 's-parc', color: _GRAF_COLORES[2], txt: t('admin.grafParciales') }
  ]);
  const suma = (a) => a.reduce((x, y) => x + (y || 0), 0);
  const horasRed = Math.round(suma(horas) * 10) / 10;
  $('graf-totales').textContent =
    t('admin.grafTotales') + ': ' + suma(repro) + ' · ' + horasRed + ' ' + unidad.horas;
}


/* ---------- ficha de usuario (solo administración) ---------- */

/* Llena el selector con las cuentas reales que da /api/admin/usuarios
   (sin sal ni hash, que el servidor ya no manda). El valor de cada option
   es el USUARIO, que es lo que espera /api/admin/ficha-usuario. */
async function cargarAdminFichas() {
  const sel = $('admin-ficha-usuario');
  try {
    const r = await api('/api/admin/usuarios');
    sel.innerHTML = (r.usuarios || []).map(u =>
      '<option value="' + esc(u.usuario) + '">' + esc(u.usuario) +
      ' · ' + esc(u.rol || '') + '</option>').join('');
  } catch (e) { /* sin cuentas que elegir: el selector se ve vacío */ }
}

/* Traduce el tipo de evento; si no hay clave, muestra el valor tal cual. */
function _fichaTipo(tipo) {
  const c = 'admin.tipo.' + tipo;
  const v = t(c);
  return v === c ? tipo : v;
}

/* Pide la ficha de la cuenta elegida y la pinta.
   Respuestas del servidor (servidor.py, /api/admin/ficha-usuario):
     · 200 {ok:true, ficha:{...}}
     · 404 {ok:false, error:"usuario desconocido"}
     · 403 {ok:false, error:"solo administración"} (sale por api→401/403)
     · 401 {ok:false, error:"sesión no válida"} (api() ya muestra el acceso) */
async function verFichaUsuario() {
  const err = $('ficha-error');
  const caja = $('ficha-contenido');
  err.hidden = true;
  const sel = $('admin-ficha-usuario');
  const nombre = sel && sel.value;
  if (!nombre) return;
  caja.innerHTML = '<p class="ayuda">' + esc(t('admin.fichaCargando')) + '</p>';
  let r;
  try { r = await api('/api/admin/ficha-usuario', { usuario: nombre }); }
  catch (e) {
    caja.innerHTML = '';
    err.hidden = false;
    err.textContent = t('admin.fichaError');
    return;
  }
  if (!r || r.ok === false || !r.ficha) {
    caja.innerHTML = '';
    err.hidden = false;
    err.textContent = (r && r.error) || t('admin.fichaError');
    return;
  }
  pintarFichaUsuario(r.ficha);
}

/* Pinta la ficha que devuelve /api/admin/ficha-usuario. La estructura real
   (servidor.py, _ficha_usuario) es:
     cuenta (sin sal ni hash), resumen, historial[], canciones_top[],
     artistas_top[], actividad{origen:veces}, intervalos_experience[],
     memoria|null, memoria_error, recomendaciones[], recomendaciones_error,
     listas[{nombre,canciones,cuando,mia}]
   Todo lo que viene del servidor se escapa; los números se pintan tal cual. */
function pintarFichaUsuario(f) {
  const caja = $('ficha-contenido');
  if (!caja) return;
  const cuenta = f.cuenta || {};
  const res = f.resumen || {};
  let h = '';

  // ---- cuenta (el servidor ya no manda sal ni hash) ----
  const lineaCuenta = [t('admin.fichaRol') + ': ' + (cuenta.rol || '-')];
  if (cuenta.cuando) lineaCuenta.push(t('admin.fichaAlta') + ': ' + cuenta.cuando);
  if (cuenta.estado) lineaCuenta.push(t('admin.fichaEstado') + ': ' + cuenta.estado);
  if (cuenta.idioma) lineaCuenta.push(t('admin.fichaIdioma') + ': ' + cuenta.idioma);
  h += '<div class="ficha-seccion"><h3>' + esc(t('admin.fichaCuenta')) + '</h3>' +
    '<p class="ficha-linea"><b>' + esc(cuenta.usuario || '-') + '</b> · ' +
    esc(lineaCuenta.join(' · ')) + '</p></div>';

  // ---- resumen numérico (datos reales, ninguno inventado) ----
  const delResumen = [
    ['admin.fichaEventos', res.total_eventos],
    ['admin.fichaMinutos', res.total_minutos],
    ['admin.fichaCanciones', res.canciones_distintas],
    ['admin.fichaBusquedas', res.busquedas],
    ['admin.fichaFavoritos', res.favoritos],
    ['admin.fichaListasN', res.listas]];
  h += '<div class="ficha-seccion"><h3>' + esc(t('admin.fichaResumen')) +
    '</h3><div class="ficha-datos">' +
    delResumen.map(x => '<div><span class="ficha-etiqueta">' + esc(t(x[0])) +
      '</span><span class="ficha-valor">' + esc(String(x[1] == null ? '-' : x[1])) +
      '</span></div>').join('') + '</div></div>';

  // ---- canciones más escuchadas ----
  h += '<div class="ficha-seccion"><h3>' + esc(t('admin.fichaTop')) +
    '</h3>' + ((f.canciones_top || []).length
    ? '<table class="admin-tabla"><thead><tr><th>' + esc(t('admin.fichaCancion')) +
      '</th><th>' + esc(t('admin.fichaArtista')) + '</th><th>' +
      esc(t('admin.fichaVeces')) + '</th><th>' + esc(t('admin.fichaMin')) +
      '</th></tr></thead><tbody>' +
      (f.canciones_top || []).slice(0, 10).map(c => '<tr><td>' + esc(c.titulo) +
        '</td><td>' + esc(c.artista || '-') + '</td><td>' + esc(String(c.veces)) +
        '</td><td>' + esc(String(Math.round((c.segundos || 0) / 6) / 10)) +
        '</td></tr>').join('') + '</tbody></table>'
    : '<p class="ficha-vacio">' + esc(t('admin.fichaSinDatos')) + '</p>') +
    '</div>';

  // ---- artistas ----
  h += '<div class="ficha-seccion"><h3>' + esc(t('admin.fichaArtistas')) +
    '</h3>' + ((f.artistas_top || []).length
    ? '<table class="admin-tabla"><thead><tr><th>' + esc(t('admin.fichaArtista')) +
      '</th><th>' + esc(t('admin.fichaVeces')) + '</th><th>' +
      esc(t('admin.fichaCanciones')) + '</th></tr></thead><tbody>' +
      (f.artistas_top || []).slice(0, 10).map(a => '<tr><td>' + esc(a.artista) +
        '</td><td>' + esc(String(a.veces)) + '</td><td>' +
        esc(String(a.canciones_distintas)) + '</td></tr>').join('') +
      '</tbody></table>'
    : '<p class="ficha-vacio">' + esc(t('admin.fichaSinDatos')) + '</p>') +
    '</div>';

  // ---- actividad (Experience y captura general) ----
  const actClaves = Object.keys(f.actividad || {});
  h += '<div class="ficha-seccion"><h3>' + esc(t('admin.fichaActividad')) +
    '</h3>' + (actClaves.length
    ? '<table class="admin-tabla"><thead><tr><th>' + esc(t('admin.fichaAct')) +
      '</th><th>' + esc(t('admin.fichaVeces')) +
      '</th></tr></thead><tbody>' +
      actClaves.map(k => '<tr><td>' + esc(_actividadTexto(k)) + '</td><td>' +
        esc(String(f.actividad[k])) + '</td></tr>').join('') + '</tbody></table>' +
      '<p class="ayuda">' + esc(t('admin.fichaActNota')) + '</p>'
    : '<p class="ficha-vacio">' + esc(t('admin.fichaSinDatos')) + '</p>') +
    '</div>';

  // ---- memoria musical ----
  const mem = f.memoria;
  const memTxt = mem
    ? esc(t('admin.fichaMemoriaOk')) + ': ' +
      esc(String((mem.descubrimientos_recientes || []).length))
    : esc(f.memoria_error ? t('admin.fichaMemError') : t('admin.fichaSinMemoria'));
  h += '<div class="ficha-seccion"><h3>' + esc(t('admin.fichaMemoria')) +
    '</h3><p class="ficha-linea">' + memTxt + '</p></div>';

  // ---- recomendaciones y listas ----
  h += '<div class="ficha-seccion"><h3>' + esc(t('admin.fichaRecomendaciones')) +
    '</h3>' + ((f.recomendaciones || []).length
    ? '<ul class="ficha-lista">' + (f.recomendaciones || []).slice(0, 8)
        .map(r => '<li>' + esc(r.titulo || r.cancion || '') +
          (r.artista ? ' — ' + esc(r.artista) : '') + '</li>').join('') + '</ul>'
    : '<p class="ficha-vacio">' + esc(t('admin.fichaSinDatos')) + '</p>') +
    '</div>';
  h += '<div class="ficha-seccion"><h3>' + esc(t('admin.fichaListas')) +
    '</h3>' + ((f.listas || []).length
    ? '<table class="admin-tabla"><thead><tr><th>' +
      esc(t('admin.fichaListaNombre')) + '</th><th>' +
      esc(t('admin.fichaCanciones')) + '</th><th>' + esc(t('admin.fichaCuando')) +
      '</th><th>' + esc(t('admin.fichaTipo')) + '</th></tr></thead><tbody>' +
      (f.listas || []).map(l => '<tr><td>' + esc(l.nombre) + '</td><td>' +
        esc(String(l.canciones)) + '</td><td>' + esc(l.cuando || '-') +
        '</td><td>' + esc(l.mia ? t('admin.fichaMia') : t('admin.fichaCompartida')) +
        '</td></tr>').join('') + '</tbody></table>'
    : '<p class="ficha-vacio">' + esc(t('admin.fichaSinDatos')) + '</p>') +
    '</div>';

  // ---- historial reciente ----
  h += '<div class="ficha-seccion"><h3>' + esc(t('admin.fichaHistorial')) +
    '</h3>' + ((f.historial || []).length
    ? '<table class="admin-tabla"><thead><tr><th>' + esc(t('admin.fichaCancion')) +
      '</th><th>' + esc(t('admin.fichaArtista')) + '</th><th>' +
      esc(t('admin.fichaCuando')) + '</th><th>' + esc(t('admin.fichaTipo')) +
      '</th><th>' + esc(t('admin.fichaMin')) + '</th><th>' +
      esc(t('admin.fichaOrigen')) + '</th><th>' + esc(t('admin.fichaAct')) +
      '</th></tr></thead><tbody>' +
      (f.historial || []).slice(0, 20).map(x => '<tr><td>' + esc(x.cancion) +
        '</td><td>' + esc(x.artista || '-') + '</td><td>' + esc(x.cuando || '-') +
        '</td><td>' + esc(_fichaTipo(x.tipo)) + '</td><td>' +
        esc(String(Math.round((x.segundos || 0) / 6) / 10)) + '</td><td>' +
        esc(x.origen ? _origenTexto(x.origen) : '-') + '</td><td>' +
        esc(x.actividad ? _actividadTexto(x.actividad) : '-') +
        '</td></tr>').join('') + '</tbody></table>'
    : '<p class="ficha-vacio">' + esc(t('admin.fichaSinDatos')) + '</p>') +
    '</div>';
  caja.innerHTML = h;
}


/* ============ ADMIN: CREDENCIALES OAUTH (Google y Microsoft) ============
 * El administrador guarda las credenciales desde aquí. Reglas que cumple
 * este código a propósito:
 *   - el Client Secret NUNCA se pide ni se muestra al frontal: solo se
 *     escribe y se manda; el servidor no lo devuelve nunca;
 *   - el estado se lee de /api/admin/oauth y distingue sin configurar /
 *     guardada / verificada (verificada la pone el servidor cuando un
 *     acceso REAL completa el flujo, no es un interruptor de aquí);
 *   - cada texto nace traducido. */

/* Estado → texto y clase del distintivo. */
function _oauthEstadoTexto(p) {
  if (!p.configurado) return ['admin.oauthSinConfigurar', 'sin'];
  if (p.verificado) return ['admin.oauthVerificada', 'verificada'];
  return ['admin.oauthGuardada', 'guardada'];
}

function _oauthLeerCampos(prov) {
  return {
    id: ($('oauth-' + prov + '-id').value || '').trim(),
    secret: ($('oauth-' + prov + '-secret').value || '').trim(),
    tenant: prov === 'microsoft'
      ? ($('oauth-microsoft-tenant').value || '').trim() : ''
  };
}

function pintarOAuth(provs) {
  ['google', 'microsoft'].forEach(prov => {
    const p = provs[prov] || {};
    const est = _oauthEstadoTexto(p);
    const badge = $('oauth-' + prov + '-estado');
    badge.textContent = t(est[0]);
    badge.className = 'oauth-estado ' + est[1];
    $('oauth-' + prov + '-pista').textContent = p.configurado
      ? t('admin.oauthPistaGuardada') + ' ' + (p.pista || '')
      : t('admin.oauthSinConfigurarAyuda');
    /* Los campos se vacían: no se puede mostrar lo guardado. Con `?`: si un
       campo no está, no se rompe el panel entero. */
    const cid = $('oauth-' + prov + '-cid');
    const sec = $('oauth-' + prov + '-secreto');
    if (cid) cid.value = '';
    if (sec) {
      sec.value = '';
      sec.placeholder = p.configurado ? t('admin.oauthSecretPh') : '';
    }
    if (prov === 'microsoft') {
      const ten = $('oauth-microsoft-tenant');
      if (ten) ten.value = p.tenant_id || '';
    }
  });
}

async function cargarAdminOAuth() {
  const err = $('oauth-error');
  err.hidden = true;
  let r;
  try { r = await api('/api/admin/oauth'); }
  catch (e) {
    err.hidden = false;
    err.textContent = t('admin.oauthError');
    return;
  }
  if (!r || r.ok === false) {
    err.hidden = false;
    err.textContent = (r && r.error) || t('admin.oauthError');
    return;
  }
  pintarOAuth(r.proveedores || {});
}

async function guardarOAuth(prov) {
  const err = $('oauth-error');
  err.hidden = true;
  const c = _oauthLeerCampos(prov);
  if (!c.id || !c.secret) {
    err.hidden = false;
    err.textContent = t('admin.oauthFaltan');
    return;
  }
  let r;
  try {
    r = await api('/api/admin/oauth', { accion: 'guardar', proveedor: prov,
                                        client_id: c.id, client_secret: c.secret,
                                        tenant_id: c.tenant });
  } catch (e) {
    err.hidden = false;
    err.textContent = t('admin.oauthError');
    return;
  }
  if (!r || r.ok === false) {
    err.hidden = false;
    err.textContent = (r && r.error) || t('admin.oauthError');
    return;
  }
  // el secreto escrito se borra del campo: no debe quedar a la vista
  $('oauth-' + prov + '-secret').value = '';
  pintarOAuth(r.proveedores || {});
  err.hidden = false;
  err.className = 'ayuda ok';
  err.textContent = t('admin.oauthGuardadoOk');
}

async function borrarOAuth(prov) {
  const err = $('oauth-error');
  err.hidden = true;
  err.className = 'ayuda';
  let r;
  try {
    r = await api('/api/admin/oauth', { accion: 'borrar', proveedor: prov });
  } catch (e) {
    err.hidden = false;
    err.textContent = t('admin.oauthError');
    return;
  }
  if (!r || r.ok === false) {
    err.hidden = false;
    err.textContent = (r && r.error) || t('admin.oauthError');
    return;
  }
  pintarOAuth(r.proveedores || {});
  err.hidden = false;
  err.className = 'ayuda ok';
  err.textContent = t('admin.oauthBorradoOk');
}


/* ============ ADMIN: PRUEBAS FREE Y AUDITORÍA ============
 * Muestra el estado de la prueba de una cuenta Free, permite ampliarla y
 * enseña la auditoría. Los datos salen del servidor; aquí solo se pintan. */

function _pruebaTexto(p) {
  if (!p) return t('admin.pruebaNoFree');
  if (p.vencida) return t('admin.pruebaVencida');
  return t('admin.pruebaActiva') + ' · ' + p.dias + ' ' + t('admin.pruebaDiasRestantes');
}

async function cargarAdminPruebas() {
  const err = $('admin-prueba-error');
  err.hidden = true;
  const sel = $('admin-prueba-usuario');
  let r;
  try { r = await api('/api/admin/usuarios'); }
  catch (e) {
    err.hidden = false;
    err.textContent = t('admin.oauthError');
    return;
  }
  sel.innerHTML = (r.usuarios || []).map(u =>
    '<option value="' + esc(u.usuario) + '">' + esc(u.usuario) +
    ' · ' + esc(u.rol || '') + '</option>').join('');
  await verPrueba();
  await cargarAuditoria();
}

async function verPrueba() {
  const err = $('admin-prueba-error');
  const sel = $('admin-prueba-usuario');
  const nom = sel && sel.value;
  if (!nom) return;
  err.hidden = true;
  let r;
  try { r = await api('/api/admin/usuario-prueba?usuario=' + encodeURIComponent(nom)); }
  catch (e) {
    err.hidden = false;
    err.textContent = t('admin.oauthError');
    return;
  }
  const p = r.prueba || {};
  const caja = $('prueba-estado');
  caja.innerHTML = '<div class="ficha-datos">' +
    '<div><span class="ficha-etiqueta">' + esc(t('admin.pruebaRol')) +
    '</span><span class="ficha-valor">' + esc(r.rol || '-') + '</span></div>' +
    '<div><span class="ficha-etiqueta">' + esc(t('admin.pruebaEstado')) +
    '</span><span class="ficha-valor">' + esc(_pruebaTexto(p)) + '</span></div>' +
    '<div><span class="ficha-etiqueta">' + esc(t('admin.pruebaInicio')) +
    '</span><span class="ficha-valor">' + esc(p.inicio || '-') + '</span></div>' +
    '<div><span class="ficha-etiqueta">' + esc(t('admin.pruebaVence')) +
    '</span><span class="ficha-valor">' + esc(p.vence || '-') + '</span></div>' +
    '</div>' +
    ((p.ampliaciones || []).length
      ? '<table class="admin-tabla"><thead><tr><th>' + esc(t('admin.pruebaAmpDias')) +
        '</th><th>' + esc(t('admin.pruebaAmpAdmin')) + '</th><th>' +
        esc(t('admin.pruebaAmpCuando')) + '</th></tr></thead><tbody>' +
        (p.ampliaciones || []).map(a => '<tr><td>' + esc(String(a.dias)) +
          '</td><td>' + esc(a.admin || '-') + '</td><td>' + esc(a.cuando || '-') +
          '</td></tr>').join('') + '</tbody></table>'
      : '<p class="ayuda">' + esc(t('admin.pruebaSinAmp')) + '</p>');
  // la ampliación solo tiene sentido para cuentas Free vivas o vencidas
  $('prueba-ampliar-caja').hidden = r.rol !== 'free';
}

async function ampliarPrueba() {
  const err = $('admin-prueba-error');
  err.hidden = true;
  const sel = $('admin-prueba-usuario');
  const nom = sel && sel.value;
  if (!nom) return;
  let dias;
  try { dias = parseInt($('admin-prueba-dias').value || '0', 10); }
  catch (e) { dias = 0; }
  if (!dias || dias < 1) {
    err.hidden = false;
    err.textContent = t('admin.pruebaDiasMal');
    return;
  }
  let r;
  try { r = await api('/api/admin/usuario-prueba',
                      { usuario: nom, dias: dias }); }
  catch (e) {
    err.hidden = false;
    err.textContent = t('admin.oauthError');
    return;
  }
  if (!r || r.ok === false) {
    err.hidden = false;
    err.textContent = (r && r.error) || t('admin.oauthError');
    return;
  }
  await verPrueba();
  await cargarAuditoria();
  err.hidden = false;
  err.className = 'ayuda ok';
  err.textContent = t('admin.pruebaAmpliadaOk');
}

async function cargarAuditoria() {
  let r;
  try { r = await api('/api/admin/auditoria', { limite: 60 }); }
  catch (e) { return; }
  const cuerpo = $('auditoria-cuerpo');
  if (!cuerpo) return;
  const filas = (r.sucesos || []).map(s => '<tr><td>' + esc(s.cuando || '-') +
    '</td><td>' + esc(s.admin || s.usuario || '-') + '</td><td>' +
    esc(s.objetivo || s.usuario || '-') + '</td><td>' + esc(s.accion || '-') +
    '</td><td>' + esc(s.detalle || '-') + '</td></tr>').join('');
  cuerpo.innerHTML = filas ||
    '<tr><td colspan="5">' + esc(t('admin.auditVacia')) + '</td></tr>';
}

document.querySelectorAll('.admin-tab').forEach(b => {
  b.onclick = () => {
    // Los paneles solo se mueven DENTRO de esta vista. La ventana
    // «Configuración» usa la misma clase `.admin-pan`: si se buscaran por
    // todo el documento, abrir una pestaña de Administración dejaba la otra
    // ventana sin panel activo, es decir, en blanco.
    const vista = b.closest('.vista');
    document.querySelectorAll('.admin-tab').forEach(x => x.classList.remove('activo'));
    document.querySelectorAll('.admin-pan').forEach(p => p.classList.remove('activo'));
    b.classList.add('activo');
    const prop = '.admin-pan[data-pan="' + b.dataset.pan + '"]';
    let pan = vista ? vista.querySelector(prop) : null;
    // Si en esta vista no hay ese panel, buscarlo en todo el documento:
    // sin esto el panel se queda display:none y se ve que no hay gráficas.
    if (!pan) {
      pan = document.querySelector(prop);
    }
    if (pan) pan.classList.add('activo');
    if (b.dataset.pan === 'estado') { cargarAdminEstado(); }
    if (b.dataset.pan === 'datos') { cargarAdminDatos(); }
    if (b.dataset.pan === 'memoria') { cargarAdminMemoria(); }
    if (b.dataset.pan === 'resumen') { cargarAdminResumen(); }
    if (b.dataset.pan === 'diagnostico') { cargarAdminDiagnostico(); }
    if (b.dataset.pan === 'graficas') { cargarAdminGraficas(); }
    if (b.dataset.pan === 'propuestas') { cargarAdminPropuestas(); }
    if (b.dataset.pan === 'fichas') { cargarAdminFichas(); }
    if (b.dataset.pan === 'oauth') { cargarAdminOAuth(); }
    if (b.dataset.pan === 'pruebas') { cargarAdminPruebas(); }
  };
});
$('admin-diag-probar').onclick = probarAPIsAdmin;
/* Desplegar la lista de cuentas sin datos (panel «Resums i privacitat»). */
(() => {
  const el = $('admin-res-sin-datos');
  const tarjeta = el && el.closest('.admin-card');
  if (tarjeta) {
    tarjeta.onclick = desplegarResSinDatos;
    tarjeta.setAttribute('role', 'button');
    tarjeta.tabIndex = 0;
  }
})();
$('admin-graf-cargar').onclick = cargarAdminGraficas;
/* Cambiar el periodo ya vale: no hace falta pulsar «Cargar» después. */
$('admin-graf-dias').onchange = () => cargarAdminGraficas();
$('admin-ficha-cargar').onclick = verFichaUsuario;
$('oauth-google-guardar').onclick = () => guardarOAuth('google');
$('oauth-google-borrar').onclick = () => borrarOAuth('google');
$('oauth-microsoft-guardar').onclick = () => guardarOAuth('microsoft');
$('oauth-microsoft-borrar').onclick = () => borrarOAuth('microsoft');
$('admin-prueba-ver').onclick = verPrueba;
$('admin-prueba-ampliar').onclick = ampliarPrueba;

/* ================= PONER LA LETRA A MANO =================
 * La letra de una canción se puede corregir o escribir aqui: se guarda en el
 * equipo y, a partir de ahi, ya no se busca en internet. */
/* ================= ECUALIZADOR POR CANCIÓN =================
 * Diez bandas de verdad (filtros en el grafo de audio), con presets y un
 * ajuste propio para cada canción que se guarda en el servidor de casa. */
let eqPuesto = false;

function eqPintarBandas() {
  const caja = $('eq-bandas');
  if (!caja) return;
  const vals = window.Ecualizador ? window.Ecualizador.valoresActuales() : [];
  caja.innerHTML = window.Ecualizador
    ? window.Ecualizador.BANDAS.map((hz, i) => `
      <div class="esc-eq-banda">
        <input type="range" min="-12" max="12" step="1"
          value="${vals[i] || 0}" data-eq-banda="${i}"
          aria-label="${window.Ecualizador.NOMBRES[i]} Hz"
          data-i18n-title="eq.banda" title="Banda ${window.Ecualizador.NOMBRES[i]} Hz">
        <i>${(vals[i] > 0 ? '+' : '') + (vals[i] || 0)}</i>
        <b>${window.Ecualizador.NOMBRES[i]}</b>
      </div>`).join('')
    : '';
  caja.querySelectorAll('[data-eq-banda]').forEach(r => {
    r.oninput = () => {
      const i = +r.dataset.eqBanda;
      window.Ecualizador.ponerBanda(i, +r.value);
      const etiqueta = r.parentElement.querySelector('i');
      if (etiqueta) etiqueta.textContent = (r.value > 0 ? '+' : '') + r.value;
      eqQuitarMarcaPresets();
      eqGuardar();
    };
  });
}

function eqPintarPresets() {
  const caja = $('eq-presets');
  if (!caja || !window.Ecualizador) return;
  const lista = window.Ecualizador.presets();
  const vals = window.Ecualizador.valoresActuales();
  /* Al abrir el ecualizador no quedaba NINGÚN preset marcado, y daba la
     sensación de que no había nada puesto (Albert, 01/12/2026: «x defecto no
     te marca ninguno»). Ahora se marca el que coincida con lo que hay
     aplicado; si no coincide ninguno, el «plano», que es el estándar. */
  let marca = lista.find(p => p.valores.length === vals.length &&
                              p.valores.every((v, i) => v === vals[i]));
  if (!marca) marca = lista.find(p => p.clave === 'plano') || lista[0];
  caja.innerHTML = lista.map(p =>
    `<button data-eq-preset="${p.clave}" class="${p === marca ? 'activo' : ''}">`
    + `${esc(t('eq.pre.' + p.clave))}</button>`
  ).join('');
  caja.querySelectorAll('[data-eq-preset]').forEach(b => {
    b.onclick = () => {
      window.Ecualizador.preset(b.dataset.eqPreset);
      eqPintarBandas();
      caja.querySelectorAll('button').forEach(x =>
        x.classList.toggle('activo', x === b));
      eqGuardar();
    };
  });
}

function eqQuitarMarcaPresets() {
  const caja = $('eq-presets');
  if (caja) caja.querySelectorAll('button').forEach(x => x.classList.remove('activo'));
}

function eqAsegurar() {
  if (eqPuesto) return;
  asegurarAnalizador(true);          // el ecualizador se abre a mano
  /* La cadena va ENTRE la canción y los altavoces. Como el analizador ya
     estaba conectado a la salida, se inserta el ecualizador delante: así el
     medidor ve el sonido TAL CUAL se oye (con el ecualizador aplicado). */
  const ok = window.Ecualizador && window.Ecualizador.conectar({
    ctx: audioCtx,
    entrada: analizador ? analizador : crearFuenteSiHaceFalta(),
    /* Si el sonido solo se ANALIZA (capturado), la cadena acaba en el
       silencio: el ecualizador se ve, pero no cambia el sonido — cambiar el
       sonido obligaría a pasarlo por el procesador y la música se pararía al
       bloquear la pantalla. */
    salida: salidaSilenciosa || (audioCtx ? audioCtx.destination : null)
  });
  if (ok) eqPuesto = true;
}

function crearFuenteSiHaceFalta() {
  // El analizador ya está conectado al destino; el ecualizador se engancha a
  // su salida, así que no hace falta nada más.
  return analizador;
}

async function eqCargar(c) {
  if (!c || !c.id) return;
  let bandas = null;
  try {
    const r = await api('/api/eq?cancion=' + encodeURIComponent(c.id));
    bandas = (r && r.ok) ? (r.bandas || []) : [];
  } catch (e) { bandas = []; }
  if (window.Ecualizador) {
    window.Ecualizador.aplicar(bandas && bandas.length === 10 ? bandas
                                                              : [0,0,0,0,0,0,0,0,0,0]);
  }
  eqPintarBandas();
  eqQuitarMarcaPresets();
}

let eqGuardarT = null;
function eqGuardar() {
  const c = cancionSonando();
  if (!c || !c.id || !window.Ecualizador) return;
  clearTimeout(eqGuardarT);
  eqGuardarT = setTimeout(async () => {
    await api('/api/eq', { cancion: c.id,
                           bandas: window.Ecualizador.valoresActuales() })
      .then(() => { const e = $('eq-guardado');
                    if (e) { e.textContent = t('eq.guardado');
                            setTimeout(() => { e.textContent = ''; }, 2000); } })
      .catch(() => {});
  }, 600);
}

$('esc-ecualizador').onclick = async () => {
  const caja = $('esc-eq');
  if (!caja) return;
  if (!caja.hidden) { caja.hidden = true; return; }
  eqAsegurar();
  /* Al abrirse, el panel BAJA hasta verse entero: vive dentro de un
     contenedor que se desplaza y si no, las bandas se quedaban debajo de
     todo, fuera de la vista (Albert, 06/12/2026). */
  setTimeout(() => caja.scrollIntoView({ block: 'nearest', behavior: 'smooth' }), 60);
  eqPintarPresets();
  /* Las bandas se pintan SIEMPRE, incluso si no hay canción identificada: si
     no, el panel se abría vacío y parecía que el ecualizador no funcionaba
     (Albert, 04/12/2026: «¿dónde está la opción del ecualizador?»). */
  eqPintarBandas();
  await eqCargar(cancionSonando());
  caja.hidden = false;
};

/* Cerrar el ecualizador con su propia ✕. El botón que lo abrió queda debajo
   del panel y fuera de la vista, así que antes no había manera de quitarlo. */
$('eq-cerrar').onclick = () => {
  const caja = $('esc-eq');
  if (caja) { caja.hidden = true; }
};
$('eq-activo').onchange = () => {
  if (window.Ecualizador) window.Ecualizador.activar($('eq-activo').checked);
};

/* ================= JUEGO: ADIVINA LA CANCIÓN =================
 * Suena un trozo de una canción de la biblioteca y hay que acertarla entre
 * cuatro. Con tu música, no con un catálogo: es lo que ninguna app de
 * música permite hacer hoy. */
/* Pantalla completa de juego (4.3.0): los juegos se abren ocupando todo
   (proyector/TV incluidos) y se sale con su botón ✕ o con salirPantallaJuego.
   El Fullscreen API es un extra: donde no exista o lo nieguen (iOS), la capa
   fija ya ocupa el 100 % igual. Wake Lock para que no se apague la pantalla
   en plena partida. */
let _pantallaJuego = false;
function entrarPantallaJuego(el) {
  if (!_pantallaJuego) { _pantallaJuego = true; pantallaDespierta(); }
  if (el && el.requestFullscreen) {
    try {
      const p = el.requestFullscreen();
      if (p && p.catch) p.catch(() => {});
    } catch (e) { /* sin más: manda la capa fija */ }
  }
}
function salirPantallaJuego() {
  document.body.classList.remove('jugando-karaoke');
  if (_pantallaJuego) { _pantallaJuego = false; pantallaDormir(); }
  if (document.fullscreenElement) {
    try {
      const p = document.exitFullscreen();
      if (p && p.catch) p.catch(() => {});
    } catch (e) {}
  }
}
/* Factor de fundido de juego: compone dentro de volPoner() con el volumen
   de la persona, el equilibrado y el del sueño. Al cortar el fragmento se
   deja otra vez a 1 para no tocar el volumen del resto de la app. */
function juegoFundidoPoner(f) {
  _juegoFundido = Math.max(0, Math.min(1, Number(f) || 0));
  volPoner(_volPuro);
}

document.addEventListener('fullscreenchange', () => {
  if (!document.fullscreenElement) {
    document.body.classList.remove('jugando-karaoke');
  }
});

let juegoRonda = null;
let juegoOpciones = [];
let juegoFundidoTimer = 0;   // intervalo del desvanecimiento de la pista

function juegoMarcador() {
  const m = window.JuegoAdivina ? window.JuegoAdivina.marcador() : null;
  if (!m) return;
  $('juego-puntos').textContent = String(m.puntos);
  $('juego-racha').textContent = String(m.racha);
  $('juego-aciertos').textContent = m.aciertos + '/' + m.rondas;
}

function juegoPintarOpciones(lista) {
  const caja = $('juego-opciones');
  if (!caja) return;
  juegoOpciones = lista;
  caja.innerHTML = lista.map(o => `
    <button data-juego-op="${o.id}">
      <span>${esc(o.titulo || t('comun.sinTitulo'))}</span>
      <small>${esc(o.artista || '')}</small>
    </button>`).join('');
  caja.querySelectorAll('[data-juego-op]').forEach(b => {
    b.onclick = () => {
      if (!juegoRonda) return;
      const res = window.JuegoAdivina.responder(b.dataset.juegoOp);
      caja.querySelectorAll('button').forEach(x => {
        x.disabled = true;
        if (x.dataset.juegoOp === res.correcta.id) x.classList.add('acierto');
        else if (x === b) x.classList.add('fallo');
      });
      $('juego-estado').textContent = res.ok
        ? t('juego.acertada').replace('{t}', res.correcta.titulo)
                             .replace('{a}', res.correcta.artista)
        : t('juego.eraLa').replace('{t}', res.correcta.titulo)
                          .replace('{a}', res.correcta.artista);
      /* Voz real: «¡Correcto!» / «Casi…» antes del resultado. */
      djPizarra('jueg', res.ok ? 1 : 2);
      juegoFraseRacha(res.racha);
      juegoMarcador();
      juegoRonda = null;
      $('juego-otra').hidden = false;
      window.JuegoAdivina.pararTemporizador();
      clearInterval(juegoFundidoTimer);
      juegoFundidoTimer = 0;
      juegoFundidoPoner(1);
      pausaNuestra();
    };
  });
}

async function juegoNuevaRonda() {
  if (!window.JuegoAdivina) return;
  /* Éxitos hiperconocidos (4.3.0): el juego va de reconocer canciones que
     todo el mundo conoce, no de adivinar la propia biblioteca. Si faltara
     el catálogo de famosas, se juega con la biblioteca de siempre. */
  const fuenteCanciones =
    (window.FAMOSAS_CANCIONES && window.FAMOSAS_CANCIONES.length >= 4)
      ? window.FAMOSAS_CANCIONES : biblioteca;
  if (window.JuegoAdivina.preparar(fuenteCanciones) < 4) {
    $('juego-estado').textContent = t('juego.pocas');
    return;
  }
  const caja = $('juego-opciones');
  if (caja) caja.innerHTML = '';
  $('juego-otra').hidden = true;
  $('juego-estado').textContent = t('juego.buscando');
  /* «Escucha: ¿qué canción es?» con voz real. */
  djPizarra('rondaCan', 1);
  const r = window.JuegoAdivina.nuevaRonda(
    null,
    (ops) => juegoPintarOpciones(ops),
    async (cancion, segundos) => {
      // Suena la pista desde un punto que no es el principio.
      try {
        const okSonido = await sonarFicha(cancion);
        if (okSonido === false) {
          $('juego-estado').textContent = t('err.red');
          return;
        }
        const dur = audio.duration;
        const desde = window.JuegoAdivina.puntoDePartida(
          dur && isFinite(dur) ? dur : 0);
        const saltarAlPunto = () => {
          try { audio.currentTime = desde; } catch (e) {}
        };
        saltarAlPunto();
        audio.addEventListener('loadedmetadata', saltarAlPunto, { once: true });
        audio.muted = false;
        $('juego-estado').textContent = t('juego.escuchando');
        /* Desvanecimiento en los últimos 1,5 s y corte al llegar: antes
           solo cambiaba el texto y la canción seguía entera mientras
           elegías (Albert, 13/12/2026). */
        clearInterval(juegoFundidoTimer);
        const durMsJuego = window.JuegoAdivina.SEGUNDOS_PISTA * 1000;
        const t0Juego = Date.now();
        juegoFundidoTimer = setInterval(() => {
          const quedan = durMsJuego - (Date.now() - t0Juego);
          juegoFundidoPoner(window.JuegoAnuncios
            ? window.JuegoAnuncios.factorFundido(quedan)
            : (quedan > 1500 ? 1 : Math.max(0, quedan / 1500)));
          if (quedan <= 0) {
            clearInterval(juegoFundidoTimer);
            juegoFundidoTimer = 0;
          }
        }, 100);
        window.JuegoAdivina.escuchar(dur, () => {
          try { pausaNuestra(); } catch (e) {}
          juegoFundidoPoner(1);
          $('juego-estado').textContent = t('juego.toca');
        });
      } catch (e) {
        $('juego-estado').textContent = t('err.red');
      }
    });
  if (!r) { $('juego-estado').textContent = t('juego.pocas'); return; }
  juegoRonda = r;
}

function juegoAbrir() {
  $('juego').hidden = false;
  entrarPantallaJuego($('juego'));
  if (window.JuegoAdivina) window.JuegoAdivina.reiniciar();
  juegoMarcador();
  $('juego-opciones').innerHTML = '';
  $('juego-estado').textContent = t('juego.listo');
  $('juego-otra').hidden = true;
}

$('juego-cerrar').onclick = () => {
  salirPantallaJuego();
  $('juego').hidden = true;
  if (window.JuegoAdivina) window.JuegoAdivina.pararTemporizador();
  clearInterval(juegoFundidoTimer);
  juegoFundidoTimer = 0;
  juegoFundidoPoner(1);
  juegoRonda = null;
  pausaNuestra();
};
$('juego-empezar').onclick = () => juegoNuevaRonda();
$('juego-otra').onclick = () => juegoNuevaRonda();
$('juego-reiniciar').onclick = () => {
  if (window.JuegoAdivina) window.JuegoAdivina.pararTemporizador();
  clearInterval(juegoFundidoTimer);
  juegoFundidoTimer = 0;
  juegoFundidoPoner(1);
  if (window.JuegoAdivina) window.JuegoAdivina.reiniciar();
  juegoMarcador();
  $('juego-otra').hidden = true;
};

/* ================= JUEGO: ADIVINA EL ANUNCIO =================
 * Suena el jingle 8 segundos (y se corta), eliges la marca entre cuatro y
 * se revela el anuncio en VÍDEO. Marcador en grupo: una pantalla, todos
 * juegan (TV/proyector). El catálogo es inverso: marca/año → anuncio. */
let anuncioRonda = null;
let anuncioTemporizador = 0;

function anuncioMarcador() {
  const m = window.JuegoAnuncios ? window.JuegoAnuncios.marcador() : null;
  if (!m) return;
  $('anuncio-puntos').textContent = String(m.puntos);
  $('anuncio-racha').textContent = String(m.racha);
  $('anuncio-aciertos').textContent = m.aciertos + '/' + m.rondas;
}

function anuncioPintarOpciones(lista) {
  const caja = $('anuncio-opciones');
  if (!caja) return;
  caja.innerHTML = lista.map(o => `
    <button data-anuncio-op="${esc(o.id)}">
      <span>${esc(o.marca || '')}</span>
    </button>`).join('');
  caja.querySelectorAll('[data-anuncio-op]').forEach(b => {
    b.onclick = () => {
      if (!anuncioRonda) return;
      const res = window.JuegoAnuncios.responder(b.dataset.anuncioOp);
      caja.querySelectorAll('button').forEach(x => {
        x.disabled = true;
        if (x.dataset.anuncioOp === res.correcta.id) x.classList.add('acierto');
        else if (x === b) x.classList.add('fallo');
      });
      $('anuncio-estado').textContent = res.ok
        ? t('anuncio.acertada').replace('{m}', res.correcta.marca)
                                .replace('{p}', res.correcta.producto)
                                .replace('{a}', res.correcta.ano)
        : t('anuncio.eraDe').replace('{m}', res.correcta.marca)
                            .replace('{p}', res.correcta.producto)
                            .replace('{a}', res.correcta.ano);
      /* Voz real: «¡Correcto!» / «Casi…» antes del resultado. */
      djPizarra('jueg', res.ok ? 1 : 2);
      juegoFraseRacha(res.racha);
      anuncioMarcador();
      anuncioRonda = null;
      $('anuncio-otra').hidden = false;
      clearInterval(anuncioTemporizador);
      anuncioTemporizador = 0;
      juegoFundidoPoner(1);
      try { pausaNuestra(); } catch (e) {}
      /* Revelación: fotograma nítido y el anuncio en vídeo, con «Y era de…» */
      const img = $('anuncio-pista-img');
      if (img) { img.classList.remove('difuminada'); img.style.filter = ''; }
      djPizarra('revela', 1);
      const cajaV = $('anuncio-video');
      cajaV.hidden = false;
      cajaV.innerHTML =
        '<iframe src="' + esc(window.JuegoAnuncios.embedUrl(res.correcta)) +
        '" title="Anuncio" loading="lazy"' +
        ' allow="autoplay; encrypted-media; fullscreen" allowfullscreen></iframe>';
    };
  });
}

async function anuncioNuevaRonda() {
  if (!window.JuegoAnuncios) return;
  if (window.JuegoAnuncios.preparar(window.ANUNCIOS_DATA || []) < 4) {
    $('anuncio-estado').textContent = t('anuncio.pocas');
    return;
  }
  const caja = $('anuncio-opciones');
  if (caja) caja.innerHTML = '';
  const cajaV = $('anuncio-video');
  cajaV.innerHTML = '';
  cajaV.hidden = true;
  $('anuncio-pista').hidden = true;
  $('anuncio-otra').hidden = true;
  $('anuncio-estado').textContent = t('anuncio.buscando');
  /* «Suena el anuncio: ¿qué marca era?» con voz real. */
  djPizarra('rondaAn', 1);
  const r = window.JuegoAnuncios.nuevaRonda((ops) => anuncioPintarOpciones(ops));
  if (!r) {
    $('anuncio-estado').textContent = t('anuncio.pocas');
    return;
  }
  anuncioRonda = r;
  /* La pista se ve borrosa desde ya, mientras el anuncio se busca. */
  const imgPista = $('anuncio-pista-img');
  imgPista.src = window.JuegoAnuncios.pistaUrl(r.anuncio);
  imgPista.classList.add('difuminada');
  imgPista.style.filter = '';
  $('anuncio-pista').hidden = false;
  try {
    const ok = await sonarFicha(window.JuegoAnuncios.ficha(r.anuncio));
    if (ok === false) throw new Error('sin audio');
    const saltarAlJingle = () => {
      try { audio.currentTime = r.anuncio.inicio || 0; } catch (e) {}
    };
    saltarAlJingle();
    audio.addEventListener('loadedmetadata', saltarAlJingle, { once: true });
    audio.muted = false;
    const img = $('anuncio-pista-img');
    img.src = window.JuegoAnuncios.pistaUrl(r.anuncio);
    img.classList.add('difuminada');
    $('anuncio-pista').hidden = false;
    $('anuncio-estado').textContent = t('anuncio.escuchando');
    /* Fundido final + fotograma que se aclara (18→6 px) durante la pista:
       al llegar a los 8 s se pausa con el volumen ya en cero y se restaura. */
    clearInterval(anuncioTemporizador);
    juegoFundidoPoner(1);
    const durMsAnuncio = window.JuegoAnuncios.SEGUNDOS_PISTA * 1000;
    const t0Anuncio = Date.now();
    anuncioTemporizador = setInterval(() => {
      const hechos = Date.now() - t0Anuncio;
      const quedan = durMsAnuncio - hechos;
      juegoFundidoPoner(window.JuegoAnuncios.factorFundido(quedan));
      img.style.filter = 'blur(' +
        window.JuegoAnuncios.blurPista(hechos / durMsAnuncio) +
        'px) saturate(.7)';
      if (quedan <= 0) {
        clearInterval(anuncioTemporizador);
        anuncioTemporizador = 0;
        try { pausaNuestra(); } catch (e) {}
        juegoFundidoPoner(1);
        $('anuncio-estado').textContent = t('anuncio.toca');
      }
    }, 100);
  } catch (e) {
    $('anuncio-estado').textContent = t('err.red');
  }
}

function anuncioAbrir() {
  $('anuncio-juego').hidden = false;
  entrarPantallaJuego($('anuncio-juego'));
  if (window.JuegoAnuncios) window.JuegoAnuncios.reiniciar();
  anuncioMarcador();
  $('anuncio-opciones').innerHTML = '';
  $('anuncio-video').innerHTML = '';
  $('anuncio-video').hidden = true;
  $('anuncio-pista').hidden = true;
  $('anuncio-estado').textContent = t('anuncio.estadoListo');
  $('anuncio-otra').hidden = true;
}

function anuncioCerrar() {
  salirPantallaJuego();
  $('anuncio-juego').hidden = true;
  clearInterval(anuncioTemporizador);
  anuncioTemporizador = 0;
  juegoFundidoPoner(1);
  anuncioRonda = null;
  try { pausaNuestra(); } catch (e) {}
  const cajaV = $('anuncio-video');
  if (cajaV) cajaV.innerHTML = '';
}

$('anuncio-cerrar').onclick = () => anuncioCerrar();
$('anuncio-empezar').onclick = () => anuncioNuevaRonda();
$('anuncio-otra').onclick = () => anuncioNuevaRonda();
$('anuncio-reiniciar').onclick = () => {
  clearInterval(anuncioTemporizador);
  anuncioTemporizador = 0;
  juegoFundidoPoner(1);
  if (window.JuegoAnuncios) window.JuegoAnuncios.reiniciar();
  anuncioMarcador();
  $('anuncio-otra').hidden = true;
};

/* Las tres tarjetas de la sección Juegos. */
const _btnJuegosCancion = $('juegos-cancion-abrir');
if (_btnJuegosCancion) _btnJuegosCancion.onclick = () => juegoAbrir();
const _btnJuegosAnuncio = $('juegos-anuncio-abrir');
if (_btnJuegosAnuncio) _btnJuegosAnuncio.onclick = () => anuncioAbrir();
const _btnJuegosKaraoke = $('juegos-karaoke-ir');
if (_btnJuegosKaraoke) _btnJuegosKaraoke.onclick = () => {
  irA('biblioteca');
};

$('esc-poner-letra').onclick = async () => {
  const c = biblioteca[estado.indice] || (estado.cola && estado.cola[estado.indice]);
  if (!c) { aviso(t('radio.sinCancion'), true); return; }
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
      if (escModo === 'karaoke' || escModo === 'letra') await cargarLetra(c);
    } catch (e) { $('letra-error').textContent = t('err.red'); $('letra-error').hidden = false; }
  };
};
$('letra-cerrar').onclick = () => { $('letra-editar').hidden = true; };

/* ================= KARAOKE PUNTUADO =================
 * Cantas y SoundDS te puntúa: la afinación, las frases y la racha.
 * Todo se mide aquí, con el micrófono y el analizador de la canción; nada
 * sale de este aparato. Si el navegador no da micro, se dice y se sigue con
 * el karaoke de siempre (la letra). */
let karaokeActivo = false;
let karaokeRecord = null;        // el mejor de este aparato, por canción

function _karaokeRecordClave(c) {
  return 'soundds.karaoke.' + (c && c.id ? c.id : 'x');
}
function _karaokeRecordDe(c) {
  try { return JSON.parse(localStorage.getItem(_karaokeRecordClave(c)) || 'null'); }
  catch (e) { return null; }
}
function _karaokeRecordGuardar(c, nota) {
  try { localStorage.setItem(_karaokeRecordClave(c), JSON.stringify(nota)); }
  catch (e) {}
}

/* La línea de letra que toca ahora: la necesita el módulo para contar frases
   y para no puntuar en los silencios entre frase y frase. */
function _karaokeLineaActiva() {
  if (!letraLineas || !letraLineas.length) return -1;
  const ahora = tiempoLetra();
  let idx = -1;
  for (let i = 0; i < letraLineas.length; i++) {
    if (letraLineas[i].t <= ahora + 0.05) idx = i; else break;
  }
  return idx;
}

function karaokePintarEstado(e) {
  const puntos = $('x-kar-puntos');
  if (puntos) puntos.textContent = String(e.puntos || 0);
  const afi = $('x-kar-afinacion');
  if (afi) afi.textContent = e.medidos
    ? Math.round(100 * e.buenos / e.medidos) + '%' : '—';
  const fr = $('x-kar-frases');
  if (fr) fr.textContent = String(e.frases || 0);
  const ra = $('x-kar-racha');
  if (ra) ra.textContent = String(e.racha || 0);
  // El afinador: la aguja se mueve según los centos de distancia. Se acota a
  // ±1 octava (1200 centos) para que no se salga de la pista.
  const caja = $('x-kar-afinador');
  const aguja = $('x-kar-aguja');
  if (caja && aguja) {
    let pos = 50, estado = e.estado || 'silencio';
    if (e.notas > 0 && e.cancion > 0) {
      const c = Math.max(-1200, Math.min(1200, KaraokePuntos.cientos(e.notas, e.cancion)));
      pos = 50 + (c / 1200) * 46;
      estado = e.estado;
    }
    aguja.style.left = pos + '%';
    caja.dataset.estado = estado;

    /* La línea de la letra SE ENCIENDE cuando la estás cantando afinada: la
       palabra se ilumina justo cuando aciertas (idea de la comunidad: el
       karaoke que responde a la voz, no solo la puntuación al final). */
    const linea = document.querySelector('.letra .activa, .letra .karaoke-linea');
    if (linea) {
      let centos = 0;
      if (e.notas > 0 && e.cancion > 0) {
        centos = Math.abs(KaraokePuntos.cientos(e.notas, e.cancion));
      }
      const afinada = centos > 0 && centos < 30;
      linea.classList.toggle('afinada', afinada);
      if (afinada) linea.style.setProperty('--x-pulso', String(1 - centos / 30));
    }
  }
  const pista = $('x-kar-pista');
  if (pista && e.estado) {
    const nombres = {
      perfecto: t('kar.alentaPerfecto'), bien: t('kar.alentaBien'),
      regular: t('kar.alentaRegular'), desafinado: t('kar.alentaDesafinado'),
      bajo: t('kar.alentaBajo'), alto: t('kar.alentaAlto'),
      silencioso: t('kar.canta'), solo: t('kar.soloTu')
    };
    pista.textContent = nombres[e.estado] || t('kar.canta');
  }
}

async function karaokeNotaFinal(res, c) {
  const caja = $('x-kar');
  if (!caja) return;
  const anterior = karaokeRecord;
  const record = !anterior || res.nota > (anterior.nota || 0);
  if (record) _karaokeRecordGuardar(c, res);
  /* La nota se guarda también EN EL SERVIDOR: así sigue a la cuenta a
     cualquier aparato y sirve para el ranking de la casa (era local y se
     perdía al cambiar de móvil). */
  let delServidor = null;
  if (c && c.id) {
    try {
      delServidor = await api('/api/karaoke/nota', {
        cancion_id: c.id, nota: res.nota, afinacion: res.afinacion,
        precision: res.precision, puntos: res.puntos
      });
    } catch (e) { delServidor = null; }
  }
  /* En DÚO, esta nota es solo la MITAD: se manda a la sala y el servidor
     junta las DOS. Mientras falte la otra, se espera (y se dice). */
  if (duoActivo()) {
    const r = await duoNota(res);
    if (r && r.resultado) { pintarDuoFinal(r.resultado); return; }
    caja.innerHTML = `
      <div class="x-kar-nota">
        <div class="x-kar-nota-num">${res.nota}</div>
        <p class="x-kar-nota-txt">${esc(t('duo.tuNota').replace('{n}', String(res.nota)))}</p>
        <p class="x-kar-nota-txt">${esc(t('duo.esperandoNota'))}</p>
      </div>`;
    return;
  }
  caja.innerHTML = `
    <div class="x-kar-nota">
      <div class="x-kar-nota-num">${res.nota}</div>
      <p class="x-kar-nota-txt">${esc(t('kar.notaDe').replace('{n}', String(res.nota)))}</p>
      <div class="x-kar-nota-detalle">
        <span><b>${res.afinacion}%</b> ${esc(t('kar.afinacion'))}</span>
        <span><b>${res.precision}%</b> ${esc(t('kar.precision'))}</span>
        <span><b>${res.frases}</b> ${esc(t('kar.frases'))}</span>
        <span><b>${res.puntos}</b> ${esc(t('kar.puntos'))}</span>
        <span><b>${res.segundos}s</b> ${esc(t('kar.tiempo'))}</span>
      </div>
      <p class="x-kar-nota-txt">${record
        ? esc(t('kar.recordNuevo'))
        : esc(t('kar.recordAntiguo').replace('{n}', String(anterior && anterior.nota || 0)))}
      ${delServidor && delServidor.ok && delServidor.record
        ? esc(t('kar.recordServidor')) : ''}</p>
      <div class="x-kar-botones">
        <button class="mini" id="x-kar-otra">${esc(t('kar.otraVez'))}</button>
      </div>
    </div>`;
  /* Nota final con voz real: «Tu nota es…» + el número con la del navegador. */
  djPizarra('kar', 8, () => djDecir(String(res.nota)));
  const otra = $('x-kar-otra');
  if (otra) otra.onclick = () => { karaokeArrancar(); };
}

async function karaokeArrancar() {
  const c = cancionSonando();
  const caja = $('x-kar');
  if (!c || !caja) {
    /* Sin canción no se puede cantar nada: antes no pasaba ABSOLUTAMENTE nada
       al pulsar el botón y parecía que la app estaba rota (29/11/2026). */
    aviso(t('radio.sinCancion'), true);
    return;
  }
  /* Segundo toque con el karaoke ya en marcha (o arrancando): fuera. Sin
     esta guarda, el segundo arranque moría con «ya está» y tumbaba la
     sesión buena dejando el micro abierto sin puntuar (14/12/2026). */
  if (karaokeActivo) return;
  /* Cantando = a pantalla completa (4.3.0): fuera barra y distracciones,
     también en el proyector. Se sale con «Salir del juego» o al terminar. */
  document.body.classList.add('jugando-karaoke');
  entrarPantallaJuego($('escucha'));
  /* 4.3.6 — InvalidStateError en iPhone pese a tener el contexto corriendo
     (captura de Albert, 14/12/2026): con la canción sonando, la sesión de
     audio queda en «solo reproducción» y Safari 26 deniega el micro sin ni
     preguntar. Secuencia que lo libera: se pausa la canción y se suspende
     el contexto de su análisis ANTES de pedir el micro (adentro,
     pedirMicro declara la sesión «play-and-record»). En cuanto llega el
     micro se reanuda el contexto; la canción vuelve más abajo, por el
     camino normal de siempre. _micPidiendo impide que la vigía de
     cobertura resucite la canción mientras el sistema pregunta. */
  const estabaSonandoKar = !!audio && !audio.paused;
  _micPidiendo = true;
  _ultimoReintentoRed = Date.now();
  if (audio) { try { pausaNuestra(); } catch (e) {} }
  if (audioCtx) { try { await audioCtx.suspend(); } catch (e) {} }
  const rMicro = await KaraokePuntos.pedirMicro(audioCtx);
  _micPidiendo = false;
  _ultimoReintentoRed = Date.now();
  if (audioCtx) {
    try { audioCtx.resume().catch(() => {}); } catch (e) {}
    /* En la app instalada el contexto de la canción puede quedarse
       suspendido tras el permiso del micro (Albert, 15/12/2026: micro
       activo pero sin puntuar; en Safari sí): se espera a que corra de
       verdad antes de seguir puntuando. */
    const t0Kar = Date.now();
    while (audioCtx.state === 'suspended' && Date.now() - t0Kar < 800) {
      await new Promise(r => setTimeout(r, 50));
      try { audioCtx.resume().catch(() => {}); } catch (e) {}
    }
  }
  if (!rMicro.ok) {
    aviso(rMicro.error === 'NotReadableError' ? t('kar.microOcupado')
        : (rMicro.error === 'sinMicro' ? t('kar.sinMicro')
        : (rMicro.error === 'NotAllowedError' || rMicro.error === 'permiso'
           ? t('kar.sinPermiso')
           : t('kar.microError', { n: rMicro.error }))), true);
    /* La canción estaba sonando: vuelve lo que la petición del micro pausó. */
    if (estabaSonandoKar) { try { await player.resume(); } catch (e) {} }
    salirPantallaJuego();
    if (duoActivo()) {
      await duoNota({ nota: 0, afinacion: 0, precision: 0,
                      puntos: 0, frases: 0 });
    }
    return;
  }
  /* La canción se pone en marcha MÁS ABAJO: el micro se pide primero, en
     la cadena del gesto del botón (en iOS, esperar a que suene rompe la
     activación y Safari deniega aunque el permiso esté en Permitir). */
  karaokeRecord = _karaokeRecordDe(c);
  // Con letra sin tiempos no se puede puntuar frase a frase: se avisa y se
  // sigue (se puntúa la afinación igual, que es lo que más se nota).
  if (!letraLineas || !letraLineas.length) {
    aviso(t('kar.sinTiempos'));
  }
  karaokeActivo = true;
  caja.hidden = false;
  caja.innerHTML = `
    <div class="x-kar-marcador">
      <div class="x-kar-puntos"><span id="x-kar-puntos">0</span>
        <small>${esc(t('kar.puntos'))}</small></div>
      <div class="x-kar-datos">
        <span><b id="x-kar-afinacion">—</b><small>${esc(t('kar.afinacion'))}</small></span>
        <span><b id="x-kar-frases">0</b><small>${esc(t('kar.frases'))}</small></span>
        <span><b id="x-kar-racha">0</b><small>${esc(t('kar.racha'))}</small></span>
      </div>
    </div>
    <div class="x-kar-afinador" id="x-kar-afinador" data-estado="silencio">
      <span class="x-kar-aguja" id="x-kar-aguja"></span>
      <span class="x-kar-centro"></span>
    </div>
    <p class="x-kar-pista" id="x-kar-pista">${esc(t('kar.canta'))}</p>
    <div class="x-kar-botones">
      <button class="mini peligro" id="x-kar-parar">${esc(t('kar.parar'))}</button>
      <button class="mini" id="x-kar-salir">${esc(t('juegos.salir'))}</button>
    </div>`;
  $('x-kar-parar').onclick = () => karaokeTerminar();
  $('x-kar-salir').onclick = () => { karaokeTerminar(); salirPantallaJuego(); };

  // El analizador de la canción: el mismo que ya usa el ecualizador. Si aún
  // no está puesto, se pone ahora (hace falta que suene algo).
  asegurarAnalizador(true);          // «Canta y puntúa» se pulsa a mano
  if (audioCtx && audioCtx.state === 'closed') {
    /* La app instalada puede haber cerrado el grafo de la canción mientras
       dormía: un <audio> solo se puede conectar a un grafo una vez en la
       vida, así que el analizador queda muerto y nada puntúa (15/12/2026).
       Una recarga —con guarda para no entrar en bucle— lo deja nuevo. */
    karaokeActivo = false;
    caja.hidden = true;
    try {
      if (!sessionStorage.getItem('soundds.karRecarga')) {
        sessionStorage.setItem('soundds.karRecarga', '1');
        location.reload();
      }
    } catch (e) {}
    return;
  }
  try { sessionStorage.removeItem('soundds.karRecarga'); } catch (e) {}
  const promesaArranque = KaraokePuntos.arrancar({
    audioCtx: audioCtx,
    analizadorCancion: analizador,
    sampleRate: audioCtx ? audioCtx.sampleRate : 44100,
    lineaActiva: _karaokeLineaActiva,
    totalLineas: letraLineas ? letraLineas.length : 0,
    meToca: duoActivo() ? duoMeToca : null,
    alPuntuar: (e) => { karaokePintarEstado(e); karaokeFraseEstado(e);
                        if (e && typeof e.linea === 'number') duoFraseTurno(e.linea); }
  });
  /* Si la canción está parada, se pone en marcha: el karaoke se canta
     JUNTO a la música, no en silencio. */
  if (audio.paused) { try { await player.resume(); } catch (e) {} }
  const r = await promesaArranque;
  if (!r.ok) {
    /* El micro ya se pidió al principio (rMicro); esto cubre fallos tardíos. */
    karaokeActivo = false;
    caja.hidden = true;
    aviso(r.error === 'NotReadableError' ? t('kar.microOcupado')
        : (r.error === 'sinMicro' ? t('kar.sinMicro')
        : (r.error === 'NotAllowedError' || r.error === 'permiso'
           ? t('kar.sinPermiso')
           : t('kar.microError', { n: r.error }))), true);
    salirPantallaJuego();
    /* En DÚO hay que avisar igualmente: sin micro no se puede cantar, y si
       no se manda nada la otra mitad se quedaría esperando para siempre. */
    if (duoActivo()) {
      await duoNota({ nota: 0, afinacion: 0, precision: 0,
                      puntos: 0, frases: 0 });
    }
    return;   /* sin micro NO se entra en pantalla completa */
  }
  /* Cantando = a pantalla completa (4.3.0): fuera barra y distracciones,
     también en el proyector. Se sale con «Salir del juego» o al terminar. */
  document.body.classList.add('jugando-karaoke');
  entrarPantallaJuego($('escucha'));
}

function karaokeTerminar() {
  if (!karaokeActivo) return;
  salirPantallaJuego();
  KaraokePuntos.parar();
  karaokeActivo = false;
  const res = KaraokePuntos.resultado();
  const c = cancionSonando();
  if (!res.medidos) {
    /* En DÚO hay que mandar la nota AUNQUE no se haya oído nada: si no,
       la otra mitad se quedaría esperando el resultado para siempre. */
    if (duoActivo()) { karaokeNotaFinal(res, c); return; }
    const caja = $('x-kar');
    if (caja) caja.hidden = true;
    aviso(t('kar.sinCantar'), true);
    return;
  }
  karaokeNotaFinal(res, c);
}

$('esc-karaoke-jugar').onclick = () => karaokeArrancar();

/* Al acabar la canción se para el karaoke: si no, el marcador seguía
   corriendo en silencio hasta que alguien pulsara «Terminar». */
audio.addEventListener('ended', () => { if (karaokeActivo) karaokeTerminar(); });

/* ================= DÚO DE KARAOKE (dos móviles) =================
 * Dos personas cantan la MISMA canción al mismo tiempo, cada una con SU
 * MITAD de frases: las de índice par le tocan a una, las impares a la
 * otra. Como el reparto sale del ÝNDICE, los dos móviles calculan lo mismo
 * sin tener que enviarse la letra entera.
 *
 * La sincronía es el patrón de «Amb els teus»: nada de relojes
 * sincronizados ni WebSockets. El anfitrión manda la posición cada segundo
 * y el otro se ajusta; la hora de empezar la fija el SERVIDOR con 2,5 s de
 * margen, para que los dos móviles arranquen juntos aunque sus relojes no
 * coincidan. Y al final son las DOS notas: el servidor las junta y devuelve
 * UNA sola, la misma en los dos pantallas.
 *
 * Las salas viven en memoria. Si el servidor se reinicia, se vuelve a
 * abrir: no hay datos en peligro. */
const DUO = {
  sala: null, mitad: 0, anfitrion: null, conQuien: null,
  listo: false, listos: 0, t0: null, arrancado: false,
  timer: null, timerInicio: null,
  resultado: null, esperando: false,
};
let _duoFirma = null;            // para no repintar la caja cada segundo

function duoActivo() { return !!DUO.sala; }

/* ¿Esta frase de letra me toca a mí? Las pares a una mitad, las impares a
   la otra. Sin dúo, todo es tuyo (karaoke normal). */
function duoMeToca(i) { return !duoActivo() || (i % 2) === DUO.mitad; }

/* El turno cambia frase a frase en el dúo: se avisa con voz real al pasar
   de «no me toca» a «me toca» (empiezas tú / ahora te toca a ti). */
let _duoUltimoTurnoMio = null;
function duoFraseTurno(linea) {
  if (!duoActivo() || linea < 0) return;
  const mio = duoMeToca(linea);
  if (_duoUltimoTurnoMio !== null && mio !== _duoUltimoTurnoMio) {
    djPizarra(mio ? 'duo1' : 'duo2', 1);
  }
  _duoUltimoTurnoMio = mio;
}

async function duoCrear() {
  if (!usuario) { aviso(t('err.sesion')); return; }
  const c = cancionSonando();
  if (!c) { aviso(t('radio.sinCancion'), true); return; }
  const r = await api('/api/duo/crear', { cancion: c.id }).catch(() => null);
  if (!r || !r.ok) { aviso(t('duo.error'), true); return; }
  DUO.sala = r.sala; DUO.mitad = 0; DUO.conQuien = null;
  _duoReset();
  duoArrancar();
  _duoFirma = null;
  duoPintar();
  aviso(t('duo.creado').replace('{codigo}', r.sala));
}

async function duoUnir(codigo) {
  if (!usuario) { aviso(t('err.sesion')); return; }
  codigo = (codigo || '').trim().toUpperCase();
  if (codigo.length < 4) { aviso(t('duo.codigoCorto'), true); return; }
  const r = await api('/api/duo/unir', { sala: codigo }).catch(() => null);
  if (!r || !r.ok) {
    aviso(r && r.error === 'duo_lleno' ? t('duo.lleno')
          : r && r.error === 'sala_no_existe' ? t('duo.noExiste')
          : t('duo.error'), true);
    return;
  }
  DUO.sala = r.sala; DUO.mitad = r.mitad; DUO.conQuien = r.anfitrion || null;
  _duoReset();
  duoArrancar();
  _duoFirma = null;
  duoPintar();
  aviso(t('duo.dentro').replace('{anfitrion}', r.anfitrion || ''));
}

function _duoReset() {
  DUO.listo = false; DUO.listos = 0; DUO.t0 = null; DUO.arrancado = false;
  DUO.resultado = null; DUO.esperando = false;
  if (DUO.timerInicio) clearTimeout(DUO.timerInicio);
  DUO.timerInicio = null;
}

function duoArrancar() {
  if (DUO.timer) return;
  DUO.timer = setInterval(duoTick, 1000);
}

function duoParar() {
  if (DUO.timer) clearInterval(DUO.timer);
  if (DUO.timerInicio) clearTimeout(DUO.timerInicio);
  DUO.timer = null; DUO.timerInicio = null;
  DUO.sala = null; DUO.mitad = 0; DUO.conQuien = null;
  _duoReset();
}

async function duoSalir() {
  if (DUO.sala) {
    await api('/api/duo/salir', { sala: DUO.sala }).catch(() => {});
  }
  const enCaja = $('duo-caja');
  const enPanel = $('x-kar');
  duoParar();
  _duoFirma = null;
  if (enCaja) enCaja.hidden = true;
  /* Si seguía cantando a solas, el marcador se queda; si la ronda ya había
     acabado, se cierra la nota para poder empezar otra cosa. */
  if (!karaokeActivo && enPanel) enPanel.hidden = true;
}

async function duoTick() {
  if (!DUO.sala) return;
  const r = await api('/api/duo/estado?sala=' +
                      encodeURIComponent(DUO.sala)).catch(() => null);
  if (!r || !r.ok) {
    if (r && r.error === 'sala_no_existe') { duoParar(); _duoFirma = null; duoPintar(); }
    return;
  }
  DUO.conQuien = DUO.mitad === 0 ? (r.invitado || null) : (r.anfitrion || null);
  DUO.listos = r.listos || 0;

  /* La hora de empezar la ha fijado el servidor: se espera con un temporizador
     de verdad (no con la siguiente encuesta) para que los dos móviles
     arranquen al mismo tiempo y no con un segundo de diferencia. */
  if (r.t0 && !DUO.arrancado && !DUO.timerInicio) {
    DUO.t0 = r.t0;
    const falta = r.t0 * 1000 - Date.now();
    if (falta <= 0) duoEmpezar(r);
    else DUO.timerInicio = setTimeout(() => duoEmpezar(r), falta);
  }

  /* El invitado se pone donde está el anfitrión, como en «Amb els teus». */
  if (DUO.arrancado && DUO.mitad !== 0 && r.estado && r.estado.cancion) {
    duoAjustar(r.estado);
  }

  /* El anfitrión MANDA la posición mientras suena la ronda. */
  if (DUO.arrancado && DUO.mitad === 0) duoLatir();

  /* La otra mitad ya ha mandado su nota: se pinta el resultado conjunto,
     que es el MISMO en las dos pantallas porque lo calcula el servidor.
     Se comprueba SOLO que haya resultado (aunque falle la petición de la
     nota, el sondeo lo trae igual). */
  if (r.resultado && !DUO.resultado) {
    DUO.esperando = false;
    DUO.resultado = r.resultado;
    pintarDuoFinal(r.resultado);
  }

  duoPintar(r);
}

async function duoEmpezar(r) {
  if (DUO.arrancado) return;
  DUO.arrancado = true;
  DUO.t0 = r.t0 || null;
  if (DUO.timerInicio) clearTimeout(DUO.timerInicio);
  DUO.timerInicio = null;
  _duoFirma = null;
  duoPintar(r);

  /* La canción del dúo: si no es la mía, se busca en mi biblioteca (lo
     mismo que hace «Amb els teus»). Sin ella no hay dúo posible. */
  const mia = cancionSonando();
  if (!mia || String(mia.id) !== String(r.cancion)) {
    const otra = biblioteca.find(x => String(x.id) === String(r.cancion));
    if (!otra) {
      aviso(t('duo.sinBiblioteca'), true);
      duoSalir();
      return;
    }
    await sonarFicha(otra, { reanudar: 0 });
  } else {
    /* Los DOS empiezan la canción desde el principio: si no, cada uno
       estaría cantando una parte distinta de la letra. */
    if (audio.currentTime > 0.5) { try { player.seekTo(0); } catch (e) {} }
    if (audio.paused) { try { await player.resume(); } catch (e) {} }
  }

  /* Si estaba cantando a solas, se corta esa ronda y empieza la del dúo:
     no se enseña la nota intermedia, que no significaría nada. */
  if (karaokeActivo) { KaraokePuntos.parar(); karaokeActivo = false; }
  await karaokeArrancar();
}

/* El anfitrión manda la posición; el otro se ajusta si se desvía. */
async function duoAjustar(e) {
  const actual = cancionSonando();
  const misma = actual && String(actual.id) === String(e.cancion);
  if (!misma) {
    const c = biblioteca.find(x => String(x.id) === String(e.cancion)) || e.ficha;
    if (!c || !(c.archivo || c.referencia || c.fuente)) { aviso(t('duo.sinBiblioteca'), true); duoSalir(); return; }
    await sonarFicha(c, { reanudar: Math.max(0, (e.segundos || 0) - 1) });
    if (!e.sonando) pausarYGuardar();
    return;
  }
  const donde = audio.currentTime || 0;
  if (Math.abs(donde - (e.segundos || 0)) > 1.5) {
    player.seekTo(Math.max(0, e.segundos || 0));
  }
  if (e.sonando && audio.paused) player.resume().catch(() => {});
  if (!e.sonando && !audio.paused) pausarYGuardar();
}

async function duoLatir() {
  const c = cancionSonando();
  if (!c) return;
  await api('/api/duo/latir', {
    sala: DUO.sala, cancion: c.id,
    segundos: Math.round(audio.currentTime || 0),
    sonando: !audio.paused
  }).catch(() => {});
}

/* La nota de ESTA mitad, mandada a la sala. Devuelve la respuesta del
   servidor: con `resultado` cuando ya han cantado las DOS. */
async function duoNota(res) {
  if (!DUO.sala) return null;
  /* Se queda en «esperando» aunque falle la petición: el resultado llega
     por el sondeo de `duoTick` igualmente. */
  DUO.esperando = true;
  try {
    const r = await api('/api/duo/nota', {
      sala: DUO.sala,
      nota: res.nota, afinacion: res.afinacion, precision: res.precision,
      puntos: res.puntos, frases: res.frases
    });
    if (r && r.ok) {
      DUO.esperando = !r.resultado;
      if (r.resultado) DUO.resultado = r.resultado;
      return r;
    }
  } catch (e) { /* sin red: el sondeo sigue buscando el resultado */ }
  return null;
}

/* El resultado de los DOS, igual en las dos pantallas. */
function pintarDuoFinal(r) {
  const caja = $('x-kar');
  if (!caja) return;
  const gente = (r.gente || []).map(g =>
    esc(t('duo.suNota').replace('{quien}', String(g.nombre))
      .replace('{n}', String(g.nota)))).join(' · ');
  caja.innerHTML = `
    <div class="x-kar-nota">
      <div class="x-kar-nota-num">${_entero(r.nota)}</div>
      <p class="x-kar-nota-txt">${esc(t('duo.notaDuo').replace('{n}', String(_entero(r.nota))))}</p>
      <div class="x-kar-nota-detalle">
        <span><b>${_entero(r.puntos)}</b> ${esc(t('duo.puntosJuntos'))}</span>
        <span><b>${_entero(r.frases)}</b> ${esc(t('duo.frasesJuntas'))}</span>
        <span><b>${_entero(r.afinacion)}%</b> ${esc(t('kar.afinacion'))}</span>
        <span><b>${_entero(r.precision)}%</b> ${esc(t('kar.precision'))}</span>
      </div>
      <p class="x-kar-nota-txt">${gente}</p>
      <div class="x-kar-botones">
        <button class="mini peligro" id="x-kar-duo-salir">${esc(t('duo.salir'))}</button>
      </div>
    </div>`;
  const salir = $('x-kar-duo-salir');
  if (salir) salir.onclick = duoSalir;
}

/* Un entero de los que trae el servidor, por si acaso. */
function _entero(v) {
  const n = Math.round(Number(v) || 0);
  return n > 0 ? n : 0;
}

function duoAlternar() {
  const caja = $('duo-caja');
  if (!caja) return;
  caja.hidden = !caja.hidden;
  _duoFirma = null;
  if (!caja.hidden) duoPintar();
}

/* La caja del dúo: pedir código cuando no hay sala, y el estado cuando la
   hay. Solo se repinta cuando CAMBIA algo, para no pisar lo que se está
   escribiendo en el campo del código. */
function duoPintar(r) {
  const caja = $('duo-caja');
  if (!caja || caja.hidden) return;

  if (!DUO.sala) {
    if (_duoFirma === 'entrada') return;
    _duoFirma = 'entrada';
    caja.innerHTML = `
      <h4>${esc(t('duo.titulo'))}</h4>
      <p class="ayuda">${esc(t('duo.ayuda'))}</p>
      <div class="fila">
        <button class="mini primario" id="duo-crear">${esc(t('duo.crear'))}</button>
      </div>
      <div class="fila">
        <input class="mini" id="duo-codigo" maxlength="5"
               placeholder="${esc(t('duo.codigoPh'))}" autocomplete="off"
               autocapitalize="characters" spellcheck="false">
        <button class="mini" id="duo-unir">${esc(t('duo.unir'))}</button>
      </div>`;
    $('duo-crear').onclick = duoCrear;
    $('duo-unir').onclick = () => {
      const campo = $('duo-codigo');
      duoUnir(campo ? campo.value : '').then(() => { _duoFirma = null; duoPintar(); });
    };
    return;
  }

  const cuenta = (DUO.t0 && !DUO.arrancado)
    ? Math.max(0, Math.ceil(DUO.t0 - Date.now() / 1000)) : 0;
  const firma = ['sala', DUO.sala, DUO.conQuien, DUO.listo, DUO.listos,
                 DUO.arrancado, DUO.esperando, cuenta,
                 DUO.resultado ? 'fin' : ''].join('|');
  if (firma === _duoFirma) return;
  _duoFirma = firma;

  let cuerpo;
  if (DUO.resultado) {
    cuerpo = `<p class="duo-estado">${esc(t('duo.notaDuo')
      .replace('{n}', String(_entero(DUO.resultado.nota))))}</p>`;
  } else if (!DUO.arrancado) {
    if (cuenta > 0) {
      cuerpo = `<p class="duo-estado">${esc(t('duo.cuenta')
        .replace('{n}', String(cuenta)))}</p>`;
    } else if (DUO.listo) {
      cuerpo = `<p class="duo-estado">${esc(t('duo.listos')
        .replace('{n}', String(DUO.listos)))}</p>`;
    } else {
      cuerpo = `<div class="fila">
        <button class="mini primario" id="duo-listo">${esc(t('duo.listo'))}</button>
      </div>`;
    }
  } else if (DUO.esperando) {
    cuerpo = `<p class="duo-estado">${esc(t('duo.esperandoNota'))}</p>`;
  } else {
    cuerpo = `<p class="duo-estado">${esc(t(DUO.mitad === 0
      ? 'duo.miaPar' : 'duo.miaImpar'))}</p>`;
  }

  caja.innerHTML = `
    <div class="duo-codigo">${esc(DUO.sala)}</div>
    <p class="duo-estado">${esc(DUO.conQuien
      ? t('duo.dentro').replace('{anfitrion}', DUO.conQuien)
      : t('duo.esperando'))}</p>
    ${cuerpo}
    <div class="fila">
      <button class="mini peligro" id="duo-salir">${esc(t('duo.salir'))}</button>
    </div>`;
  const listo = $('duo-listo');
  if (listo) listo.onclick = duoListo;
  const salir = $('duo-salir');
  if (salir) salir.onclick = duoSalir;
}

async function duoListo() {
  const c = cancionSonando();
  if (!c) { aviso(t('radio.sinCancion'), true); return; }
  const r = await api('/api/duo/listo', { sala: DUO.sala, cancion: c.id })
    .catch(() => null);
  if (!r || !r.ok) { aviso(t('duo.error'), true); return; }
  DUO.listo = true;
  DUO.listos = r.listos || 0;
  if (r.t0) DUO.t0 = r.t0;
  _duoFirma = null;
  duoPintar(r);
}

if ($('x-kar-duo')) $('x-kar-duo').onclick = duoAlternar;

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
  /* Se guarda el contenido de antes en la variable del módulo (no en una local
     del cierre): así, cerrar la Ayuda desde donde sea sabe devolverlo. */
  if (_ayudaPrevio === null) _ayudaPrevio = cuerpo.innerHTML;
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
  /* Se quita la asignación de `ayuda-cerrar` de aquí: había DOS (esta y la del
     módulo) y la del módulo PISABA esta, así que al cerrar las novedades no se
     devolvía el contenido de antes y la Ayuda se quedaba con las novedades
     dentro para siempre. Ahora hay un solo manejador, compartido. */
}

/* El botón «Novedades» que va debajo del número de versión. */
if ($('btn-novedades')) $('btn-novedades').onclick = () => abrirNovedades();

/* Ventana para elegir a qué lista va la canción. */
/* El bloque «crear lista nueva» del diálogo de elegir lista. Va SIEMPRE, tanto
   si ya hay listas como si no: quien tiene listas también quiere poder crear
   otra en el momento, sin cerrar la ventana. */
/* «+ Lista» en un resultado de búsqueda (Albert, 25/12/2026: «no sé cómo
   añadirla a una lista» — el ≡ pequeño no se entendía). Si la canción no
   está en la biblioteca se guarda primero la ficha, y luego se abre el
   menú de elegir lista. Lo usan Cercar, el Inicio y las tarjetas. */
async function anadirCancionALista(c) {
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
}

function _crearListaBloque(idCancion, caja) {
  const div = document.createElement('div');
  div.className = 'elegir-crear';
  div.innerHTML = `
    <p class="elegir-crear-tit">${t('listas.crearOtra')}</p>
    <input type="text" id="el-nueva-lista" maxlength="60"
           placeholder="${esc(t('listas.nuevaPh'))}">
    <label class="interruptor" for="el-capsula">
      <input type="checkbox" id="el-capsula">
      <span class="interruptor-caja" aria-hidden="true"></span>
      <span>${esc(t('capsula.opcion'))}</span>
    </label>
    <div id="el-capsula-fecha" hidden>
      <input type="date" id="el-capsula-cuando">
    </div>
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
    // Cápsula del tiempo: la lista no se abre hasta la fecha elegida.
    const caps = div.querySelector('#el-capsula');
    const cuando = div.querySelector('#el-capsula-cuando');
    if (caps && caps.checked && cuando && cuando.value) {
      await api('/api/capsula', { accion: 'fijar', lista: r.lista.id,
                                  abre: cuando.value + ' 00:00:00' })
        .catch(() => {});
    }
    await api('/api/lista-anadir',
      { lista: r.lista.id, cancion: idCancion }).catch(() => {});
    aviso(t('listas.anadida'));
    $('elegir-lista').hidden = true;
    pintarListas(); pintarTodo();
  };
  div.querySelector('#el-crear-lista').onclick = crear;
  const caps = div.querySelector('#el-capsula');
  if (caps) caps.onchange = () => {
    const cajaF = div.querySelector('#el-capsula-fecha');
    if (cajaF) cajaF.hidden = !caps.checked;
  };
  nombre.onkeydown = (ev) => { if (ev.key === 'Enter') crear(); };
}

async function elegirListaPara(idCancion) {
  const caja = $('el-cuerpo');
  $('elegir-lista').hidden = false;
  caja.innerHTML = `<div class="vacio">${t('buscar.buscando')}</div>`;
  /* Atajo del título del menú: crear una lista con TODAS las canciones de
     la búsqueda (tope 50) con un toque (petición de Albert, 19/12/2026).
     Tras una recarga de página la búsqueda interna está vacía y el botón no
     salía nunca (Albert: «queda detrás, no se ve»): si el campo de buscar
     tiene texto y no hay resultados cargados, SE RE-BUSCA aquí dentro. */
  const campoBusq = $('campo-buscar');
  const textoBusq = (campoBusq && campoBusq.value || '').trim();
  let busqueda = null;             // {nombre, fichas} del atajo «crear lista»
  if (!(resultadosBusqueda && resultadosBusqueda.length) && textoBusq.length >= 2) {
    try {
      const r = await api('/api/buscar', { texto: textoBusq });
      resultadosBusqueda = r.resultados || [];
      paginaBusqueda = 1;
    } catch (e) { resultadosBusqueda = []; }
  }
  if (resultadosBusqueda && resultadosBusqueda.length) {
    const fichaB = resultadosBusqueda.find(c => c.id === idCancion);
    const nombre = (fichaB && fichaB.artista) ? fichaB.artista :
                   ((typeof ultimaBusqueda !== 'undefined' && ultimaBusqueda) || textoBusq);
    if (nombre) {
      busqueda = { nombre: nombre,
                   fichas: resultadosBusqueda.slice(0, 50).map(fichaParaResolver) };
    }
  }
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
        <div class="fila-sub">${l.publica ? t('listas.publica') : (l.compartida ? t('listas.compartidaConmigo') : t('listas.privada'))}</div>
      </div>
      <button class="mini" data-elegir-lista="${l.id}">${t('listas.anadir')}</button>
    </div>`).join('');
  /* El atajo se inserta DESPUÉS de pintar las listas: antes se pintaba antes
     y el repintado de abajo lo borraba — «queda detrás, no se ve» (Albert,
     19/12/2026). Ahora queda el PRIMERO, encima de todas las listas. */
  if (busqueda) {
    const btn = document.createElement('button');
    btn.id = 'el-crear-busqueda';
    btn.className = 'mini primario ancho';
    btn.style.cssText = 'margin:0 0 12px';
    btn.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" ' +
      'fill="currentColor" style="vertical-align:-4px;margin-right:8px" ' +
      'aria-hidden="true"><path d="M12 3v10.55A4 4 0 1 0 14 17V7h4V3h-6z"/></svg> ' +
      esc(t('listas.crearDeBusqueda')
      .replace('{n}', String(busqueda.fichas.length))
      .replace('{q}', busqueda.nombre));
    btn.onclick = async () => {
      try {
        const r = await api('/api/lista-busqueda', {
          nombre: busqueda.nombre, fichas: busqueda.fichas
        });
        if (r && r.ok) {
          aviso(t('listas.creadaDeBusqueda').replace('{n}', String(r.total || 0)));
          $('elegir-lista').hidden = true;
          pintarListas();
        } else {
          aviso((r && r.error) || t('err.red'), true);
        }
      } catch (e) { aviso(t('err.red'), true); }
    };
    caja.insertBefore(btn, caja.firstChild);
  }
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


/* Pedir un nombre sin window.prompt: los navegadores nuevos (Chrome/Edge
   2025+) lo bloquean («prompt() is not supported») y el renombrar listas
   quedaba muerto (Albert, 19/12/2026). Mini-modal propio con el estilo de
   la app. Devuelve (Promise<string|null>). */
function pedirNombre(titulo, valorActual) {
  return new Promise((resolver) => {
    const velo = document.createElement('div');
    velo.className = 'capa';
    velo.id = 'pedir-nombre-capa';
    velo.innerHTML = '<div class="modal-caja" style="max-width:420px">' +
      '<p class="elegir-crear-tit" style="font-size:14px">' + esc(titulo) + '</p>' +
      '<input type="text" id="pn-campo" maxlength="60" value="' + esc(valorActual || '') + '"' +
      ' style="width:100%;padding:12px;font:inherit;color:var(--texto);background:var(--panel2);border:1px solid var(--borde);border-radius:11px">' +
      '<div style="display:flex;gap:10px;justify-content:flex-end;margin-top:14px">' +
      '<button class="mini" id="pn-cancelar">Cancelar</button>' +
      '<button class="mini primario" id="pn-aceptar">' + (t('comun.guardar') || 'Guardar') + '</button>' +
      '</div></div>';
    document.body.appendChild(velo);
    const campo = velo.querySelector('#pn-campo');
    campo.focus();
    campo.select();
    const cerrar = (valor) => { velo.remove(); resolver(valor); };
    velo.querySelector('#pn-cancelar').onclick = () => cerrar(null);
    velo.querySelector('#pn-aceptar').onclick = () => cerrar(campo.value.trim());
    velo.onclick = (ev) => { if (ev.target === velo) cerrar(null); };
    campo.onkeydown = (ev) => {
      if (ev.key === 'Enter') cerrar(campo.value.trim());
      if (ev.key === 'Escape') cerrar(null);
    };
  });
}

/* ================= EVENTOS ================= 

/* Desde "Seguid escuchando" se salta a la biblioteca completa. */
if ($('inicio-todas')) {
  $('inicio-todas').onclick = () => irA('biblioteca');
}
/* El «+» no navega a ningún sitio: abre la hoja con el resto de secciones. */
document.querySelectorAll('.nav-btn').forEach(b => {
  if (!b.dataset.ir) return;
  b.onclick = () => irA(b.dataset.ir);
});

/* ============ HOJA DEL «+»: el resto de secciones ============
 * La barra de abajo tiene CINCO destinos y los demás viven aquí. Es el pataje
 * que usa Spotify: la barra no se llena de etiquetas y cada sección conserva
 * su nombre y una línea de qué hace.
 * Se cierra al elegir una fila (lo hace `irA`), al pulsar el fondo oscuro, al
 * darle al ✕ y con Escape. */
function masAbierta() {
  const capa = $('mas');
  if (!capa) return;
  capa.hidden = false;
  $('nav-mas').setAttribute('aria-expanded', 'true');
  /* El «+» se convierte en «✕» mientras está abierta: es lo que indica que
     volver a pulsarlo la cierra. */
  $('nav-mas-ico').textContent = '✕';
  /* El foco va a la primera fila visible: quien abre con teclado puede seguir
     con ella sin tener que buscarla. */
  const primera = capa.querySelector('.mas-fila:not([hidden])');
  if (primera) primera.focus();
}

function masCerrada() {
  const capa = $('mas');
  const boton = $('nav-mas');
  const ico = $('nav-mas-ico');
  if (capa) capa.hidden = true;
  if (boton) boton.setAttribute('aria-expanded', 'false');
  if (ico) ico.textContent = '+';
}

$('nav-mas').onclick = () => {
  if ($('mas').hidden) { masAbierta(); } else { masCerrada(); }
};
$('mas-cerrar').onclick = masCerrada;
/* Pulsar el fondo oscuro cierra, igual que en el resto de ventanas de
   SoundDS (la hoja en sí se queda: solo el fondo cierra). */
$('mas').addEventListener('click', (ev) => {
  if (ev.target === $('mas')) masCerrada();
});
/* Escape cierra y devuelve el foco al «+», para no perder el sitio. */
document.addEventListener('keydown', (ev) => {
  if (ev.key !== 'Escape' || $('mas').hidden) return;
  masCerrada();
  $('nav-mas').focus();
});
/* Cada fila navega con el mismo `data-ir` que los botones de la barra: no hay
   dos formas distintas de ir a un sitio. */
document.querySelectorAll('.mas-fila').forEach(b => {
  /* «Sorpréndeme» tiene su propio manejador (no navega a una vista, pide
     canciones al servidor): sin esta línea, el manejador genérico lo pisaba
     y el botón no hacía NADA (Albert, 08/12/2026: «no hace nada»). */
  if (b.id === 'mas-sorprendeme') return;
  b.onclick = () => irA(b.dataset.ir);
});

/* ============ CAMBIO DE IDIOMA: repintar lo que hay en pantalla ============
 * `aplicarTextos()` traduce el HTML estático. Todo lo demás se ha pintado con
 * JavaScript y se queda en el idioma viejo: los hitos, el resumen, «Tu
 * música», los resultados de búsqueda y cada botón creado al vuelo («Guardar
 * en biblioteca», «Ver artista»…). Sin esto, cambiar de idioma parecía no
 * hacer nada hasta salir de la vista y volver a entrar.
 *
 * Se repinta SOLO la vista abierta, y sin tocar el estado: la lista que
 * tengas abierta sigue abierta, y la biblioteca no se recarga (los datos ya
 * están en memoria). */
let ultimaBusqueda = '';

/* Lista completa de cuentas sin datos guardados: la tarjeta del panel enseña
   cuatro y el resto como «+N»; al pulsarla se despliega entera. */
let resSinDatosTodos = [];
let resSinDatosAbierto = false;

function repintarPorIdioma() {
  const activa = document.querySelector('.vista.activa');
  const v = activa ? activa.dataset.vista : 'inicio';
  if (v === 'hitos') pintarHitos();
  else if (v === 'resumen-musical') pintarResumenMusical();
  else if (v === 'tumusica') pintarTuMusica();
  else if (v === 'experience') experienceEstado();
  else if (v === 'favoritos') pintarFavoritos();
  else if (v === 'biblioteca') bibliotecaV3();
  else if (v === 'inicio') pintarInicio();
  /* La lista abierta se repinta ABIERTA: si no, el cambio de idioma te
     devolvería al listado de listas. */
  else if (v === 'listas') {
    if (listaAbierta) abrirLista(listaAbierta); else pintarListas();
  } else if (v === 'buscar' && ultimaBusqueda) {
    buscar(ultimaBusqueda);
  } else if (v === 'radios') {
    radAmbitoPintar(); radPintar();
  }
  /* El reproductor también tiene texto hecho por JavaScript. */
  const sonando = cancionSonando();
  if (sonando) pintarPlayer(sonando);
  pintarSiguiente();
}

document.addEventListener('soundds:idioma', repintarPorIdioma);

$('form-entrar').onsubmit = async (ev) => {
  ev.preventDefault();
  const err = $('error-entrar'); err.hidden = true;
  try {
    /* sinAcceso: un 401 aquí es «usuario o clave incorrectos», no una sesión
     * caducada. Así se lee el cuerpo y se enseña el motivo de verdad. */
    const r = await api('/api/entrar',
      { usuario: $('campo-usuario').value, clave: $('campo-clave').value },
      { sinAcceso: true });
    if (!r.ok) {
      err.textContent = ((r.clave && t(r.clave)) || r.error || t('err.usuarioClave')).replace('{n}', String(r.espera || 1));
      err.hidden = false;
      return;
    }
    /* RECARGA COMPLETA después de entrar. Sin esto, la página se queda con
       lo que tenía en memoria de la cuenta ANTERIOR (biblioteca, favoritos,
       memoria musical) y con el historial de la sesión vieja: si alguien
       entra con otra cuenta en la misma pestaña, puede ver durante un rato
       datos que no son los suyos (Albert, 02/12/2026: «usuario nuevo y le
       sale mi memoria musical»). Al recargar, toda la interfaz se vuelve a
       pintar con la sesión nueva y no queda nada de la otra. */
    location.reload();
  } catch (e) {
    err.textContent = t('err.red'); err.hidden = false;
  }
};

$('ver-clave').onclick = () => {
  const i = $('campo-clave');
  const mostrar = i.type === 'password';
  i.type = mostrar ? 'text' : 'password';
  $('ver-clave').setAttribute('aria-pressed', String(mostrar));
  $('ver-clave').setAttribute('aria-label', t(mostrar ? 'acceso.ocultarClave' : 'acceso.verClave'));
  i.focus();
};

$('ir-registro').onclick = () => {
  $('acceso').hidden = true; $('registro').hidden = false;
  registroPreparar();          // por si hace falta código de invitación
};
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
    /* El token de sesión puede venir en el fragmento (OAuth externo): el
       callback lo pasa por #auth_ok=…&token=… porque los navegadores tiran
       la cookie Set-Cookie del redirect cross-site. Se guarda en
       localStorage y se convierte en cookie de la app (Albert, 19/12/2026). */
    const tokenMatch = hash.match(/[&?]token=([^&]*)/);
    if (tokenMatch) {
      const token = decodeURIComponent(tokenMatch[1]);
      try { localStorage.setItem('soundds.token', token); } catch (x) {}
      document.cookie = 'soundds_sesion=' + token +
        '; Path=/; SameSite=Lax; Secure; Max-Age=2592000';
      api_token_activar(token);
    }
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
/* Beta privada: si el registro es por invitación, aparece el campo del
   código y se avisa. Si no, se oculta y nadie se líia. */
async function registroPreparar() {
  const caja = $('reg-invitacion-caja');
  if (!caja) return;
  let r;
  try { r = await api('/api/invitacion-comprobar', { codigo: '' }); }
  catch (e) { r = null; }
  if (r && r.necesario) {
    caja.hidden = false;
    const pie = $('reg-invitacion-pie');
    if (pie) pie.hidden = false;
    const campo = $('reg-invitacion');
    if (campo) campo.required = true;
  } else {
    caja.hidden = true;
    const pie = $('reg-invitacion-pie');
    if (pie) pie.hidden = true;
    const campo = $('reg-invitacion');
    if (campo) campo.required = false;
  }
}

$('form-registro').onsubmit = async (ev) => {
  ev.preventDefault();
  const err = $('error-registro'); err.hidden = true;
  try {
    const r = await api('/api/registrar', {
      usuario: $('reg-usuario').value, correo: $('reg-correo').value,
      clave: $('reg-clave').value,
      idioma: $('reg-idioma') ? $('reg-idioma').value : 'es',
      invitacion: $('reg-invitacion') ? $('reg-invitacion').value : ''
    }, { sinAcceso: true });
    if (!r.ok) {
      const clave = (typeof r.error === 'string' && t(r.error) !== r.error)
        ? r.error : 'err.red';
      err.textContent = t(clave); err.hidden = false; return;
    }
    /* Ahora registrar es PEDIR ENTRAR: nadie entra sin que un administrador
       lo autorice (Albert, 02/12/2026). En cuanto acepte, le llegará el
       correo de bienvenida con el icono y lo que hace la app.

       OJO: la pantalla de «solicitud enviada» vive DENTRO del panel de
       registro, así que NO se puede ocultar el panel entero (se quedaba la
       pantalla en negro, que fue lo que vio Albert el 02/12/2026). Se
       esconde solo el formulario. */
    $('form-registro').hidden = true;
    /* Y el título «Crear cuenta» y el «Volver» de debajo del formulario
       también: con la solicitud ya enviada, los dos despistan. */
    const titulo = document.querySelector('#registro .acceso-tit');
    if (titulo) titulo.hidden = true;
    if ($('reg-volver')) $('reg-volver').hidden = true;
    aviso(t('solicitud.recibida'));
    $('solicitud-enviada').hidden = false;
  } catch (e) { err.textContent = t('err.red'); err.hidden = false; }
};

/* Volver del «solicitud enviada» al acceso, con el formulario limpio por si
   alguien más pide entrar desde el mismo aparato. */
$('sol-volver').onclick = () => {
  $('solicitud-enviada').hidden = true;
  const titulo = document.querySelector('#registro .acceso-tit');
  if (titulo) titulo.hidden = false;
  if ($('reg-volver')) $('reg-volver').hidden = false;
  $('acceso').hidden = false;
  $('form-registro').reset();
  setTimeout(() => { $('form-registro').hidden = false; }, 400);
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
  _interrupcionSistema = false;  /* pausa a mano: no reanudar al colgar */
  _pausaNuestraEn = Date.now();
  _quiereSonar = false;   /* pausa a mano: el vigilante de cobertura no debe resucitarla */
  salirEsperaRed();       /* y tampoco la espera sin cobertura */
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
  const dbs = duracionFiable();
  if (dbs) player.seekTo(dbs * ((ev.clientX - r.left) / r.width));
};
audio.addEventListener('timeupdate', () => {
  if (!audio.duration || audio.duration === Infinity) return;
  /* La posición del sistema NO se publica en timeupdate: iOS extrapola
     solo y republicarla 4 veces/s hacía parpadear la barra a 0. */
  const dfp = duracionFiable();
  const pct = Math.min(100, posicionVisible() / (dfp || audio.duration) * 100).toFixed(2) + '%';
  $('p-progreso').style.width = pct;
  if (!$('escucha').hidden) {
    $('esc-progreso').style.width = pct;
    resaltarLetra();
  }
  pintarTiempos();
  automixPreparar();          /* por si hay que ir cargando la siguiente */
  /* RESPALDO DEL SALTO. En el iPhone con la pantalla bloqueada el evento
     «ended» no siempre llega: la canción se paraba y la lista se quedaba en
     esa para siempre (Albert, 01/12/2026). Si la canción está a menos de
     medio segundo del final y sigue sonando, se pasa a la siguiente por aquí.
     La guarda de `siguienteAutomatico` evita el doble salto. */
  /* El desvanecido largo y el salto anticipado los lleva la VIGÍA DEL FINAL
     (cada 250 ms). Es la única forma fiable con el móvil bloqueado: el
     «timeupdate» llega a saltos y la canción se cortaba en seco. Aquí solo
     queda el respaldo, por si la vigía no llegó a tiempo. */
  const durF = duracionFinReal();
  if (!audio.paused && durF && audio.currentTime >= durF - 0.4) {
    siguienteAutomatico();
  }
  /* La huella para «¿Qué suena?»: UNA vez por canción, cuando lleva un rato
     sonando (así no se gasta en las que se saltan de inmediato). */
});
/* La duración se conoce cuando los metadatos están listos, antes de darle al
   play: así se ve "0:00 / 3:20" desde el primer momento. */
audio.addEventListener('loadedmetadata', pintarTiempos);
audio.addEventListener('durationchange', pintarTiempos);
/* Al cambiar el tamaño de la ventana, el disco se vuelve a medir.
   No se puede hacer solo con CSS: el porcentaje contra un panel
   de altura flexible no resuelve bien, y el disco se salía. */
window.addEventListener('resize', () => {
  if (!$('escucha').hidden
      && document.querySelector('.esc-panel[data-modo="disco"].activo')) {
    xDiscoMedir();
  }
});

audio.addEventListener('timeupdate', () => {
  if (!document.getElementById('escucha').hidden
      && document.querySelector('.esc-panel[data-modo="disco"].activo')) {
    xDiscoPintar();
  }
});

/* La duración que declara un stream no es de fiar: al principio larga una
   ESTIMACIÓN y cuando llegan más datos la corrige. La barra de progreso
   avanzaba con la estimación y, al corregirse, RETROCABA y daba saltos
   (Albert, 05/12/2026). Se fija la primera vez que es fiable y ya no se
   mueve; si cambia de verdad, se acepta (sería otra canción). */
let _durFija = 0;
let _durDe = '';               /* a qué audio pertenece la duración fijada */
function duracionFiable() {
  const d = audio.duration;
  const buena = d && isFinite(d) && d > 1;
  const clave = audio.src || '';
  /* La ficha sabe la duración real (catálogo/servidor: «Viva la Vida»
     243 s). El MP4 fragmentado de YouTube servido por rangos hace que
     Safari ESTIME la duración y la estimación CRECE sola mientras suena
     (7:11 → 8:04 en un minuto, 29/12/2026). Si la estimación se aparta
     mucho de la ficha, manda la ficha: duración real y estable. */
  const ficha = (typeof sonandoAhora !== 'undefined' && sonandoAhora)
    ? Number(sonandoAhora.duracion) || 0 : 0;
  if (ficha > 20 && (!buena || d > ficha * 1.12 || d < ficha * 0.85)) {
    if (clave !== _durDe) { _durDe = clave; }
    _durFija = ficha;
    return _durFija;
  }
  if (clave !== _durDe) { _durDe = clave; _durFija = buena ? d : 0; return _durFija; }
  if (!buena) return _durFija;
  if (!_durFija) { _durFija = d; return _durFija; }
  /* Correcciones pequeñas se ignoran (anti-saltos HLS). Una corrección
     grande A LA BAJA es la duración real llegando tarde: se acepta.
     A la ALZA no: es la estimación del fragmentado creciendo sola, y
     aceptarla hacía que el total creciera cada minuto (29/12/2026). */
  if (d < _durFija - Math.max(3, _durFija * 0.03)) {
    _durFija = d;
    if (typeof publicarPosicionSistema === 'function') publicarPosicionSistema();
  }
  return _durFija;
}

/* Duración para decidir el FINAL (fundido y salto a la siguiente):
   la del ELEMENTO de audio, no la de la ficha. Si la ficha del catálogo
   es más corta que el audio real (otra versión, duración mal catalogada),
   decidir con la ficha cortaba la canción antes de que acabara
   (Albert 01/01/2027: «torna a tallar les cançons, abans que acabin»).
   Solo si la duración del elemento es absurda contra la ficha
   (estimación inflada del fragmentado, >1,5×) manda la ficha. */
function duracionFinReal() {
  const d = audio.duration;
  const ficha = (typeof sonandoAhora !== 'undefined' && sonandoAhora)
    ? Number(sonandoAhora.duracion) || 0 : 0;
  if (d && isFinite(d) && d > 1 && !(ficha > 20 && d > ficha * 1.5)) return d;
  return duracionFiable();
}

let _posBase = 0, _posBaseT = 0, _posSrc = '';
function posicionVisible() {
  const t = audio.currentTime || 0;
  const src = audio.src || '';
  const ahora = Date.now();
  if (src !== _posSrc || audio.paused || audio.ended || Math.abs(t - _posBase) > 0.35) {
    _posSrc = src; _posBase = t; _posBaseT = ahora; return t;
  }
  /* iOS a veces congela currentTime/timeupdate aunque suena: extrapola
     con reloj de pared y resincroniza en cuanto currentTime se mueve. */
  if (!audio.error && audio.readyState >= 2 && ahora - _posBaseT > 1200) {
    const extra = _posBase + (ahora - _posBaseT) / 1000 * (audio.playbackRate || 1);
    const dur = duracionFiable();
    return dur ? Math.min(extra, dur) : extra;
  }
  return t;
}
/* Vigia de silenci (29/12/2026): una còpia del aparato (memoria/descarga/
   precarga en blob) puede «sonar» en Safari sin sonido, con el tiempo
   corriendo y sin dar error hasta mucho después («Viva la Vida» muda
   0:35/7:11). Si a los pocos segundos no hay datos (readyState < 2) o la
   duración declarada es absurda contra la ficha, se trata como fallo de
   audio: fuera la copia y a resolver de red. Nunca tiempo en silencio. */
let _vigiaSrc = '', _vigiaDesde = 0, _vigiaDisparado = '';
let _mudoMuestras = 0, _mudoBuf = null;
function vigiaSilencio() {
  const src = audio.src || '';
  if (src !== _vigiaSrc) {
    _vigiaSrc = src; _vigiaDesde = Date.now(); _mudoMuestras = 0; return;
  }
  if (!src || src === _vigiaDisparado) return;
  const copiaLocal = _origenSonando === 'memoria'
    || _origenSonando === 'descarga' || _origenSonando === 'precarga';
  if (Date.now() - _vigiaDesde < 3500) return;
  const ficha = (sonandoAhora && Number(sonandoAhora.duracion)) || 0;
  const d = audio.duration;
  const absurda = ficha > 20 && d && isFinite(d) && d > ficha * 1.5;
  if (copiaLocal && (audio.readyState < 2 || absurda)) {
    _vigiaDisparado = src;
    const e = new Error('copia muda en el aparato');
    e.name = 'NotSupportedError';
    falloDeAudio(e);
    return;
  }
  /* 31/12/2026 («Cadillac solitario», ya escuchada antes: corría muda
     0:22/3:35 con duración CORRECTA y readyState bueno): lo de arriba no
     la caza. Si el analizador ya está montado y mide silencio DIGITAL
     (rms ~0) durante 4 s seguidos con la posición avanzando, volumen
     puesto y sin fundidos/sueño/juego de por medio, está muda de
     verdad: fuera y a resolver de red en el mismo punto. Una intro
     floja no es silencio digital y no dispara. Sin analizador no se
     inventa nada: manda la detección de fragmentado al leer/guardar.
     02/01/2027 (CarPlay: primera suena, segunda muda corriendo hasta
     reiniciarla a mano): la medida vale para TODO origen, no solo
     copias locales; una de red muda se re-resuelve igual. */
  try {
    const queda = (ficha || d || 0) - (audio.currentTime || 0);
    if (!analizador || !audioCtx || audioCtx.state !== 'running'
        || audio.muted || !(audio.volume > 0.05)
        || !(audio.currentTime > 4) || !(queda > 10)
        || _enFundido || _fundidoFactor <= 0.5 || _interrupcionSistema
        || !(suenoFactorActual() > 0.5) || !(_juegoFundido > 0.5)) {
      _mudoMuestras = 0; return;
    }
    if (!_mudoBuf || _mudoBuf.length !== analizador.fftSize) {
      _mudoBuf = new Uint8Array(analizador.fftSize);
    }
    analizador.getByteTimeDomainData(_mudoBuf);
    let suma = 0;
    for (let i = 0; i < _mudoBuf.length; i++) {
      const v = (_mudoBuf[i] - 128) / 128;
      suma += v * v;
    }
    const rms = Math.sqrt(suma / _mudoBuf.length);
    _mudoMuestras = rms < 0.0015 ? _mudoMuestras + 1 : 0;
    if (_mudoMuestras >= 8) {
      _vigiaDisparado = src;
      _mudoMuestras = 0;
      const e = new Error('canción muda corriendo (silencio medido)');
      e.name = 'NotSupportedError';
      falloDeAudio(e);
    }
  } catch (e) { _mudoMuestras = 0; }
}
setInterval(() => {
  if (!audio || audio.paused || audio.ended) return;
  /* Graf suspès = element corrent sense so (iPhone, el so surt pel graf).
     Despertar-lo mentre sona, mai damunt una trucada. */
  try { audioCtxDespertar(); } catch (e) {}
  vigiaSilencio();
  const dur = duracionFinReal(); if (!dur) return;
  const pos = posicionVisible();
  const pct = Math.min(100, pos / dur * 100).toFixed(2) + '%';
  if ($('p-progreso')) $('p-progreso').style.width = pct;
  if (!$('escucha').hidden && $('esc-progreso')) $('esc-progreso').style.width = pct;
  pintarTiempos();
  if ((audio.currentTime || 0) >= dur - 0.4) siguienteAutomatico();
}, 500);

let _tiempoMostrado = { id: null, pos: 0 };
function pintarTiempos() {
  const df0 = duracionFiable();
  let pos = df0 ? Math.min(posicionVisible(), df0) : posicionVisible();
  /* 5.0.17: mentre sona, el temps no torna a 0:00 (iOS congela/reinicia
     currentTime en canviar de font). Només baixa si l'usuari busca. */
  const idAhora = (sonandoAhora && sonandoAhora.id) || null;
  if (idAhora && idAhora === _tiempoMostrado.id && !audio.paused
      && pos < _tiempoMostrado.pos - 2 ) {
    pos = _tiempoMostrado.pos;
  } else {
    _tiempoMostrado = { id: idAhora, pos };
  }
  const trans = fmtTiempo(pos);
  const df = duracionFiable();
  const dur = df ? fmtTiempo(df) : '0:00';
  const texto = trans + ' / ' + dur;
  if ($('p-tiempo')) $('p-tiempo').textContent = texto;
  if ($('esc-tiempo')) $('esc-tiempo').textContent = texto;
}

/* Buscar tecleando: se espera un instante a que la persona deje de escribir
   (y se cancela la búsqueda anterior si llega otra). Antes cada letra lanzaba
   una búsqueda completa: para escribir una canción había veinte peticiones a
   las cinco fuentes. */
let _buscaT = null;
let _buscaN = 0;                 /* número de la última búsqueda pedida */
$('campo-buscar').oninput = (ev) => {
  const q = ev.target.value;
  clearTimeout(_buscaT);
  _buscaT = setTimeout(() => { _buscaN += 1; buscar(q, _buscaN); }, 320);
};

$('sel-idioma').onchange = async (ev) => {
  cambiarIdioma(ev.target.value);
  if (usuario) {
    usuario.pref = Object.assign({}, usuario.pref, { idioma: ev.target.value });
    await api('/api/preferencias', { pref: { idioma: ev.target.value } }).catch(() => {});
  }
  pintarTodo();
};

document.querySelectorAll('.vistas-toggle .toggle, .bib-descargas-btn').forEach(b => {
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
if ($('perfil-memoria')) {
  $('perfil-memoria').value = offline.memoriaActivada() ? '1' : '0';
  $('perfil-memoria').onchange = async (ev) => {
    const si = ev.target.value === '1';
    offline.ponerMemoriaActivada(si);
    if (!si) {
      clearTimeout(_memoriaT);
      if (_memoriaAbort) { try { _memoriaAbort.abort(); } catch (e) {} }
      await offline.borrarMemoriaAutomatica().catch(() => {});
    }
    aviso(si ? t('memoria.activada') : t('memoria.desactivada'));
  };
}

if ($('perfil-radio')) {
  $('perfil-radio').onchange = async (ev) => {
    const si = ev.target.value === '1';
    await api('/api/preferencias', { pref: { radio_continua: si } }).catch(() => {});
    radioContinua = si;
    aviso(si ? t('radio.activada') : t('radio.apagada'));
  };
}

/* Que todas las canciones suenan igual de fuerte (volumen equilibrado). */
if ($('perfil-equilibrio')) {
  $('perfil-equilibrio').onchange = async (ev) => {
    const si = ev.target.value === '1';
    await api('/api/preferencias',
              { pref: { equilibrio_volumen: si } }).catch(() => {});
    _eqActivado = si;
    if (si) eqEmpezar(sonandoAhora || {});   /* se mide la que suena ya */
    else eqSubirA(1, 400);
    aviso(si ? t('eq.activado') : t('eq.apagado'));
  };
}

if ($('perfil-crossfade')) {
  $('perfil-crossfade').onchange = async (ev) => {
    const n = Number(ev.target.value) || 0;
    await api('/api/preferencias', { pref: { crossfade_segundos: n } }).catch(() => {});
    if (typeof crossfadeAplicar === 'function') crossfadeAplicar(n);
    aviso(t('crossfade.puesto', { n }));
  };
}


/* ================= IDEAS DE AERI (24/12/2026) =================
 * Versión de álbum, esconder explícitas, silencio final, mini y bajar
 * la voz. La normalización («que todas suenen igual de fuerte»), el A-B
 * y los temas ya existían; aquí se cierran los huecos. */
let preferirAlbum = true;
let esconderExplicitas = false;
let saltarSilencioFinal = false;   /* opt-in: apagado (24/12/2026) */
let miniPlayer = false;

function esExplicita(c) {
  if (!c) return false;
  if (c.explicita) return true;
  return /\bexplicit\b/i.test(String(c.titulo || ''));
}
function filtrarExplicitas(lista) {
  const l = lista || [];
  return esconderExplicitas ? l.filter(c => !esExplicita(c)) : l;
}
function miniAplicar(si) {
  miniPlayer = !!si;
  document.body.classList.toggle('mini-player', miniPlayer);
  const b = $('p-mini');
  if (b) {
    b.textContent = miniPlayer ? '▴' : '▾';
    b.setAttribute('aria-pressed', miniPlayer ? 'true' : 'false');
    b.title = t(miniPlayer ? 'mini.quitar' : 'mini.poner');
  }
  if ($('perfil-mini')) $('perfil-mini').value = miniPlayer ? '1' : '0';
}
function aeriAplicarPrefs(pref) {
  preferirAlbum = !(pref && pref.preferir_album === false);
  esconderExplicitas = !!(pref && pref.esconder_explicitas);
  /* Solo si la persona lo activó a mano: por defecto APAGADO. Antes venía
     encendido y el analizador cortaba canciones 13 s antes del final
     (Estela, 24/12/2026). Quien lo tuviera guardado como true de antes
     sin tocarlo también queda apagado hasta activarlo otra vez. */
  saltarSilencioFinal = !!(pref && pref.saltar_silencio_final === true
    && pref.silencio_final_manual === true);
  if ($('perfil-album')) $('perfil-album').value = preferirAlbum ? '1' : '0';
  if ($('perfil-explicitas')) {
    $('perfil-explicitas').value = esconderExplicitas ? '1' : '0';
  }
  if ($('perfil-silencio-final')) {
    $('perfil-silencio-final').value = saltarSilencioFinal ? '1' : '0';
  }
  miniAplicar(!!(pref && pref.mini_player));
}
async function aeriGuardarPref(clave, valor) {
  const pref = (clave && typeof clave === 'object') ? clave : {};
  if (typeof clave === 'string') pref[clave] = valor;
  if (usuario) usuario.pref = Object.assign({}, usuario.pref, pref);
  await api('/api/preferencias', { pref }).catch(() => {});
  aviso(t('aeri.guardado'));
}
if ($('perfil-album')) $('perfil-album').onchange = (ev) => {
  preferirAlbum = ev.target.value === '1';
  precargas.clear(); precarga = null;   // la dirección guardada era del vídeo
  aeriGuardarPref('preferir_album', preferirAlbum);
};
if ($('perfil-explicitas')) $('perfil-explicitas').onchange = (ev) => {
  esconderExplicitas = ev.target.value === '1';
  resultadosBusqueda = filtrarExplicitas(resultadosBusqueda);
  if ($('resultados')) pintarPaginaBusqueda();
  aeriGuardarPref('esconder_explicitas', esconderExplicitas);
};
if ($('perfil-silencio-final')) {
  $('perfil-silencio-final').onchange = (ev) => {
    saltarSilencioFinal = ev.target.value === '1';
    aeriGuardarPref({ saltar_silencio_final: saltarSilencioFinal,
                      silencio_final_manual: true });
  };
}
if ($('perfil-mini')) $('perfil-mini').onchange = (ev) => {
  miniAplicar(ev.target.value === '1');
  aeriGuardarPref('mini_player', miniPlayer);
};
if ($('p-mini')) $('p-mini').onclick = () => {
  miniAplicar(!miniPlayer);
  aeriGuardarPref('mini_player', miniPlayer);
};

/* Bajar la voz: cancelación del canal central (la voz suele ir en el
 * centro; la música, a los lados). salida = (1-k)·original + k·(L-R).
 * Solo se monta el grafo cuando la persona mueve el mando, y se avisa:
 * con el grafo puesto, bloquear puede cortar (como el ecualizador). */
function gananciasVoz(k) {
  const kk = Math.max(0, Math.min(1, Number(k) || 0));
  return { seco: 1 - kk, lado: kk };
}
let _vozNodos = null, _vozNivel = 0;
function vozAsegurar() {
  if (_vozNodos) return true;
  asegurarAnalizador(true);
  if (!audioCtx || !analizador) return false;
  try {
    const entrada = audioCtx.createGain();
    const seco = audioCtx.createGain();
    const divisor = audioCtx.createChannelSplitter(2);
    const gL = audioCtx.createGain(), gR = audioCtx.createGain();
    const invR = audioCtx.createGain(); invR.gain.value = -1;
    const lado = audioCtx.createGain();
    const salida = audioCtx.createGain();
    entrada.connect(seco); seco.connect(salida);
    entrada.connect(divisor);
    divisor.connect(gL, 0); divisor.connect(gR, 1);
    gL.connect(lado); gR.connect(invR); invR.connect(lado);
    lado.connect(salida);
    if (salidaSilenciosa) {
      /* El sonido iba directo a los altavoces y el grafo solo copiaba:
       * para bajar la voz hay que pasar por el grafo de verdad. */
      const fuente = audioCtx.createMediaElementSource(audio);
      fuente.connect(entrada);
    } else {
      try { analizador.disconnect(audioCtx.destination); } catch (e) {}
      analizador.connect(entrada);
    }
    salida.connect(audioCtx.destination);
    _vozNodos = { entrada, seco, lado, salida };
    return true;
  } catch (e) { _vozNodos = null; return false; }
}
function vozAplicar(nivel) {
  _vozNivel = Math.max(0, Math.min(1, Number(nivel) || 0));
  if (_vozNivel > 0 && !vozAsegurar()) return false;
  if (!_vozNodos) return true;
  const g = gananciasVoz(_vozNivel);
  _vozNodos.seco.gain.value = g.seco;
  _vozNodos.lado.gain.value = g.lado;
  if (audioCtx && audioCtx.state === 'suspended') {
    audioCtx.resume().catch(() => {});
  }
  return true;
}
if ($('esc-voz')) {
  let _vozAvisado = false;
  $('esc-voz').oninput = (ev) => {
    const n = Number(ev.target.value) / 100;
    if (vozAplicar(n) && n > 0 && !_vozAvisado) {
      _vozAvisado = true;
      aviso(t('voz.puesta'));
    }
    if (n === 0) { _vozAvisado = false; aviso(t('voz.quitada')); }
  };
}
window.__sounddsAeri = () => ({ preferirAlbum, esconderExplicitas,
  saltarSilencioFinal, miniPlayer, voz: _vozNivel, vozMontada: !!_vozNodos });

/* MODO MIX: siguiente canción por tempo, entrando a la misma velocidad. */
if ($('perfil-mix')) {
  $('perfil-mix').onchange = async (ev) => {
    const si = ev.target.value === '1';
    await api('/api/preferencias', { pref: { modo_mix: si } }).catch(() => {});
    modoMix = si;
    aviso(si ? t('mix.activado') : t('mix.apagado'));
  };
}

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

$('perfil-clave').onclick

/* Cuenta Pro: 15 € al año. Se pide y un administrador la aprueba cuando tiene
   el pago (patrón LibraryDS). Nunca te la concedes tú. */
async function proEstado() {
  const boton = $('perfil-pro'), estado = $('perfil-pro-estado');
  const pagar = $('perfil-pagar');
  if (!boton) return;
  let r = null;
  try { r = await api('/api/pro/estado'); } catch (e) { r = null; }
  if (!r || !r.ok) { boton.hidden = true; if (pagar) pagar.hidden = true; return; }
  /* Botó «Pagar»: només si el servidor porta un Payment Link https vàlid
     (PAYMENT_LINK_PRO omplert pel coordinador). La referència identifica
     el compte perquè el webhook pugui activar el Pro sense intervenció. */
  if (pagar) {
    const link = String(r.payment_link || '');
    if (!r.pro && link.startsWith('https://')) {
      pagar.href = link + (link.includes('?') ? '&' : '?') +
        'client_reference_id=' + encodeURIComponent(r.referencia || '') +
        (r.email ? '&prefilled_email=' + encodeURIComponent(r.email) : '');
      pagar.hidden = false;
    } else {
      pagar.hidden = true;
    }
  }
  if (r.pro) {
    boton.hidden = true;
    if (estado) {
      estado.hidden = false;
      /* «prueba» solo existe en las cuentas que están en período de prueba:
         una cuenta Pro o un administrador NO la tienen, y leerla sin mirar
         rompía el arranque de la app para ellos (Albert, 02/12/2026:
         «SoundDS no va bien: null is not an object (evaluating
         'r.prueba.dias')»). */
      const dias = r.prueba && r.prueba.dias ? r.prueba.dias : 0;
      estado.textContent = t('pro.activa') +
        (dias ? ' · ' + dias + ' ' + t('mem.dias') : '');
    }
    return;
  }
  if (r.solicitud_pendiente) {
    boton.textContent = t('pro.pendiente');
    boton.disabled = true;
  }
}

$('perfil-pro').onclick = async () => {
  const r = await api('/api/pro/solicitar', {}).catch(() => null);
  aviso(r && r.ok ? t('pro.enviada')
                  : t((r && r.error) || 'est.error'));
  proEstado();
};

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

/* ============ TEMAS (las pieles de la app) ============
 * Cinco temas: noche, vinilo, neón, papel (CLARO) y contraste.
 * Se eligen en Configuración, se ven AL MOMENTO (vista previa sin guardar)
 * y se recuerdan por cuenta. Los colores están en css/temas.css: cada tema
 * solo redefine variables, así que un color nuevo en un tema se pone en un
 * sitio y en ningún otro más. */
/* Los nombres y las pistas NO van aquí: van en js/i18n.js con las claves
   «temas.n.<clave>» y «temas.p.<clave>», porque en castellano el tema de la
   navidad se llama Navidad y en català Nadal (Albert, 10/12/2026: «has
   escrito Nadie/Nadal, debería ser Navidad/Nadal»). Aquí solo queda el orden
   y la clave. */
/* «original» NO es un tema: es QUITAR todos. Es el aspecto que tenía la app
   antes de que existieran las skins, tal cual (Albert, 11/12/2026: «falta algo
   importante: la vista por defecto, la de la app de siempre»). Va el primero
   de la lista a propósito. */
const TEMAS = [
  { clave: 'original' },
  { clave: 'noche' },
  { clave: 'vinilo' },
  { clave: 'neon' },
  { clave: 'papel' },
  { clave: 'contraste' },
  { clave: 'nadal' },
  { clave: 'llati' },
  { clave: 'classic' },
  { clave: 'rock' },
  { clave: 'cinema' },
  { clave: 'modernista' },
  { clave: 'camaleon' },
  { clave: 'aeri' },
];

/* El nombre de un tema en el idioma que toca. */
function temaNombre(clave) {
  return t('temas.n.' + clave, clave);
}

function temaPista(clave) {
  return t('temas.p.' + clave, '');
}

let temaPrevia = null;      // el que se está probando, sin haber guardado

function temaAplicar(clave) {
  /* La marca del cielo se decide AQUÍ, el único sitio que sabe qué tema es:
     «original» NO quiere cielo; «noche» sí quiere estrellas. Sin esta marca,
     «original» (que va sin dataset.tema) se confundía con «noche» y salía
     llena de estrellas (Albert, 11/12/2026). */
  if (clave === 'original') {
    delete document.documentElement.dataset.tema;
    document.documentElement.dataset.cielo = 'no';
  } else {
    delete document.documentElement.dataset.cielo;
    if (clave && clave !== 'noche') {
      document.documentElement.dataset.tema = clave;
    } else {
      delete document.documentElement.dataset.tema;
    }
  }
  /* El cielo (estrellas, luna o nieve) se enciende y apaga con el tema. */
  cieloAlCambiarTema();
}

function temaActual() {
  const elegido = usuario && usuario.pref && usuario.pref.tema;
  /* OJO: «original»/«oscuro» son los valores POR DEFECTO (cuentas sin tema
     elegido los traen guardados), no una elección: si mandaran siempre, la
     Navidad automática nunca se pondría (cazado en producción 13/12/2026:
     Albert tenía «original» sin haberlo elegido nunca). */
  const esDefecto = !elegido || elegido === 'original' || elegido === 'oscuro';
  if (!esDefecto) return elegido;
  /* Diciembre (y 1-6 de enero) sin elección de verdad: la Navidad se pone
     sola. Quien eligió otro tema lo conserva todo el año. */
  const hoy = new Date();
  if (hoy.getMonth() === 11 || (hoy.getMonth() === 0 && hoy.getDate() <= 6)) {
    return 'nadal';
  }
  return elegido || 'original';
}

function temasPintar() {
  const caja = $('perfil-temas');
  if (!caja) return;
  const actual = temaPrevia || temaActual();
  caja.innerHTML = TEMAS.map(tm => `
    <button class="tema-boton${actual === tm.clave ? ' puesto' : ''}"
            data-tema="${tm.clave}">
      <span class="tema-muestra tema-muestra-${tm.clave}" aria-hidden="true"></span>
      <b>${esc(temaNombre(tm.clave))}</b>
      <em>${esc(temaPista(tm.clave))}</em>
    </button>`).join('');
  caja.querySelectorAll('[data-tema]').forEach(b => {
    b.onclick = async () => {
      const clave = b.dataset.tema;
      /* Se ve al momento: si no gusta, con salir sin guardar se queda el de
         siempre. */
      temaPrevia = clave;
      temaAplicar(clave);
      temasPintar();
      temasBotonesPintar();
      aviso(t('temas.previa').replace('{nombre}', temaNombre(clave)));
    };
  });
}

/* Los botones de «guardar» solo aparecen cuando se está probando uno. */
function temasBotonesPintar() {
  const caja = $('temas-guardar');
  if (!caja) return;
  caja.hidden = !temaPrevia;
}

async function temaGuardar() {
  if (!usuario) return;
  const clave = temaPrevia || temaActual();
  temaPrevia = null;
  usuario.pref = Object.assign({}, usuario.pref, { tema: clave });
  temaAplicar(clave);
  await api('/api/preferencias', { pref: { tema: clave } }).catch(() => {});
  temasPintar();
  temasBotonesPintar();
  aviso(t('temas.guardado'));
}

/* Probar sin guardar: si se cierra la configuración, se vuelve al guardado. */
function temaVolver() {
  temaPrevia = null;
  temaAplicar(temaActual());
  temasPintar();
  temasBotonesPintar();
}

const _temaGuardar = $('perfil-tema-guardar');
if (_temaGuardar) _temaGuardar.onclick = temaGuardar;
const _temaVolver = $('perfil-tema-volver');
if (_temaVolver) _temaVolver.onclick = temaVolver;

/* Al entrar, el tema guardado se aplica antes de pintar nada: si no, la
   pantalla parpadea en el tema viejo. */
/* Reyes (1-6 de enero): con el tema Navidad, los camellos cruzan sobre el
   buscador del inicio hacia la estrella (Albert, 12/12/2026). */
function esTemporadaReyes() {
  const hoy = new Date();
  return hoy.getMonth() === 0 && hoy.getDate() <= 6;
}

function temaAlEntrar() {
  document.body.classList.toggle('reyes', esTemporadaReyes());
  /* «Original» y «Noche» van sin cielo: el cielo es textura de los temas
     nuevos, y el aspecto de siempre no lo llevaba. */
  const clave = temaActual();
  if (clave === 'original') {
    delete document.documentElement.dataset.tema;
    /* La marca que distingue «Original» (sin cielo) de «no tema cargado
       todavía» (que el cielo interpreta como noche estrellada): sin esto,
       el tema Original salía LLENO DE ESTRELLAS (Albert, 11/12/2026). */
    document.documentElement.dataset.cielo = 'no';
    try { cieloParar(); } catch (e) {}
    return;
  }
  delete document.documentElement.dataset.cielo;
  temaAplicar(clave);
  /* La nieve y el cielo los pone js/cielo.js (sustituyó a js/nieve.js, que
     se borró): llamar a la función vieja revientaba entrar() AQUÍ y la app
     quedaba a medias — tema puesto, biblioteca vacía, sin reproducir ni
     avisar de nada (Albert, 11/12/2026: «no reproduce nada»). */
  cieloArrancar();
}

/* Botones de la pantalla de bloqueo: se guarda en la cuenta y se aplica la
   próxima vez que suene una canción. */
$('perfil-bloqueo').onchange = async (ev) => {
  if (!usuario) return;
  usuario.pref = Object.assign({}, usuario.pref, { bloqueo: ev.target.value });
  await api('/api/preferencias', { pref: { bloqueo: ev.target.value } }).catch(() => {});
  /* Se vuelve a publicar la sesión para que el cambio se note ya mismo.
     Se usa la canción que SUENA de verdad: buscar en biblioteca/cola falla
     con las canciones que vienen de una búsqueda o de una referencia, y
     entonces no se re-registraban los botones (incidencia del 29/11/2026:
     el ajuste de «anterior/siguiente» vs «±10 s» no cambiaba el
     minirreproductor). */
  const c = (typeof cancionSonando === 'function' && cancionSonando())
            || (typeof sonando !== 'undefined' && sonando)
            || biblioteca[estado.indice]
            || (estado.cola && estado.cola[estado.indice]);
  if (!c) return;
  /* iOS NO refresca los botones de la pantalla de bloqueo a mitad de la
     canción: se queda con el juego con el que se creó la sesión. Hay que
     recrearla. Se limpian los metadatos, se publican los nuevos (con el juego
     de botones elegido) y se da un respiro a la canción para que el sistema
     considere la sesión nueva. Albert prefiere que la canción se pare un
     instante a que el cambio no se aplique. Incidencia del 29/11/2026. */
  aviso(t('est.guardado'));
};

/* ================= BOTONES EXTRA DE LA NOTIFICACIÓN =================
 * Es la única forma de poner acciones propias (favorito, DJ, siguiente)
 * cerca del sonido: los botones de la pantalla de bloqueo los decide el
 * sistema y solo tiene juegos fijos. Aquí manda la persona: por omisión NO
 * se pide permiso ni se muestra nada. */
let notifListaActual = '';    /* «de la lista X»: lo que suena ahora */

function notifActivada() {
  if (!('Notification' in window)) return false;
  if (!usuario) return false;
  const pref = (usuario.pref && usuario.pref.notif) || '';
  if (pref === '1') return true;      // la encendida a mano, siempre
  if (pref === '0') return false;     // la apagada a mano, nunca
  /* Sin preferencia: SOLO Android. En el iPhone la notificación duplica el
     reproductor del sistema (el globo saltaba y molesta — Albert, 11/12),
     mientras que en Android los botones de la notificación sí valen (carátula
     y controles de verdad). */
  return /android/i.test(navigator.userAgent || '');
}

async function notifPedirPermiso() {
  try {
    if (!('Notification' in window)) return false;
    if (Notification.permission === 'granted') return true;
    if (Notification.permission === 'denied') return false;
    const r = await Notification.requestPermission();
    return r === 'granted';
  } catch (e) { return false; }
}

/* La notificación la crea el service worker (es el único que puede recibir
   los clics en los botones), así que se le manda lo que suena. */
function notifMostrar(c) {
  if (!notifActivada() || !c) return;
  if (Notification.permission !== 'granted') return;
  navigator.serviceWorker.ready.then(reg => {
    if (!reg.active) return;
    reg.active.postMessage({
      tipo: 'notificacion-mostrar',
      cancion: { id: c.id, titulo: c.titulo, artista: c.artista,
                 album: c.album, lista: notifListaActual || '' },
      icono: (obraMediaSession ? (obraMediaSession(c)[0] || {}).src : '')
             || './img/icono-192.png',
      textos: {
        favorito: t('notif.favorito'), dj: t('notif.dj'),
        siguiente: t('notif.siguiente')
      }
    });
  }).catch(() => {});
}

function notifQuitar() {
  if (!('serviceWorker' in navigator)) return;
  navigator.serviceWorker.ready.then(reg => {
    if (reg.active) reg.active.postMessage({ tipo: 'notificacion-quitar' });
  }).catch(() => {});
}

/* Lo que responde el service worker cuando se pulsa un botón. */
if ('serviceWorker' in navigator) {
  navigator.serviceWorker.addEventListener('message', (ev) => {
    const d = ev.data || {};
    if (d.tipo !== 'notificacion-accion') return;
    if (d.accion === 'favorito') {
      const c = cancionSonando();
      if (c) marcarFavorito(c);
      notifMostrar(c);
    }
    if (d.accion === 'siguiente') { siguiente(); }
    if (d.accion === 'dj' && $('esc-dj-energia')) {
      $('esc-dj-energia').click();
    }
  });
}

$('perfil-intro').onchange = async (ev) => {
  if (!usuario) return;
  const valor = ev.target.value;
  if (valor === 'auto') {
    delete usuario.pref.intro;
    await api('/api/preferencias', { pref: { intro: null } }).catch(() => {});
  } else {
    usuario.pref.intro = valor;
    await api('/api/preferencias', { pref: { intro: valor } }).catch(() => {});
  }
  aviso(t('est.guardado'));
};

$('perfil-notif').onchange = async (ev) => {
  if (!usuario) return;
  /* «auto» vuelve al comportamiento por omisión (Android sí, iPhone no): la
     preferencia se BORRA, que es lo mismo que no haberla tocado nunca. */
  const valor = ev.target.value;
  if (valor === 'auto') {
    delete usuario.pref.notif;
    await api('/api/preferencias', { pref: { notif: null } }).catch(() => {});
    notifQuitar();
    aviso(t('est.guardado'));
    return;
  }
  const quiere = valor === '1';
  /* Incidencia del 29/11/2026: si iOS no daba el permiso, el ajuste se
     volvía a «No» él solo y no se guardaba nada. Ahora se guarda SIEMPRE lo
     que se elige; si falta el permiso del sistema, se avisa qué hacer. */
  usuario.pref = Object.assign({}, usuario.pref, { notif: quiere ? '1' : '0' });
  await api('/api/preferencias', { pref: { notif: quiere ? '1' : '0' } })
    .catch(() => {});
  if (!quiere) { notifQuitar(); aviso(t('est.guardado')); return; }
  if (!(await notifPedirPermiso())) { aviso(t('notif.sinPermiso'), true); return; }
  aviso(t('est.guardado'));
  notifMostrar(cancionSonando());
};

/* ================= AMB ELS TEUS (escuchar juntos) =================
 * Una persona crea una sala y los demás se unen con el código de 5 letras.
 * El anfitrión lleva la voz: pone la canción y los invitados la siguen con un
 * margen de holgura (clavar el segundo exacto por internet daría tirones).
 *
 * A propósito, lo más simple que funciona:
 *   · el anfitrión MANDA (latido cada 2,5 s) y los invitados ESCUCHAN;
 *   · los invitados comprueban también cada 2,5 s y se ajustan si se desvían
 *     más de 1,5 s o si la canción cambia;
 *   · nada de relojes sincronizados ni WebSockets: sobran.
 *
 * Las salas viven en el servidor, en memoria. Si el servidor se reinicia, la
 * sala se pierde y se vuele a crear: no hay datos en peligro. */
const JUNTS = {
  sala: null,            // código de 5 letras
  anfitrion: null,       // nombre de quien la creó
  soyAnfitrion: false,
  timer: null,
  arrancado: false,
};

function juntsActivo() { return !!JUNTS.sala; }

async function juntsCrear() {
  if (!usuario) { aviso(t('err.sesion')); return; }
  const r = await api('/api/juntos/crear', {}).catch(() => null);
  if (!r || !r.ok) { aviso(t('junts.error'), true); return; }
  JUNTS.sala = r.sala;
  JUNTS.anfitrion = r.anfitrion;
  JUNTS.soyAnfitrion = true;
  juntsArrancar();
  juntsPintar();
  aviso(t('junts.creada').replace('{codigo}', r.sala));
}

async function juntsUnir(codigo) {
  if (!usuario) { aviso(t('err.sesion')); return; }
  codigo = (codigo || '').trim().toUpperCase();
  if (codigo.length < 4) { aviso(t('junts.codigoCorto'), true); return; }
  const r = await api('/api/juntos/unir', { sala: codigo }).catch(() => null);
  if (!r || !r.ok) {
    aviso(r && r.error === 'sala_no_existe' ? t('junts.noExiste') : t('junts.error'), true);
    return;
  }
  JUNTS.sala = r.sala;
  JUNTS.anfitrion = r.anfitrion;
  JUNTS.soyAnfitrion = false;
  juntsArrancar();
  juntsPintar();
  aviso(t('junts.dentro').replace('{anfitrion}', r.anfitrion || ''));
}

function juntsArrancar() {
  if (JUNTS.arrancado) return;
  JUNTS.arrancado = true;
  JUNTS.timer = setInterval(juntsTick, 2500);
}

function juntsParar() {
  if (JUNTS.timer) clearInterval(JUNTS.timer);
  JUNTS.timer = null;
  JUNTS.arrancado = false;
  JUNTS.sala = null; JUNTS.anfitrion = null; JUNTS.soyAnfitrion = false;
}

async function juntsSalir() {
  if (JUNTS.sala) {
    await api('/api/juntos/salir', { sala: JUNTS.sala }).catch(() => {});
  }
  juntsParar();
  juntsPintar();
}

/* El latido: el anfitrión manda, el invitado se ajusta. */
async function juntsTick() {
  if (!JUNTS.sala) return;
  if (JUNTS.soyAnfitrion) {
    const c = cancionSonando();
    if (!c) return;
    await api('/api/juntos/latir', {
      sala: JUNTS.sala,
      cancion: c.id,
      ficha: c,
      segundos: Math.round(audio.currentTime || 0),
      sonando: !audio.paused
    }).catch(() => {});
    return;
  }
  const r = await api('/api/juntos/estado?sala=' +
                      encodeURIComponent(JUNTS.sala)).catch(() => null);
  if (!r || !r.ok) {
    if (r && r.error === 'sala_no_existe') { juntsParar(); juntsPintar(); }
    return;
  }
  if (!r.estado || !r.estado.cancion) return;
  await juntsAjustar(r.estado);
}

/* Poner al invitado donde está el anfitrión. */
async function juntsAjustar(e) {
  const actual = cancionSonando();
  const misma = actual && String(actual.id) === String(e.cancion);
  if (!misma) {
    const c = biblioteca.find(x => String(x.id) === String(e.cancion)) || e.ficha;
    if (!c || !(c.archivo || c.referencia || c.fuente)) {
      /* La canción no está en MI biblioteca: no la puedo poner. Se avisa y se
         sale, para no quedarse en una sala a la que no se puede seguir. */
      aviso(t('junts.sinBiblioteca'), true);
      juntsParar();
      juntsPintar();
      return;
    }
    await sonarFicha(c, { reanudar: Math.max(0, (e.segundos || 0) - 1) });
    if (!e.sonando) pausarYGuardar();
    return;
  }
  const donde = audio.currentTime || 0;
  if (Math.abs(donde - (e.segundos || 0)) > 1.5) {
    player.seekTo(Math.max(0, e.segundos || 0));
  }
  if (e.sonando && audio.paused) player.resume().catch(() => {});
  if (!e.sonando && !audio.paused) pausarYGuardar();
}

function juntsPintar() {
  const badge = $('junts-badge');
  if (!badge) return;
  if (!JUNTS.sala) { badge.hidden = true; return; }
  badge.hidden = false;
  const el = $('junts-badge-txt');
  if (el) {
    el.textContent = JUNTS.soyAnfitrion
      ? t('junts.badgeAnfitrion').replace('{codigo}', JUNTS.sala)
      : t('junts.badgeInvitado').replace('{anfitrion}', JUNTS.anfitrion || '');
  }
}

if ($('junts-crear')) $('junts-crear').onclick = juntsCrear;
if ($('junts-unir')) $('junts-unir').onclick = juntsUnirDesdeCaja;
if ($('junts-salir')) $('junts-salir').onclick = juntsSalir;

function juntsUnirDesdeCaja() {
  const caja = $('junts-codigo');
  const codigo = caja ? caja.value : '';
  juntsUnir(codigo).then(() => { if (caja && juntsActivo()) caja.value = ''; });
}

/* Enter en el campo = unirse, como en el resto de la app. */
document.addEventListener('DOMContentLoaded', () => {
  const caja = $('junts-codigo');
  if (caja) {
    caja.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter') { ev.preventDefault(); juntsUnirDesdeCaja(); }
    });
    /* El código en mayúsculas mientras se escribe. */
    caja.addEventListener('input', () => {
      caja.value = caja.value.toUpperCase().replace(/[^A-Z0-9]/g, '');
    });
  }
});

/* ================= LA OLA EN LA BARRA (mejora 11) =================
 * La onda de la canción, dibujada dentro de la barra de progreso: se ve por
 * dónde va el sonido y se intuye dónde buscar un momento.
 *
 * Sale del analizador que la app ya tiene (el mismo del ecualizador, la lava
 * y el karaoke), así que no cuesta nada. Donde ese analizador no recibe sonido
 * —el iPhone, donde el audio va directo al sistema desde la 0.26.53— la ola no
 * se dibuja y la barra se queda como siempre: mejor una barra honesta que una
 * onda plana. */
const OLA = { lonas: [], ctxs: [], buf: [], raf: 0, andando: false };
let _olaDatos = null;
const OLA_ANCHO = 90;                    /* cuántas columnas de historia */

function olaPreparar() {
  OLA.lonas = []; OLA.ctxs = [];
  ['p-ola', 'esc-ola'].forEach(id => {
    const l = $(id);
    if (!l || !l.getContext) return;
    const c = l.getContext('2d');
    if (c) { OLA.lonas.push(l); OLA.ctxs.push(c); }
  });
  OLA.buf = [];
}

/* Amplitud media ahora mismo, o 0 si no hay sonido que medir. */
function olaAmplitud() {
  if (!analizador) return 0;
  if (!_olaDatos || _olaDatos.length !== analizador.fftSize) {
    _olaDatos = new Uint8Array(analizador.fftSize);
  }
  analizador.getByteTimeDomainData(_olaDatos);
  let suma = 0;
  for (let i = 0; i < _olaDatos.length; i++) {
    const v = (_olaDatos[i] - 128) / 128;
    suma += v * v;
  }
  return Math.sqrt(suma / _olaDatos.length);
}

function olaDibujar() {
  if (!OLA.ctxs.length) return;
  const acento = getComputedStyle(document.documentElement)
                   .getPropertyValue('--acento').trim() || '#8f74ff';
  OLA.lonas.forEach((l, idx) => {
    const c = OLA.ctxs[idx];
    const w = l.width = l.clientWidth || 300;
    const h = l.height = l.clientHeight || 22;
    c.clearRect(0, 0, w, h);
    const n = OLA.buf.length;
    if (n < 3) return;
    const paso = w / n;
    c.fillStyle = acento;
    for (let i = 0; i < n; i++) {
      const alto = Math.max(1.5, OLA.buf[i] * h * 2.6);
      /* Lo más reciente se ve más: la onda "mira" hacia la derecha. */
      c.globalAlpha = 0.25 + 0.75 * (i / n);
      c.fillRect(i * paso, (h - alto) / 2, Math.max(1, paso * 0.65), alto);
    }
    c.globalAlpha = 1;
  });
}

function olaBucle() {
  if (!OLA.andando) return;
  const a = olaAmplitud();
  /* El detector de intros aprovecha ESTE bucle: cada vuelta (≈60 Hz) mide
     el principio de la canción si toca. Es barato y no enciende nada. */
  try { introPunto(); } catch (e) {}
  /* Sin señal no se dibuja nada: así la barra queda como estaba. */
  if (a > 0.004) {
    OLA.buf.push(a);
    if (OLA.buf.length > OLA_ANCHO) OLA.buf.shift();
    olaDibujar();
  }
  OLA.raf = requestAnimationFrame(olaBucle);
}

function olaArrancar() {
  if (OLA.andando) return;
  olaPreparar();
  if (!OLA.ctxs.length) return;
  OLA.andando = true;
  OLA.raf = requestAnimationFrame(olaBucle);
}

function olaParar() {
  OLA.andando = false;
  if (OLA.raf) cancelAnimationFrame(OLA.raf);
  OLA.raf = 0;
}

/* Al cambiar de canción, la historia empieza de cero. */
function olaLimpiar() {
  OLA.buf = [];
  OLA.ctxs.forEach((c, i) => {
    const l = OLA.lonas[i];
    if (l) c.clearRect(0, 0, l.width, l.height);
  });
}

['play', 'playing'].forEach(t => audio.addEventListener(t, olaArrancar));
['pause', 'ended', 'emptied'].forEach(t => audio.addEventListener(t, olaParar));

/* ================= MODO FIESTA (cola colaborativa, mejora 6) =========
 * Una persona abre la fiesta y los demás añaden canciones a la MISMA cola
 * desde su móvil. Quien la abre lleva el reproductor; los demás solo añaden.
 *
 * La cola vive en el servidor. Quien abre la fiesta la sigue: cada 3 segundos
 * se mira si ha cambiado y, si es así, se adopta sin perder el sitio (la
 * canción que suena sigue siendo la que suena). */
const FIESTA = { codigo: null, anfitrion: false, timer: 0, andando: false,
                 ultima: '' };

function fiestaActiva() { return !!FIESTA.codigo; }

async function fiestaCrear() {
  if (!usuario) { aviso(t('err.sesion')); return; }
  const r = await api('/api/fiesta/crear', {}).catch(() => null);
  if (!r || !r.ok) { aviso(t('junts.error'), true); return; }
  FIESTA.codigo = r.fiesta;
  FIESTA.anfitrion = true;
  fiestaArrancar();
  fiestaPintar();
  aviso(t('fiesta.creada').replace('{codigo}', r.fiesta));
}

async function fiestaUnir(codigo) {
  if (!usuario) { aviso(t('err.sesion')); return; }
  codigo = (codigo || '').trim().toUpperCase();
  if (codigo.length < 4) { aviso(t('junts.codigoCorto'), true); return; }
  const r = await api('/api/fiesta/unir', { fiesta: codigo }).catch(() => null);
  if (!r || !r.ok) {
    aviso(r && r.error === 'fiesta_no_existe' ? t('fiesta.noExiste') : t('junts.error'), true);
    return;
  }
  FIESTA.codigo = r.fiesta;
  FIESTA.anfitrion = false;
  fiestaArrancar();
  fiestaPintar();
  aviso(t('fiesta.dentro').replace('{codigo}', r.fiesta));
}

async function fiestaSalir() {
  if (FIESTA.codigo) {
    await api('/api/fiesta/salir', { fiesta: FIESTA.codigo }).catch(() => {});
  }
  fiestaParar();
  fiestaPintar();
}

function fiestaArrancar() {
  if (FIESTA.andando) return;
  FIESTA.andando = true;
  FIESTA.timer = setInterval(fiestaTick, 3000);
}

function fiestaParar() {
  if (FIESTA.timer) clearInterval(FIESTA.timer);
  FIESTA.timer = 0;
  FIESTA.andando = false;
  FIESTA.codigo = null;
  FIESTA.anfitrion = false;
  FIESTA.ultima = '';
}

async function fiestaTick() {
  if (!FIESTA.codigo) return;
  const r = await api('/api/fiesta/estado?fiesta=' +
                      encodeURIComponent(FIESTA.codigo)).catch(() => null);
  if (!r || !r.ok) {
    if (r && r.error === 'fiesta_no_existe') { fiestaParar(); fiestaPintar(); }
    return;
  }
  const firma = r.cola.map(c => String(c.id)).join(',');
  if (firma === FIESTA.ultima) return;      // no ha cambiado: nada que hacer
  FIESTA.ultima = firma;
  fiestaPintarCola(r.cola);
  /* Quien abrió la fiesta ADOPTA la cola sin perder el sitio. */
  if (FIESTA.anfitrion && r.cola.length) {
    const sonando = cancionSonando();
    const donde = sonando ? String(sonando.id) : null;
    estado.cola = r.cola;
    estado.indice = donde
      ? Math.max(0, r.cola.findIndex(c => String(c.id) === donde))
      : 0;
    pintarSiguiente();
  }
}

/* Añadir una canción: se busca en MI biblioteca por lo que se ha escrito. */
async function fiestaAnadir() {
  if (!FIESTA.codigo || !usuario) { aviso(t('err.sesion')); return; }
  const caja = $('fiesta-cancion');
  const q = caja ? caja.value.trim() : '';
  if (!q) { aviso(t('fiesta.faltaCancion'), true); return; }
  const c = biblioteca.find(x =>
    (x.titulo || '').toLowerCase().includes(q.toLowerCase()) ||
    (x.artista || '').toLowerCase().includes(q.toLowerCase()));
  if (!c) { aviso(t('fiesta.sinCancion'), true); return; }
  const r = await api('/api/fiesta/anadir', { fiesta: FIESTA.codigo,
                                              cancion: c.id }).catch(() => null);
  if (!r || !r.ok) { aviso(t('junts.error'), true); return; }
  aviso(t('fiesta.anadida').replace('{titulo}', c.titulo)
                          .replace('{n}', String(r.enCola || 0)));
  if (caja) caja.value = '';
}

function fiestaPintar() {
  const badge = $('junts-badge');
  const txt = $('junts-badge-txt');
  if (badge && fiestaActiva()) {
    badge.hidden = false;
    if (txt) txt.textContent = t('fiesta.badge')
      .replace('{codigo}', FIESTA.codigo)
      .replace('{rol}', FIESTA.anfitrion ? t('fiesta.rolAnfitrion')
                                         : t('fiesta.rolInvitado'));
  } else if (badge && !JUNTS.sala) {
    badge.hidden = true;
  }
  const caja = $('fiesta-anadir-caja');
  if (caja) caja.hidden = !fiestaActiva();
}

function fiestaPintarCola(cola) {
  const caja = $('fiesta-lista');
  if (!caja) return;
  if (!cola.length) { caja.innerHTML = `<p class="ayuda">${esc(t('fiesta.vacia'))}</p>`; return; }
  caja.innerHTML = cola.map(c =>
    `<div class="fila"><span class="fila-t">${esc(c.titulo)}</span>` +
    `<span class="fila-s">${esc(c.artista || '')} · ${esc(c.quien || '')}</span></div>`
  ).join('');
}

if ($('fiesta-crear')) $('fiesta-crear').onclick = fiestaCrear;
if ($('fiesta-unir')) $('fiesta-unir').onclick = fiestaUnirDesdeCaja;
if ($('fiesta-anadir')) $('fiesta-anadir').onclick = fiestaAnadir;
if ($('fiesta-salir')) $('fiesta-salir').onclick = fiestaSalir;

function fiestaUnirDesdeCaja() {
  const c = $('fiesta-codigo');
  const codigo = c ? c.value : '';
  fiestaUnir(codigo).then(() => { if (c && fiestaActiva()) c.value = ''; });
}

document.addEventListener('DOMContentLoaded', () => {
  const c = $('fiesta-codigo');
  if (c) {
    c.addEventListener('input', () => {
      c.value = c.value.toUpperCase().replace(/[^A-Z0-9]/g, '');
    });
    c.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter') { ev.preventDefault(); fiestaUnirDesdeCaja(); }
    });
  }
  const a = $('fiesta-cancion');
  if (a) {
    a.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter') { ev.preventDefault(); fiestaAnadir(); }
    });
  }
});

/* La mezcla de gustos: dos personas -> una lista con lo que os gusta a los
   dos. La punúa el servidor, que es quien sabe lo que ha escuchado cada uno.
   Mejora 8 de la cola. */
async function juntsMezclar() {
  if (!usuario) { aviso(t('err.sesion')); return; }
  const caja = $('junts-mezcla');
  const con = caja ? caja.value.trim() : '';
  if (!con) { aviso(t('junts.mezclaPh'), true); return; }
  let r;
  try {
    r = await api('/api/mezcla', { con: con, cuantas: 30 });
  } catch (e) { r = null; }
  if (!r || !r.ok) {
    aviso(r && r.error === 'no_hay_esa_persona' ? t('junts.mezclaNoEsta')
                                               : t('junts.mezclaVacia'), true);
    return;
  }
  if (!r.canciones.length) { aviso(t('junts.mezclaVacia'), true); return; }
  /* La lista se convierte en la cola: así «siguiente» ya lleva a la mezcla. */
  estado.cola = r.canciones;
  estado.indice = 0;
  notifListaActual = t('junts.mezclaLista')
    .replace('{quien}', r.con).replace('{n}', String(r.canciones.length))
    .replace('{comunes}', String(r.comunes || 0));
  pintarSiguiente();
  irA('inicio');
  await sonarFicha(estado.cola[0]);
  aviso(notifListaActual);
  if (caja) caja.value = '';
}

if ($('junts-mezclar')) $('junts-mezclar').onclick = juntsMezclar;
document.addEventListener('DOMContentLoaded', () => {
  const b = $('junts-mezclar');
  if (b && !b.onclick) b.onclick = juntsMezclar;
  const caja = $('junts-mezcla');
  if (caja) {
    caja.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter') { ev.preventDefault(); juntsMezclar(); }
    });
  }
});

/* ================= AUTOMIX (mejora 7) =================
 * Que una canción no se corte de golpe: al final se FUNDE con la siguiente.
 *
 * Cómo: falta un poco para que acabe y se carga la siguiente canción en un
 * segundo elemento de audio (el «puente»), en silencio. Cuando quedan ~3
 * segundos, la que suena baja y el puente sube: se cruzan. Luego el reproductor
 * sigue con la canción nueva como siempre.
 *
 * Si algo falla —la siguiente no se puede cargar, el navegador no deja dos
 * audios a la vez…— el puente se para y la música sigue su camino normal. El
 * automix NUNCA puede dejar la app sin sonido. */
const AUTOMIX = {
  /* Apagado por defecto (01/01/2027): venía activo a 3 s para todo el
     mundo sin haberlo elegido, fundía el final de cada canción —Albert:
     «talla les cançons abans que acabin»— y el segundo elemento de audio
     del puente, al sonar, hacía que Chrome repusiera sus acciones
     seek ±10 por omisión en Android Auto en vez de anterior/siguiente.
     Solo se enciende si la persona lo elige en Configuración. */
  activo: false,
  segundos: 0,               /* ventana de cruce */
  puente: null,
  preparado: null,           /* id de la canción que hay en el puente */
  cruzando: false,
  rampa: null
};

function crossfadeAplicar(n) {
  /* Sin preferencia guardada = sin fundido, nunca 3 s por omisión. */
  const seg = [0, 3, 6, 10].includes(Number(n)) && n !== null && n !== undefined
    ? Number(n) : 0;
  AUTOMIX.segundos = seg;
  AUTOMIX.activo = seg > 0;
  if ($('perfil-crossfade')) $('perfil-crossfade').value = String(seg);
  if (!AUTOMIX.activo) automixPararPuente();
}

function automixPuente() {
  if (!AUTOMIX.puente) {
    AUTOMIX.puente = $('audio-puente');
    if (AUTOMIX.puente) {
      try { AUTOMIX.puente.volume = 0; } catch (e) {}
      AUTOMIX.puente.preload = 'auto';
    }
  }
  return AUTOMIX.puente;
}

function automixPararPuente() {
  const p = automixPuente();
  if (!p) return;
  try { p.pause(); } catch (e) {}
  try { p.volume = 0; } catch (e) {}
  try { p.playbackRate = 1; } catch (e) {}   /* el modo mix deja el rate como estaba */
  try { p.removeAttribute('src'); p.load(); } catch (e) {}
  AUTOMIX.preparado = null;
}

/* Carga en silencio la canción que viene después. */
async function automixPreparar() {
  if (!AUTOMIX.activo || AUTOMIX.cruzando) return;
  if (!audio.duration || audio.duration === Infinity || audio.paused) return;
  const quedan = audio.duration - audio.currentTime;
  if (quedan > AUTOMIX.segundos + 2.5) return;      /* aún falta */
  const sig = siguienteFicha();
  if (!sig || !sig.id) return;
  if (AUTOMIX.preparado === String(sig.id)) return; /* ya está cargada */
  const p = automixPuente();
  if (!p) return;
  try {
    p.src = urlAudio(sig);
    p.volume = 0;
    p.currentTime = 0;
    /* MODO MIX: la que entra se acelera o se frena (como mucho un 8 %) para
       que suene al MISMO tempo que la que sale, y con el tono intacto
       (preservesPitch). Más allá del 8 % no se toca: un cambio mayor de
       velocidad se nota y se oye raro. */
    try {
      p.preservesPitch = true;
      p.webkitPreservesPitch = true;
      const bpmSal = bpmDe(cancionSonando() || {});
      const bpmEnt = bpmDe(sig);
      p.playbackRate = (modoMix && bpmSal && bpmEnt)
        ? Math.max(0.92, Math.min(1.08, bpmSal / bpmEnt))
        : 1;
    } catch (eRate) { try { p.playbackRate = 1; } catch (e2) {} }
    await p.play();
    /* El puente es un segundo <audio> sonando: Chrome puede atar la
       sesión de medios a él y reponer seek ±10 por omisión (Android
       Auto 01/01/2027). Se borran los seek y se republica la sesión
       de la canción principal, que es la que manda. */
    try {
      ['seekbackward', 'seekforward', 'seekto'].forEach(n2 => {
        try { navigator.mediaSession.setActionHandler(n2, null); } catch (e) {}
      });
      const cAct = (typeof cancionSonando === 'function' && cancionSonando())
        || sonandoAhora;
      if (cAct && typeof publicarMediaSession === 'function') {
        publicarMediaSession(cAct, 'playing');
        /* Chrome pot re-lligar la sessió al pont de forma asíncrona i
           reposar el ±10 per omissió: reassert amb retard (5.0.26). */
        setTimeout(() => {
          try { publicarMediaSession(cAct, 'playing'); } catch (e) {}
        }, 400);
      }
    } catch (e) {}
    AUTOMIX.preparado = String(sig.id);
  } catch (e) {
    /* No se ha podido: se sigue sin puente, como siempre. */
    automixPararPuente();
  }
}

/* El cruce: baja la que suena, sube el puente. */
function automixCruzar() {
  if (AUTOMIX.cruzando) return;
  const p = automixPuente();
  if (!p || !AUTOMIX.preparado) return;
  AUTOMIX.cruzando = true;
  const desde = performance.now();
  const total = AUTOMIX.segundos * 1000;
  const paso = () => {
    const k = Math.min(1, (performance.now() - desde) / total);
    _fundidoFactor = Math.max(0, 1 - k);
    volPoner(_volPuro);
    try { p.volume = Math.min(1, k); } catch (e) {}
    if (k < 1) { AUTOMIX.rampa = requestAnimationFrame(paso); }
    else {
      AUTOMIX.rampa = null;
      automixPararPuente();          /* el puente ya ha cumplido */
      fundidoReset();
      AUTOMIX.cruzando = false;
    }
  };
  paso();
}

/* El cruce empieza ANTES de que acabe, no en «ended»: si espera al final,
   la siguiente principal ya entra y el puente suena encima duplicado. */
function automixTick() {
  if (!AUTOMIX.activo || audio.paused || !audio.duration) return;
  const quedan = audio.duration - audio.currentTime;
  if (quedan <= AUTOMIX.segundos + 2.5) automixPreparar();
  if (quedan <= AUTOMIX.segundos && quedan > 0.05 &&
      AUTOMIX.preparado && !AUTOMIX.cruzando) automixCruzar();
}
setInterval(automixTick, 250);

/* Al cambiar de canción a mano, el puente viejo no sirve. */
audio.addEventListener('emptied', () => {
  /* Canción nueva entrando: el fundido/cruce anterior muere aquí. Antes,
     en pleno cruce no se tocaba nada y una rampa rAF congelada en
     segundo plano dejaba la siguiente muda (02/01/2027). */
  if (AUTOMIX.rampa) { cancelAnimationFrame(AUTOMIX.rampa); AUTOMIX.rampa = null; }
  AUTOMIX.cruzando = false;
  automixPararPuente();
  fundidoReset();
});

/* ---- editar una cuenta: correo y ROL, en un diálogo con desplegable ----
   Antes eran dos `prompt` seguidos y el rol se escribía a mano: se colaba
   «Admin» con mayúsculas, un espacio, o un rol que no existe. Ahora se elige
   de una lista y no hay forma de equivocarse. */
let edUsUsuario = null;

function abrirEditarUsuario(usuario, correo, rol) {
  edUsUsuario = usuario;
  $('ed-us-nombre').textContent = usuario;
  $('ed-us-correo').value = correo || '';
  $('ed-us-rol').value = (rol || 'pro').toLowerCase() === 'admin' ? 'admin' : 'pro';
  $('editar-usuario').hidden = false;
}

$('ed-us-cerrar').onclick = () => { $('editar-usuario').hidden = true; };

$('ed-us-guardar').onclick = async () => {
  if (!edUsUsuario) return;
  const correo = $('ed-us-correo').value.trim();
  const rol = $('ed-us-rol').value;
  if (correo && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(correo)) {
    aviso(t('err.correo'), true);
    return;
  }
  const cambios = { usuario: edUsUsuario };
  if (correo) cambios.email = correo;
  if (rol) cambios.rol = rol;
  const r = await api('/api/admin/usuario-editar', cambios)
    .catch(() => ({ ok: false }));
  if (!r.ok) { aviso(r.error || t('err.red'), true); return; }
  aviso(t('est.guardado'));
  $('editar-usuario').hidden = true;
  await cargarAdmin();
};

/* ================= INVITACIONES (beta privada) =================
 * Panel de administración: crear códigos, ver quién los ha usado y apagar o
 * encender el registro por invitación. */
async function invCargar() {
  let r;
  try { r = await api('/api/admin/invitaciones', { accion: 'listar' }); }
  catch (e) { return; }
  if (!r.ok) return;
  $('inv-activo').checked = !!r.activo;
  const caja = $('inv-lista');
  if (!r.invitaciones.length) {
    caja.innerHTML = `<tr><td colspan="6" class="ayuda">${t('admin.invVacias')}</td></tr>`;
    return;
  }
  caja.innerHTML = r.invitaciones.map(i => {
    const gastado = (i.usos || 0) >= (i.usos_max || 1);
    const revocada = !!i.revocada;
    return `<tr${(gastado || revocada) ? ' class="pasada"' : ''}>
      <td><code>${esc(i.codigo)}</code>${revocada ? ' ⛔' : ''}</td>
      <td>${esc((i.creada || '').slice(0, 16))}</td>
      <td>${i.usos || 0} / ${i.usos_max || 1}</td>
      <td>${esc(i.ultimo_usuario || '—')}</td>
      <td>${esc(i.nota || '')}</td>
      <td>
        ${revocada ? '' : `<button class="mini" data-inv-revocar="${esc(i.codigo)}"
              data-i18n="admin.invRevocar">Revocar</button>`}
        <button class="mini peligro" data-inv-borrar="${esc(i.codigo)}"
                data-i18n="admin.invBorrar">Borrar</button>
      </td>
    </tr>`;
  }).join('');
  caja.querySelectorAll('[data-inv-borrar]').forEach(b => {
    b.onclick = async () => {
      await api('/api/admin/invitaciones',
                { accion: 'borrar', codigo: b.dataset.invBorrar });
      invCargar();
    };
  });
  caja.querySelectorAll('[data-inv-revocar]').forEach(b => {
    b.onclick = async () => {
      await api('/api/admin/invitaciones',
                { accion: 'revocar', codigo: b.dataset.invRevocar });
      aviso(t('admin.invRevocada'));
      invCargar();
    };
  });
}

$('inv-crear').onclick = async () => {
  const nota = $('inv-nota').value.trim();
  const usos = parseInt($('inv-usos').value, 10) || 1;
  let r;
  try { r = await api('/api/admin/invitaciones', { accion: 'crear', nota, usos }); }
  catch (e) { r = null; }
  if (!r || !r.ok) { aviso(t('err.red'), true); return; }
  const caja = $('inv-nuevo');
  caja.hidden = false;
  caja.innerHTML = t('admin.invCreado').replace('{codigo}', r.codigo);
  $('inv-nota').value = '';
  invCargar();
};

$('inv-activo').onchange = async () => {
  const puesto = $('inv-activo').checked;
  await api('/api/admin/config', { registro_por_invitacion: puesto });
  aviso(puesto ? t('admin.invAhoraSi') : t('admin.invAhoraNo'));
};

/* ================= DORMIR: temporizador con cuenta atrás =================
 * Apaga la música cuando te duermes. El tiempo se elige de una lista y se
 * puede parar antes: si no, la gente se queda esperando. */
let dormirTimer = null;
let dormirRestante = 0;

function dormirParar() {
  if (dormirTimer) { clearInterval(dormirTimer); dormirTimer = null; }
  dormirRestante = 0;
  const b = $('esc-dormir');
  if (b) b.textContent = t('dormir.boton');
  const caja = $('esc-dormir-restante');
  if (caja) { caja.textContent = ''; caja.hidden = true; }
}

function dormirIniciar(minutos) {
  dormirParar();
  if (!minutos) return;
  dormirRestante = Math.round(minutos * 60);
  const b = $('esc-dormir');
  const caja = $('esc-dormir-restante');
  if (caja) caja.hidden = false;
  dormirTimer = setInterval(() => {
    dormirRestante--;
    if (dormirRestante <= 0) {
      dormirParar();
      try { pausaNuestra(); } catch (e) {}
      if (window.speechSynthesis) {
        try { window.speechSynthesis.cancel(); } catch (e) {}
      }
      aviso(t('dormir.apagada'));
      return;
    }
    const m = Math.floor(dormirRestante / 60), s2 = dormirRestante % 60;
    if (b) b.textContent = t('dormir.queda').replace('{m}', String(m))
                                            .replace('{s}', String(s2));
    if (caja) caja.textContent = b ? b.textContent : '';
  }, 1000);
  aviso(t('dormir.puesta').replace('{m}', String(minutos)));
}

$('esc-dormir').onclick = async () => {
  if (dormirTimer) { dormirParar(); aviso(t('dormir.quitada')); return; }
  const minutos = await elegirTiempo();
  if (minutos) dormirIniciar(minutos);
};

/* La lista de tiempos, con lo de siempre más un valor propio. */
async function elegirTiempo() {
  return new Promise(res => {
    const opciones = [15, 30, 45, 60, 90];
    const trozos = opciones.map(m =>
      `<button class="ancho primario" data-min="${m}">${t('dormir.minutos')
        .replace('{m}', String(m))}</button>`).join('');
    const caja = document.createElement('div');
    caja.className = 'capa';
    caja.id = 'dormir-elegir';
    caja.innerHTML = `<div class="caja-admin">
      <header class="caja-cab"><div class="caja-cab-tit">
        <h2>${t('dormir.titulo')}</h2></div></header>
      <div class="admin-form">${trozos}
        <button class="ancho" data-min="0">${t('comun.cancelar')}</button>
      </div></div>`;
    document.body.appendChild(caja);
    caja.querySelectorAll('[data-min]').forEach(b => {
      b.onclick = () => {
        const m = Number(b.dataset.min);
        caja.remove();
        res(m || 0);
      };
    });
    caja.addEventListener('click', (ev) => {
      if (ev.target === caja) { caja.remove(); res(0); }
    });
  });
}

/* ================= CINTA DE CASSETTE =================
 * Un modo retro: dos bobinas que giran, una cinta que corre y un VU que se
 * mueve con el sonido. No cambia cómo suena la música: es la misma, con otra
 * piel. Ninguna app de las grandes lo tiene. */
let cintaRaf = 0;

/* La ETIQUETA del cassette: el título y el artista de lo que suena, en la
   letra de la etiqueta (la 'de escribir a mano' la pone el CSS). Se rellena
   cada vez que cambia la canción y al abrir el modo (Albert, 03/12/2026:
   «que donde pone soundds cassette pusiera el título y el artista»). */
function cintaEtiqueta(c) {
  const tit = $('cinta-et-tit'), art = $('cinta-et-art');
  if (!tit || !art) return;
  const t = (c && c.titulo) ? String(c.titulo) : '';
  const a = (c && c.artista) ? String(c.artista) : '';
  tit.textContent = t;
  art.textContent = a;
  /* Sin canción, la etiqueta se queda en blanco: mejor una etiqueta vacía
     que inventarse un título. */
  tit.hidden = !t;
  art.hidden = !a;
}

function cintaPintar(t) {
  const bobA = $('cinta-bob-a');
  const bobB = $('cinta-bob-b');
  if (bobA) bobA.style.transform = `rotate(${t}deg)`;
  if (bobB) bobB.style.transform = `rotate(${-t}deg)`;
  // La cinta corre: el trozo de celuloide se desplaza.
  const cinta = $('cinta-cinta');
  if (cinta) cinta.style.backgroundPositionX = (-(t * 2) % 40) + 'px';
}

function cintaArrancar() {
  if (cintaRaf) return;
  cintaEtiqueta(cancionSonando());      // la etiqueta con lo que suena YA
  let ang = 0;
  const paso = () => {
    ang = (ang + 2.2) % 360;
    cintaPintar(ang);
    /* La aguja del VU: la amplitud REAL de lo que está sonando, la misma
       que mide la ola. Antes leía `window.analizarNivel`, que no existe en
       ningún sitio, así que la aguja no se movía nunca y el cassette parecía
       una foto (30/11/2026). Se rota LA AGUJA, no la caja entera: la aguja
       es la que tiene `transform-origin` en la base. */
    const aguja = document.querySelector('#cinta-vu .cinta-aguja');
    if (aguja) {
      const n = Math.max(0, Math.min(1, olaAmplitud() * 3));
      aguja.style.transform = `rotate(${-45 + n * 90}deg)`;
    }
    cintaRaf = requestAnimationFrame(paso);
  };
  cintaRaf = requestAnimationFrame(paso);
}

function cintaParar() {
  if (cintaRaf) { cancelAnimationFrame(cintaRaf); cintaRaf = 0; }
}

/* ---- BIOGRAFÍA: quién es el artista, de la Wikipedia ---- */
async function bioPoner(artista) {
  const caja = $('ficha-cabecera');
  if (!caja || !artista) return;
  const hueco = $('ficha-bio');
  if (!hueco) return;
  hueco.hidden = false;
  let r;
  try { r = await api('/api/biografia?artista=' + encodeURIComponent(artista) +
                      '&idioma=' + (idiomaActual ? idiomaActual() : 'es')); }
  catch (e) { r = null; }
  if (fichaArtista !== artista) return;          // se abrió otra ficha
  if (!r || !r.ok) {
    hueco.innerHTML = `<p class="ayuda">${t('bio.sinBio')}</p>`;
    return;
  }
  const b = r.biografia;
  hueco.innerHTML = `
    ${b.foto ? `<img class="bio-foto" src="${esc(b.foto)}" alt="" loading="lazy">` : ''}
    <div>
      <h3>${t('bio.titulo')}</h3>
      <p class="ayuda">${esc(b.resumen)}</p>
      ${b.wikipedia ? `<a class="enlace" href="${esc(b.wikipedia)}"
         target="_blank" rel="noopener">${t('bio.abrir')}</a>` : ''}
    </div>`;
}

function idiomaActual() {
  try { return (localStorage.getItem('soundds.idioma') || 'es').slice(0, 2); }
  catch (e) { return 'es'; }
}

/* ---- COMPARTIR una canción por WhatsApp o lo que sea ---- */
async function compartirCancion(c) {
  if (!c) return;
  const texto = t('comp.texto').replace('{titulo}', c.titulo || '')
                                .replace('{artista}', c.artista || '');
  const enlace = location.origin + '/?cancion=' + encodeURIComponent(String(c.id || ''));
  if (navigator.share) {
    try { await navigator.share({ title: c.titulo, text: texto, url: enlace });
          aviso(t('comp.enviada')); return; }
    catch (e) { /* si cancela, no pasa nada */ }
  }
  try {
    await navigator.clipboard.writeText(texto + ' ' + enlace);
    aviso(t('comp.copiar'));
  } catch (e) { aviso(t('err.red'), true); }
}

/* ================= COMPARTIR VERSOS (de TamPlay, 12/12/2026) ==============
 * Elige hasta cinco líneas de la letra de lo que suena y se hace una imagen
 * con la portada detrás, para mandarla por WhatsApp. Toca las líneas para
 * marcarlas, toca «Compartir versos» y listo.
 *
 * Todo se hace EN EL MÓVIL, con un lienzo: no se sube nada a ningún sitio.
 * Si el navegador puede compartir la imagen directamente (Android), se
 * comparte; si no, se descarga como PNG y se manda como cualquier foto. */
const VERSOS_MAX = 5;
let versosElegidos = [];      // las líneas marcadas, en orden

/* Las líneas se marcan con un toque. La lista se vuelve a pintar para que las
   marcadas se vean (fondo y margen de color). */
function versosPintar() {
  const caja = $('esc-letra');
  if (!caja) return;
  const planas = caja.querySelectorAll('p');
  planas.forEach((p, i) => {
    p.classList.toggle('verso-elegido', versosElegidos.indexOf(i) >= 0);
    p.setAttribute('role', 'button');
    p.setAttribute('tabindex', '0');
    p.dataset.i = String(i);
    if (!p.dataset.enlazado) {
      p.dataset.enlazado = '1';
      p.addEventListener('click', (ev) => {
        ev.stopPropagation();
        versosMarcar(Number(p.dataset.i), p);
      });
    }
  });
  // el contador de la barra
  const cuenta = $('versos-cuenta');
  if (cuenta) cuenta.textContent = versosElegidos.length + '/' + VERSOS_MAX;
  const boton = $('versos-compartir');
  if (boton) boton.disabled = versosElegidos.length === 0;
}

function versosMarcar(i, p) {
  const k = versosElegidos.indexOf(i);
  if (k >= 0) versosElegidos.splice(k, 1);
  else {
    if (versosElegidos.length >= VERSOS_MAX) {
      aviso(t('versos.maximo').replace('{n}', String(VERSOS_MAX)), true);
      return;
    }
    versosElegidos.push(i);
  }
  versosElegidos.sort((a, b) => a - b);
  versosPintar();
}

/* El texto de la canción, para la imagen: lo sabemos sin llamar a nadie. */
function versosCancion() {
  return cancionSonando() || sonandoAhora || {};
}

async function versosImagen() {
  const c = versosCancion();
  const caja = $('esc-letra');
  if (!caja || !versosElegidos.length) return;
  const lineas = versosElegidos.map(i => {
    const p = caja.querySelector('p[data-i="' + i + '"]');
    return p ? p.textContent.trim() : '';
  }).filter(Boolean);
  if (!lineas.length) return;

  /* Lienzo vertical (como una historia): 1080 de ancho, lo que haga falta
     de alto según las líneas. */
  const ANCHO = 1080;
  const ALTO = 1350;
  const l = document.createElement('canvas');
  l.width = ANCHO; l.height = ALTO;
  const x = l.getContext('2d');

  /* Fondo: la portada, si se puede leer; si no, un degradado del tema. */
  let portadaPintada = false;
  const urlPortada = portada(c);
  if (urlPortada && !/\.svg$/i.test(urlPortada)) {
    try {
      const img = await new Promise((ok, ko) => {
        const im = new Image();
        im.crossOrigin = 'anonymous';
        im.onload = () => ok(im); im.onerror = ko;
        im.src = /^https?:/.test(urlPortada)
          ? '/api/caratula-remota?u=' + encodeURIComponent(urlPortada)
          : urlPortada;
      });
      /* se dibuja «cubriendo»: recorta el centro para que no se deforme */
      const esc = Math.max(ANCHO / img.width, ALTO / img.height);
      const w = img.width * esc, h = img.height * esc;
      x.drawImage(img, (ANCHO - w) / 2, (ALTO - h) / 2, w, h);
      portadaPintada = true;
    } catch (e) { /* sin portada: el degradado de abajo */ }
  }
  if (!portadaPintada) {
    const g = x.createLinearGradient(0, 0, ANCHO, ALTO);
    g.addColorStop(0, '#241033');
    g.addColorStop(1, '#0c0718');
    x.fillStyle = g;
    x.fillRect(0, 0, ANCHO, ALTO);
  }

  /* Velo oscuro para que el texto se lea siempre, incluso sobre una portada
     clarísima. */
  const v = x.createLinearGradient(0, 0, 0, ALTO);
  v.addColorStop(0, 'rgba(8,4,16,.35)');
  v.addColorStop(0.45, 'rgba(8,4,16,.72)');
  v.addColorStop(1, 'rgba(8,4,16,.92)');
  x.fillStyle = v;
  x.fillRect(0, 0, ANCHO, ALTO);

  /* Los versos, centrados, con comillas arriba. */
  x.textAlign = 'center';
  x.fillStyle = '#ffffff';
  const tamano = lineas.length <= 2 ? 74 : (lineas.length <= 4 ? 62 : 54);
  x.font = '600 ' + tamano + 'px system-ui, -apple-system, sans-serif';
  const inter = tamano * 1.45;
  const altoBloque = inter * lineas.length;
  let y = (ALTO - altoBloque) / 2 + tamano;
  x.shadowColor = 'rgba(0,0,0,.8)';
  x.shadowBlur = 18;
  x.fillStyle = 'rgba(255,255,255,.55)';
  x.font = '700 ' + (tamano * 1.5) + 'px Georgia, serif';
  x.fillText('“', ANCHO / 2, y - inter * 0.9);
  x.font = '600 ' + tamano + 'px system-ui, -apple-system, sans-serif';
  x.fillStyle = '#ffffff';
  lineas.forEach((texto) => {
    /* una línea demasiado larga se parte en dos sin romper palabras */
    const maxW = ANCHO - 160;
    let linea = texto;
    while (x.measureText(linea).width > maxW && linea.length > 4) {
      const corte = linea.lastIndexOf(' ', Math.floor(linea.length * 0.62));
      if (corte < 4) break;
      linea = linea.slice(0, corte) + '\n' + linea.slice(corte + 1);
    }
    const partes = linea.split('\n');
    partes.forEach((pp) => {
      x.fillText(pp, ANCHO / 2, y);
      y += inter;
    });
  });

  /* El pie: canción, artista y la marca, en discreto. */
  x.shadowBlur = 12;
  x.fillStyle = 'rgba(255,255,255,.95)';
  x.font = '700 46px system-ui, -apple-system, sans-serif';
  const titulo = String(c.titulo || '').slice(0, 40);
  x.fillText(titulo, ANCHO / 2, ALTO - 190);
  x.fillStyle = 'rgba(255,255,255,.65)';
  x.font = '400 38px system-ui, -apple-system, sans-serif';
  x.fillText(String(c.artista || '').slice(0, 40), ANCHO / 2, ALTO - 130);

  /* A compartir: imagen si el navegador puede; si NO, se descarga y se
     manda como una foto cualquiera (así funciona igual en el iPhone). */
  await new Promise((resolver) => {
    l.toBlob(async (blob) => {
      const descargar = () => {
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = 'versos-' + (c.id || 'soundds') + '.png';
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 4000);
        aviso(t('versos.descargada'));
        resolver();
      };
      try {
        const fichero = new File([blob], 'versos.png', { type: 'image/png' });
        if (navigator.canShare && navigator.canShare({ files: [fichero] })) {
          try {
            await navigator.share({
              files: [fichero],
              title: titulo,
              text: t('versos.texto').replace('{titulo}', titulo)
                                   .replace('{artista}', String(c.artista || '')),
            });
            aviso(t('versos.compartida'));
            resolver();
            return;
          } catch (eShare) {
            /* cancelado o no permitido: se descarga, que nunca falla */
            descargar();
            return;
          }
        }
        descargar();
      } catch (e) {
        aviso(t('versos.error'), true);
        resolver();
      }
    }, 'image/png', 0.95);
  });
}

/* La barra de versos aparece solo si hay letra que elegir. */
function versosBarraPintar() {
  const barra = $('versos-barra');
  if (!barra) return;
  /* Vale con letra CON tiempos y también con la letra plana: los versos se
     eligen sobre lo que hay pintado en pantalla, no sobre los tiempos. */
  const hay = (letraLineas && letraLineas.length)
           || (letraPlana && letraPlana.length);
  barra.hidden = !hay;
  if (hay) {
    /* Los versos elegidos son de la canción que suena: al cambiar de canción
       se empieza de cero. Y se enlazan los toques. */
    versosElegidos = [];
    versosPintar();
  }
}

/* ---- PANEL FAMILIAR: quién escucha cuánto, sin espiar canciones ---- */
async function panelFamiliar() {
  let r;
  try { r = await api('/api/panel-familiar'); }
  catch (e) { r = null; }
  const caja = $('panel-familiar');
  if (!caja) return;
  if (!r || !r.ok) {
    caja.innerHTML = `<p class="ayuda">${t('fam.error')}</p>`;
    return;
  }
  if (!r.gente.length) {
    caja.innerHTML = `<p class="ayuda">${t('fam.vacio')}</p>`;
    return;
  }
  const total = r.gente.reduce((n, x) => n + x.segundos, 0) || 1;
  caja.innerHTML = `<p class="ayuda">${t('fam.aviso')}</p>` +
    r.gente.map(g => {
      const mins = Math.round(g.segundos / 60);
      const pct = Math.round(100 * g.segundos / total);
      return `<div class="fila">
        <div class="fila-info">
          <div class="fila-tit">${esc(g.usuario)}</div>
          <div class="fila-sub">${mins} ${t('fam.minutos')} · ${g.veces} ${t('fam.veces')}</div>
        </div>
        <div class="fam-barra"><span style="width:${pct}%"></span></div>
      </div>`;
    }).join('');
}

if ($('fam-ver')) $('fam-ver').onclick = () => {
  const caja = $('panel-familiar');
  if (caja) { caja.hidden = !caja.hidden; if (!caja.hidden) panelFamiliar(); }
};

/* ---- BANDA SONORA DE UNA FECHA: ¿qué sonaba ese año? ----
   Se construye con lo que hay en casa de ese año. Si no hay nada, se dice:
   no se inventan canciones que no tenemos. */
async function bandaSonora() {
  const anio = ($('bs-anio') && $('bs-anio').value || '').trim();
  if (!/^\d{4}$/.test(anio)) { aviso(t('bs.anioMalo'), true); return; }
  const caja = $('bs-canciones');
  if (caja) caja.innerHTML = `<p class="ayuda">${t('bs.buscando')}</p>`;
  let r;
  try { r = await api('/api/banda-sonora?anio=' + anio); }
  catch (e) { r = null; }
  if (!r || !r.ok) { aviso(t('err.red'), true); return; }
  if (!r.canciones.length) {
    /* No hay nada de ese año, ni en casa ni fuera: se dice claro y no se
       rellena con canciones de otros años (Albert, 09/12/2026). */
    if (caja) caja.innerHTML = `<p class="ayuda">${t('bs.nadaAnio', { anio: anio })}</p>`;
    return;
  }
  if (caja) {
    /* Cada canción dice de dónde sale: de casa o de fuera. No se hace pasar
       por de casa lo que no lo es. */
    const deCasa = r.canciones.filter(c => !c.de_fuera).length;
    caja.innerHTML = (r.origen === 'fuera' || deCasa === 0
        ? `<p class="ayuda bs-de">${esc(t('bs.deFuera', { n: r.canciones.length }))}</p>`
        : `<p class="ayuda bs-de">${esc(t('bs.mezcla', { casa: deCasa, fuera: r.canciones.length - deCasa }))}</p>`)
      + r.canciones.map(c => `
      <div class="fila">
        <img src="${portada(c)}" alt="" ${FALLA_CARATULA}>
        <div class="fila-info">
          <div class="fila-tit">${esc(c.titulo)}</div>
          <div class="fila-sub">${esc([c.artista, c.album].filter(Boolean).join(' · '))}</div>
          ${c.de_fuera ? `<div class="bs-fuera">${esc(c.de_exitos ? t('bs.exitos') : t('bs.fuera'))}</div>` : ''}
        </div>
        <span class="fila-play">›</span>
      </div>`).join('');
    caja.querySelectorAll('.fila').forEach((el, i) => {
      el.onclick = () => {
        estado.cola = r.canciones;
        estado.indice = i;
        notifListaActual = t('bs.de').replace('{anio}', anio);
        sonarFicha(r.canciones[i]);
      };
    });
  }
  aviso(t('bs.lista').replace('{n}', String(r.canciones.length))
                    .replace('{anio}', anio));
}

if ($('bs-buscar')) $('bs-buscar').onclick = bandaSonora;
if ($('bs-anio')) $('bs-anio').addEventListener('keydown', (ev) => {
  if (ev.key === 'Enter') { ev.preventDefault(); bandaSonora(); }
});

/* ---- CÁPSULAS DEL TIEMPO: avisar de las que aún no se abren ---- */
async function capsulasMarcar() {
  const caja = $('listas-capsulas');
  if (!caja) return;
  let r;
  try { r = await api('/api/listas'); } catch (e) { return; }
  const listas = (r && r.listas) || [];
  if (!listas.length) { caja.innerHTML = ''; return; }
  let caps;
  try {
    caps = await api('/api/capsula', { listas: listas.map(l => l.id) });
  } catch (e) { return; }
  const cerradas = (caps && caps.capsulas) || {};
  const que = listas.filter(l => cerradas[l.id] && cerradas[l.id] > new Date()
    .toISOString().slice(0, 19));
  if (!que.length) { caja.innerHTML = ''; return; }
  caja.innerHTML = `<p class="ayuda">${t('capsulas.aviso')}</p>` + que.map(l => {
    const cuando = (cerradas[l.id] || '').slice(0, 10);
    return `<div class="fila"><div class="fila-info">
      <div class="fila-tit">${esc(l.nombre)}</div>
      <div class="fila-sub">${t('capsulas.seAbre').replace('{fecha}', cuando)}</div>
    </div></div>`;
  }).join('');
}

if ($('listas-capsulas')) capsulasMarcar();

/* ================= NOVEDADES: música nueva para todos =================
 * La pantalla de frescura: tops del día, álbumes, artistas, géneros y la
 * comunidad. No depende del historial de nadie: entra cualquiera y ve cosas
 * nuevas. Las canciones vienen ya resueltas a versión entera del servidor. */
let novedadesCargadas = null;

async function cargarNovedades() {
  const cajas = ['nov-canciones', 'nov-albumes', 'nov-artistas',
                 'nov-generos', 'nov-radar', 'nov-nunca', 'nov-comunidad'];
  /* El mensaje de espera va UNA sola vez, en la primera caja, y con un
     texto que no parezca que la app se ha roto: esto tarda de verdad y sin
     avisar daba esa sensación (Albert, 06/12/2026). */
  cajas.forEach((id, i) => {
    const c = $(id);
    if (c) c.innerHTML = i === 0
      ? `<p class="ayuda nov-espera">${t('nov.cargando')}</p>`
      : '';
  });
  let r;
  try { r = await api('/api/musica/novedades'); }
  catch (e) { r = null; }
  if (!r || !r.ok) {
    cajas.forEach(id => {
      const c = $(id);
      if (c) c.innerHTML = `<p class="ayuda">${t('est.error')}</p>`;
    });
    return;
  }
  novedadesCargadas = r;

  const fila = (c, etiqueta) => `
    <div class="fila nov-fila" data-nov="${esc(etiqueta)}" data-id="${esc(c.id || '')}"
         data-res='${esc(JSON.stringify(c))}'>
      <img src="${portada(c)}" alt="" ${FALLA_CARATULA}>
      <div class="fila-info">
        <div class="fila-tit">${esc(c.titulo)}</div>
        <div class="fila-sub">${esc([c.artista, c.album].filter(Boolean).join(' · '))}</div>
      </div>
      <span class="fila-play">›</span>
    </div>`;

  const canc = $('nov-canciones');
  if (canc) {
    canc.innerHTML = r.canciones.length
      ? r.canciones.map(c => fila(c, 'canciones')).join('')
      : `<p class="ayuda">${t('nov.vacio')}</p>`;
  }
  const alb = $('nov-albumes');
  if (alb) {
    alb.innerHTML = r.albumes.length
      ? r.albumes.map(a => `
        <div class="tarjeta" data-album="${esc(a.album || a.titulo)}"
             data-artista-album="${esc(a.artista)}">
          <img src="${portada({ portada: a.portada })}" alt="" ${FALLA_CARATULA}>
          <div class="tarjeta-cuerpo">
            <div class="tarjeta-tit">${esc(a.titulo)}</div>
            <div class="tarjeta-sub">${esc(a.artista)}</div>
          </div>
        </div>`).join('')
      : `<p class="ayuda">${t('nov.vacio')}</p>`;
  }
  const art = $('nov-artistas');
  if (art) {
    art.innerHTML = r.artistas.length
      ? r.artistas.map(a => `
        <div class="fila nov-artista" data-artista-nom="${esc(a.artista)}">
          <img src="${portada({ portada: a.portada })}" alt="" ${FALLA_CARATULA}>
          <div class="fila-info">
            <div class="fila-tit">${esc(a.artista)}</div>
            <div class="fila-sub">${t('nov.verArtista')}</div>
          </div>
          <span class="fila-play">›</span>
        </div>`).join('')
      : `<p class="ayuda">${t('nov.vacio')}</p>`;
  }
  const gen = $('nov-generos');
  if (gen) {
    gen.innerHTML = r.generos.length
      ? r.generos.map(g => `
        <div class="panel">
          <div class="fila">
            <img src="${portada({ portada: g.portada })}" alt="" width="44" height="44" ${FALLA_CARATULA}>
            <div style="flex:1"><b>${esc(generoVisible(g.genero))}</b></div>
          </div>
          ${g.canciones.map(c => fila(c, 'genero:' + g.genero)).join('')}
        </div>`).join('')
      : `<p class="ayuda">${t('nov.vacio')}</p>`;
  }
  const com = $('nov-comunidad');
  if (com) {
    com.innerHTML = r.comunidad.length
      ? r.comunidad.map(c => fila(c, 'comunidad')).join('')
      : `<p class="ayuda">${t('nov.sinComunidad')}</p>`;
  }

  /* El radar de la semana y «nunca has oído a…» se piden aparte: el radar
     tarda un poco más (baraja con la semana) y no hace falta bloquear el
     resto de la pantalla esperándolo. */
  try {
    const rad = await api('/api/musica/radar');
    const cajaR = $('nov-radar');
    if (cajaR) {
      cajaR.innerHTML = (rad.ok && rad.canciones.length)
        ? rad.canciones.map(c => fila(c, 'radar')).join('')
        : `<p class="ayuda">${t('nov.sinRadar')}</p>`;
    }
  } catch (e) {
    const cajaR = $('nov-radar');
    if (cajaR) cajaR.innerHTML = `<p class="ayuda">${t('nov.sinRadar')}</p>`;
  }
  try {
    const nun = await api('/api/musica/descubrir-nunca');
    const cajaN = $('nov-nunca');
    if (cajaN) {
      cajaN.innerHTML = (nun.ok && nun.canciones.length)
        ? nun.canciones.map(c => fila(c, 'nunca')).join('')
        : `<p class="ayuda">${t('nov.sinNunca')}</p>`;
    }
  } catch (e) {
    const cajaN = $('nov-nunca');
    if (cajaN) cajaN.innerHTML = `<p class="ayuda">${t('nov.sinNunca')}</p>`;
  }
  enlazarNovedades();
}

/* Tocar una canción de Novedades: suena entera (el servidor ya la resolvió).
   Los artistas y los álbumes abren su ficha, como en el resto de la app. */
function enlazarNovedades() {
  const vista = document.querySelector('.vista[data-vista="novedades"]');
  if (!vista) return;
  vista.querySelectorAll('[data-res]').forEach(el => {
    el.onclick = () => {
      let c = null;
      try { c = JSON.parse(el.dataset.res); } catch (e) {}
      if (!c) return;
      const caja = el.closest('[id^="nov-"]');
      const lista = [...(caja ? caja.querySelectorAll('[data-res]') : [el])]
        .map(x => { try { return JSON.parse(x.dataset.res); } catch (e) { return null; } })
        .filter(Boolean);
      estado.cola = lista.length ? lista : [c];
      estado.indice = Math.max(0, estado.cola.indexOf(c));
      notifListaActual = t('nov.lista');
      sonarFicha(c);
    };
  });
  vista.querySelectorAll('[data-artista-nom]').forEach(el => {
    el.onclick = () => abrirArtista(el.dataset.artistaNom);
  });
  vista.querySelectorAll('[data-album]').forEach(el => {
    el.onclick = () => abrirAlbum(el.dataset.artistaAlbum || '',
                                 el.dataset.album);
  });
}

/* La vista se carga cuando se abre: los tops cambian cada día. */
const _irAoriginal = irA;
irA = function (v) {
  _irAoriginal(v);
  if (v === 'novedades') cargarNovedades();
  if (v === 'radios') radCargar();
  if (v === 'casa-radio') casaCargar();
  if (v === 'casa-muro') muroCargar();
  if (v === 'banda-sonora' && $('bs-anio') && !$('bs-buscar').onclick) {
    /* Los enganches se perdieron al mover el HTML: se vuelven a poner al
       entrar en la pantalla (Albert, 09/12/2026). */
    $('bs-buscar').onclick = bandaSonora;
    $('bs-anio').addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter') { ev.preventDefault(); bandaSonora(); }
    });
  }
  /* El dial se cierra al irse a otra pantalla: si no, se quedaba flotando
     encima de otra vista y con el reloj comiendo batería. */
  if (v !== 'radios' && typeof radDialCerrar === 'function'
      && $('rad-dial') && !$('rad-dial').hidden) radDialCerrar();
};

/* ================= PEGAR UN ENLACE (mejora 3) ================
 * Pegas un enlace y te salen las canciones que encajan. La primera se
 * enseña destacada y puedes decir «no es esta»: se pasa a la siguiente. Se
 * elige, no se acepta la primera coincidencia dudosa. */
const ENLACE = { cands: [], indice: 0 };

/* COMPARTIR HACIA SoundDS (Android, 24/12/2026): otra app comparte un
   enlace y SoundDS aparece en el menú. Llega como parámetros GET
   (share_target del manifiesto); aquí se extrae la primera dirección,
   se limpia la barra y se lee como si se hubiera pegado a mano.
   En iPhone no hay share target web: se pega el enlace en Buscar. */
let _compartidoHecho = false;
function enlaceCompartidoAlEntrar() {
  if (_compartidoHecho) return;
  let params;
  try { params = new URLSearchParams(location.search); } catch (e) { return; }
  const trozos = [params.get('compartido_url'), params.get('compartido_texto'),
                  params.get('compartido_titulo')].filter(Boolean).join(' ');
  if (!trozos) return;
  _compartidoHecho = true;
  try { history.replaceState(null, '', location.pathname); } catch (e) {}
  const m = trozos.match(/https?:\/\/[^\s]+/);
  if (!m) return;
  irA('buscar');
  const caja = $('enlace-url');
  if (caja) caja.value = m[0];
  enlaceBuscar();
}

async function enlaceBuscar() {
  if (!usuario) { aviso(t('err.sesion')); return; }
  const caja = $('enlace-url');
  const url = caja ? caja.value.trim() : '';
  if (!url) { aviso(t('enlace.falta'), true); return; }
  const destino = $('enlace-resultado');
  if (destino) destino.innerHTML = `<p class="ayuda">${esc(t('esc.cargando'))}</p>`;
  let r;
  try {
    r = await api('/api/enlace', { url: url });
  } catch (e) {
    r = null;
    /* El servidor contesta 415 cuando no sabe leer el enlace. */
    if (destino) destino.innerHTML = '';
  }
  if (!r || !r.ok) {
    aviso(r && r.error === 'enlace_no_legible'
      ? t('enlace.noLegible') : t('err.red'), true);
    if (destino) destino.innerHTML = '';
    return;
  }
  ENLACE.cands = r.canciones || [];
  ENLACE.indice = 0;
  enlacePintar(r.leido);
}

function enlacePintar(leido) {
  const caja = $('enlace-resultado');
  if (!caja) return;
  const total = ENLACE.cands.length;
  if (!total) {
    caja.innerHTML = `<div class="vacio">${esc(t('enlace.sinResultados'))}</div>`;
    return;
  }
  const c = ENLACE.cands[ENLACE.indice];
  const ri = ENLACE.indice + 1;
  let html = '';
  if (leido && leido.titulo) {
    html += `<p class="ayuda">${esc(t('enlace.leido')
      .replace('{artista}', leido.artista || '')
      .replace('{titulo}', leido.titulo))}</p>`;
  }
  html +=
    `<div class="panel">
       <p class="ayuda">${esc(t('enlace.candidato')
         .replace('{n}', String(ri)).replace('{total}', String(total)))}</p>
       <div class="fila">
         <img class="resumen-caratula" src="${portada(c)}" alt="" width="56" height="56"
              ${FALLA_CARATULA}>
         <div style="flex:1">
           <div class="fila-t">${esc(c.titulo)}</div>
           <div class="fila-s">${esc(c.artista || '')}</div>
         </div>
       </div>
       <div class="fila">
         <button class="ancho primario" id="enlace-esta"
                 data-i18n="enlace.esEsta">Sí, esta</button>
         <button class="ancho" id="enlace-guardar">${esc(t('enlace.guardar'))}</button>
         <button class="ancho" id="enlace-noesta"
                 data-i18n="enlace.noEsEsta">No es esta</button>
       </div>
     </div>
     <p class="ayuda">${esc(t('enlace.otraMas'))}</p>
     <div id="enlace-mas"></div>`;
  caja.innerHTML = html;

  const si = $('enlace-esta');
  if (si) si.onclick = () => { sonarFicha(c, {}); irA('escucha'); };
  const gu = $('enlace-guardar');
  if (gu) gu.onclick = async () => {
    gu.disabled = true;
    try {
      const r = await api('/api/guardar', { ficha: c });
      if (r && r.ok) {
        aviso(t('enlace.guardada'));
        if (typeof cargarBiblioteca === 'function') cargarBiblioteca();
      } else aviso(t('err.red'), true);
    } catch (e) { aviso(t('err.red'), true); }
    gu.disabled = false;
  };
  const no = $('enlace-noesta');
  if (no) no.onclick = () => {
    ENLACE.indice = Math.min(total - 1, ENLACE.indice + 1);
    enlacePintar(leido);
  };
  /* La lista completa, por si se ve mejor de un vistazo. */
  const mas = $('enlace-mas');
  if (mas) {
    mas.innerHTML = ENLACE.cands.map((x, i) =>
      `<div class="fila" style="padding:6px 0;border-bottom:1px solid var(--borde,#333)">
         <span style="flex:1"><strong>${esc(x.titulo)}</strong>
           <span class="fila-s"> · ${esc(x.artista || '')}</span></span>
         <button class="mini" data-enlace-elegir="${i}">▶</button>
       </div>`).join('');
    mas.querySelectorAll('[data-enlace-elegir]').forEach(b => {
      b.onclick = () => {
        const i = Number(b.dataset.enlaceElegir);
        sonarFicha(ENLACE.cands[i], {});
        irA('escucha');
      };
    });
  }
}

if ($('enlace-buscar')) $('enlace-buscar').onclick = enlaceBuscar;
document.addEventListener('DOMContentLoaded', () => {
  const b = $('enlace-buscar');
  if (b && !b.onclick) b.onclick = enlaceBuscar;
  const c = $('enlace-url');
  if (c) {
    c.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter') { ev.preventDefault(); enlaceBuscar(); }
    });
  }
});

/* ================= ¿QUÉ SUENA? (mejora 2) =================
 * Reconoce una canción entre las de TU biblioteca. Sin servicios externos ni
 * clave: se compara la huella del micrófono con las que se han ido guardando
 * de lo que se ha escuchado en este aparato.
 *
 * La huella de una canción se calcula cuando se escucha (aprovechando el audio
 * que ya se baja para otras cosas) y se guarda en IndexedDB: se hace una vez
 * por canción. */
let _reconHaciendo = false;

/* ================= DJ DE CASA =================
 * Ninguna app de música tiene esto: alguien te presenta la canción que va a
 * sonar. Se usa la voz del navegador (SpeechSynthesis), que es gratis, no
 * necesita clave y funciona en el móvil y en el ordenador.
 *
 * El DJ habla SOLO de lo que sabemos de verdad: título, artista y, si están
 * guardados, álbum y año. Si no se sabe, no lo dice: nunca inventa. */
const DJ = { activo: false, voz: null, yaPresentadas: {} };

function djVoces() {
  if (!window.speechSynthesis) return [];
  return window.speechSynthesis.getVoices() || [];
}

function djElegirVoz() {
  const voces = djVoces();
  if (!voces.length) return null;
  // 1) las voces en catalán o castellano, que es el idioma de la app
  const enIdioma = voces.filter(v => /^(ca|es)/.test(v.lang));
  // 2) NUNCA se prefieren las de `localService === false`: en el iPhone son
  //    las voces «mejoradas» que hay que descargar y speechSynthesis las
  //    ignora EN SILENCIO —con ellas el DJ no decía nada (Albert, 01/12/2026:
  //    «no muestra audio, ni el robótico horrible de antes»). Se prefiere la
  //    local de siempre, que al menos suena.
  const grupo = enIdioma.length ? enIdioma : voces;
  // 3) dentro del grupo, español peninsular antes del genérico
  return grupo.find(v => /^(es-ES|ca-ES)/.test(v.lang)) ||
         grupo.find(v => /^es/.test(v.lang)) ||
         grupo.find(v => /^ca/.test(v.lang)) ||
         grupo[0] || null;
}

/* Dice el texto con la voz del navegador (el título y el artista). */
function djDecir(texto) {
  if (!DJ.activo || !texto || !window.speechSynthesis) return;
  try {
    window.speechSynthesis.cancel();          // no se amontonan
    let u = new SpeechSynthesisUtterance(texto);
    u.voice = DJ.voz || djElegirVoz();
    /* Velocidad y tono más calmados: con 1,05 de velocidad la voz del
       navegador suena metida con prisa y más robótica. */
    u.rate = 0.95; u.pitch = 0.95;
    u.volume = 0.9;
    window.speechSynthesis.speak(u);
    /* Red de seguridad: si en 500 ms la voz no ha EMPEZADO (algunas voces
       del sistema, sobre todo en iOS, se aceptan y no suenan: el DJ se
       quedaba mudo sin ningún error), se reintenta con la voz por defecto
       del navegador, que siempre está. */
    const reintento = setTimeout(() => {
      try {
        if (!window.speechSynthesis.speaking && !window.speechSynthesis.pending) {
          window.speechSynthesis.cancel();
          let v = new SpeechSynthesisUtterance(texto);
          v.voice = null;                  // la del sistema, sin elegir ninguna
          v.rate = 0.95; v.pitch = 0.95; v.volume = 0.9;
          window.speechSynthesis.speak(v);
        }
      } catch (e) { /* si el navegador no puede hablar, no pasa nada */ }
    }, 500);
    u.onstart = () => clearTimeout(reintento);
    u.onerror = () => {
      clearTimeout(reintento);
      try {
        window.speechSynthesis.cancel();
        let v = new SpeechSynthesisUtterance(texto);
        v.voice = null; v.rate = 0.95; v.pitch = 0.95; v.volume = 0.9;
        window.speechSynthesis.speak(v);
      } catch (e) {}
    };
  } catch (e) { /* si el navegador no puede hablar, no pasa nada */ }
}

/* ---- Frases pregrabadas con voces reales (ElevenLabs, 4.3.1) ----
 * Los títulos son infinitos y no se pueden pregrabar, pero las frases de
 * presentación sí: suena una al azar (según idioma y voz elegida en
 * Ajustes) y DESPUÉS el título/artista con la voz del navegador. Si el
 * MP3 no está, falla o tarda más de 3,5 s, se sigue como siempre. */
let _djFrases = null;
let _djFrasesCargando = null;
let _djAudio = null;
let _djUltimaFrase = -1;

function djIdiomaActual() {
  const l = (document.documentElement.lang || '').toLowerCase();
  return l.indexOf('ca') === 0 ? 'ca' : 'es';
}

function djVozEfectiva() {
  let pref = 'auto';
  try { pref = localStorage.getItem('soundds.djVoz') || 'auto'; } catch (e) {}
  if (pref === 'sistema') return null;
  const lang = djIdiomaActual();
  const porIdioma = { ca: ['roger', 'eli'], es: ['bernardo', 'eli'] };
  if (porIdioma[lang].indexOf(pref) >= 0) return pref;
  return lang === 'ca' ? 'roger' : 'bernardo';
}

function djCargarFrases() {
  if (_djFrases) return Promise.resolve(_djFrases);
  if (!_djFrasesCargando) {
    _djFrasesCargando = fetch('audio/dj/frases.json', { credentials: 'same-origin' })
      .then(r => (r.ok ? r.json() : null))
      .then(j => { _djFrases = j; return j; })
      .catch(() => null);
  }
  return _djFrasesCargando;
}

function djFrasePrevia() {
  const voz = djVozEfectiva();
  if (!voz) return Promise.resolve(false);
  return djCargarFrases().then(man => {
    try {
      const lista = man && man[djIdiomaActual()] &&
        man[djIdiomaActual()][voz];
      if (!lista || !lista.length) return false;
      let i = Math.floor(Math.random() * lista.length);
      if (lista.length > 1 && i === _djUltimaFrase) {
        i = (i + 1) % lista.length;
      }
      _djUltimaFrase = i;
      if (_djAudio) { try { _djAudio.pause(); } catch (e) {} }
      _djAudio = new Audio('audio/dj/' + lista[i].archivo);
      return new Promise(resolver => {
        let hecho = false;
        const fin = (ok) => { if (!hecho) { hecho = true; resolver(ok); } };
        _djAudio.onended = () => fin(true);
        _djAudio.onerror = () => fin(false);
        setTimeout(() => {
          try { _djAudio.pause(); } catch (e) {}
          fin(false);
        }, 3500);
        const p = _djAudio.play();
        if (p && p.catch) p.catch(() => fin(false));
      });
    } catch (e) { return false; }
  }).catch(() => false);
}

function djHablar(texto) {
  if (!DJ.activo || !texto) return;
  /* Primero la frase con voz real; termine como termine (acaba, falla o
     tarda), después el título/artista con la voz del navegador. */
  djFrasePrevia().then(() => djDecir(texto)).catch(() => djDecir(texto));
}

/* Frases cortas de otros sitios (karaoke, juegos, sueño): misma mecánica
   que la de presentación — MP3 pregrabado y degradación limpia. */
function djPizarra(tipo, indice, alAcabar) {
  if (!DJ.activo) return;
  const voz = djVozEfectiva();
  if (!voz) { if (alAcabar) alAcabar(); return; }
  djCargarFrases().then(man => {
    try {
      const lista = man && man[tipo] && man[tipo][djIdiomaActual()] &&
        man[tipo][djIdiomaActual()][voz];
      if (!lista || !lista.length) { if (alAcabar) alAcabar(); return; }
      const f = lista[(indice - 1 + lista.length) % lista.length];
      if (_djAudio) { try { _djAudio.pause(); } catch (e) {} }
      _djAudio = new Audio('audio/dj/' + f.archivo);
      let hecho = false;
      const fin = () => { if (!hecho) { hecho = true; if (alAcabar) alAcabar(); } };
      _djAudio.onended = fin;
      _djAudio.onerror = fin;
      setTimeout(() => { try { _djAudio.pause(); } catch (e) {} fin(); }, 3500);
      const p = _djAudio.play();
      if (p && p.catch) p.catch(fin);
    } catch (e) { if (alAcabar) alAcabar(); }
  }).catch(() => { if (alAcabar) alAcabar(); });
}

/* Estado del karaoke → qué frase toca: se dice al CAMBIAR de estado y
   con racha >= 5 (no a cada nota, sería un agobio). */
let _karUltimaFrase = '';
function karaokeFraseEstado(e) {
  if (!DJ.activo || !e || !e.estado) return;
  const mapa = { perfecto: 1, bien: 2, regular: 3, desafinado: 4 };
  let indice = null;
  if (e.estado === 'bajo' || e.estado === 'alto') indice = 5;
  else if (mapa[e.estado] && e.racha > 0 && e.racha % 5 === 0) indice = 7;
  else if (mapa[e.estado] && e.estado !== _karUltimaFrase &&
           (e.estado === 'perfecto' || e.estado === 'desafinado')) {
    indice = mapa[e.estado];
  }
  _karUltimaFrase = e.estado || '';
  if (indice) djPizarra('kar', indice);
}

/* Los juegos avisan de la racha: 3 y 5 seguidas, no cada punto. */
let _juegoRachaDicha = 0;
function juegoFraseRacha(racha) {
  if (!DJ.activo) return;
  if (racha === 3 && _juegoRachaDicha < 3) { _juegoRachaDicha = 3; djPizarra('racha3', 1); }
  else if (racha >= 5 && _juegoRachaDicha < 5) { _juegoRachaDicha = 5; djPizarra('racha5', 1); }
  else if (racha === 0) _juegoRachaDicha = 0;
}

/* El texto que dice el DJ, con lo que sabemos de verdad. */
function djTextoPara(c) {
  if (!c) return '';
  const trozos = [];
  if (c.titulo) trozos.push(c.titulo);
  if (c.artista) trozos.push(t('dj.de').replace('{artista}', c.artista));
  if (c.album) trozos.push(t('dj.album').replace('{album}', c.album));
  const anio = (c.anadido || c.anio || '').slice(0, 4);
  if (/^\d{4}$/.test(anio) && anio !== '0000') {
    trozos.push(t('dj.delAnio').replace('{anio}', anio));
  }
  return trozos.join(', ');
}

/* Se presenta cada canción nueva, no la misma cien veces. */
function djPresentarSiToca(c) {
  if (!DJ.activo || !c || c.id === undefined) return;
  const clave = String(c.id);
  if (DJ.yaPresentadas[clave]) return;         // ya la ha presentado
  DJ.yaPresentadas[clave] = 1;
  if (Object.keys(DJ.yaPresentadas).length > 50) {
    DJ.yaPresentadas = {};                      // que no crezca sin límite
  }
  djHablar(djTextoPara(c));
}

function djConmutar() {
  DJ.activo = !DJ.activo;
  try { localStorage.setItem('soundds.dj', DJ.activo ? '1' : '0'); } catch (e) {}
  if (!DJ.activo && window.speechSynthesis) {
    try { window.speechSynthesis.cancel(); } catch (e) {}
  }
  if (!DJ.activo && _djAudio) {
    try { _djAudio.pause(); } catch (e) {}
  }
  aviso(DJ.activo ? t('dj.activado') : t('dj.desactivado'));
  /* Saludo según la hora, con su propia pizarra (sal): 1 buenos días
     (6-13), 2 buenas tardes (13-20), y la de sueño para la noche. */
  if (DJ.activo) {
    const h = new Date().getHours();
    djPizarra(h >= 6 && h < 13 ? 'sal' : (h >= 13 && h < 20 ? 'sal' : 'sue'),
              h >= 6 && h < 13 ? 1 : (h >= 13 && h < 20 ? 2 : 1));
  }
  /* Al encenderlo, presenta YA lo que está sonando: si no, el usuario cree
     que el botón no hace nada hasta que entre la siguiente canción. */
  if (DJ.activo && typeof cancionSonando === 'function') {
    const c = cancionSonando();
    if (c && c.id !== undefined) {
      delete DJ.yaPresentadas[String(c.id)];   // aunque la presentara ya antes
      djPresentarSiToca(c);
    }
  }
  return DJ.activo;
}

function djArrancar() {
  try {
    if (localStorage.getItem('soundds.dj') === '1') DJ.activo = true;
  } catch (e) {}
  DJ.voz = djElegirVoz();
  if (window.speechSynthesis) {
    // las voces llegan tarde en algunos navegadores
    window.speechSynthesis.onvoiceschanged = () => { DJ.voz = djElegirVoz(); };
  }
  djCargarFrases();   // calienta el manifiesto sin esperar a la primera canción
  const sel = document.getElementById('perfil-dj-voz');
  if (sel) {
    try { sel.value = localStorage.getItem('soundds.djVoz') || 'auto'; }
    catch (e) {}
    sel.onchange = () => {
      try { localStorage.setItem('soundds.djVoz', sel.value); } catch (e) {}
      aviso(t('djVoz.guardada'));
    };
  }
}
djArrancar();

/* ================= ¿QUÉ SUENA? (reconocimiento de verdad) =================
 * Se manda el audio al SERVIDOR y él lo reconoce entre las canciones del
 * catálogo de Shazam: no entre lo que ya has escuchado aquí. Por eso funciona
 * con cualquier canción que suene por la calle, la radio o el bar.
 *
 * En el iPhone el micrófono SÍ puede funcionar, tanto en Safari como en la
 * web app de la pantalla de inicio, pero el permiso es por sitio (Safari) o
 * por apertura (web app) y la sesión de audio de la canción puede bloquearlo
 * sin preguntar. Por eso se usa la misma escala probada del karaoke. Si aun
 * así iOS lo niega, queda la vía segura: grabar con Notas de Voz, guardarlo
 * en Archivos y elegirlo aquí. */

/* WAV de 16 bits, un canal y 16000 Hz: es EXACTAMENTE lo que el algoritmo
   de Shazam espera. Con 44100 la firma salía con los tiempos 2,7 veces
   mayores y no reconocía nada. */
const TASA_SHAZAM = 16000;

async function audioAWAV(trozos, tasa) {
  const ctx = new OfflineAudioContext(1, Math.ceil(trozos.length * TASA_SHAZAM / tasa),
                                      TASA_SHAZAM);
  const buf = ctx.createBuffer(1, trozos.length, tasa);
  buf.getChannelData(0).set(trozos);
  const fuente = ctx.createBufferSource();
  fuente.buffer = buf;
  fuente.connect(ctx.destination);
  fuente.start();
  const fuera = await ctx.startRendering();
  const d = fuera.getChannelData(0);
  // cabecera WAV mínima + los datos
  const bytes = new ArrayBuffer(44 + d.length * 2);
  const v = new DataView(bytes);
  const letra = (t, o) => { for (let i = 0; i < t.length; i++) v.setUint8(o + i, t.charCodeAt(i)); };
  letra('RIFF', 0); letra('WAVE', 8); letra('fmt ', 12); letra('data', 36);
  v.setUint32(4, 36 + d.length * 2, true);
  v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, TASA_SHAZAM, true); v.setUint32(28, TASA_SHAZAM * 2, true);
  v.setUint16(32, 2, true); v.setUint16(34, 16, true);
  v.setUint32(40, d.length * 2, true);
  for (let i = 0; i < d.length; i++) {
    const m = Math.max(-1, Math.min(1, d[i]));
    v.setInt16(44 + i * 2, m < 0 ? m * 0x8000 : m * 0x7FFF, true);
  }
  return bytes;
}

function aBase64(bytes) {
  const u = new Uint8Array(bytes);
  let bin = '';
  const porcion = 0x8000;
  for (let i = 0; i < u.length; i += porcion) {
    bin += String.fromCharCode.apply(null, u.subarray(i, i + porcion));
  }
  return btoa(bin);
}

/* Pide al servidor que reconozca y enseña el resultado. */
async function reconocerEnviar(bytes) {
  const caja = $('recon-resultado');
  if (caja) caja.innerHTML = `<p class="ayuda">${esc(t('recon.pensando'))}</p>`;
  let r;
  try {
    r = await api('/api/reconocer', { audio: aBase64(bytes) });
  } catch (e) { r = null; }
  if (caja) caja.innerHTML = '';
  if (!r || !r.ok) {
    aviso(r && r.error === 'no_reconocida'
      ? t('recon.noReconocida') : t('err.red'), true);
    return;
  }
  reconocerPintar(r.cancion, caja, r.para_sonar || []);
}

function reconocerPintar(cancion, caja, paraSonar) {
  const pct = cancion.confianza ? Math.round(100 * cancion.confianza) : 100;
  aviso(t('recon.encontrada').replace('{titulo}', cancion.titulo)
                           .replace('{artista}', cancion.artista || ''));
  if (!caja) return;
  const sonar = paraSonar && paraSonar.length ? paraSonar[0] : cancion;
  caja.innerHTML =
    `<div class="panel"><div class="fila">
       <img class="resumen-caratula" src="${portada(cancion)}" alt=""
            width="56" height="56" ${FALLA_CARATULA}>
       <div style="flex:1">
         <div class="fila-t">${esc(cancion.titulo)}</div>
         <div class="fila-s">${esc(cancion.artista || '')}</div>
       </div>
       <button class="mini" id="recon-abrir">${esc(t('recon.abrir'))}</button>
     </div></div>`;
  const b = $('recon-abrir');
  if (b) b.onclick = () => { sonarFicha(sonar, {}); irA('escucha'); };
}

/* --- por el micrófono: graba y manda --- */

/* El error tiene que decir QUÉ pasa y qué tocar. Antes todo caía en el
   mismo aviso («Ajustes → SoundDS → Micrófono»), que en una web app no es
   el camino: en Safari el permiso es del sitio (aA → Ajustes del sitio
   web) y en la app de la pantalla de inicio iOS lo vuelve a pedir en cada
   apertura, sin ajuste persistente que tocar. Foto de Albert, 25/12/2026. */
function reconTextoErrorMicro(error) {
  const nombre = (error && error.name) || error || '';
  if (nombre === 'NotReadableError' || nombre === 'TrackStartError') {
    return t('recon.microOcupado');
  }
  if (nombre === 'sinMicro') return t('recon.sinMicro');
  if (nombre === 'NotAllowedError' || nombre === 'permiso'
      || nombre === 'SecurityError') {
    if (reconEsIOS()) {
      return reconEsAppInstalada()
        ? t('recon.permisoIOSApp') : t('recon.permisoIOSSafari');
    }
    if (/Android/.test(navigator.userAgent)) return t('recon.permisoAndroid');
    return t('recon.permisoNegado');
  }
  return t('recon.microError').replace('{n}', nombre || 'Error');
}

function reconMostrarErrorMicro(error) {
  const texto = reconTextoErrorMicro(error);
  const caja = $('recon-resultado');
  /* Dentro del panel, no solo un aviso de 3 segundos: las instrucciones
     tienen que poder leerse con calma y la alternativa queda a la vista. */
  if (caja) {
    caja.innerHTML = `<p class="ayuda" role="alert">${esc(texto)}</p>`
      + `<p class="ayuda">${esc(t('recon.alternativa'))}</p>`;
  }
  aviso(texto, true);
}

async function reconocerAhora() {
  if (_reconHaciendo) return;
  if (window.KaraokePuntos && KaraokePuntos.activo()) {
    reconMostrarErrorMicro('NotReadableError');
    return;
  }
  _reconHaciendo = true;
  const caja = $('recon-resultado');
  if (caja) caja.innerHTML = `<p class="ayuda">${esc(t('recon.escuchando'))}</p>`;

  /* La canción propia se pausa: si no, el micro la oye a ella y no lo de
     fuera; y en iOS su sesión de reproducción hace que Safari deniegue el
     micro sin preguntar (InvalidStateError, el mismo caso del karaoke).
     Si el permiso falla, la canción vuelve; si se graba, queda en pausa. */
  const estabaSonando = !!audio && !audio.paused;
  let grabado = false;
  let ctx = null;
  _micPidiendo = true;
  _ultimoReintentoRed = Date.now();
  if (estabaSonando) {
    _quiereSonar = false;
    try { pausaNuestra(); } catch (e) {}
  }
  try {
    if (audioCtx && audioCtx.state === 'running') {
      try { await audioCtx.suspend(); } catch (e) {}
    }
    /* La MISMA escala que el karaoke: sesión play-and-record, ajustes
       finos y luego audio a secas, spoken-audio si existe, y reintento
       tras suspender el contexto de la canción. Nada de getUserMedia
       directo: era el que fallaba en la foto de Albert. */
    const rMicro = (window.KaraokePuntos && KaraokePuntos.pedirMicro)
      ? await KaraokePuntos.pedirMicro(audioCtx)
      : { ok: false, error: 'sinMicro' };
    _micPidiendo = false;
    _ultimoReintentoRed = Date.now();
    if (!rMicro.ok) throw { name: rMicro.error || 'permiso' };
    const flujo = rMicro.flujo;
    if (!flujo) throw { name: 'sinMicro' };

    ctx = new (window.AudioContext || window.webkitAudioContext)();
    /* En iOS el contexto puede nacer suspendido tras el permiso: sin
       correr, el procesador no entrega muestras y se mandaría silencio. */
    const t0 = Date.now();
    while (ctx.state !== 'running' && ctx.state !== 'closed'
           && Date.now() - t0 < 1000) {
      try { await ctx.resume(); } catch (e) {}
      if (ctx.state === 'running') break;
      await new Promise(res => setTimeout(res, 50));
    }
    if (ctx.state !== 'running') throw { name: 'InvalidStateError' };

    const src = ctx.createMediaStreamSource(flujo);
    const trozos = [];
    let pico = 0;
    const proc = ctx.createScriptProcessor(4096, 1, 1);
    proc.onaudioprocess = (e) => {
      const datos = e.inputBuffer.getChannelData(0);
      trozos.push(new Float32Array(datos));
      for (let i = 0; i < datos.length; i += 16) {
        const a = Math.abs(datos[i]);
        if (a > pico) pico = a;
      }
    };
    /* Ganancia cero: el procesador tiene que llegar a la salida para que
       iOS entregue muestras, pero el micro NO debe sonar por el altavoz. */
    const silencio = ctx.createGain();
    silencio.gain.value = 0;
    src.connect(proc);
    proc.connect(silencio);
    silencio.connect(ctx.destination);
    await new Promise(res => setTimeout(res, 9000));
    try { src.disconnect(); proc.disconnect(); silencio.disconnect(); } catch (e) {}

    const total = trozos.reduce((n, x) => n + x.length, 0);
    /* Sin muestras o con silencio digital no se manda nada: sería un
       «no la reconozco» mentiroso cuando el fallo es del micrófono. */
    if (total < ctx.sampleRate * 6 || pico < 0.0005) {
      throw { name: 'InvalidStateError' };
    }
    const junto = new Float32Array(total);
    let off = 0;
    trozos.forEach(x => { junto.set(x, off); off += x.length; });
    const bytes = await audioAWAV(junto, ctx.sampleRate);
    grabado = true;
    await reconocerEnviar(bytes);
  } catch (e) {
    reconMostrarErrorMicro(e);
  } finally {
    _micPidiendo = false;
    _ultimoReintentoRed = Date.now();
    if (window.KaraokePuntos && KaraokePuntos.soltarMicro) {
      KaraokePuntos.soltarMicro();
    }
    try {
      if (navigator.audioSession) navigator.audioSession.type = 'playback';
    } catch (e) {}
    if (ctx) { try { await ctx.close(); } catch (e) {} }
    if (audioCtx && audioCtx.state === 'suspended') {
      try { audioCtx.resume().catch(() => {}); } catch (e) {}
    }
    if (estabaSonando && !grabado) {
      _quiereSonar = true;
      try { await player.resume(); } catch (e) {}
    }
    _reconHaciendo = false;
  }
}

/* --- desde un archivo: la vía segura si iOS niega el micro --- */
async function reconocerFichero(fichero) {
  if (_reconHaciendo) return;
  _reconHaciendo = true;
  const caja = $('recon-resultado');
  if (caja) caja.innerHTML = `<p class="ayuda">${esc(t('recon.analizando'))}</p>`;
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const buf = await ctx.decodeAudioData(await fichero.arrayBuffer());
    /* Una grabación corta de Notas de Voz se manda ENTERA: quien la ha
       hecho ya ha grabado justo lo que suena, y recortarle un cuarto la
       dejaba por debajo de los 6 s que el servidor exige. En un archivo
       largo no se coge el principio (intro/silencio: comprobado con un
       vídeo de YouTube); se empieza por un cuarto del audio. */
    const tasa = buf.sampleRate;
    const largo = Math.floor(tasa * 12);
    const desde = buf.length <= tasa * 15
      ? 0 : Math.floor(buf.length * 0.25);
    const hasta = Math.min(buf.length, desde + largo);
    const trozo = buf.getChannelData(0).slice(desde, hasta);
    const bytes = await audioAWAV(trozo, tasa);
    await reconocerEnviar(bytes);
  } catch (e) {
    if (caja) caja.innerHTML = '';
    aviso(t('recon.noLeoAudio'), true);
  } finally {
    _reconHaciendo = false;
  }
}

if ($('recon-escuchar')) $('recon-escuchar').onclick = reconocerAhora;
if ($('recon-escoger')) $('recon-escoger').onclick = () => $('recon-fichero').click();
const _reconInput = $('recon-fichero');
if (_reconInput) _reconInput.onchange = () => {
  if (_reconInput.files && _reconInput.files[0]) reconocerFichero(_reconInput.files[0]);
  _reconInput.value = '';        /* así se puede elegir el mismo otra vez */
};

/* La huella de la canción que suena, una vez, en cuanto se ha oído un rato.
   Se hace en segundo plano: si falla, no pasa nada. */
var _reconGuardando = false;

function reconEsIOS() {
  return /iPod|iPhone|iPad/.test(navigator.userAgent)
         || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
}

/* ¿Está corriendo como app de la pantalla de inicio? El micro puede
   funcionar igual, pero iOS pide el permiso en cada apertura y no hay un
   ajuste del sitio que tocar: el mensaje de error cambia según esto. */
function reconEsAppInstalada() {
  if (!reconEsIOS()) return false;
  if (navigator.standalone === true) return true;
  try {
    return !!(window.matchMedia &&
              window.matchMedia('(display-mode: standalone)').matches);
  } catch (e) { return false; }
}


/* Al abrir la Configuración, el desplegable muestra lo que hay guardado. Esto
   se hacía con un «envoltorio» sobre el onclick original, y más abajo había
   OTRA asignación a btn-perfil que pisaba el envoltorio: los desplegables no
   se rellenaban nunca. Ahora hay UNA sola función para todo (va justo debajo). */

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
  vigiaParar();
  notifQuitar();
  try { player.pause(); } catch (e) {}
  try { pausaNuestra(); } catch (e) {}
  audio.removeAttribute('src');
  audio.load();
  mostrarAcceso();
};
/* Una sola función para abrir Config: rellena los desplegables con lo guardado,
   pinta las listas y los consentimientos. */
$('btn-perfil').onclick = async () => {
  $('config').hidden = false;
  const bloqueo = $('perfil-bloqueo');
  if (bloqueo && usuario && usuario.pref && usuario.pref.bloqueo) {
    bloqueo.value = usuario.pref.bloqueo;
  }
  const notif = $('perfil-notif');
  if (notif) {
    notif.value = (usuario.pref && usuario.pref.notif) || 'auto';
  }
  await pintarConfigListas();
  pintarConsentimientos();
  /* Los temas se pintan al abrir: si no, la caja se queda vacía hasta que
     se toque algo. */
  temasPintar();
  temasBotonesPintar();
};

/* ============ IMPORTAR UNA LISTA ENTERA A UNA LISTA ============
 * Pegar un enlace, ver cuántas canciones entrarían, confirmar, y seguimiento
 * del progreso canción por canción. */
let impListaTanda = null;      // {lista, origen, datos, total, desde, anadidas, fallidas}

function abrirImportarListas() {
  /* Se abre el importador desde la pantalla de listas: todavía no hay lista
     elegida. Tras leer el enlace se pregunta si crear una nueva o añadirla a
     una que ya exista (nunca se decide en silencio). */
  impListaTanda = { lista: null, origen: 'deezer', datos: '', total: 0,
                    desde: 0, anadidas: 0, fallidas: 0, noLista: [],
                    sinDestino: true };
  $('imp-lista-datos').value = '';
  $('imp-lista-info').textContent = '';
  $('imp-lista-confirmar').hidden = true;
  $('imp-lista-progreso').hidden = true;
  $('imp-lista-destino').hidden = true;
  $('imp-lista').hidden = false;
}

async function _destinosDisponibles() {
  const r = await api('/api/listas').catch(() => ({ listas: [] }));
  return (r.listas || []).filter(l => l.usuario_id === (usuario && usuario.id));
}

function abrirImportarALista(lid) {
  impListaTanda = { lista: lid, origen: 'deezer', datos: '', total: 0,
                    desde: 0, anadidas: 0, fallidas: 0, noLista: [] };
  $('imp-lista-datos').value = '';
  $('imp-lista-info').textContent = '';
  $('imp-lista-confirmar').hidden = true;
  $('imp-lista-progreso').hidden = true;
  $('imp-lista').hidden = false;
}

$('imp-lista-cerrar').onclick = () => { $('imp-lista').hidden = true; };


/* ============ IMPORTAR: ARCHIVO DEL DISPOSITIVO Y COINCIDENCIAS ============
 * Dos piezas que faltaban en la importación de listas:
 *   1) elegir un fichero del aparato (.m3u, .m3u8, .txt) y leerlo AQUÍ, sin
 *      rutas internas ni servidores de por medio: el contenido acaba en el
 *      mismo formulario que el texto pegado, así el flujo es el de siempre;
 *   2) cuando una canción tiene varias coincidencias buenas, la persona
 *      ELIGE cuál es (o dice que ninguna) antes de guardar nada. */

const IMPL_MAX_BYTES = 1000000;   // el mismo límite que pone el servidor

function _imp_origen_por_extension(nombre) {
  const n = (nombre || '').toLowerCase();
  if (n.endsWith('.m3u') || n.endsWith('.m3u8')) return 'm3u';
  return 'texto';                  // .txt, .csv y el resto: una por línea
}

/* Lee el fichero en el propio aparato y rellena el formulario de importar. */
async function impListaArchivoElegido(input) {
  const info = $('imp-lista-archivo-info');
  const f = input.files && input.files[0];
  if (!f) { info.hidden = true; return; }
  info.hidden = false;
  if (f.size > IMPL_MAX_BYTES) {
    info.textContent = t('impLista.archivoGrande');
    return;
  }
  info.textContent = t('impLista.archivoLeyendo');
  let texto;
  try { texto = await f.text(); }
  catch (e) { info.textContent = t('impLista.archivoError'); return; }
  // M3U8 va en UTF-8 y puede traer BOM: se quita para que la primera línea
  // del fichero no arrastre caracteres invisibles.
  texto = (texto || '').replace(/^\uFEFF/, '');
  $('imp-lista-datos').value = texto;
  $('imp-lista-origen').value = _imp_origen_por_extension(f.name);
  info.textContent = t('impLista.archivoLeido') + ' ' + f.name;
  await impListaLeer();            // cuenta cuántas canciones entrarían
}

/* Lee el origen pegado o el del archivo y dice cuántas canciones hay. */
async function impListaLeer() {
  const origen = $('imp-lista-origen').value;
  const datos = $('imp-lista-datos').value.trim();
  if (!datos) { $('imp-lista-info').textContent = t('impLista.pegaAlgo'); return; }
  $('imp-lista-info').textContent = t('buscar.buscando');
  $('imp-lista-confirmar').hidden = true;
  $('imp-lista-resumen').hidden = true;
  $('imp-lista-nueva-fila').hidden = true;
  let r;
  try {
    if (impListaTanda.sinDestino) {
      // Sin lista elegida: la vista previa se pide a /api/importar (no hace
      // falta destino para saber cuántas canciones trae el enlace).
      r = await api('/api/importar', { origen: origen, datos: datos });
      if (r && r.ok && !r.canciones && r.total === undefined) r = null;
    } else {
      r = await api('/api/importar-a-lista',
        { lista: impListaTanda.lista, origen: origen, datos: datos });
    }
  } catch (e) { $('imp-lista-info').textContent = t('err.red'); return; }
  if (!r.ok) {
    // el servidor manda «clave» cuando el fallo es de límite o de traducción:
    // se traduce (así el motivo de Apple Music, Amazon o Tidal sale en
    // español y en catalán, sin texto cableado en inglés)
    $('imp-lista-info').textContent = (r.clave ? t(r.clave) : '')
      || r.error || t('importar.nada');
    return;
  }
  impListaTanda.origen = origen;
  impListaTanda.datos = datos;
  impListaTanda.total = r.total;
  impListaTanda.prevista = (r.canciones || []).slice(0, 15);
  impListaTanda.desde = 0;
  impListaTanda.anadidas = 0;
  impListaTanda.fallidas = 0;
  impListaTanda.confirmadas = 0;     // las que eligió la persona a mano
  impListaTanda.soloOficial = 0;
  impListaTanda.plataforma = r.plataforma || origen;
  impListaTanda.nombreOrigen = r.nombre || '';
  impListaTanda.aviso = r.aviso || '';
  impListaTanda.pendientes = [];     // entradas que no identificó el motor
  const entradas = (r.canciones || []).slice(0, 200);
  entradas.forEach(c => {
    if (c.pendiente) {
      // No identificada: se guarda con su original y se puede resolver ahora.
      const k = 'e' + impListaTanda.pendientes.length;
      impListaTanda.pendientes.push({
        original: c.original || c.titulo || '',
        motivo: c.motivo || '',
        interpretacion: c.interpretacion || '',
        alternativas: c.alternativas || [],
        key: k, idx: c._indice
      });
    }
  });
  const nIdentificadas = entradas.filter(c => !c.pendiente && !c.invalido).length;
  const nInvalidas = entradas.filter(c => c.invalido).length;
  const nombres = entradas.filter(c => !c.pendiente && !c.invalido)
    .slice(0, 3).map(c =>
    (c.titulo || '') + (c.artista ? ' — ' + c.artista : '')).join('\n');
  let texto = esc(t('impLista.encontradas') + ' ' + r.total)
    + (nombres ? '\n' + esc(nombres) : '');
  if (r.nombre) texto = esc(r.nombre) + '\n' + texto;
  if (r.aviso) texto += '\n' + esc(t(r.aviso));
  $('imp-lista-info').textContent = texto;
  // Resumen honesto: identificadas / inválidas / pendientes con ajuste manual.
  $('imp-lista-pendientes').hidden = !impListaTanda.pendientes.length;
  $('imp-lista-pendientes').textContent =
    t('impLista.pendientesAqui') + impListaTanda.pendientes.length;
  if (nInvalidas) {
    $('imp-lista-info').textContent += '\n' + t('impLista.noInventadas',
      { n: nInvalidas }) ;
  }
  if (impListaTanda.pendientes.length) {
    $('imp-lista-nueva-fila').hidden = false; // visibles junto con las pendientes
  }
  // Con nombre de la plataforma se ofrece crear una lista nueva con ese
  // mismo nombre (por omisión, que es lo que pide el encargo).
  $('imp-lista-nueva-fila').hidden = !r.nombre;
  if (impListaTanda.sinDestino) {
    // Se pregunta EXPLÍCITAMENTE dónde van las canciones.
    if (!impListaTanda.total) {
      /* Cero canciones (una lista de emisoras de radio, por ejemplo): se dice
         claro y se QUITA todo lo de añadir, incluido el destino de la lectura
         anterior: no habría nada que guardar. */
      $('imp-lista-info').textContent = t('importar.sinCanciones');
      $('imp-lista-confirmar').hidden = true;
      $('imp-lista-previa').hidden = true;
      $('imp-lista-nueva-fila').hidden = true;
      $('imp-lista-pendientes').hidden = true;
      $('imp-lista-destino-caja').hidden = true;
      $('imp-lista-destino').hidden = true;
      return;
    }
    $('imp-lista-confirmar').hidden = false;   // visibles desde ya
    _pedirDestinoImportacion();
    return;
  }
  $('imp-lista-confirmar').hidden = !!impListaTanda.total ? false : true;
}

/* Después de leer un enlace sin lista abierta: ¿la creamos nueva o la metemos
   en una que ya tengas? La gente lo elige, no se decide por ella. */
async function _pedirDestinoImportacion() {
  /* Los botones PRIMERO: si la consulta de las listas tarda o falla, la
     persona ya ve «Sí, añadirlas» y puede seguir. Antes se mostraban al
     final y cualquier problema los dejaba escondidos. */
  $('imp-lista-confirmar').hidden = false;
  const sel = $('imp-lista-destino');
  if (!sel) return;
  const mias = await _destinosDisponibles();
  sel.innerHTML =
    `<option value="__nueva__" selected>${esc(t('impLista.destinoNueva'))}</option>` +
    mias.map(l => `<option value="${l.id}">${esc(l.nombre)}</option>`).join('');
  sel.hidden = false;
  $('imp-lista-destino-caja').hidden = false;
  // Se ven las canciones ANTES de decidir: es lo que pide el encargo
  // («no me muestra nada»). Como máximo 15, con su original completo.
  const previa = $('imp-lista-previa');
  if (previa) {
    const entradas = impListaTanda.prevista || [];
    previa.hidden = false;
    previa.innerHTML = entradas.length
      ? `<strong>${t('impLista.previaTitulo')} (${entradas.length}):</strong>` +
        entradas.map(c => `<div class="imp-lista-previa-fila">${esc(c.titulo || c.original || '')}` +
          (c.artista ? ` — ${esc(c.artista)}` : '') + '</div>').join('')
      : '';
  }
  const info = $('imp-lista-info');
  info.textContent = t('impLista.eligeDestino');
  // El botón grande se queda donde estaba, bien visible.
  $('imp-lista-confirmar').hidden = false;
  const si = $('imp-lista-si');
  if (si) si.focus();
}

/* Al pulsar «Sí, añadirlas»: si se pidió destino, se usa el elegido. */
function _destinoElegido() {
  if (!impListaTanda || !impListaTanda.sinDestino) return null;
  const sel = $('imp-lista-destino');
  if (!sel || sel.hidden) return null;
  return sel.value;
}

/* Ventana de coincidencias ambiguas.
   Devuelve {elegidas, descartadas} con lo que la persona ha escogido, o null
   si cancela (entonces la importación se para sin guardar nada más). */
function pedirEleccionAmbiguas(ambiguas) {
  return new Promise((resolver) => {
    const caja = $('imp-ambiguos-lista');
    /* Una duda puede tener VARIAS opciones buenas: se pueden marcar varias a
       la vez (o ninguna). Manda la persona, no el programa. */
    const elegidas = {};          /* {entrada: [{fuente, id_externo}, …]} */
    const descartadas = [];
    const alternativasDe = (k) => {
      const a = ambiguas.find(x => String(x.entrada) === String(k));
      return (a && a.alternativas) || [];
    };
    const quitarMarca = (b) => {
      b.classList.remove('elegida');
      b.setAttribute('aria-pressed', 'false');
    };
    caja.innerHTML = ambiguas.map(a => {
      const nombre = esc((a.titulo || '') +
        (a.artista ? ' — ' + a.artista : ''));
      const alts = (a.alternativas || []).map((alt, j) =>
        '<button type="button" class="mini amb-alt" data-k="' + a.entrada +
        '" data-j="' + j + '" aria-pressed="false">' +
        esc((alt.titulo || '') + (alt.artista ? ' — ' + alt.artista : '')) +
        '</button>').join('');
      return '<div class="amb-entrada"><p class="amb-nombre">' + nombre +
        '</p><div class="amb-alternativas">' + alts +
        '<button type="button" class="mini amb-ninguna" data-k="' + a.entrada +
        '" aria-pressed="false">' + esc(t('impLista.ambNinguna')) +
        '</button></div></div>';
    }).join('');
    caja.querySelectorAll('.amb-alt').forEach(b => {
      b.onclick = () => {
        const k = String(b.dataset.k);
        const alt = alternativasDe(k)[+b.dataset.j];
        if (!alt) return;
        const lista = elegidas[k] || [];
        const clave = String(alt.id_externo);
        const ya = lista.findIndex(x => String(x.id_externo) === clave);
        if (ya >= 0) { lista.splice(ya, 1); quitarMarca(b); }
        else {
          lista.push({ fuente: alt.fuente, id_externo: alt.id_externo });
          b.classList.add('elegida');
          b.setAttribute('aria-pressed', 'true');
        }
        if (lista.length) {
          elegidas[k] = lista;
          /* Si elige algo, esa duda ya no está «descartada». */
          const i = descartadas.indexOf(k);
          if (i >= 0) descartadas.splice(i, 1);
          const ninguna = caja.querySelector('.amb-ninguna[data-k="' + k + '"]');
          if (ninguna) quitarMarca(ninguna);
        } else {
          delete elegidas[k];
        }
      };
    });
    caja.querySelectorAll('.amb-ninguna').forEach(b => {
      b.onclick = () => {
        const k = String(b.dataset.k);
        if (b.classList.contains('elegida')) { quitarMarca(b); return; }
        /* «Ninguna de estas»: se quita cualquier elección de esa duda. */
        delete elegidas[k];
        caja.querySelectorAll('.amb-alt[data-k="' + k + '"]').forEach(quitarMarca);
        descartadas.push(k);
        b.classList.add('elegida');
        b.setAttribute('aria-pressed', 'true');
      };
    });
    $('imp-ambiguos-si').onclick = () => {
      $('imp-lista-ambiguos').hidden = true;
      resolver({ elegidas: elegidas, descartadas: descartadas });
    };
    $('imp-ambiguos-no').onclick = () => {
      $('imp-lista-ambiguos').hidden = true;
      resolver(null);
    };
    $('imp-lista-ambiguos').hidden = false;
  });
}

/* Para poder probarla desde la consola del navegador. Con guarda: en las
   pruebas de Node no existe `window` y el fichero entero dejaba de cargar. */
if (typeof window !== 'undefined') {
  window.pedirEleccionAmbiguas = pedirEleccionAmbiguas;
}

$('imp-lista-buscar').onclick = impListaLeer;
$('imp-lista-archivo').onchange = (ev) => impListaArchivoElegido(ev.target);

$('imp-lista-no').onclick = () => {
  $('imp-lista-confirmar').hidden = true;
  $('imp-lista-info').textContent = t('impLista.noAnadido');
};

$('imp-lista-si').onclick = async () => {
  const p = $('imp-lista-progreso');
  /* La pantalla se mantiene encendida MIENTRAS dura la importación: si el
     iPhone se bloqueaba, la pestaña se congelaba y la lista se paraba. */
  pantallaDespierta();
  if (!('wakeLock' in navigator) && !pantallaDespierta.avisado) {
    pantallaDespierta.avisado = true;
    aviso(t('wake.noApoyo'));
  }
  try {
  $('imp-lista-confirmar').hidden = true;
  p.hidden = false;
  const T = impListaTanda;
  p.textContent = '0 / ' + T.total + '…';
  // Si la plataforma trae nombre y está marcada la casilla, se crea una
  // lista NUEVA con ese mismo nombre (es lo que pide el encargo: la lista
  // de SoundDS se llama como la de origen). Si no, se importa a la lista
  // abierta, como siempre.
  const destino = _destinoElegido();
  if (destino === '__nueva__') {
    // crear una lista nueva con el nombre de la plataforma (o uno puesto a mano)
    let nombre = T.nombreOrigen || '';
    if (!nombre) {
      nombre = (await pedirNombre(t('impLista.nombreNueva'), '')) || '';
      if (!nombre) { p.textContent = t('impLista.pegaAlgo'); return; }
    }
    /* El nombre de una lista de otra plataforma puede ser largo (65 letras,
       pasa con las de Spotify): se recorta aquí para que lo que se avisa sea
       lo que se crea, y no llegue al servidor para nada (03/12/2026). */
    if (nombre.length > 60) nombre = nombre.slice(0, 60).trim();
    let nl;
    try { nl = await api('/api/listas', { nombre: nombre }); }
    catch (e) { p.textContent = t('err.red'); return; }
    if (!nl.ok || !nl.lista) { p.textContent = (nl && nl.error) || t('err.red'); return; }
    T.lista = nl.lista.id;
    T.listaNueva = nl.lista.nombre;
  } else if (destino) {
    T.lista = destino;                 // una lista que ya tenía
  }
  // «destino» manda: si se eligió a mano (lista nueva o una existente), eso
  // es lo que se usa. La casilla vieja solo cuenta cuando se importó desde
  // dentro de una lista ya abierta.
  let crearNueva = destino === '__nueva__';
  if (destino === null) {
    crearNueva = $('imp-lista-nueva-fila').hidden === false
                 && $('imp-lista-nueva').checked;
  }
  if (crearNueva && T.nombreOrigen && !(destino === '__nueva__')) {
    let nl;
    try {
      nl = await api('/api/listas', { nombre: T.nombreOrigen });
    } catch (e) { p.textContent = t('err.red'); return; }
    if (!nl.ok || !nl.lista) {
      p.textContent = (nl && nl.error) || t('err.red');
      return;
    }
    T.lista = nl.lista.id;
    T.listaNueva = nl.lista.nombre;
  }
  if (!T.lista) { p.textContent = t('impLista.eligeDestino'); return; }
  // Se añade por tandas: cada petición identifica unas pocas canciones, así
  // la interfaz va mostrando el avance y nada se queda colgado. Si una tanda
  // trae canciones con VARIAS coincidencias buenas, se para y se pregunta a
  // la persona cuál es la correcta (o «ninguna»): no se elige en silencio.
  let elegidas = {}, descartadas = [], reintento = false;
  let dudas = [];          // las que tienen varias coincidencias: al final
  let rondas = 0;
  while (T.desde < T.total) {
    let r;
    try {
      r = await api('/api/importar-a-lista',
        { lista: T.lista, origen: T.origen, datos: T.datos,
          confirmar: true, desde: T.desde, cuantas: 25,
          elegidas: elegidas, descartadas: descartadas });
    } catch (e) { p.textContent = t('err.red'); return; }
    if (!r.ok) {
      p.textContent = (r.clave ? t(r.clave) : '') || r.error || t('err.red');
      return;
    }
    // Progreso de verdad, tanda a tanda: sin esto la ventana se quedaba en
    // «0 / 100…» minutos y parecía que no hacía nada.
    p.textContent = (r.procesadas || T.desde) + ' / ' + T.total +
                    '… (' + (T.anadidas + (r.anadidas || 0)) + ')';
    // con la tanda resuelta de una vez, «anadidas» ya es el número real de
    // canciones que han entrado en la lista en esta tanda
    T.anadidas += (r.anadidas || 0);
    T.fallidas += (r.noEncontradas || []).length;
    /* Las que no se encontraron se guardan TAMBIÉN con su nombre: al final se
       listan con un botón para buscar cada una a mano (Albert, 04/12/2026:
       «algunas se quedan sin identificar y no se ve cuáles»). */
    if (!T.noLista) T.noLista = [];
    for (const x of (r.noEncontradas || [])) {
      const clave = (x.titulo || '') + '\u0001' + (x.artista || '');
      if (!T.noLista.some(y => (y.titulo || '') + '\u0001' + (y.artista || '') === clave)) {
        T.noLista.push({ titulo: x.titulo || '', artista: x.artista || '' });
      }
    }
    T.confirmadas += Object.keys(elegidas).length;  // elegidas a mano
    /* Las dudas que el sistema ha resuelto solo por llevar «vídeo oficial»
       en el nombre: se cuentan para poder decirlo al terminar. */
    T.soloOficial += (r.soloOficial || 0);
    elegidas = {}; descartadas = [];
    /* Canciones con VARIAS coincidencias buenas: la tanda SIGUE IGUAL. Las
       que estaban claras ya se han guardado (el servidor no espera) y las
       dudas se van reuniendo para preguntarlas TODAS al final.

       Antes pasaba al revés: una sola duda paraba la tanda, se descartaban
       las 24 que había alrededor y la cuenta se quedaba en 0. De una lista de
       132 canciones se acababan guardando 24. */
    if (r.ambiguas && r.ambiguas.length) {
      for (const a of r.ambiguas) {
        a.tanda = T.desde;          // para poder re-pasar solo esa tanda
        dudas.push(a);
      }
    }
    T.desde = r.procesadas || T.desde;   // la tanda avanza SIEMPRE
    reintento = false;
    p.textContent = T.desde + ' / ' + T.total + ' · '
      + t('impLista.anadidasAhora') + ' ' + T.anadidas
      + (T.fallidas ? ' · ' + t('impLista.sinEncontrar') + ' ' + T.fallidas : '');
  }
  /* ---- las dudas, TODAS al final ----
     Ya no se pregunta en medio: se termina de leer la lista y después se
     resuelven de una vez, agrupadas por tanda. */
  while (dudas.length) {
    const grupo = dudas.filter(a => a.tanda === dudas[0].tanda);
    p.textContent = t('impLista.resolviendoDudas')
      .replace('{n}', String(dudas.length));
    const elec = await pedirEleccionAmbiguas(grupo);
    if (!elec) { p.textContent = t('impLista.cancelado'); return; }
    const r2 = await api('/api/importar-a-lista', {
      lista: T.lista, origen: T.origen, datos: T.datos, confirmar: true,
      desde: grupo[0].tanda, cuantas: T.tanda, descartadas: [],
      elegidas: elec.elegidas, soloElegidas: true
    }).catch(() => null);
    if (r2 && r2.ok) {
      T.anadidas += (r2.anadidas || 0);
      T.resueltas += (r2.anadidas || 0);
    }
    dudas = dudas.filter(a => a.tanda !== grupo[0].tanda);
  }

  /* Fin de verdad: se dice cuántas canciones entraron de cuántas, se cierra
     la ventana de importar y se vuelve a la pantalla de antes. Si no, la
     ventana se quedaba abierta y no se sabía si había terminado. */
  const total = T.total || 0;
  const mensaje = t('impLista.listaCargada')
    .replace('{n}', String(T.anadidas))
    .replace('{t}', String(total));
  aviso(mensaje);
  pintarResumenImportacion(T);
  if (listaAbierta === T.lista) await abrirLista(T.lista);
  pintarListas();
  /* El resumen SE QUEDA en pantalla: la ventana no se cierra sola. Antes se
     cerraba justo después de pintarlo y nadie veía qué había pasado —ni las
     canciones que faltaban por buscar (Albert, 04/12/2026). Se va a la
     pantalla de listas por detrás y el resumen espera el «Listo». */
  $('imp-lista-progreso').hidden = true;
  $('imp-lista-confirmar').hidden = true;
  irA('listas');
  } catch (err) {
    /* Si algo falla, se ve AQUÍ y no en silencio: nunca más un retorno mudo
       al inicio sin explicación. */
    p.hidden = false;
    p.textContent = t('err.red') + ' (' +
      (err && err.message ? err.message : err) + ')';
    console.error('[importar] fallo:', err);
  } finally {
    /* Se suelte la pantalla pase lo que pase: error, cancelación o éxito. */
    pantallaDormir();
  }
};

/* Resumen final de la importación (encargo, punto 10): nombre original,
   plataforma, total, identificadas solas, las que hubo que confirmar y las
   que no se encontraron. Se queda en pantalla para poder revisarlo sin
   perder el trabajo hecho. */
function pintarResumenImportacion(T) {
  const caja = $('imp-lista-resumen');
  if (!caja) return;
  const auto = Math.max(0, T.anadidas - (T.confirmadas || 0));
  const esPlataforma = ['spotify', 'youtube', 'youtube_music', 'deezer',
                        'youtubemusic'].includes(T.plataforma || T.origen);
  const filas = [
    ['impLista.resNombre', T.nombreOrigen || T.listaNueva || ''],
    esPlataforma
      ? ['impLista.resPlataforma',
         t('plataforma.' + (T.plataforma || T.origen))]
      : ['', ''],
    ['impLista.resTotal', String(T.total)],
    ['impLista.resAuto', String(auto)],
    ['impLista.resConfirmadas', String(T.confirmadas || 0)],
    ['impLista.resNoEncontradas', String(T.fallidas || 0)],
    ['impLista.resSoloOficial', String(T.soloOficial || 0)],
    ['impLista.resLista', T.listaNueva || '']
  ].filter(f => f[0] && f[1]);
  caja.innerHTML = '<p class="imp-resumen-tit">'
    + esc(t('impLista.resTitulo')) + '</p>'
    + filas.map(f => '<div class="imp-resumen-fila"><span>'
        + esc(t(f[0])) + '</span><strong>' + esc(f[1]) + '</strong></div>')
      .join('');
  /* Las que no se encontraron, CON SU NOMBRE y un botón para buscar cada una
     a mano: antes solo se veía un número y no había manera de saber cuáles
     eran (Albert, 04/12/2026). */
  const no = (T.noLista || []).filter(x => (x.titulo || '').trim() ||
                                        (x.artista || '').trim());
  if (no.length) {
    caja.innerHTML += '<p class="imp-resumen-no-tit">'
      + esc(t('impLista.resNoEncontradasTitulo', { n: no.length })) + '</p>'
      + no.map(x => {
          const texto = ((x.titulo || '') +
                         (x.artista ? ' — ' + x.artista : '')).trim();
          return '<div class="imp-resumen-no-fila"><span>' + esc(texto) +
                 '</span><button class="mini" data-buscar-no="' + esc(texto) +
                 '">' + esc(t('impLista.buscarMano')) + '</button></div>';
        }).join('');
    caja.querySelectorAll('[data-buscar-no]').forEach(b => {
      b.onclick = () => {
        /* Se cierra el importador y se busca esa canción: si está, se añade
           a la lista desde el resultado, como siempre. */
        $('imp-lista').hidden = true;
        irA('buscar');
        const campo = $('campo-buscar');
        if (campo) campo.value = b.dataset.buscarNo;
        buscar(b.dataset.buscarNo, (_buscaN += 1));
      };
    });
    /* «Listo»: con el resumen a la vista, la ventana se cierra cuando la
       persona lo dice, no antes (Albert, 04/12/2026). */
    caja.innerHTML += '<div class="imp-resumen-pie">'
      + '<button type="button" class="mini primario" id="imp-resumen-listo">'
      + esc(t('impLista.resListo')) + '</button></div>';
    const listo = $('imp-resumen-listo');
    if (listo) listo.onclick = () => {
      $('imp-lista').hidden = true;
      irA('listas');
    };
  }
  caja.hidden = false;
}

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

/* ============ PRIVACIDAD: CONSENTIMIENTOS Y MIS DATOS ============ */
const FINALIDADES = ['servicio', 'personalizacion', 'resumenes', 'comunicaciones'];

async function pintarConsentimientos() {
  const caja = $('config-consentimientos');
  if (!caja) return;
  let r;
  try { r = await api('/api/consentimientos'); }
  catch (e) {
    caja.innerHTML = `<p class="ayuda">${esc(t('err.red'))}</p>`;
    return;
  }
  const f = r.finalidades || {};
  caja.innerHTML = FINALIDADES.map(clave => {
    const e = f[clave] || {};
    const esServicio = clave === 'servicio';
    const activo = e.estado === 'activo' || esServicio;
    return `<label class="config-compartir-fila${esServicio ? ' fija' : ''}">
      <input type="checkbox" data-consentimiento="${clave}" ${activo ? 'checked' : ''}
        ${esServicio ? 'disabled' : ''}>
      <span>${esc(t('cons.' + clave))}</span>
    </label>
    <p class="ayuda">${esc(t('cons.' + clave + '.ayuda'))}${
      esServicio ? ' ' + esc(t('cons.servicio.nota')) : ''}</p>`;
  }).join('');
  caja.querySelectorAll('[data-consentimiento]').forEach(c => {
    c.onchange = async () => {
      const fin = c.dataset.consentimiento;
      await api('/api/consentimientos',
                { finalidad: fin, accion: c.checked ? 'aceptar' : 'revocar' })
        .catch(() => {});
      aviso(t('cons.guardado'));
    };
  });
}

$('perfil-descargar-datos').onclick = () => {
  // el servidor manda el fichero con su nombre: el navegador lo descarga
  location.href = '/api/mis-datos.json';
};

/* Historial de envíos, para la ventana de correo masivo. */
async function cargarHistorialEnvios() {
  const caja = $('cm-historial');
  if (!caja) return;
  let r;
  try { r = await api('/api/admin/envios'); }
  catch (e) { return; }
  const filas = r.envios || [];
  caja.innerHTML = filas.length
    ? '<table class="admin-tabla"><thead><tr><th>' +
      esc(t('cm.histCuando')) + '</th><th>' + esc(t('cm.histPlantilla')) +
      '</th><th>' + esc(t('cm.histA')) + '</th><th>' +
      esc(t('cm.histEnviados')) + '</th><th>' + esc(t('cm.histModo')) +
      '</th></tr></thead><tbody>' +
      filas.slice().reverse().map(e => '<tr><td>' + esc(e.cuando || '-') +
        '</td><td>' + esc(e.plantilla || '-') + '</td><td>' +
        esc(e.a || '-') + '</td><td>' + esc(String(e.enviados || 0)) +
        '</td><td>' + esc(e.modo || '-') + '</td></tr>').join('') +
      '</tbody></table>'
    : `<p class="ayuda">${esc(t('cm.histVacio'))}</p>`;
}

async function abrirCorreoMasivo() {
  $('cm-a').value = 'todos';
  $('cm-plantilla').value = 'novedades';
  /* El idioma arranca en el de la interfaz: si la app está en catalán, el
     correo se empieza a escribir en catalán. */
  cmIdioma = (typeof idioma === 'function' && idioma() === 'ca') ? 'ca' : 'es';
  $('cm-idioma').value = cmIdioma;
  await cmCargarPlantilla();
  $('cm-elegir').hidden = true;
  if ($('cm-segmento')) $('cm-segmento').hidden = true;
  $('cm-estado').hidden = true;
  $('cm-programar-estado').hidden = true;
  $('cm-fecha').value = '';
  $('correo-masivo').hidden = false;
  cargarUsuariosCorreo();
  pintarBajasCorreo();
  cargarHistorialEnvios();
  pintarCampanas();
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
  if ($('cm-segmento')) $('cm-segmento').hidden = (a !== 'segmento');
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
  } else if (a === 'segmento') {
    // Solo pasan los criterios con algo puesto: el servidor los valida.
    const seg = {};
    if ($('cm-seg-rol').value) seg.rol = $('cm-seg-rol').value;
    if ($('cm-seg-idioma').value) seg.idioma = $('cm-seg-idioma').value;
    if ($('cm-seg-actividad').value) seg.actividad = $('cm-seg-actividad').value;
    datos.segmento = seg;
  }
  datos.simular = $('cm-simular').checked;   // simulacro: no toca el SMTP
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

/* Programar: la misma carta, pero sale cuando llegue la hora. La fecha se
   manda tal cual («AAAA-MM-DDTHH:MM», la del móvil): quien la pone es quien
   sabe en qué hora vive. */
$('cm-programar').onclick = async () => {
  const datos = cmRecoger();
  if (!datos.asunto) { aviso(t('cm.sinAsunto'), true); return; }
  if (datos.a === 'uno' && !datos.usuario) { aviso(t('cm.eligeUno'), true); return; }
  const cuando = $('cm-fecha').value;
  if (!cuando) { aviso(t('cm.sinFecha'), true); return; }
  datos.cuando = cuando.replace('T', ' ');
  const estado = $('cm-programar-estado');
  estado.hidden = false;
  estado.textContent = t('cm.programando');
  let r;
  try { r = await api('/api/admin/correo-programar', datos); }
  catch (e) { estado.textContent = t('err.red'); return; }
  if (r.ok) {
    estado.textContent = t('cm.programadaEn') + ' ' + (r['campaña'] && r['campaña'].programada || '');
    aviso(t('cm.programadaOk'));
    pintarCampanas();
  } else {
    estado.textContent = r.error || t('err.red');
  }
};

/* Las campañas guardadas, con su estado y la posibilidad de cancelarlas
   mientras no hayan salido. */
async function pintarCampanas() {
  const caja = $('cm-campanas');
  if (!caja) return;
  let r;
  try { r = await api('/api/admin/campanas'); }
  catch (e) { caja.innerHTML = ''; return; }
  const cs = r['campañas'] || [];
  if (!cs.length) {
    caja.innerHTML = `<div class="vacio">${t('cm.sinCampanas')}</div>`;
    return;
  }
  const etiquetaEstado = {
    programada: 'cm.estProgramada', enviando: 'cm.estEnviando',
    enviada: 'cm.estEnviada', cancelada: 'cm.estCancelada',
    error: 'cm.estError'
  };
  caja.innerHTML = cs.map(c => {
    const estado = t(etiquetaEstado[c.estado] || 'cm.estError');
    const cuando = (c.programada || '').replace(' ', ' · ');
    const destino = c.a === 'uno'
      ? (t('cm.aUno') + ' ' + (c.usuarios[0] || ''))
      : c.a === 'segmento' ? t('cm.aSegmento')
      : c.a === 'seleccionados' ? t('cm.aSeleccionados') : t('cm.aTodos');
    const borrar = c.estado === 'programada'
      ? `<button class="mini" data-campana="${esc(c.id)}">${t('cm.cancelar')}</button>`
      : '';
    return `<div class="fila-campana">
      <div class="fila-campana-datos">
        <strong>${esc(c.asunto || '')}</strong>
        <span class="ayuda">${esc(destino)} · ${esc(cuando)} · ${esc(estado)}
          ${c.enviados ? ' · ' + t('cm.enviadosN').replace('{n}', c.enviados) : ''}
          ${c.ultimo_error ? ' · ' + esc(c.ultimo_error) : ''}</span>
      </div>
      ${borrar}
    </div>`;
  }).join('');
  caja.querySelectorAll('[data-campana]').forEach(b => {
    b.onclick = async () => {
      let r2;
      try { r2 = await api('/api/admin/campana-cancelar',
                           { campaña: b.dataset.campana }); }
      catch (e) { return; }
      if (r2.ok) aviso(t('cm.canceladaOk'));
      else aviso(r2.error || t('err.red'), true);
      pintarCampanas();
    };
  });
}


/* ============ COMPARTIR MIS LISTAS, USUARIO POR USUARIO ============
 * Se hace desde la Configuración de cada uno, no desde Admin: cualquier
 * persona decide con quién comparte cada lista suya. */

async function pintarConfigListas() {
  const caja = $('config-listas');
  if (!caja) return;
  caja.innerHTML = `<div class="vacio">${t('buscar.buscando')}</div>`;
  let listas;
  try { listas = (await api('/api/listas')).listas || []; }
  catch (e) { caja.innerHTML = ''; return; }

  const mias = listas.filter(l => l.usuario_id === usuario.id);
  const publicas = listas.filter(l => l.usuario_id !== usuario.id && l.publica);

  // ---- invitaciones que ME han llegado (solo las mías, del servidor) ----
  let invitaciones = [];
  try { invitaciones = (await api('/api/invitaciones')).invitaciones || []; }
  catch (e) { invitaciones = []; }

  let html = '';
  if (invitaciones.length) {
    html += `<div class="config-lista" data-invitaciones>
      <div class="config-lista-cab">
        <strong>${t('invit.titulo')}</strong>
        <span class="suave">${t('invit.ayuda')}</span>
      </div>
      ${invitaciones.map(v => `<div class="config-compartir-fila" data-invitacion="${v.id}">
        <span>${esc(v.de)} → ${esc(v.nombre)}</span>
        <button class="mini" data-aceptar="${v.id}">${t('invit.abrir')}</button>
        <button class="mini" data-rechazar="${v.id}">${t('invit.rechazar')}</button>
      </div>`).join('')}
    </div>`;
  }

  if (!mias.length) {
    html += `<div class="vacio">${t('config.sinListas')}</div>`;
  }
  html += mias.map(l => `<div class="config-lista" data-lista="${l.id}">
    <div class="config-lista-cab">
      <strong>${esc(l.nombre)}</strong>
      <span class="suave" data-visibilidad-txt="${l.id}">
        ${l.publica ? t('listas.publica') : t('listas.privada')}</span>
    </div>
    <div class="config-lista-pie">
      <button class="mini" data-visibilidad="${l.id}"
              data-publica="${l.publica ? 1 : 0}">
        ${l.publica ? t('listas.hacerPrivada') : t('listas.hacerPublica')}</button>
    </div>
    <div class="config-compartir">
      <p class="ayuda">${t('listas.compartirCorreosAyuda')}</p>
      <div class="imp-lista-correos" data-correos="${l.id}"></div>
      <div class="config-lista-pie">
        <input type="email" class="ancho" data-correo-input="${l.id}"
               placeholder="${t('listas.correoPh')}" multiple>
        <button class="mini" data-anadir-correo="${l.id}">${t('listas.anadirDestinatario')}</button>
        <button class="mini primario" data-invitar="${l.id}">${t('listas.invitar')}</button>
      </div>
      <p class="ayuda" data-invitar-estado="${l.id}" hidden></p>
    </div>
    <div data-con-quien="${l.id}"></div>
  </div>`).join('');

  if (publicas.length) {
    html += `<h3>${t('listas.publicasDeOtros')}</h3>` +
      publicas.map(l => `<div class="config-lista" data-lista-publica="${l.id}">
        <div class="config-lista-cab"><strong>${esc(l.nombre)}</strong></div>
      </div>`).join('');
  }

  caja.innerHTML = html;

  // ---- eventos ----
  caja.querySelectorAll('[data-aceptar]').forEach(b => {
    b.onclick = () => responderInvitacion(b.dataset.aceptar, true);
  });
  caja.querySelectorAll('[data-rechazar]').forEach(b => {
    b.onclick = () => responderInvitacion(b.dataset.rechazar, false);
  });
  caja.querySelectorAll('[data-visibilidad]').forEach(b => {
    b.onclick = () => cambiarVisibilidad(b.dataset.visibilidad,
                                          b.dataset.publica === '1');
  });
  caja.querySelectorAll('[data-anadir-correo]').forEach(b => {
    b.onclick = () => anadirDestinatario(b.dataset.anadirCorreo);
  });
  caja.querySelectorAll('[data-invitar]').forEach(b => {
    b.onclick = () => invitarPorCorreo(b.dataset.invitar);
  });
  caja.querySelectorAll('[data-correo-input]').forEach(inp => {
    inp.onkeydown = (e) => {
      if (e.key === 'Enter') { e.preventDefault(); anadirDestinatario(inp.dataset.correoInput); }
    };
  });
  // Con quién está compartida cada lista (lo da el servidor, solo al dueño)
  for (const l of mias) {
    try {
      const r = await api('/api/lista-compartir?lista=' + l.id);
      const con = r.compartido || [];
      const cajaCon = caja.querySelector(`[data-con-quien="${l.id}"]`);
      if (cajaCon) {
        cajaCon.innerHTML = con.length
          ? `<p class="ayuda">${t('listas.compartidaCon')}: ` +
            con.map(x => esc(x.usuario) + (x.edita ? ' (' + t('config.puedeCambiar') + ')' : '')).join(', ') +
            '</p>'
          : '';
      }
    } catch (e) { /* si no se puede, no se dice nada inventado */ }
  }
}

/* Los correos apuntados en una lista (chips: se pueden quitar). */
const _destinatarios = {};

function anadirDestinatario(lid) {
  const inp = document.querySelector(`[data-correo-input="${lid}"]`);
  if (!inp || !inp.value.trim()) return;
  const correo = inp.value.trim().toLowerCase();
  if (!_destinatarios[lid]) _destinatarios[lid] = [];
  if (!_destinatarios[lid].includes(correo) && _destinatarios[lid].length < 20) {
    _destinatarios[lid].push(correo);
  }
  inp.value = '';
  pintarDestinatarios(lid);
}

function quitarDestinatario(lid, correo) {
  _destinatarios[lid] = (_destinatarios[lid] || []).filter(x => x !== correo);
  pintarDestinatarios(lid);
}

function pintarDestinatarios(lid) {
  const caja = document.querySelector(`[data-correos="${lid}"]`);
  if (!caja) return;
  caja.innerHTML = (_destinatarios[lid] || []).map(c =>
    `<span class="imp-lista-correo">${esc(c)}
      <button class="mini" data-quitar-correo="${lid}" data-correo="${esc(c)}">✕</button></span>`).join('');
  caja.querySelectorAll('[data-quitar-correo]').forEach(b => {
    b.onclick = () => quitarDestinatario(b.dataset.lid, b.dataset.correo);
  });
}

/* Invitar por correo: el servidor comprueba qué cuentas existen y cuáles no.
   Si alguna no existe, no se guarda nada y se dice cuál. */
async function invitarPorCorreo(lid) {
  const correos = _destinatarios[lid] || [];
  const est = document.querySelector(`[data-invitar-estado="${lid}"]`);
  if (!correos.length) {
    if (est) { est.hidden = false; est.textContent = t('listas.sinDestinatarios'); }
    return;
  }
  let r;
  try { r = await api('/api/lista-invitar', { lista: lid, correos }); }
  catch (e) {
    if (est) { est.hidden = false; est.textContent = t('listas.noExisten'); }
    return;
  }
  if (!r || r.ok === false) {
    if (est) {
      est.hidden = false;
      est.textContent = (r.noExisten && r.noExisten.length)
        ? t('listas.noExistenQuien') + ': ' + r.noExisten.join(', ')
        : (r.error || t('err.red'));
    }
    return;
  }
  if (est) { est.hidden = false; est.textContent = t('listas.invitadosOk'); }
  _destinatarios[lid] = [];
  pintarDestinatarios(lid);
  await pintarConfigListas();
}

/* Aceptar o rechazar una invitación recibida. */
async function responderInvitacion(iid, aceptar) {
  let r;
  try { r = await api('/api/invitacion-responder', { id: iid, aceptar }); }
  catch (e) { r = { ok: false }; }
  if (!r.ok) { aviso(t('err.red'), true); return; }
  aviso(aceptar ? t('invit.aceptada') + ': ' + (r.nombre || '')
                : t('invit.rechazada'));
  await pintarConfigListas();
  if (aceptar) {
    try { const l = (await api('/api/listas')).listas || []; } catch (e) {}
  }
}

/* Hacer una lista pública o volver a ocultarla: solo cambia la visibilidad. */
async function cambiarVisibilidad(lid, publicaAhora) {
  const quieroPublica = !publicaAhora;
  let r;
  try { r = await api('/api/lista-visibilidad', { lista: lid, publica: quieroPublica }); }
  catch (e) { r = { ok: false }; }
  if (!r.ok) { aviso(t('err.red'), true); return; }
  aviso(quieroPublica ? t('listas.ahoraPublica') : t('listas.ahoraPrivada'));
  await pintarConfigListas();
}

/* Cómo está una lista en la pantalla ahora mismo. */

/* Una lista tiene cambios sin guardar. */

/* Guarda con quién está compartida una lista y avisa por correo a quien
   acaba de recibirla. */

$('config-cerrar').onclick = () => {
  /* Cerrar y ya. Lo que se ha guardado está guardado; lo que no, no se
     había guardado. (Antes se consultaba una lista de cambios pendientes
     que ya no existe y el botón no hacía nada: no cerraba.) */
  if (temaPrevia) temaVolver();      // un tema a medias se descarta
  $('config').hidden = true;
};

/* ================= PANEL DE ADMINISTRACIÓN ================= */
$('btn-admin').onclick = async () => {
  $('admin').hidden = false;
  await cargarAdmin();
  iaCargar().catch(() => {});        // los proveedores de IA, como el correo
};

$('admin-cerrar').onclick = () => { $('admin').hidden = true; };

/* ---- Ayuda ---- */
/* El contenido que había antes de abrir las Novedades, para devolverlo al
   cerrar. Vive aquí (y no dentro de abrirNovedades) porque hay UN solo
   manejador de cierre para las dos cosas. */
let _ayudaPrevio = null;
$('btn-ayuda').onclick = () => { $('ayuda').hidden = false; };
/* UN SOLO manejador para cerrar la Ayuda. Antaño había dos y el del módulo
   pisaba el de «Novedades»: al cerrar las novedades no se devolvía el contenido
   anterior y la Ayuda se quedaba mostrando las novedades para siempre. */
$('ayuda-cerrar').onclick = () => {
  if (_ayudaPrevio !== null) {
    const cuerpo = document.querySelector('#ayuda .ayuda-cuerpo');
    if (cuerpo) cuerpo.innerHTML = _ayudaPrevio;
    _ayudaPrevio = null;
    aplicarTextos();
  }
  $('ayuda').hidden = true;
};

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
    // Igual que en Administración: solo los paneles de ESTA ventana. La
    // clase `.admin-pan` la comparten las dos pantallas.
    const caja = b.closest('.capa') || document;
    document.querySelectorAll('.admin-pestanas button').forEach(x => x.classList.toggle('activo', x === b));
    caja.querySelectorAll('.admin-pan').forEach(p => p.classList.toggle('activo', p.dataset.pan === b.dataset.pan));
    if (b.dataset.pan === 'invitaciones') invCargar();
    /* Las solicitudes se cargan al abrir SU pestaña: si no, la lista se
       quedaba vacía y no había forma de gestionar una petición de ingreso
       (Albert, 02/12/2026: «he creado una cuenta pero no sé dónde la
       gestiono»). */
    if (b.dataset.pan === 'solicitudes') { cargarSolicitudes(); }
    if (b.dataset.pan === 'pro-solicitudes') { cargarProSolicitudes(); }
    /* «Correo» no tiene panel propio: lo que se quiere al pulsarla es escribir
       a los usuarios, que es un diálogo aparte. Antes la pestaña se quedaba en
       blanco (Albert, 02/12/2026: «en correo no se despliega nada»). */
    if (b.dataset.pan === 'correo') {
      const pestaUsuarios = document.querySelector(
        '.admin-pestanas [data-pan="usuarios"]');
      if (pestaUsuarios) pestaUsuarios.classList.add('activo');
      b.classList.remove('activo');
      caja.querySelectorAll('.admin-pan').forEach(p =>
        p.classList.toggle('activo', p.dataset.pan === 'usuarios'));
      abrirCorreoMasivo();
    }
  };
});

/* ---------- propuestas personalizadas (administración) ----------
   SoundDS prepara listas con datos reales; aquí se revisan y se decide. */
let propAbierta = null;             // id de la propuesta abierta

/* «Preparar propuestas»: pide al servidor que las prepare con los datos
   reales de cada cuenta y dice cuántas han salido. Antes el botón no tenía
   manejador: se pulsaba y no pasaba nada (incidencia de Albert, 27/11). */
async function generarPropuestas() {
  const boton = $('admin-prop-generar');
  const estado = $('admin-prop-generar-estado');
  const error = $('admin-prop-error');
  error.hidden = true;
  boton.disabled = true;
  estado.hidden = false;
  estado.textContent = t('admin.propPreparando');
  let r;
  try { r = await api('/api/admin/propuestas-generar', {}); }
  catch (e) {
    estado.hidden = true; boton.disabled = false;
    error.hidden = false; error.textContent = t('err.red');
    return;
  }
  boton.disabled = false;
  if (!r || !r.ok) {
    estado.hidden = true;
    error.hidden = false;
    error.textContent = (r && r.error) || t('err.red');
    return;
  }
  const n = r.preparadas || 0;
  estado.textContent = n
    ? t('admin.propPreparadas').replace('{n}', n)
    : t('admin.propNadaNuevo');
  await cargarAdminPropuestas();
}

/* Entrar en la pestaña ya carga la lista: si no, se veía vacía hasta que se
   aprobaba o descartaba alguna. */
$('admin-prop-generar').onclick = generarPropuestas;
$('admin-prop-guardar').onclick = guardarPropuesta;
$('admin-prop-aprobar').onclick = () => decidirPropuesta('aprobada');
$('admin-prop-programar').onclick = () => decidirPropuesta('programada');
$('admin-prop-descartar').onclick = () => decidirPropuesta('descartada');

async function cargarAdminPropuestas() {
  $('admin-prop-error').hidden = true;
  const caja = $('admin-prop-lista');
  let r;
  try { r = await api('/api/admin/propuestas', { limite: 120 }); }
  catch (e) { return; }
  const props = r.propuestas || [];
  if (!props.length) {
    caja.innerHTML = `<div class="vacio">${t('admin.propVacia')}</div>`;
    return;
  }
  caja.innerHTML = props.map(p => `<div class="admin-card admin-card-boton" data-prop="${p.id}">
    <div class="admin-card-valor">#${p.numero}</div>
    <div class="admin-card-etiqueta">${esc(p.usuario || '—')}</div>
    <div class="admin-card-detalle">${esc(p.titulo || '')}</div>
    <span class="etiqueta ${p.estado === 'pendiente' ? 'pendiente' :
      (p.estado === 'aprobada' ? 'activo' : 'bloqueado')}">${esc(p.estado)}</span>
  </div>`).join('');
  caja.querySelectorAll('[data-prop]').forEach(c => {
    c.onclick = () => verPropuesta(c.dataset.prop);
  });
}

async function verPropuesta(iid) {
  propAbierta = iid;
  let r;
  try { r = await api('/api/admin/propuesta-detalle', { id: iid }); }
  catch (e) { return; }
  const p = r.propuesta || {};
  $('admin-prop-detalle').hidden = false;
  $('admin-prop-detalle-titulo').textContent =
    (p.usuario || '') + ' — ' + (p.titulo || '');
  $('admin-prop-detalle-motivo').textContent = p.mensaje || '';
  $('admin-prop-titulo').value = p.titulo || '';
  $('admin-prop-mensaje').value = p.mensaje || '';
  const caja = $('admin-prop-canciones');
  const canciones = p.canciones || [];
  caja.innerHTML = canciones.length
    ? canciones.map((c, i) => `<div class="admin-lista-fila" data-cancion-prop="${i}">
        <span>${i + 1}. ${esc(c.titulo || '')} — ${esc(c.artista || '')}</span>
        <button class="mini" data-quitar-prop="${i}">✕</button></div>`).join('')
    : `<p class="ayuda">${t('admin.propSinCanciones')}</p>`;
  caja.querySelectorAll('[data-quitar-prop]').forEach(b => {
    b.onclick = () => { b.closest('[data-cancion-prop]').remove(); };
  });
  const est = $('admin-prop-detalle-estado');
  est.hidden = true;
  // decidida: ya no se toca
  const pendiente = p.estado === 'pendiente';
  ['admin-prop-guardar', 'admin-prop-aprobar', 'admin-prop-programar',
   'admin-prop-descartar'].forEach(id => { $(id).disabled = !pendiente; });
  if (!pendiente) { est.hidden = false; est.textContent = p.estado; }
}

function _cancionesDePropuesta() {
  return [...document.querySelectorAll('#admin-prop-canciones [data-cancion-prop]')]
    .map(f => f.dataset.cancionId || f.querySelector('span').textContent.trim());
}

async function guardarPropuesta() {
  if (!propAbierta) return;
  const r = await api('/api/admin/propuesta-editar', {
    id: propAbierta,
    titulo: $('admin-prop-titulo').value,
    mensaje: $('admin-prop-mensaje').value,
    canciones: _cancionesDePropuesta().map(x => (x.id || x)),
  }).catch(() => ({ ok: false }));
  const est = $('admin-prop-detalle-estado');
  est.hidden = false;
  est.textContent = r.ok ? t('est.guardado') : t('err.red');
}

async function decidirPropuesta(estado) {
  if (!propAbierta) return;
  const r = await api('/api/admin/propuesta-estado',
    { id: propAbierta, estado: estado }).catch(() => ({ ok: false }));
  const est = $('admin-prop-detalle-estado');
  est.hidden = false;
  est.textContent = r.ok ? (estado + ' ✓') : t('err.red');
  /* Una propuesta decidida ya no se toca: se bloquean sus botones aquí mismo
     (si no, se quedaban activos y se podía volver a decidir). */
  const pendiente = !r.ok;
  ['admin-prop-guardar', 'admin-prop-aprobar', 'admin-prop-programar',
   'admin-prop-descartar'].forEach(id => { $(id).disabled = !pendiente; });
  await cargarAdminPropuestas();
}

/* ---- SOLICITUDES DE INGRESO (aceptar / denegar) ---- */
/* El número de la pestaña «Solicitudes»: cuántas hay pendientes. Sin esto,
   una petición de ingreso se queda escondida hasta que alguien mire (Albert,
   02/12/2026: «he creado una cuenta de invitado pero no sé dónde la gestiono»).
   También se pone en el título de la administración. */
function solicitudesPendientesPintar(n) {
  const pesta = document.querySelector('.admin-pestanas [data-pan="solicitudes"]');
  if (!pesta) return;
  let globo = pesta.querySelector('.sol-globo');
  if (!n) {
    if (globo) globo.remove();
    return;
  }
  if (!globo) {
    globo = document.createElement('span');
    globo.className = 'sol-globo';
    pesta.appendChild(globo);
  }
  globo.textContent = String(n);
}

async function cargarSolicitudes() {
  const caja = $('sol-lista');
  if (!caja) return;
  let r = null;
  try { r = await api('/api/admin/solicitudes'); } catch (e) { r = null; }
  if (!r || !r.ok) { caja.innerHTML = `<p class="ayuda">${t('est.error')}</p>`; return; }
  const pendientes = (r.solicitudes || []).filter(x => x.estado === 'pendiente');
  solicitudesPendientesPintar(pendientes.length);
  const resueltas = (r.solicitudes || []).filter(x => x.estado !== 'pendiente');
  if (!pendientes.length && !resueltas.length) {
    caja.innerHTML = `<p class="ayuda">${t('sol.vacia')}</p>`;
    return;
  }
  /* Si el nombre de la solicitud YA está cogido por otra cuenta, se avisa
     en la propia fila: aceptarla sería un lío (Albert, 08/12/2026: «ya
     tenemos 2 didacmarques»). */
  const avisoOcupado = (x) => x.nombre_ocupado
    ? `<p class="ayuda sol-ocupado">⚠ ${t('sol.nombreOcupadoAviso')}</p>`
    : '';
  const fila = (x, pend) => `
    <div class="sol-ficha${pend ? '' : ' resuelta'}">
      <div class="sol-datos">
        <b>${esc(x.usuario)}</b>
        <span class="admin-correo">${esc(x.email || '—')}</span>
        <span class="sol-cuando">${esc(x.cuando || '')}</span>
        <span class="sol-idioma">${x.idioma === 'ca' ? 'CA' : 'ES'}</span>
        ${avisoOcupado(x)}
        ${pend ? '' : `<span class="etiqueta ${x.estado === 'aceptada' ? 'activo' : 'bloqueado'}">${
          x.estado === 'aceptada' ? t('sol.aceptada') : t('sol.denegada')}</span>`}
      </div>
      ${pend ? `<div class="sol-acciones">
        <button class="mini primario" data-sol-ok="${x.id}">${t('sol.aceptar')}</button>
        <button class="mini peligro" data-sol-no="${x.id}">${t('sol.denegar')}</button>
        <button class="mini" data-sol-x="${x.id}"
                title="${t('sol.descartarAyuda')}">${t('sol.descartar')}</button>
      </div>` : ''}
    </div>`;
  caja.innerHTML = pendientes.map(x => fila(x, true)).join('') +
                   (resueltas.length ? `<p class="ayuda">${t('sol.resueltas')}</p>`
                     + resueltas.slice(0, 10).map(x => fila(x, false)).join('') : '');
  caja.querySelectorAll('[data-sol-ok]').forEach(b => {
    b.onclick = async () => {
      const cual = (r.solicitudes || []).find(x => String(x.id) === b.dataset.solOk);
      if (!cual || !confirm(t('sol.confirmarAceptar')
                              .replace('{u}', cual.usuario))) return;
      /* La contraseña provisional: la pone quien acepta. Si la deja en
         blanco, la genera el servidor y se manda en el correo. */
      const clave = ((await pedirNombre(t('sol.clavePrompt').replace('{u}', cual.usuario), '')) || '').trim();
      /* Como mínimo 8 caracteres: si no, el servidor la rechaza y antes el
         panel solo decía «alguna cosa no ha salido bien» sin explicar qué. */
      if (clave && clave.length < 8) {
        aviso(t('sol.claveCorta'), true);
        return;
      }
      const res = await api('/api/admin/solicitud-resolver',
                            { id: cual.id, aceptar: true,
                              clave: clave }).catch(() => null);
      if (res && res.ok) {
        aviso(t(res.correo ? 'sol.aceptada' : 'sol.sinCorreo') +
              (res.clave ? ' ' + t('sol.claveEnviada').replace('{c}', res.clave)
                         : ''));
      } else {
        /* El error de verdad, no el genérico: si el servidor dice por qué
           («ya está resuelta», «la clave es muy corta») se ve. */
        aviso(res && res.error ? t(res.error) : t('est.error'), true);
      }
      await cargarSolicitudes();
      await cargarAdmin();
    };
  });
  caja.querySelectorAll('[data-sol-no]').forEach(b => {
    b.onclick = async () => {
      const cual = (r.solicitudes || []).find(x => String(x.id) === b.dataset.solNo);
      if (!cual || !confirm(t('sol.confirmarDenegar')
                              .replace('{u}', cual.usuario))) return;
      const motivo = ((await pedirNombre(t('sol.motivo'), '')) || '').slice(0, 200);
      const res = await api('/api/admin/solicitud-resolver',
                            { id: cual.id, aceptar: false, motivo: motivo })
                    .catch(() => null);
      aviso(res && res.ok ? t('sol.denegada') : t('est.error'));
      await cargarSolicitudes();
    };
  });
  caja.querySelectorAll('[data-sol-x]').forEach(b => {
    b.onclick = async () => {
      const cual = (r.solicitudes || []).find(x => String(x.id) === b.dataset.solX);
      if (!cual || !confirm(t('sol.descartarConfirm').replace('{u}', cual.usuario))) return;
      const res = await api('/api/admin/solicitud-resolver',
                            { id: cual.id, descartar: true }).catch(() => null);
      aviso(res && res.ok ? t('sol.descartada') : t('est.error'), !!(res && res.ok));
      await cargarSolicitudes();
      await cargarAdmin();
    };
  });
}

/* ---- SOLICITUDES DE CUENTA PRO (15 € al año) ---- */
async function cargarProSolicitudes() {
  const caja = $('pro-lista');
  if (!caja) return;
  let r = null;
  try { r = await api('/api/admin/pro/solicitudes'); } catch (e) { r = null; }
  if (!r || !r.ok) { caja.innerHTML = `<p class="ayuda">${t('est.error')}</p>`; return; }
  const filas = r.solicitudes || [];
  if (!filas.length) { caja.innerHTML = `<p class="ayuda">${t('sol.vacia')}</p>`; return; }
  const ficha = (x, pend) => `
    <div class="sol-ficha${pend ? '' : ' resuelta'}">
      <div class="sol-datos">
        <b>${esc(x.usuario)}</b>
        <span class="admin-correo">${esc(x.email || '—')}</span>
        <span class="sol-cuando">${esc(x.pedida || '')}</span>
        <span class="etiqueta ${x.estado === 'aprobada' ? 'activo' : 'bloqueado'}">${esc(x.estado)}</span>
      </div>
      ${pend ? `<div class="sol-acciones">
        <button class="mini primario" data-pro-ok="${x.id}">${t('pro.pagar')}</button>
        <button class="mini peligro" data-pro-no="${x.id}">${t('pro.rechazar')}</button>
      </div>` : ''}
    </div>`;
  const pend = filas.filter(x => x.estado === 'pendiente');
  const res = filas.filter(x => x.estado !== 'pendiente');
  caja.innerHTML = pend.map(x => ficha(x, true)).join('') +
                   (res.length ? `<p class="ayuda">${t('sol.resueltas')}</p>`
                     + res.slice(0, 10).map(x => ficha(x, false)).join('') : '');
  caja.querySelectorAll('[data-pro-ok]').forEach(b => {
    b.onclick = async () => {
      const res = await api('/api/admin/pro/resolver',
                            { id: Number(b.dataset.proOk), aprobar: true })
                    .catch(() => null);
      aviso(res && res.ok ? t('pro.aprobada') : t('est.error'));
      await cargarProSolicitudes();
      await cargarAdmin();
    };
  });
  caja.querySelectorAll('[data-pro-no]').forEach(b => {
    b.onclick = async () => {
      const motivo = ((await pedirNombre(t('sol.motivo'), '')) || '').slice(0, 200);
      const res = await api('/api/admin/pro/resolver',
                            { id: Number(b.dataset.proNo), aprobar: false,
                              motivo: motivo }).catch(() => null);
      aviso(res && res.ok ? t('pro.rechazada') : t('est.error'));
      await cargarProSolicitudes();
    };
  });
}

async function cargarAdmin() {
  const u = await api('/api/admin/usuarios').catch(() => ({ usuarios: [] }));
  const soyYo = (x) => x.usuario === usuario.usuario;
  $('admin-usuarios').innerHTML = (u.usuarios || []).map(x => `<tr>
    <td><b>${esc(x.usuario)}</b><br><span class="admin-correo">${esc(x.email || '—')}</span></td>
    <td><label class="interruptor" title="${t('admin.ayudaPanelFamiliar')}">
      <input type="checkbox" data-familiar="${esc(x.usuario)}"
             ${x.pref && x.pref.panel_familiar === false ? '' : 'checked'}>
      <span class="interruptor-caja" aria-hidden="true"></span>
      <span class="interruptor-txt">${t('admin.panelFamiliar')}</span>
    </label></td>
    <td>${esc(x.rol === 'admin' ? t('admin.rolAdmin') : t('admin.rolPro'))}${
      x.rol === 'admin' ? '' : ' · ' + (x.modalidad === 'free' ? t('admin.modFree') : t('admin.modPro'))}${
      x.prueba && x.prueba.activa ? ' · ' + t('admin.usrPrueba') : ''}</td>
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
  /* El panel familiar, visible o no, cuenta por cuenta (Albert,
     02/12/2026). Se guarda solo, sin preguntar nada más. */
  $('admin-usuarios').querySelectorAll('[data-familiar]').forEach(c => {
    c.onchange = async () => {
      const quien = c.dataset.familiar;
      const antes = c.checked;
      await api('/api/admin/usuario-editar',
                { usuario: quien, panel_familiar: c.checked })
        .catch(() => {});
      aviso(t('admin.panelFamiliar' + (c.checked ? 'Si' : 'No'))
        .replace('{u}', quien));
      await cargarAdmin();
    };
  });

  /* Editar correo y rol de una cuenta.
     El correo se guarda SOLO y en cuanto se confirma: antes había que pasar
     también por el prompt del rol y, si se cancelaba, el correo se perdía. */
  $('admin-usuarios').querySelectorAll('[data-editar]').forEach(b => {
    b.onclick = () => abrirEditarUsuario(b.dataset.editar,
                                        b.dataset.correo || '',
                                        b.dataset.rol || 'pro');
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

/* «Traer del CHANGELOG»: rellena el panel con la entrada del CHANGELOG de la
   versión que está funcionando, en el idioma elegido. Así no hay que copiar a
   mano lo que se ha cambiado: se pulsa, se revisa y se guarda. */
$('nov-changelog').onclick = async () => {
  const estado = $('nov-changelog-estado');
  const idioma = $('nov-idioma').value || 'es';
  let r;
  try { r = await api('/api/novedades-propuesta', {}); }
  catch (e) { estado.hidden = false; estado.textContent = t('err.red'); return; }
  const bloque = (idioma === 'ca' ? r.ca : r.es) || {};
  const nombres = idioma === 'ca'
    ? { mejoras: 'Millores', funciones: 'Noves funcions', correcciones: 'Correccions' }
    : { mejoras: 'Mejoras', funciones: 'Funciones', correcciones: 'Correcciones' };
  const lineas = [];
  for (const [clave, etiqueta] of [['mejoras', nombres.mejoras],
                                   ['funciones', nombres.funciones],
                                   ['correcciones', nombres.correcciones]]) {
    const lista = (bloque[clave] || []).filter(x => x && x.trim());
    if (!lista.length) continue;
    lineas.push(etiqueta + ': ' + lista[0]);
    for (const x of lista.slice(1)) lineas.push('- ' + x);
  }
  if (!lineas.length) {
    estado.hidden = false;
    estado.textContent = t('admin.novChangelogVacio')
      .replace('{v}', r.version || '');
    return;
  }
  /* Lo traído del CHANGELOG NO se guarda solo: se pone en el recuadro para
     que el administrador lo lea, lo ajuste si quiere y le a Guardar. */
  $('nov-contenido').value = lineas.join('\n');
  estado.hidden = false;
  estado.textContent = t('admin.novChangelogOk').replace('{v}', r.version || '');
};

$('admin-letras').onchange = async (ev) => {
  await api('/api/admin/config', { letras_internet: ev.target.checked }).catch(() => {});
  aviso(t('est.guardado'));
};

$('form-nuevo-usuario').onsubmit = async (ev) => {
  ev.preventDefault();
  const r = await api('/api/admin/crear-usuario', {
    usuario: $('nu-usuario').value, email: $('nu-correo').value,
    rol: $('nu-rol') ? $('nu-rol').value : 'pro', clave: $('nu-clave').value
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
let letraPalabras = null; // [{t, texto, palabras:[{t,texto}]}] igual, con palabras
let letraPlana = null;     // líneas sin tiempos
/* La frase y la palabra que van marcadas ahora. OJO: es `let`, NO `const`.
   Estaba declarado como `const` más abajo (línea de `letraMarcarPalabra`), y
   esa función hace `letraMarcada = {i, j}`: reasignar una constante es un
   TypeError («Attempted to assign to readonly property») que Safari lanza en
   CADA timeupdate de una canción con letra palabra por palabra. Con el error
   en el bucle de la canción, Albert vio la pantalla de escucha a medias
   (30/11/2026, incidencia de Els Catarres). */
let letraMarcada = { i: -1, j: -1 };
/* El DESFASE de la letra: a veces el LRC llega tarde (se marca la palabra
   cuando ya la han cantado) o pronto. Con esto se ajusta en vivo, de medio
   segundo en medio segundo, y se recuerda por canción. La idea la da ytm-rs,
   que deja ponerle el «timing offset» a cada canción (Albert, 09/12/2026). */
let letraDesfase = 0;
let letraDesfaseCancion = '';

const _desfaseClave = (c) => {
  try { return 'soundds.desfase.' + ((c && c.id) || ''); } catch (e) { return null; }
};

function letraDesfaseCargar(c) {
  letraDesfaseCancion = (c && c.id) || '';
  letraDesfase = 0;
  const clave = _desfaseClave(c);
  if (!clave) return;
  try {
    const g = Number(localStorage.getItem(clave));
    if (isFinite(g)) letraDesfase = Math.max(-10, Math.min(10, g));
  } catch (e) {}
  letraDesfasePintar();
}

function letraDesfaseGuardar() {
  const clave = _desfaseClave({ id: letraDesfaseCancion });
  if (!clave) return;
  try { localStorage.setItem(clave, String(Math.round(letraDesfase * 100) / 100)); }
  catch (e) {}
}

/* El momento de la canción tal como lo ve LA LETRA. */
function tiempoLetra() {
  try { return audio.currentTime - letraDesfase; } catch (e) { return 0; }
}

function letraDesfaseMover(paso) {
  letraDesfase = Math.max(-10, Math.min(10,
    Math.round((letraDesfase + paso) * 100) / 100));
  letraDesfaseGuardar();
  letraDesfasePintar();
  letraMarcarPalabra();
  /* La clave se arma con plantilla a propósito: así el revisor de idiomas no
     la confunde con una clave suelta que habría que traducir dos veces. */
  const sufijo = letraDesfase > 0 ? 'Tarde' : 'Temprano';
  aviso(letraDesfase === 0
    ? t('letra.desfaseCero')
    : t(`letra.desfase${sufijo}`,
        { s: Math.abs(letraDesfase).toFixed(2).replace('.', ',') }));
}

function letraDesfasePintar() {
  const caja = $('esc-desfase');
  if (!caja) return;
  const conLetra = !!(letraLineas && letraLineas.length);
  caja.hidden = !conLetra;
  if (!conLetra) return;
  const valor = $('esc-desfase-valor');
  if (valor) {
    valor.textContent = (letraDesfase === 0 ? '0,00' : (letraDesfase > 0 ? '+' : '−'))
      + Math.abs(letraDesfase).toFixed(2).replace('.', ',') + ' s';
  }
}

/* El control solo se ve cuando la letra trae tiempos: con una letra plana no
   hay nada que desplzar. */
/* ===== NO ES ESTA LETRA (de TamPlay, 10/12/2026) =====
 * Si la letra que llega no es la de la canción, un toque y se quita, y esa
 * letra NO vuelve a buscarse en esa canción. Si algún día se la pones a mano
 * (Poner la letra), el bloqueo se retira: lo que pones tú manda sobre lo que
 * trae internet. */
function letraBloqueadaClave(c) {
  try { return 'soundds.letraNo.' + ((c && c.id) || ''); } catch (e) { return null; }
}

function letraEstaBloqueada(c) {
  const clave = letraBloqueadaClave(c);
  if (!clave) return false;
  try { return localStorage.getItem(clave) === '1'; } catch (e) { return false; }
}

function letraNoEsEsta(c) {
  const clave = letraBloqueadaClave(c);
  if (!clave) return;
  try { localStorage.setItem(clave, '1'); } catch (e) {}
  letraLineas = null;
  letraPalabras = null;
  letraPlana = null;
  letraMarcada = { i: -1, j: -1 };
  const caja = $('esc-letra');
  if (caja) caja.innerHTML = `<div class="vacio">${esc(t('letra.quitada'))}</div>`;
  const nota = $('esc-letra-nota');
  if (nota) nota.textContent = t('letra.quitadaNota');
  letraDesfasePintar();
  aviso(t('letra.quitadaAviso'));
  letraNoEsPintar(c);   /* el botón pasa a «Restaurar» en el acto */
}

function letraDesbloquear(c) {
  const clave = letraBloqueadaClave(c);
  if (!clave) return;
  try { localStorage.removeItem(clave); } catch (e) {}
}

/* El botón solo se ve si la letra con tiempos ya está cargada: con una letra
   sin tiempos no hay nada que quitar (y sin letra, tampoco). Si la letra
   está BLOQUEADA por «no es la letra», el mismo botón pasa a ser «Restaurar»
   (deshacer directo, sin tener que ponerla a mano). */
/* Traducción de la letra (4.2.0): se guarda el HTML original para volver. */
let _tradBackup = null;
let _tradDe = null;

function letraNoEsPintar(c) {
  const caja = $('letra-no-es');
  if (!caja) return;
  const actual = c || (typeof cancionSonando === 'function' ? cancionSonando() : null);
  const bloqueada = !!(actual && letraEstaBloqueada(actual));
  /* Con letra plana también hay algo que quitar si no es la de la canción:
     el botón se ve siempre que se enseñe alguna letra (12/12/2026). */
  const hayLetra = !!(letraPalabras || letraLineas || letraPlana);
  caja.hidden = !(hayLetra || bloqueada);
  caja.textContent = bloqueada ? t('letra.restaurar') : t('letra.noEs');
  /* El botón de traducir (4.2.0): visible con letra enseñada y no bloqueada;
     si la letra mostrada es la traducción,label pasa a «Ver original». */
  const trad = $('esc-traducir');
  if (trad) {
    trad.hidden = !(hayLetra && !bloqueada);
    const esTraducida = !!(actual && _tradDe === actual.id && _tradBackup !== null);
    trad.textContent = esTraducida ? t('esc.verLetraOriginal') : t('esc.traducirLetra');
  }
  letraDesfasePintar();
}


function letraDesfaseEnganchar() {
  const caja = $('esc-desfase');
  if (!caja) return;
  const menos = $('esc-desfase-menos');
  const mas = $('esc-desfase-mas');
  if (menos && !menos.onclick) menos.onclick = () => letraDesfaseMover(-0.5);
  if (mas && !mas.onclick) mas.onclick = () => letraDesfaseMover(0.5);
  letraDesfasePintar();
}
let audioCtx = null, analizador = null, freq = null, rafEsc = 0;
/* --- medir el tempo y la tonalidad mientras suena (para el AutoMix) ---
   No cuesta nada: se lee el espectro que ya está pasando por el analizador,
   cada 50 ms, durante un rato. Si la medida no es clara, no se guarda. */
let tempoMedidor = null, tempoMidiendo = null, tempoReloj = null;
let salidaSilenciosa = null;   /* donde acaba el grafo cuando solo ANALIZA */
let fuenteAnalizador = null;   /* la copia (captureStream) que alimenta el grafo */

/* La canción que está sonando de verdad. La guarda pintarPlayer(), que es por
   donde pasa todo lo que se pone en pantalla. Hace falta porque el índice de
   la cola no siempre es el de la biblioteca: al reproducir un resultado de
   búsqueda, estado.indice apunta a ESA cola, y leer biblioteca[indice] daba
   otra canción (con su carátula y su letra) en la vista de escucha. */
let fichaActual = null;

function abrirEscucha() {
  if (estado.indice < 0 && !fichaActual) { aviso(t('est.vacio'), true); return; }
  $('escucha').hidden = false;
  /* Las opciones de debajo entran plegadas: la lava manda. Se fuerza aquí
     para no depender de cómo quedaron la vez anterior (Albert, 04/12/2026). */
  const opciones = document.querySelector('.caja-escucha .esc-controles');
  if (opciones) opciones.hidden = true;
  const caja = document.querySelector('.caja-escucha');
  if (caja) caja.classList.remove('pidiendo-opciones');
  actualizarEscucha(fichaActual || cancionSonando());
  if (escModo === 'ecualizador') arrancarEcualizador();
}

function cerrarEscucha() {
  $('escucha').hidden = true;
  /* Al salir, las opciones vuelven a su sitio plegadas: la próxima vez que se
     abra la pantalla, el disco manda otra vez (Albert, 04/12/2026). */
  const opciones = document.querySelector('.caja-escucha .esc-controles');
  if (opciones && !opciones.hidden) opciones.hidden = true;
  const caja = document.querySelector('.caja-escucha');
  if (caja) caja.classList.remove('pidiendo-opciones');
  pararEcualizador();
  cintaParar();                       // el cassette no sigue girando a escondidas
  if (xOndasTimer) { clearInterval(xOndasTimer); xOndasTimer = null; }
}

function actualizarEscucha(c) {
  /* El trozo A-B es de una canción: al cambiar, se quita. */
  abQuitar();
  abPintar();
  if (!c) return;
  djPresentarSiToca(c);          /* el DJ presenta la canción que entra */
  $('esc-titulo').textContent = c.titulo;
  $('esc-artista').textContent = [c.artista, c.album].filter(Boolean).join(' · ');
  xDiscoCancionPintar(c);        // la pastilla de dentro de la vista disco
  calidadPintar(c);      // el sello Hi-Res, si esta canción lo es de verdad
  const img = $('esc-caratula');
  img.onerror = () => { img.onerror = null; img.src = SIN_CARATULA; };
  img.src = portada(c);
  karFondoPoner(c);
  cintaEtiqueta(c);                 // la etiqueta del cassette, al día
  letraDesfaseCargar(c);            // el desfase de la letra de esta canción
  letraNoEsPintar(c);             // el botón «no es esta letra» / restaurar
  cargarLetra(c);
  versosBarraPintar();       // la barra de compartir versos, si hay letra
  if (modoMix) tempoMedirSiCabe(c);   // por si no sabemos su tempo todavía
  pintarEscucha();
  /* El carrusel se repinta al cambiar de canción si su pestaña está
     activa: la central tiene que ser siempre la que suena. */
  if (escModo === 'carrusel') carruselPintar();
  // el modo disco se entera del cambio aquí mismo (si está abierto)
  if (!$('escucha').hidden
      && document.querySelector('.esc-panel[data-modo="disco"].activo')) {
    xDiscoPintar();
    /* La vista Dalí pinta la carátula en un lienzo: no se entera sola del
       cambio (la lava y la rueda sí, leen la foto en cada fotograma). Sin
       esto se quedaba con la de la canción anterior hasta cambiar de vista
       (Albert, 03/12/2026). */
    const panelDisco = document.querySelector('.esc-panel[data-modo="disco"]');
    if (panelDisco && panelDisco.dataset.vista === 'dali') daliPoner(c);
  }
}


function pintarEscucha() {
  $('esc-play').textContent = player.state === SoundDSState.PLAYING ? '⏸' : '▶';
  if (audio.duration) {
    $('esc-progreso').style.width =
      (audio.currentTime / audio.duration * 100).toFixed(2) + '%';
  }
}

/* La caja de letra vive en su CASA (el panel karaoke) y se muda al panel
 * «Letra» con appendChild: como solo puede haber un nodo con ese id, se
 * MUEVE, no se duplica — el texto, el scroll y los tiempos son los mismos. */
function letraPonerEn(panel, antesDe) {
  if (!panel) return;
  ['kar-fondo', 'esc-letra', 'esc-letra-nota'].forEach(id => {
    const n = $(id);
    if (n && n.parentElement !== panel) {
      if (antesDe) panel.insertBefore(n, antesDe); else panel.appendChild(n);
    }
  });
}

/* ---- Coverflow genérico (Albert, 29/12/2026) ----
 * El mismo carrusel de vidrio para inicio, biblioteca, listas y
 * búsqueda: deslizar/tocar laterales SOLO mira carátulas (no reproduce
 * ni resuelve nada); tocar la central confirma (suena / se abre).
 * `extra(c)` puede añadir botones a la central (p. ej. «+ Llista» en
 * búsqueda, que tiene que estar en cada resultado en cualquier vista). */
function coverflowMontar(caja, items, alConfirmar, extra) {
  if (!caja || !items || !items.length) return;
  let centro = 0;
  caja.className = 'cf-caja';
  caja.innerHTML = '<div class="car-escena cf-escena">'
    + '<div class="car-fondo" aria-hidden="true">SOUNDDS</div>'
    + '<div class="car-tarjetas"></div></div>'
    + '<p class="ayuda cf-ayuda">' + esc(t('carrusel.ayuda')) + '</p>';
  const escena = caja.querySelector('.cf-escena');
  const tarjetas = caja.querySelector('.car-tarjetas');
  function pintar() {
    tarjetas.innerHTML = ventanaCarrusel(items.length, centro, 2)
      .map(({ indice, offset }) => {
        const c = items[indice];
        const tr = transformacionCarrusel(offset);
        const estilo = 'transform:translateX(' + tr.x + 'px) rotateY('
          + tr.giroY + 'deg) scale(' + tr.escala + ');z-index:' + tr.capa
          + ';opacity:' + tr.opacidad;
        return '<button type="button" class="car-tarjeta" data-cf-indice="'
          + indice + '" data-cf-offset="' + offset + '" style="' + estilo
          + '" aria-label="' + esc(c.titulo || c.nombre || '') + '">'
          + (offset === 0 ? '<span class="car-estado" aria-hidden="true">▶</span>' : '')
          + '<img src="' + portada(c) + '" alt="" ' + FALLA_CARATULA + '>'
          + '<div class="car-tit">' + esc(c.titulo || c.nombre || '') + '</div>'
          + '<div class="car-art">' + esc(c.artista || c.sub || '') + '</div>'
          + '</button>';
      }).join('')
      + (extra ? '<div class="cf-extra">' + extra(items[centro], centro) + '</div>' : '');
    tarjetas.querySelectorAll('.car-tarjeta').forEach(el => {
      el.onclick = () => {
        if (Date.now() < +(escena.dataset.swipeHasta || 0)) return;
        const indice = parseInt(el.dataset.cfIndice, 10);
        const offset = parseInt(el.dataset.cfOffset, 10);
        if (offset === 0) alConfirmar(items[indice], indice);
        else { centro = indice; pintar(); }   /* solo mirar */
      };
    });
    if (extra) enlazar(tarjetas);
  }
  let x0 = null;
  escena.addEventListener('pointerdown', ev => { x0 = ev.clientX; });
  escena.addEventListener('pointerup', ev => {
    if (x0 === null) return;
    const paso = pasoSwipeCarrusel(ev.clientX - x0);
    x0 = null;
    if (!paso) return;
    escena.dataset.swipeHasta = String(Date.now() + 400);
    const destino = indiceConVuelta(items.length, centro, paso);
    if (destino >= 0) { centro = destino; pintar(); }
  });
  escena.addEventListener('pointercancel', () => { x0 = null; });
  pintar();
}
window.coverflowMontar = coverflowMontar;

/* ---- Carrusel coverflow de vidrio (Albert, 29/12/2026) ----
 * Modelo de navegación (decisión de Albert, 29/12/2026 12:00): deslizar
 * o tocar laterales SOLO mueve las carátulas — no reproduce ni resuelve
 * nada, la que suena sigue sonando y la cabecera no cambia. La canción
 * solo cambia al tocar la tarjeta central; si la central ya es la que
 * suena, play/pausa como el botón esc-play. Así navegar es instantáneo
 * y no hay cadena de resoluciones que romper. */
let _carCentro = null;      /* índice mirado en el carrusel */
let _carSiguiendo = true;   /* mirando la que suena (sigue los cambios) */
function carruselPintar() {
  const caja = $('car-tarjetas');
  if (!caja) return;
  let cola = estado.cola || [];
  let centro = (_carSiguiendo || _carCentro === null
    || !cola[_carCentro]) ? estado.indice : _carCentro;
  /* Cola de una sola canción (o aún sin cola porque se lanzó desde el
     hero de inicio, que no la pone): la central es la que suena, sola
     pero visible (Albert, 29/12/2026: «Carrusel buit»). */
  if (!cola.length || centro < 0 || !cola[centro]) {
    const actual = fichaActual || sonandoAhora || cancionSonando();
    if (!actual) { caja.innerHTML = ''; return; }
    cola = [actual]; centro = 0;
  }
  const sonandoAhora = player.state === SoundDSState.PLAYING;
  const esLaQueSuena = centro === estado.indice;
  caja.innerHTML = ventanaCarrusel(cola.length, centro, 2).map(({ indice, offset }) => {
    const c = cola[indice];
    const tr = transformacionCarrusel(offset);
    /* Sin translateZ ni preserve-3d: en el iPhone de Albert las tarjetas
       no se pintaban (5.0.11). El giro 3D lo da rotateY con la
       perspectiva de la escena. */
    const estilo = 'transform:translateX(' + tr.x + 'px) rotateY(' + tr.giroY
      + 'deg) scale(' + tr.escala + ');'
      + 'z-index:' + tr.capa + ';opacity:' + tr.opacidad;
    /* Quina sona, sempre distingible mentre es navega: la que sona porta
       ⏸ (o ▶ en pausa) i vora marcada, sigui central o lateral; la
       central mirada que no sona porta ▶ = prem per fer-la sonar. */
    const esActual = indice === estado.indice;
    const estadoTxt = (offset === 0 || esActual)
      ? '<span class="car-estado" aria-hidden="true">'
        + (esActual ? (sonandoAhora ? '⏸' : '▶') : '▶') + '</span>' : '';
    return '<button type="button" class="car-tarjeta'
      + (esActual ? ' car-sonando' : '') + '" data-car-indice="' + indice
      + '" data-car-offset="' + offset + '" style="' + estilo + '"'
      + ' aria-label="' + esc(c.titulo) + ' · ' + esc(c.artista) + '">'
      + estadoTxt
      + '<img src="' + portada(c) + '" alt="" ' + FALLA_CARATULA + '>'
      + '<div class="car-tit">' + esc(c.titulo) + '</div>'
      + '<div class="car-art">' + esc(c.artista) + '</div>'
      + '</button>';
  }).join('');
  caja.querySelectorAll('.car-tarjeta').forEach(el => {
    el.onclick = () => {
      const esc = $('car-escena');
      if (esc && Date.now() < +(esc.dataset.swipeHasta || 0)) return;
      const indice = parseInt(el.dataset.carIndice, 10);
      const offset = parseInt(el.dataset.carOffset, 10);
      if (accionToqueCarrusel(offset) === 'playpause') {
        /* Central: confirmar. Si ya es la que suena, play/pausa; si es
           otra, AHORA sí cambia y suena (único camino que resuelve). */
        if (indice === estado.indice) {
          if (player.state === SoundDSState.PLAYING) pausarYGuardar();
          else player.resume();
          carruselPintar();
        } else {
          _carSiguiendo = true; _carCentro = indice;
          mover(indice);
        }
      } else if (indice >= 0) {
        /* Lateral: solo mirar. Ni mover(), ni resolver, ni cabecera. */
        _carCentro = indice;
        _carSiguiendo = indice === estado.indice;
        carruselPintar();
      }
    };
  });
}

/* Deslizar sobre la escena: izquierda avanza, derecha retrocede, con
 * vuelta a la cola. Un deslizamiento corto no hace nada (es un toque). */
function carruselEnganchar() {
  const escena = $('car-escena');
  if (!escena || escena.dataset.conSwipe === '1') return;
  escena.dataset.conSwipe = '1';
  let x0 = null;
  escena.addEventListener('pointerdown', (ev) => { x0 = ev.clientX; });
  escena.addEventListener('pointerup', (ev) => {
    if (x0 === null) return;
    const paso = pasoSwipeCarrusel(ev.clientX - x0);
    x0 = null;
    if (!paso) return;
    /* El click de la tarjeta llega DESPUÉS del swipe: sin esta guarda un
       solo gesto cambiaba dos veces de canción (29/12/2026). */
    escena.dataset.swipeHasta = String(Date.now() + 400);
    const desde = (_carSiguiendo || _carCentro === null)
      ? estado.indice : _carCentro;
    const destino = indiceConVuelta((estado.cola || []).length, desde, paso);
    if (destino >= 0) {
      _carCentro = destino;
      _carSiguiendo = destino === estado.indice;
      carruselPintar();   /* solo carátulas: no suena ni se resuelve nada */
    }
  });
  escena.addEventListener('pointercancel', () => { x0 = null; });
}

function cambiarModoEscucha(m) {
  escModo = m;
  document.querySelectorAll('.esc-modos button').forEach(b =>
    b.classList.toggle('activo', b.dataset.modo === m));
  document.querySelectorAll('.esc-panel').forEach(p =>
    p.classList.toggle('activo', p.dataset.modo === m));
  if (m === 'ecualizador') arrancarEcualizador();
  else if (m !== 'disco') pararEcualizador();
  /* Al entrar en el ecualizador se ABREN sus controles: los botones de ajuste
     (bandas, presets), la radio, el DJ… vivían en «⋯ → Opciones» y en el móvil
     no se veían, así que Albert preguntaba «¿dónde está la opción del
     ecualizador? ¿y todo lo de DJ de casa?» (04/12/2026). */
  const opciones = document.querySelector('.caja-escucha .esc-controles');
  if (opciones) {
    if (m === 'ecualizador') opciones.hidden = false;
    else opciones.hidden = true;
    /* Las BANDAS no se abren solas NUNCA: para eso está su botón («Bandas EQ»).
       Al entrar en la pestaña el panel está cerrado, se haya quedado abierto o
       no (Albert, 04/12/2026: «solo debe aparecer si pulso en Bandas EQ»). */
    const eq = $('esc-eq');
    if (eq) eq.hidden = true;
  }
  if (m === 'analisis') arrancarAnalisis();
  else pararAnalisis();
  /* La letra se muda entre su casa (karaoke) y su pestaña nueva. */
  if (m === 'letra') letraPonerEn(document.querySelector('.esc-panel[data-modo="letra"]'));
  else if (m === 'karaoke') {
    letraPonerEn(document.querySelector('.esc-panel[data-modo="karaoke"]'), $('x-kar'));
  }
  if (m === 'karaoke' || m === 'letra') resaltarLetra();
  if (m === 'carrusel') {
    _carSiguiendo = true; _carCentro = estado.indice;
    carruselEnganchar(); carruselPintar();
  }
  /* El cassette se enciende al entrar en el modo y se apaga al salir. Antes
     vivía en su propio onclick, que la línea de las pestañas de abajo pisaba,
     así que tocar «Cassette» cambiaba de panel pero no arrancaba nada (se veía
     la foto y punto, 30/11/2026). */
  if (m === 'cinta') cintaArrancar(); else cintaParar();
  /* Modo Dalí: la carátula se deshace. Se enciende al entrar y se apaga al
     salir, como el cassette. */
  /* La carátula derritiéndose es el FONDO del modo disco: se enciende al
     entrar y se apaga al salir. Antes vivía en una pestaña propia («Dalí»);
     Albert pidió que fuera aquí, donde se ve de verdad (01/12/2026). */
  if (m !== 'disco') { daliParar(); cintaDevolver(); xVideoSincronizar(); }
  if (m === 'disco') {
    xDiscoPreparar();
    /* El analizador NO se fuerza aquí. En el iPhone meter el audio en el
       grafo hace que iOS lo pare al bloquear la pantalla, y partir una lista
       con la pantalla bloqueada es justo lo que no debe pasar. Si el navegador
       puede copiar el sonido, se arranca igual que antes. */
    if (sePuedeCopiar()) arrancarEcualizador();
    /* La vista se RECUERDA: si estabas en el cubo, vuelves al cubo. */
    xDiscoVista(xVistaDisco);
  } else {
    xLavaParar();
  }
}

/* La caratula de fondo del karaoke. Muy tenue y con velo (va en el CSS):
   se pone la de la cancion que suena y, si es la generica, se quita para no
   dejar un cuadro gris detras de la letra. */
function karFondoPoner(c) {
  const fondo = $('kar-fondo');
  if (!fondo) return;
  const url = c ? portada(c) : '';
  if (!url || url === SIN_CARATULA) { fondo.style.backgroundImage = 'none'; return; }
  fondo.style.backgroundImage = 'url("' + url.replace(/"/g, '%22') + '")';
}

/* ---- modo disco (experiencia 1.x) ----
   El anillo de progreso es el de verdad: se calcula con el tiempo
   reproducido y la duración. Las barras leen el espectro real. */
let xOndasTimer = null;

function xDiscoMedir() {
  /* El anillo se mide contra la ESCENA vertical real (22/12/2026): cabe
     entero dentro sin salirse, sea cual sea el alto de la ventana. */
  const anillo = $('x-disco-anillo');
  const escena = $('x-disco-escena');
  if (!anillo || !escena) return;
  const alto = Math.max(140, Math.min(escena.clientHeight - 90,
                                      escena.clientWidth * 0.84, 330));
  anillo.style.height = alto + 'px';
  anillo.style.width = alto + 'px';
}

function xDiscoPreparar() {
  const anillo = $('x-disco-anillo');
  if (!anillo) return;
  /* El toque para cambiar de vista va en el PANEL entero, no en la lona: en
     las vistas del derretido y del cassette no hay lona que tocar. */
  /* 5.0.17 (Albert): la vista Disc triada es queda. Res de canviar en
     tocar el panell ni sola: només canvia amb el seu control exprés. */
  xDiscoMedir();
  xDiscoPintar();
  if (xOndasTimer) return;                 // ya estaba arrancado
  const caja = $('x-disco-ondas');
  if (caja && !caja.children.length) {
    for (let i = 0; i < 28; i++) caja.appendChild(document.createElement('i'));
  }
  xOndasTimer = setInterval(xDiscoOndas, 90);
}

/* La canción y el artista dentro de la vista, abajo del todo (Albert,
   23/12/2026). Es lo único escrito sobre la imagen: el nombre de la
   vista ya no sale. */
function xDiscoCancionPintar(c) {
  const caja = $('x-disco-cancion');
  if (!caja) return;
  const tit = $('x-disco-cancion-tit');
  const art = $('x-disco-cancion-art');
  if (tit) tit.textContent = c ? (c.titulo || '') : '';
  if (art) art.textContent = c ? (c.artista || '') : '';
  caja.classList.toggle('sin-cancion', !(c && c.titulo));
}

function xDiscoPintar() {
  const anillo = $('x-disco-anillo');
  if (!anillo) return;
  const dur = audio.duration && isFinite(audio.duration) ? audio.duration : 0;
  const pct = dur ? Math.min(1, Math.max(0, (audio.currentTime || 0) / dur)) : 0;
  anillo.style.setProperty('--x-progreso', String(pct));
  const c = sonandoAhora || estado.cola[estado.indice];
  if (c) {
    const cara = $('x-disco-cara');
    if (cara) {
      /* Las portadas de internet suelen ser 16:9: dentro de un disco redondo
         «cover» se las comía por los lados y dejaba la foto CORTADA (29/11/2026).
         Si la imagen es más ancha que alta se ve ENTERA (contain); si es
         cuadrada, llena el disco como siempre. */
      cara.style.objectFit = 'cover';
      cara.onload = () => {
        cara.style.objectFit =
          cara.naturalWidth > cara.naturalHeight ? 'contain' : 'cover';
      };
      cara.src = portada(c);
    }
    /* Título y artista dentro de la vista, abajo del todo, en pastilla
       legible (Albert, 23/12/2026). Nada más escrito sobre la imagen. */
    xDiscoCancionPintar(c);
  }
}

/* Las barras: el espectro de verdad si está disponible; si no, una respiración
   suave que NUNCA inventa datos (se ve que es decoración, no información). */
function xDiscoOndas() {
  const barras = document.querySelectorAll('#x-disco-ondas i');
  if (!barras.length) return;
  let datos = null;
  if (analizador && !audio.paused) {
    try {
      if (!xDiscoOndas.freq || xDiscoOndas.freq.length !== analizador.frequencyBinCount) {
        xDiscoOndas.freq = new Uint8Array(analizador.frequencyBinCount);
      }
      analizador.getByteFrequencyData(xDiscoOndas.freq);
      datos = xDiscoOndas.freq;
    } catch (e) { datos = null; }
  }
  barras.forEach((b, i) => {
    let v;
    if (datos) {
      const trozo = Math.floor(datos.length / barras.length);
      let suma = 0;
      for (let k = 0; k < trozo; k++) suma += datos[i * trozo + k] || 0;
      v = (suma / Math.max(1, trozo)) / 255;
    } else {
      v = 0.12 + 0.06 * Math.sin((Date.now() / 320) + i / 2);
    }
    b.style.height = Math.max(4, Math.round(v * 34)) + 'px';
    b.style.opacity = String(0.45 + v * 0.55);
  });
}

/* El analizador lo comparten el ecualizador, la lava y el análisis: se crea
   una sola vez y no se cierra nunca (cerrarlo cortaría el sonido). */
/* En el iPhone el audio NO puede pasar por el motor de WebAudio: si lo hace,
   iOS suspende ese motor al bloquear la pantalla y la música SE CORTA. En
   Chrome y Android se puede COPIAR el sonido (captureStream) y no pasa nada.

   Regla: donde haga falta analizar, se analiza SOLO si se puede copiar el
   sonido SIN meter el reproductor en el grafo. Donde no, el audio va directo a
   los altavoces y no se corta NUNCA —que es lo que importa— y las barras se
   quedan en reposo (Albert, 01/12/2026: «sobre todo que al tener bloqueo de
   pantalla no se corte la reproducción, eso es vital»). */
function sePuedeCopiar() {
  return typeof audio.captureStream === 'function';
}

/* `pedido` = el usuario ha abierto a mano algo que necesita medir el sonido
   (el ecualizador, el análisis, el karaoke puntuado). En ese caso se acepta el
   compromiso y se avisa una vez. */
let _avisoGrafo = false;
function tempoParar() {
  if (tempoReloj) { clearInterval(tempoReloj); tempoReloj = null; }
  tempoMedidor = null;
  tempoMidiendo = null;
}

/* Se llama cada vez que empieza una canción. Si ya sabemos su tempo, nanai.

   `suave` = no fuerces el grafo de audio. En el iPhone el sonido sale POR el
   grafo de Web Audio y si iOS lo suspende la canción corre y no suena
   (Albert, 11/12/2026): medir el tempo al darle al play NO puede ser el
   motivo de encender el grafo en un móvil que no puede copiar el sonido.
   En escritorio y Android (captureStream) el grafo es inocuo y se enciende
   igual. El modo mix pierde medidas en el iPhone hasta que se abre la vista
   de escucha o el karaoke: es el precio de que suene. */
function tempoMedirSiCabe(c, suave) {
  if (!c || !c.id || bpmDe(c)) { tempoParar(); return; }
  const id = String(c.id);
  if (tempoMidiendo === id) return;
  tempoParar();
  /* El analizador lo crea el karaoke si hace falta; si no hay forma de medir,
     se queda sin medir y no pasa nada. */
  asegurarAnalizador(!suave);
  if (!analizador) return;
  try {
    tempoMedidor = new MedidorTempo(analizador, audioCtx);
    tempoMedidor.empezar();
    tempoMidiendo = id;
    let seguros = 0;
    tempoReloj = setInterval(() => {
      if (!tempoMedidor || audio.paused) return;
      const vivo = tempoMedidor.punto();
      if (!vivo) return;
      seguros += 1;
      if (segundosDeMedida() > 75 || (tempoMedidor.bastante() && seguros % 20 === 0)) {
        tempoGuardar(id, c);
      }
    }, 50);
  } catch (e) {
    tempoParar();
  }
}

function segundosDeMedida() {
  return tempoMedidor ? tempoMedidor.segundos() : 0;
}

async function tempoGuardar(id, c) {
  const m = tempoMedidor;
  if (!m) return;
  tempoParar();
  const r = m.resultado();
  /* Sin medida clara no se guarda nada: un tempo inventado estropearía la
     mezcla, que es peor que no tenerlo. */
  if (!r.bpm || r.confianza_bpm < 0.25) return;
  try {
    await api('/api/cancion-tempo', { id: id, bpm: r.bpm,
                                      tonalidad: r.tonalidad, modo: r.modo,
                                      confianza: r.confianza_bpm });
    /* Se apunta en la copia local para no volver a medirla. */
    const i = biblioteca.findIndex(x => x.id === id);
    if (i >= 0) {
      biblioteca[i] = Object.assign({}, biblioteca[i], {
        bpm: r.bpm, tonalidad: r.tonalidad
      });
    }
  } catch (e) { /* sin red: otra vez será */ }
}

function asegurarAnalizador(pedido) {
  if (analizador) return;
  if (!sePuedeCopiar() && !pedido) return;     // ni se intenta
  try {
    if (!audioCtx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (AC) {
        audioCtx = new AC();
        try {
          audioCtx.addEventListener('statechange', () => {
            if (audioCtx.state === 'interrupted') { _ctxEstuvoInterrumpido = true; pausaPorInterrupcionSistema(); }
            else if (audioCtx.state === 'running') {
              setTimeout(reanudarTrasInterrupcion, 300);
            }
          });
        } catch (e) {}
        /* Chrome y Android pueden COPIAR el sonido del reproductor sin entrar
           en su camino (captureStream): la canción sigue saliendo DIRECTA a
           los altavoces y no se para al bloquear la pantalla. Antes el
           reproductor entraba entero en el grafo y Android suspendía ese
           grafo al bloquear: la canción se paraba de golpe y no volvía
           (incidencia del 29/11/2026). En el iPhone no existe captureStream
           y el reproductor entra en el grafo como siempre. */
        let fuente = null, capturado = false;
        if (typeof audio.captureStream === 'function') {
          try {
            fuente = audioCtx.createMediaStreamSource(audio.captureStream());
            capturado = true;
          } catch (e) { fuente = null; }
        }
        if (!fuente) fuente = audioCtx.createMediaElementSource(audio);
        analizador = audioCtx.createAnalyser();
        /* 2048 y no 128: con 128 bandas cada banda son 344 Hz y no se puede
           estimar por dónde va la voz; con 2048 son 21 Hz, que es lo que
           necesita el karaoke puntuado para comparar tu tono con el de la
           canción. Las barras del ecualizador siguen viendo lo mismo. */
        analizador.fftSize = 2048;
        analizador.smoothingTimeConstant = 0.6;
        /* Ventana de decibelios de música. Con la de por omisión (máx. -30 dB)
           una canción al volumen normal satura: todo el espectro salía al 100 %
           y las medidas no distinguían nada. */
        analizador.minDecibels = -75;
        analizador.maxDecibels = -12;
        fuenteAnalizador = fuente;
        fuente.connect(analizador);
        if (capturado) {
          /* El sonido se COPIÓ: la salida del grafo tiene que ir al silencio.
             Si llegara a los altavoces, la canción sonaría dos veces. */
          salidaSilenciosa = audioCtx.createGain();
          salidaSilenciosa.gain.value = 0;
          analizador.connect(salidaSilenciosa);
          salidaSilenciosa.connect(audioCtx.destination);
        } else {
          analizador.connect(audioCtx.destination);
        }
        freq = new Uint8Array(analizador.frequencyBinCount);
      }
    }
    /* Si el contexto queda suspendido, el audio no suena: se reanuda ya. */
    if (audioCtx && audioCtx.state === 'suspended') audioCtx.resume();
  } catch (e) {
    console.warn('[SoundDS] analizador no disponible:', e);
    analizador = null;
  }
}

/* En el iPhone el sonido sale POR el grafo de Web Audio (no hay captureStream):
   cuando la pantalla se bloquea, iOS suspende ese grafo y la canción se queda
   muda MIENTRAS el reproductor sigue contando —«arranca, corre el tiempo y no
   suena; desbloqueo y la vuelvo a poner y entonces sí» (Albert, 04/12/2026)—.
   Se vigila y se reanuda solo: al volver a ver la página, al darle a play y
   cada pocos segundos. */
function audioCtxDespertar() {
  if (_interrupcionSistema) return;   /* llamada en curso: no resucitar */
  if (_esAndroid && document.hidden && salidaSilenciosa) return;
  if (audioCtx && (audioCtx.state === 'suspended'
        || audioCtx.state === 'interrupted')
      && audio && !audio.paused) {
    audioCtx.resume().catch(() => {});
  }
}
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) audioCtxDespertar();
});
audio.addEventListener('play', audioCtxDespertar);

/* ---- Android: bloquear la pantalla NO puede parar la canción ----
   Albert, 22/12/2026: «Amb el bloqueig de pantalla, s'apaga la cançó».
   Nada en la app llama a pause() al esconderse; los sospechosos son los
   grafos WebAudio que conviven con el elemento:
   1) el analizador alimentado por captureStream (tempo/ecualizador en
      Android): si Chrome suspende ese contexto al bloquear, la copia
      puede arrastrar al elemento. Como el sonido sale DIRECTO a los
      altavoces (salidaSilenciosa), al esconderse se suelta la copia y se
      suspende el grafo; al volver se reconecta. Si el elemento fuera
      POR el grafo (sin salidaSilenciosa, iPhone), no se toca nada:
      suspenderlo sí cortaría el sonido.
   2) el oscilador casi inaudible que mantiene la sesión: en Android se
      suspende limpiamente al esconderse y se reanuda al volver (en iOS
      se deja como estaba: allí es el que mantiene el permiso).
   Y una red de seguridad: si aun así el sistema pausa la canción con la
   pantalla bloqueada y la persona no había pausado (la pausa a mano y la
   de la pantalla de bloqueo ponen _quiereSonar a false), se reanuda una
   vez. Sin elemento silencioso en bucle: eso ya nos costó el 21/12. */
const _esAndroid = /android/i.test(navigator.userAgent || '');
let _reanudacionesBloqueo = 0;
document.addEventListener('visibilitychange', () => {
  if (!_esAndroid) return;
  if (document.hidden) {
    if (salidaSilenciosa && fuenteAnalizador && analizador) {
      try { fuenteAnalizador.disconnect(analizador); } catch (e) {}
    }
    if (salidaSilenciosa && audioCtx && audioCtx.state === 'running') {
      audioCtx.suspend().catch(() => {});
    }
    if (window.__silencio && window.__silencio.state === 'running') {
      window.__silencio.suspend().catch(() => {});
    }
  } else {
    if (salidaSilenciosa && fuenteAnalizador && analizador) {
      try { fuenteAnalizador.connect(analizador); } catch (e) {}
    }
    audioCtxDespertar();
    if (window.__silencio && window.__silencio.state !== 'running'
        && audio && !audio.paused) {
      window.__silencio.resume().catch(() => {});
    }
  }
});
audio.addEventListener('playing', () => { _reanudacionesBloqueo = 0; });
audio.addEventListener('pause', () => {
  if (!_esAndroid || !document.hidden) return;
  if (_interrupcionSistema) return;  /* llamada: manda la interrupción */
  if (!_quiereSonar || _micPidiendo || audio.ended) return;
  if (!audio.currentSrc || _reanudacionesBloqueo >= 2) return;
  _reanudacionesBloqueo++;
  setTimeout(() => {
    if (_quiereSonar && audio.paused && !audio.ended) {
      try { player.resume(); } catch (e) {}
    }
  }, 600);
});

/* ---- ecualizador: lee el espectro real del audio ---- */
function arrancarEcualizador() {
  const cv = $('esc-canvas');
  if (!cv) return;
  asegurarAnalizador(true);          // el usuario lo ha pedido
  /* Si no se puede medir sin romper la reproducción, se dice una vez: el
     usuario decide si le compensan las barras. */
  if (!analizador && !_avisoGrafo) {
    _avisoGrafo = true;
    aviso(t('an.sinAudio'), true);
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

    /* Las barras se cuentan, no se sacan del analizador: con fftSize 2048 hay
       1024 bandas, y 1024 barras en un móvil son 0,2 px cada una: una masa
       uniforme en la que no se ve NADA (Albert, 01/12/2026). Se agrupan en
       BARRAS barras por media, así cada una se ve de verdad. */
    const BARRAS = 40;
    if (analizador) analizador.getByteFrequencyData(freq);
    const n = analizador ? freq.length : 0;
    const br = w / BARRAS;
    for (let i = 0; i < BARRAS; i++) {
      let v;
      if (analizador && n) {
        /* Media de las bandas que agrupa esta barra (reparto lineal: las
           altas, que es donde están los agudos y la voz, no se comen entre
           ellas). */
        /* Repartiment logarítmic (5.0.17): lineal deixava mitja pantalla
           en punts perquè les bandes altes gairebé no tenen energia. */
        const desde = Math.floor(Math.pow(n, i / BARRAS));
        const hasta = Math.max(desde + 1,
          Math.floor(Math.pow(n, (i + 1) / BARRAS)));
        let suma = 0, pico = 0;
        for (let k = desde; k < hasta && k < n; k++) {
          suma += freq[k]; if (freq[k] > pico) pico = freq[k];
        }
        v = Math.max(suma / Math.max(1, hasta - desde), pico * 0.72) / 255;
        /* Sin sonido (o con música muy suave) las barras se quedaban en cero
           y parecía que el ecualizador no funcionaba. Un suelo visible. */
        v = Math.max(v, 0.06);
      } else {
        /* Sin analizador (todavía no suena nada) se dibuja el ecualizador
           ESTÁNDAR: una campana que se ve de sobra para saber que ahí está,
           y no un hueco vacío. */
        v = 0.22 + 0.30 * Math.exp(-Math.pow((i - BARRAS * 0.32) / (BARRAS * 0.22), 2));
      }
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

/* ---- análisis de lo que suena -----------------------------
   Todo se calcula AQUÍ, sobre el espectro real del reproductor. Nada sale de
   una base de datos ni se inventa: si el navegador no deja analizar el audio,
   se dice y no se enseña ningún número.

   Las funciones de medida son PURAS (reciben el espectro y devuelven números)
   para que se puedan probar sin sonido: tests/test_analisis.js. */
const AN_MUESTRAS = 43;          // filas de historia que se guardan

let anRaf = 0;
let anHistoria = [];             // espectros ya doblados (barras finas)
let anGolpes = [];               // marcas de tiempo de los golpes vistos
let anUltimaEnergia = 0;
let anEspectroAnterior = null;
let anFlujos = [];
let anCacheDom = null;
let anUltimoPintado = 0;
let anUltimoPulso = null;       // último pulso medido (lo reutiliza el vigía)

/** Energía, brillo y reparto de frecuencias de un espectro (0..255 por banda).
    Devuelve todo entre 0 y 1, para que las pantallas no dependan del volumen. */
function xRasgosDeEspectro(espectro) {
  if (!espectro || !espectro.length) return null;
  let suma = 0;
  for (let i = 0; i < espectro.length; i++) suma += espectro[i] / 255;
  return { energia: Math.min(1, suma / espectro.length) };
}

/** Reparto de la energía en tres bandas, EN PORCENTAJE de lo que suena.
    Graves + medios + agudos sumen 1: así se ve de verdad cómo es el sonido
    («79 % graves, 20 % medios, 1 % agudos») en vez de tres volúmenes que no
    se pueden comparar entre sí. */
function xBandasDeEspectro(espectro) {
  if (!espectro || !espectro.length) return null;
  const trozo = Math.floor(espectro.length / 3);
  const suma = (desde, hasta) => {
    let s = 0;
    for (let i = desde; i < hasta; i++) s += espectro[i] || 0;
    return s;
  };
  const g = suma(0, trozo);
  const m = suma(trozo, trozo * 2);
  const a = suma(trozo * 2, espectro.length);
  const total = g + m + a;
  if (total <= 0) return { graves: 0, medios: 0, agudos: 0 };
  return { graves: g / total, medios: m / total, agudos: a / total };
}

/** El flujo espectral: cuánto SUBE el sonido de un fotograma al siguiente.
    Es la forma habitual de detectar un golpe: no vale el volumen total (una
    canción entera puede sonar fuerte), vale el CAMBIO. */
function xFlujoEspectral(anterior, actual) {
  if (!anterior || !actual || !anterior.length || anterior.length !== actual.length)
    return 0;
  let suma = 0;
  for (let i = 0; i < actual.length; i++) {
    const sube = (actual[i] - anterior[i]) / 255;
    if (sube > 0) suma += sube;
  }
  return suma / actual.length;
}

/** El umbral para considerar que un flujo ES un golpe: la media de los flujos
    recientes más un margen. Así se adapta solo a una canción suave o a una
    bestia, sin números fijos que valgan para una y no para la otra. */
function xUmbralFlujo(flujos) {
  if (!flujos || !flujos.length) return null;
  const ultimos = flujos.slice(-120);
  const media = ultimos.reduce((a, b) => a + b, 0) / ultimos.length;
  const desv = Math.sqrt(ultimos.reduce((a, b) => a + (b - media) ** 2, 0)
                         / ultimos.length);
  return Math.max(media + desv * 1.4, media * 2.2, 0.0008);
}

/** El pulso, a partir del tiempo QUE PASA entre golpe y golpe.
    Con la mediana: un golpe perdido o uno de más no cambian la medida.
    Si hay pocos intervalos o la medida cae fuera de lo que da una canción
    (45–220 ppm), devuelve null: no se inventa un número. */
function xPulsoDeIntervalos(intervalos) {
  if (!Array.isArray(intervalos) || intervalos.length < 5) return null;
  const buenos = intervalos.filter(x => typeof x === 'number' && x > 0)
                           .sort((a, b) => a - b);
  if (buenos.length < 5) return null;
  const medio = (buenos.length % 2)
    ? buenos[(buenos.length - 1) / 2]
    : (buenos[buenos.length / 2 - 1] + buenos[buenos.length / 2]) / 2;
  if (medio <= 0) return null;
  // La medida solo vale si los intervalos se parecen entre sí. Si la mitad
  // están lejos de la mediana, lo que hay ahí no es un pulso: es ruido.
  const parecidos = buenos.filter(x => x > medio * 0.78 && x < medio * 1.28);
  if (parecidos.length < Math.ceil(buenos.length * 0.5)) return null;
  const ppm = Math.round(60000 / medio);
  return (ppm >= 45 && ppm <= 220) ? ppm : null;
}

/** Los intervalos entre los golpes de los últimos segundos, en milisegundos. */
function xIntervalosDeGolpes(veces, ahora, ventana) {
  const dentro = (veces || []).filter(t => ahora - t <= ventana);
  const intervalos = [];
  for (let i = 1; i < dentro.length; i++) intervalos.push(dentro[i] - dentro[i - 1]);
  return intervalos;
}

/** Frase corta que describe lo medido, sin adjetivos inventados. */
function xFraseAnalisis(r, bandas) {
  if (!r) return t('an.sinDatos');
  const trozos = [];
  if (r.energia < 0.12) trozos.push(t('an.tranquilo'));
  else if (r.energia < 0.3) trozos.push(t('an.suave'));
  else if (r.energia < 0.55) trozos.push(t('an.movido'));
  else trozos.push(t('an.muyMovido'));
  if (bandas) {
    if (bandas.agudos > 0.42 && bandas.medios < 0.34) trozos.push(t('an.brillante'));
    else if (bandas.graves > 0.42) trozos.push(t('an.conGraves'));
  }
  return trozos.join(' · ');
}

function xAnMedirDom() {
  if (anCacheDom) return anCacheDom;
  anCacheDom = {
    energia: $('x-an-energia'), brillo: $('x-an-brillo'),
    graves: $('x-an-graves'), medios: $('x-an-medios'),
    agudos: $('x-an-agudos'), pulso: $('x-an-pulso'),
    nota: $('x-an-nota'), lona: $('x-an-lona'),
  };
  return anCacheDom;
}

function arrancarAnalisis() {
  const dom = xAnMedirDom();
  if (!dom.lona || !$('x-an-datos')) return;
  pararEcualizador();
  /* El analizador lo crea el ecualizador (compartido con la lava): si no
     existe, no hay medida que hacer y se dice. */
  asegurarAnalizador(true);          // la pestaña Análisis se abre a mano
  if (!analizador) {
    dom.nota.textContent = t('an.sinAudio');
    return;
  }
  anHistoria = [];
  anGolpes = [];
  anFlujos = [];
  anEspectroAnterior = null;
  anUltimaEnergia = 0;
  cancelAnimationFrame(anRaf);
  const ctx = dom.lona.getContext('2d');
  /* Con el suavizado del ecualizador (0.78) la envolvente tarda en cambiar y
     los golpes se cuentan de menos: mientras se analiza se baja. Se deja como
     estaba al salir, porque la lava y el ecualizador lo leen a su gusto. */
  analizador.smoothingTimeConstant = 0.45;
  const dibuja = () => {
    anRaf = requestAnimationFrame(dibuja);
    if (!analizador) return;
    analizador.getByteFrequencyData(freq);
    if (!analizador) return;
    const bandas = xBandasDeEspectro(freq);
    if (!bandas) return;
    const r = xRasgosDeEspectro(freq);
    const brillo = bandas.agudos;      // brillo = energía en los agudos
    anHistoria.push({ energia: r.energia, bandas });
    if (anHistoria.length > AN_MUESTRAS) anHistoria.shift();
    /* Un golpe: el sonido SUBE de golpe respecto del fotograma anterior,
       por encima de lo que es normal en este tramo de la canción. */
    const flux = xFlujoEspectral(anEspectroAnterior, freq);
    anEspectroAnterior = freq.slice();
    anFlujos.push(flux);
    if (anFlujos.length > 240) anFlujos.shift();
    const umbral = xUmbralFlujo(anFlujos);
    if (umbral !== null && flux > umbral) anGolpes.push(performance.now());
    anUltimaEnergia = r.energia;
    if (anGolpes.length > 200) anGolpes.shift();

    // la lona: espectro de ahora + la energía de los últimos segundos
    const dpr = window.devicePixelRatio || 1;
    const w = dom.lona.clientWidth || 320;
    const h = Math.max(120, Math.round((dom.lona.clientHeight || 180)));
    if (dom.lona.width !== Math.round(w * dpr) || dom.lona.height !== Math.round(h * dpr)) {
      dom.lona.width = Math.round(w * dpr);
      dom.lona.height = Math.round(h * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    // barras del espectro
    const n = Math.min(48, freq.length);
    const br = w / n;
    for (let i = 0; i < n; i++) {
      const v = freq[Math.floor(i * freq.length / n)] / 255;
      const bh = Math.max(3, v * (h - 18));
      const g = ctx.createLinearGradient(0, h - bh, 0, h);
      g.addColorStop(0, 'rgba(56,224,178,.95)');
      g.addColorStop(1, 'rgba(56,224,178,.25)');
      ctx.fillStyle = g;
      ctx.fillRect(i * br + br * 0.18, h - bh, br * 0.64, bh);
    }
    // la historia: línea de energía
    if (anHistoria.length > 2) {
      ctx.beginPath();
      anHistoria.forEach((fila, i) => {
        const x = (i / (AN_MUESTRAS - 1)) * w;
        const y = h - 4 - fila.energia * (h - 20);
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      });
      ctx.strokeStyle = 'rgba(143,116,255,.85)';
      ctx.lineWidth = 1.6;
      ctx.stroke();
    }

    // los números, cuatro veces por segundo (no en cada fotograma)
    const ahora = performance.now();
    if (ahora - anUltimoPintado < 250) return;
    anUltimoPintado = ahora;
    const pct = (v) => Math.round(Math.max(0, Math.min(1, v)) * 100) + ' %';
    /* 5.0.17: valors estables, mai falsos. Energia/bandes = mitjana de
       l'historial recent; pulso només si dues mesures seguides coincideixen
       (±12 %) i dins 50–180: un 195 d'un sol cop no es mostra com a cert. */
    const hist = anHistoria.slice(-24);
    const media = (fn) => hist.reduce((a, x) => a + fn(x), 0) / Math.max(1, hist.length);
    const eMedia = media(x => x.energia);
    const bMedia = { graves: media(x => x.bandas.graves),
                     medios: media(x => x.bandas.medios),
                     agudos: media(x => x.bandas.agudos) };
    dom.energia.textContent = pct(eMedia);
    dom.brillo.textContent = pct(bMedia.agudos);
    dom.graves.textContent = pct(bMedia.graves);
    dom.medios.textContent = pct(bMedia.medios);
    dom.agudos.textContent = pct(bMedia.agudos);
    const ahoraMs = performance.now();
    const pulsoCrudo = xPulsoDeIntervalos(
      xIntervalosDeGolpes(anGolpes, ahoraMs, 8000));
    let pulso = null;
    if (pulsoCrudo && pulsoCrudo >= 50 && pulsoCrudo <= 180) {
      if (anUltimoPulso && Math.abs(pulsoCrudo - anUltimoPulso)
            <= anUltimoPulso * 0.12) pulso = pulsoCrudo;
      anUltimoPulso = pulsoCrudo;
    }
    dom.pulso.textContent = pulso ? String(pulso) : t('an.pulsoMidiendo');
    dom.nota.textContent = (pulso ? pulso + ' ' + t('an.ppmAbrev') + ' · ' : '')
      + xFraseAnalisis({ energia: eMedia }, bMedia);
  };
  dibuja();
}

function pararAnalisis() {
  if (anRaf) cancelAnimationFrame(anRaf);
  anRaf = 0;
  anHistoria = [];
  anGolpes = [];
  anFlujos = [];
  anEspectroAnterior = null;
  /* El suavizado vuelve a donde estaba: lo comparten lava y ecualizador. */
  if (analizador && analizador.smoothingTimeConstant !== 0.78) {
    analizador.smoothingTimeConstant = 0.78;
  }
}

/* ---- el vigía de medidas -------------------------------------------
   Mientras suena una canción, cada 5 segundos se mide de verdad lo que está
   sonando (energía, reparto en bandas, pulso) y se guarda en el servidor. Con
   eso se puede luego saber cómo es una canción de verdad —y que el DJ no tenga
   que adivinarlo— y enseñarlo en «Conoce esta canción».

   Cuesta cuatro lecturas por minuto del analizador: no se dibuja nada con
   ellas, así que no gasta batería de más. Si no se puede medir, no se manda
   nada: aquí no se inventa. */
const VIGIA_CADA = 5000;          // ms entre medidas
const VIGIA_A_LA_VEZ = 6;         // medidas juntas por envío (= cada 30 s)

let vigiaTimer = 0;
let vigiaPendientes = [];
let vigiaPara = null;             // id de la canción que está midiendo

function vigiaMedir() {
  /* El vigía NUNCA crea el grafo de audio. `createMediaElementSource`
     redirige el sonido del reproductor por Web Audio, y en el iPhone el
     sistema SUSPENDE ese contexto en cuanto se bloquea la pantalla: la
     música se corta y solo vuelve al darle otra vez al play (incidencia del
     29/11/2026, regresión de la 0.26.35). Hasta la 0.26.34 el grafo solo se
     creaba al abrir el ecualizador, y por eso la música seguía sonando con
     la pantalla bloqueada. Aquí solo se mide si el grafo YA existe, es decir
     si alguién está usando una vista que lo necesita de verdad. */
  if (!analizador) return null;
  analizador.getByteFrequencyData(freq);
  const r = xRasgosDeEspectro(freq);
  const bandas = xBandasDeEspectro(freq);
  if (!r || !bandas) return null;
  /* El pulso hace falta medirlo con calma: no se calcula en cada muestra del
     vigía (sería mentir con cuatro datos). Solo se guarda cuando el modo
     Análisis lo tenía ya medido. */
  const c = estado.cola[estado.indice];
  if (!c) return null;
  return { id: c.id, energia: r.energia, graves: bandas.graves,
           medios: bandas.medios, agudos: bandas.agudos,
           pulso: (anUltimoPulso || null) };
}

function vigiaEnviar(forzar) {
  if (!vigiaPendientes.length) return;
  if (!forzar && vigiaPendientes.length < VIGIA_A_LA_VEZ) return;
  const lote = vigiaPendientes.splice(0, 12);
  api('/api/medir', { medidas: lote }).catch(() => {
    /* Si no se puede enviar, se descarta: son medidas, no hay obligación de
       guardarlas y no se bloquea la música por esto. */
  });
}

function vigiaArrancar() {
  vigiaParar();
  vigiaPara = (estado.cola[estado.indice] || {}).id || null;
  vigiaTimer = setInterval(() => {
    const c = estado.cola[estado.indice];
    if (!c) { vigiaParar(); return; }
    if (c.id !== vigiaPara) {
      /* Ha cambiado la canción: lo medido antes viaja ya, y se empieza a
         medir la nueva. */
      vigiaEnviar(true);
      vigiaPara = c.id;
      vigiaPendientes = [];
    }
    if (audio.paused) return;                 // en pausa no se mide
    const m = vigiaMedir();
    if (m) { vigiaPendientes.push(m); }
    vigiaEnviar(false);
  }, VIGIA_CADA);
}

function vigiaParar() {
  if (vigiaTimer) { clearInterval(vigiaTimer); vigiaTimer = 0; }
  vigiaEnviar(true);
  vigiaPendientes = [];
}

/* ---- karaoke: sincronizar la letra con el sonido ----
   Cuando la letra llega sin tiempos, se alinea con la canción aquí mismo
   (js/alinear-letra.js). Nada sale a internet salvo para guardarla ya
   sincronizada en el servidor de casa. */
async function sincronizarLetra(c, textoPlano) {
  if (!window.AlinearLetra || !textoPlano) return null;
  const src = audio.currentSrc || audio.src || '';
  if (!src) return null;
  try {
    // El audio en crudo: para poder medirlo hace falta la onda entera.
    const resp = await fetch(src, { cache: 'no-store' });
    if (!resp.ok) return null;
    const buf = await resp.arrayBuffer();
    const dur = (audio.duration && isFinite(audio.duration))
      ? audio.duration : 0;
    let res = null;
    try {
      res = await window.AlinearLetra.alinear(textoPlano, buf,
                                              audioCtx ? audioCtx.sampleRate
                                                       : 44100, dur);
    } catch (e) { res = null; }
    if (res && res.lrc) {
      const lineas = parseLRC(res.lrc);
      if (lineas.length) {
        letraLineas = lineas;
        return res.lrc;
      }
    }
  } catch (e) {}
  return null;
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

/* ================= LETRA PALABRA POR PALABRA (mejora 12) =================
 * El karaoke de siempre marcaba la FRASE. Esto marca cada PALABRA.
 *
 * De dónde salen los tiempos de cada palabra:
 *   1. si la letra viene en LRC ENRIQUECIDO —el estándar para esto, con las
 *      marcas `<mm:ss.cc>` dentro de la línea—, se usan esos;
 *   2. si no, se REPARTEN dentro de la frase según lo que ocupa cada palabra
 *      (los caracteres). No es el tiempo real de cada palabra, pero el
 *      resultado se lee como un karaoke de verdad y funciona con todas las
 *      letras que ya tenemos.
 *
 * Si algún día se quiere el tiempo real de cada palabra, es cuestión de
 * guardar LRC enriquecido: el pintado ya está hecho. */
function parseLRCpalabras(txt) {
  const salida = [];
  const lineasCrudas = (txt || '').split(/\r?\n/);
  const tiemposLinea = lineasCrudas.map(linea => {
    const m = linea.match(/\[(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?\]/);
    return m ? (+m[1]) * 60 + (+m[2]) + (m[3] ? Number('0.' + m[3]) : 0) : null;
  });
  lineasCrudas.forEach((linea, indiceLinea) => {
    const marcas = [...linea.matchAll(/\[(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?\]/g)];
    if (!marcas.length) return;
    const t = (+marcas[0][1]) * 60 + (+marcas[0][2]) +
              (marcas[0][3] ? Number('0.' + marcas[0][3]) : 0);
    /* Las palabras con su tiempo, si la línea las trae. */
    const palabrasMarcadas = [...linea.matchAll(
      /<(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?>\s*([^<]*?)\s*(?=<|$)/g)]
      .map(m => ({
        t: (+m[1]) * 60 + (+m[2]) + (m[3] ? Number('0.' + m[3]) : 0),
        texto: m[4].trim()
      })).filter(p => p.texto);
    /* El texto limpio de la línea, para el reparto. */
    const texto = linea.replace(/\[[^\]]*\]/g, '')
                       .replace(/<[^>]*>/g, ' ')
                       .replace(/\s+/g, ' ').trim();
    if (!texto) return;

    let palabras;
    if (palabrasMarcadas.length) {
      palabras = palabrasMarcadas;
    } else {
      /* Reparto: a cada palabra le toca su trozo de la frase según sus
         caracteres, con un mínimo para que ninguna desaparezca. */
      const trozos = texto.split(/\s+/).filter(Boolean);
      /* La duración de la frase: hasta la marca siguiente, o 4 s si es la
         última (no se sabe cuánto dura). */
      const sig = marcas[1];
      let dur = sig ? ((+sig[1]) * 60 + (+sig[2]) + (sig[3] ? Number('0.' + sig[3]) : 0)) - t : 0;
      if (!(dur > 0.3)) {
        const sigT = tiemposLinea.slice(indiceLinea + 1).find(x => x !== null && x > t);
        dur = sigT ? Math.min(12, sigT - t) : 4;
      }
      const total = trozos.reduce((n, w) => n + w.length, 0) || 1;
      let acum = 0;
      palabras = trozos.map((w, i) => {
        const desde = t + (dur * acum / total);
        acum += w.length;
        return { texto: w, t: desde };
      });
    }
    salida.push({ t, texto, palabras });
  });
  return salida;
}

/* Pintar la letra con cada palabra en su span, para poder marcarla. */
function letraHTMLpalabras(lineas) {
  return lineas.map((l, i) =>
    `<p data-i="${i}">` + l.palabras.map((w, j) =>
      `<span data-j="${j}">${esc(w.texto)}</span>`).join(' ') + `</p>`).join('');
}

/* Marcar la palabra que toca. Se llama en cada «timeupdate». */
function letraMarcarPalabra() {
  const caja = $('esc-letra');
  if (!caja || !letraPalabras || !letraPalabras.length) return;
  const ahora = tiempoLetra();
  let i = -1, j = -1;
  for (let k = 0; k < letraPalabras.length; k++) {
    const l = letraPalabras[k];
    if (l.t > ahora + 0.05) break;
    i = k;
    for (let m = 0; m < l.palabras.length; m++) {
      if (l.palabras[m].t <= ahora + 0.05) j = m; else break;
    }
  }
  if (i === letraMarcada.i && j === letraMarcada.j) return;
  letraMarcada = { i, j };
  const ps = caja.children;
  for (let k = 0; k < ps.length; k++) {
    const p = ps[k];
    const esp = p.children;
    for (let m = 0; m < esp.length; m++) {
      const en = (k < i) || (k === i && m <= j);
      esp[m].classList.toggle('dicha', k < i);
      esp[m].classList.toggle('canta', k === i && m === j);
      if (en) esp[m].classList.add('vista'); else esp[m].classList.remove('vista');
      if (k === i && m === j) {
        /* `l` era de l'altre bucle: fora d'àmbit, ReferenceError en
           cada timeupdate amb lletra per paraules (Albert, 29/12/2026). */
        const linea = letraPalabras[k];
        const ini = linea.palabras[m].t;
        const fin = (linea.palabras[m + 1] && linea.palabras[m + 1].t) ||
          ((letraPalabras[k + 1] && letraPalabras[k + 1].t) || ini + 0.6);
        const pct = Math.max(0, Math.min(100,
          (ahora - ini) / Math.max(0.15, fin - ini) * 100));
        esp[m].style.backgroundSize = pct + '% 100%,100% 100%';
      } else {
        esp[m].style.backgroundSize = '';
      }
    }
  }
}

audio.addEventListener('timeupdate', letraMarcarPalabra);
audio.addEventListener('seeked', letraMarcarPalabra);

async function cargarLetra(c) {
  _tradBackup = null;   /* canción nueva: la traducción anterior se olvida */
  _tradDe = null;
  letraDesfaseCargar(c);
  letraDesfaseEnganchar();
  if (letraEstaBloqueada(c)) {
    /* Esa letra ya la dijiste que no era: no se vuelve a buscar. Se pinta el
       vacío y el botón de ponerla a mano (que retira el bloqueo). */
    letraLineas = null;
    letraPalabras = null;
    letraPlana = null;
    const cajaB = $('esc-letra');
    if (cajaB) cajaB.innerHTML = `<div class="vacio">${esc(t('letra.bloqueada'))}</div>`;
    const notaB = $('esc-letra-nota');
    if (notaB) notaB.textContent = t('letra.bloqueadaNota');
    letraNoEsPintar(c);
    return;
  }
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
    nota.textContent = '';
    const vb = $('versos-barra'); if (vb) vb.hidden = true;
    return;
  }
  const lineas = parseLRC(r.letra);
  if (lineas.length) {
    letraLineas = lineas;
    /* Palabra por palabra: si se puede, se pinta con cada palabra marcada. */
    const conPalabras = parseLRCpalabras(r.letra);
    if (conPalabras.length && caja) {
      letraPalabras = conPalabras;
      letraMarcada.i = -1; letraMarcada.j = -1;
      caja.innerHTML = letraHTMLpalabras(conPalabras);
      letraMarcarPalabra();
    } else {
      letraPalabras = null;
      caja.innerHTML = lineas.map(l => `<p>${esc(l.texto)}</p>`).join('');
    }
  } else {
    /* Letra SIN tiempos: se intenta sincronizar AQUÍ, con el sonido de la
       canción, en un par de segundos. Si sale bien, el karaoke funciona igual
       que si la canción hubiera venido con la letra sincronizada. */
    letraPlana = r.letra.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
    caja.innerHTML = letraPlana.map(s => `<p>${esc(s)}</p>`).join('');
    nota.textContent = t('esc.sincronizando');
    const sinc = await sincronizarLetra(c, r.letra);
    if (sinc && pedida === (cancionSonando() || {}).id
        && letraLineas && letraLineas.length) {
      // se vuelve a pintar ya con los tiempos, como una letra sincronizada
      const conPalabras = parseLRCpalabras(sinc);
      if (conPalabras.length) {
        letraPalabras = conPalabras;
        letraMarcada = { i: -1, j: -1 };
        caja.innerHTML = letraHTMLpalabras(conPalabras);
        letraMarcarPalabra();
      } else {
        caja.innerHTML = letraLineas.map(l => `<p>${esc(l.texto)}</p>`).join('');
      }
      nota.textContent = t('esc.letraSincronizada');
      // y se guarda en el servidor: la próxima vez ya viene sincronizada
      api('/api/letra-sincronizada', { cancion: pedida, letra: sinc })
        .catch(() => {});
    } else {
      versosBarraPintar();
      /* PLAN B: si no se ha podido sincronizar, los versos se reparten por
         la duración de la canción. No es perfecto (no es el tiempo real de
         cada verso), pero la letra AVANZA con la canción, que es lo que hace
         falta para cantar. Antes se quedaba quieta para siempre. */
      const dur = (audio.duration && isFinite(audio.duration)) ? audio.duration : 0;
      if (dur > 0 && letraPlana && letraPlana.length > 1) {
        // se deja un margen al principio y se reparte el resto
        const margen = Math.min(3, dur * 0.05);
        letraLineas = letraPlana.map((texto, i) => ({
          t: margen + (dur - margen) * i / (letraPlana.length - 1),
          texto: texto
        }));
        caja.innerHTML = letraPlana.map(x => `<p>${esc(x)}</p>`).join('');
        nota.textContent = t('esc.letraAproximada');
        resaltarLetra();
      } else {
        nota.textContent = t('esc.letraSinTiempos');
      }
    }
  }
  if (r.ejemplo) nota.textContent = t('esc.letraEjemplo');
  else if (r.origen === 'internet') nota.textContent = t('esc.letraInternetRevisar');
  else if (r.origen === 'local' && !nota.textContent) nota.textContent = t('esc.letraLocal');
  if (escModo === 'karaoke' || escModo === 'letra') resaltarLetra();
  /* El botón «No es la letra» se repinta AHORA, con la letra ya cargada: antes
     solo se pintaba antes de cargar y nunca aparecía (batería 12/12/2026). */
  letraNoEsPintar(c);
  /* La barra de «compartir versos» se decide AHORA, cuando la letra ya está
     pintada: los versos se eligen sobre las líneas que se ven. */
  versosBarraPintar();
}

function resaltarLetra() {
  if (!letraLineas || $('escucha').hidden
      || (escModo !== 'karaoke' && escModo !== 'letra')) return;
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
    /* En el dúo, las frases de la otra mitad se apartan (clase `ajena`):
       así cada móvil ve de un vistazo qué le toca cantar. */
    const ajena = duoActivo() && !duoMeToca(i);
    if (ps[i].classList.contains('ajena') !== ajena) {
      ps[i].classList.toggle('ajena', ajena);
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

/* Corazón de la pantalla de escucha: marca la canción que suena. */
/* Marcar o desmarcar la canción que se pasa. La usan el corazón de la
   pantalla de escucha y el botón de la notificación: es lo mismo. */
async function marcarFavorito(c) {
  if (!c || !c.id) return null;
  const r = await api('/api/favorito', { cancion: c.id }).catch(() => null);
  if (!r || r.ok === false) { aviso(t('err.red'), true); return null; }
  if (r.favorito) favoritos.add(c.id); else favoritos.delete(c.id);
  const cor = $('esc-fav');
  if (cor) cor.setAttribute('aria-pressed', String(!!r.favorito));
  aviso(r.favorito ? t('est.favorito') : t('est.noFavorito'));
  pintarTodo();
  return r.favorito;
}

$('esc-fav').onclick = () => {
  const c = estado.cola[estado.indice];
  if (c) marcarFavorito(c);
};

/* «⋯» de la pantalla de escucha: enseña u oculta las opciones de debajo
   (radio, muestras, velocidad, descarga). Antes estaban siempre ocupando
   sitio y en una ventana baja tapaban la carátula. */
/* El «⋯» abre un menú pequeño con dos cosas: las opciones de siempre
   (radio, muestras, velocidad…) y «Conoce esta canción». */
/* El «⋯» abre el menú pequeño: «Opciones» (lo de siempre) y «Conoce esta
   canción». El menú está en el HTML, aquí solo se abre y se cierra. */
$('esc-mas-opciones').onclick = () => {
  const menu = $('esc-menu');
  menu.hidden = !menu.hidden;
  if (!menu.hidden) {
    const sm = $('esc-sueno-menu'); if (sm) sm.hidden = true;
    const am = $('esc-altavoz-menu'); if (am) am.hidden = true;
    escMenusPintar();
  }
  $('esc-mas-opciones').setAttribute('aria-expanded', String(!menu.hidden));
  /* El FOCO entra en el menú: si se queda en la página de detrás, el teclado
     (y quien usa lector de pantalla) sigue en el contenido y las opciones
     «se quedan detrás» (Albert, 04/12/2026). Al abrir, la primera fila; al
     cerrar, el botón que lo abrió. */
  if (!menu.hidden) {
    const primera = menu.querySelector('.x-menu-fila');
    if (primera) primera.focus();
  } else {
    $('esc-mas-opciones').focus();
  }
};

/* «Opciones» despliega los controles de debajo (radio, muestras, velocidad…),
   que es lo que hacía el «⋯» antes de existir el menú. */
$('esc-menu-opciones').onclick = () => {
  $('esc-menu').hidden = true;
  $('esc-mas-opciones').setAttribute('aria-expanded', 'false');
  const opciones = document.querySelector('.caja-escucha .esc-controles');
  if (opciones) opciones.hidden = !opciones.hidden;
  /* En modo disco esas opciones están escondidas a propósito (el disco llena
     la pantalla): al pedirlas hay que marcar que se quieren ver, o el CSS
     sigue mandando y el botón no hace nada (Albert, 04/12/2026). */
  const caja = document.querySelector('.caja-escucha');
  if (caja) caja.classList.toggle('pidiendo-opciones', !opciones.hidden);
};

/* «Conoce esta canción»: lo que SoundDS sabe de verdad de la que suena. */
$('esc-menu-contexto').onclick = () => {
  $('esc-menu').hidden = true;
  $('esc-mas-opciones').setAttribute('aria-expanded', 'false');
  abrirContextoCancion();
};

/* 🌙 Temporizador de sueño: del menú ⋯ a sus opciones (15/30/45/60 min,
   al terminar esta canción, apagar). La fila enseña la cuenta atrás. */
$('esc-menu-sueno').onclick = () => {
  $('esc-menu').hidden = true;
  const m = $('esc-sueno-menu');
  m.hidden = false;
  const primera = m.querySelector('.x-menu-fila');
  if (primera) primera.focus();
};
document.querySelectorAll('#esc-sueno-menu [data-sueno-min]').forEach(b => {
  b.onclick = () => {
    suenoPoner(Number(b.dataset.suenoMin));
    $('esc-sueno-menu').hidden = true;
    $('esc-mas-opciones').focus();
  };
});
$('esc-sueno-acabar').onclick = () => {
  suenoAlAcabarPoner();
  $('esc-sueno-menu').hidden = true;
  $('esc-mas-opciones').focus();
};
$('esc-sueno-apagar').onclick = () => {
  suenoApagar(false);
  $('esc-sueno-menu').hidden = true;
  $('esc-mas-opciones').focus();
};

/* 🔊 Altavoz de salida (solo si el navegador deja: Chrome/Edge y similares;
   en el iPhone manda iOS/AirPlay y la fila ni aparece) y 🎙️ DJ que habla
   (el DJ ya existía con su botón en la escucha; aquí se hace visible en el
   menú ⋯ y ambos botones van sincronizados). */
function altavozSoportado() {
  try { return !!(audio && typeof audio.setSinkId === 'function'); }
  catch (e) { return false; }
}
function altavozGuardado() {
  try { return JSON.parse(localStorage.getItem('soundds.altavoz') || 'null'); }
  catch (e) { return null; }
}
function escMenusPintar() {
  const dj = $('esc-menu-dj');
  if (dj) dj.textContent = t('esc.menuDj') + (DJ.activo ? ' · ✓' : '');
  const bdj = $('esc-dj');
  if (bdj) bdj.textContent = DJ.activo ? t('dj.Quitado') : t('dj.boton');
  const alt = $('esc-menu-altavoz');
  if (alt) {
    alt.hidden = !altavozSoportado();
    if (!alt.hidden) {
      const g = altavozGuardado();
      alt.textContent = t('esc.menuAltavoz')
        + (g && g.label ? ' · ' + g.label : '');
    }
  }
}
async function altavozAplicar(dev) {
  const id = (dev && dev.deviceId) || '';
  const label = (dev && dev.label) || t('esc.altavozDefault');
  try {
    await audio.setSinkId(id);
    try {
      localStorage.setItem('soundds.altavoz',
        JSON.stringify({ id: id, label: label }));
    } catch (e) {}
    escMenusPintar();
    aviso(id ? t('esc.altavozPuesto', { n: label }) : t('esc.altavozDefault'));
  } catch (e) {
    aviso(t('esc.altavozError'), true);
  }
}
async function altavozElegir() {
  if (navigator.selectAudioOutput) {
    let dev = null;
    try { dev = await navigator.selectAudioOutput(); } catch (e) { return; }
    if (dev) await altavozAplicar(dev);
    return;
  }
  let outs = [];
  try {
    const ds = await navigator.mediaDevices.enumerateDevices();
    outs = ds.filter(d => d.kind === 'audiooutput');
  } catch (e) {}
  if (!outs.length) { aviso(t('esc.altavozNinguno'), true); return; }
  const menu = $('esc-altavoz-menu');
  const fila = (idDev, txt) =>
    `<button type="button" class="x-menu-fila" role="menuitem"
       data-altavoz-id="${esc(idDev || '')}">${esc(txt)}</button>`;
  menu.innerHTML = fila('', t('esc.altavozDefault'))
    + outs.map((d, i) => fila(d.deviceId,
      d.label || (t('esc.menuAltavoz') + ' ' + (i + 1)))).join('');
  menu.querySelectorAll('[data-altavoz-id]').forEach(b => {
    b.onclick = async () => {
      menu.hidden = true;
      const dev = outs.find(d => (d.deviceId || '') === b.dataset.altavozId);
      await altavozAplicar(dev || { deviceId: b.dataset.altavozId, label: '' });
    };
  });
  menu.hidden = false;
}
$('esc-menu-altavoz').onclick = async () => {
  $('esc-menu').hidden = true;
  $('esc-mas-opciones').setAttribute('aria-expanded', 'false');
  await altavozElegir();
};
$('esc-menu-dj').onclick = () => {
  const puesto = djConmutar();
  const b = $('esc-dj');
  if (b) b.textContent = puesto ? t('dj.Quitado') : t('dj.boton');
  escMenusPintar();
  $('esc-menu').hidden = true;
  $('esc-mas-opciones').setAttribute('aria-expanded', 'false');
};
escMenusPintar();
try {
  const gAlt = altavozGuardado();
  if (gAlt && gAlt.id && altavozSoportado()) audio.setSinkId(gAlt.id).catch(() => {});
} catch (e) {}

/* «Conoce esta canción»: lo que SoundDS sabe de verdad de la que suena. */
$('esc-contexto-cerrar').onclick = () => { $('esc-contexto').hidden = true; };

/* Lo que SoundDS cuenta de la canción que suena: lo que hay en casa y, si se
   puede, lo que hay FUERA (el resumen de la Wikipedia de su artista). Se
   añade en las dos ramas —con datos y sin datos— porque Albert pidió
   anécdotas, historia y año, y eso no está en la base de casa (01/12/2026). */
async function ctxAnadirInternet(caja, artista) {
  if (!artista) return;
  let x = null;
  try {
    x = await api('/api/biografia?artista=' + encodeURIComponent(artista) +
                  '&idioma=' + (idiomaActual ? idiomaActual() : 'es'));
  } catch (e) { return; }
  if (!x || !x.ok || !x.biografia || !x.biografia.resumen) return;
  if ($('esc-contexto').hidden) return;          // se cerró mientras tanto
  const b = x.biografia;
  caja.insertAdjacentHTML('beforeend',
    `<h4>${t('ctx.segunWiki')}</h4>
     <p class="ayuda">${esc(b.resumen)}</p>` +
    (b.wikipedia
      ? `<p><a class="enlace" href="${esc(b.wikipedia)}" target="_blank"
              rel="noopener">${t('ctx.seguirLeyendo')}</a></p>`
      : ''));
}

async function abrirContextoCancion() {
  const c = estado.cola[estado.indice];
  if (!c) { aviso(t('ctx.sinCancion'), true); return; }
  const caja = $('esc-contexto-cuerpo');
  $('esc-contexto').hidden = false;
  caja.innerHTML = `<p class="ayuda">${t('buscar.buscando')}</p>`;
  let r;
  try { r = await api('/api/cancion-contexto', { id: c.id }); }
  catch (e) { caja.innerHTML = `<p class="ayuda">${t('err.red')}</p>`; return; }
  const artista = (c.artista || '').trim();
  if (!r || !r.ok) {
    /* Sin datos en casa se BUSCA FUERA. Antes se dejaba la ventana en blanco
       con una sola línea («No tinc dades») y parecía que la app se había
       roto (Albert, 01/12/2026). Ahora se enseña lo que se sepa de la
       canción que suena y, si se puede, el resumen de la Wikipedia de su
       artista —que ya se consulta para las fichas— más un enlace para seguir
       leyendo. Nunca se inventa: lo que no esté, no se pone. */
    caja.innerHTML = `<h3>${esc(c.titulo || t('comun.sinTitulo'))}</h3>
      <p class="ayuda">${esc(artista)}</p>
      <p class="ayuda">${t('ctx.sinDatos')}</p>`;
    await ctxAnadirInternet(caja, artista);
    return;
  }
  caja.innerHTML = xContextoHTML(r, c);
  enlazar(caja);
  /* Lo de fuera también cuando SÍ hay datos en casa: es la parte que faltaba.
     La Wikipedia tarda un poco: se añade cuando llegue, sin bloquear. */
  ctxAnadirInternet(caja, (r.cancion || {}).artista || artista);
  /* Los datos de MusicBrainz van aparte: consultar tarda y no debe dejar la
     pantalla en «buscando…». Si no viene nada, no se añade nada. */
  if (artista && !r.artistaFuera) {
    api('/api/cancion-contexto', { id: c.id, fuera: 1 }).then(x => {
      if (!x || !x.ok || !x.artistaFuera) return;
      const a = x.artistaFuera;
      const f = [a.pais, a.tipo, a.desde && a.desde !== '' ? a.desde : '',
                 a.desde && a.hasta ? '–' : '', a.hasta].filter(Boolean);
      if (!f.length) return;
      if ($('esc-contexto').hidden) return;      // se cerró mientras tanto
      caja.insertAdjacentHTML('beforeend',
        `<h4>${t('ctx.segunMB')}</h4>
         <p class="ayuda">${esc(f.join(' · '))}</p>`);
    }).catch(() => {});
  }
}

function xContextoHTML(r, c) {
  const cancion = r.cancion || {};
  const escuchas = r.escuchas || {};
  const lineas = [];
  /* lo básico, que es de verdad: viene de la ficha guardada */
  /* El artista se muestra con los nombres de verdad cuando el servidor los
     ha sacado del título: el campo guardado de una importación de YouTube
     suele ser el canal («LatinHype»), no quien canta. */
  const quienCanta = (r.artistas && r.artistas.length)
    ? r.artistas.slice(0, 2).join(', ')
    : (cancion.artista || c.artista || '');
  const básicos = [
    [t('ctx.cancion'), cancion.titulo || c.titulo],
    [t('ctx.artista'), quienCanta],
    [t('ctx.album'), cancion.album],
    [t('ctx.duracion'), cancion.duracion ? fmtTiempo(cancion.duracion) : ''],
    [t('ctx.anio'), cancion.anio],
  ].filter(f => f[1]);
  lineas.push(`<dl class="x-ctx-datos">${
    básicos.map(f => `<div><dt>${esc(f[0])}</dt><dd>${esc(String(f[1]))}</dd></div>`)
      .join('')}</dl>`);
  /* lo que esta cuenta ha escuchado de ella */
  if (escuchas.veces) {
    lineas.push(`<p class="x-ctx-bloque">
      <strong>${t('ctx.tusEscuchas')
        .replace('{n}', String(escuchas.veces))
        .replace('{s}', fmtTiempo(escuchas.segundos || 0))}</strong>
      ${escuchas.ultima ? esc(haceCuanto(escuchas.ultima)) : ''}</p>`);
  } else {
    lineas.push(`<p class="x-ctx-bloque">${t('ctx.sinEscuchas')}</p>`);
  }
  /* del mismo artista, si hay algo en la biblioteca. El nombre se enseña
     cuando el servidor lo ha sacado del título (el campo artista de una
     importación de YouTube suele ser el canal, no quien canta). */
  if ((r.delArtista || []).length) {
    const quien = (r.artistas && r.artistas.length)
      ? r.artistas.slice(0, 2).join(', ')
      : (cancion.artista || c.artista || '');
    lineas.push(`<h4>${t('ctx.delArtista').replace('{a}', quien)}</h4>
      <div class="x-ctx-lista">${r.delArtista.slice(0, 8).map(x =>
        `<button class="x-ctx-fila" data-cancion="${x.id}">
          <span class="x-ctx-tit">${esc(x.titulo || '')}</span>
          <span class="x-ctx-sub">${esc(x.album || '')}</span></button>`).join('')}</div>`);
  }
  /* lo que se ha MEDIDO de ella escuchándola aquí: solo si hay medidas de
     verdad guardadas. Si no las hay, no se dice nada (ni se inventa). */
  if (r.medidas && r.medidas.muestras >= 2) {
    const m = r.medidas;
    const pct = (v) => Math.round(v * 100) + ' %';
    const partes = [pct(m.energia), pct(m.graves), pct(m.medios), pct(m.agudos)];
    lineas.push(`<h4>${t('ctx.medidoTitulo')}</h4>
      <p class="x-ctx-bloque">${t('ctx.medidoComo')
        .replace('{e}', partes[0]).replace('{g}', partes[1])
        .replace('{m}', partes[2]).replace('{a}', partes[3])}</p>
      <p class="ayuda">${t('ctx.medidoNota')
        .replace('{n}', String(m.muestras))
        .replace('{p}', m.pulso ? String(m.pulso) : '—')}</p>`);
  }
  /* lo que sepa MusicBrainz del artista, si lo reconoce */
  if (r.artistaFuera) {
    const a = r.artistaFuera;
    const f = [a.pais, a.tipo, a.desde && a.desde !== '' ? a.desde : '',
               a.desde && a.hasta ? '–' : '', a.hasta].filter(Boolean);
    lineas.push(`<h4>${t('ctx.segunMB')}</h4>
      <p class="ayuda">${esc(f.join(' · '))}</p>`);
  }
  return lineas.join('');
}

/* El «⋯» abre el menú de opciones y ahora también el contexto. */
$('esc-contexto').hidden = true;
$('esc-descarga').onclick = () => {
  /* Se descarga la canción que SUENA, no la que esté en esa posición de la
     biblioteca: la cola puede ser una búsqueda, un aleatorio o una lista, y
     `biblioteca[indice]` era otra canción. */
  const c = cancionSonando();
  if (c) descargarOffline(c, $('esc-descarga'));
};
/* Cerrar el menú del «⋯». Antes esto se repetía a mano en cada fila. */
function cerrarMenuEscucha() {
  const menu = $('esc-menu');
  if (menu) menu.hidden = true;
  const boton = $('esc-mas-opciones');
  if (boton) {
    boton.setAttribute('aria-expanded', 'false');
    boton.focus();          // el foco vuelve a donde estaba
  }
}

/* --- Las tres acciones «pro» del menú «⋯» --- */
$('esc-menu-album').onclick = async () => {
  cerrarMenuEscucha();
  const c = cancionSonando();
  if (!c) { aviso(t('ctx.sinCancion'), true); return; }
  /* La pantalla de escucha tapa TODA la app: se aparta SIEMPRE y ANTES de
     buscar, para que se vea el resultado (o el «no encontrado») pase lo que
     pase. Antes se cerraba solo al final del todo: si la búsqueda iba lenta o
     fallaba, el usuario se quedaba mirando la escucha sin ver nada
     (Albert, 04/12/2026). */
  cerrarEscucha();
  /* Se recuerda desde dónde se vino: el «‹ Volver» de la ficha tiene que
     devolver a la pantalla de escucha, con la música sonando. */
  fichaVuelta = vistaActiva();
  /* Si la canción tiene álbum en casa, se abre como siempre. Si NO —el caso
     de casi todas, porque al importar no se guarda el álbum— se busca FUERA a
     qué álbum pertenece y se muestran sus pistas, que se pueden tocar. */
  if (c.album) { abrirAlbum(c.artista || '', c.album); return; }
  if (!c.titulo || !c.artista) { aviso(t('parecida.sinAlbum'), true); return; }
  const caja = $('ficha-contenido-b');
  const cab = $('ficha-cabecera-b');
  if (!caja || !cab) return;
  /* La vista del álbum se abre YA, antes de buscar: así se ve el «buscando» y,
     si no se encuentra, el aviso. Antes solo se abría al final, así que cuando
     la búsqueda no daba resultado el mensaje se quedaba en una vista que nunca
     se mostraba y la persona acabía en Inicio sin ver nada (Albert, 04/12/2026). */
  irA('album');
  caja.innerHTML = `<p class="ayuda">${t('buscar.buscando')}</p>`;
  cab.innerHTML = '';
  let r;
  try {
    r = await api('/api/album-de-cancion?artista=' +
                  encodeURIComponent(c.artista) +
                  '&titulo=' + encodeURIComponent(c.titulo));
  } catch (e) {
    cab.innerHTML = `<h2 class="vista-tit">${esc(c.titulo)}</h2>`;
    caja.innerHTML = `<p class="ayuda">${t('err.red')}</p>`;
    return;
  }
  if (!r || !r.ok) {
    cab.innerHTML = `<h2 class="vista-tit">${esc(c.titulo)}</h2>`;
    caja.innerHTML = `<p class="ayuda">${t('albumes.noEncontradoFuera')}</p>
      <p class="ayuda">${t('albumes.buscaEnBuscar')}</p>`;
    return;
  }
  cab.innerHTML = `<h2 class="vista-tit">${esc(r.titulo_album)}</h2>
    <p class="ayuda">${esc(r.artista)}${r.anio ? ' · ' + esc(r.anio) : ''} ·
      ${t('albumes.de').replace('{cancion}', esc(c.titulo))}</p>
    ${r.artista_corregido
      ? `<p class="ayuda">${t('albumes.artistaCorregido')
          .replace('{artista}', esc(r.artista_corregido))}</p>` : ''}`;
  caja.innerHTML = `<div class="rejilla">${
    r.pistas.map(p => `<button class="fila" data-album-fuera="${esc(p.titulo)}"
        data-artista="${esc(p.artista)}">
      <span class="fila-info">
        <span class="fila-tit">${esc(p.titulo)}</span>
        <span class="fila-sub">${p.duracion ? fmtTiempo(p.duracion) : ''}</span>
      </span>
      <span class="fila-play">▶</span>
    </button>`).join('')}</div>`;
  caja.querySelectorAll('[data-album-fuera]').forEach(b => {
    b.onclick = async () => {
      const titulo = b.dataset.albumFuera;
      const artista = b.dataset.artista;
      /* Se busca la canción ENTERA fuera, como hace Descobrir. */
      const res = await api('/api/buscar', { texto: artista + ' ' + titulo })
        .catch(() => null);
      const fuera = res && res.ok
        ? res.resultados.filter(x => x.fuente !== 'local')
        : [];
      if (!fuera.length) { aviso(t('buscar.sinResultados'), true); return; }
      sonarFicha(fuera[0]);
      irA('escucha');
    };
  });
};

$('esc-menu-artista').onclick = () => {
  cerrarMenuEscucha();
  const c = cancionSonando();
  if (c && c.artista) {
    cerrarEscucha();          // que se vea el artista, no la app de detrás
    fichaVuelta = vistaActiva();   // y volver a la música al terminar
    abrirArtista(c.artista);
  }
  else aviso(t('parecida.sinArtista'), true);
};

/* Escuchar música parecida: lo que MusicBrainz dice que se le parece, pero
   SOLO si está en la biblioteca de casa. La cola se marca con su origen,
   así la radio infinita sabe seguir por ese camino. */
$('esc-menu-parecida').onclick = async () => {
  cerrarMenuEscucha();
  const c = cancionSonando();
  const artista = (c && c.artista) || '';
  if (!artista) { aviso(t('parecida.sinArtista'), true); return; }
  let r;
  try {
    r = await api('/api/parecida?artista=' + encodeURIComponent(artista) +
                  '&limite=30');
  } catch (e) { aviso(t('err.red'), true); return; }
  if (!r.ok || !r.canciones.length) { aviso(t('parecida.vacia'), true); return; }
  estado.cola = r.canciones;
  estado.indice = 0;
  notifListaActual = t('parecida.de').replace('{artista}', artista);
  pintarSiguiente();
  /* «Escucha música parecida» tiene que ESCUCHARLA: antes, si ya había música
     sonando, solo cambiaba la cola y no se oía ni se veía nada (Albert
     pulsaba y no pasaba nada, 04/12/2026). Ahora entra la primera parecida. */
  await sonarFicha(estado.cola[0]);
  aviso(r.origen === 'musicbrainz'
    ? t('parecida.empezada').replace('{artista}', artista)
    : t('parecida.soloCasa').replace('{artista}', artista));
};

/* Radio: la canción que suena y lo que se le parece de la biblioteca. No
 * reinicia la que está sonando: la cola pasa a ser la radio y «siguiente»
 * ya lleva a la primera parecida. */
/* ================= DESCUBRIR (lo que NO tienes) =================
 * El recomendador de siempre solo miraba dentro de tu biblioteca, así que
 * siempre acababa sonando lo que ya tenías. Esto pide canciones de fuera
 * (comunidad, el top de Deezer, tus artistas) resueltas a YouTube para que
 * suenen ENTERAS, no 30 segundos. */
async function descubrirAhora() {
  let r;
  try {
    r = await api('/api/musica/descubrir', { limite: 20 });
  } catch (e) { aviso(t('err.red'), true); return; }
  /* Se ve la cola ENTERA y se queda abierta. El aviso flotante se borra en
     3 segundos y no explica nada: Albert no sabía si la música empezaría al
     terminar la canción actual o ya (01/12/2026: «no queda claro, debería
     ponerme algo como... las siguientes canciones que sonarán»). */
  aviso(t('descubrir.preparando'), true);
  if (!r.ok || !r.canciones.length) {
    /* Si descubrir no encuentra nada —recién llegado, sin nada en la
       biblioteca, las tres fuentes sin candidatos— se prueba NOVEDADES antes
       de rendirse: es otra puerta a lo mismo (música de fuera, que no está en
       casa) y así nadie se queda con la sensación de que el botón no hace
       nada (Albert, 01/12/2026). */
    let r2 = null;
    try { r2 = await api('/api/musica/novedades'); } catch (e) { r2 = null; }
    const otras = (r2 && r2.ok) ? (r2.canciones || r2.tops || []) : [];
    if (!otras.length) { aviso(t('descubrir.vacia'), true); return; }
    r = { ok: true, canciones: otras };
  }
  estado.cola = r.canciones;
  estado.indice = 0;
  notifListaActual = t('descubrir.lista');
  pintarSiguiente();
  if (audio.paused) await sonarFicha(estado.cola[0]);
  /* La cola ABIERTA: se ve la lista de «las siguientes canciones que sonarán»
     y no se borra. Es la diferencia entre «ha pasado algo» y «no me entero». */
  abrirCola();
  /* Se dice de dónde viene cada cosa: la lista es de Deezer o de la
     comunidad, y quien escucha lo sabe. */
  const origenes = {};
  r.canciones.forEach(c => {
    const o = c.origen || 'novedades';
    origenes[o] = (origenes[o] || 0) + 1;
  });
  const trozos = Object.keys(origenes).map(o =>
    origenes[o] + ' ' + (o === 'novedades'
      ? t('descubrir.novedades')
      : t('descubrir.origen.' + o)));
  aviso(t('descubrir.empezada').replace('{detalle}', trozos.join(', ')));
}

if ($('esc-descubrir')) $('esc-descubrir').onclick = descubrirAhora;
if ($('esc-compartir')) $('esc-compartir').onclick = () =>
  compartirCancion(cancionSonando());

if ($('esc-dj')) $('esc-dj').onclick = () => {
  const puesto = djConmutar();
  const b = $('esc-dj');
  if (b) b.textContent = puesto ? t('dj.Quitado') : t('dj.boton');
};

$('esc-radio').onclick = async () => {
  let c = cancionSonando();
  /* Sin nada sonando, la radio NO se niega: se busca una semilla. Antes decía
     «primer posa alguna cosa a sonar» y había que ir a buscar una canción a
     mano, que es justo lo que la radio tendría que evitar (Albert, 01/12).
     Se toma la primera de la biblioteca —o la que más se ha escuchado, si se
     sabe— y se dice cuál es. */
  if (!c || !c.id) {
    const semilla = biblioteca.find(c => favoritos.has(c.id)) || biblioteca[0];
    if (!semilla || !semilla.id) { aviso(t('radio.sinCancion'), true); return; }
    c = semilla;
    aviso(t('radio.sinCancionCoge')
      .replace('{titulo}', semilla.titulo || ''), false);
  }
  let r;
  try {
    r = await api('/api/radio?cancion=' + encodeURIComponent(c.id));
  } catch (e) { aviso(t('err.red'), true); return; }
  if (!r.ok || !r.canciones.length) { aviso(t('radio.vacia'), true); return; }
  estado.cola = r.canciones;
  estado.indice = 0;
  notifListaActual = t('radio.de').replace('{artista}', r.canciones[0].artista || '');
  pintarSiguiente();
  /* Si había algo sonando se respeta («siguiente» ya lleva a la primera
     parecida). Si NO había nada, la radio tiene que SONAR: poner la cola en
     silencio es lo que hacía que pareciera que el botón no hacía nada. */
  if (audio.paused) await sonarFicha(estado.cola[0]);
  abrirCola();          // se ve la lista, no solo un aviso de 3 segundos
  aviso(t('radio.empezada').replace('{artista}', r.canciones[0].artista || ''));
};

/* ================= RADIO INFINITA (mejora 9) =================
 * Cuando se acaba la cola de una radio, en vez de parar se piden MÁS
 * canciones parecidas y se sigue. La semilla es la última que ha sonado y se
 * le dice al servidor cuáles ya están en la cola, para que no se repitan.
 *
 * Solo actúa con colas de radio (`origen: 'radio'`, que las marca el
 * servidor): una lista que tú has hecho NO se alarga sola, faltaría más. */
let radioInfinitando = false;

async function radioInfinitar() {
  if (radioInfinitando) return false;
  radioInfinitando = true;
  try {
    const cola = estado.cola || [];
    if (!cola.length) return false;
    const parecida = cola.every(c => c.origen === 'parecida');
    if (!parecida && !cola.every(c => c.origen === 'radio')) return false;
    const semilla = cola[cola.length - 1];
    if (!semilla || !semilla.id) return false;
    /* Las últimas 80: si la cola es enorme, no se manda una URL interminable. */
    const salvo = cola.slice(-80).map(c => c.id).join(',');
    /* Una cola de parecidas sigue pidiendo PARECIDAS, y del artista con el
       que se empezó: si no, la radio se iría desplazando sin querer. */
    const r = parecida
      ? await api('/api/parecida?artista=' +
                  encodeURIComponent(cola[0].artista || '') +
                  '&limite=30&salvo=' + encodeURIComponent(salvo)).catch(() => null)
      : await api('/api/radio?cancion=' + encodeURIComponent(semilla.id) +
                  '&limite=30&salvo=' + encodeURIComponent(salvo))
          .catch(() => null);
    if (!r || !r.ok || !r.canciones.length) return false;
    const nuevas = r.canciones.filter(c =>
      !cola.some(x => String(x.id) === String(c.id)));
    if (!nuevas.length) return false;
    estado.cola = cola.concat(nuevas);
    pintarSiguiente();
    return true;
  } catch (e) {
    return false;
  } finally {
    radioInfinitando = false;
  }
}

/* Al acabar una canción: si era una radio y no queda nada, se alarga y se
   sigue. Si no se puede, la radio acaba como siempre. */
audio.addEventListener('ended', async () => {
  const cola = estado.cola || [];
  if (!cola.length) return;
  if (!cola.every(c => c.origen === 'radio')) return;
  if (estado.indice + 1 < cola.length) return;      /* aún queda cola */
  if (await radioInfinitar()) siguiente();
});

/* El DJ de la casa: arma una cola con lo que se ha MEDIDO de verdad de cada
   canción de la biblioteca, para que la sesión no dé saltos de energía. Hace
   falta haber escuchado un rato: si no hay medidas, lo dice y no inventa. */
if ($('esc-dj-energia')) $('esc-dj-energia').onclick = async () => {
  const c = cancionSonando();
  let r;
  try {
    r = await api('/api/dj', { cancion: c ? c.id : '', cuantas: 12 });
  } catch (e) { aviso(t('err.red'), true); return; }
  if (!r || !r.ok || !r.cola.length) {
    aviso(t('dj.vacia'), true);
    return;
  }
  estado.cola = r.cola;
  estado.indice = 0;
  notifListaActual = t('dj.queSuena');
  pintarSiguiente();
  /* Igual que la radio: si no hay nada sonando, el DJ arranca él solo. */
  if (audio.paused) await sonarFicha(estado.cola[0]);
  const total = r.conMedidas || 0;
  let msg = t('dj.empezada') + ' · ' + t('dj.medidas').replace('{n}', String(total));
  if (r.estimado) msg += ' · ' + t('dj.estimada');
  aviso(msg);
};

$('esc-play').onclick = () => {
  if (player.state === SoundDSState.PLAYING) pausarYGuardar(); else player.resume();
};

/* ============ REPETIR UN TROZO (A-B) ============
 * Para ensayar el estribillo: marcas dónde empieza (A), dónde acaba (B) y la
 * canción da vueltas a ese trozo hasta que lo quitas. La idea la da ytm-rs,
 * que deja repetir un trozo desde la barra de progreso (Albert, 09/12/2026).
 *
 * OJO con el bucle: se mira en «timeupdate», que dispara ~4 veces por
 * segundo, así que el salto atrás no puede ser exacto al milisegundo: se
 * acepta un margen de 250 ms y se corrige al llegar. */
let abA = null, abB = null, abRepitiendo = false;

function abPintar() {
  const caja = $('esc-ab');
  if (!caja) return;
  /* Solo se ve cuando hay una canción con duración de verdad: en un directo
     (la radio) no hay trozo que repetir. */
  const vale = !!(audio.duration && isFinite(audio.duration));
  caja.hidden = !vale;
  if (!vale) return;
  const bA = $('esc-ab-a'), bB = $('esc-ab-b');
  const btR = $('esc-ab-repetir'), btQ = $('esc-ab-quitar');
  if (bA) bA.textContent = (abA === null ? t('ab.marcarA')
    : t('ab.marcarAOtra', { s: abSeg(abA) }));
  if (bB) bB.disabled = abA === null;
  if (btR) btR.disabled = !(abA !== null && abB !== null && !abRepitiendo);
  if (btR) btR.textContent = abRepitiendo ? t('ab.repitiendo') : t('ab.repetir');
  if (btQ) btQ.hidden = !abRepitiendo;
  const estado = $('esc-ab-estado');
  if (estado) {
    estado.textContent = (abA !== null && abB !== null)
      ? t('ab.trozo', { a: abSeg(abA), b: abSeg(abB) }) : '';
  }
}

function abSeg(s) {
  const m = Math.floor(s / 60), r = Math.floor(s % 60);
  return m + ':' + String(r).padStart(2, '0');
}

function abMarcar(cual) {
  if (!audio.duration || !isFinite(audio.duration)) return;
  if (cual === 'A') {
    abA = Math.max(0, audio.currentTime);
    /* Si B quedó antes que la nueva A, se tira: no tiene sentido. */
    if (abB !== null && abB <= abA + 0.3) abB = null;
    abRepitiendo = false;
  } else {
    if (abA === null) return;
    const hasta = Math.min(audio.duration, audio.currentTime);
    /* Se comprueba ANTES de guardar: si no, un trozo corto dejaba B puesta y
       el botón decía que se podía repetir un trozo que no era trozo. */
    if (hasta <= abA + 0.3) {
      abB = null;
      aviso(t('ab.trozoCorto'), true);
      abPintar();
      return;
    }
    abB = hasta;
  }
  abPintar();
  if (abA !== null && abB !== null && cual === 'B') abRepetir();
}

function abRepetir() {
  if (abA === null || abB === null) return;
  abRepitiendo = true;
  audio.currentTime = abA;
  abPintar();
  aviso(t('ab.avisando', { a: abSeg(abA), b: abSeg(abB) }));
}

function abQuitar() {
  abRepitiendo = false;
  abA = null;
  abB = null;
  abPintar();
}

/* El bucle en sí. Se llama desde el «timeupdate» que ya existe. */
function abComprobar() {
  if (!abRepitiendo || abA === null || abB === null) return;
  if (audio.currentTime >= abB - 0.05) {
    audio.currentTime = abA;
  }
}

const _abA = $('esc-ab-a'), _abB = $('esc-ab-b');
const _abRepetir = $('esc-ab-repetir'), _abQuitar = $('esc-ab-quitar');
if (_abA) _abA.onclick = () => abMarcar('A');
if (_abB) _abB.onclick = () => abMarcar('B');
if (_abRepetir) _abRepetir.onclick = () => {
  if (abRepitiendo) return;
  abRepetir();
};
if (_abQuitar) _abQuitar.onclick = abQuitar;
audio.addEventListener('timeupdate', abComprobar);
audio.addEventListener('loadedmetadata', abPintar);
$('esc-siguiente').onclick = siguiente;
if ($('esc-repetir')) { $('esc-repetir').onclick = cicloRepetir; pintarRepetir(); }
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
/* El ciclo toca los modos, en el orden en que están las pestañas.
   Antes eran solo tres: al tocar la carátula o el ecualizador se pasaba de
   Karaoke a Carátula sin llegar nunca a Disco ni a Análisis. */
const ORDEN_MODO = ['caratula', 'ecualizador', 'karaoke', 'disco', 'carrusel', 'analisis'];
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
  /* La caja del DÚO manda: si se está escribiendo el código (o se toca
       cualquier campo), NO se cambia de vista. Sin esto, tocar el campo del
       código saltaba a la vista siguiente y no se podía unirse (Albert,
       03/12/2026). */
  if (ev.target.closest('input, select, textarea, label, .duo-caja')) return;
  if (escModo === 'karaoke') siguienteModoEscucha();
});

/* El contexto de audio puede quedar suspendido: cualquier toque lo vuelve a
   reanudar, o la pista dejaría de sonar. */
document.addEventListener('pointerdown', () => {
  if (audioCtx && audioCtx.state === 'suspended') audioCtx.resume();
});

/* ---- iPhone y iPad: la música no se muere al volver ----
   En iOS el AudioContext se SUSPENDE cuando la página se va al fondo o la
   pantalla se bloquea (howler.js dedica un hilo entero a este problema:
   goldfire/howler.js#1234). Como el sonido de SoundDS pasa por el grafo de
   Web Audio para poder medirlo y dibujar la lava, si el contexto se queda
   suspendido la canción se para y no hay quien la reanude: no hay toques con
   la pantalla bloqueada.

   Aquí se resuelve: al volver a verse la página (o al empezar/dar al play)
   se comprueba y, si hacía falta, se reanuda. Sin esto, en iPhone la música
   se paraba al bloquear y solo volvía tras recargar la app. */
function reanudarSonidoSiSeQuedoColgado() {
  /* Interrupción (llamada): solo se vuelve cuando la sesión ya no está
     interrumpida; si sigue la llamada, no se pelea con el sistema. */
  if (typeof _interrupcionSistema !== 'undefined' && _interrupcionSistema) {
    const ses = navigator.audioSession && navigator.audioSession.state;
    const ctxRecuperado = typeof _ctxEstuvoInterrumpido !== 'undefined'
      && _ctxEstuvoInterrumpido
      && ((typeof audioCtx !== 'undefined' && audioCtx
           && audioCtx.state === 'running')
          || (window.__silencio && window.__silencio.state === 'running'));
    if (ses !== 'active' && !ctxRecuperado) return;  /* sigue la llamada */
    if (typeof reanudarTrasInterrupcion === 'function') {
      reanudarTrasInterrupcion();
    }
    return;
  }
  /* 1) El elemento de audio: a veces el sistema (u otra app que ha cogido el
     sonido) lo deja en pausa sin que nadie se lo pidiera. Si el usuario
     quería oír música, se vuelve a poner en marcha sola. */
  if (audio.paused && audio.currentSrc && player.state !== 'ERROR'
      && player.intent === 'WANT_PLAY') {
    player.resume().catch(() => {});
  }
  /* 2) El grafo de audio (ecualizador, lava, karaoke, análisis): iOS lo deja
     «interrupted» cuando el sistema le quita el audio a la página. Si solo se
     miraba «suspended», en el iPhone el sonido no volvía NUNCA al desbloquear
     y había que pulsar pausa y play otra vez (29/11/2026). */
  if (!audioCtx) return;
  if (audioCtx.state !== 'suspended' && audioCtx.state !== 'interrupted') return;
  audioCtx.resume().then(() => {
    /* Si el elemento se quedó «playing» sin sonoridad, un empujón lo recupera
       sin que se note un salto. */
    const d = audio.duration;
    if (d) audio.currentTime = Math.min(audio.currentTime + 0.01, d - 0.05);
  }).catch(() => {});
}

document.addEventListener('visibilitychange', () => {
  if (document.hidden) return;
  reanudarSonidoSiSeQuedoColgado();
  /* Con la pantalla bloqueada, iOS suspende la red y los temporizadores de la
     app: si estabas resolviendo la siguiente canción, la petición se quedaba
     parada y no sonaba nada hasta desbloquear. Al volver a verse la app se
     sigue SOLO: se reintenta y, si ya había marcado «reintentando», se hace
     ese reintento (Albert, 02/12/2026). */
  if (_resolviendo) {
    const c = _resolviendo.ficha;
    if (c && c.fuente && !c.archivo) {
      sonarFicha(c, { reintento: true });
    }
  } else if (_resolverOtraVez) {
    const f = _resolverOtraVez;
    _resolverOtraVez = null;
    f();
  }
});
/* iOS también dispara esto cuando la interfaz del sistema (pantalla de
   bloqueo, control de volumen, AirPlay) suelta el sonido: es el momento de
   poner el contexto en marcha otra vez. */
window.addEventListener('pageshow', reanudarSonidoSiSeQuedoColgado);
document.addEventListener('play', reanudarSonidoSiSeQuedoColgado, true);
audio.addEventListener('stalled', reanudarSonidoSiSeQuedoColgado);
audio.addEventListener('error', () => {
  if (audioCtx && audioCtx.state === 'suspended') audioCtx.resume();
});

/* ================= ARRANQUE ================= */
/* Estado para los vigilantes de cobertura y silencio (4.3.6). */
let _quiereSonar = false;      /* queríamos sonar (no pausa manual) */
let _micPidiendo = false;      /* karaoke: micro en petición, no resucitar la canción */
let _ultimoReintentoRed = 0;   /* último reintento tras perder cobertura */
let _ultimoPos = 0;            /* última posición conocida del audio */
let _posDesde = 0;             /* desde cuándo no avanza */
let _silDesde = 0;             /* desde cuándo no se oye nada (0 = se oye) */
let _silBuf = null;            /* búfer del analizador para medir silencios */
let _silUltimaPos = -1;        /* última posición vista por la vigía de silencios */
let _reintentosRedSeguidos = 0; /* reintentos de cobertura sin avanzar: tope 3 (sin bucle) */

function pausaPorInterrupcionSistema() {
  if (_interrupcionSistema || _micPidiendo || audio.ended) return;
  if (!_quiereSonar && player.intent !== 'WANT_PLAY') return;
  if (!audio.currentSrc && !sonandoAhora) return;
  _interrupcionSistema = true;
  /* _quiereSonar se queda en true: era sonando y debe seguir al colgar.
     NO se usa pausarYGuardar: eso es pausa a mano y cancela la vuelta. */
  _quiereSonar = true;
  pausaNuestra();
  try { navigator.mediaSession.playbackState = 'paused'; } catch (e) {}
  try { publicarPosicionSistema(); } catch (e) {}
  try { actualizarBotonPlay(); } catch (e) {}
}
function reanudarTrasInterrupcion() {
  if (!_interrupcionSistema) return;
  if (navigator.audioSession && navigator.audioSession.state === 'interrupted') return;
  _interrupcionSistema = false;
  _ctxEstuvoInterrumpido = false;
  if (!_quiereSonar || _micPidiendo || audio.ended || !audio.currentSrc) return;
  try { if (audioCtx && audioCtx.state !== 'running') audioCtx.resume().catch(() => {}); } catch (e) {}
  try {
    if (window.__silencio && window.__silencio.state !== 'running') {
      window.__silencio.resume().catch(() => {});
    }
  } catch (e) {}
  try { player.resume(); } catch (e) {}
}
/* La señal buena en iOS: la sesión de audio pasa a «interrupted» con la
   llamada y vuelve a «active» al colgar. */
try {
  if (navigator.audioSession && navigator.audioSession.addEventListener) {
    navigator.audioSession.addEventListener('statechange', () => {
      const est = navigator.audioSession.state;
      if (est === 'interrupted') pausaPorInterrupcionSistema();
      else if (est === 'active') setTimeout(reanudarTrasInterrupcion, 300);
    });
  }
} catch (e) {}
/* Y la pausa que impone el sistema al elemento, venga o no el aviso de
   arriba: si sonaba, queríamos sonar y no pausamos nosotros hace nada,
   es una interrupción (llamada), no una pausa a mano. */
audio.addEventListener('pause', () => {
  if (_interrupcionSistema || _micPidiendo || audio.ended) return;
  if (Date.now() - _pausaNuestraEn < 1500) return;
  if (!_quiereSonar || _resolviendo || _esperaRed) return;
  if (player.state !== SoundDSState.PLAYING
      && player.state !== SoundDSState.BUFFERING) return;
  pausaPorInterrupcionSistema();
});
audio.addEventListener('playing', () => { _interrupcionSistema = false; });
/* Red de seguridad del autoavance (02/01/2027): si la canción que entra
   suena con el factor de fundido aún bajo y no estamos en los últimos
   3 s, se restaura el volumen ya. La segunda nunca muda por herencia. */
audio.addEventListener('playing', () => {
  try {
    if (_fundidoFactor < 1 && !_enFundido) fundidoReset();
    else if (_fundidoFactor < 0.5 && audio.currentTime < 3.5) fundidoReset();
  } catch (e) {}
});
/* Red de seguridad sin bucle: mientras dure la interrupción se mira si
   la sesión ya volvió (algunos iOS no mandan el statechange a la PWA
   bloqueada). Solo se reanuda con señal positiva, nunca a ciegas
   encima de la llamada. */
setInterval(() => {
  if (!_interrupcionSistema) return;
  const ses = navigator.audioSession && navigator.audioSession.state;
  /* Ojo: que un contexto siga «running» NO prueba que la llamada acabó
     (puede no haberse interrumpido nunca): solo vale si estuvo
     «interrupted» y ha vuelto a «running». Sin eso, la música
     resucitaría cada 2 s encima de la llamada. */
  const ctxRecuperado = _ctxEstuvoInterrumpido
    && ((audioCtx && audioCtx.state === 'running')
        || (window.__silencio && window.__silencio.state === 'running'));
  if (ses === 'active' || (ses !== 'interrupted' && ctxRecuperado)) {
    reanudarTrasInterrupcion();
  }
}, 2000);

function reanudarEnPosicionSiFalta() {
  if (_interrupcionSistema) return;  /* llamada en curso: no resucitar */
  if (_esperaRed) return;   /* ya hay espera con su reintento programado */
  if (!_quiereSonar || _micPidiendo || !sonandoAhora || !navigator.onLine) return;
  if (!sonandoAhora.fuente || sonandoAhora.archivo) return;  /* fichero propio: re-resolver no arregla nada */
  /* Cambio de canción en marcha: mientras se resuelve la nueva, el <audio>
     todavía tiene la ANTERIOR parada y su currentTime es el segundo en el que
     se quedó. Reintento AQUÍ la nueva se resolvía otra vez y acababa
     recibiendo esa posición vieja (18/12/2026: «la segunda canción se
     reproduce desde el mismo segundo donde he parado la primera»). Mientras
     haya una resolución pendiente no hay nada que reanudar. */
  if (_resolviendo) return;
  if (Date.now() - _ultimoReintentoRed < 8000) return;
  /* Tope: si la canción sigue sin sonar tras 3 reintentos (p. ej. la
     dirección caduca en cada intento), se desiste con el error a la vista.
     Sin esto, la vigía entraba en un bucle infinito de «Reintentant…»
     (Albert, 14/12/2026: «error y reintentos constantes y no me reproduce»).
     El contador se pone a cero cuando la posición avanza de verdad o al
     elegir una canción a mano. */
  if (_reintentosRedSeguidos >= 2) {
    _quiereSonar = false;
    return;
  }
  _ultimoReintentoRed = Date.now();
  _reintentosRedSeguidos++;
  const pos = audio.currentTime || 0;
  sonarFicha(sonandoAhora, { reintento: true }).then(ok => {
    if (ok && pos > 2) { try { audio.currentTime = pos; } catch (e) {} }
  }).catch(() => {});
}

/* ================= LA VIGÍA DEL FINAL =================
   Con el móvil bloqueado, el navegador deja de mandar «timeupdate» a menudo:
   llega a saltos, una vez por segundo o peor. El fundido y el salto
   anticipado se quedaban sin ejecutar y la canción se CORTABA en seco en el
   último segundo (Albert, 05/12/2026). Esta vigía mira cada 250 ms por su
   cuenta, así que no depende de que el navegador avise. */
function vigiaDelFinal() {
  suenoTick();                  /* sueño: desvanecer y parar a su hora */
  /* Cobertura que vuelve: si queríamos sonar y el audio se quedó parado
     (o lleva 8 s sin avanzar habiendo red), se re-resuelve y se sigue en
     el mismo segundo. La URL de la canción caduca sin red y el <audio>
     solo no vuelve nunca (Albert, 14/12/2026). */
  if (_quiereSonar && !_micPidiendo && sonandoAhora && !_esperaRed
      && !_interrupcionSistema) {
    const ahoraRed = Date.now();
    if (!audio.paused && audio.currentTime !== _ultimoPos) {
      _ultimoPos = audio.currentTime;
      _posDesde = ahoraRed;
      _reintentosRedSeguidos = 0;   /* suena y avanza: la red ya no es el problema */
    }
    if (!navigator.onLine) {
      /* Sin cobertura y la posición lleva 8 s sin avanzar: si la que viene
         está entera en el aparato se pasa a ella y la música sigue; si no,
         espera honesta y reintento solo al volver la red (24/12/2026). */
      if (_posDesde && ahoraRed - _posDesde > 8000) {
        const entera = siguienteEnteraEnAparato();
        if (entera && estado.repeticion !== 'una') {
          _posDesde = ahoraRed;   /* no repetir el salto en el mismo tick */
          mover(entera.indice);
        } else {
          entrarEsperaRed(sonandoAhora, { reanudar: audio.currentTime || 0 });
        }
      }
    } else if ((audio.paused || ahoraRed - _posDesde > 8000) &&
        ahoraRed - _ultimoReintentoRed > 8000) {
      reanudarEnPosicionSiFalta();
    }
  }
  /* Salto de silencios largos con el analizador ya montado: si no se oye
     nada durante 6 s seguidos, se avanza de 10 en 10 hasta encontrar
     música (huecos entre temas en directo, intros mudas…). Sin analizador
     no se toca nada: en iPhone el grafo solo se crea a mano (EQ/karaoke). */
  if (!audio.paused && analizador && audioCtx &&
      audioCtx.state === 'running' && audio.duration > 20) {
    if (!_silBuf || _silBuf.length !== analizador.fftSize) {
      _silBuf = new Float32Array(analizador.fftSize);
    }
    analizador.getFloatTimeDomainData(_silBuf);
    let sumaSil = 0;
    for (let i = 0; i < _silBuf.length; i++) sumaSil += _silBuf[i] * _silBuf[i];
    const rmsSil = Math.sqrt(sumaSil / _silBuf.length);
    const ahoraSil = Date.now();
    /* La posición TAMBIÉN avanza: si el audio corre, no hay silencio real.
       Sin esta guardia, un analizador sin señal (contexto de audio parado,
       pestaña de fondo…) daba «silencio» falso y la vigía saltaba +10 s
       cada pocos segundos: la canción daba brincos (Albert, 19/12/2026,
       visto en directo: 69.7 → 79.8). */
    const corriendo = !audio.paused && audio.currentTime > 0 &&
                      audio.currentTime !== (_silUltimaPos ?? -1);
    _silUltimaPos = audio.currentTime;
    if (corriendo) {
      /* suena y avanza: el audio fluye, nada de saltos por silencio */
      _silDesde = 0;
    } else if (rmsSil < 0.01) {
      if (!_silDesde) _silDesde = ahoraSil;
      else if (ahoraSil - _silDesde >= 6000) {
        const destinoSil = audio.currentTime + 10;
        if (destinoSil < audio.duration - 6) {
          try { audio.currentTime = destinoSil; } catch (e) {}
          _silDesde = ahoraSil - 3000;   /* si sigue mudo, reintenta en 3 s */
        } else {
          _silDesde = 0;                 /* al final: manda el salto normal */
        }
      }
    } else {
      _silDesde = 0;
    }
  } else {
    _silDesde = 0;
  }
  if (_enFundido && audio.paused) {
    /* si se pausa a mitad del fundido, el volumen vuelve a su sitio */
    fundidoReset();
  }
  /* Silencio del final por analizador: RETIRADO (24/12/2026). El
     analizador montado por la normalización no oía señal y el código lo
     leía como silencio: canciones cortadas 13 s antes del final (Estela,
     7 en una tarde). Ninguna canción se corta por esto; el outro marcado
     de SponsorBlock queda solo opt-in, apagado por defecto. */
  if (!audio.paused && audio.src) {
    const dur = duracionFinReal();
    if (dur > 0) {
      const queda = dur - audio.currentTime;
      if (queda <= 3.0 && queda > 0.05 && estado.repeticion !== 'una' &&
          !(typeof AUTOMIX !== 'undefined' && AUTOMIX.activo &&
            (AUTOMIX.preparado || AUTOMIX.cruzando))) {
        /* tres segundos de desvanecido antes del salto, como pedía Albert */
        if (!_enFundido) { _enFundido = true; _volUsuario = _volPuro; }
        _fundidoFactor = Math.max(0.06, queda / 3.0);
        volPoner(_volPuro);   /* reaplica con el factor, sin tocar _volPuro */
        if (queda <= 0.30) { siguienteAutomatico(); return; }
      }
    }
  }
}
setInterval(vigiaDelFinal, 250);
window.addEventListener('online', () => {
  /* Volvió la cobertura: la canción en espera arranca sola, ya. Y la
     precarga de la que viene se completa: si su bajada falló sin red, aquí
     se reintenta (con su retardo normal, sin competir con el arranque). */
  if (_esperaRed) { reintentarEsperaRed(); precargarSiguiente(); return; }
  reanudarEnPosicionSiFalta();
  precargarSiguiente();
});

/* ================= EL SILENCIO QUE MANTIENE EL AUDIO =================
   En el iPhone, si pasa un rato sin que suene NADA, iOS le retira al navegador
   el permiso de reproducir: al cambiar de canción con la pantalla bloqueada
   empezaba sin sonido hasta que se desbloqueaba el móvil (Albert, 05/12/2026).
   Una pista de silencio de un segundo, en bucle y casi inaudible, mantiene el
   permiso concedido para que el cambio de canción suene siempre. */
/* WAV PCM 16 bits, 8 kHz, 0,05 s de silencio (844 bytes -> 1.128 de base64).
   OJO: el valor era el placeholder literal `"' + b64 + '"` desde la 2.1.68
   (08/12/2026): el navegador recibia un `data:` imposible, daba error 4
   (MEDIA_ERR_SRC_NOT_SUPPORTED) y el desbloqueo de audio salia reventado. */
const SILENCIO_WAV =
  'UklGRkQDAABXQVZFZm10IBAAAAABAAEAQB8AAIA+AAACABAAZGF0YSADAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA==';

window.silencioMantener = function () {
  if (window.__silencio) return;
  /* En iOS 17+ se puede declarar además que esta página es de reproducción. */
  try { if (navigator.audioSession) navigator.audioSession.type = 'playback'; } catch (e) {}
  /* ANTES: un <audio> de silencio en bucle. Era la raíz de los saltos: iOS lo
     tomaba como otra fuente Now Playing en 0:00 y el contador de la pantalla
     de bloqueo y de CarPlay saltaba a cero, el botón de pausa volvía solo a
     ⏸ y al pausar la canción desaparecía de la pantalla de bloqueo
     (Albert, 21/12/2026). AHORA: un oscilador WebAudio casi inaudible, que
     mantiene la sesión de audio sin ser un elemento multimedia y sin
     competir por el Now Playing. */
  try {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    const ctx = new AC();
    const osc = ctx.createOscillator();
    const gan = ctx.createGain();
    osc.frequency.value = 20;
    gan.gain.value = 0.0001;
    osc.connect(gan); gan.connect(ctx.destination);
    osc.start();
    window.__silencio = ctx;
    try {
      ctx.addEventListener('statechange', () => {
        if (ctx.state === 'interrupted') { _ctxEstuvoInterrumpido = true; pausaPorInterrupcionSistema(); }
        else if (ctx.state === 'running') {
          setTimeout(reanudarTrasInterrupcion, 300);
        }
      });
    } catch (e) {}
    const despertar = () => {
      if (_interrupcionSistema) return;  /* llamada: no pelear por el audio */
      /* Al esconder/bloquear NO se reanuda: en Android, reanudar un
         AudioContext justo al bloquear puede hacer que Chrome pare la
         canción (Albert, 22/12/2026). Solo al volver a verse o al play. */
      if (document.hidden) return;
      try { if (ctx.state !== 'running') ctx.resume(); } catch (e) {}
    };
    despertar();
    ['pointerdown', 'keydown', 'visibilitychange'].forEach(ev =>
      document.addEventListener(ev, despertar, true));
    if (typeof audio !== 'undefined' && audio) {
      audio.addEventListener('play', despertar);
      audio.addEventListener('pause', despertar);
    }
  } catch (e) { /* sin WebAudio, la app sigue igual */ }
};

/* ================= EL TECLADO EN EL IPHONE =================
   Al abrirse el teclado, iOS encoge la ventana visible pero la página no
   siempre se desplaza lo suficiente: las ultimas filas de la biblioteca
   se quedaban DEBAJO del teclado y habia que andar buscándolas (Albert,
   05/12/2026). Con visualViewport se mide cuánto ocupa el teclado y se le
   suma espacio a la app, para que todo llegue a verse. */
(function tecladoVisible() {
  const vv = window.visualViewport;
  const app = $('app');
  if (!vv || !app) return;
  const altoPleno = vv.height;

  const medir = () => {
    const enfocado = document.activeElement;
    const esCampo = enfocado && /^(INPUT|TEXTAREA)$/.test(enfocado.tagName);
    if (!esCampo) { app.style.paddingBottom = ''; return; }
    const teclado = altoPleno - vv.height;
    app.style.paddingBottom = (teclado > 80) ? Math.round(teclado + 20) + 'px' : '';
  };
  ['resize', 'scroll'].forEach(ev => vv.addEventListener(ev, medir));
  document.addEventListener('focusin', medir);
  document.addEventListener('focusout', () => setTimeout(medir, 140));

  /* Al buscar, los resultados suben para que se vean sin tener que ir
     deslizando con el teclado abierto. */
  const campo = $('bib-buscar-campo');
  if (campo) {
    campo.addEventListener('focus', () => {
      setTimeout(() => {
        const res = $('biblioteca-lista');
        if (res) res.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
      }, 260);
    });
  }
})();

/* El silencio que mantiene el permiso de audio arranca solo cuando suena
   MÚSICA de verdad: así la app no se anuncia como «reproduciendo» en el
   centro de control sin que nadie haya puesto nada (05/12/2026). */
audio.addEventListener('play', function silencioUnaVez() {
  if (window.silencioMantener) window.silencioMantener();
  audio.removeEventListener('play', silencioUnaVez);
});
/* La portada v3 del Inicio también se pinta al ARRANCAR: si no, había que
   salir y volver a entrar para verla (Albert, 06/12/2026). OJO: esta línea
   se coló una vez DENTRO del oyente de 'play' y solo se ejecutaba al poner
   música, dejando la portada vacía (06/12/2026). Va aquí, suelta. */
inicioV3().catch(() => {});
buscarV3().catch(() => {});
bibliotecaV3().catch(() => {});
resumenV3().catch(() => {});
podcastsV3().catch(() => {});
refrescarDescargas().catch(() => {});
aplicarTextos();
comprobarSesion();
configurarProveedoresExternos();
manejarResultadoAuthExterno();

/* ============================================================
   EXPERIENCIA 1.x — INICIO
   Saludo, filtros y secciones construidas con datos REALES
   (historial, estadísticas, listas y favoritos de esta cuenta).
   Nada inventado: si no hay datos, la sección no sale.
   ============================================================ */
let xFiltro = 'todo';          // filtro activo del inicio
let xMemoria = null;           // la memoria musical viva, cuando llega
let gustos = null;             // lo que dice el motor de gustos

/* El motor de gustos: qué le gusta a esta persona, con su historial de
   verdad. Se calcula en el servidor (allí están los datos) y se refresca
   cada rato, no en cada apertura: pesa menos y cambia despacio. */
async function cargarGustos(forzar) {
  if (gustos && !forzar) return gustos;
  try {
    const r = await api('/api/gustos');
    if (r && r.ok) { gustos = r; return r; }
  } catch (e) {}
  return null;
}
setInterval(() => { cargarGustos(true); }, 8 * 60 * 1000);

/* ================= MEMORIA MUSICAL VIVA =================
 * Lo que esta persona ha escuchado, calculado al abrir el inicio con el
 * historial de verdad. No es un resumen de diciembre: esto se consulta
 * cuando quieres. */
async function cargarMemoria() {
  try {
    const r = await api('/api/memoria');
    if (r && r.ok) { xMemoria = r; return r; }
  } catch (e) {}
  return null;
}

/* ---- DESCUBRIMIENTOS: lo que no sabías que tenías en casa ----
   Las joyas (canciones de tus artistas que no has oído) y la lista que se
   renueva cada lunes. Las calcula el servidor (motor/descubrimientos.py):
   aquí solo se guardan y se pintan. Se vacían al salir, como el resto. */
let xJoyas = null;             // «Nunca has oído a…»
let xSemana = null;            // la lista de la semana

let xRadar = null;            // décadas, mes en casa y «juntos»

async function cargarRadar() {
  try {
    const r = await api('/api/descubrir/radar');
    if (r && r.ok) { xRadar = r; return r; }
  } catch (e) {}
  return null;
}

/* Las décadas: una por una, y las flojas se dicen (ahí falta música). */
function xDecadasHTML(d) {
  if (!d || !(d.decadas || []).length) return '';
  return xSeccionHTML(t('desc.decadas'), 'biblioteca',
    `<div class="x-pastillas">${d.decadas.map(x =>
      `<button class="x-artista" data-x-decada="${x.decada}">
         <span class="x-artista-nombre">${x.decada}s</span>
         <span class="x-artista-n">${t('inicio.cancionesN')
           .replace('{n}', String(x.cuantas))}${x.floja
             ? ' · ' + esc(t('desc.floja')) : ''}</span>
       </button>`).join('')}</div>
     <p class="ayuda x-nota">${esc(t('desc.decadasNota'))}</p>`);
}

function xMesHTML(d) {
  if (!d || !(d.mes || []).length) return '';
  return xSeccionHTML(t('desc.mesTit').replace('{mes}', d.mes_nombre || ''),
    'tumusica',
    `<div class="x-lista">${d.mes.slice(0, 8).map(c => {
       const f = biblioteca.find(x => x.id === c.id);
       return f ? xFilaHTML(f, { sub: (c.minutos || 0) + ' ' + t('desc.min'),
                                 jugar: true }) : '';
     }).join('')}</div>`);
}

function xJuntosHTML(d) {
  if (!d || !(d.juntos || []).length) return '';
  return xSeccionHTML(t('desc.juntos'), 'biblioteca',
    `<div class="x-lista">${d.juntos.slice(0, 6).map(c => {
       const f = biblioteca.find(x => x.id === c.id);
       return f ? xFilaHTML(f, { sub: t('desc.juntosN')
         .replace('{n}', String(c.cuantos || 0)), jugar: true }) : '';
     }).join('')}
     <p class="ayuda x-nota">${esc(t('desc.juntosNota'))}</p></div>`);
}

async function cargarDescubrir() {
  const [joyas, semana] = await Promise.all([
    api('/api/descubrir/joyas').catch(() => null),
    api('/api/descubrir/semana').catch(() => null)
  ]);
  if (joyas && joyas.ok) xJoyas = joyas;
  if (semana && semana.ok) xSemana = semana;
  return { joyas: xJoyas, semana: xSemana };
}

function xMotivoJoyas(m) {
  if (m === 'nunca') return t('desc.nunca');
  if (m === 'casi') return t('desc.casi');
  return t('desc.olvidada');
}

function xJoyasHTML(j) {
  if (!j || j.sin_historial) return '';
  const fichas = (j.joyas || []).map(c => biblioteca.find(x => x.id === c.id))
    .filter(c => c);
  if (!fichas.length) return '';
  return xSeccionHTML(t('desc.joyas'), 'biblioteca',
    `<div class="x-lista">${fichas.map(c => xFilaHTML(c, {
       sub: xMotivoJoyas(((j.joyas.find(x => x.id === c.id) || {}).motivo)),
       jugar: true })).join('')}
     <p class="ayuda x-nota">${esc(t('desc.joyasNota'))}</p></div>`);
}

/* Poner una lista entera a sonar, como la máquina del tiempo. */
function xListaEntera(fichas, avisoTexto) {
  const cola = fichas.filter(c => biblioteca.some(x => x.id === c.id));
  if (!cola.length) { aviso(t('listas.vacia')); return; }
  estado.cola = cola;
  estado.indice = 0;
  notifListaActual = avisoTexto;
  reproducir(0);
  aviso(avisoTexto);
}

function xSemanaHTML(s) {
  if (!s || !(s.canciones || []).length) return '';
  const cab = `${t('desc.semana')} · ${esc(t('desc.cambia')
    .replace('{fecha}', s.cambia || ''))}`;
  return xSeccionHTML(t('desc.semanaTit'), 'biblioteca',
    `<div class="x-lista">${s.canciones.slice(0, 8).map(c => {
       const f = biblioteca.find(x => x.id === c.id);
       return f ? xFilaHTML(f, { jugar: true }) : '';
     }).join('')}
     <button class="mini" data-x-semana-todas>${esc(t('desc.tocarTodas'))}</button>
     <p class="ayuda x-nota">${cab}</p></div>`);
}

function xCumpleHTML(s) {
  if (!s || !(s.cumpleanios || []).length) return '';
  const fichas = s.cumpleanios.map(c => biblioteca.find(x => x.id === c.id))
    .filter(Boolean);
  if (!fichas.length) return '';
  return xSeccionHTML(t('desc.cumple'), 'tumusica',
    `<div class="x-lista">${fichas.map(c => xFilaHTML(c, { jugar: true })).join('')}
     <p class="ayuda x-nota">${esc(t('desc.cumpleNota')
       .replace('{fecha}', s.creado || ''))}</p></div>`);
}

/* La sección del inicio: tres cifras grandes, lo descubierto, tu hora y la
   máquina del tiempo (lo que escuchabas hace justo un año). */
function xMemoriaHTML(m) {
  if (!m) return '';
  const fichas = [
    ['mem.minHoy', m.minutos_hoy, 'min'],
    ['mem.minSemana', m.minutos_semana, 'min'],
    ['mem.racha', m.racha_dias, m.racha_dias === 1 ? t('mem.dia') : t('mem.dias')]
  ].filter(f => f[1] > 0);
  if (!fichas.length && !(m.descubiertos || []).length) return '';
  const piezas = [];
  if (fichas.length) {
    piezas.push('<div class="x-mem-cifras">' + fichas.map(f =>
      `<div class="x-mem-cifra"><b>${f[1]}</b><span>${esc(t(f[0]))}`
      + (f[2] ? ' <i>' + esc(f[2]) + '</i>' : '') + '</span></div>').join('')
      + '</div>');
  }
  if ((m.descubiertos || []).length) {
    piezas.push(`<p class="x-mem-desc">${esc(t('mem.descubierto'))}: `
      + m.descubiertos.slice(0, 4).map(a => `<b>${esc(a)}</b>`).join(' · ')
      + '</p>');
  }
  if ((m.mas_escuchado || []).length) {
    const c = m.mas_escuchado[0];
    piezas.push(`<p class="x-mem-top">${esc(t('mem.tuFavorita'))}: `
      + `<b>${esc(c.titulo)}</b> — ${esc(c.artista)}</p>`);
  }
  if (m.tu_hora) {
    piezas.push(`<p class="x-mem-hora">${esc(t('mem.tuHora'))}: <b>${esc(m.tu_hora)}</b></p>`);
  }
  if ((m.hace_un_anyo || []).length) {
    piezas.push(`<button class="mini" id="x-mem-tiempo">`
      + esc(t('mem.haceUnAnyo')) + '</button>');
  }
  return `<section class="x-seccion x-mem">
    <div class="x-seccion-cab"><h2 class="x-seccion-tit">${esc(t('mem.titulo'))}</h2></div>
    <div class="x-mem-cuerpo">${piezas.join('')}</div>
  </section>`;
}

/* La máquina del tiempo: poner lo que se escuchaba hace justo un año. */
function xMemoriaMaquinaDelTiempo() {
  if (!xMemoria || !(xMemoria.hace_un_anyo || []).length) {
    aviso(t('mem.sinRecuerdos'), true);
    return;
  }
  const cola = [];
  for (const c of xMemoria.hace_un_anyo) {
    const ficha = biblioteca.find(x => x.id === c.id);
    if (ficha) cola.push(ficha);
  }
  if (!cola.length) { aviso(t('mem.sinRecuerdos'), true); return; }
  estado.cola = cola;
  estado.indice = 0;
  notifListaActual = t('mem.delAno');
  sonarFicha(cola[0]);
  pintarSiguiente();
  aviso(t('mem.volviendoAlAno'));
}

/* Una fila de la lista: carátula, título, subtítulo y botón de jugar. */
function xFilaHTML(c, opciones) {
  const o = opciones || {};
  const i = biblioteca.findIndex(x => x.id === c.id);
  const fav = favoritos.has(c.id);
  const sub = [c.artista, o.sub].filter(Boolean).join(' · ');
  return `<div class="x-fila" data-i="${i}" data-x-fila="${c.id}">
    <img class="x-fila-cara" src="${portada(c)}" alt="" ${FALLA_CARATULA}>
    <div class="x-fila-info">
      <div class="x-fila-tit">${esc(c.titulo || '')}</div>
      <div class="x-fila-sub">${esc(sub)}</div>
    </div>
    ${o.jugar === false ? '' :
      `<button class="x-fila-jugar" data-x-jugar="${c.id}"
         data-i18n-title="listas.opcionesReproduccion"
         title="${t('listas.opcionesReproduccion')}"
         aria-label="${t('listas.opcionesReproduccion')}">▶</button>`}
    ${o.sinCorazon ? '' :
      `<button class="x-fila-corazon" data-fav="${c.id}" aria-pressed="${fav}"
         aria-label="${t('nav.fav')}">♥</button>`}
  </div>`;
}

/* La tarjeta grande: la carátula manda. */
function xHeroHTML(c, etiqueta, sonando) {
  const i = biblioteca.findIndex(x => x.id === c.id);
  const fav = favoritos.has(c.id);
  return `<div class="x-hero" data-i="${i}">
    <img class="x-hero-fondo" src="${portada(c)}" alt="" aria-hidden="true" ${FALLA_CARATULA}>
    <img class="x-hero-cara" src="${portada(c)}" alt="" ${FALLA_CARATULA}>
    <button class="x-hero-corazon" data-fav="${c.id}" aria-pressed="${fav}"
      aria-label="${t('nav.fav')}">♥</button>
    <div class="x-hero-tapa">
      <div class="x-hero-info">
        <div class="x-fila-sub">${esc(etiqueta || '')}</div>
        <div class="x-hero-tit">${esc(c.titulo || '')}</div>
        <div class="x-hero-sub">${esc(c.artista || '')}</div>
      </div>
      <button class="x-hero-jugar" data-x-jugar="${c.id}"
        data-x-estado="${sonando ? 'sonando' : 'parado'}"
        data-i18n-title="listas.opcionesReproduccion"
        aria-label="${t('listas.opcionesReproduccion')}">${sonando ? '⏸' : '▶'}</button>
    </div>
  </div>`;
}

function xSeccionHTML(titulo, ver, cuerpo) {
  return `<section class="x-seccion">
    <div class="x-seccion-cab">
      <h2 class="x-seccion-tit">${esc(titulo)}</h2>
      ${ver ? `<button class="x-seccion-ver" data-x-ver="${ver}">${t('inicio.verTodo')} ›</button>` : ''}
    </div>
    ${cuerpo}
  </section>`;
}

/* El saludo: la hora que es y el nombre de verdad. Va en su propia función
   porque hay que ponerlo SIEMPRE, incluso cuando la cuenta no tiene nada que
   enseñar todavía: si no, la pantalla se quedaba con «SoundDS» y el nombre
   vacío hasta que recargabas (09/12/2026). */
function saludoPintar() {
  const etq = $('x-hola-etiqueta');
  const nom = $('x-hola-nombre');
  if (!etq || !nom) return;
  const nombre = (usuario && (usuario.nombre || usuario.usuario)) || '';
  const hora = new Date().getHours();
  const cual = hora < 6 ? 'x.saludoNoche' : hora < 13 ? 'x.saludoDias'
           : hora < 21 ? 'x.saludoTarde' : 'x.saludoNoche';
  etq.textContent = t(cual);
  nom.textContent = nombre ? nombre : t('inicio.sub');
  const avatar = $('x-avatar');
  if (avatar) avatar.textContent = (nombre || '\u266a').trim().charAt(0).toUpperCase();
}

/* Pinta el inicio 1.x. Devuelve true si había algo que enseñar. */
async function pintarInicio1x() {
  const caja = $('inicio-1x');
  if (!caja) return false;
  saludoPintar();          // el nombre y la hora, pase lo que pase después
  /* El nombre de la persona, para los títulos que lo llevan («Hecho para
     ti»). Sin esto, una sola sección del Inicio 1.x reventaba y dejaba la
     pantalla a medias (incidencia 51, 11/12/2026). */
  const nombre = (usuario && (usuario.nombre || usuario.usuario)) || '';
  // Primero los datos de verdad, después se decide qué se enseña.
  let listas = [];
  let est = null;
  try {
    const r = await api('/api/listas'); listas = r.listas || [];
    est = await api('/api/estadisticas');
  } catch (e) {}
  if (!xMemoria) await cargarMemoria().catch(() => {});
  if (!gustos) await cargarGustos().catch(() => {});
  const recientes = historial.filter(c => biblioteca.some(x => x.id === c.id));
  const masEscuchadas = (est && est.mas_escuchadas) || [];
  const favoritosBib = biblioteca.filter(c => favoritos.has(c.id));
  const otras = biblioteca.filter(c => !recientes.some(x => x.id === c.id));

  // si esta cuenta no tiene NADA que enseñar, la vista 1.x se aparta
  const subVista = document.querySelector('[data-vista="inicio"] > .vista-sub');
  if (!recientes.length && !masEscuchadas.length && !listas.length
      && !favoritosBib.length && !otras.length) {
    caja.hidden = true;
    if (subVista) subVista.hidden = false;   // vuelve la vista clásica
    return false;
  }
  caja.hidden = false;
  if (subVista) subVista.hidden = true;

  saludoPintar();

  // filtros
  $('x-filtros').innerHTML = X_FILTROS.map(f =>
    `<button class="x-pastilla" data-x-filtro="${f.id}" aria-pressed="${f.id === xFiltro}">${esc(t(f.clave))}</button>`
  ).join('');
  $('x-filtros').querySelectorAll('[data-x-filtro]').forEach(b => {
    b.onclick = () => { xFiltro = b.dataset.xFiltro; pintarInicio1x(); };
  });

  const bloques = [];

  /* El botón de la lista de la semana se enlaza aquí, no en el HTML: la
     sección se pinta cada vez. */
  /* Tocar una década: enseña lo de casa y, si andas flojo, OFRECE música de
     fuera de esa década (salto de década). */
  document.querySelectorAll('[data-x-decada]').forEach(b => {
    b.onclick = async () => {
      const dec = b.dataset.xDecada;
      aviso(t('desc.buscando').replace('{d}', dec));
      let r = null;
      try { r = await api('/api/descubrir/decada-fuera?decada=' + dec); }
      catch (e) { r = null; }
      if (!r || !r.ok || !(r.canciones || []).length) {
        aviso(t('desc.decadaVacia')); return;
      }
      const cuantas = r.canciones.filter(c => c.en_casa).length;
      aviso(t('desc.decadaTraida').replace('{n}', String(r.canciones.length))
        .replace('{casa}', String(cuantas)));
    };
  });

  document.querySelectorAll('[data-x-semana-todas]').forEach(b => {
    b.onclick = () => {
      if (!xSemana) return;
      xListaEntera(xSemana.canciones || [], t('desc.semanaTit'));
    };
  });

  /* ---------- «Suena ahora»: la tarjeta grande, SIEMPRE ----------
     Si algo está sonando, es esa canción. Si no suena nada, el número 1 de lo
     más escuchado: así esta primera tarjeta nunca se queda en negro. */
  const ahora = sonandoAhora && biblioteca.some(x => x.id === sonandoAhora.id)
    ? sonandoAhora : null;
  const hero = ahora || recientes[0] || masEscuchadas[0] || otras[0] || null;
  if (hero) {
    const etiqueta = ahora ? t('inicio.suenaAhoraBig')
                           : t('inicio.paraTi');
    bloques.push(xSeccionHTML(t('inicio.ahoraMismo'), null,
      xHeroHTML(hero, etiqueta, ahora)));
  }

  /* ---------- Memoria musical viva: tus cifras de verdad ----------
     Solo en «Todo»: es un resumen general, y dejarlo siempre hacía que los
     otros filtros no se notaran (Albert, 01/12/2026: «no veo cambios»). */
  const mem = xMemoriaHTML(xMemoria);
  if (mem && quiere('todo')) bloques.push(mem);

  /* ---------- DESCUBRIMIENTOS: joyas y lista de la semana ----------
     Solo en «Todo» y para cuentas con biblioteca: si no hay nada que
     descubrir, la sección no sale (nunca un hueco vacío). */
  if (quiere('todo') && biblioteca.length && !xJoyas && !xSemana) {
    await cargarDescubrir().catch(() => {});
  }
  if (!xRadar && quiere('todo') && biblioteca.length) {
    await cargarRadar().catch(() => {});
  }
  if (xRadar) {
    const dec = xDecadasHTML(xRadar);
    if (dec) bloques.push(dec);
    const mes = xMesHTML(xRadar);
    if (mes) bloques.push(mes);
    const juntos = xJuntosHTML(xRadar);
    if (juntos) bloques.push(juntos);
  }
  if (xJoyas) {
    const j = xJoyasHTML(xJoyas);
    if (j) bloques.push(j);
  }
  if (xSemana) {
    const sm = xSemanaHTML(xSemana);
    if (sm) bloques.push(sm);
    const cu = xCumpleHTML(xSemana);
    if (cu) bloques.push(cu);
  }

  /* ---------- «Empezar a escuchar»: el número 1 de la semana ---------- */
  const numUno = (masEscuchadas.filter(c => biblioteca.some(x => x.id === c.id))
                  || [])[0] || null;
  if (numUno && numUno.id !== (hero && hero.id)) {
    bloques.push(xSeccionHTML(t('inicio.empezar'), null,
      `<div class="x-lista">${xFilaHTML(numUno, { sub: t('tumusica.mas') })}</div>`));
  }

  /* ---------- «Para ti»: lo que dice el MOTOR DE GUSTOS ----------
     Cada fila explica POR QUÉ está ahí: es un artista que escuchas, un
     favorito, o encaja con la energía que sueles elegir. Sin eso, una
     recomendación es un adorno; con el motivo, es una conversación. */
  if (gustos && (gustos.recomendadas || []).length) {
    const fichas = gustos.recomendadas
      .map(r => ({ r, c: biblioteca.find(x => x.id === r.id) }))
      .filter(x => x.c).slice(0, 6);
    if (fichas.length) {
      const razones = {
        favorito: t('gustos.porFavorito'),
        artista: t('gustos.porArtista').replace('{a}', (gustos.artistas[0] || {}).artista || ''),
        energia: t('gustos.porEnergia')
      };
      bloques.push(xSeccionHTML(t('inicio.paraTi'), 'biblioteca',
        `<div class="x-lista">${fichas.map(({ r, c }) => xFilaHTML(c, {
           sub: razones[r.por] || '', jugar: true })).join('')}
         <p class="ayuda x-nota">${esc(t('gustos.como')).replace('{n}',
           String(gustos.escuchadas_distintas || 0))}</p></div>`));
    }
  }

  /* ---------- «Hecho para ti, [nombre]» ---------- */
  const paraTi = [];
  favoritosBib.slice(0, 3).forEach(c => paraTi.push(c));
  recientes.slice(0, 3).forEach(c => {
    if (!paraTi.some(x => x.id === c.id)) paraTi.push(c);
  });
  if (paraTi.length && (quiere('todo') || quiere('novedad'))) {
    bloques.push(xSeccionHTML(
      t('inicio.hechoPara').replace('{nombre}', nombre || t('inicio.tu')),
      'tumusica',
      `<div class="x-lista">${paraTi.slice(0, 6).map(c => xFilaHTML(c)).join('')}</div>`));
  }

  /* ---------- «Más como… [artista]» ---------- */
  const artistaBase = (hero && hero.artista) || (numUno && numUno.artista);
  if (artistaBase && (quiere('todo') || quiere('popular'))) {
    const delMismo = biblioteca.filter(c => c.artista === artistaBase
                                        && c.id !== (hero && hero.id));
    if (delMismo.length) {
      bloques.push(xSeccionHTML(
        t('inicio.masComo').replace('{artista}', artistaBase), 'biblioteca',
        `<div class="x-lista">${delMismo.slice(0, 6)
          .map(c => xFilaHTML(c, { sub: t('inicio.mismoArtista') })).join('')}</div>`));
    }
  }

  /* ---------- «Artistas que te gustan» ---------- */
  const cuantos = {};
  favoritosBib.concat(biblioteca).forEach(c => {
    if (c.artista) cuantos[c.artista] = (cuantos[c.artista] || 0) + 1;
  });
  const artistas = Object.keys(cuantos).sort((a, b) => cuantos[b] - cuantos[a])
    .slice(0, 12);
  if (artistas.length && (quiere('todo') || quiere('popular'))) {
    bloques.push(xSeccionHTML(t('inicio.artistasQueTeGustan'), 'biblioteca',
      `<div class="x-pastillas">${artistas.map(a =>
        `<button class="x-artista" data-x-artista="${esc(a)}">
           <span class="x-artista-nombre">${esc(a)}</span>
           <span class="x-artista-n">${t('inicio.cancionesN')
             .replace('{n}', String(cuantos[a]))}</span>
         </button>`).join('')}</div>`));
  }

  /* ---------- «Nostalgia»: lo que hace tiempo que no suena ---------- */
  const antiguas = historial.filter(c => biblioteca.some(x => x.id === c.id));
  const nostalgia = (antiguas.length > 8 ? antiguas.slice(4) : antiguas)
    .filter((c, i, arr) => arr.findIndex(x => x.id === c.id) === i)
    .slice(-6).reverse();
  if (nostalgia.length && (quiere('todo') || quiere('tendencia'))) {
    bloques.push(xSeccionHTML(t('inicio.nostalgia'), 'tumusica',
      `<div class="x-lista">${nostalgia.map(c => xFilaHTML(c, {
        sub: t('inicio.haceTiempo') })).join('')}</div>`));
  }

  /* ---------- «Prueba otras cosas»: lo que no has escuchado ---------- */
  const porProbar = otras.slice(0, 6);
  if (porProbar.length && (quiere('todo') || quiere('novedad'))) {
    bloques.push(xSeccionHTML(t('inicio.pruebaOtras'), 'biblioteca',
      `<div class="x-lista">${porProbar.map(c => xFilaHTML(c, {
        sub: t('inicio.nuncaEscuchada') })).join('')}</div>`));
  }

  /* ---------- «Canta tú también» (karaoke) ---------- */
  const paraCantar = favoritosBib.concat(biblioteca).slice(0, 6);
  if (paraCantar.length && quiere('todo')) {
    bloques.push(xSeccionHTML(t('inicio.cantaTu'), 'experience',
      `<div class="x-lista">${paraCantar.slice(0, 5).map(c => xFilaHTML(c, {
        sub: t('inicio.karaoke'), jugar: true })).join('')}
       <p class="ayuda x-nota">${t('inicio.karaokeNota')}</p></div>`));
  }

  /* ---------- Juego: adivina la canción ---------- */
  if (biblioteca.length >= 4 && quiere('todo')) {
    bloques.push(xSeccionHTML(t('juego.titulo'), null,
      `<div class="x-lista">
         <p class="ayuda x-nota">${esc(t('juego.sub'))}</p>
         <button class="primario" id="x-juego-abrir">${esc(t('juego.empezar'))}</button>
       </div>`));
  }

  /* ---------- Ambientes: relax, fiesta, concentración… ---------- */
  if (typeof ACTIVIDADES !== 'undefined' && ACTIVIDADES.length && quiere('todo')) {
    bloques.push(xSeccionHTML(t('inicio.ambientes'), 'experience',
      `<div class="x-pastillas">${ACTIVIDADES.map(a =>
        `<button class="x-ambiente" data-x-ambiente="${a.id}">
           <span class="x-ambiente-nombre">${esc(actNombre(a.id))}</span>
           <span class="x-ambiente-texto">${esc(actTexto(a.id))}</span>
         </button>`).join('')}</div>`));
  }

  /* El botón de la máquina del tiempo vive dentro de la sección de memoria,
     que se acaba de añadir: se engancha aquí para no recorrer el DOM otra
     vez. */
  const btTiempo = $('x-mem-tiempo');
  if (btTiempo) btTiempo.onclick = () => xMemoriaMaquinaDelTiempo();

  /* Es `function` y no `const` a propósito: se usa más arriba, para la memoria,
   y así se puede llamar desde los dos sitios. */
function quiere(id) { return xFiltro === 'todo' || xFiltro === id; }
  /* «Suena ahora» está en TODOS los filtros: es lo que está sonando, y es lo
     primero que quieres ver entres por donde entres. */
  if (quiere('popular') && masEscuchadas.length) {
    const filas = masEscuchadas.filter(c => biblioteca.some(x => x.id === c.id)).slice(0, 6);
    if (filas.length) {
      bloques.push(xSeccionHTML(t('tumusica.mas'), 'tumusica',
        `<div class="x-lista">${filas.map(c => xFilaHTML(c)).join('')}</div>`));
    }
  }
  if (quiere('tendencia') && recientes.length > 1) {
    bloques.push(xSeccionHTML(t('inicio.sub'), 'tumusica',
      `<div class="x-lista">${recientes.slice(1, 7).map(c => xFilaHTML(c, { sub: t('inicio.reanudar') })).join('')}</div>`));
  }
  if (quiere('todo') && listas.length) {
    const filas = listas.slice(0, 6).map(l => {
      const mia = l.usuario_id === (usuario && usuario.id);
      const sub = (l.compartida ? t('listas.compartidaConmigo') : t('listas.privada'))
                + (mia ? ' · ' + t('listas.mia') : '');
      return `<button class="x-fila" data-x-lista="${l.id}">
        <span class="x-fila-cara" style="display:grid;place-items:center;font-size:20px">≡</span>
        <span class="x-fila-info">
          <span class="x-fila-tit">${esc(l.nombre)}</span>
          <span class="x-fila-sub">${esc(sub)}</span>
        </span>
        <span class="x-fila-corazon" aria-hidden="true">›</span>
      </button>`;
    }).join('');
    bloques.push(xSeccionHTML(t('nav.listas'), 'listas', `<div class="x-lista">${filas}</div>`));
  }
  /* «Novedad» es lo que se ha añadido últimamente a la biblioteca, no los
     favoritos: se llama Novedad y tiene que traer música nueva. */
  if (quiere('novedad')) {
    const nuevas = biblioteca
      .filter(c => c.anadido)
      .slice()
      .sort((a, b) => (b.anadido || '').localeCompare(a.anadido || ''))
      .slice(0, 6);
    if (nuevas.length) {
      bloques.push(xSeccionHTML(t('x.filtroNovedad'), 'tumusica',
        `<div class="x-lista">${nuevas.map(c => xFilaHTML(c, { sub: t('inicio.nuevoAqui') })).join('')}</div>`));
    }
  }
  /* Los favoritos y las listas son del «Todo». */
  if (quiere('todo') && favoritosBib.length) {
    bloques.push(xSeccionHTML(t('nav.fav'), 'favoritos',
      `<div class="x-lista">${favoritosBib.slice(0, 6).map(c => xFilaHTML(c)).join('')}</div>`));
  }
  if (!bloques.length) {
    bloques.push(`<p class="x-vacio">${t('inicio.sinHistorial')}</p>`);
  }

  const cont = $('x-contenido');
  cont.innerHTML = bloques.join('');
  xEnlazar(cont);
  return true;
}

/* Clicks de la experiencia 1.x. */
function xEnlazar(caja) {
  caja.querySelectorAll('[data-x-jugar]').forEach(b => {
    b.onclick = (ev) => {
      ev.stopPropagation();
      const id = b.dataset.xJugar;
      const c = biblioteca.find(x => x.id === id);
      if (c) { abrirOrdenListaDe(id); }
    };
  });
  caja.querySelectorAll('[data-x-ver]').forEach(b => {
    b.onclick = () => irA(b.dataset.xVer);
  });
  caja.querySelectorAll('[data-x-lista]').forEach(b => {
    b.onclick = () => { const id = b.dataset.xLista; irA('listas'); abrirLista(id); };
  });
  /* Artista: se pone en cola TODO lo de ese artista. */
  caja.querySelectorAll('[data-x-artista]').forEach(b => {
    b.onclick = () => {
      const nombre = b.dataset.xArtista;
      const suyas = biblioteca.filter(c => c.artista === nombre);
      if (!suyas.length) { aviso(t('inicio.sinEseArtista'), true); return; }
      estado.cola = suyas;
      estado.indice = 0;
      notifListaActual = nombre;
      sonarFicha(suyas[0]);
      pintarSiguiente();
    };
  });
  /* El botón del juego, que está en la sección que se acaba de pintar. */
  const btJuego = $('x-juego-abrir');
  if (btJuego) btJuego.onclick = () => juegoAbrir();

  /* Ambiente (relax, fiesta…): se elige y se empieza a escuchar. */
  caja.querySelectorAll('[data-x-ambiente]').forEach(b => {
    b.onclick = () => {
      irA('experience');
      elegirActividad(b.dataset.xAmbiente);
    };
  });
  /* La tarjeta GRANDE entera reproduce: solo era informativa y quien la
     tocaba esperaba música (Albert, 11/12/2026: «¿no me la reproduce?»).
     El corazón y el botón ▶ quedan fuera (el ▶ ya pausa/reanuda solo). */
  caja.querySelectorAll('.x-hero').forEach(h => {
    h.onclick = (ev) => {
      if (ev.target.closest('[data-fav]') || ev.target.closest('.x-hero-jugar')) return;
      const id = h.dataset.i !== undefined
        ? biblioteca[Number(h.dataset.i)]?.id : null;
      if (!id) return;
      abrirOrdenListaDe(id);
    };
  });
  /* La tarjeta grande: si está sonando esa misma canción, pausa. */
  caja.querySelectorAll('.x-hero-jugar').forEach(b => {
    b.onclick = (ev) => {
      ev.stopPropagation();
      const id = b.dataset.xJugar;
      if (b.dataset.xEstado === 'sonando'
          && sonandoAhora && sonandoAhora.id === id
          && player.state === SoundDSState.PLAYING) {
        pausarYGuardar();
        b.textContent = '▶';
        b.dataset.xEstado = 'parado';
        return;
      }
      abrirOrdenListaDe(id);
    };
  });
  enlazar(caja);
}

/* Cola con UNA canción: el botón de jugar de la fila */
function abrirOrdenListaDe(id) {
  const c = biblioteca.find(x => x.id === id);
  if (!c) return;
  estado.cola = [c];
  estado.indice = 0;
  sonarFicha(c);
  pintarSiguiente();
}


/* ============================================================
   Experiencia 1.x: las CINCO VISTAS del modo disco
   ============================================================
   Lo que pidió Albert (01/12/2026), en este orden:

     1. Dalí  → solo la carátula derritiéndose (js/derretir.js).
     2. Cubo  → la carátula en el anillo y un cubo 3D debajo, dinámico.
     3. Lava  → lava de verdad llenando el panel, que salpica la carátula.
     4. Rueda → la carátula dentro de un círculo cuyo aro cambia de color
                con el tiempo de la canción.
     5. Cassette → el cassette de siempre, como una vista más.

   Se pasa de una a otra TOCANDO DENTRO del panel. Las dos primeras y la
   quinta no las dibuja el motor de la lava: se encienden o se apagan aquí.
   El motor (js/lava.js) dibuja cubo, lava y rueda. */

/* Diez vistas (Albert, 22/12/2026): las seis fotográficas en bucle de
   vídeo primero (empieza por Lava) y de las dibujadas solo quedan Flocs,
   Boles, Roda del Temps y Cassette. Fuera el Cubo y la Lámpara de canvas:
   las nuevas las sustituyen. */
const VISTAS_DISCO = [
  { id: 'lavafoto', clave: 'vistas.lavaFoto', video: 'vistes/lava' },
  { id: 'cara',     clave: 'vistas.cara',     video: 'vistes/cara' },
  { id: 'cubfoto',  clave: 'vistas.cubFoto',  video: 'vistes/cub' },
  { id: 'vinil',    clave: 'vistas.vinil',    video: 'vistes/vinil' },
  { id: 'marcs',    clave: 'vistas.marcs',    video: 'vistes/marcs' },
  { id: 'caratula', clave: 'vistas.caratulaFoto', video: 'vistes/caratula' },
  { id: 'copos',    clave: 'vistas.copos' },
  { id: 'lava',     clave: 'vistas.lava' },
  { id: 'rueda',    clave: 'vistas.rueda' },
  { id: 'cinta',    clave: 'vistas.cinta' },
];

/* ---- vistas de vídeo: perezosas y mudas (22/12/2026) ----
   Solo se descarga la vista activa; de la siguiente solo el póster
   (~50 KB), nunca el vídeo. El vídeo va muted+playsinline y sin
   controles: en iOS un vídeo mudo en línea no roba la sesión de audio
   ni pausa la música (la sesión sigue siendo de app.js, como siempre).
   Se pausa si la vista no se ve, la app se oculta o la música para. */
let _vistaVideoActual = '';
let _vistaVideoVigia = 0;
function xVideoSincronizar() {
  const v = $('x-vista-video');
  if (!v || !_vistaVideoActual) return;
  const debe = escModo === 'disco' && !document.hidden
    && audio && !audio.paused && !audio.ended;
  if (debe) { const pr = v.play(); if (pr) pr.catch(() => {}); }
  else if (!v.paused) v.pause();
}
function xVideoPoner(vista) {
  const v = $('x-vista-video');
  const poster = $('x-vista-poster');
  if (!v) return;
  clearTimeout(_vistaVideoVigia);
  if (!vista.video) { _vistaVideoActual = ''; v.pause();
    v.classList.remove('sonando');
    if (poster) poster.removeAttribute('src');
    const esc = $('x-disco-escena');
    if (esc) esc.style.removeProperty('--vista-poster');
    return; }
  if (_vistaVideoActual !== vista.video) {
    _vistaVideoActual = vista.video;
    /* Rutas ABSOLUTAS: la del póster desenfocado (--vista-poster) se
       resuelve contra css/ y «vistes/…» daba 404 (fondo negro). Y el
       póster va también como <img> visible debajo del vídeo: si iOS
       no deja sonar el mp4, se ve la imagen, nunca un negro vacío
       (Albert, 23/12/2026: «hi ha vistes q no es veuen res»). */
    const base = '/' + vista.video;
    v.classList.remove('sonando');
    if (poster) poster.src = base + '.webp';
    v.poster = base + '.webp';
    const escena = $('x-disco-escena');
    if (escena) escena.style.setProperty('--vista-poster',
      'url("' + base + '.webp")');
    v.muted = true; v.defaultMuted = true;
    v.playsInline = true;
    v.setAttribute('muted', ''); v.setAttribute('playsinline', '');
    v.preload = 'auto';
    v.src = base + '.mp4';
    v.load();
    /* Solo se enseña el vídeo cuando de verdad suena; si falla o no
       arranca, queda el póster fijo y la vista sigue existiendo. */
    v.onplaying = () => v.classList.add('sonando');
    v.onerror = () => { v.classList.remove('sonando'); };
    _vistaVideoVigia = setTimeout(() => {
      if (v.readyState < 2) v.classList.remove('sonando');
    }, 3000);
    const i = VISTAS_DISCO.findIndex(x => x.id === vista.id);
    const sig = VISTAS_DISCO[(i + 1) % VISTAS_DISCO.length];
    if (sig && sig.video) { const im = new Image(); im.src = '/' + sig.video + '.webp'; }
  }
  xVideoSincronizar();
}
audio.addEventListener('play', xVideoSincronizar);
audio.addEventListener('pause', xVideoSincronizar);
document.addEventListener('visibilitychange', xVideoSincronizar);
let xVistaDisco = (() => { try {
  return Math.max(0, parseInt(localStorage.getItem('soundds.vistaDisco') || '0', 10) || 0);
} catch (e) { return 0; } })();

/* Pone una vista: enseña lo suyo y esconde lo demás. */
function xDiscoVista(i, avisar) {
  const panel = document.querySelector('.esc-panel[data-modo="disco"]');
  if (!panel) return;
  /* El anillo se mide otra vez: según la vista, la lona está dentro del
     panel o lo llena entero, y el tamaño del anillo cambia. */
  xDiscoMedir();
  const n = (i + VISTAS_DISCO.length) % VISTAS_DISCO.length;
  const vista = VISTAS_DISCO[n];
  xVistaDisco = n;
  try { localStorage.setItem('soundds.vistaDisco', String(n)); } catch (e) {}
  panel.dataset.vista = vista.id;

  /* El nombre de la vista NO se escribe sobre la imagen ni debajo
     (Albert, 23/12/2026: «si no surt, no passa res»). Queda solo como
     etiqueta accesible de la escena, para quien no ve la pantalla. */
  const escena = $('x-disco-escena');
  if (escena) escena.setAttribute('aria-label', t(vista.clave));

  /* Motores: solo se enciende lo que se ve. El cassette vuelve a su
     pestaña SIEMPRE que no es su vista (Albert, 03/12/2026). */
  if (vista.video) {
    xLavaParar(); daliParar(); cintaDevolver(); xVideoPoner(vista);
  } else if (vista.id === 'cinta') {
    xLavaParar(); daliParar(); xVideoPoner(vista); cintaALlevar();
  } else {
    daliParar(); xVideoPoner(vista); cintaDevolver(); xLavaArrancar();
    if (lava) {
      const cual = Math.max(0, ESCENAS.findIndex(e => e.id === vista.id));
      lava.escena = cual;
      lava.medir();
    }
  }
}

/* Tocar dentro del panel pasa a la vista siguiente. */
function xVistaSiguiente() {
  xDiscoVista(xVistaDisco + 1, true);
}

/* El cassette es una vista más: el mismo bloque se MUEVE al panel del disco
   mientras se ve y vuelve al suyo al salir. No se duplica nunca. */
function cintaALlevar() {
  const bloque = document.querySelector('.cinta');
  const destino = $('x-disco-escena');
  if (!bloque || !destino) return;
  if (bloque.parentElement === destino) { cintaArrancar(); return; }
  destino.insertBefore(bloque, $('x-disco-anillo'));
  cintaArrancar();
}

function cintaDevolver() {
  const bloque = document.querySelector('.cinta');
  const casa = document.querySelector('.esc-panel[data-modo="cinta"]');
  if (!bloque || !casa || bloque.parentElement === casa) return;
  casa.appendChild(bloque);
}

/* El motor de las tres vistas dibujadas. UN solo motor a propósito: antes se
   elegía entre WebGL y canvas 2D según el navegador, y cada uno tenía su
   propia lista de vistas, así que las cinco que pidió Albert no estaban en
   ninguna de las dos. Ahora hay una lista y un motor (02/12/2026). */
function xLavaArrancar() {
  const lona = $('x-lava-lona');
  if (!lona) return;
  if (!lava) {
    lava = new Lava(lona, analizador || null, audio, () => {
      return sonandoAhora ? portada(sonandoAhora) : '';
    });
  }
  lona.dataset.motor = '2d';
  lava.medir();
  lava.arrancar();
  window.lavaSonido = lava;
}

function xLavaParar() {
  if (lava) lava.parar();
  if (lavaGL) lavaGL.parar();
}


/* ================= MODO DALÍ: LA CARÁTULA SE DESHACE =================
 * Lo que pidió Albert (01/12/2026): «que se viera que la carátula se deshace,
 * al estilo un cuadro de Dalí, en movimiento, con diferentes imágenes, como
 * las que te pasé. No que se vea algo fijo y detrás o delante la carátula:
 * que fuera la carátula dinámica que hace algo la PROPIA carátula».
 *
 * El motor está en js/derretir.js. Aquí solo se le da de comer: la carátula
 * que suena y, si hay, otras de la biblioteca para que vayan turnándose. */
let dali = null;

/* La carátula del derretido, puesta al día SIN reiniciar el motor: se llama
   cada vez que cambia la canción (Albert, 03/12/2026: «paso de canción y no
   se actualiza la vista si no cambio a otra vista»). Antes el lienzo se
   quedaba con la foto de la canción anterior hasta que se tocaba para cambiar
   de vista, que es cuando se re-arma el motor. */
function daliPoner(c) {
  if (!dali || !window.Derretir) return;
  const u = c ? portada(c) : '';
  let completa = '';
  if (u) {
    try { completa = new URL(u, location.href).href; } catch (e) { completa = u; }
  }
  if (!completa) completa = SIN_CARATULA;
  dali.cargar([completa]);
  dali.iActual = 0;
  dali.iSiguiente = -1;
  dali.t = 0;
  dali.tMezcla = 0;
}

function daliArrancar() {
  const lona = $('dali-lona');
  if (!lona || !window.Derretir) return;
  /* Las carátulas: primero la que suena, después otras de casa. Así hay
     «diferentes imágenes» turnándose, como pedía Albert. */
  const c = cancionSonando();
  const urls = [];
  /* La carátula como dirección COMPLETA. Con la ruta relativa el navegador la
     resuelve respecto a la URL del documento, y el `<canvas>` la pide de otra
     manera: el resultado eran carátulas que no cargaban y un lienzo en blanco.
     Aquí se resuelve una sola vez y ya. */
  const poner = (f) => {
    const u = portada(f);
    if (!u) return;
    try { urls.push(new URL(u, location.href).href); }
    catch (e) { urls.push(u); }
  };
  /* SOLO la que suena. Antes se turnaban con otras de la biblioteca, y el
     derretido iba cambiando de canción por su cuenta mientras sonaba otra
     (Albert, 01/12/2026: «va cambiando entre las carátulas de mi música, no
     se queda en la que suena»). */
  if (c) poner(c);
  if (!urls.length) { urls.push(SIN_CARATULA); }

  if (!dali) {
    dali = new window.Derretir({ lona: lona });
  } else {
    dali.parar();
  }
  dali.lona = lona;
  dali.ctx = lona.getContext('2d');
  dali.cargar(urls);
  dali.iActual = 0;
  dali.iSiguiente = -1;
  dali.t = 0;
  dali.tMezcla = 0;
  dali.arrancar();
}

function daliParar() {
  if (dali) dali.parar();
}
