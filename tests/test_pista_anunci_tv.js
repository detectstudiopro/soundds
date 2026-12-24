// Pista Endevina l'anunci (webOS, Albert 24/12/2026): la imatge es
// perdia als segons i no es veia aclarir-se.
const fs = require('fs'), assert = require('assert');
const tv = fs.readFileSync('tv.html', 'utf8');
const js = fs.readFileSync('tv.js', 'utf8');

// Sense filter blur (pesat i invisible a webOS): mosaic canvas per passos.
assert(!js.includes("style.filter = 'blur"), 'fora blur continu');
assert(!tv.includes('juego-tv-pista-img'), 'fora img amb filter');
assert(tv.includes('id="juego-tv-pista-canvas"'), 'canvas pista');
assert(tv.includes('id="juego-tv-pista-punts"'), 'punts de pas visibles');
assert(js.includes('PISTA_PASSOS = [20, 40, 80, 160, 320, 0]'), '6 passos mosaic→nítida');
assert(js.includes('imageSmoothingEnabled = !cols'), 'mosaic sense suavitzar');
// En acabar NO s'amaga: només s'atura el rellotge i queda nítida.
assert(js.includes('nítida y QUEDA'), 'en acabar queda');
assert(!/hechos >= 1.*pistaParar/.test(js), 'cap amagar en acabar');
// En respondre es revela nítida i queda; amagar només pantalla nova/sortir/sense àudio.
assert(js.includes('function pistaRevelar(guanyats)'), 'revelar en respondre');
assert((js.match(/pistaRevelar\(/g) || []).length === 2, 'revelar cridat en respondre');
// 6: pantalla nova, sortir, sense àudio + mode sol/grup, fi de joc i final grup.
assert((js.match(/pistaParar\(\);/g) || []).length === 6, 'amagar només en canviar de pantalla');
// Ronda vella no trepitja la nova.
assert(js.includes('token !== pistaToken'), 'token anti-ronda-vella');
console.log('pista anunci TV ok');
// Punts: com més s'aclareix, menys; valor en directe ca/es.
assert(js.includes('PISTA_PUNTS = [300, 250, 200, 150, 100, 50]'), 'punts baixen per pas');
assert(js.includes("puntsAra: 'Ara: {n} punts'") && js.includes("puntsAra: 'Ahora: {n} puntos'"), 'valor directe ca/es');
assert(tv.includes('id="juego-tv-pista-valor"'), 'pastilla punts a pantalla');
assert(js.includes('valorPista !== null ? valorPista') && js.includes('aplicarPunts(delta)'), 's\'atorga el valor mostrat');
assert(js.includes('pistaResolta'), 'després de respondre, +punts guanyats');
console.log('punts pista ok');
