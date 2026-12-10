/* Cambiar de cuenta en la MISMA pestaña no puede dejar datos de la anterior.

   Incidencia del 02/12/2026, en producción: Albert creó la cuenta «eric», la
   abrió en el navegador donde él estaba dentro y la pantalla de inicio le
   enseñaba SU memoria musical (539 min hoy, 1780 esta semana, 4 días de
   racha) bajo el nombre «eric».

   No era un fallo del servidor: cada cuenta tiene su proprio historial en la
   base de datos. El fallo era del NAVEGADOR: la memoria musical, los gustos,
   la biblioteca y el historial viven en variables del módulo, y la pantalla
   de inicio las REAPROVECHA si no están vacías (`if (!xMemoria) await
   cargarMemoria()`). Al entrar la cuenta siguiente sin recargar la página,
   se quedaba con lo de la anterior.

   Aquí queda fijado que:
     1. al volver a la pantalla de acceso se vacían esas variables;
     2. al entrar con una cuenta, la app recarga ENTERA.

   Uso: node tests/test_cambio_cuenta.js   (desde la raíz de soundds/) */
'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* El cuerpo de una función, igual que en test_cassette.js. */
function cuerpo(nombre) {
  const i = APP.split('\n').findIndex(l =>
    l.startsWith('function ' + nombre + '(') ||
    l.startsWith('async function ' + nombre + '('));
  if (i < 0) return null;
  const lineas = APP.split('\n').slice(i);
  const fin = lineas.findIndex((l, k) => k > 0 && l === '}');
  return fin < 0 ? null : lineas.slice(0, fin + 1).join('\n');
}

console.log('cambio de cuenta: nada de la cuenta anterior se queda');

const acceso = cuerpo('mostrarAcceso');
comprueba('existe mostrarAcceso', !!acceso);
if (acceso) {
  comprueba('vacia la memoria musical', /xMemoria\s*=\s*null/.test(acceso));
  comprueba('vacia los gustos', /gustos\s*=\s*null/.test(acceso));
  comprueba('vacia la biblioteca', /biblioteca\s*=\s*\[\]/.test(acceso));
  comprueba('vacia los favoritos',
            /favoritos\s*=\s*new Set\(\)/.test(acceso));
  comprueba('vacia el historial', /historial\s*=\s*\[\]/.test(acceso));
}

/* El formulario de entrada: después de entrar, recarga completa. */
const iForm = APP.indexOf("$('form-entrar').onsubmit");
comprueba('existe el manejador del formulario de entrada', iForm > 0);
if (iForm > 0) {
  const login = APP.slice(iForm, iForm + 1800);
  comprueba('al entrar recarga la app ENTERA',
            /location\.reload\(\)/.test(login),
            'sin recarga, la página se queda con los datos de la otra cuenta');
}

if (fallos) {
  console.log('\nFALLAS: ' + fallos);
  process.exit(1);
}
console.log('\nOK cambiar de cuenta no deja datos de la cuenta anterior');