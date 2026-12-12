/* Sincronizar la letra con la canción SIN tener los tiempos.

 * El problema: se encuentra la letra, pero en texto suelto (sin los
 * `[mm:ss.xx]`). El karaoke entonces no puede ir marcando la línea que toca.
 * Las apps grandes lo tienen porque alguien se lo escribió a mano, línea por
 * línea.
 *
 * Lo que se hace aquí: ALINEAR el texto con el sonido, en el propio aparato y
 * en un par de segundos:
 *
 *   1. Se pasa la canción por un filtro de banda de voz (300-3400 Hz) con un
 *      OfflineAudioContext: lo que queda es, más o menos, «dónde hay alguien
 *      cantando» y dónde solo suena la música.
 *   2. De esa señal se saca la envolvente (RMS en ventanas de 40 ms) y se
 *      buscan las FRASES: los tramos donde la voz está por encima de un
 *      umbral que se calcula para esta canción (no hay dos canciones con el
 *      mismo volumen).
 *   3. Con N líneas de letra y M frases, se reparten las líneas entre las
 *      frases por ORDEN y por tamaño: una frase larga se lleva las líneas
 *      largas. Nunca se cruzan: el karaoke va siempre hacia delante.
 *
 * Todo se calcula aquí. La letra no sale de este aparato salvo para guardarla
 * ya sincronizada en el servidor de casa (así la segunda vez es instantánea).
 *
 * No es magia: si la canción no tiene cantante o el audio es puro ruido, la
 * alineación se marca como «por tiempo» (reparto proporcional) para que se
 * vea que es una estimación y no un dato medido.
 */

const AlinearLetra = (() => {

  const VENTANA = 0.040;          // 40 ms por ventana de la envolvente
  const MIN_FRASE = 0.28;         // una frase dura al menos esto
  const MAX_SILENCIO = 0.90;      // silencio mayor que esto corta la frase

  /* ---------- 1. la envolvente de la voz ---------- */

  /* Envolvente (0..1) de una señal ya filtrada, en ventanas de VENTANA. */
  function envolvente(canal, sampleRate) {
    const salto = Math.max(1, Math.round(VENTANA * sampleRate));
    const n = canal.length;
    const tramos = Math.floor(n / salto);
    const env = new Float32Array(tramos);
    for (let i = 0; i < tramos; i++) {
      let suma = 0;
      const desde = i * salto;
      for (let k = 0; k < salto; k++) {
        const v = canal[desde + k];
        suma += v * v;
      }
      env[i] = Math.sqrt(suma / salto);
    }
    return env;
  }

  /* Pasa el audio por un filtro de banda de voz y devuelve su envolvente.
     Si no hay OfflineAudioContext, se usa la señal tal cual (peor, pero
     sirve: las frases siguen viéndose por dónde sube el sonido). */
  async function envolventeDeAudio(arrayBuffer, sampleRate) {
    const AC = window.OfflineAudioContext || window.webkitOfflineAudioContext;
    if (AC) {
      try {
        const ctx = new AC(1, 1, sampleRate);
        const buf = await ctx.decodeAudioData(arrayBuffer.slice(0));
        const fuera = new AC(1, buf.length, buf.sampleRate);
        const fuente = fuera.createBufferSource();
        fuente.buffer = buf;
        // Dos filtros en serie: dejan solo la banda de la voz. Quitar el
        // bombo y los platillos es lo que hace que las frases se lean bien.
        const alto = fuera.createBiquadFilter();
        alto.type = 'highpass';
        alto.frequency.value = 280;
        alto.Q.value = 0.7;
        const bajo = fuera.createBiquadFilter();
        bajo.type = 'lowpass';
        bajo.frequency.value = 3400;
        bajo.Q.value = 0.7;
        fuente.connect(alto);
        alto.connect(bajo);
        bajo.connect(fuera.destination);
        fuente.start();
        const pintado = await fuera.startRendering();
        return envolvente(pintado.getChannelData(0), pintado.sampleRate);
      } catch (e) {
        // sin audio decodificable: se sigue con lo que haya
      }
    }
    return null;
  }

  /* ---------- 2. las frases ---------- */

  function frasesDeEnvolvente(env, sampleRate) {
    if (!env || !env.length) return [];
    // normalizar: el 95 percentil manda, así un pico suelto no descoloca
    const ordenado = Float32Array.from(env).sort();
    const pico = ordenado[Math.floor(ordenado.length * 0.95)] || 0;
    if (pico <= 0) return [];
    const norm = new Float32Array(env.length);
    for (let i = 0; i < env.length; i++) norm[i] = env[i] / pico;

    // umbral: por encima de la media, pero sin pasarse (las voces suaves
    // se quedan fuera si se pone muy alto)
    let media = 0;
    for (let i = 0; i < norm.length; i++) media += norm[i];
    media /= norm.length;
    const umbral = Math.max(0.18, Math.min(0.5, media + 0.12));

    // suavizado: ventana de 150 ms para que un chasquido no corte la frase
    const suave = new Float32Array(norm.length);
    const ancho = Math.max(1, Math.round(0.150 / VENTANA));
    for (let i = 0; i < norm.length; i++) {
      let s = 0, c = 0;
      for (let k = -ancho; k <= ancho; k++) {
        const j = i + k;
        if (j < 0 || j >= norm.length) continue;
        s += norm[j];
        c++;
      }
      suave[i] = s / c;
    }

    const frases = [];
    let desde = -1;
    for (let i = 0; i <= suave.length; i++) {
      const dentro = i < suave.length && suave[i] > umbral;
      if (dentro && desde < 0) desde = i;
      if (!dentro && desde >= 0) {
        const t0 = desde * VENTANA, t1 = i * VENTANA;
        // se-juntan frases separadas por un silencio corto: son la misma
        if (frases.length && t0 - frases[frases.length - 1].fin < MAX_SILENCIO) {
          frases[frases.length - 1].fin = t1;
        } else {
          frases.push({ ini: t0, fin: t1 });
        }
        desde = -1;
      }
    }
    return frases.filter(f => f.fin - f.ini >= MIN_FRASE);
  }

  /* ---------- 3. repartir las líneas entre las frases ---------- */

  /* Cada línea tiene un «peso» (lo que ocupa cantarla). Se usa el número de
     caracteres: es la medida más estable que hay sin conocer la canción. */
  function pesoLinea(texto) {
    const t = (texto || '').trim();
    if (!t) return 0;
    return Math.max(3, t.replace(/[^\w]/g, '').length);
  }

  /* Reparto MONÓTONO: las líneas van en orden y las frases también. Si hay
     más frases que líneas, se usan las que tocan; si hay menos, cada frase se
     lleva varias líneas seguidas, siempre hacia delante. */
  function repartir(lineas, frases, duracion) {
    const out = [];
    if (!lineas.length) return out;
    if (!frases.length) return repartoPorTiempo(lineas, duracion);
    // frases que se salen de la canción (por el decodificado) se recortan
    const limpias = frases.filter(f => f.ini < duracion - 0.05);
    if (!limpias.length) return repartoPorTiempo(lineas, duracion);
    limpias[limpias.length - 1].fin = Math.min(limpias[limpias.length - 1].fin,
                                              duracion);

    // peso total de las frases y de las líneas
    const pesoFrases = limpias.map(f => f.fin - f.ini);
    const pesoLineas = lineas.map(l => pesoLinea(l.texto));
    const totalF = pesoFrases.reduce((a, b) => a + b, 0);
    const totalL = pesoLineas.reduce((a, b) => a + b, 0);
    if (totalF <= 0 || totalL <= 0) return repartoPorTiempo(lineas, duracion);

    // se asigna cada línea a la frase cuya «posición relativa» le corresponde
    let idxFrase = 0, acumuladoLinea = 0, acumuladoFrase = pesoFrases[0];
    for (let i = 0; i < lineas.length; i++) {
      const posLinea = (acumuladoLinea + pesoLineas[i] / 2) / totalL;
      acumuladoLinea += pesoLineas[i];
      // avanza de frase mientras la línea caiga más allá de esta
      while (idxFrase < limpias.length - 1
             && posLinea > (acumuladoFrase / totalF)) {
        idxFrase++;
        acumuladoFrase += pesoFrases[idxFrase];
      }
      const f = limpias[idxFrase];
      // punto de dentro de la frase, proporcional a lo que ocupa la línea
      const dentro = Math.min(1, Math.max(0, pesoLineas[i] / totalL * totalF
                                          / Math.max(0.001, f.fin - f.ini)));
      const t = f.ini + dentro * 0.35 * (f.fin - f.ini);
      out.push({ t: Math.max(0, t), texto: lineas[i].texto });
    }
    return out;
  }

  /* Sin frases detectadas: reparto proporcional. Se marca como estimado. */
  function repartoPorTiempo(lineas, duracion) {
    if (!duracion || duracion <= 0) return [];
    const pesos = lineas.map(l => pesoLinea(l.texto));
    const total = pesos.reduce((a, b) => a + b, 0) || 1;
    let acumulado = 0;
    return lineas.map((l, i) => {
      const t = duracion * (acumulado / total);
      acumulado += pesos[i];
      return { t, texto: l.texto };
    });
  }

  /* ---------- 4. de las líneas al texto LRC ---------- */

  function aLRC(marcas) {
    /* En orden cronológico: el formato LRC se lee así, y un karaoke con las
       líneas desordenadas se ve roto aunque los tiempos estén bien. */
    const limpias = marcas.filter(m => m.texto && m.texto.trim())
      .slice()
      .sort((a, b) => a.t - b.t);
    return limpias
      .map(m => {
        const t = Math.max(0, m.t);
        const min = Math.floor(t / 60);
        const seg = t - min * 60;
        return '[' + String(min).padStart(2, '0') + ':'
          + seg.toFixed(2).padStart(5, '0') + '] ' + m.texto.trim();
      }).join('\n');
  }

  /* Separa la letra en líneas cantables: sin corchetes, sin líneas vacías y
     partiendo las que son demasiado largas (una línea de 200 caracteres no se
     lee cantando). */
  function lineasCantables(texto) {
    const fuera = [];
    for (const bruta of (texto || '').split(/\r?\n/)) {
      const l = bruta.replace(/\[\d{1,2}:\d{2}([.:]\d{1,3})?\]/g, '')
        .replace(/^\s*\d+\s*[.)-]\s*/, '')      // «1. » de las listas
        .trim();
      if (!l) continue;
      // una línea muy larga se parte por los signos de puntuación
      if (l.length > 90) {
        const trozos = l.split(/(?<=[,;:.!?])\s+/).filter(Boolean);
        for (const trozo of trozos) {
          if (trozo.trim()) fuera.push({ texto: trozo.trim() });
        }
      } else {
        fuera.push({ texto: l });
      }
    }
    return fuera;
  }

  /* ---------- la fachada ---------- */

  /* Alinea y devuelve {lrc, lineas, metodo}.
     `arrayBuffer` es el audio de la canción; si no se puede decodificar, se
     reparte por tiempo y se marca. */
  async function alinear(texto, arrayBuffer, sampleRate, duracion) {
    const lineas = lineasCantables(texto);
    if (!lineas.length) return null;
    let marcas = null, metodo = 'voz';
    const env = await envolventeDeAudio(arrayBuffer, sampleRate || 44100);
    if (env) {
      const frases = frasesDeEnvolvente(env, 44100);
      if (frases.length >= 2) {
        marcas = repartir(lineas, frases, duracion || frases[frases.length - 1].fin);
      }
    }
    if (!marcas) {
      metodo = 'tiempo';
      marcas = repartoPorTiempo(lineas, duracion);
    }
    if (!marcas.length) return null;
    return { lrc: aLRC(marcas), lineas: marcas, metodo: metodo };
  }

  return { alinear, lineasCantables, frasesDeEnvolvente, envolvente,
           repartir, repartoPorTiempo, pesoLinea, aLRC, VENTANA };
})();

/* Disponible como global en el navegador (lo usa js/app.js) y como módulo
   CommonJS en Node (lo usan las pruebas). Un solo fichero para los dos. */
if (typeof window !== 'undefined') window.AlinearLetra = AlinearLetra;
if (typeof module !== 'undefined' && module.exports) {
  module.exports = { AlinearLetra };
}