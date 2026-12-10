/* ============================================================
   SoundDS — NIEVE del tema navideño
   ============================================================
   Unos copos que caen despacio, en un lienzo fijo detrás de todo. No es
   adorno a lo loco:

   · solo cae con el tema «nadal» puesto: con los demás temas, el lienzo se
     apaga y no gasta nada;
   · respeta «reducir movimiento» del sistema: si lo pides, no hay nieve;
   · son pocos copos y a 20 fotogramas por segundo: en un móvil viejo se nota
     menos que una web cualquiera.

   Se carga siempre (es un fichero pequeño) y ella sola decide si trabaja.
   ============================================================ */

let lonaNieve = null;
let pincelNieve = null;
const COPOS = [];
const MAX_COPOS = 46;
let relojNieve = null;
let midiendoNieve = false;

function nieveQuiere() {
  return document.documentElement.dataset.tema === 'nadal';
}

function nieveCrear() {
  if (lonaNieve) return lonaNieve;
  const lona = document.createElement('canvas');
  lona.id = 'nieve-lona';
  lona.setAttribute('aria-hidden', 'true');
  document.body.appendChild(lona);
  lonaNieve = lona;
  pincelNieve = lona.getContext('2d');
  return lona;
}

function nieveMedir() {
  if (!lonaNieve) return;
  const ancho = window.innerWidth;
  const alto = window.innerHeight;
  /* El lienzo tiene que tener SUS píxeles: si se deja el tamaño por defecto
     (300×150) y el CSS lo estira, cada copo sale como una gota alargada en
     vez de un círculo (Albert, 10/12/2026: «son cosas alargadas que no se
     parecen a nieve»). Se usa la densidad de la pantalla para que el borde
     del copo no se vea dentado. */
  const dpi = Math.min(2, window.devicePixelRatio || 1);
  lonaNieve.width = Math.floor(ancho * dpi);
  lonaNieve.height = Math.floor(alto * dpi);
  pincelNieve.setTransform(dpi, 0, 0, dpi, 0, 0);
  /* En pantallas pequeñas, menos copos: se notan igual y cuestan menos. */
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

function nieveCuadro() {
  if (!nieveQuiere()) { nieveParar(); return; }
  nieveMedir();
  const ancho = window.innerWidth;
  const alto = window.innerHeight;
  pincelNieve.clearRect(0, 0, ancho, alto);
  pincelNieve.fillStyle = '#ffffff';
  for (const c of COPOS) {
    c.y += c.v;
    c.x += c.va + Math.sin(c.y / 46) * 0.32;
    if (c.y - c.r > alto) { c.y = -c.r; c.x = Math.random() * ancho; }
    if (c.x < -c.r) c.x = ancho + c.r;
    if (c.x > ancho + c.r) c.x = -c.r;
    pincelNieve.globalAlpha = c.op;
    pincelNieve.beginPath();
    pincelNieve.arc(c.x, c.y, c.r, 0, Math.PI * 2);
    pincelNieve.fill();
  }
  pincelNieve.globalAlpha = 1;
}

export function nieveArrancar() {
  if (!nieveQuiere()) { nieveParar(); return; }
  /* Quien pide menos movimiento en el sistema, no quiere nieve tampoco. */
  if (window.matchMedia
      && window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    return;
  }
  if (relojNieve) return;
  nieveCrear();
  nieveMedir();
  /* 20 fotogramas por segundo: la mitad de lo normal basta para la nieve y
     gasta la mitad de batería. */
  relojNieve = setInterval(nieveCuadro, 50);
}

export function nieveParar() {
  if (relojNieve) { clearInterval(relojNieve); relojNieve = null; }
  if (lonaNieve) {
    try { pincelNieve.clearRect(0, 0, window.innerWidth, window.innerHeight); }
    catch (e) {}
  }
}

/* Se mira el tema cuando cambia, no a cada rato. */
export function nieveAlCambiarTema() {
  if (nieveQuiere()) nieveArrancar();
  else nieveParar();
}

/* Al girar el móvil, la nieve vuelve a medirse: el lienzo se rellena solo. */
if (typeof window !== 'undefined' && !midiendoNieve) {
  midiendoNieve = true;
  window.addEventListener('resize', () => { if (nieveQuiere()) nieveMedir(); });
}