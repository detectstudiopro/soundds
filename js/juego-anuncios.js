/* «Adivina el anuncio»: el juego de las músicas de anuncios (4.3.0).
 *
 * Suena el jingle de un anuncio real (catálogo inverso en anuncios-data.js:
 * marca/año → vídeo) durante 8 segundos y hay que acertar la marca entre
 * cuatro. Al responder se revela el VÍDEO del anuncio desde ese momento,
 * para verlo en pantalla grande… o en el proyector del salón.
 *
 * Puntos en grupo: el marcador es compartido (pantalla única, como en una
 * fiesta): puntos, racha y aciertos, igual que en «Adivina la canción».
 * Los despistes se buscan primero en el mismo sector (bebidas con bebidas,
 * coches con coches) para que no se regale.
 */

const JuegoAnuncios = (() => {

  let catalogo = [];              // los anuncios jugables
  let actual = null;              // el anuncio de la ronda
  let opciones = [];              // las cuatro que se ven
  let recientes = [];             // vídeos ya tocados en esta tanda
  let puntos = 0, racha = 0, mejorRacha = 0, rondas = 0, aciertos = 0;

  const SEGUNDOS_PISTA = 8;

  function preparar(lista) {
    catalogo = (lista || []).filter(a =>
      a && a.marca && a.video && /^[A-Za-z0-9_-]{11}$/.test(a.video));
    return catalogo.length;
  }

  function azar(n) { return Math.floor(Math.random() * n); }

  function barajar(lista) {
    const out = lista.slice();
    for (let i = out.length - 1; i > 0; i--) {
      const j = azar(i + 1);
      const t = out[i]; out[i] = out[j]; out[j] = t;
    }
    return out;
  }

  /* Empieza una ronda: elige el anuncio y las cuatro marcas. */
  function nuevaRonda(onOpciones) {
    if (catalogo.length < 4) return null;
    let libres = catalogo.filter(a => recientes.indexOf(a.video) < 0);
    if (!libres.length) { recientes = []; libres = catalogo; }
    actual = libres[azar(libres.length)];
    recientes.push(actual.video);

    const marcasUsadas = [actual.marca];
    const despistes = [];
    const coge = (pool) => {
      for (const c of barajar(pool)) {
        if (despistes.length >= 3) return;
        if (marcasUsadas.indexOf(c.marca) >= 0) continue;
        despistes.push(c);
        marcasUsadas.push(c.marca);
      }
    };
    coge(catalogo.filter(a => a.sector === actual.sector));
    if (despistes.length < 3) coge(catalogo);
    if (despistes.length < 3) return null;

    opciones = barajar([actual].concat(despistes));
    if (onOpciones) onOpciones(opciones.map(a => ({
      id: a.video, marca: a.marca,
    })));
    return { correcta: actual.video, anuncio: actual,
             segundos: SEGUNDOS_PISTA };
  }

  /* Comprueba una respuesta. Devuelve el resultado de la ronda. */
  function responder(idElegida) {
    rondas++;
    const ok = actual && idElegida === actual.video;
    if (ok) {
      aciertos++;
      puntos += 10 + racha * 2;           // la racha vale, como siempre
      racha++;
      if (racha > mejorRacha) mejorRacha = racha;
    } else {
      racha = 0;
    }
    return { ok: ok, correcta: actual ? {
               id: actual.video, marca: actual.marca,
               producto: actual.producto || '', ano: actual.ano || '',
               video: actual.video, inicio: actual.inicio || 0 } : null,
             puntos, racha, mejorRacha, rondas, aciertos };
  }

  function marcador() {
    return { puntos, racha, mejorRacha, rondas, aciertos };
  }

  function reiniciar() {
    puntos = 0; racha = 0; mejorRacha = 0; rondas = 0; aciertos = 0;
    recientes = [];
    actual = null;
  }

  /* La ficha que suena: el audio del anuncio, desde su jingle. */
  function ficha(anuncio) {
    const a = anuncio || actual || {};
    return {
      id: 'anuncio-' + (a.video || ''),
      titulo: 'Anuncio ' + (a.marca || ''),
      artista: a.producto || '',
      fuente: 'youtube',
      referencia: a.video || '',
      video: a.video || '',
      inicio: a.inicio || 0,
    };
  }

  /* Fotograma del anuncio (pista borrosa antes de responder). */
  function pistaUrl(anuncio) {
    const a = anuncio || actual || {};
    return 'https://i.ytimg.com/vi/' + (a.video || '') + '/hqdefault.jpg';
  }

  /* El vídeo para la revelación: empieza donde suena el jingle. */
  function embedUrl(anuncio) {
    const a = anuncio || actual || {};
    return 'https://www.youtube-nocookie.com/embed/' + (a.video || '') +
      '?start=' + (a.inicio || 0) + '&autoplay=1&rel=0&modestbranding=1';
  }

  /* Desvanecimiento del final del fragmento (pedido por Albert: «que se
     pare cuando toca, con desvanecimiento»): 1 hasta los últimos 1,5 s y
     caída lineal hasta 0. Pura: la cablea la app en un intervalo. */
  const FUNDIDO_MS = 1500;
  function factorFundido(restanMs) {
    if (!(restanMs > 0)) return 0;
    if (restanMs >= FUNDIDO_MS) return 1;
    return restanMs / FUNDIDO_MS;
  }

  /* Fotograma-pista: blur de 18 px (hay que intuir) a 6 px (ya se entrevé)
     durante el fragmento; al revelar se quita del todo. Pura y acotada. */
  function blurPista(progreso) {
    const p = Math.max(0, Math.min(1, Number(progreso) || 0));
    return Math.round((18 - p * 12) * 10) / 10;
  }

  return { preparar, nuevaRonda, responder, marcador, reiniciar,
           ficha, pistaUrl, embedUrl, factorFundido, blurPista,
           SEGUNDOS_PISTA, FUNDIDO_MS };
})();

if (typeof window !== 'undefined') window.JuegoAnuncios = JuegoAnuncios;
if (typeof module !== 'undefined' && module.exports) {
  module.exports = { JuegoAnuncios };
}
