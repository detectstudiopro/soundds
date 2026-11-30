/* Prueba del color de la portada (js/color-portada.js).

   No abre navegador: se evalúa el módulo con unos dobles de documento,
   imagen y lienzo, y se le dan píxeles de mentira para comprobar qué color
   saca. Lo que importa:

     · una portada roja da un acento rojo (no gris, no el de siempre);
     · una portada gris NO cambia nada (los grises no son acento);
     · sobre un acento claro la tinta es oscura, y al revés.

   Uso: node tests/test_color_portada.js   (desde soundds/)
*/
'use strict';

const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const SRC = fs.readFileSync(path.join(BASE, 'js', 'color-portada.js'), 'utf8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* Lienzo de mentira: devuelve los píxeles que le digamos. */
function montar(pixeles) {
  const puestas = {};
  const doc = {
    documentElement: { style: { setProperty: (k, v) => { puestas[k] = v; } } },
    createElement: () => ({
      width: 0, height: 0,
      getContext: () => ({ drawImage: () => {},
                          getImageData: () => ({ data: pixeles }) })
    })
  };
  /* Imagen de mentira: al ponerle src, dispara onload. */
  global.Image = function () {
    this.crossOrigin = '';
    Object.defineProperty(this, 'src', {
      set: () => { setTimeout(() => this.onload && this.onload(), 0); }
    });
  };
  return { doc: doc, puestas: puestas };
}

function pixelesDe(r, g, b, n) {
  const d = new Uint8Array(n * 4);
  for (let i = 0; i < n; i++) { d[i * 4] = r; d[i * 4 + 1] = g; d[i * 4 + 2] = b; d[i * 4 + 3] = 255; }
  return d;
}

const N = 48 * 48;

/* --- caso 1: portada roja --- */
let m = montar(pixelesDe(200, 30, 30, N));
new Function('document', 'window', 'getComputedStyle',
             SRC + '\nwindow.ColorPortada.aplicar("./img/roja.jpg");')
  (m.doc, { ColorPortada: null }, () => ({ getPropertyValue: () => '#8f74ff' }));

setTimeout(() => {
  const a = m.puestas['--acento'] || '';
  console.log('portada roja:');
  comprueba('cambia el color de acento', !!a, a);
  const hex = a.replace('#', '');
  const r = parseInt(hex.slice(0, 2), 16), g = parseInt(hex.slice(2, 4), 16);
  comprueba('el acento tira a rojo (canal rojo dominante)', r > g + 40, a);
  comprueba('pone tinta y fondo claro también',
            !!m.puestas['--acento-texto'] && !!m.puestas['--acento-claro']);
  comprueba('la tinta es clara sobre acento oscuro',
            m.puestas['--acento-texto'] === '#ffffff', m.puestas['--acento-texto']);

  /* --- caso 2: portada gris --- */
  m = montar(pixelesDe(128, 128, 128, N));
  new Function('document', 'window', 'getComputedStyle',
               SRC + '\nwindow.ColorPortada.aplicar("./img/gris.jpg");')
    (m.doc, { ColorPortada: null }, () => ({ getPropertyValue: () => '#8f74ff' }));

  setTimeout(() => {
    console.log('portada gris:');
    comprueba('no cambia el acento (los grises no son acento)',
              !m.puestas['--acento'], JSON.stringify(m.puestas));

    /* --- caso 3: portada muy clara --- */
    m = montar(pixelesDe(250, 240, 200, N));
    new Function('document', 'window', 'getComputedStyle',
                 SRC + '\nwindow.ColorPortada.aplicar("./img/clara.jpg");')
      (m.doc, { ColorPortada: null }, () => ({ getPropertyValue: () => '#8f74ff' }));
    setTimeout(() => {
      console.log('portada muy clara:');
      comprueba('la tinta es oscura para que se lea',
                m.puestas['--acento-texto'] === '#12071a', m.puestas['--acento-texto']);

      console.log(fallos === 0 ? '\nPRUEBA DEL COLOR SUPERADA'
                               : '\n' + fallos + ' FALLOS');
      process.exit(fallos === 0 ? 0 : 1);
    }, 30);
  }, 30);
}, 30);