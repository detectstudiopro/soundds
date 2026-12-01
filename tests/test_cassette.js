/* El modo cassette tiene que HACER algo (30/11/2026).
 *
   Albert: «cassette, debe hacer algo? xq solo se ve la imagen de un cassette
   pero no hace nada de nada, así es inútil». Tenía razón, y eran dos fallos
   encadenados:

     1. el manejador del modo vivía en `$('esc-cinta').onclick`, pero la línea
        general de las pestañas (`document.querySelectorAll('.esc-modos
        button')`) se ejecuta DESPUÉS y lo PISA: tocar «Cassette» cambiaba de
        panel y no arrancaba nada;
     2. la aguja del VU leía `window.analizarNivel`, una función que no existe
        en ningún sitio, así que ni siquiera con la animación en marcha la
        aguja se habría movido.

   Este test extrae el código real de js/app.js y comprueba que los dos fallos
   no vuelvan.

   Uso: node tests/test_cassette.js   (desde la raíz de soundds/) */
'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
const INDEX = fs.readFileSync(path.join(BASE, 'index.html'), 'utf8');
const CSS = fs.readFileSync(path.join(BASE, 'css', 'acceso.css'), 'utf8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* El cuerpo de una función, desde su declaración hasta la llave de cierre
   que está en la columna 0 (así están escritas todas en app.js). */
function cuerpo(nombre) {
  const i = APP.split('\n').findIndex(l =>
    l.startsWith('function ' + nombre + '(') ||
    l.startsWith('async function ' + nombre + '('));
  if (i < 0) return null;
  const lineas = APP.split('\n').slice(i);
  const fin = lineas.findIndex((l, k) => k > 0 && l === '}');
  return fin < 0 ? null : lineas.slice(0, fin + 1).join('\n');
}

console.log('cassette: quién lo enciende');
const cambio = cuerpo('cambiarModoEscucha');
comprueba('existe cambiarModoEscucha', !!cambio);
if (cambio) {
  comprueba('arranca el cassette al entrar en el modo',
    /m === 'cinta'\) cintaArrancar\(\)/.test(cambio), cambio.slice(0, 400));
  comprueba('lo para al salir del modo',
    /else cintaParar\(\)/.test(cambio));
}

console.log('cassette: nadie pisa su manejador');
/* `#esc-cinta` está en la fila de pestañas: cualquier onclick que se le ponga
   a mano lo sustituye la línea general de `.esc-modos button`. */
const enModos = /<nav[^>]*class="esc-modos[^"]*"[^>]*>([\s\S]*?)<\/nav>/.exec(INDEX);
comprueba('la fila .esc-modos existe en el HTML', !!enModos);
if (enModos) comprueba('#esc-cinta está DENTRO de .esc-modos (por eso su onclick se pisaba)',
  /id="esc-cinta"/.test(enModos[1]));
comprueba('ya no queda un onclick suelto de esc-cinta',
  !/\$\('esc-cinta'\)\.onclick/.test(APP),
  "sigue habiendo $('esc-cinta').onclick en app.js");

console.log('cassette: la aguja se mueve de verdad');
const arrancar = cuerpo('cintaArrancar');
comprueba('existe cintaArrancar', !!arrancar);
if (arrancar) {
  comprueba('mide el sonido con olaAmplitud()',
    /olaAmplitud\(\)/.test(arrancar));
  comprueba('NO lee window.analizarNivel (no existe en ningún sitio)',
    !/ol\.\s*analizarNivel|analizarNivel\s*[?=:]/.test(arrancar));
  comprueba('rota la AGUJA y no la caja del VU',
    /cinta-vu \.cinta-aguja/.test(arrancar));
}
comprueba('se ha quitado el envoltorio muerto de window.analizarNivel',
  !/ol\.\s*analizarNivel\s*=/.test(APP));

console.log('cassette: se apaga al cerrar la pantalla');
const cerrar = cuerpo('cerrarEscucha');
comprueba('existe cerrarEscucha', !!cerrar);
if (cerrar) comprueba('cierra con cintaParar()', /cintaParar\(\)/.test(cerrar));

console.log('cassette: el CSS deja mover la aguja');
comprueba('la aguja tiene transform-origin en la base',
  /\.cinta-aguja \{[^}]*transform-origin: 50% 100%/.test(CSS.replace(/\n\s*/g, ' ')) ||
  /transform-origin: 50% 100%/.test(CSS));

if (fallos) {
  console.log('\nFALLAS: ' + fallos);
  process.exit(1);
}
console.log('\nOK el cassette arranca, se mueve y se para');
