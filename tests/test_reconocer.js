/* Prueba del reconocimiento de canciones (js/reconocer.js).

   Sin navegador: se evalúa el módulo con dobles y se comprueba lo que de verdad
   decide si funciona:

     · la FFT pone el pico donde toca (un seno de 440 Hz en su cifra);
     · la huella del MISMO audio es estable (se puede comparar);
     · dos audios distintos dan huellas distintas;
     · comparar una huella consigo misma da 1;
     · los caminos de error se distinguen: micro, sinHuellas, noEncontrada;
     · el permiso del micro se puede consultar sin romperse;
     · una huella suelta (la de un FICHERO) se identifica igual;
     · el contexto de audio SUSPENDIDO se reanuda antes de decodificar
       (esto es lo que hacía que «elegir una grabación» no funcionara
       en el iPhone).

   Uso: node tests/test_reconocer.js   (desde soundds/)
*/
'use strict';

const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const SRC = fs.readFileSync(path.join(BASE, 'js', 'reconocer.js'), 'utf8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

console.log('reconocer canciones (huella acústica):');

/* Un audio de mentira: senos a distintas frecuencias. */
function audioDe(frecs, segundos, tasa) {
  tasa = tasa || 44100;
  var n = Math.floor(segundos * tasa);
  var datos = new Float32Array(n);
  for (var i = 0; i < n; i++) {
    var v = 0;
    for (var f = 0; f < frecs.length; f++) {
      v += Math.sin(2 * Math.PI * frecs[f] * i / tasa) / frecs.length;
    }
    datos[i] = v;
  }
  return {
    sampleRate: tasa,
    length: n,
    getChannelData: function () { return datos; }
  };
}

/* El módulo deja sus cosas en `window`: se le da una ventana falsa. */
global.window = { AudioContext: function () {} };
global.indexedDB = null;

eval(SRC);

var R = global.window.Reconocer;
comprueba('el módulo carga', !!R);

/* ---------- la FFT y la huella, sin promesas ---------- */
var N = 1024, re = new Float64Array(N), im = new Float64Array(N);
var f0 = 440;
for (var i = 0; i < N; i++) {
  re[i] = Math.sin(2 * Math.PI * f0 * i / 44100);
}
R.fft(re, im);
var mejorBin = 0, mejorMag = -1;
for (var k = 1; k < N / 2; k++) {
  var mag = Math.sqrt(re[k] * re[k] + im[k] * im[k]);
  if (mag > mejorMag) { mejorMag = mag; mejorBin = k; }
}
var hz = mejorBin * 44100 / N;
comprueba('la FFT encuentra el seno de 440 Hz',
          Math.abs(hz - f0) < 30, hz.toFixed(1) + ' Hz');

var a1 = R.huellaDeBuffer(audioDe([440, 880], 3));
var a2 = R.huellaDeBuffer(audioDe([440, 880], 3));
var b = R.huellaDeBuffer(audioDe([300, 950, 1700], 3));
comprueba('la huella no está vacía', a1.length > 0, String(a1.length));
comprueba('el mismo audio da la misma huella',
          a1.join('|') === a2.join('|'),
          a1.length + ' vs ' + a2.length);
comprueba('dos audios distintos NO coinciden',
          R.comparar(a1, b) < 0.35, String(R.comparar(a1, b).toFixed(3)));
comprueba('una huella contra sí misma da 1',
          Math.abs(R.comparar(a1, a1) - 1) < 0.0001);
comprueba('vacío no revienta', R.comparar([], a1) === 0);
comprueba('audio cortísimo no revienta',
          (function () {
            try { R.huellaDeBuffer(audioDe([440], 0.01)); return true; }
            catch (e) { return false; }
          })());

/* ---------- el permiso del micro ---------- */
console.log('permiso del micrófono:');
comprueba('hay función para consultarlo', typeof R.permisoMicro === 'function');
comprueba('sin navigator.permissions no revienta',
  (function () {
    var nav = global.navigator;
    try {
      Object.defineProperty(global, 'navigator',
                            { value: {}, configurable: true });
      var r = R.permisoMicro();
      return !!(r && typeof r.then === 'function');
    } catch (e) { return false; }
    finally {
      Object.defineProperty(global, 'navigator',
                            { value: nav, configurable: true });
    }
  })());

/* ---------- los caminos de error y el fichero, con promesas ---------- */
console.log('caminos de error:');
var R2 = global.window.Reconoco;
R2.leerTodas = function () {
  return Promise.resolve([{ id: 99, h: a1 }]);
};

Promise.resolve()
  /* sin micro */
  .then(function () {
    var mic = R2.escucharMicro;
    R2.escucharMicro = function () {
      return Promise.reject(new Error('NotAllowedError'));
    };
    return R2.entreLasBiblioteca([], 0.12).then(function (r) {
      comprueba('sin micro dice «micro»', r && r.error === 'micro', JSON.stringify(r));
      comprueba('y cuenta POR QUÉ (para poder arreglarlo)',
                r && r.motivo === 'NotAllowedError',
                r && r.motivo);
      R2.escucharMicro = mic;
    });
  })
  /* sin huellas guardadas */
  .then(function () {
    R2.leerTodas = function () { return Promise.resolve([]); };
    R2.escucharMicro = function () { return Promise.resolve(a1); };
    return R2.entreLasBiblioteca([], 0.12);
  })
  .then(function (r) {
    comprueba('sin huellas dice «sinHuellas»', r && r.error === 'sinHuellas',
              JSON.stringify(r));
  })
  /* cuando coincide */
  .then(function () {
    R2.leerTodas = function () {
      return Promise.resolve([{ id: 99, h: a1 }]);
    };
    return R2.entreLasBiblioteca([{ id: 99, titulo: 'La buena' }], 0.12);
  })
  .then(function (r) {
    comprueba('cuando coincide la encuentra',
              r && r.cancion && r.cancion.id === 99, JSON.stringify(r && r.cancion));
  })
  /* si no llega al umbral */
  .then(function () {
    R2.leerTodas = function () { return Promise.resolve([{ id: 99, h: b }]); };
    return R2.entreLasBiblioteca([{ id: 99, titulo: 'Otra' }], 0.9);
  })
  .then(function (r) {
    comprueba('si no llega al umbral dice «noEncontrada»',
              r && r.error === 'noEncontrada', JSON.stringify(r));
  })

  /* ---------- la huella de un FICHERO, igual que la del micro ---------- */
  .then(function () {
    console.log('identificar desde un fichero:');
    comprueba('hay función para comparar una huella suelta',
              typeof R.identificarHuella === 'function');
    R2.leerTodas = function () { return Promise.resolve([]); };
    return R2.identificarHuella(a1, [], 0.12);
  })
  .then(function (r) {
    comprueba('sin huellas guardadas lo dice', r && r.error === 'sinHuellas',
              JSON.stringify(r));
    return R2.identificarHuella([], [{ id: 7, h: a1 }], 0.12);
  })
  .then(function (r) {
    comprueba('huella vacía no se inventa nada', r && r.error === 'micro',
              JSON.stringify(r));
    R2.leerTodas = function () {
      return Promise.resolve([{ id: 7, h: a1 }]);
    };
    return R2.identificarHuella(a1, [{ id: 7, titulo: 'La del fichero' }], 0.12);
  })
  .then(function (r) {
    comprueba('con la huella del fichero la encuentra',
              r && r.cancion && r.cancion.id === 7, JSON.stringify(r && r.cancion));
    R2.leerTodas = function () { return Promise.resolve([{ id: 7, h: b }]); };
    return R2.identificarHuella(a1, [{ id: 7, titulo: 'Otra' }], 0.9);
  })
  .then(function (r) {
    comprueba('si no llega al umbral dice noEncontrada',
              r && r.error === 'noEncontrada', JSON.stringify(r));
  })

  /* ---------- el AudioContext SUSPENDIDO (el fallo del iPhone) ---------- */
  .then(function () {
    console.log('fichero con el contexto suspendido:');
    var reanudado = false;
    var ctxFalso = {
      state: 'suspended',
      resume: function () {
        reanudado = true;
        return Promise.resolve();
      },
      decodeAudioData: function () {
        /* Si NO se ha reanudado, decodificar FALLA: es lo que hacía el iPhone. */
        return reanudado
          ? Promise.resolve(audioDe([440, 880], 3))
          : Promise.reject(new Error('suspendido'));
      }
    };
    var ctxAntes = global.window.AudioContext;
    var LectorAntes = global.FileReader;
    global.window.AudioContext = function () { return ctxFalso; };
    global.FileReader = function () {
      this.readAsArrayBuffer = function () {
        var yo = this;
        setTimeout(function () { yo.onload({}); }, 0);
      };
    };
    return R.huellaDeFichero({ name: 'grabacion.m4a' })
      .then(function (h) {
        comprueba('con el contexto suspendido igual decodifica', reanudado === true);
        comprueba('y da una huella', Array.isArray(h) && h.length >= 0);
      })
      .catch(function (e) {
        comprueba('con el contexto suspendido igual decodifica', false, e.message);
      })
      .then(function () {
        global.window.AudioContext = ctxAntes;
        global.FileReader = LectorAntes;
      });
  })

  /* ---------- informe ---------- */
  .then(function () {
    console.log(fallos === 0 ? '\nPRUEBA DEL RECONOCIMIENTO SUPERADA'
                             : '\n' + fallos + ' FALLOS');
    process.exit(fallos === 0 ? 0 : 1);
  });