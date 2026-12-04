/* ============================================================
   SoundDS — «TU AÑO MUSICAL» (estilo Wrapped)
   ============================================================
   La memoria musical de la casa, contada como una historia: pantalla completa,
   una tarjeta cada vez, fondo con luz de verdad (motor WebGL en
   js/wrapped-gl.js) y avance con un toque, como las historias de siempre.

   Nada de líneas ni formas planas: cada tarjeta tiene SU escena
   (nébula, vinilo, iridiscencia), sus colores y, si los datos traen
   carátula, la foto de verdad de la canción.

   Sin tocar el servidor: los datos salen de /api/musica/resumen-anual, que ya
   existe. Si el navegador no da WebGL, se ve igual con un fondo degradado.
   ============================================================ */

import { WrappedGL } from './wrapped-gl.js?v=__VERSION__';

/* cada tarjeta: su escena y sus dos colores */
const PALOS = [
  { escena: 1, a: [0.36, 0.16, 0.60], b: [1.00, 0.20, 0.55] },  /* nébula violeta */
  { escena: 2, a: [0.16, 0.20, 0.42], b: [0.35, 0.72, 1.00] },  /* vinilo azul */
  { escena: 3, a: [0.85, 0.28, 0.24], b: [1.00, 0.78, 0.30] },  /* iridiscencia fuego */
  { escena: 1, a: [0.12, 0.42, 0.40], b: [0.20, 0.95, 0.72] },  /* nébula agua */
  { escena: 2, a: [0.40, 0.14, 0.50], b: [0.98, 0.36, 0.78] },  /* vinilo magenta */
  { escena: 3, a: [0.16, 0.24, 0.52], b: [0.55, 0.42, 1.00] },  /* iridiscencia añil */
  { escena: 1, a: [0.46, 0.14, 0.22], b: [1.00, 0.44, 0.24] },  /* nébula brasa */
];

let cont = null;         /* el contenedor del visor */
let lona = null;
let motor = null;
let tarjetas = [];       /* [{html, escena, colores}] */
let actual = 0;
let palActual = PALOS[0];
let reloj = null;

/* ---------- los textos: los mismos que usa la app ---------- */
const T = {
  titulo: 'Tu año musical',
  pista: 'Toca para seguir',
  compartir: 'Compartir',
  empezar: 'Empezar',
  sinDatos: 'Todavía no hay suficientes escuchas para contarlo.',
  minutos: 'minutos de música',
  canciones: 'canciones distintas',
  artistaTop: 'Tu artista del año',
  cancionTop: 'Tu canción del año',
  topCanciones: 'Las que más has puesto',
  decada: 'Tu década',
  genero: 'Género',
  mesTop: 'Tu mes',
  descubrimientos: 'Descubriste',
  nuevas: 'canciones que no conocías',
  acabadas: 'Veces que te la acabaste',
  saltos: 'Veces que saltaste',
  final: 'Y esto solo es el principio',
};

/* ============================================================
   Las tarjetas, con los datos de verdad
   ============================================================
   El endpoint responde {ok, resumen: {anio, resumen:{...}, afinidades:{...},
   canciones:[...], comportamiento:{...}, actividad:[...], evolucion:[...]}}
   — todo dentro de «resumen», un nivel más adentro de lo que parece.
   ============================================================ */
function tarjetasDe(datos) {
  const env = (datos && datos.resumen) || {};
  const r = env.resumen || {};
  const afin = env.afinidades || {};
  const canciones = env.canciones || [];
  const comp = env.comportamiento || {};
  const evolucion = env.evolucion || [];
  const anio = env.anio || (evolucion.length ? evolucion[evolucion.length - 1].mes.slice(0, 4) : '');
  const fuera = [];

  const artistaTop = Object.keys(afin.artista || {})[0] || '';
  const generoTop = Object.keys(afin.genero || {})[0] || '';
  const decadaTop = Object.keys(afin.decada || {})[0] || '';
  const cancionTop = canciones[0] || {};
  /* el mes con más segundos, de la evolución que ya se calcula */
  const mesTop = evolucion.reduce((m, e) => (!m || e.segundos > m.segundos ? e : m), null);

  /* 1 · portada */
  fuera.push({
    escena: 1,
    html: `<p class="w-etiqueta">${T.titulo}</p>
           <h1 class="w-grande">${esc(anio)}</h1>
           <p class="w-medio">${T.empezar}</p>`,
  });

  /* 2 · minutos y canciones */
  const minutos = Math.round(r.total_minutos || 0);
  fuera.push({
    escena: 3,
    html: `<p class="w-etiqueta">${T.titulo}</p>
           <h1 class="w-num">${minutos.toLocaleString('es-ES')}</h1>
           <p class="w-medio">${T.minutos}</p>
           <p class="w-chico">${r.canciones_distintas || 0} ${T.canciones}</p>`,
  });

  /* 3 · artista top */
  if (artistaTop) {
    fuera.push({
      escena: 2,
      html: `<p class="w-etiqueta">${T.artistaTop}</p>
             <h1 class="w-grande">${esc(artistaTop)}</h1>
             ${generoTop ? `<p class="w-medio">${esc(generoTop)}</p>` : ''}`,
    });
  }

  /* 4 · canción top, con su carátula de verdad */
  if (cancionTop.titulo) {
    fuera.push({
      escena: 5,
      html: `<p class="w-etiqueta">${T.cancionTop}</p>
             ${foto(cancionTop.portada)}
             <h1 class="w-grande w-tit">${esc(cancionTop.titulo)}</h1>
             <p class="w-medio">${esc(cancionTop.artista || '')}</p>`,
    });
  }

  /* 5 · las 5 que más, en miniatura */
  if (canciones.length > 1) {
    const cinco = canciones.slice(1, 6);
    fuera.push({
      escena: 4,
      html: `<p class="w-etiqueta">${T.topCanciones}</p>
             <ol class="w-lista">${cinco.map((c, i) =>
               `<li><b>${i + 2}</b><span>${esc(c.titulo || '')}<i>${esc(c.artista || '')}</i></span></li>`
             ).join('')}</ol>`,
    });
  }

  /* 6 · tu mes */
  if (mesTop && mesTop.mes) {
    const nombre = new Date(mesTop.mes + '-01').toLocaleString('es-ES', { month: 'long' });
    fuera.push({
      escena: 7,
      html: `<p class="w-etiqueta">${T.mesTop}</p>
             <h1 class="w-grande">${esc(nombre)}</h1>
             <p class="w-medio">${Math.round((mesTop.segundos || 0) / 60).toLocaleString('es-ES')} ${T.minutos}</p>`,
    });
  }

  /* 7 · década */
  if (decadaTop) {
    fuera.push({
      escena: 6,
      html: `<p class="w-etiqueta">${T.decada}</p>
             <h1 class="w-grande">${esc(decadaTop)}</h1>
             <p class="w-medio">${esc(generoTop || '')}</p>`,
    });
  }

  /* 8 · descubrimientos */
  fuera.push({
    escena: 4,
    html: `<p class="w-etiqueta">${T.descubrimientos}</p>
           <h1 class="w-num">${r.canciones_nuevas || 0}</h1>
           <p class="w-medio">${T.nuevas}</p>`,
  });

  /* 9 · comportamiento: lo que hiciste con la música */
  if (comp.completas || comp.saltos) {
    fuera.push({
      escena: 6,
      html: `<div class="w-dos">
               <div><h1 class="w-num">${comp.completas || 0}</h1>
                    <p class="w-chico">${T.acabadas}</p></div>
               <div><h1 class="w-num">${comp.saltos || 0}</h1>
                    <p class="w-chico">${T.saltos}</p></div>
             </div>`,
    });
  }

  /* 10 · final */
  fuera.push({
    escena: 3,
    html: `<p class="w-etiqueta">${T.titulo}</p>
           <h1 class="w-grande">${T.final}</h1>
           <p class="w-medio">${T.pista}</p>`,
  });
  return fuera.length > 1 ? fuera : [{
    escena: 1,
    html: `<p class="w-etiqueta">${T.titulo}</p>
           <h1 class="w-grande">${T.sinDatos}</h1>`,
  }];
}

function foto(url) {
  if (!url) return '';
  /* crossOrigin: sin él el navegador no deja dibujarla en el canvas del
     compartir; si el servidor de la foto no lo permite, la imagen se ve
     igual (solo falla el compartir). */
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
      <button class="mini" id="wrapped-cerrar">✕</button>
    </div>`;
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
    e.stopPropagation(); compartir();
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
}

function irA(i) {
  if (i < 0) i = 0;
  if (i >= tarjetas.length) { cerrar(); return; }
  actual = i;
  pintar();
}

function abrir(datos) {
  tarjetas = tarjetasDe(datos);
  asegurar();
  actual = 0;
  cont.hidden = false;
  pintar();
}

function cerrar() {
  if (!cont) return;
  cont.hidden = true;
  if (motor && motor.listo) motor.parar();
  if (reloj) { clearTimeout(reloj); reloj = null; }
}

/* ============================================================
   Compartir: imagen de verdad, lista para Instagram o WhatsApp
   ============================================================ */
function textoPlano(t) {
  return (t ? t.html : '').replace(/<[^>]+>/g, ' ').replace(/&[a-z]+;/g, ' ')
    .replace(/\s+/g, ' ').trim();
}

async function compartir() {
  const t = tarjetas[actual];
  if (!t) return;
  const avisoLocal = (m) => { if (window.aviso) window.aviso(m); };

  try {
    /* 1 · la imagen: lienzo cuadrado-grando con los colores de la tarjeta */
    const blob = await imagenTarjeta(t);
    const fichero = new File([blob], 'soundds-ano-musical.png',
                             { type: 'image/png' });
    /* 2 · en el móvil se comparte la imagen directamente */
    if (navigator.canShare && navigator.canShare({ files: [fichero] })) {
      await navigator.share({ files: [fichero],
                              title: 'SoundDS · ' + T.titulo });
      return;
    }
    /* 3 · en el escritorio, se descarga (y se avisa) */
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'soundds-mi-ano-musical.png';
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 4000);
    avisoLocal('Imagen guardada en tu carpeta de descargas');
    return;
  } catch (e) {
    /* el usuario canceló, o el navegador no deja compartir: texto al menos */
  }

  const texto = textoPlano(t) + ' — ' + location.origin;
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
   hay, los textos en grande y la firma. 1080x1350 (post de Instagram). */
async function imagenTarjeta(t) {
  const AN = 1080, AL = 1350;
  const c = document.createElement('canvas');
  c.width = AN; c.height = AL;
  const g = c.getContext('2d');
  const p = PALOS[(t.escena - 1) % PALOS.length];

  /* fondo: dos focos de luz con los colores de la tarjeta sobre negro */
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
  foco(AN * 0.5, AL * 0.38, AN * 0.75, rgba(p.a, 'ALPHA'));
  foco(AN * 0.2, AL * 0.85, AN * 0.6, rgba(p.b, 'ALPHA'));

  /* la foto, si la tarjeta la trae y el navegador la deja dibujar */
  const img = document.querySelector('#wrapped-tarjeta img.w-foto');
  if (img && img.style.display !== 'none' && img.naturalWidth) {
    try {
      const lado = Math.round(AN * 0.62);
      const x = (AN - lado) / 2, y = Math.round(AL * 0.62);
      g.save();
      g.shadowColor = 'rgba(0,0,0,.65)';
      g.shadowBlur = 60; g.shadowOffsetY = 18;
      g.drawImage(img, x, y, lado, lado);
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
  let y = 120;
  lineas.slice(0, 1).forEach(l => { g.fillText(l.toUpperCase(), AN / 2, y); y += 54; });
  if (grande) {
    y += 60;
    g.fillStyle = '#fff';
    const tam = grande.length > 12 ? 108 : 150;
    g.font = `800 ${tam}px system-ui, sans-serif`;
    /* si no cabe, se parte en dos líneas */
    const mid = g.measureText(grande).width;
    if (mid > AN - 120) {
      const palabras = grande.split(' ');
      const mitad = Math.ceil(palabras.length / 2);
      const l1 = palabras.slice(0, mitad).join(' ');
      const l2 = palabras.slice(mitad).join(' ');
      g.fillText(l1, AN / 2, y); g.fillText(l2, AN / 2, y + tam);
    } else {
      g.fillText(grande, AN / 2, y);
    }
    y += 90;
  }
  g.fillStyle = 'rgba(255,255,255,.72)';
  g.font = '600 40px system-ui, sans-serif';
  lineas.slice(1).forEach(l => { g.fillText(l, AN / 2, y); y += 56; });

  /* la firma */
  g.fillStyle = 'rgba(255,255,255,.45)';
  g.font = '600 26px system-ui, sans-serif';
  g.fillText('SoundDS · ' + T.titulo, AN / 2, AL - 54);

  return await new Promise(res => c.toBlob(res, 'image/png'));
}

export function wrappedAbrir(datos) { abrir(datos); }
export function wrappedCerrar() { cerrar(); }
export function wrappedListo() { return !!cont && !cont.hidden; }