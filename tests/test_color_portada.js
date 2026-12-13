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
    documentElement: { dataset: {}, style: { setProperty: (k, v) => { puestas[k] = v; } } },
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

/* Contraste WCAG, para comprobar que el acento SE LEE de verdad. */
function hexARgb(hex) {
  const h = String(hex || '').replace('#', '');
  return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16),
          parseInt(h.slice(4, 6), 16)];
}
function lumDe(c) {
  const lin = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
  return 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2]);
}
function contraDe(a, b) {
  let x = lumDe(a), y = lumDe(b);
  if (x < y) { const t = x; x = y; y = t; }
  return (x + 0.05) / (y + 0.05);
}

const N = 48 * 48;

/* --- caso 1: portada roja --- */
let m = montar(pixelesDe(200, 30, 30, N));
new Function('document', 'window', 'getComputedStyle',
             SRC + '\nwindow.ColorPortada.aplicar("./img/roja.jpg");')
  (m.doc, { ColorPortada: null }, () => ({ getPropertyValue: (k) => (k === '--fondo' ? '#12121a' : k === '--fondo-alto' ? '#1a1a26' : '#8f74ff') }));

setTimeout(() => {
  const a = m.puestas['--acento'] || '';
  console.log('portada roja:');
  comprueba('cambia el color de acento', !!a, a);
  const hex = a.replace('#', '');
  const r = parseInt(hex.slice(0, 2), 16), g = parseInt(hex.slice(2, 4), 16);
  comprueba('el acento tira a rojo (canal rojo dominante)', r > g + 40, a);
  comprueba('pone tinta y fondo claro también',
            !!m.puestas['--acento-texto'] && !!m.puestas['--acento-claro']);
  const tintaOptima = contraDe([255, 255, 255], hexARgb(a)) >=
    contraDe([18, 7, 26], hexARgb(a)) ? '#ffffff' : '#12071a';
  comprueba('la tinta es la de más contraste sobre el acento',
            m.puestas['--acento-texto'] === tintaOptima, m.puestas['--acento-texto']);

  /* --- caso 2: portada gris --- */
  m = montar(pixelesDe(128, 128, 128, N));
  new Function('document', 'window', 'getComputedStyle',
               SRC + '\nwindow.ColorPortada.aplicar("./img/gris.jpg");')
    (m.doc, { ColorPortada: null }, () => ({ getPropertyValue: (k) => (k === '--fondo' ? '#12121a' : k === '--fondo-alto' ? '#1a1a26' : '#8f74ff') }));

  setTimeout(() => {
    console.log('portada gris:');
    comprueba('no cambia el acento (los grises no son acento)',
              !m.puestas['--acento'], JSON.stringify(m.puestas));

    /* --- caso 3: portada muy clara --- */
    m = montar(pixelesDe(250, 240, 200, N));
    new Function('document', 'window', 'getComputedStyle',
                 SRC + '\nwindow.ColorPortada.aplicar("./img/clara.jpg");')
      (m.doc, { ColorPortada: null }, () => ({ getPropertyValue: (k) => (k === '--fondo' ? '#12121a' : k === '--fondo-alto' ? '#1a1a26' : '#8f74ff') }));
    setTimeout(() => {
      console.log('portada muy clara:');
      comprueba('la tinta es oscura para que se lea',
                m.puestas['--acento-texto'] === '#12071a', m.puestas['--acento-texto']);

      /* --- caso 4: azul saturado sobre fondo oscuro (el caso inleíble) --- */
      m = montar(pixelesDe(30, 80, 220, N));
      new Function('document', 'window', 'getComputedStyle',
                   SRC + '\nwindow.ColorPortada.aplicar("./img/azul.jpg");')
        (m.doc, { ColorPortada: null },
         () => ({ getPropertyValue: (k) => (k === '--fondo' ? '#12121a' : k === '--fondo-alto' ? '#1a1a26' : '#8f74ff') }));
      setTimeout(() => {
        console.log('portada azul sobre fondo oscuro:');
        const accAzul = hexARgb(m.puestas['--acento']);
        comprueba('el acento azul contrasta 4,5:1 o más contra el fondo',
                  contraDe(accAzul, [18, 18, 26]) >= 4.5,
                  contraDe(accAzul, [18, 18, 26]).toFixed(2) + ' con ' + m.puestas['--acento']);
        comprueba('sigue tirando a azul (misma tinta)',
                  accAzul[2] > accAzul[0] + 30, m.puestas['--acento']);
        const tintaAzul = contraDe([255, 255, 255], accAzul) >=
          contraDe([18, 7, 26], accAzul) ? '#ffffff' : '#12071a';
        comprueba('la tinta es la de más contraste sobre el azul',
                  m.puestas['--acento-texto'] === tintaAzul, m.puestas['--acento-texto']);

        /* --- caso 5: roja sobre fondo CLARO (tema claro) --- */
        m = montar(pixelesDe(200, 30, 30, N));
        new Function('document', 'window', 'getComputedStyle',
                     SRC + '\nwindow.ColorPortada.aplicar("./img/roja-clara.jpg");')
          (m.doc, { ColorPortada: null },
           () => ({ getPropertyValue: (k) => (k === '--fondo' ? '#f5f2ea' : k === '--fondo-alto' ? '#ffffff' : '#8f74ff') }));
        setTimeout(() => {
          console.log('portada roja sobre fondo claro:');
          const accRoja = hexARgb(m.puestas['--acento']);
          comprueba('el acento rojo contrasta 4,5:1 o más contra el fondo claro',
                    contraDe(accRoja, [245, 242, 234]) >= 4.5,
                    contraDe(accRoja, [245, 242, 234]).toFixed(2) + ' con ' + m.puestas['--acento']);

          console.log(fallos === 0 ? '\nPRUEBA DEL COLOR SUPERADA'
                                   : '\n' + fallos + ' FALLOS');
          process.exit(fallos === 0 ? 0 : 1);
        }, 30);
      }, 30);
    }, 30);
  }, 30);
}, 30);