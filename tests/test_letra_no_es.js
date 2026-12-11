/* Pruebas de «NO ES ESTA LETRA» (2.2.28, de TamPlay).

   Si la letra que llega no es la de la canción, un toque y se quita, y esa
   letra NO vuelve a buscarse en esa canción. Si se pone a mano, se retira el
   bloqueo.

   Sin navegador: se sacan las funciones de js/app.js con un localStorage y un
   DOM falsos. Se comprueba la lógica, que es lo que se puede romper.

   Uso: node tests/test_letra_no_es.js   (desde soundds/)
*/
'use strict';

const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');

const INICIO = APP.indexOf('function letraBloqueadaClave');
const FIN = APP.indexOf('function letraDesfaseEnganchar');

let fallos = 0;
function ok(n, c, x) {
  if (c) { console.log('  OK  ' + n); return; }
  fallos++;
  console.log('  FALLA ' + n + (x ? ' -> ' + x : ''));
}

if (INICIO < 0 || FIN <= INICIO) {
  console.log('  FALLA no encuentro el bloque del bloqueo en js/app.js');
  process.exit(1);
}
const BLOQUE = APP.slice(INICIO, FIN);

const PREAMBULO = `
const global__cajas = global.__cajas;
let letraLineas = null, letraPalabras = null, letraPlana = null;
global.__conTiempos = function (v) { letraPalabras = v; letraLineas = v; };
let letraMarcada = { i: -1, j: -1 };
const letraDesfase = 0;
function $(id) { return global.__cajas[id] || null; }
function t(k) { return global.__t[k] || k; }
function esc(s) { return s; }
function aviso(m) { global.__avisos.push(m); }
const localStorage = global.__guardado;
function letraDesfasePintar() {}
function cancionSonando() { return global.__cancion; }
const audio = { currentTime: 0 };
`;

/* Las funciones del bloque salen tal cual de app.js. */
const CODIGO = BLOQUE + `
;(function () {
  let fallos = 0;
  function ok(n, c, x) {
    if (c) { global.__escribir("  OK  " + n); return; }
    fallos++;
    global.__escribir("FALLA " + n + (x ? " -> " + x : ""));
  }
  const cajas = global.__cajas;

  /* sin canción no pasa nada */
  letraNoEsEsta(null);
  ok('sin cancion no revienta', true);

  /* bloquear */
  letraNoEsEsta({ id: 'c1' });
  ok('se guarda el bloqueo', global.__guardado.getItem('soundds.letraNo.c1') === '1');
  ok('esta bloqueada', letraEstaBloqueada({ id: 'c1' }) === true);

  /* otra canción, no bloqueada */
  ok('otra cancion no esta bloqueada', letraEstaBloqueada({ id: 'c2' }) === false);

  /* desbloquear */
  letraDesbloquear({ id: 'c1' });
  ok('al desbloquear se borra', letraEstaBloqueada({ id: 'c1' }) === false);

  /* el botón solo se ve con letra con tiempos */
  letraNoEsPintar();
  ok('sin letra el boton esta oculto', cajas['letra-no-es'].hidden === true);
  global.__conTiempos([{ t: 0, texto: 'a', palabras: [] }]);
  letraNoEsPintar();
  ok('con letra el boton se ve', cajas['letra-no-es'].hidden === false);

  global.__fallos = fallos;
})();`;

/* las cajas que tocan */
function Mundo() {
  return {
    cajas: {
      'esc-letra': {},
      'esc-letra-nota': { textContent: '' },
      'letra-no-es': { hidden: true },
      'esc-desfase': { hidden: true },
    },
    guardado: {
      _datos: {},
      getItem(k) { return this._datos[k] === undefined ? null : this._datos[k]; },
      setItem(k, v) { this._datos[k] = String(v); },
      removeItem(k) { delete this._datos[k]; },
    },
    t: {
      'letra.quitada': 'Letra quitada',
      'letra.quitadaNota': 'La letra no volverá a buscarse.',
      'letra.quitadaAviso': 'Quitada.',
    },
    avisos: [],
    cancion: { id: 'c1', titulo: 'Tema' },
  };
}

/* correr el bloque con el mundo falso */
{
  const m = Mundo();
  let salida = '';
  global.__cajas = m.cajas;
  global.__guardado = m.guardado;
  global.__t = m.t;
  global.__avisos = m.avisos;
  global.__cancion = m.cancion;
  global.__escribir = (s) => { salida += s + '\n'; };
  global.__fallos = 0;
  new Function(PREAMBULO + CODIGO)();
  fallos += global.__fallos;
  console.log(salida.trimEnd());
}

console.log(fallos === 0
  ? ' -> todo en verde'
  : ' -> ' + fallos + ' fallos');
process.exit(fallos === 0 ? 0 : 1);