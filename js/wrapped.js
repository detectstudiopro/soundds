/* ============================================================
   SoundDS — «TU AÑO MUSICAL» (estilo Wrapped)
   ============================================================
   La memoria musical de la casa, contada como una historia: pantalla completa,
   una tarjeta cada vez, fondo con luz de verdad (motor WebGL en
   js/wrapped-gl.js) y avance con un toque, como las historias de siempre.

   Nada de líneas ni formas planas: cada tarjeta tiene SU escena
   (nébula, vinilo, iridiscencia) y sus colores.

   Sin tocar el servidor: los datos salen de /api/musica/resumen-anual, que ya
   existe. Si el navegador no da WebGL, se ve igual con un fondo degradado.
   ============================================================ */

import { WrappedGL } from './wrapped-gl.js?v=__VERSION__';

const PALOS = [
  { escena: 1, a: [0.36, 0.16, 0.60], b: [1.00, 0.20, 0.55] },  /* nébula violeta */
  { escena: 2, a: [0.16, 0.20, 0.42], b: [0.35, 0.72, 1.00] },  /* vinilo azul */
  { escena: 3, a: [0.85, 0.28, 0.24], b: [1.00, 0.78, 0.30] },  /* iridiscencia fuego */
  { escena: 1, a: [0.12, 0.42, 0.40], b: [0.20, 0.95, 0.72] },  /* nébala agua */
  { escena: 2, a: [0.40, 0.14, 0.50], b: [0.98, 0.36, 0.78] },  /* vinilo magenta */
  { escena: 3, a: [0.16, 0.24, 0.52], b: [0.55, 0.42, 1.00] },  /* iridiscencia añil */
  { escena: 1, a: [0.46, 0.14, 0.22], b: [1.00, 0.44, 0.24] },  /* nébala brasa */
];

let cont = null;         /* el contenedor del visor */
let lona = null;
let motor = null;
let tarjetas = [];       /* [{html, escena, colores}] */
let actual = 0;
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
  genero: 'Tu género',
  descubrimientos: 'Descubriste',
  nuevas: 'canciones que no conocías',
  completas: 'Veces que te la acabaste',
  hora: 'Tu hora de escuchar',
  saltos: 'Veces que saltaste',
  repeticiones: 'Repeticiones',
  final: 'Y esto solo es el principio',
};

/* ---------- construir las tarjetas con los datos de verdad ---------- */
function tarjetasDe(datos) {
  const r = (datos && datos.resumen) || {};
  const afin = (datos && datos.afinidades) || {};
  const canciones = (datos && datos.canciones) || [];
  const comp = (datos && datos.comportamiento) || {};
  const fuera = [];

  const artistaTop = Object.keys(afin.artista || {})[0] || '';
  const decadaTop = Object.keys(afin.decada || {})[0] || '';
  const generoTop = Object.keys(afin.genero || {})[0] || '';
  const cancionTop = canciones[0] || {};

  /* 1 · portada */
  fuera.push({
    escena: 1,
    html: `<p class="w-etiqueta">${T.titulo}</p>
           <h1 class="w-grande">${(datos && datos.anio) || ''}</h1>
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
             <h1 class="w-grande">${esc(artistaTop)}</h1>`,
    });
  }

  /* 4 · canción top */
  if (cancionTop.titulo) {
    fuera.push({
      escena: 5,
      html: `<p class="w-etiqueta">${T.cancionTop}</p>
             <h1 class="w-grande">${esc(cancionTop.titulo)}</h1>
             <p class="w-medio">${esc(cancionTop.artista || '')}</p>`,
    });
  }

  /* 5 · las 5 primeras */
  if (canciones.length > 1) {
    const cinco = canciones.slice(1, 6);
    fuera.push({
      escena: 4,
      html: `<p class="w-etiqueta">${T.topCanciones}</p>
             <ol class="w-lista">${cinco.map(c =>
               `<li><b>${esc(c.titulo || '')}</b><span>${esc(c.artista || '')}</span></li>`
             ).join('')}</ol>`,
    });
  }

  /* 6 · década y género */
  if (decadaTop || generoTop) {
    fuera.push({
      escena: 6,
      html: `<p class="w-etiqueta">${T.decada}</p>
             <h1 class="w-grande">${esc(decadaTop || '—')}</h1>
             <p class="w-medio">${esc(generoTop || '')}</p>`,
    });
  }

  /* 7 · descubrimientos */
  fuera.push({
    escena: 7,
    html: `<p class="w-etiqueta">${T.descubrimientos}</p>
           <h1 class="w-num">${r.canciones_nuevas || 0}</h1>
           <p class="w-medio">${T.nuevas}</p>`,
  });

  /* 8 · tu hora */
  const horas = (comp.horas || comp.por_hora || {});
  if (horas && Object.keys(horas).length) {
    const mejor = Object.entries(horas).sort((a, b) => b[1] - a[1])[0] || [];
    fuera.push({
      escena: 2,
      html: `<p class="w-etiqueta">${T.hora}</p>
             <h1 class="w-grande">${String(mejor[0] || '').padStart(2, '0')}:00</h1>`,
    });
  }

  /* 9 · final */
  fuera.push({
    escena: 3,
    html: `<p class="w-etiqueta">${T.titulo}</p>
           <h1 class="w-grande">${T.final}</h1>`,
  });
  return fuera;
}

function esc(s) {
  return String(s == null ? '' : s)
    .replace(/&/g, '&').replace(/</g, '<').replace(/>/g, '>')
    .replace(/"/g, '"');
}

/* ---------- el visor ---------- */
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
  document.querySelector('#wrapped-compartir').onclick = async (e) => {
    e.stopPropagation(); compartir();
  };
  return true;
}

function pintar() {
  const t = tarjetas[actual];
  if (!t) return;
  document.querySelector('#wrapped-tarjeta').innerHTML = t.html;
  if (motor && motor.listo) {
    const p = PALOS[(t.escena - 1) % PALOS.length];
    motor.ponerEscena(p.escena);
    motor.colores(p.a, p.b);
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

/* Compartir: el navegador comparte lo que puede (texto o imagen si se puede). */
async function compartir() {
  const t = tarjetas[actual];
  const texto = t ? t.html.replace(/<[^>]+>/g, ' ').replace(/\\s+/g, ' ').trim()
                  : T.titulo;
  const titulo = 'SoundDS · ' + T.titulo;
  try {
    if (navigator.share) {
      await navigator.share({ title: titulo, text: texto,
                              url: location.origin });
      return;
    }
  } catch (e) { /* el usuario canceló: no pasa nada */ }
  try {
    await navigator.clipboard.writeText(texto + ' — ' + location.origin);
    aviso('Copiado para pegarlo donde quieras');
  } catch (e) {
    aviso('No se ha podido copiar');
  }
}

export function wrappedAbrir(datos) { abrir(datos); }
export function wrappedCerrar() { cerrar(); }
export function wrappedListo() { return !!cont && !cont.hidden; }