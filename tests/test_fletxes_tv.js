// Fletxes del comandament a tots els jocs TV (webOS, Albert 24/12/2026:
// sense ratolí no sabia passar d'opció, molt lent).
// Prova real headless: A1→A2→B2→B1→A1, keyCode 39/40 igual, blur→A1,
// Enter clica A1. Aquí el contracte estàtic.
const fs = require('fs'), assert = require('assert');
const tv = fs.readFileSync('tv.html', 'utf8');
const js = fs.readFileSync('tv.js', 'utf8');

assert(js.includes('function focoMoverDireccion(dir)'), 'moviment espacial 2D');
assert(js.includes("$$('#juego-tv button')"), 'tots els botons de tots els jocs');
assert(js.includes('CODIS_FLETXA = { 37: \'left\', 38: \'up\', 39: \'right\', 40: \'down\' }'),
  'keyCode webOS/FireTV');
assert(js.includes("e.key === 'Enter' || e.key === 'OK'"), 'OK tria');
assert(js.includes('actiu.click()'), 'OK clica el focus');
assert(js.includes('if (!actual) { lista[0].focus(); return; }'),
  'sense focus, la primera fletxa el posa');
assert(js.includes('}, true);'), 'captura abans que la navegació de la tele');
assert(js.includes('secundari * 4'), 'esquerra/dreta es queda a la fila');
assert(tv.includes('#juego-tv button:focus, #juego-tv button:focus-visible'),
  'focus ben visible :focus webOS');
assert(tv.includes('transform: scale(1.04)'), 'focus amb escala');
console.log('fletxes TV ok');
