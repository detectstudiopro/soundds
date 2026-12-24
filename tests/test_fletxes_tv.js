// Fletxes del comandament a TOTA la TV (webOS, Albert 24/12/2026:
// primer als jocs no sabia passar d'opció sense ratolí, molt lent;
// després a la pantalla inicial el punter es veia però les fletxes no
// passaven, només funcionaven dins dels jocs).
// Prova real headless: recorregut inici→pestanyes→jocs→cercar→llistes→
// reproductor→ajustos amb tecles. Aquí el contracte estàtic.
const fs = require('fs'), assert = require('assert');
const tv = fs.readFileSync('tv.html', 'utf8');
const js = fs.readFileSync('tv.js', 'utf8');

assert(js.includes('function focoMoverDireccion(dir)'), 'moviment espacial 2D');
assert(js.includes('function focoAmbito()'), 'àmbit per pantalla oberta');
for (const capa of ['#login', '#juego-tv', '#karaoke-elegir', '#karaoke-tv',
                    '#reproduciendo', '#app']) {
  assert(js.includes("'" + capa + "'") || js.includes(capa + ' button'),
    'fletxes a ' + capa);
}
assert(js.includes("volta: sel === '#juego-tv'"),
  'volta només als jocs, no a les llistes llargues');
assert(js.includes('CODIS_FLETXA = { 37: \'left\', 38: \'up\', 39: \'right\', 40: \'down\' }'),
  'keyCode webOS/FireTV');
assert(js.includes("e.key === 'Enter' || e.key === 'OK'"), 'OK tria');
assert(js.includes('actiu.click()'), 'OK clica el focus');
assert(js.includes('focoPosar(focoPrimer(lista))'),
  'sense focus, la primera fletxa el posa');
assert(js.includes("'#hero-jugar'"), 'sense focus a l\'inici: botó gran');
assert(js.includes('}, true);'), 'captura abans que la navegació de la tele');
assert(js.includes('secundari * 4'), 'esquerra/dreta es queda a la fila');
assert(js.includes("actiu.tagName === 'INPUT'"),
  'en camps de text, esquerra/dreta mouen el cursor');
assert(js.includes('scrollIntoView'), 'el focus es porta a la vista');
assert(tv.includes('#app button:focus, #app button:focus-visible'),
  'focus ben visible a tota la TV :focus webOS');
assert(tv.includes('#juego-tv button:focus, #juego-tv button:focus-visible'),
  'focus ben visible als jocs');
assert(tv.includes('transform: scale(1.04)'), 'focus amb escala als jocs');
assert(js.includes("document.addEventListener('keyup'"), 'keyup de reserva webOS');
assert(js.includes('teclesVistes'), 'dedupe keydown/keyup');
assert(js.includes('cursorStateChange'), 'canvi punter a 5-way webOS');
assert(js.includes('function focoInicialAutomatic()'), 'focus inicial automàtic');
assert(js.includes('elementFromPoint(punterX, punterY)'),
  'el punter quiet no roba el focus');
assert(js.includes("document.addEventListener('mousemove'"),
  'punter que es mou acorda el focus');
assert(tv.includes('id="sonando-abrir" role="button" tabindex="0"'),
  'mini-reproductor focusable amb fletxes');
console.log('fletxes TV ok');
