// Centrat TV (webOS/FireTV, Albert 24/12/2026: «No està centrat»).
const fs = require('fs'), assert = require('assert');
const tv = fs.readFileSync('tv.html', 'utf8');
const p3d = fs.readFileSync('tv3d.js', 'utf8');

// Res de columna asimètrica del presentador al joc.
assert(!tv.includes('padding-left: 410px'), 'fora padding-left 410');
assert(tv.includes('padding-left: clamp(240px, 18vw, 360px)') &&
       tv.includes('padding-right: clamp(240px, 18vw, 360px)'),
       'marges simètrics al joc: centrat de veritat');
// Totes les pantalles de joc comparteixen #juego-tv i amplades del contenidor.
for (const w of ['#juego-tv-ops { width: min(920px, 100%); }',
                 'width: min(980px, 100%);',
                 'width: min(880px, 100%);',
                 '#juego-tv-pista { width: min(620px, 100%);']) {
  assert(tv.includes(w), 'amplada contenidor: ' + w);
}
assert(!/width: min\((920|980|880|620)px, \d+vw\)/.test(tv), 'cap amplada vw que desplaci');
// Presentador proporcional, cap al marge sense tapar el joc centrat.
assert(tv.includes('width: min(340px, 17vw); height: min(465px, 23.25vw);'),
       'presentador proporcional');
// Sense model 3D pintat, fallback 2D visible: mai buit (webOS).
assert(tv.includes('id="presentador-foto"'), 'fallback 2D presentador');
assert(!tv.includes('#presentador.visible:not(.llest) { opacity: 0'), 'no amaga sense 3D');
assert(tv.includes('body:not(.presentador-llest) #buscador'), 'inici sense desplaçar sense model');
assert(p3d.includes("classList.add('llest')") && p3d.includes("classList.remove('llest')"),
       'tv3d marca llest només quan es veu');
// Login centrat a tota pantalla, botons apilats i centrats, ull a la cantonada.
assert(tv.includes('#login { width: 100vw;') && tv.includes('justify-content: center; padding: 24px; }'),
       'login centrat');
assert(tv.includes('width: min(480px, 100%); margin: 0 auto;'), 'formulari centrat');
assert(tv.includes('display: block; width: min(340px, 100%); margin: 12px auto 0;'),
       'botons login centrats');
assert(tv.includes('#login-ver-clave { position: absolute;'), 'ull a la cantonada');
assert(tv.includes('#login button:not(#login-ver-clave)'), 'ull fora dels botons apilats');
assert(tv.includes('#juego-tv::-webkit-scrollbar { display: none; }'), 'sense barra que desplaci el centre');
assert((tv.match(/position: fixed; inset: 0; width: 100vw;/g)||[]).length>=4, 'pantalles fixes a tota amplada');
// webOS real 25/12/2026: presentador tapava opció, rànquing tapava l'altra
// i noms «J...». Reserva de columnes a <=1400px i noms sencers.
assert(tv.includes('@media (max-width: 1400px)') &&
       tv.includes('#juego-tv { padding-left: 208px; padding-right: 252px; }'),
       'reserva columnes <=1400');
assert(tv.includes('#presentador { width: 188px; height: 258px; left: 8px; }'),
       'presentador fora opcions');
assert(tv.includes('#grup-ranking { width: 224px; right: 14px;'), 'rànquing ample');
assert(tv.includes('.grup-nom { font-weight: 800; white-space: normal; overflow-wrap: anywhere;'),
       'noms sencers, mai J...');
assert(!tv.includes('.grup-nom { font-weight: 800; white-space: nowrap'), 'sense ellipsis noms');
console.log('centrat TV ok');
