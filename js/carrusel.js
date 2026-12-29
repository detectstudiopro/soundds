/* Carrusel de canciones tipo coverflow de vidrio (Albert, 29/12/2026).
 *
 * Lógica PURA, separada de app.js para probarla con node sin navegador,
 * igual que cola.js. Aquí no se toca el reproductor, ni la búsqueda, ni
 * MediaSession: solo se decide qué tarjetas se ven, dónde va cada una y
 * qué significa un toque o un deslizamiento. app.js pinta el resultado y,
 * si hay que cambiar de canción, usa el `mover()` de siempre.
 *
 * Reglas:
 *  · la tarjeta central es la canción que suena (offset 0), grande y recta;
 *  · las vecinas van a los lados, giradas en 3D (rotateY) y más pequeñas;
 *  · la ventana da la vuelta a la cola (la anterior de la primera es la
 *    última), como hacen «siguiente» y «anterior»;
 *  · tocar la central es reproducir/pausar; tocar una lateral va a ella;
 *  · deslizar a la izquierda avanza, a la derecha retrocede; un
 *    deslizamiento corto no hace nada (es un toque, no un gesto).
 */

/** Desplazamiento con vuelta: de `centro`, `paso` posiciones en una cola
 *  de `total`. Devuelve -1 si no hay cola o el centro no vale. */
export function indiceConVuelta(total, centro, paso) {
  if (!Number.isInteger(total) || total <= 0) return -1;
  if (!Number.isInteger(centro) || centro < 0 || centro >= total) return -1;
  if (!Number.isInteger(paso)) return -1;
  return ((centro + paso) % total + total) % total;
}

/** Las tarjetas visibles: [{indice, offset}] de -radio a +radio, sin
 *  repetir índices cuando la cola es más corta que la ventana. */
export function ventanaCarrusel(total, centro, radio) {
  const r = Number.isInteger(radio) && radio > 0 ? radio : 2;
  const vistas = [];
  const puestos = new Set();
  for (let offset = -r; offset <= r; offset++) {
    const indice = indiceConVuelta(total, centro, offset);
    if (indice < 0 || puestos.has(indice)) continue;
    puestos.add(indice);
    vistas.push({ indice: indice, offset: offset });
  }
  return vistas;
}

/** Dónde va una tarjeta según su offset: desplazamiento, giro 3D, escala,
 *  capa y opacidad. La central (0) va recta y delante de todas. */
export function transformacionCarrusel(offset) {
  const o = Number.isFinite(offset) ? offset : 0;
  const a = Math.abs(o);
  return {
    x: o * 148,
    giroY: -o * 38,
    escala: Math.max(0.6, 1 - a * 0.13),
    z: 90 - a * 55,
    capa: 10 - a,
    opacidad: a > 2 ? 0 : 1 - a * 0.18,
  };
}

/** Qué hace un toque en una tarjeta: la central reproduce/pausa, una
 *  lateral lleva a esa canción. */
export function accionToqueCarrusel(offset) {
  return offset === 0 ? 'playpause' : 'ir';
}

/** Qué hace un deslizamiento horizontal de `dx` píxeles: -1, 0 o +1
 *  posiciones. Por debajo del umbral no es un gesto, es un toque. */
export function pasoSwipeCarrusel(dx, umbral) {
  const u = Number.isFinite(umbral) && umbral > 0 ? umbral : 35;
  if (!Number.isFinite(dx) || Math.abs(dx) < u) return 0;
  return dx < 0 ? 1 : -1;
}
