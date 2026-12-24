(async () => {
// Ideas de Aeri en el cliente + paridad ca/es de las claves nuevas.
const fs = require('fs'), assert = require('assert');
const app = fs.readFileSync('js/app.js', 'utf8');
const idx = fs.readFileSync('index.html', 'utf8');
const css = fs.readFileSync('css/soundds.css', 'utf8');
const temas = fs.readFileSync('css/temas.css', 'utf8');

// Ajustes presentes y enlazados
['perfil-album', 'perfil-explicitas', 'perfil-silencio-final',
 'perfil-mini', 'p-mini', 'esc-voz'].forEach(id => {
  assert(idx.includes('id="' + id + '"'), id + ' en index');
});
['preferir_album', 'esconder_explicitas', 'saltar_silencio_final',
 'mini_player'].forEach(k => assert(app.includes(k), k));
assert(app.includes('preferir_album: typeof preferirAlbum'), 'resolver pide álbum');
assert(app.includes('filtrarExplicitas(resultados)'), 'inicio filtra');
assert(app.includes('filtrarExplicitas(r.resultados)'), 'buscar filtra');
assert(app.includes("s.categoria === 'outro'"), 'outro salta a la siguiente');
assert(!app.includes('_silFinDesde'), 'silencio final por analizador retirado');
assert(app.includes('let saltarSilencioFinal = false'), 'outro apagado por defecto');
assert(app.includes('pref.silencio_final_manual === true'),
       'outro solo opt-in manual, no heredado encendido');
assert(app.includes('createChannelSplitter(2)'), 'voz: canal central');
assert(app.includes('abQuitar()'), 'A-B se limpia al cambiar de canción');
assert(css.includes('body.mini-player .player-info'), 'mini compacto');
assert(temas.includes('data-tema="aeri"'), 'tema aire');
assert(app.includes("{ clave: 'aeri' }"), 'tema en el selector');
// MediaSession intacta: un solo dueño, sin tocar aquí
assert.strictEqual((app.match(/navigator\.mediaSession\.metadata =/g) || []).length >= 1, true);

// Paridad ca/es: ninguna clave sin pareja y las nuevas en los dos
global.localStorage = { getItem: () => null, setItem: () => {} };
global.document = { documentElement: {}, querySelectorAll: () => [] };
const { TEXTOS } = await import('../js/i18n.js');
const compta = {};
Object.keys(TEXTOS.es).forEach(c => compta[c] = (compta[c] || 0) + 1);
Object.keys(TEXTOS.ca).forEach(c => compta[c] = (compta[c] || 0) + 1);
const sense = Object.keys(compta).filter(c => compta[c] !== 2);
assert.deepStrictEqual(sense, [], 'claus sense parella: ' + sense.join(','));
['perfil.album', 'ayuda.album', 'perfil.explicitas', 'ayuda.explicitas',
 'perfil.silencioFinal', 'ayuda.silencioFinal', 'perfil.mini', 'ayuda.mini',
 'mini.poner', 'mini.quitar', 'voz.titulo', 'voz.ayuda', 'voz.puesta',
 'voz.quitada', 'temas.n.aeri', 'temas.p.aeri', 'aeri.guardado']
  .forEach(c => assert.strictEqual(compta[c], 2, c + ' en ca i es'));
// Cada data-i18n nuevo del index existe en los dos idiomas
['perfil.album', 'perfil.explicitas', 'perfil.silencioFinal', 'perfil.mini',
 'voz.titulo', 'voz.ayuda'].forEach(c => {
  assert(idx.includes('data-i18n="' + c + '"'), c + ' usado');
  assert(TEXTOS.es[c] && TEXTOS.ca[c], c + ' traducido');
});
console.log('aeri cliente + paritat ca/es OK');
})().catch(e => { console.error(e); process.exit(1); });
