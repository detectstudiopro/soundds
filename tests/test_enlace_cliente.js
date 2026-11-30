/* Prueba del cliente de «pegar un enlace» (js/app.js).

   Sin navegador: se evalúa el módulo con dobles del DOM y se comprueba que
   las alternativas avanzan cuando dices «no es esta» y que elegir una la
   reproduce.

   Uso: node tests/test_enlace_cliente.js   (desde soundds/)
*/
'use strict';

const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');

const INICIO = APP.indexOf('/* ================= PEGAR UN ENLACE');
/* El corte acaba donde empieza el módulo siguiente. Antes se llegaba hasta
   un comentario lejano y el corte se tragaba medio app.js (con módulos
   nuevos que se ejecutan al cargar y petaban sin navegador). */
let FIN = APP.indexOf('/* ================= RECONOCER');
if (FIN < 0) { FIN = APP.indexOf('/* ================= INVITACIONES'); }
if (FIN < 0) { FIN = APP.indexOf('/* ================= DORMIR'); }
if (FIN < 0) { FIN = APP.indexOf('/* Al abrir la Configuración, el desplegable muestra lo que hay guardado. */'); }
if (FIN < INICIO) { FIN = APP.indexOf('/* Al abrir la Configuración, el desplegable muestra lo que hay guardado. */'); }

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

console.log('pegar un enlace (elegir entre alternativas):');
if (INICIO < 0 || FIN < 0) {
  console.log('  FALLA no encuentro el módulo en js/app.js');
  process.exit(1);
}

const mod = APP.slice(INICIO, FIN);

/* Dobles del DOM: una caja que guarda lo que se le escribe. */
function cajaDom() {
  const cajas = {};
  const mk = (id) => ({
    id: id, innerHTML: '', value: '', hidden: false, dataset: {},
    classList: { toggle: () => {}, add: () => {}, remove: () => {} },
    addEventListener: () => {},
    querySelectorAll: () => [],
    style: {}
  });
  return {
    $: (id) => (cajas[id] = cajas[id] || mk(id)),
    cajas: cajas
  };
}

const dom = cajaDom();
let sonada = null, irA_ = null;

const codigo = mod + `
;(function(){
  var fallos = 0;
  function ok(n, c, x) { if (!c) fallos++; console.log((c ? '  OK  ' : '  FALLA ') + n + (x && !c ? ' -> ' + x : '')); }

  /* Tres candidatos de mentira */
  ENLACE.cands = [{id: 1, titulo: 'Una', artista: 'Uno'},
                  {id: 2, titulo: 'Dos', artista: 'Dos'},
                  {id: 3, titulo: 'Tres', artista: 'Tres'}];
  ENLACE.indice = 0;

  enlacePintar({artista: 'Yo', titulo: 'Mi cancion'});
  var h = $('enlace-resultado').innerHTML;
  ok('enseña lo que ha leído del enlace', h.indexOf('Mi cancion') >= 0 || h.indexOf('enlace.leido') >= 0);
  ok('enseña el candidato 1 de 3', h.indexOf('Candidato 1 de 3') >= 0 || h.indexOf('enlace.candidato') >= 0);
  ok('enseña el botón de «sí, esta»', h.indexOf('Sí, esta') >= 0 || h.indexOf('enlace.esEsta') >= 0);
  ok('enseña el botón de «no es esta»', h.indexOf('No es esta') >= 0 || h.indexOf('enlace.noEsEsta') >= 0);
  ok('la lista completa tiene los tres', $('enlace-mas').innerHTML.indexOf('Dos') >= 0
     && $('enlace-mas').innerHTML.indexOf('Tres') >= 0);

  /* «No es esta» pasa al siguiente */
  var no = $('enlace-noesta');
  ok('hay botón de «no es esta»', !!no);
  if (no && no.onclick) no.onclick();
  ok('al decir «no es esta» pasa al 2', ENLACE.indice === 1, String(ENLACE.indice));
  ok('y lo enseña', $('enlace-resultado').innerHTML.indexOf('Candidato 2 de 3') >= 0 || $('enlace-resultado').innerHTML.indexOf('enlace.candidato') >= 0);

  /* Llegar al final no se pasa de ahí */
  ENLACE.indice = 2;
  var no2 = $('enlace-noesta');
  if (no2 && no2.onclick) no2.onclick();
  ok('en el último se queda', ENLACE.indice === 2, String(ENLACE.indice));

  /* «Sí, esta» reproduce la elegida */
  ENLACE.indice = 1;
  enlacePintar(null);            /* repintar: el botón mira al candidato vivo */
  var si = $('enlace-esta');
  if (si && si.onclick) si.onclick();
  ok('elegir una la manda a sonar', __sonada_box.v && __sonada_box.v.id === 2,
     __sonada_box.v ? String(__sonada_box.v.id) : 'nada');

  /* Sin candidatos: lo dice y no revienta */
  ENLACE.cands = []; ENLACE.indice = 0;
  enlacePintar(null);
  ok('sin candidatos avisa', $('enlace-resultado').innerHTML.indexOf('No encuentro') >= 0 || $('enlace-resultado').innerHTML.indexOf('enlace.sinResultados') >= 0);

  console.log(fallos === 0 ? ' -> todo en verde' : ' -> ' + fallos + ' fallos');
  process.exit(fallos === 0 ? 0 : 1);
})();`;

const TEXTO = {
  'enlace.leido': 'He leído: {artista} - {titulo}',
  'enlace.candidato': 'Candidato {n} de {total}',
  'enlace.esEsta': 'Sí, esta',
  'enlace.noEsEsta': 'No es esta',
  'enlace.otraMas': 'Ver más candidatos',
  'enlace.sinResultados': 'No encuentro esa canción en nuestras fuentes.',
  'esc.cargando': 'Cargando…'
};
const __sonada_box = { v: null };
global.__sonada_box = __sonada_box;

new Function('$', 'document', 'aviso', 't', 'usuario', 'portada', 'FALLA_CARATULA',
             'sonarFicha', 'irA', 'esc',
             '__sonada_box',
             /* Los módulos que se han ido colando en el corte (el DJ de casa,
                el temporizador…) se ejecutan al cargar y hacen falta estos
                dobles. Sin ellos la prueba peta con «window is not defined». */
             'var window = { speechSynthesis: { getVoices: function(){return [];},'
           + ' speak: function(){}, cancel: function(){} },'
           + ' matchMedia: function(){ return { matches: false }; },'
           + ' AudioContext: function(){} };\n'
           + 'var localStorage = { getItem: function(){return null;},'
           + ' setItem: function(){}, removeItem: function(){} };\n'
           + codigo)
  (dom.$,
   { addEventListener: () => {}, documentElement: {} },
   () => {},
   (k) => TEXTO[k] || k,
   { id: 1, usuario: 'yo' },
   () => 'img/x.jpg',
   '',
   (c) => { global.__sonada_box.v = c; },
   (v) => { global.__ira = v; },
   (x) => x,
   __sonada_box);