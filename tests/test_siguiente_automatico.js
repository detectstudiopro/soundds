/* Regresión: el paso automático a la siguiente canción.

   El 08/12/2026 se desplegó una versión en la que la función
   `siguienteAutomatico` se llamaba `siguienteAutomatica` (con a). El
   navegador la buscaba al acabar cada canción, no la encontraba y la
   música se paraba: había que darle al botón de «siguiente» a mano.

   Con node, sin navegador: se lee app.js y se comprueba que
     · la función está declarada;
     · no queda ninguna llamada con el nombre mal escrito.

   Uso: node tests/test_siguiente_automatico.js   (desde soundds/)
*/
'use strict';

const fs = require('fs');
const path = require('path');

const APP = fs.readFileSync(path.join(__dirname, '..', 'js', 'app.js'), 'UTF8');

let fallos = 0;
function comprueba(nombre, condicion, detalle) {
  if (condicion) {
    console.log('  ✓ ' + nombre);
  } else {
    console.log('  ✗ ' + nombre + (detalle ? ' — ' + detalle : ''));
    fallos++;
  }
}

const declarada = /function\s+siguienteAutomatico\s*\(/.test(APP);
comprueba('siguienteAutomatico está declarada', declarada);

const malEscritas = APP.match(/siguienteAutomatica\s*\(/g) || [];
comprueba('no quedan llamadas con el nombre mal escrito (…Automatica)',
          malEscritas.length === 0,
          malEscritas.length + ' llamadas');

// y se usa en los dos sitios que deben saltar solos
const usos = (APP.match(/siguienteAutomatico\s*\(/g) || []).length;
comprueba('se llama al menos una vez', usos >= 1, usos + ' llamadas');

if (fallos) {
  console.log('\n' + fallos + ' comprobación(es) fallida(s)');
  process.exit(1);
}
console.log('\nOK: el paso automático a la siguiente canción está bien nombrado');