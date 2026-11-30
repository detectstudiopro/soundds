/* «Adivina la canción»: el juego con TU música.

 * Suenan unos segundos de una canción de tu biblioteca y hay que acertar
 * cuál es entre cuatro. Puntos, racha y récord. Ninguna app del mercado deja
 * jugar con la música que ya tienes: sus juegos son de catálogo, no de tu
 * biblioteca.

 * Cómo funciona: se elige una canción al azar de la cola que se está
 * escuchando (o de la biblioteca), se pone a sonar desde un punto cualquiera
 * durante unos segundos y se ofrecen tres artistas/títulos más de la misma
 * biblioteca como despiste. Todo local: no se manda nada a ningún sitio.
 */

const JuegoAdivina = (() => {

  let cola = [];                 // las candidatas
  let actual = null;             // la canción de la ronda
  let opciones = [];             // las cuatro que se ven
  let puntos = 0, racha = 0, mejorRacha = 0, rondas = 0, aciertos = 0;
  let temporizador = 0;
  let escuchando = false;

  const SEGUNDOS_PISTA = 6;

  function preparar(lista) {
    cola = (lista || []).filter(c => c && c.id && (c.titulo || c.artista));
    return cola.length;
  }

  function azar(n) { return Math.floor(Math.random() * n); }

  /* Empieza una ronda: elige la canción y las cuatro opciones. */
  function nuevaRonda(onFicha, onOpciones, alSonar) {
    if (cola.length < 4) return null;
    const usadas = [];
    let elijo = null;
    for (let intento = 0; intento < 40; intento++) {
      const c = cola[azar(cola.length)];
      if (usadas.indexOf(c.id) < 0) { elijo = c; break; }
    }
    if (!elijo) return null;
    usadas.push(elijo.id);
    actual = elijo;
    // tres despistes: que no sean la misma canción ni el mismo artista si se
    // puede evitar (así no se acierta de casualidad)
    const despistes = [];
    while (despistes.length < 3 && usadas.length < cola.length) {
      const c = cola[azar(cola.length)];
      if (usadas.indexOf(c.id) >= 0) continue;
      // se prefieren artistas distintos
      const mismoArtista = despistes.some(d => d.artista === c.artista);
      if (mismoArtista && cola.length > 8) continue;
      despistes.push(c);
      usadas.push(c.id);
    }
    while (despistes.length < 3 && usadas.length < cola.length) {
      const c = cola[azar(cola.length)];
      if (usadas.indexOf(c.id) < 0) { despistes.push(c); usadas.push(c.id); }
    }
    if (despistes.length < 3) return null;
    opciones = [elijo].concat(despistes);
    // se barajan para que la buena no esté siempre en el mismo sitio
    for (let i = opciones.length - 1; i > 0; i--) {
      const j = azar(i + 1);
      const t = opciones[i]; opciones[i] = opciones[j]; opciones[j] = t;
    }
    if (onOpciones) onOpciones(opciones.map(c => ({
      id: c.id, titulo: c.titulo || '', artista: c.artista || ''
    })));
    if (alSonar) alSonar(elijo, SEGUNDOS_PISTA);
    return { correcta: elijo.id, opciones: opciones.length,
             segundos: SEGUNDOS_PISTA };
  }

  /* Punto de partida: un sitio que no sea el principio, para que no baste
     con reconocer la primera nota. */
  function puntoDePartida(duracion) {
    if (!duracion || duracion < SEGUNDOS_PISTA + 8) return 0;
    // desde el 25 % de la canción, sin pasarse del final
    const desde = Math.floor(duracion * 0.25);
    const hasta = Math.max(desde, Math.floor(duracion - SEGUNDOS_PISTA - 2));
    return Math.min(hasta, desde + azar(Math.max(1, hasta - desde)));
  }

  /* Comprueba una respuesta. Devuelve el resultado de la ronda. */
  function responder(idElegida) {
    rondas++;
    const ok = actual && idElegida === actual.id;
    if (ok) {
      aciertos++;
      puntos += 10 + racha * 2;           // la racha vale
      racha++;
      if (racha > mejorRacha) mejorRacha = racha;
    } else {
      racha = 0;
    }
    return { ok: ok, correcta: actual ? {
               id: actual.id, titulo: actual.titulo,
               artista: actual.artista } : null,
             puntos, racha, mejorRacha, rondas, aciertos };
  }

  function pararTemporizador() {
    if (temporizador) { clearTimeout(temporizador); temporizador = 0; }
    escuchando = false;
  }

  /* Empieza a escuchar la pista y avisa cuando se acaba el tiempo. */
  function escuchar(duracion, alAcabar) {
    pararTemporizador();
    escuchando = true;
    temporizador = setTimeout(() => {
      escuchando = false;
      if (alAcabar) alAcabar();
    }, SEGUNDOS_PISTA * 1000);
  }

  function marcador() {
    return { puntos, racha, mejorRacha, rondas, aciertos };
  }

  function reiniciar() {
    puntos = 0; racha = 0; mejorRacha = 0; rondas = 0; aciertos = 0;
    pararTemporizador();
  }

  function escuchandoAhora() { return escuchando; }

  return { preparar, nuevaRonda, responder, escuchar, pararTemporizador,
           marcador, reiniciar, escuchandoAhora,
           SEGUNDOS_PISTA: SEGUNDOS_PISTA, puntoDePartida };
})();

if (typeof window !== 'undefined') window.JuegoAdivina = JuegoAdivina;
if (typeof module !== 'undefined' && module.exports) {
  module.exports = { JuegoAdivina };
}