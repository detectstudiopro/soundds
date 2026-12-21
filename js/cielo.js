/* ============================================================
   SoundDS — EL CIELO (estrellas, luna y nieve)
   ============================================================
   Un solo lienzo, tres cosas, según el tema que lleves puesto:

     · NOCHE (el de siempre) → un campo de estrellas que brillan y se apagan,
       como visto desde un telescopio, con la luna muy suave al fondo
       (Albert, 10/12/2026: «lo veo más como una constelación, con estrellas
       que brillan y se apagan, como visto desde un telescopio, la luna de
       forma sutil al fondo»);
     · NADAL → copos de nieve que caen por delante de todo;
     · cualquier otro tema → nada: el lienzo se apaga y no gasta batería.

   Todo junto en un fichero porque comparten el lienzo, el reloj y el respeto
   por «reducir movimiento» del sistema.
   ============================================================ */

let lonaCielo = null;
let pincelCielo = null;
let relojCielo = null;
const COPOS = [];
const ESTRELLAS = [];
const MAX_COPOS = 46;
const N_ESTRELLAS = 130;
let modoCielo = '';          // 'nieve' | 'estrellas' | ''

function cieloQuiere() {
  const tema = document.documentElement.dataset.tema;
  if (tema === 'nadal') return 'nieve';
  /* «Original» también va SIN tema (delete dataset.tema): es el aspecto de
     siempre y el cielo no lo llevaba. Para distinguirlo de «noche» (que sí
     quiere estrellas) se marca con un atributo propio al aplicarlo. */
  if (tema === 'noche') return 'estrellas';
  if (document.documentElement.dataset.cielo === 'no') return '';
  return '';
}

function cieloLona() {
  if (lonaCielo) return lonaCielo;
  const lona = document.createElement('canvas');
  lona.id = 'cielo-lona';
  lona.setAttribute('aria-hidden', 'true');
  document.body.appendChild(lona);
  lonaCielo = lona;
  pincelCielo = lona.getContext('2d');
  return lona;
}

function cieloMedir() {
  if (!lonaCielo) return;
  const ancho = window.innerWidth;
  const alto = window.innerHeight;
  /* El lienzo tiene que tener SUS píxeles: con el tamaño por defecto y el CSS
     estirándolo, cada copo salía como una gota alargada (09/12/2026). */
  const dpi = Math.min(2, window.devicePixelRatio || 1);
  lonaCielo.width = Math.max(1, Math.floor(ancho * dpi));
  lonaCielo.height = Math.max(1, Math.floor(alto * dpi));
  pincelCielo.setTransform(dpi, 0, 0, dpi, 0, 0);

  if (lonaCielo.dataset.ancho === String(ancho)
      && lonaCielo.dataset.alto === String(alto)) {
    return;                         // ya medido: no se rehacen las estrellas
  }
  lonaCielo.dataset.ancho = String(ancho);
  lonaCielo.dataset.alto = String(alto);

  /* ---- las estrellas: repartidas, con su brillo y su fase ---- */
  ESTRELLAS.length = 0;
  for (let i = 0; i < N_ESTRELLAS; i++) {
    ESTRELLAS.push({
      x: Math.random() * ancho,
      y: Math.random() * alto,
      r: 0.5 + Math.random() * 1.5,
      // no todas brillan a la vez: cada una con su compás
      fase: Math.random() * Math.PI * 2,
      vel: 0.6 + Math.random() * 1.8,
      grande: Math.random() < 0.08,      // unas pocas con destello
    });
  }

  /* ---- los copos: en pantallas pequeñas, menos ---- */
  const quiero = ancho < 520 ? Math.floor(MAX_COPOS / 2) : MAX_COPOS;
  while (COPOS.length > quiero) COPOS.pop();
  while (COPOS.length < quiero) {
    COPOS.push({
      x: Math.random() * ancho,
      y: Math.random() * alto,
      r: 1 + Math.random() * 2.6,
      v: 0.25 + Math.random() * 0.7,
      va: (Math.random() - 0.5) * 0.35,
      op: 0.45 + Math.random() * 0.5,
    });
  }
}

/* La luna, como la luna de verdad.
   Lo que la hace reconocible NO son los cráteres: son las MANCHAS grandes
   (los maria), suaves y conectadas, que ocupan media cara visible. Los
   cráteres son diminutos y apenas se notan. La primera versión tenía los
   cráteres demasiado grandes y oscuros y Albert dijo que parecía «varicela o
   verrugas» (10/12/2026). */
function cieloLuna(ancho, alto) {
  const cx = ancho - Math.min(110, ancho * 0.2);
  const cy = Math.min(110, alto * 0.2);
  const r = Math.max(30, Math.min(46, Math.min(ancho, alto) * 0.075));

  /* halo suave */
  const halo = pincelCielo.createRadialGradient(cx, cy, r * 0.6, cx, cy, r * 5);
  halo.addColorStop(0, 'rgba(214, 226, 255, 0.20)');
  halo.addColorStop(0.45, 'rgba(214, 226, 255, 0.07)');
  halo.addColorStop(1, 'rgba(214, 226, 255, 0)');
  pincelCielo.fillStyle = halo;
  pincelCielo.beginPath();
  pincelCielo.arc(cx, cy, r * 5, 0, Math.PI * 2);
  pincelCielo.fill();

  /* el disco: luz que viene de arriba a la izquierda */
  const disco = pincelCielo.createRadialGradient(
    cx - r * 0.35, cy - r * 0.4, r * 0.15, cx, cy, r * 1.05);
  disco.addColorStop(0, 'rgba(248, 250, 255, 0.95)');
  disco.addColorStop(0.55, 'rgba(226, 233, 248, 0.82)');
  disco.addColorStop(1, 'rgba(150, 163, 196, 0.55)');
  pincelCielo.fillStyle = disco;
  pincelCielo.beginPath();
  pincelCielo.arc(cx, cy, r, 0, Math.PI * 2);
  pincelCielo.fill();

  /* todo lo que sigue va DENTRO del disco */
  pincelCielo.save();
  pincelCielo.beginPath();
  pincelCielo.arc(cx, cy, r * 0.99, 0, Math.PI * 2);
  pincelCielo.clip();

  /* ---- los MARIA: las manchas grandes y suaves ---- */
  /* Cuatro masas que se tocan, como la cara visible de la luna: la más
     grande a la izquierda (Oceanus Procellarum), dos arriba (Imbrium y
     Serenitatis) y una a la derecha (Tranquillitatis). Se pintan con muy
     poca opacidad y encima unas de otras: de ahí sale la profundidad. */
  const maria = [
    [cx - r * 0.34, cy + r * 0.06, r * 0.62, 0.18],
    [cx - r * 0.10, cy - r * 0.36, r * 0.46, 0.30],
    [cx + r * 0.34, cy - r * 0.06, r * 0.44, 0.10],
    [cx + r * 0.06, cy + r * 0.42, r * 0.36, 0.16],
    [cx + r * 0.50, cy + r * 0.40, r * 0.24, 0.12],
  ];
  for (const [mx, my, mr, alpha] of maria) {
    const g = pincelCielo.createRadialGradient(mx, my, 0, mx, my, mr);
    g.addColorStop(0, 'rgba(84, 96, 130, ' + alpha + ')');
    g.addColorStop(0.7, 'rgba(84, 96, 130, ' + (alpha * 0.55) + ')');
    g.addColorStop(1, 'rgba(84, 96, 130, 0)');
    pincelCielo.fillStyle = g;
    pincelCielo.beginPath();
    pincelCielo.arc(mx, my, mr, 0, Math.PI * 2);
    pincelCielo.fill();
  }

  /* ---- unos pocos cráteres, PEQUEÑOS y suaves ---- */
  /* Cada uno es un aro de luz casi invisible con una sombra mínima dentro: ni
     manchas oscuras ni puntos blancos. A esta escala, eso es exactamente lo
     que la luna tiene. */
  const crateres = [
    [cx - r * 0.58, cy - r * 0.30, 0.052],
    [cx + r * 0.12, cy - r * 0.58, 0.044],
    [cx + r * 0.55, cy + r * 0.22, 0.058],
    [cx - r * 0.24, cy + r * 0.52, 0.046],
    [cx + r * 0.40, cy - r * 0.42, 0.040],
  ];
  for (const [kx, ky, kr] of crateres) {
    /* sombra muy tenue dentro */
    pincelCielo.fillStyle = 'rgba(70, 82, 114, 0.14)';
    pincelCielo.beginPath();
    pincelCielo.arc(kx, ky, r * kr, 0, Math.PI * 2);
    pincelCielo.fill();
    /* el aro de luz, solo en el lado de arriba */
    pincelCielo.strokeStyle = 'rgba(255, 255, 255, 0.22)';
    pincelCielo.lineWidth = Math.max(0.6, r * 0.018);
    pincelCielo.beginPath();
    pincelCielo.arc(kx, ky, r * kr, Math.PI * 1.05, Math.PI * 1.95);
    pincelCielo.stroke();
  }
  pincelCielo.restore();

  /* el borde del disco, para que no se vea plano contra el cielo */
  pincelCielo.strokeStyle = 'rgba(214, 226, 255, 0.35)';
  pincelCielo.lineWidth = 1;
  pincelCielo.beginPath();
  pincelCielo.arc(cx, cy, r, 0, Math.PI * 2);
  pincelCielo.stroke();
}

function cieloCuadroEstrellas(ancho, alto, t) {
  cieloLuna(ancho, alto);
  for (const e of ESTRELLAS) {
    /* el brillo va y viene: seno con la fase de cada una */
    const b = 0.45 + 0.55 * (0.5 + 0.5 * Math.sin(t * e.vel + e.fase));
    pincelCielo.globalAlpha = b;
    pincelCielo.fillStyle = '#ffffff';
    pincelCielo.beginPath();
    pincelCielo.arc(e.x, e.y, e.r, 0, Math.PI * 2);
    pincelCielo.fill();
    /* las grandes, con un destello en cruz */
    if (e.grande && b > 0.75) {
      pincelCielo.globalAlpha = (b - 0.75) * 1.6;
      pincelCielo.strokeStyle = '#ffffff';
      pincelCielo.lineWidth = 0.7;
      pincelCielo.beginPath();
      pincelCielo.moveTo(e.x - e.r * 4, e.y);
      pincelCielo.lineTo(e.x + e.r * 4, e.y);
      pincelCielo.moveTo(e.x, e.y - e.r * 4);
      pincelCielo.lineTo(e.x, e.y + e.r * 4);
      pincelCielo.stroke();
    }
  }
  pincelCielo.globalAlpha = 1;
}

function cieloCuadroNieve(ancho, alto) {
  for (const c of COPOS) {
    c.y += c.v;
    c.x += c.va + Math.sin(c.y / 46) * 0.32;
    if (c.y - c.r > alto) { c.y = -c.r; c.x = Math.random() * ancho; }
    if (c.x < -c.r) c.x = ancho + c.r;
    if (c.x > ancho + c.r) c.x = -c.r;
    pincelCielo.globalAlpha = c.op;
    pincelCielo.fillStyle = '#ffffff';
    pincelCielo.beginPath();
    pincelCielo.arc(c.x, c.y, c.r, 0, Math.PI * 2);
    pincelCielo.fill();
  }
  pincelCielo.globalAlpha = 1;
}

let tCielo = 0;
function cieloCuadro() {
  const quiero = cieloQuiere();
  if (!quiero) { cieloParar(); return; }
  cieloMedir();
  const ancho = window.innerWidth;
  const alto = window.innerHeight;
  pincelCielo.clearRect(0, 0, ancho, alto);
  tCielo += 0.05;
  if (quiero === 'estrellas') cieloCuadroEstrellas(ancho, alto, tCielo);
  else cieloCuadroNieve(ancho, alto);
}

/* La nieve cae POR DELANTE de todo; las estrellas están DETRÁS. */
function cieloCapa(modo) {
  if (!lonaCielo) return;
  if (modo === 'nieve') {
    lonaCielo.style.zIndex = '0';        /* detrás del contenido: por delante tapaba botones (21/12/2026) */
  } else {
    /* Las estrellas van en la capa 0: con -1 se quedaban detrás del fondo de
       la app y no se veían (09/12/2026). En 0 se ven por todas partes y las
       tarjetas siguen por encima de su luz. */
    lonaCielo.style.zIndex = '0';
  }
}

function menosMovimiento() {
  return !!(window.matchMedia
      && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
}

export function cieloArrancar() {
  const quiero = cieloQuiere();
  if (!quiero) { cieloParar(); return; }
  cieloLona();
  cieloMedir();
  cieloCapa(quiero);
  /* Con «reducir movimiento» el cielo se pinta UNA vez y ya: nadie que ha
     pedido menos动画 quiere estrellas parpadeando. */
  if (menosMovimiento()) {
    if (relojCielo) { clearInterval(relojCielo); relojCielo = null; }
    if (quiero === 'estrellas') {
      const ancho = window.innerWidth, alto = window.innerHeight;
      pincelCielo.clearRect(0, 0, ancho, alto);
      cieloLuna(ancho, alto);
      for (const e of ESTRELLAS) {
        pincelCielo.globalAlpha = 0.6;
        pincelCielo.fillStyle = '#ffffff';
        pincelCielo.beginPath();
        pincelCielo.arc(e.x, e.y, e.r, 0, Math.PI * 2);
        pincelCielo.fill();
      }
      pincelCielo.globalAlpha = 1;
    }
    return;
  }
  if (relojCielo) return;
  /* 20 fotogramas por segundo: la mitad de lo normal basta para el cielo y
     gasta la mitad de batería. */
  relojCielo = setInterval(cieloCuadro, 50);
}

export function cieloParar() {
  if (relojCielo) { clearInterval(relojCielo); relojCielo = null; }
  if (lonaCielo) {
    try {
      pincelCielo.clearRect(0, 0, window.innerWidth, window.innerHeight);
    } catch (e) {}
  }
}

export function cieloAlCambiarTema() {
  const quiero = cieloQuiere();
  cieloCapa(quiero || 'estrellas');
  if (quiero) cieloArrancar();
  else cieloParar();
}

/* Al girar el móvil, el cielo se vuelve a medir. */
if (typeof window !== 'undefined') {
  window.addEventListener('resize', () => {
    if (!cieloQuiere() || !lonaCielo) return;
    lonaCielo.dataset.ancho = '';      // fuerza a repartir de nuevo
    cieloMedir();
    if (menosMovimiento()) cieloArrancar();
  });
}


/* Con un modal o capa de diálogo abierto, el cielo se atenúa: la luna y los
   copos se ven a través del velo semitransparente y parecían pegotes blancos
   sobre los botones (Albert, 19/12/2026). Al cerrarse, vuelve a su sitio. */
(function () {
  function cieloRevisar() {
    if (!lonaCielo) return;
    const abierto = !!document.querySelector(
      '.capa:not([hidden]), .modal-velo:not([hidden])');
    lonaCielo.style.opacity = abierto ? '0' : '1';   /* fuera del todo */
  }
  setInterval(cieloRevisar, 500);
  document.addEventListener('visibilitychange', cieloRevisar);
})();