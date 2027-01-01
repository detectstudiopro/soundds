/* Prueba del automix (js/app.js): que las canciones se fundan al final.

   Sin navegador: se evalúa el módulo con dobles de los dos elementos de
   audio y se comprueba la máquina de estados:
     · con tiempo por delante NO carga el puente;
     · al final carga la siguiente en silencio;
     · el cruce baja la que suena y sube el puente;
     · si el puente falla, no rompe nada;
     · no puede dejar la app sin sonido.

   Uso: node tests/test_automix.js   (desde soundds/)
*/
'use strict';

const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'UTF-8');

const INICIO = APP.indexOf('/* ================= AUTOMIX');
/* El módulo acaba donde empieza el siguiente. */
/* El corte acaba donde acaba el módulo de verdad. Antes se buscaba el
   comentario del módulo siguiente, pero entre medias se han ido metiendo
   módulos nuevos y el corte se tragaba tres: de ahí el syntax error. */
/* El corte llega hasta el siguiente módulo grande. Antes se buscaba un
   comentario que ya no existe y el corte se tragaba tres módulos enteros
   (syntax error), o se quedaba corto y faltaba automixPreparar(). */
/* El corte llega hasta el final de la función automixPreparar: es lo
   último del módulo. Ni un comentario suelto (se queda corto y falta la
   función) ni el módulo siguiente entero (se traga código que hace falta en
   el navegador y revienta). */
let FIN = -1;
{
  const ini = APP.indexOf('/* ================= AUTOMIX');
  const cands = [
    APP.indexOf('/* ================= INVITACIONES'),
    APP.indexOf('/* Al abrir la Configuración, el desplegable muestra lo que hay guardado. */'),
    APP.indexOf('/* ================= PEGAR UN ENLACE')
  ].filter(k => k > ini);
  if (cands.length) {
    FIN = Math.min.apply(null, cands);
  }
}
if (FIN < 0) {
  throw new Error('no encuentro donde acaba el modulo automix en js/app.js');
}

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

console.log('automix (funde una canción con la siguiente):');
if (INICIO < 0 || FIN < 0) {
  console.log('  FALLA no encuentro el módulo en js/app.js');
  process.exit(1);
}

const mod = APP.slice(INICIO, FIN);

/* Todo dentro del mismo ámbito que el módulo: las funciones viven ahí. */
const prueba = `
;(async function(){
  var fallos = 0;
  function ok(n, c, x) { if (!c) fallos++; console.log((c ? '  OK  ' : '  FALLA ') + n + (x && !c ? ' -> ' + x : '')); }

  function montar(o) {
    o = o || {};
    audio.duration = o.duracion || 100;
    audio.currentTime = o.transcurrido || 0;
    audio.paused = !!o.pausado;
    audio.volume = 1;
    puente.volume = 0; puente.currentTime = 0; puente.src = '';
    puente.play = function(){ return o.fallaPuente ? Promise.reject(new Error('no')) : Promise.resolve(); };
    /* 5.0.24: apagado por defecto; la prueba lo enciende a mano, como
       quien lo elige en Configuración. */
    AUTOMIX.activo = true; AUTOMIX.segundos = 3;
    AUTOMIX.cruzando = false; AUTOMIX.rampa = null; AUTOMIX.preparado = null;
    AUTOMIX.puente = puente;
    __sigref.siguiente = (o.siguiente === false) ? null
                        : (o.siguiente || { id: 7, titulo: 'Siete' });
    return { audio: audio, puente: puente };
  }

  /* 1) con tiempo por delante, no toca el puente */
  var m = montar({duracion: 100, transcurrido: 10});
  await automixPreparar();
  ok('con tiempo por delante no carga el puente', m.puente.src === '', m.puente.src);
  ok('el sonido no se ha tocado', m.audio.volume === 1);

  /* 2) al final, carga la siguiente en silencio */
  m = montar({duracion: 100, transcurrido: 98});
  await automixPreparar();
  ok('al final carga la siguiente', m.puente.src === '/musica/7', m.puente.src);
  ok('el puente empieza en silencio', m.puente.volume === 0);

  /* 3) el cruce baja una y sube el otro */
  reloj.t = 0; rafbox.f = null;
  automixCruzar();
  ok('el cruce empieza marcado', AUTOMIX.cruzando === true);
  reloj.t = 1500;                      /* la mitad del cruce */
  if (rafbox.f) { var paso1 = rafbox.f; rafbox.f = null; paso1(); }
  ok('a la mitad, la que suena ha bajado', m.audio.volume < 1, String(m.audio.volume));
  ok('a la mitad, el puente ha subido', m.puente.volume > 0, String(m.puente.volume));
  reloj.t = 9999;                       /* cruce terminado */
  for (var i = 0; i < 5 && rafbox.f; i++) {
    var f2 = rafbox.f; rafbox.f = null; reloj.t += 1000; f2();
  }
  ok('al terminar el cruce, el puente se para', AUTOMIX.preparado === null);
  ok('el volumen del principal vuelve a 1', m.audio.volume === 1, String(m.audio.volume));

  /* 4) si el puente falla, no rompe nada */
  m = montar({duracion: 100, transcurrido: 98, fallaPuente: true});
  await automixPreparar();
  ok('si el puente falla, se sigue sin el', AUTOMIX.preparado === null);
  ok('y el sonido principal no se toca', m.audio.volume === 1);

  /* 5) sin canción siguiente, no hace nada raro */
  m = montar({duracion: 100, transcurrido: 98, siguiente: false});
  await automixPreparar();
  ok('sin cancion siguiente no carga nada', m.puente.src === '');

  console.log(fallos === 0 ? ' -> todo en verde' : ' -> ' + fallos + ' fallos');
  process.exit(fallos === 0 ? 0 : 1);
})();`;

const __sigref = { siguiente: { id: 7, titulo: 'Siete' } };
const reloj = { t: 0 };
const rafbox = { f: null };
const audio = {
  duration: 100, currentTime: 0, paused: false, volume: 1,
  addEventListener: () => {}
};
const puente = {
  volume: 0, currentTime: 0, src: '', play: () => Promise.resolve(),
  pause: () => {}, removeAttribute: () => {}, load: () => {}, preload: ''
};

/* Cualquier id da un objeto válido: si devolviera null, el código que se
   ejecuta al cargar (diálogos, menús) petaría y la prueba no serviría. */
function cajaPara(id) {
  return { id: id, innerHTML: '', value: '', hidden: false, dataset: {},
           style: {}, classList: { toggle: () => {}, add: () => {}, remove: () => {} },
           addEventListener: () => {}, querySelectorAll: () => [],
           removeAttribute: () => {}, load: () => {}, play: () => {},
           pause: () => {}, getBoundingClientRect: () => ({ left: 0, width: 0 }) };
}

new Function(
  '$', 'audio', 'puente', 'urlAudio', 'siguienteFicha', '__sigref',
  'reloj', 'rafbox', 'performance', 'requestAnimationFrame',
  'cancelAnimationFrame', 'volPoner', 'navigator', 'publicarMediaSession',
  'cancionSonando', 'sonandoAhora', 'modoMix', 'bpmDe',
  'var __raf = null;\n' + mod + prueba)
  ((id) => id === 'audio-puente' ? puente : cajaPara(id),
   audio, puente,
   (c) => '/musica/' + (c && c.id ? c.id : 'x'),
   () => __sigref.siguiente,
   __sigref, reloj, rafbox,
   { now: () => reloj.t },
   (f) => { rafbox.f = f; },
   () => {},
   (v) => { audio.volume = v; },
   { userAgent: 'Android', mediaSession: { setActionHandler: () => {} } },
   () => {}, () => ({ id: 1 }), { id: 1 }, false, () => 0);