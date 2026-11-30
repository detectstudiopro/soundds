/* La cola de reproducción, en puro: mover y quitar sin tocar el sonido.

 * Está separado de app.js para poder probarlo con node, sin navegador ni
 * servidor. app.js solo lo usa y pinta el resultado.
 *
 * Reglas que se comprueban aquí:
 *  · mover una canción no cambia qué canción está SONANDO (su índice se
 *    arrastra con ella);
 *  · mover una canción de detrás de la que suena hacia delante hace que la
 *    que suena gane una posición, y al revés la pierde;
 *  · mover una canción a su propio sitio no cambia nada;
 *  · los movimientos fuera de rango se ignoran.
 */

/** Mueve `de` a `a` dentro de `cola` y devuelve {cola, indice} nuevo. */
export function moverIndice(cola, de, a, indice) {
  if (!Array.isArray(cola) || cola.length === 0) {
    return { cola: cola, indice: indice };
  }
  const n = cola.length;
  if (!Number.isInteger(de) || !Number.isInteger(a) ||
      de < 0 || a < 0 || de >= n || a >= n || de === a) {
    return { cola: cola.slice(), indice: indice };
  }
  const nueva = cola.slice();
  const [cancion] = nueva.splice(de, 1);
  nueva.splice(a, 0, cancion);
  let nuevoIndice = indice;
  if (indice === de) {
    nuevoIndice = a;                    // la que suena se ha movido con ella
  } else if (de < indice && a >= indice) {
    nuevoIndice -= 1;                   // ha pasado por delante
  } else if (de > indice && a <= indice) {
    nuevoIndice += 1;                   // se ha quedado por detrás
  }
  return { cola: nueva, indice: nuevoIndice };
}

/** Quita una canción de la cola y devuelve {cola, indice} nuevo.
 *
 *  `indice` es la posición que se quita; `sonando` es la que está sonando
 *  (para que no se pierda cuál es). Si se pasan iguales, se asume que se
 *  quita la que está sonando. */
export function quitarIndice(cola, indice, sonando) {
  if (!Array.isArray(cola) || cola.length === 0 ||
      !Number.isInteger(indice) || indice < 0 || indice >= cola.length) {
    return { cola: cola ? cola.slice() : [], indice: sonando !== undefined ? sonando : indice };
  }
  const nueva = cola.slice();
  nueva.splice(indice, 1);
  const donde = sonando === undefined ? indice : sonando;
  let nuevoIndice = donde;
  if (donde === indice) {
    // se ha quitado la que SONABA: suena la que ocupaba su sitio
    nuevoIndice = Math.min(donde, Math.max(0, nueva.length - 1));
  } else if (donde > indice) {
    nuevoIndice = donde - 1;            // se ha quitado una de delante
  }
  return { cola: nueva, indice: nuevoIndice };
}

/** El paso de muestras: de una lista, la siguiente que toca oír. */
export function siguienteMuestra(indice, total) {
  if (!Number.isInteger(indice) || !Number.isInteger(total) || total <= 0) {
    return -1;
  }
  const sig = indice + 1;
  return sig >= total ? -1 : sig;
}