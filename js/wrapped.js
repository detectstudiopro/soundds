/* ============================================================
   SoundDS — «TU AÑO MUSICAL» (estilo Wrapped)
   ============================================================
   La memoria musical de la casa, contada como una historia: pantalla completa,
   una tarjeta cada vez, fondo con luz de verdad (motor WebGL en
   js/wrapped-gl.js) y avance con un toque, como las historias de siempre.

   Nada de líneas ni formas planas: cada tarjeta tiene SU escena
   (nébula, vinilo, podio, iridiscencia), sus colores y, si los datos traen
   carátula, la foto de verdad de la canción.

   Se lee sola en voz alta si quieres, late con la música que suena, se
   comparte como imagen (post 4:5 o historia 9:16) y al final lanza confeti.

   Sin tocar el servidor: los datos salen de /api/musica/resumen-anual, que ya
   existe. Si el navegador no da WebGL, se ve igual con un fondo degradado.
   ============================================================ */

import { WrappedGL } from './wrapped-gl.js?v=__VERSION__';
import { t as _t } from './i18n.js?v=__VERSION__';
import { grabarTarjeta, videoSoportado } from './wrapped-video.js?v=__VERSION__';

/* cada tarjeta: su escena y sus dos colores */
const PALOS = [
  { escena: 1, a: [0.36, 0.16, 0.60], b: [1.00, 0.20, 0.55] },  /* nébula violeta */
  { escena: 2, a: [0.16, 0.20, 0.42], b: [0.35, 0.72, 1.00] },  /* vinilo azul */
  { escena: 4, a: [0.85, 0.28, 0.24], b: [1.00, 0.78, 0.30] },  /* iridiscencia fuego */
  { escena: 3, a: [0.20, 0.32, 0.55], b: [0.98, 0.55, 0.85] },  /* podio magenta */
  { escena: 1, a: [0.12, 0.42, 0.40], b: [0.20, 0.95, 0.72] },  /* nébula agua */
  { escena: 2, a: [0.40, 0.14, 0.50], b: [0.98, 0.36, 0.78] },  /* vinilo magenta */
  { escena: 3, a: [0.16, 0.24, 0.52], b: [0.55, 0.42, 1.00] },  /* iridiscencia añil */
  { escena: 1, a: [0.46, 0.14, 0.22], b: [1.00, 0.44, 0.24] },  /* nébula brasa */
];

let cont = null;         /* el contenedor del visor */
let lona = null;
let motor = null;
let tarjetas = [];       /* [{html, escena, colores, voz}] */
let actual = 0;
let palActual = PALOS[0];
let reloj = null;
let vozOn = false;       /* el narrador se enciende a mano */
let hablando = null;
let nivelRaf = null;
let cancionTopId = '';   /* para el botón «escucharla otra vez» */

/* ---------- los textos: los mismos que usa la app ---------- */
const _tx = (k, d) => {
  try { const v = _t(k); return (v && v !== k) ? v : d; } catch (e) { return d; }
};
const T = {
  titulo: _tx('wrapped.titulo', 'Tu año musical'),
  pista: _tx('wrapped.pista', 'Toca para seguir'),
  compartir: _tx('wrapped.compartir', 'Compartir'),
  historia: _tx('wrapped.historia', 'Historia'),
  escuchar: _tx('wrapped.escuchar', 'Escucharla otra vez'),
  empezar: _tx('wrapped.empezar', 'Empezar'),
  sinDatos: _tx('wrapped.sinDatos', 'Todavía no hay suficientes escuchas para contarlo.'),
  minutos: _tx('wrapped.minutos', 'minutos de música'),
  canciones: _tx('wrapped.canciones', 'canciones distintas'),
  artistaTop: _tx('wrapped.artistaTop', 'Tu artista del año'),
  cancionTop: _tx('wrapped.cancionTop', 'Tu canción del año'),
  topCanciones: _tx('wrapped.topCanciones', 'Las que más has puesto'),
  decada: _tx('wrapped.decada', 'Tu década'),
  genero: _tx('wrapped.genero', 'Género'),
  mesTop: _tx('wrapped.mesTop', 'Tu mes'),
  racha: _tx('wrapped.racha', 'Tu racha'),
  diasSeguidos: _tx('wrapped.diasSeguidos', 'días seguidos con música'),
  recordDia: _tx('wrapped.recordDia', 'Tu día más musical'),
  horaTop: _tx('wrapped.horaTop', 'Tu hora sagrada'),
  semanaTop: _tx('wrapped.semanaTop', 'Tu día de la semana'),
  descubrimientos: _tx('wrapped.descubrimientos', 'Descubriste'),
  nuevas: _tx('wrapped.nuevas', 'canciones que no conocías'),
  acabadas: _tx('wrapped.acabadas', 'Veces que te la acabaste'),
  saltos: _tx('wrapped.saltos', 'Veces que saltaste'),
  final: _tx('wrapped.final', 'Y esto solo es el principio'),
  video: _tx('wrapped.video', 'Vídeo'),
  grabando: _tx('wrapped.grabando', 'Grabando'),
  videoListo: _tx('wrapped.videoListo', 'Vídeo listo'),
  sinVideo: _tx('wrapped.sinVideo', 'Tu navegador no deja grabar vídeo; te doy la imagen'),
  vozOn: _tx('wrapped.vozOn', 'Narrador activado'),
  vozOff: _tx('wrapped.vozOff', 'Narrador silenciado'),
  faltaToken: _tx('wrapped.faltaToken', 'Falta conectar Instagram en Ajustes; cuando lo conectes, este botón publica solo'),
};

const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio',
               'julio', 'agosto', 'septiembre', 'octubre', 'noviembre',
               'diciembre'];

/* ============================================================
   Las tarjetas, con los datos de verdad
   ============================================================
   El endpoint responde {ok, resumen: {anio, resumen:{...}, afinidades:{...},
   canciones:[...], comportamiento:{...}, actividad:[...], evolucion:[...],
   records:{...}}} — todo dentro de «resumen», un nivel más adentro.
   ============================================================ */
function tarjetasDe(datos) {
  const env = (datos && datos.resumen) || {};
  const r = env.resumen || {};
  const afin = env.afinidades || {};
  const canciones = env.canciones || [];
  const comp = env.comportamiento || {};
  const evolucion = env.evolucion || [];
  const rec = env.records || {};
  const anio = env.anio || (evolucion.length ? evolucion[evolucion.length - 1].mes.slice(0, 4) : '');
  const fuera = [];

  const artistaTop = Object.keys(afin.artista || {})[0] || '';
  const generoTop = Object.keys(afin.genero || {})[0] || '';
  const decadaTop = Object.keys(afin.decada || {})[0] || '';
  const cancionTop = canciones[0] || {};
  /* el mes con más segundos, de la evolución que ya se calcula */
  const mesTop = evolucion.reduce((m, e) => (!m || e.segundos > m.segundos ? e : m), null);

  cancionTopId = cancionTop.id || '';

  /* 1 · portada */
  fuera.push({
    escena: 1,
    voz: `${T.titulo} ${anio}`,
    html: `<p class="w-etiqueta">${T.titulo}</p>
           <h1 class="w-grande">${esc(anio)}</h1>
           <p class="w-medio">${T.empezar}</p>`,
  });

  /* 2 · minutos y canciones */
  const minutos = Math.round(r.total_minutos || 0);
  fuera.push({
    escena: 4,
    voz: `${minutos} ${T.minutos}, ${r.canciones_distintas || 0} ${T.canciones}`,
    html: `<p class="w-etiqueta">${T.titulo}</p>
           <h1 class="w-num">${minutos.toLocaleString('es-ES')}</h1>
           <p class="w-medio">${T.minutos}</p>
           <p class="w-chico">${r.canciones_distintas || 0} ${T.canciones}</p>`,
  });

  /* 3 · artista top */
  if (artistaTop) {
    fuera.push({
      escena: 2,
      voz: `${T.artistaTop}: ${artistaTop}`,
      html: `<p class="w-etiqueta">${T.artistaTop}</p>
             <h1 class="w-grande">${esc(artistaTop)}</h1>
             ${generoTop ? `<p class="w-medio">${esc(generoTop)}</p>` : ''}`,
    });
  }

  /* 4 · canción top, con su carátula de verdad */
  if (cancionTop.titulo) {
    fuera.push({
      escena: 2,
      voz: `${T.cancionTop}: ${cancionTop.titulo}, de ${cancionTop.artista || ''}`,
      html: `<p class="w-etiqueta">${T.cancionTop}</p>
             ${foto(cancionTop.portada)}
             <h1 class="w-grande w-tit">${esc(cancionTop.titulo)}</h1>
             <p class="w-medio">${esc(cancionTop.artista || '')}</p>`,
    });
  }

  /* 5 · las 5 que más */
  if (canciones.length > 1) {
    const cinco = canciones.slice(1, 6);
    fuera.push({
      escena: 3,
      voz: `${T.topCanciones}: ` + cinco.map(c => c.titulo).join(', '),
      html: `<p class="w-etiqueta">${T.topCanciones}</p>
             <ol class="w-lista">${cinco.map((c, i) =>
               `<li><b>${i + 2}</b><span>${esc(c.titulo || '')}<i>${esc(c.artista || '')}</i></span></li>`
             ).join('')}</ol>`,
    });
  }

  /* 6 · tu racha de días seguidos */
  if (rec.racha_dias >= 2) {
    fuera.push({
      escena: 1,
      voz: `${rec.racha_dias} ${T.diasSeguidos}`,
      html: `<p class="w-etiqueta">${T.racha}</p>
             <h1 class="w-num">${rec.racha_dias}</h1>
             <p class="w-medio">${T.diasSeguidos}</p>
             <p class="w-chico">${esc(fechaLarga(rec.racha_desde))} → ${esc(fechaLarga(rec.racha_hasta))}</p>`,
    });
  }

  /* 7 · tu día más musical */
  if (rec.dia_top) {
    fuera.push({
      escena: 4,
      voz: `${T.recordDia}: ${Math.round(rec.dia_top_minutos || 0)} minutos`,
      html: `<p class="w-etiqueta">${T.recordDia}</p>
             <h1 class="w-grande">${esc(fechaLarga(rec.dia_top))}</h1>
             <h1 class="w-num">${Math.round(rec.dia_top_minutos || 0)}</h1>
             <p class="w-medio">${T.minutos}</p>`,
    });
  }

  /* 8 · tu mes */
  if (mesTop && mesTop.mes) {
    const mm = mesTop.mes.split('-');
    const nombre = MESES[(parseInt(mm[1], 10) || 1) - 1] || '—';
    fuera.push({
      escena: 1,
      voz: `${T.mesTop}: ${nombre}`,
      html: `<p class="w-etiqueta">${T.mesTop}</p>
             <h1 class="w-grande">${esc(nombre)}</h1>
             <p class="w-medio">${Math.round((mesTop.segundos || 0) / 60).toLocaleString('es-ES')} ${T.minutos}</p>`,
    });
  }

  /* 9 · tu hora sagrada */
  if (rec.hora_top >= 0) {
    fuera.push({
      escena: 6,
      voz: `${T.horaTop}: las ${rec.hora_top} horas`,
      html: `<p class="w-etiqueta">${T.horaTop}</p>
             <h1 class="w-grande">${String(rec.hora_top).padStart(2, '0')}:00</h1>
             <p class="w-medio">${Math.round(rec.hora_top_minutos || 0).toLocaleString('es-ES')} ${T.minutos}</p>`,
    });
  }

  /* 10 · tu día de la semana */
  if (rec.dia_semana_top) {
    fuera.push({
      escena: 7,
      voz: `${T.semanaTop}: ${rec.dia_semana_top}`,
      html: `<p class="w-etiqueta">${T.semanaTop}</p>
             <h1 class="w-grande">${esc(rec.dia_semana_top)}</h1>
             <p class="w-medio">${Math.round(rec.dia_semana_top_minutos || 0).toLocaleString('es-ES')} ${T.minutos}</p>`,
    });
  }

  /* 11 · década */
  if (decadaTop) {
    fuera.push({
      escena: 5,
      voz: `${T.decada}: ${decadaTop}`,
      html: `<p class="w-etiqueta">${T.decada}</p>
             <h1 class="w-grande">${esc(decadaTop)}</h1>
             <p class="w-medio">${esc(generoTop || '')}</p>`,
    });
  }

  /* 12 · descubrimientos */
  fuera.push({
    escena: 3,
    voz: `${T.descubrimientos}: ${r.canciones_nuevas || 0} ${T.nuevas}`,
    html: `<p class="w-etiqueta">${T.descubrimientos}</p>
           <h1 class="w-num">${r.canciones_nuevas || 0}</h1>
           <p class="w-medio">${T.nuevas}</p>`,
  });

  /* 13 · comportamiento: lo que hiciste con la música */
  if (comp.completas || comp.saltos) {
    fuera.push({
      escena: 6,
      voz: `${T.acabadas}: ${comp.completas || 0}. ${T.saltos}: ${comp.saltos || 0}`,
      html: `<div class="w-dos">
               <div><h1 class="w-num">${comp.completas || 0}</h1>
                    <p class="w-chico">${T.acabadas}</p></div>
               <div><h1 class="w-num">${comp.saltos || 0}</h1>
                    <p class="w-chico">${T.saltos}</p></div>
             </div>`,
    });
  }

  /* 14 · final, con el botón de escucharla otra vez */
  fuera.push({
    escena: 4,
    voz: T.final,
    html: `<p class="w-etiqueta">${T.titulo}</p>
           <h1 class="w-grande">${T.final}</h1>
           <p class="w-medio">${T.pista}</p>`,
  });
  return fuera.length > 1 ? fuera : [{
    escena: 1,
    voz: T.sinDatos,
    html: `<p class="w-etiqueta">${T.titulo}</p>
           <h1 class="w-grande">${T.sinDatos}</h1>`,
  }];
}

function fechaLarga(iso) {
  if (!iso || iso.length < 10) return '';
  const p = iso.slice(0, 10).split('-');
  return `${p[2]} de ${MESES[(parseInt(p[1], 10) || 1) - 1] || ''}`;
}

function foto(url) {
  if (!url) return '';
  return `<img class="w-foto" src="${esc(url)}" alt="" crossorigin="anonymous"
               onerror="this.style.display='none'">`;
}

/* Escapado de HTML. Las entidades se construyen con fromCharCode a
   propósito: quien edite este fichero con herramientas que decodifican
   entidades dejaría el escapado sin efecto (y un nombre de cancion con <
   podria inyectar HTML). */
const _AMP = String.fromCharCode(38);
function esc(s) {
  return String(s == null ? '' : s)
    .replace(new RegExp(_AMP, 'g'), _AMP + 'amp;')
    .replace(/</g, _AMP + 'lt;')
    .replace(/>/g, _AMP + 'gt;')
    .replace(/"/g, _AMP + 'quot;');
}

/* ============================================================
   El visor
   ============================================================ */
function asegurar() {
  if (cont) return true;
  cont = document.createElement('div');
  cont.id = 'wrapped';
  cont.hidden = true;
  cont.innerHTML = `
    <canvas id="wrapped-lona"></canvas>
    <div class="w-progreso" id="wrapped-progreso"></div>
    <div class="w-tarjeta" id="wrapped-tarjeta"></div>
    <button class="w-toque w-izq" id="wrapped-izq" aria-label="Anterior"></button>
    <button class="w-toque w-der" id="wrapped-der" aria-label="Siguiente"></button>
    <div class="w-pie">
      <button class="mini primario" id="wrapped-compartir">${T.compartir}</button>
      <button class="mini" id="wrapped-historia">${T.historia}</button>
      <button class="mini" id="wrapped-escuchar">${T.escuchar}</button>
      <button class="mini" id="wrapped-voz" aria-pressed="false">🎙️</button>
      <button class="mini primario" id="wrapped-video">🎬 ${T.video}</button>
      <button class="mini" id="wrapped-cerrar">✕</button>
    </div>
    <div class="w-confeti" id="wrapped-confeti"></div>`;
  document.body.appendChild(cont);
  lona = document.querySelector('#wrapped-lona');
  motor = new WrappedGL(lona);
  if (motor.listo) motor.arrancar();
  document.querySelector('#wrapped-der').onclick = (e) => {
    e.stopPropagation(); irA(actual + 1);
  };
  document.querySelector('#wrapped-izq').onclick = (e) => {
    e.stopPropagation(); irA(actual - 1);
  };
  document.querySelector('#wrapped-cerrar').onclick = (e) => {
    e.stopPropagation(); cerrar();
  };
  document.querySelector('#wrapped-compartir').onclick = (e) => {
    e.stopPropagation(); compartir(0);
  };
  document.querySelector('#wrapped-historia').onclick = (e) => {
    e.stopPropagation(); compartir(1);
  };
  document.querySelector('#wrapped-escuchar').onclick = (e) => {
    e.stopPropagation(); escucharOtraVez();
  };
  document.querySelector('#wrapped-voz').onclick = (e) => {
    e.stopPropagation(); conmutarVoz();
  };
  document.querySelector('#wrapped-video').onclick = (e) => {
    e.stopPropagation(); hacerVideo();
  };
  return true;
}

function pintar() {
  const t = tarjetas[actual];
  if (!t) return;
  document.querySelector('#wrapped-tarjeta').innerHTML = t.html;
  if (motor && motor.listo) {
    palActual = PALOS[(t.escena - 1) % PALOS.length];
    motor.ponerEscena(palActual.escena);
    motor.colores(palActual.a, palActual.b);
  }
  /* las barras de progreso, una por tarjeta */
  const caja = document.querySelector('#wrapped-progreso');
  caja.innerHTML = tarjetas.map((_, i) =>
    `<i class="${i <= actual ? 'vista' : ''} ${i === actual ? 'ahora' : ''}"></i>`
  ).join('');
  /* el narrador, si está puesto */
  if (vozOn) hablar(t.voz || '');
  /* confeti al llegar al final */
  if (actual === tarjetas.length - 1) confeti();
}

function irA(i) {
  if (i < 0) i = 0;
  if (i >= tarjetas.length) { cerrar(); return; }
  actual = i;
  pintar();
}

/* El fondo LATE con la música que suena: la app publica el nivel de audio
   en window.nivelMusica (puente de app.js). Si no está, el fondo se mueve
   solo con el tiempo, como siempre. */
function latir() {
  if (cont && cont.hidden) return;
  if (motor && motor.listo && typeof window.nivelMusica === 'function') {
    try {
      const v = window.nivelMusica();
      motor.nivel = motor.nivel * 0.7 + Math.max(0, Math.min(1, v)) * 0.3;
    } catch (e) { /* sin nivel: se queda como estaba */ }
  }
  nivelRaf = requestAnimationFrame(latir);
}

function abrir(datos) {
  tarjetas = tarjetasDe(datos);
  asegurar();
  actual = 0;
  cont.hidden = false;
  pintar();
}
  if (nivelRaf) cancelAnimationFrame(nivelRaf);
  nivelRaf = requestAnimationFrame(latir);

function cerrar() {
  if (!cont) return;
  cont.hidden = true;
  if (motor && motor.listo) motor.parar();
  if (reloj) { clearTimeout(reloj); reloj = null; }
  if (hablando) { try { speechSynthesis.cancel(); } catch (e) {} hablando = null; }
  if (nivelRaf) { cancelAnimationFrame(nivelRaf); nivelRaf = null; }
  const cf = document.querySelector('#wrapped-confeti');
  if (cf) cf.innerHTML = '';
}

/* ============================================================
   El narrador: cada tarjeta se lee sola en voz alta
   ============================================================ */
function hablar(texto) {
  if (!texto || !('speechSynthesis' in window)) return;
  try {
    speechSynthesis.cancel();
    const v = new SpeechSynthesisUtterance(texto);
    const idioma = (document.documentElement.lang || 'es').slice(0, 2);
    v.lang = idioma === 'ca' ? 'ca-ES' : 'es-ES';
    v.rate = 1.02;
    hablando = v;
    speechSynthesis.speak(v);
  } catch (e) { /* si el navegador no da voz, no pasa nada */ }
}

function conmutarVoz() {
  vozOn = !vozOn;
  const b = document.querySelector('#wrapped-voz');
  if (b) {
    b.setAttribute('aria-pressed', String(vozOn));
    b.classList.toggle('activo', vozOn);
  }
  if (vozOn) hablar(tarjetas[actual] ? tarjetas[actual].voz || '' : '');
  else if (hablando) { try { speechSynthesis.cancel(); } catch (e) {} hablando = null; }
  avisoLocal(vozOn ? T.vozOn : T.vozOff);
}

function avisoLocal(m) {
  /* OJO: hay un <div id="aviso"> en la página, así que window.aviso es ese
     div y NO la función de avisar. La función se expone a propósito como
     window.avisoSoundDS (puente de app.js), 05/12/2026. */
  if (typeof window.avisoSoundDS === 'function') window.avisoSoundDS(m);
}

/* ============================================================
   Confeti de luz al final
   ============================================================ */
function confeti() {
  const cf = document.querySelector('#wrapped-confeti');
  if (!cf) return;
  const total = 26;
  let html = '';
  for (let i = 0; i < total; i++) {
    const izq = Math.random() * 100;
    const retraso = (Math.random() * 2.4).toFixed(2);
    const dura = (2.6 + Math.random() * 2.2).toFixed(2);
    const tam = (5 + Math.random() * 9).toFixed(1);
    const tono = Math.round(200 + Math.random() * 120);
    html += `<i style="left:${izq}%;animation-delay:${retraso}s;`
         + `animation-duration:${dura}s;width:${tam}px;height:${tam}px;`
         + `background:hsl(${tono},95%,68%)"></i>`;
  }
  cf.innerHTML = html;
}

/* ============================================================
   Escuchar otra vez tu canción del año
   ============================================================ */
function escucharOtraVez() {
  if (!cancionTopId) { avisoLocal(T.sinDatos); return; }
  cerrar();
  /* el puente lo pone la app: reproduce por id y cierra el visor */
  if (window.wrappedEscucharCancion) {
    window.wrappedEscucharCancion(cancionTopId);
  } else {
    avisoLocal('Abre la canción desde tu biblioteca mientras conecto el reproductor');
  }
}

/* ============================================================
   Compartir: imagen de verdad, lista para Instagram o WhatsApp
   formato 0 = post 4:5 · formato 1 = historia 9:16
   ============================================================ */
function textoPlano(t) {
  return (t ? t.html : '').replace(/<[^>]+>/g, ' ').replace(/&[a-z]+;/g, ' ')
    .replace(/\s+/g, ' ').trim();
}

async function compartir(formato) {
  const t = tarjetas[actual];
  if (!t) return;
  try {
    const blob = await imagenTarjeta(t, formato);
    const nombre = formato ? 'soundds-historia.png' : 'soundds-mi-ano-musical.png';
    const fichero = new File([blob], nombre, { type: 'image/png' });
    if (navigator.canShare && navigator.canShare({ files: [fichero] })) {
      await navigator.share({ files: [fichero],
                              title: 'SoundDS · ' + T.titulo,
                              text: T.titulo + ' — soundds.duckdns.org',
                              url: location.origin });
      return;
    }
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = nombre;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 4000);
    avisoLocal('Imagen guardada en tu carpeta de descargas');
    return;
  } catch (e) { /* el usuario canceló, o el navegador no deja compartir */ }

  const texto = textoPlano(t) + ' — soundds.duckdns.org';
  try {
    if (navigator.share) { await navigator.share({ title: 'SoundDS · ' + T.titulo,
                                                   text: texto }); return; }
    await navigator.clipboard.writeText(texto);
    avisoLocal('Copiado para pegarlo donde quieras');
  } catch (e) {
    avisoLocal('No se ha podido compartir');
  }
}

/* El lienzo de la tarjeta: fondo con los colores de la escena, la foto si la
   hay, los textos en grande y la firma. */
async function imagenTarjeta(t, formato) {
  const AN = 1080, AL = formato ? 1920 : 1350;
  const c = document.createElement('canvas');
  c.width = AN; c.height = AL;
  const g = c.getContext('2d');
  const p = PALOS[(t.escena - 1) % PALOS.length];

  g.fillStyle = '#05040a';
  g.fillRect(0, 0, AN, AL);
  const foco = (x, y, rr, col) => {
    const gr = g.createRadialGradient(x, y, 0, x, y, rr);
    gr.addColorStop(0, col.replace('ALPHA', '0.85'));
    gr.addColorStop(1, col.replace('ALPHA', '0'));
    g.fillStyle = gr;
    g.fillRect(0, 0, AN, AL);
  };
  const rgba = (v, a) => `rgba(${v[0] * 255 | 0},${v[1] * 255 | 0},${v[2] * 255 | 0},${a})`;
  foco(AN * 0.5, AL * 0.36, AN * 0.8, rgba(p.a, 'ALPHA'));
  foco(AN * 0.25, AL * 0.8, AN * 0.6, rgba(p.b, 'ALPHA'));

  /* la foto, si la tarjeta la trae y el navegador la deja dibujar */
  const img = document.querySelector('#wrapped-tarjeta img.w-foto');
  const conFoto = img && img.style.display !== 'none' && img.naturalWidth;
  let yFoto = formato ? Math.round(AL * 0.52) : Math.round(AL * 0.60);
  if (conFoto) {
    try {
      const lado = Math.round(AN * (formato ? 0.60 : 0.62));
      const x = (AN - lado) / 2;
      g.save();
      g.shadowColor = 'rgba(0,0,0,.65)';
      g.shadowBlur = 60; g.shadowOffsetY = 18;
      g.drawImage(img, x, yFoto, lado, lado);
      g.restore();
    } catch (e) { /* sin foto: la tarjeta se comparte igual */ }
  }

  /* los textos, en grande y centrados */
  const lineas = (t.html.match(/<p class="w-[^"]*">([\s\S]*?)<\/p>/g) || [])
    .map(l => l.replace(/<[^>]+>/g, '').replace(/&[a-z]+;/g, ' ').trim())
    .filter(Boolean);
  const grande = (t.html.match(/<h1[^>]*>([\s\S]*?)<\/h1>/) || [])[1] || '';
  g.textAlign = 'center';
  g.fillStyle = 'rgba(255,255,255,.78)';
  g.font = '600 30px system-ui, sans-serif';
  /* En la historia el texto baja un poco: antes empezaba demasiado arriba y
     la foto se quedaba sola en la mitad de abajo (Albert, 05/12/2026). */
  let y = formato ? Math.round(AL * 0.155) : 120;
  if (lineas[0]) { g.fillText(lineas[0].toUpperCase(), AN / 2, y); y += 56; }
  if (grande) {
    y += 60;
    g.fillStyle = '#fff';
    const tam = grande.length > 12 ? (formato ? 98 : 108)
                                   : (formato ? 132 : 150);
    g.font = `800 ${tam}px system-ui, sans-serif`;
    if (g.measureText(grande).width > AN - 120) {
      const palabras = grande.split(' ');
      const mitad = Math.ceil(palabras.length / 2);
      const l1 = palabras.slice(0, mitad).join(' ');
      const l2 = palabras.slice(mitad).join(' ');
      g.fillText(l1, AN / 2, y); g.fillText(l2, AN / 2, y + tam);
    } else {
      g.fillText(grande, AN / 2, y);
    }
    y += 100;
  }
  g.fillStyle = 'rgba(255,255,255,.72)';
  g.font = '600 40px system-ui, sans-serif';
  lineas.slice(1, 3).forEach(l => { g.fillText(l, AN / 2, y); y += 56; });

  /* La foto va justo debajo del texto, no en una altura fija: así el bloque
     entero queda centrado en la historia en vez de caerse hacia abajo. */
  if (conFoto) { yFoto = Math.round(y + (formato ? 40 : 30)); }

  /* --- Si la tarjeta es una LISTA (el top 5), se dibujan sus filas. Sin
     esto, la imagen se quedaba solo con la etiqueta y las canciones
     DESAPARECÍAN al compartirla (Albert, 05/12/2026). --- */
  const items = (t.html.match(/<li>[\s\S]*?<\/li>/g) || []).map(l => {
    const limpio = (x) => x.replace(/<[^>]+>/g, '')
        .replace(/&[a-z]+;/g, ' ').replace(/\s+/g, ' ').trim();
    const num = limpio((l.match(/<b>([\s\S]*?)<\/b>/) || [])[1] || '');
    const cuerpo = (l.match(/<span>([\s\S]*?)<\/span>/) || [])[1] || '';
    const artista = limpio((cuerpo.match(/<i>([\s\S]*?)<\/i>/) || [])[1] || '');
    const titulo = limpio(cuerpo.replace(/<i>[\s\S]*?<\/i>/g, ''));
    return { num: num, titulo: titulo, artista: artista };
  });
  if (items.length) {
    y += 24;
    const cx = AN / 2;
    items.forEach((it) => {
      if (it.num) {
        g.font = '800 30px system-ui, sans-serif';
        g.fillStyle = 'rgba(255,255,255,.55)';
        g.fillText(it.num, cx - Math.round(AN * 0.42), y);
      }
      g.font = '700 40px system-ui, sans-serif';
      g.fillStyle = '#fff';
      g.fillText(it.titulo, cx, y);
      if (it.artista) {
        g.font = '400 28px system-ui, sans-serif';
        g.fillStyle = 'rgba(255,255,255,.66)';
        g.fillText(it.artista, cx, y + 40);
        y += 104;
      } else {
        y += 74;
      }
    });
  }

  /* la firma */
  g.fillStyle = 'rgba(255,255,255,.45)';
  g.font = '600 26px system-ui, sans-serif';
  g.fillText('soundds.duckdns.org · ' + T.titulo, AN / 2, AL - 54);

  return await new Promise(res => c.toBlob(res, 'image/png'));
}

/* ============================================================
   El vídeo: fondo de luz moviéndose, con los textos encima
   ============================================================ */
async function hacerVideo() {
  const t = tarjetas[actual];
  if (!t) return;
  const b = document.querySelector('#wrapped-video');
  if (!b) return;

  if (!videoSoportado()) {
    avisoLocal(T.sinVideo);
    compartir(1);              /* que no se quede sin nada: la imagen */
    return;
  }

  b.disabled = true;
  const textoAntes = b.textContent;
  try {
    const blob = await grabarTarjeta({
      lona: lona, motor: motor, tarjeta: t, formato: 1, duracion: 7,
      alProgreso: (p) => { b.textContent = T.grabando + ' ' + Math.round(p * 100) + '%'; }
    });
    b.textContent = T.videoListo;
    const nombre = 'soundds-mi-ano-musical.mp4';
    const fichero = new File([blob], nombre, { type: blob.type || 'video/mp4' });
    if (navigator.canShare && navigator.canShare({ files: [fichero] })) {
      await navigator.share({ files: [fichero], title: 'SoundDS · ' + T.titulo,
                              text: T.titulo + ' — soundds.duckdns.org',
                              url: location.origin });
      return;
    }
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = nombre;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
    avisoLocal(T.videoListo);
  } catch (e) {
    /* el usuario canceló, o el código de vídeo no ha podido: imagen */
    avisoLocal(T.sinVideo);
    compartir(1);
  } finally {
    b.disabled = false;
    b.textContent = textoAntes;
  }
}

export function wrappedAbrir(datos) { abrir(datos); }
export function wrappedCerrar() { cerrar(); }
export function wrappedListo() { return !!cont && !cont.hidden; }