/* Karaoke puntuado: cantas y SoundDS te puntúa la afinación y el ritmo.

 * ¿De dónde sale la nota? De DOS análisis que se hacen aquí mismo, en el
 * navegador, sin enviar nada a ningún sitio:
 *
 *   1. TU VOZ: el micrófono pasa por un AnalyserNode y de la onda en el
 *      tiempo se saca la frecuencia fundamental por AUTOCORRELACIÓN (el
 *      mismo truco de los afinadores de guitarra).
 *   2. LA CANCIÓN: de la onda de la canción que está sonando (el mismo
 *      analizador que ya usa el ecualizador) se saca su frecuencia
 *      dominante con una especie de espectro armónico.
 *
 * Con las dos frecuencias se calcula la distancia en CENTOS (la unidad con
 * la que se mide la afinación: 100 centos = 1 semitono). Cada fotograma
 * suma puntos según lo cerca que estés. Si en un momento no se puede medir
 * (la música tapa la voz, o no cantas), ese fotograma NO puntúa: la nota
 * es una estimación honesta de lo que se ha podido medir, no un número
 * inventado.
 *
 * NADA de esto lo hacen Spotify, Apple Music ni Deezer: ellos enseñan la
 * letra y ya. Aquí la letra es la pista de baile de un juego.
 */

const KaraokePuntos = (() => {

  /* ---- afinación: de la onda a la frecuencia ---- */

  /* Frecuencia fundamental de un trozo de onda.

     Se usa la diferencia cuadrática NORMALIZADA (NSDF), que es lo que
     emplean los afinadores de verdad: por cada retardo posible se mide cuánto
     se parecen la onda y esa misma onda desplazada, y se busca el PRIMER pico
     que casi llega al mejor. Buscar «el mejor» sin más cae en la trampa de la
     octava baja (el periodo doble también se parece mucho); con «el primero
     que casi llega» ya no. Devuelve -1 si es silencio. */
  function frecuenciaDeOnda(onda, sampleRate) {
    const n = onda.length;
    if (n < 512) return -1;
    let media = 0;
    for (let i = 0; i < n; i++) media += onda[i];
    media /= n;
    const buf = new Float32Array(n);
    let energia = 0;
    for (let i = 0; i < n; i++) {
      const v = onda[i] - media;
      buf[i] = v;
      energia += v * v;
    }
    if (Math.sqrt(energia / n) < 0.008) return -1;        // silencio

    // rango de voz humana: 60-1400 Hz
    const minLag = Math.max(2, Math.floor(sampleRate / 1400));
    const maxLag = Math.min(Math.floor(sampleRate / 60), Math.floor(n / 2));
    if (maxLag <= minLag) return -1;

    const pasos = Math.floor((maxLag - minLag) / 2) + 1;
    const corr = new Float32Array(pasos);
    const norma = new Float32Array(pasos);
    const e0 = energia;
    for (let k = 0; k < pasos; k++) {
      const lag = minLag + k * 2;
      let suma = 0, ea = 0, eb = 0;
      const tope = n - lag;
      for (let i = 0; i < tope; i += 2) {
        suma += buf[i] * buf[i + lag];
        ea += buf[i] * buf[i];
        eb += buf[i + lag] * buf[i + lag];
      }
      corr[k] = suma;
      const m = (ea + eb) / 2 || 1;
      norma[k] = m;
    }
    // NSDF: correlación entre 0 y 1
    let mejorV = -1, mejorK = -1;
    for (let k = 0; k < pasos; k++) {
      const v = 2 * corr[k] / (norma[k] + 1e-9);
      if (v > mejorV) { mejorV = v; mejorK = k; }
    }
    if (mejorK < 0 || mejorV < 0.35) return -1;          // no hay tono claro
    // el PRIMER pico que llega al 85 % del mejor: evita la octava baja
    let kElegido = mejorK;
    for (let k = 0; k < pasos; k++) {
      const v = 2 * corr[k] / (norma[k] + 1e-9);
      const antes = k > 0 ? 2 * corr[k - 1] / (norma[k - 1] + 1e-9) : 0;
      if (v >= mejorV * 0.85 && v > antes && v >= (k + 1 < pasos
          ? 2 * corr[k + 1] / (norma[k + 1] + 1e-9) : 0)) {
        kElegido = k;
        break;
      }
    }
    // refinado: interpolación alrededor del retardo elegido
    const lag = minLag + kElegido * 2;
    let mejorLag = lag;
    if (lag > 1 && lag < maxLag) {
      let mejorS = -1;
      for (let l = lag - 2; l <= lag + 2; l++) {
        let suma = 0;
        const tope = n - l;
        for (let i = 0; i < tope; i += 2) suma += buf[i] * buf[i + l];
        if (suma > mejorS) { mejorS = suma; mejorLag = l; }
      }
    }
    return sampleRate / Math.max(1, mejorLag);
  }

  /* Frecuencia dominante de la CANCIÓN (espectro ya calculado por el
     analizador). Se ignoran los graves (allí está el bombo, no la voz) y se
     refina el pico con interpolación: sin eso la nota «tiembla» al saltar
     de un bin al siguiente. */
  function frecuenciaDeEspectro(freq, sampleRate, fftSize) {
    if (!freq || !freq.length) return -1;
    const hzPorBin = sampleRate / fftSize;
    const desde = Math.max(1, Math.floor(110 / hzPorBin));   // por debajo, bajo/bombo
    const hasta = Math.min(freq.length - 2, Math.ceil(1400 / hzPorBin));
    let pico = -1, picoValor = 0;
    for (let i = desde; i < hasta; i++) {
      if (freq[i] > picoValor) { picoValor = freq[i]; pico = i; }
    }
    if (pico < 0 || picoValor < 24) return -1;              // demasiado flojo
    // energía total por si la voz no se oe entre la música
    let total = 0;
    for (let i = desde; i < hasta; i++) total += freq[i];
    if (!total) return -1;
    const a = freq[pico - 1] || 0, b = freq[pico], c = freq[pico + 1] || 0;
    const desvio = 0.5 * (a - c) / (a - 2 * b + c || 1);
    return (pico + Math.max(-0.5, Math.min(0.5, desvio))) * hzPorBin;
  }

  /* Distancia entre dos notas en CENTOS (100 centos = 1 semitono). */
  function cientos(mia, deella) {
    if (mia <= 0 || deella <= 0) return null;
    return 1200 * Math.log2(mia / deella);
  }

  /* ---- el juego ---- */

  let micro = null;          // el stream, para poder apagarlo
  let ctxMicro = null;
  let analizadorMicro = null;
  let ondaMicro = null;
  let raf = 0;
  let corriendo = false;

  // marcadores
  let puntos = 0, medidos = 0, buenos = 0, perfectos = 0, fallos = 0;
  let fraseActual = -1, frasesCantadas = 0, mejorRacha = 0, racha = 0;
  let desde = 0;                               // cuándo empezó

  function parar() {
    corriendo = false;
    if (raf) cancelAnimationFrame(raf);
    raf = 0;
    if (micro) { micro.getTracks().forEach(t => t.stop()); micro = null; }
    if (ctxMicro) { ctxMicro.close().catch(() => {}); ctxMicro = null; }
    analizadorMicro = null;
  }

  /* Los puntos de un fotograma según los centos de distancia. */
  function notaDeCientos(c) {
    const a = Math.abs(c);
    if (a <= 60) return [3, 'perfecto'];
    if (a <= 130) return [2, 'bien'];
    if (a <= 260) return [1, 'regular'];
    return [0, 'desafinado'];
  }

  async function pedirMicro(ctxCancion) {
    /* El micro en iPhone (Safari 26) da InvalidStateError si la página
       tiene la canción sonando con su grafo de audio activo: la sesión
       queda en «solo reproducción» y la petición se deniega sin ni
       preguntar, aunque el sitio tenga el micro en Permitir (diagnóstico
       de Albert, 14/12/2026: el toast enseña el nombre exacto). Por eso la
       app pausa la canción y suspende su contexto ANTES de llamar aquí
       (karaokeArrancar), y aquí se declara la sesión que graba y reproduce
       a la vez («play-and-record», el tipo estándar; en algunos Safari
       existe además «spoken-audio»). Escalera de intentos: cada peldaño
       cambia UNA cosa, y el último error llega a la app con su nombre. */
    if (micro && micro.active) return { ok: true, flujo: micro };
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      return { ok: false, error: 'sinMicro' };
    }
    const ponerSesion = (tipo) => {
      try {
        if (!navigator.audioSession) return false;
        navigator.audioSession.type = tipo;
        return true;
      } catch (e) { return false; }   /* tipo que este Safari no conoce */
    };
    const simple = () => navigator.mediaDevices.getUserMedia({ audio: true });
    const fino = () => navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: false, noiseSuppression: false,
               autoGainControl: false }
    });
    let ultimo = null;
    /* 1) Sesión play-and-record + ajustes finos (el camino bueno). */
    ponerSesion('play-and-record');
    try { micro = await fino(); return { ok: true, flujo: micro }; }
    catch (e1) { ultimo = e1; }
    /* 2) La misma sesión, audio a secas: iOS puede rechazar los ajustes
       finos con cualquier nombre de error (incluso sin preguntar). */
    try { micro = await simple(); return { ok: true, flujo: micro }; }
    catch (e2) { ultimo = e2; }
    /* 3) Sesión «spoken-audio» si este Safari la conoce, audio a secas. */
    if (ponerSesion('spoken-audio')) {
      try { micro = await simple(); return { ok: true, flujo: micro }; }
      catch (e3) { ultimo = e3; }
    }
    /* 4) InvalidStateError: con el contexto de la canción suspendido se
       reintenta una última vez con la sesión libre. */
    if (ultimo && ultimo.name === 'InvalidStateError' && ctxCancion) {
      try {
        await ctxCancion.suspend();
        micro = await simple();
        ctxCancion.resume().catch(() => {});
        return { ok: true, flujo: micro };
      } catch (e4) {
        try { ctxCancion.resume().catch(() => {}); } catch (e5) {}
        ultimo = e4;
      }
    }
    return { ok: false, error: (ultimo && ultimo.name) || 'permiso' };
  }

  /* «Què sona» usa la mateixa escala de permís que el karaoke, però no
     puntua: quan acaba, ha de poder tancar el flux sense tocar una sessió
     de karaoke en marxa. */
  function soltarMicro() {
    if (corriendo) return false;
    if (micro) { micro.getTracks().forEach(t => t.stop()); micro = null; }
    return true;
  }

  async function arrancar(opciones) {
    const op = opciones || {};
    const audioCtx = op.audioCtx;
    const analizadorCancion = op.analizadorCancion;
    const sampleRateCancion = op.sampleRate;
    const lineaActiva = op.lineaActiva;         // () => índice de la línea de letra
    const totalLineas = op.totalLineas;
    const meToca = op.meToca;                   // (i) => ¿esa frase es mía?
    const alPuntuar = op.alPuntuar;             // (estado) => void

    if (corriendo) {
      /* Segundo toque (o sesión anterior sin cerrar: el micro quedaba
         abierto con la caja ya cerrada y el toast decía «ya está» —
         Albert en la app, 14/12/2026). No se falla: se para lo anterior
         y se arranca limpio pidiendo el micro de nuevo. */
      parar();
    }
    /* EL MICRO PRIMERO, con el gesto fresco: pedirlo después de montar el
       contexto de la canción hacía que Safari 26 lo denegara en silencio. */
    const rMicro = await pedirMicro(op.audioCtx);
    if (!rMicro.ok) return rMicro;

    // El contexto del micro: se crea uno propio para no tocar el de la música.
    const Ctx = window.AudioContext || window.webkitAudioContext;
    ctxMicro = new Ctx();
    /* En iOS el contexto nace suspendido si no se reanuda en el gesto:
       sin esto el analizador no mueve nada y la nota sale 0. */
    if (ctxMicro.state === 'suspended') ctxMicro.resume().catch(() => {});
    /* En la app instalada el contexto puede quedarse suspendido pese al
       intento (tras pedir el micro el gesto se enfría): sin correr, el
       analizador devuelve ceros y no se puntúa aunque el micro esté
       activo (Albert en la app, 15/12/2026; en Safari sí puntuaba). Se
       espera a que corra (máx. ~1 s); vuelta() lo sigue intentando. */
    {
      const t0m = Date.now();
      while (ctxMicro.state !== 'running' && ctxMicro.state !== 'closed' &&
             Date.now() - t0m < 1000) {
        try { await ctxMicro.resume(); } catch (e) {}
        if (ctxMicro.state === 'running') break;
        await new Promise(r => setTimeout(r, 50));
      }
    }
    const fuente = ctxMicro.createMediaStreamSource(micro);
    analizadorMicro = ctxMicro.createAnalyser();
    analizadorMicro.fftSize = 2048;
    analizadorMicro.smoothingTimeConstant = 0.2;
    fuente.connect(analizadorMicro);          // NUNCA a los altavoces: acople
    ondaMicro = new Float32Array(analizadorMicro.fftSize);

    puntos = 0; medidos = 0; buenos = 0; perfectos = 0; fallos = 0;
    frasesCantadas = 0; mejorRacha = 0; racha = 0;
    fraseActual = -1;
    letDesde = Date.now();
    corriendo = true;
    if (op.alEmpezar) op.alEmpezar();

    const espectroCancion = analizadorCancion
      ? new Uint8Array(analizadorCancion.frequencyBinCount) : null;

    function vuelta() {
      if (!corriendo) return;
      /* Autocuración: si iOS vuelve a suspender el contexto del micro a
         mitad (app instalada), se reanuda aquí mismo en vez de puntuar
         ceros para siempre. */
      if (ctxMicro && ctxMicro.state === 'suspended') ctxMicro.resume().catch(() => {});
      analizadorMicro.getFloatTimeDomainData(ondaMicro);
      const miHz = frecuenciaDeOnda(ondaMicro, ctxMicro.sampleRate);
      let suHz = -1;
      if (analizadorCancion) {
        analizadorCancion.getByteFrequencyData(espectroCancion);
        suHz = frecuenciaDeEspectro(espectroCancion, sampleRateCancion,
                                    analizadorCancion.fftSize);
      }
      // la línea de letra que toca ahora: para contar frases y para no
      // puntuar en los silencios entre frase y frase
      let linea = -1;
      if (lineaActiva) { try { linea = lineaActiva(); } catch (e) { linea = -1; } }
      if (linea !== fraseActual) {
        if (fraseActual >= 0 && racha > 0) frasesCantadas++;
        fraseActual = linea;
        if (racha > mejorRacha) mejorRacha = racha;
        racha = 0;
      }
      /* En el DÚO cada uno puntúa solo SUS frases: si la que suena es de la
         otra mitad, aquí no se mide nada (su voz, su turno). Sin `meToca`
         (karaoke a solas) se puntúa todo, como siempre. */
      const esMia = linea < 0 || !meToca || meToca(linea);

      let estado = 'silencioso';
      if (miHz > 0 && esMia) {
        estado = 'solo';
        const c = cientos(miHz, suHz);
        if (c !== null) {
          const [p, tipo] = notaDeCientos(c);
          medidos++;
          if (p > 0) { buenos++; racha++; if (racha > mejorRacha) mejorRacha = racha; }
          if (tipo === 'perfecto') perfectos++;
          if (tipo === 'desafinado') { fallos++; racha = 0; }
          puntos += p;
          estado = tipo;
          if (c < -60 || c > 60) {
            // pista visual: hacia dónde estás desafinando
            estado = c < 0 ? 'bajo' : 'alto';
          }
        }
      }
      if (alPuntuar) {
        try {
          alPuntuar({ notas: miHz, cancion: suHz, estado: estado,
                      puntos: puntos, medidos: medidos, buenos: buenos,
                      perfectos: perfectos, fallos: fallos,
                      racha: racha, linea: linea,
                      frases: frasesCantadas,
                      totalLineas: totalLineas || 0 });
        } catch (e) {}
      }
      raf = requestAnimationFrame(vuelta);
    };
    raf = requestAnimationFrame(vuelta);
    return { ok: true };
  }

  /* Nota final, ya redondeada y con las palabras de siempre. */
  function resultado() {
    const segundos = Math.round((Date.now() - letDesde) / 1000);
    const afinacion = medidos ? Math.round(100 * buenos / medidos) : 0;
    const precision = medidos ? Math.round(100 * perfectos / medidos) : 0;
    // Nota 0-100: pesa más la afinación que la puntería fina.
    const nota = Math.max(0, Math.min(100,
      Math.round(afinacion * 0.75 + precision * 0.25)));
    return { puntos, medidos, buenos, perfectos, fallos,
             afinacion, precision, nota, racha: mejorRacha,
             frases: frasesCantadas, segundos };
  }

  function activo() { return corriendo; }

  return { arrancar, parar, resultado, activo, frecuenciaDeOnda,
           frecuenciaDeEspectro, cientos, pedirMicro, soltarMicro };
})();

/* Se exporta como módulo (lo importa js/app.js) y a la vez se puede cargar
   desde Node como script suelto para las pruebas de la afinación. */
/* Igual que AlinearLetra: global en el navegador, CommonJS en Node. */
if (typeof window !== 'undefined') window.KaraokePuntos = KaraokePuntos;
if (typeof module !== 'undefined' && module.exports) {
  module.exports = { KaraokePuntos };
}