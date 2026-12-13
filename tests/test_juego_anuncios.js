/* Prueba del juego «Adivina el anuncio» (4.3.0): catálogos, rondas y puntos
   sin navegador ni sonido.
   Uso: node tests/test_juego_anuncios.js */
'use strict';
const path = require('path');
const { JuegoAnuncios } =
  require(path.join(__dirname, '..', 'js', 'juego-anuncios.js'));
const { ANUNCIOS_DATA } =
  require(path.join(__dirname, '..', 'js', 'anuncios-data.js'));
const { FAMOSAS_CANCIONES } =
  require(path.join(__dirname, '..', 'js', 'famosas-data.js'));

let fallos = 0;
let total = 0;
function bien(que, cond, extra) {
  total++;
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

console.log('catálogo de anuncios:');
bien('hay más de 40 anuncios', ANUNCIOS_DATA.length >= 40, ANUNCIOS_DATA.length);
bien('todos tienen marca, sector, vídeo válido e inicio',
  ANUNCIOS_DATA.every(a => a.marca && a.sector &&
    /^[A-Za-z0-9_-]{11}$/.test(a.video) &&
    Number.isFinite(a.inicio) && a.inicio >= 0 && a.inicio < a.duracion));
const videos = ANUNCIOS_DATA.map(a => a.video);
bien('los vídeos son únicos', new Set(videos).size === videos.length);
bien('hay marcas de sobra para despistar (mismo sector incluido)',
  new Set(ANUNCIOS_DATA.map(a => a.marca)).size >= 30 &&
  ['comida', 'bebida', 'auto'].every(s =>
    ANUNCIOS_DATA.filter(a => a.sector === s).length >= 4));

console.log('\ncatálogo de famosas (para Adivina la canción):');
bien('hay al menos 30 canciones', FAMOSAS_CANCIONES.length >= 30,
  FAMOSAS_CANCIONES.length);
bien('todas suenan por youtube con su referencia',
  FAMOSAS_CANCIONES.every(c => c.fuente === 'youtube' &&
    c.referencia === c.video && /^[A-Za-z0-9_-]{11}$/.test(c.video) &&
    c.titulo && c.artista));
bien('los ids de famosas son únicos',
  new Set(FAMOSAS_CANCIONES.map(c => c.id)).size === FAMOSAS_CANCIONES.length);

console.log('\npreparar y una ronda:');
bien('preparar cuenta los anuncios jugables',
  JuegoAnuncios.preparar(ANUNCIOS_DATA) === ANUNCIOS_DATA.length);
JuegoAnuncios.reiniciar();
let vistas = [];
const ronda = JuegoAnuncios.nuevaRonda((ops) => { vistas = ops; });
bien('se ofrecen cuatro marcas', vistas.length === 4, vistas.length);
bien('las cuatro marcas son distintas',
  new Set(vistas.map(o => o.marca)).size === 4);
bien('la correcta está entre las opciones',
  vistas.some(o => o.id === ronda.correcta));
bien('la pista dura 8 segundos', ronda.segundos === 8, ronda.segundos);
bien('varios intentos no repiten anuncio al principio', (() => {
  const tocados = new Set([ronda.correcta]);
  for (let i = 0; i < 5; i++) {
    const r = JuegoAnuncios.nuevaRonda(() => {});
    if (!r || tocados.has(r.correcta)) return false;
    tocados.add(r.correcta);
  }
  return true;
})());

console.log('\nacertar y fallar (marcador en grupo):');
JuegoAnuncios.reiniciar();
const r2 = JuegoAnuncios.nuevaRonda(() => {});
const ok = JuegoAnuncios.responder(r2.correcta);
bien('acertar suma y da la marca', ok.ok && ok.puntos > 0 &&
  ok.correcta.marca && ok.correcta.video === r2.correcta, JSON.stringify(ok));
bien('la racha sube a 1', ok.racha === 1);
const r3 = JuegoAnuncios.nuevaRonda(() => {});
JuegoAnuncios.responder('no-existe');
const trasFallo = JuegoAnuncios.marcador();
bien('fallar borra la racha y cuenta la ronda',
  trasFallo.racha === 0 && trasFallo.rondas === 2 && trasFallo.aciertos === 1);
bien('la mejor racha se guarda', trasFallo.mejorRacha === 1);

console.log('\nficha, pista y revelación:');
const f = JuegoAnuncios.ficha(r2.anuncio);
bien('la ficha suena por youtube desde el jingle',
  f.fuente === 'youtube' && f.referencia === r2.anuncio.video &&
  f.inicio === r2.anuncio.inicio);
bien('la pista es el fotograma del vídeo',
  JuegoAnuncios.pistaUrl(r2.anuncio).includes('/' + r2.anuncio.video + '/'));
bien('el vídeo empieza en el segundo del jingle',
  JuegoAnuncios.embedUrl(r2.anuncio).includes('start=' + r2.anuncio.inicio) &&
  JuegoAnuncios.embedUrl(r2.anuncio).includes(r2.anuncio.video));

console.log('\nreiniciar:');
JuegoAnuncios.reiniciar();
const m = JuegoAnuncios.marcador();
bien('vuelve a cero', m.puntos === 0 && m.rondas === 0 && m.aciertos === 0);

console.log('\nfundido y desenfoque (funciones puras):');
bien('lejos del final el factor es 1', JuegoAnuncios.factorFundido(8000) === 1);
bien('a 1,5 s del corte empieza a caer', JuegoAnuncios.factorFundido(1500) === 1);
bien('a mitad del fundido va a la mitad', JuegoAnuncios.factorFundido(750) === 0.5);
bien('al llegar al corte es 0 (silencio)', JuegoAnuncios.factorFundido(0) === 0);
bien('pasado el corte sigue en 0, nunca negativo', JuegoAnuncios.factorFundido(-100) === 0);
bien('mucho tiempo restante no pasa de 1', JuegoAnuncios.factorFundido(100000) === 1);
bien('el fotograma empieza borroso (18 px)', JuegoAnuncios.blurPista(0) === 18);
bien('a mitad de pista ya se entrevé (12 px)', JuegoAnuncios.blurPista(0.5) === 12);
bien('al final queda solo leve (6 px)', JuegoAnuncios.blurPista(1) === 6);
bien('el desenfoque nunca se pasa de 18', JuegoAnuncios.blurPista(-1) === 18);
bien('el desenfoque nunca baja de 6 jugando', JuegoAnuncios.blurPista(2) === 6);

console.log('\ncada anuncio del catálogo, uno a uno:');
for (const a of ANUNCIOS_DATA) {
  const f = JuegoAnuncios.ficha(a);
  bien('ficha ' + a.marca + ' suena por youtube desde su jingle',
    f.referencia === a.video && f.inicio === a.inicio && f.fuente === 'youtube');
  bien('revelación de ' + a.marca + ' en su segundo',
    JuegoAnuncios.embedUrl(a).includes(a.video) &&
    JuegoAnuncios.embedUrl(a).includes('start=' + a.inicio) &&
    JuegoAnuncios.pistaUrl(a).includes(a.video));
}

console.log('\ncada famosa, identidad:');
for (const c of FAMOSAS_CANCIONES) {
  bien('famosa «' + c.titulo + '» tiene referencia propia',
    c.referencia === c.video && c.id === 'fam-' + c.video &&
    /^[A-Za-z0-9_-]{11}$/.test(c.video));
}

console.log('\n40 rondas seguidas:');
JuegoAnuncios.reiniciar();
const vistos = new Set();
let rondasOk = true;
let sectorOk = true;
let sectorCasos = 0;
const sectorPorMarca = {};
for (const a of ANUNCIOS_DATA) sectorPorMarca[a.marca] = a.sector;
for (let i = 0; i < 40; i++) {
  let ops = [];
  const r = JuegoAnuncios.nuevaRonda((o) => { ops = o; });
  if (!r || ops.length !== 4 ||
      new Set(ops.map((o) => o.marca)).size !== 4 ||
      !ops.some((o) => o.id === r.correcta)) rondasOk = false;
  if (r && vistos.has(r.correcta)) rondasOk = false;
  if (r) vistos.add(r.correcta);
  if (r && (r.anuncio.sector === 'comida' || r.anuncio.sector === 'bebida')) {
    sectorCasos++;
    if (!ops.every((o) => sectorPorMarca[o.marca] === r.anuncio.sector)) {
      sectorOk = false;
    }
  }
}
bien('40 rondas válidas y sin repetir anuncio', rondasOk && vistos.size === 40,
  'vistos=' + vistos.size);
bien('en comida/bebida los despistes son del mismo sector',
  sectorOk && sectorCasos > 5, sectorCasos + ' casos');

console.log('\nracha larga (puntos en grupo):');
JuegoAnuncios.reiniciar();
let esperado = 0;
for (let k = 0; k < 10; k++) {
  const r = JuegoAnuncios.nuevaRonda(() => {});
  esperado += 10 + k * 2;
  JuegoAnuncios.responder(r.correcta);
}
const mLarga = JuegoAnuncios.marcador();
bien('10 aciertos seguidos suman 190', mLarga.puntos === esperado && esperado === 190,
  mLarga.puntos + ' vs ' + esperado);
bien('racha 10 y mejor racha 10', mLarga.racha === 10 && mLarga.mejorRacha === 10);
bien('10 de 10 aciertos', mLarga.aciertos === 10 && mLarga.rondas === 10);

console.log(fallos
  ? '\n' + fallos + ' FALLOS de ' + total + ' pruebas'
  : '\nOK las ' + total + ' pruebas del juego de anuncios');
process.exit(fallos ? 1 : 0);
