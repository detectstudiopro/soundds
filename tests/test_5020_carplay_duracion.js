/* 5.0.20: CarPlay enseñaba 0:40/-7:25 (total ~8:05) mientras la app
   enseñaba 0:23/4:03 para «Viva la Vida» (Albert, 30/12/2026).
   duracionSesionReal devolvía la estimación inflada de Safari;
   duracionFiable (la app) ya mandaba la ficha. Ahora la sesión usa
   la misma regla asimétrica y republica la posición al sonar. */
'use strict';
const fs = require('fs');
let fallas = 0;
const ok = (n, c) => { console.log((c ? '  ✓ ' : '  ✗ ') + n); if (!c) fallas++; };
const app = fs.readFileSync('js/app.js', 'utf8');
const i = app.indexOf('function duracionSesionReal(c)');
const fn = app.slice(i, app.indexOf('\n}\n', i) + 3);
function dur(ficha, real) {
  const audio = { duration: real };
  return new Function('audio', fn + '; return duracionSesionReal({duracion:' + ficha + '});')(audio);
}
ok('Viva: ficha 243, Safari 485 -> 243 (CarPlay = app)', dur(243, 485) === 243);
ok('audio corto real: ficha 462, audio 320 -> 320', dur(462, 320) === 320);
ok('diferencia pequeña: manda ficha', dur(243, 250) === 243);
ok('sin ficha: audio', dur(0, 200) === 200);
ok('republica posición al sonar (playing)',
   app.includes("publicarPosicionSistema();   /* posición real al sonar"));
ok('posición de sesión = posicionVisible (la de la app)',
   app.includes("typeof posicionVisible === 'function' ? posicionVisible()"));
console.log(fallas ? 'FALLAS:' + fallas : 'OK 5.0.20 CarPlay duración y posición');
process.exit(fallas ? 1 : 0);
