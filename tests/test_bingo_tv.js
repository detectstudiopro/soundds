// Bingo musical TV (Albert, 24/12/2026: «quan t'equivoques no segueix
// a la següent, ja no et deixa jugar»). Prova de comportament de
// bingoTocar extreta de tv.js amb stubs: error marca la cel·la, revela
// quina era, segueix amb la següent cançó (evitant repetir la revelada)
// i el joc continua; la cel·la 0 també es pot marcar; doble toc tancat.
const fs = require('fs'), assert = require('assert');
const js = fs.readFileSync('tv.js', 'utf8');
const tv = fs.readFileSync('tv.html', 'utf8');
const m = js.match(/async function bingoTocar\(i\) \{[\s\S]*?\n\}\n/);
assert(m, 'bingoTocar existeix');
assert(tv.includes('.bingo-celda.fallada'), 'estil cel·la fallada');
assert(js.includes("bingoPintar(null, i, i)"), 'error pintat a la seva cel·la');

let next = [], painted = [], avisoTxt = '', liberarEspera = null;
const bingo = {
  carton: Array.from({ length: 9 }, (_, i) => ({ titulo: 'C' + i, artista: 'A' + i })),
  marcadas: new Set(), actual: 3, turno: 1, resolviendo: false,
};
let juegoRacha = 2, juegoPuntos = 100, juegoTemporizador = 0;
const grup = null, GRUP_META = 5000;
const aplicarPunts = (d) => { juegoPuntos += d; };
const grupPassarTorn = () => {}, grupFiJoc = () => {};
const grupLiderIdx = () => -1, grupVeuResposta = () => {};
const pintarMarcador = () => {}, vozDecir = () => {}, sfx = () => {};
const confeti = () => {}, diEstado = () => {}, botonSiguiente = () => {};
const audio = { pause() {} };
const turnoVivo = () => true;
const esperar = () => new Promise((res) => { liberarEspera = res; });
const t = () => 'Era «{t}» de {a}';
const $ = () => ({ set textContent(v) { avisoTxt = v; }, querySelector: () => null });
const bingoPintar = (r, e, f) => { painted.push([r, e, f]); };
const bingoSiguienteClip = async (turno, evitar) => { next.push(evitar); bingo.actual = 5; };
eval(m[0]);

(async () => {
  // Error: marca, revela, segueix (evitant la revelada), no bloqueja.
  const p = bingoTocar(1);
  assert.strictEqual(juegoRacha, 0, 'ratxa a zero en fallar');
  assert.strictEqual(juegoPuntos, 75, 'fallar al bingo resta 25');
  assert(painted.some((x) => x[1] === 1), 'cel·la fallada marcada');
  assert.strictEqual(avisoTxt, 'Era «C3» de A3', 'revela quina era');
  // Doble toc mentre es resol: ignorat.
  await bingoTocar(2);
  assert.strictEqual(next.length, 0, 'doble toc tancat durant la resolució');
  liberarEspera();
  await p;
  assert.deepStrictEqual(next, [3], 'segueix següent cançó evitant la revelada');
  assert.strictEqual(bingo.actual, 5, 'nova cançó en joc');
  assert(!bingo.marcadas.has(1), 'la cel·la fallada no queda bloquejada');
  assert.strictEqual(bingo.resolviendo, false, 'es pot tornar a jugar');

  // El joc continua: encert de la nova cançó marca i segueix.
  liberarEspera = null;
  await bingoTocar(5);
  assert(bingo.marcadas.has(5), 'encert després de l\'error marca');
  assert.strictEqual(next.length, 2, 'i segueix la següent');

  // Cel·la 0: actual=0 no és «sense cançó».
  bingo.actual = 0;
  await bingoTocar(0);
  assert(bingo.marcadas.has(0), 'la primera cel·la es pot marcar');
  console.log('bingo TV ok');
})().catch((e) => { console.error(e); process.exit(1); });
