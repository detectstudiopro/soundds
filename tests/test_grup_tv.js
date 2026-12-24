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
  'guanyadorJoc', 'guanyadorFinal', 'tornarJugar', 'puntsPerduts', 'sortirGrup',
  'modeCapSol', 'modeCapGrup']) {
  assert((js.match(new RegExp(k + ':', 'g')) || []).length === 2, 'ca/es ' + k);
}

// Comportament pur extret de tv.js.
const bloc = js.match(/const GRUP_JOCS = \[[\s\S]*?function grupPintarRanking/)[0]
  .replace(/function grupPintarRanking$/, '');
let juegoPuntos = 0, juegoRacha = 0;
globalThis.t = (k) => ({ modeCapSol: 'Sol · {n} punts',
  modeCapGrup: 'Grup · Podi: {p}' })[k] || k;
eval(bloc + ';globalThis.__setGrup = (g) => { grup = g; };' +
  'globalThis.__setMode = (m) => { modeJoc = m; };');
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

// Grup mantingut en canviar de joc a mà (Albert, 24/12/2026): sortir
// al menú NO esborra el grup, triar un altre joc no torna a preguntar
// sol/grup i conserva noms/punts/victòries/torn; només el botó
// «Sortir del grup · Joc sol» el tanca.
assert(!/juegoActivo = null; juegoSiguiente = null; grup = null;/.test(js),
  'sortir al menú conserva el grup');
assert(js.includes("$('#grup-sortir').onclick"), 'botó sortir del grup');
assert(tv.includes('id="grup-sortir"'), 'botó sortir del grup a la pantalla');
const obrir = js.match(/function obrirModeJoc\(cual\) \{[\s\S]*?\n\}/)[0];
assert(obrir.indexOf('if (grup)') < obrir.indexOf('mode-sol'),
  'amb grup viu, entra directe sense preguntar sol/grup');
assert(obrir.includes('juegoPuntos = grupJugador().punts'),
  'punts del jugador en torn conservats en canviar de joc');
assert(!obrir.includes('j.punts = 0'), 'canviar de joc no posa punts a zero');

// Capçalera mode/podi (Albert, 24/12/2026): una línia entre el títol
// i Cercar; sense mode triat, res. Podi = 3 primers ordenats, noms
// complets; si no cap, marquesina ticker amb pausa llegible.
assert(tv.indexOf('id="marca-inicio"') < tv.indexOf('id="mode-capcalera"') &&
  tv.indexOf('id="mode-capcalera"') < tv.indexOf('id="nav-buscar"'),
  'mode entre el títol i Cercar');
assert(tv.includes('#mode-capcalera[hidden] { display: none; }'),
  'sense mode, capçalera buida sense ocupar lloc');
assert(/#mode-capcalera \{[^}]*white-space: nowrap/.test(tv),
  'mode en una sola línia');
assert(tv.includes('@media (max-width: 1400px)'), 'capçalera compacta a 1280');
globalThis.__setGrup(null); globalThis.__setMode(null);
assert.strictEqual(modeCapcaleraText(), '', 'sense mode no posa res');
globalThis.__setMode('sol'); juegoPuntos = 120;
assert.strictEqual(modeCapcaleraText(), 'Sol · 120 punts', 'mode sol curt');
globalThis.__setGrup({ final: false, jugadors: [
  { nom: 'Montserrat1234', punts: 4990, total: 4990, victories: 0 },
  { nom: 'Anna', punts: 120, total: 120, victories: 0 },
  { nom: 'Alexandre12345', punts: 5000, total: 5000, victories: 0 },
  { nom: 'Cristina123456', punts: 4980, total: 4980, victories: 0 },
  { nom: 'David', punts: 20, total: 20, victories: 0 },
  { nom: 'Eva', punts: -50, total: -50, victories: 0 },
]});
assert.strictEqual(modeCapcaleraText(),
  'Grup · Podi: Alexandre12345 5000 · Montserrat1234 4990 · Cristina123456 4980',
  'podi ordenat, 3 primers, noms complets');
assert(tv.includes('@keyframes mode-ticker') &&
  tv.includes('#mode-capcalera.mou .ticker'),
  'marquesina ticker quan no cap');
assert(/@keyframes mode-ticker \{\s*0%, 14%/.test(tv),
  'pausa llegible a cada volta del ticker');
assert(js.includes("ample > disponible"),
  'només es mou si el text no cap');
assert(js.includes('prefers-reduced-motion') || tv.includes('prefers-reduced-motion'),
  'ticker respectuós amb moviment reduït');
console.log('mode capçalera TV ok');

// Restablir joc (Albert, 24/12/2026): confirmació en dos tocs, esborra
// grup/punts/torn i torna a triar sol/grup.
assert(tv.includes('id="joc-restablir"'), 'botó restablir joc');
assert(js.includes("restablirJoc: 'Restablir joc'") &&
  js.includes("restablirJoc: 'Restablecer juego'"), 'restablir ca/es');
assert(js.includes('boto.dataset.segur'), 'confirmació simple en dos tocs');
const restablir = js.match(/\$\('#joc-restablir'\)\.onclick[\s\S]*?\n\};/)[0];
assert(restablir.includes('grup = null; modeJoc = null; juegoPuntos = 0'),
  'restablir esborra grup i punts');
assert(restablir.includes('obrirModeJoc(cual)'),
  'restablir torna a triar sol/grup');
console.log('restablir joc TV ok');
