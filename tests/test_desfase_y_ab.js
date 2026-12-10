/* Pruebas de dos mejoras del reproductor (2.2.16):

   1. El DESFASE de la letra: cuando el LRC llega tarde o pronto, se ajusta en
      vivo, de medio segundo en medio segundo, y se recuerda por canción.
   2. Repetir un TROZO (A-B): marcas dónde empieza y dónde acaba, y la
      canción da vueltas a ese trozo.

   Sin navegador: se sacan las funciones de js/app.js y se les da un audio y
   un DOM falsos. Se comprueba la lógica, que es lo que se puede romper.

   Uso: node tests/test_desfase_y_ab.js   (desde soundds/)
*/
'use strict';

const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');

/* ---- los trozos de app.js que queremos probar ---- */
const INI_DES = APP.indexOf('let letraDesfase = 0;');
const FIN_DES = APP.indexOf('let audioCtx = null, analizador = null, freq = null, rafEsc = 0;');
const INI_AB = APP.indexOf('let abA = null, abB = null, abRepitiendo = false;');
const MARCA_AB = "audio.addEventListener('timeupdate', abComprobar);";
const FIN_AB = APP.indexOf(MARCA_AB);

if (INI_DES < 0 || FIN_DES <= INI_DES) {
  console.log('  FALLA no encuentro el bloque del desfase en js/app.js');
  process.exit(1);
}
if (INI_AB < 0 || FIN_AB <= INI_AB) {
  console.log('  FALLA no encuentro el bloque del A-B en js/app.js');
  process.exit(1);
}
const bloqueDesfase = APP.slice(INI_DES, FIN_DES);
const bloqueAB = APP.slice(INI_AB, FIN_AB + MARCA_AB.length);

/* ---- el mundo falso que se le da al código de la app ----
   `letraLineas` la declara app.js ANTES de este trozo, así que aquí hace
   falta. `letraMarcarPalabra` la llama el desfase al moverse: se apunta
   cuántas veces se la llama para comprobar que la letra se repinta. */
const PREAMBULO = [
  'let letraLineas = null;',
  'const audio = global.__audio;',
  'function $(id) { const c = global.__cajas[id]; return c || null; }',
  'function t(k, p) { return global.__t(k, p); }',
  'function aviso(m) { global.__avisos.push(m); }',
  'const localStorage = global.__guardado;',
  'function letraMarcarPalabra() { global.__vecesMarcadas++; }',
  ''
].join('\n');

/* Las cajas del DOM que tocan estos dos bloques. */
function Mundo() {
  const almacen = {};
  const avisos = [];
  const audio = {
    currentTime: 100,
    duration: 200,
    _oyentes: {},
    addEventListener(ev, fn) { (this._oyentes[ev] = this._oyentes[ev] || []).push(fn); },
    dispara(ev) { (this._oyentes[ev] || []).forEach(f => f()); }
  };
  return {
    audio: audio,
    cajas: {
      'esc-desfase': { hidden: true, textContent: '' },
      'esc-desfase-valor': { textContent: '' },
      'esc-desfase-menos': {},
      'esc-desfase-mas': {},
      'esc-ab': { hidden: true },
      'esc-ab-a': { textContent: '' },
      'esc-ab-b': { textContent: '', disabled: true },
      'esc-ab-repetir': { textContent: '', disabled: true },
      'esc-ab-quitar': { hidden: true },
      'esc-ab-estado': { textContent: '' }
    },
    avisos: avisos,
    guardado: {
      getItem: (k) => (k in almacen ? almacen[k] : null),
      setItem: (k, v) => { almacen[k] = String(v); },
      almacen: almacen
    },
    t: (k, p) => {
      const tabla = {
        'ab.marcarA': 'Marcar A (donde empieza)',
        'ab.marcarAOtra': 'Marcar A otra vez (ahora en {s})',
        'ab.marcarB': 'Marcar B (donde acaba)',
        'ab.repetir': 'Repetir el trozo',
        'ab.repitiendo': 'Repitiendo…',
        'ab.quitar': 'Quitar',
        'ab.trozo': 'Trozo: {a} → {b}',
        'ab.trozoCorto': 'El trozo es demasiado corto.',
        'ab.avisando': 'Se repite de {a} a {b}.',
        'letra.desfaseTarde': 'La letra se marca {s} s tarde.',
        'letra.desfaseTemprano': 'La letra se marca {s} s pronto.',
        'letra.desfaseCero': 'Desfase a cero.'
      };
      let v = tabla[k] || k;
      if (p) {
        Object.keys(p).forEach(c => {
          v = v.split('{' + c + '}').join(String(p[c]));
        });
      }
      return v;
    }
  };
}

/* Corre un trozo de la app. Devuelve {texto, fallos, mundo}.

   OJO AL ORDEN: el mundo falso se publica en `global` ANTES de pedirle a
   `pruebas` su texto, porque alguna prueba monta sus cajas en el mundo. */
function correr(bloque, pruebas) {
  const m = Mundo();
  let salida = '';
  global.__audio = m.audio;
  global.__cajas = m.cajas;
  global.__t = m.t;
  global.__avisos = m.avisos;
  global.__guardado = m.guardado;
  global.__escribir = (s) => { salida += s + '\n'; };
  global.__fallos = 0;
  global.__vecesMarcadas = 0;
  const cuerpo = pruebas();
  const codigo = PREAMBULO + bloque + '\n' +
    ';(function () {\n' +
    '  var fallos = 0;\n' +
    '  function ok(n, c, x) {\n' +
    '    if (c) { global.__escribir("  OK  " + n); return; }\n' +
    '    fallos++;\n' +
    '    global.__escribir("FALLA " + n + (x ? " -> " + x : ""));\n' +
    '  }\n' +
    cuerpo + '\n' +
    '  global.__fallos = fallos;\n' +
    '})();';
  new Function(codigo)();
  return { texto: salida, fallos: global.__fallos, mundo: m };
}

let fallos = 0;

/* ================= 1 · el desfase de la letra ================= */
console.log('desfase de la letra:');

const rDes = correr(bloqueDesfase, () => `
  /* sin letra con tiempos no hay nada que desplazar: el control se oculta */
  letraLineas = null;
  letraDesfasePintar();
  ok('sin letra con tiempos el control está oculto',
     global.__cajas['esc-desfase'].hidden === true);
  letraLineas = [{ t: 0, texto: 'a', palabras: [] }];
  letraDesfasePintar();
  ok('con letra con tiempos el control se ve',
     global.__cajas['esc-desfase'].hidden === false);

  /* el tiempo que ve la letra es el de la canción menos el desfase */
  letraDesfase = 0;
  ok('sin desfase, el tiempo es el de la canción', tiempoLetra() === 100, tiempoLetra());
  letraDesfase = 2.5;
  ok('con desfase positivo la letra va atras', tiempoLetra() === 97.5, tiempoLetra());
  letraDesfase = -1;
  ok('con desfase negativo la letra va adelante', tiempoLetra() === 101, tiempoLetra());

  /* los botones mueven de medio segundo en medio segundo */
  letraDesfaseCancion = 'c1';
  letraDesfase = 0;
  letraDesfaseMover(0.5);
  ok('el + lo sube medio segundo', letraDesfase === 0.5, letraDesfase);
  ok('el valor pintado lleva el signo',
     global.__cajas['esc-desfase-valor'].textContent.indexOf('+') === 0,
     global.__cajas['esc-desfase-valor'].textContent);
  letraDesfaseMover(-0.5);
  letraDesfaseMover(-0.5);
  ok('el - lo baja medio segundo', letraDesfase === -0.5, letraDesfase);
  ok('se guarda para esta cancion',
     global.__guardado.almacen['soundds.desfase.c1'] === '-0.5',
     global.__guardado.almacen['soundds.desfase.c1']);
  ok('avisa de que se recuerda', global.__avisos.length > 0);
  var marcasAntes = global.__vecesMarcadas;
  letraDesfaseMover(0.5);
  ok('al moverlo se repinta la letra', global.__vecesMarcadas === marcasAntes + 1,
     global.__vecesMarcadas);

  /* topes: nunca más de 10 segundos en ningún sentido */
  letraDesfase = 9.8;
  letraDesfaseMover(0.5);
  letraDesfaseMover(0.5);
  ok('no pasa de 10 s', letraDesfase === 10, letraDesfase);
  letraDesfase = -9.8;
  letraDesfaseMover(-0.5);
  letraDesfaseMover(-0.5);
  ok('no baja de -10 s', letraDesfase === -10, letraDesfase);

  /* cada canción tiene el suyo */
  global.__guardado.almacen['soundds.desfase.c2'] = '1.25';
  letraDesfaseCargar({ id: 'c2' });
  ok('al cambiar de cancion se carga su desfase', letraDesfase === 1.25, letraDesfase);
  letraDesfaseCargar({ id: 'sin-guardar' });
  ok('una cancion sin guardar arranca en cero', letraDesfase === 0);
`);
fallos += rDes.fallos;
console.log(rDes.texto.trimEnd());

/* ================= 2 · repetir un trozo (A-B) ================= */
console.log('repetir un trozo (A-B):');

const rAB = correr(bloqueAB, () => {
  global.__cajas['esc-ab-a'].textContent = '';
  return `
  var cajas = global.__cajas;

  /* sin duración (un directo) no hay trozo que repetir */
  global.__audio.duration = Infinity;
  abPintar();
  ok('en un directo no se ofrece repetir trozo', cajas['esc-ab'].hidden === true);
  global.__audio.duration = 200;

  /* marcar A donde está la canción */
  global.__audio.currentTime = 40;
  abMarcar('A');
  ok('A se marca en el segundo actual', abA === 40, abA);
  ok('B se habilita al tener A', cajas['esc-ab-b'].disabled === false);
  ok('el boton de A dice el segundo',
     cajas['esc-ab-a'].textContent.indexOf('0:40') >= 0,
     cajas['esc-ab-a'].textContent);

  /* un trozo demasiado corto se rechaza */
  global.__audio.currentTime = 40.1;
  abMarcar('B');
  ok('un trozo de 0,1 s no se acepta', abB === null, abB);

  /* un trozo de verdad se acepta y arranca solo */
  global.__audio.currentTime = 55;
  abMarcar('B');
  ok('B se marca', abB === 55, abB);
  ok('empieza a repetir solo', abRepitiendo === true);
  ok('la cancion salta a A al empezar', global.__audio.currentTime === 40,
     global.__audio.currentTime);
  ok('el estado ensena el trozo',
     cajas['esc-ab-estado'].textContent.indexOf('0:40') >= 0
     && cajas['esc-ab-estado'].textContent.indexOf('0:55') >= 0,
     cajas['esc-ab-estado'].textContent);

  /* si B queda antes que la A nueva, se tira */
  global.__audio.currentTime = 60; abMarcar('A');
  global.__audio.currentTime = 61; abMarcar('A');
  ok('un B anterior a la A nueva se descarta', abB === null, abB);

  /* el bucle: al pasar de B, vuelve a A */
  global.__audio.currentTime = 70;
  abMarcar('B');
  global.__audio.currentTime = 69.9;
  abComprobar();
  ok('antes de B no salta', global.__audio.currentTime === 69.9,
     global.__audio.currentTime);
  global.__audio.currentTime = 70.05;
  abComprobar();
  ok('al pasar de B vuelve a A', global.__audio.currentTime === 61,
     global.__audio.currentTime);

  /* y se puede quitar */
  abQuitar();
  ok('quitar lo deja de repetir', abRepitiendo === false);
  ok('quitar borra A y B', abA === null && abB === null);
  global.__audio.currentTime = 80;
  abComprobar();
  ok('sin repetir, no salta nunca', global.__audio.currentTime === 80);
`;
});
fallos += rAB.fallos;
console.log(rAB.texto.trimEnd());

console.log(fallos === 0
  ? ' -> todo en verde'
  : ' -> ' + fallos + ' fallos');
process.exit(fallos === 0 ? 0 : 1);