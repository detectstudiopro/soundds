// Mode grup TV (Albert, 24/12/2026): sol/grup, 2-6 jugadors amb nom,
// torns, rànquing, primer a 5.000 guanya el joc, guanyador final amb
// confeti i We Are The Champions; fallar resta punts a tots els jocs.
const fs = require('fs'), assert = require('assert');
const js = fs.readFileSync('tv.js', 'utf8');
const tv = fs.readFileSync('tv.html', 'utf8');

// Contracte de pantalles i flux.
for (const s of ['function obrirModeJoc(cual)', 'function grupQuants(cual)',
  'function grupNoms(cual, n)', 'function grupFiJoc()', 'function grupFinal()',
  'function grupChampions()', '[2, 3, 4, 5, 6]', 'GRUP_META = 5000',
  'juegoPuntos >= GRUP_META', 'grupPassarTorn()',
  "encodeURIComponent('We Are The Champions Queen')",
  "api('/api/buscar?q='", 'guanyador-nom final']) {
  assert(js.includes(s), 'contracte: ' + s);
}
assert(tv.includes('id="grup-ranking"'), 'rànquing en pantalla');
assert(tv.includes('.grup-fila.torn'), 'torn marcat al rànquing');
assert(js.includes('puntsError(valorPista, juegoMultiplicador)'),
  'fallar resta als jocs de preguntes');
assert(js.includes('aplicarPunts(-25)'), 'fallar resta al bingo');
// ca/es: totes les claus noves als dos idiomes.
for (const k of ['modeSol', 'modeGrup', 'quantsJugadors', 'tornDe', 'ranking',
  'guanyadorJoc', 'guanyadorFinal', 'tornarJugar', 'puntsPerduts']) {
  assert((js.match(new RegExp(k + ':', 'g')) || []).length === 2, 'ca/es ' + k);
}

// Comportament pur extret de tv.js.
const bloc = js.match(/const GRUP_JOCS = \[[\s\S]*?function grupPintarRanking/)[0]
  .replace(/function grupPintarRanking$/, '');
let juegoPuntos = 0, juegoRacha = 0;
eval(bloc + ';globalThis.__setGrup = (g) => { grup = g; };');
assert.strictEqual(puntsError(null, 1), -50, 'error normal −50');
assert.strictEqual(puntsError(null, 2), -100, 'error llampec −100');
assert.strictEqual(puntsError(300, 1), -150, 'error anunci meitat del valor');
assert.strictEqual(puntsError(50, 1), -25, 'error anunci clar −25');
assert.deepStrictEqual(grupOrdre('bingo'),
  ['bingo', 'cancion', 'artista', 'decada', 'anuncio', 'siguiente',
   'lista', 'original', 'relampago'], 'torneig comença al joc triat i els fa tots');
assert.strictEqual(grupOrdre('cancion').length, 9, '9 jocs amb encert');

// Torns i punts per jugador.
const grup = {
  jugadors: [
    { nom: 'Anna', punts: 0, total: 0, victories: 0, racha: 0 },
    { nom: 'Marc', punts: 0, total: 0, victories: 0, racha: 0 },
    { nom: 'Júlia', punts: 0, total: 0, victories: 0, racha: 0 },
  ],
  torn: 0, ordre: grupOrdre('cancion'), idx: 0, jocAcabat: false,
};
globalThis.__setGrup(grup);
juegoPuntos = 0; juegoRacha = 2;
aplicarPunts(120);
assert.strictEqual(grup.jugadors[0].punts, 120, 'punts del jugador en torn');
assert.strictEqual(grup.jugadors[0].total, 120, 'total acumulat');
grupPassarTorn();
assert.strictEqual(grupJugador().nom, 'Marc', 'el torn passa');
assert.strictEqual(juegoPuntos, 0, 'marcador del nou jugador');
aplicarPunts(-50);
assert.strictEqual(grup.jugadors[1].punts, -50, 'restar també en grup');
grupPassarTorn(); grupPassarTorn();
assert.strictEqual(grupJugador().nom, 'Anna', 'volta completa de torns');
assert.strictEqual(juegoPuntos, 120, 'punts d\'Anna intactes');
assert.strictEqual(juegoRacha, 2, 'ratxa per jugador');

// Guanyador final: més jocs; empat, més punts totals.
assert.strictEqual(grupGuanyadorFinal([
  { nom: 'A', victories: 3, total: 9000 },
  { nom: 'B', victories: 4, total: 100 },
]).nom, 'B', 'guanya qui té més jocs');
assert.strictEqual(grupGuanyadorFinal([
  { nom: 'A', victories: 3, total: 9000 },
  { nom: 'B', victories: 3, total: 9500 },
]).nom, 'B', 'empat: més punts totals');
// Comentaris del locutor en grup: 15 frases x2 idiomes al pack de veu.
for (const n of ['torn_seguent', 'torn_ultim', 'encert_1', 'encert_2',
  'encert_3', 'ratxa_grup', 'error_1', 'error_2', 'error_3', 'empat',
  'lider', 'guanyador_joc', 'seguent_joc', 'guanyador_final', 'revanja']) {
  for (const idi of ['ca', 'es']) {
    const p = 'tv/voz/' + idi + '/' + n + '.m4a';
    assert(fs.existsSync(p) && fs.statSync(p).size > 5000, 'clip ' + p);
  }
  assert(js.includes("'" + n + "'"), 'veu enganxada: ' + n);
}
assert(js.includes("vozDecir('guanyador_final')"), 'final amb la seva frase');
assert(js.includes("vozDecir('guanyador_joc')"), 'fi de joc amb la seva frase');
console.log('grup TV ok');
