/* Prueba REAL de los controles extra de la notificación (js/app.js + sw.js).

   Los botones de una notificación solo funcionan si la crea el service
   worker: desde la página no hay quién los reciba. Aquí se comprueba:

     1) que el service worker sabe mostrar la notificación con tres acciones;
     2) que al pulsarlas, la acción viaja a la ventana abierta;
     3) que la página responde a esas acciones (favorito, DJ, siguiente);
     4) que NADA de esto se activa si la persona no lo ha pedido: por omisión
        no se pide permiso ni se muestra nada.

   Uso: node tests/test_notif_controles.js   (desde la raíz de soundds/) */
'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
const SW = fs.readFileSync(path.join(BASE, 'sw.js'), 'utf8');
const INDEX = fs.readFileSync(path.join(BASE, 'index.html'), 'utf8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* ---------- 1) el service worker ---------- */
console.log('service worker:');
comprueba('escucha mensajes', /addEventListener\('message'/.test(SW));
comprueba('muestra la notificación', /showNotification\(/.test(SW));
comprueba('con tres acciones',
  /\{ action: 'favorito'/.test(SW) && /\{ action: 'dj'/.test(SW)
  && /\{ action: 'siguiente'/.test(SW));
comprueba('con una sola etiqueta (no se apilan)',
  /tag: NOTIF_TAG/.test(SW));
comprueba('silenciosa (no pita cada cambio de canción)',
  /silent: true/.test(SW));
comprueba('sabe quitarla', /notificacion-quitar/.test(SW));
comprueba('y recoger el clic en un botón',
  /addEventListener\('notificationclick'/.test(SW));
comprueba('devolviendo la acción a la ventana abierta',
  /postMessage\(\{ tipo: 'notificacion-accion'/.test(SW));
comprueba('si no hay ventana, abre la app',
  /openWindow\('\.\/(index\.html)?'\)/.test(SW));

/* ---------- 2) el ajuste en Configuración ---------- */
console.log('ajuste:');
comprueba('está el desplegable', /id="perfil-notif"/.test(INDEX));
comprueba('por omisión está en «No»',
  /<option value="0"[^>]*data-i18n="comun\.no"/.test(INDEX)
  || /id="perfil-notif"[\s\S]{0,200}?value="0"[\s\S]{0,80}?<option value="1"/
       .test(INDEX));
comprueba('explica para qué sirve', /ayuda\.notifAyuda/.test(INDEX));
comprueba('se guarda en la cuenta', /'\/api\/preferencias'/.test(APP));

/* ---------- 3) la página: solo si la persona lo pide ---------- */
console.log('la página:');
comprueba('hay función que dice si está activada',
  /function notifActivada\(/.test(APP));
comprueba('solo se activa con el ajuste en «Sí»',
  /usuario\.pref\.notif === '1'/.test(APP));
comprueba('el permiso se pide al activarlo, no antes',
  /async function notifPedirPermiso\(/.test(APP));
comprueba('si no hay permiso, se avisa y se deja en «No»',
  /notif\.sinPermiso/.test(APP));
comprueba('la notificación la manda el worker',
  /postMessage\(\{[\s\S]{0,200}tipo: 'notificacion-mostrar'/.test(APP));
comprueba('al cerrar sesión se quita', /vigiaParar\(\);\s*\n\s*notifQuitar\(\);/.test(APP));

/* ---------- 4) las acciones que responde la aplicación ---------- */
const lineas = APP.split('\n');
function trozo(desde, hasta) {
  const i = lineas.findIndex(l => l.includes(desde));
  const j = lineas.findIndex(l => l.includes(hasta));
  comprueba('se encuentra el receptor de acciones', i >= 0 && j > i);
  return i < 0 ? '' : lineas.slice(i, j).join('\n');
}
/* El receptor es un bloque «if (d.tipo …) { … }»: se lee desde la línea del
   mensaje hasta el cierre del bloque que registra el escuchador. */
const iRecep = lineas.findIndex(l => l.includes("if (d.tipo !== 'notificacion-accion') return;"));
let finRecep = iRecep;
while (finRecep < lineas.length && lineas[finRecep].trim() !== '});') finRecep++;
comprueba('se encuentra el receptor de acciones', iRecep >= 0 && finRecep > iRecep);
const receptor = iRecep < 0 ? '' : lineas.slice(iRecep, finRecep).join('\n');
comprueba('«favorito» marca la que suena',
  /accion === 'favorito'/.test(receptor) && /marcarFavorito\(/.test(receptor));
comprueba('«siguiente» pasa de canción', /accion === 'siguiente'/.test(receptor));
comprueba('«DJ» arma la cola', /accion === 'dj'/.test(receptor)
  && /\$\('esc-dj-energia'\)\.click\(\)/.test(receptor));
/* el favorito es la misma función que usa el corazón: no puede haber dos */
comprueba('el favorito es la misma función que el corazón (una sola)',
  APP.split('function marcarFavorito(').length - 1 === 1);
comprueba('el corazón de la pantalla la usa también',
  /\$\('esc-fav'\)\.onclick = \(\) => \{[\s\S]{0,200}marcarFavorito\(/.test(APP));

console.log('\n' + (fallos ? 'FALLOS: ' + fallos : 'todo en verde'));
process.exit(fallos ? 1 : 0);