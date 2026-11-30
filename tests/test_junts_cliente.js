/* Prueba del módulo «Amb els teus» de js/app.js (escuchar juntos).

   No abre navegador: evalúa el módulo con unos dobles de lo que la app le da
   (el reproductor, la biblioteca, el usuario) y comprueba lo que importa:

     · que al cargarse no rompa nada (es un módulo más de app.js);
     · que un invitado se ajuste a donde está el anfitrión;
     · que pause cuando el anfitrión pausa;
     · que sin sala no haga nada.

   Uso: node tests/test_junts_cliente.js   (desde soundds/)
*/
'use strict';

const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');

const INICIO = APP.indexOf('/* ================= AMB ELS TEUS');
/* El módulo acaba donde empieza el siguiente (la ola). */
const FIN = APP.indexOf('/* ================= LA OLA EN LA BARRA');
if (FIN < 0) {
  FIN = APP.indexOf('/* Al abrir la Configuración, el desplegable muestra lo que hay guardado. */');
}

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

if (INICIO < 0 || FIN < 0) {
  console.log('  FALLA no encuentro el módulo «Amb els teus» en js/app.js');
  process.exit(1);
}

const modulo = APP.slice(INICIO, FIN);
console.log('módulo «Amb els teus» (escuchar juntos):');
comprueba('el módulo está en app.js', true, modulo.split('\n').length + ' líneas');

/* Los dobles: lo mínimo para que el módulo corra. Los sitios donde el módulo
   deja rastro se guardan en `global`, que es lo único que comparten. */
const dobles = {
  $: () => null,                              // no hay HTML: nada que pintar
  document: { addEventListener: () => {} },
  aviso: () => {},
  t: (k) => k,
  usuario: { id: 1, usuario: 'yo' },
  audio: { currentTime: 10, paused: false, duration: 100 },
  player: { state: 'PLAYING',
            seekTo: (s) => { global.__seek = s; },
            resume: () => Promise.resolve(),
            pause: () => {} },
  biblioteca: [{ id: 5, titulo: 'Cinco', artista: 'Yo',
                 album: 'Nosotros', portada: 'img/cinco.jpg' }],
  cancionSonando: () => ({ id: 5, titulo: 'Cinco' }),
  sonarFicha: async (c, o) => { global.__sonada = c.id; },
  pausarYGuardar: () => { global.__pausada = true; },
  fetch: () => Promise.resolve({ json: () => Promise.resolve({ ok: true }) }),
  API: '',
};
global.__seek = null;
global.__pausada = false;
global.__sonada = null;

/* Las comprobaciones van DENTRO del mismo ámbito que el módulo. */
const conPrueba = modulo + `
;(function(){
  var fallos = 0;
  function ok(n, c) { console.log((c ? '  OK  ' : '  FALLA ') + n); if (!c) fallos++; }
  ok('sin sala no hace nada', juntsActivo() === false);
  ok('pintar sin etiqueta no revienta', (juntsPintar(), true));
  audio.currentTime = 10;
  return juntsAjustar({cancion: 5, segundos: 30, sonando: true}).then(function(){
    ok('corrige el desvio hasta donde esta el anfitrion', __seek === 30);
    cancionSonando = function(){ return { id: 5, titulo: 'Cinco' }; };
    __pausada = false;
    return juntsAjustar({cancion: 5, segundos: 30, sonando: false});
  }).then(function(){
    ok('pausa cuando pausa el anfitrion', __pausada === true);
    audio.currentTime = 5;
    return juntsAjustar({cancion: 5, segundos: 30, sonando: true});
  }).then(function(){
    ok('sigue cuando el anfitrion sigue', __seek === 30);
    process.exit(fallos === 0 ? 0 : 1);
  });
})();`;

new Function('$', 'document', 'window', 'requestAnimationFrame',
             'cancelAnimationFrame', 'getComputedStyle', 'aviso', 't',
             'usuario', 'audio', 'player', 'biblioteca', 'cancionSonando',
             'sonarFicha', 'pausarYGuardar', 'fetch', 'API', conPrueba)
  (dobles.$, dobles.document, dobles.window, dobles.requestAnimationFrame,
   dobles.cancelAnimationFrame, dobles.getComputedStyle, dobles.aviso, dobles.t,
   dobles.usuario, dobles.audio, dobles.player, dobles.biblioteca,
   dobles.cancionSonando, dobles.sonarFicha, dobles.pausarYGuardar,
   dobles.fetch, dobles.API);