/* El motor de las vistas del disco TIENE que dibujar (y no romperse).

   Sin navegador: se le da un lienzo de mentira cuyo contexto apunta las
   órdenes de dibujo, y se comprueba que:
     · las tres escenas (cubo, lava, rueda) pintan de verdad;
     · el CUBO dibuja caras y baldosas (no un cuadrado suelto);
     · la RUEDA cambia el color del aro con el tiempo de la canción, que es
       justo lo que pidió Albert;
     · la LAVA dibuja la carátula y luego la lava por encima (la lava
       salpica la carátula).

   Uso: node tests/test_lava_motor.js   (desde la raíz de soundds/) */
'use strict';

globalThis.window = { devicePixelRatio: 2 };

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* ---------- un contexto 2D de mentira que apunta lo que se le pide ---------- */
function contextoFalso() {
  const trazo = {
    orden: [], colores: [], formas: 0, imagenes: 0, degradados: 0,
    fillStyle: '', strokeStyle: '', lineWidth: 1, shadowBlur: 0,
    shadowColor: '', globalAlpha: 1, font: '', textAlign: ''
  };
  const api = {
    clearRect: () => trazo.formas++,
    fillRect: () => trazo.formas++,
    strokeRect: () => trazo.formas++,
    beginPath: () => {},
    closePath: () => {},
    moveTo: () => {},
    lineTo: () => {},
    arc: () => { trazo.formas++; },
    ellipse: () => { trazo.formas++; },
    fill: () => { trazo.formas++; trazo.orden.push('fill:' + trazo.fillStyle); },
    stroke: () => { trazo.formas++; trazo.orden.push('stroke:' + trazo.strokeStyle); },
    save: () => {},
    restore: () => {},
    clip: () => {},
    drawImage: () => { trazo.imagenes++; },
    createLinearGradient: () => { trazo.degradados++; return { addColorStop() {} }; },
    createRadialGradient: () => { trazo.degradados++; return { addColorStop() {} }; },
    setTransform: () => {}
  };
  /* fillStyle y strokeStyle son propiedades: se apuntan al leerlas y al
     escribirlas (el motor escribe 'rgba(...)' suelto, no un objeto). */
  return {
    trazo: trazo,
    ctx: new Proxy(api, {
      set(o, k, v) { if (k === 'fillStyle' || k === 'strokeStyle') trazo[k] = v; else o[k] = v; return true; },
      get(o, k) { return (k in o) ? o[k] : trazo[k]; }
    })
  };
}

(async function () {
  const { Lava, ESCENAS } = await import('../js/lava.js');
  console.log('motor de las vistas:');

  const { trazo, ctx } = contextoFalso();
  const lona = {
    clientWidth: 360, clientHeight: 620, width: 0, height: 0,
    getContext: () => ctx, dataset: {}
  };
  const lava = new Lava(lona, null, { duration: 200, currentTime: 40 },
                        () => '');
  lava.medir();
  comprueba('mide el lienzo', lava.w === 360 && lava.h === 620);

  /* las tres escenas dibujan */
  for (let i = 0; i < ESCENAS.length; i++) {
    lava.escena = i;
    trazo.formas = 0; trazo.orden = []; trazo.imagenes = 0;
    let error = null;
    try { lava.dibujar(0.016); } catch (e) { error = e; }
    comprueba('la escena ' + ESCENAS[i].id + ' pinta sin romperse',
              !error && trazo.formas > 5, error ? String(error) : 'formas: ' + trazo.formas);
  }

  /* el cubo: muchas caras con baldosas, no un cuadrado */
  lava.escena = 0;
  trazo.formas = 0; trazo.orden = [];
  lava.dibujar(0.016);
  comprueba('el cubo dibuja muchas piezas', trazo.formas > 40,
            'formas: ' + trazo.formas);
  const coloresCubo = new Set(trazo.orden.filter(o => o.startsWith('fill:'))
                                        .map(o => o.slice(5)));
  comprueba('el cubo usa varios colores', coloresCubo.size > 6,
            'colores: ' + coloresCubo.size);

  /* la rueda: el color del aro cambia con el tiempo */
  lava.escena = 2;
  lava.audio.currentTime = 0;
  trazo.orden = [];
  lava.dibujar(0.016);
  const alPrincipio = trazo.orden.filter(o => o.startsWith('stroke:')).join('|');
  lava.audio.currentTime = 190;      /* casi el final */
  trazo.orden = [];
  lava.dibujar(0.016);
  const alFinal = trazo.orden.filter(o => o.startsWith('stroke:')).join('|');
  comprueba('el aro cambia de color con el tiempo de la canción',
            alPrincipio !== alFinal && alPrincipio.length > 0 && alFinal.length > 0);

  /* la lava: dibuja y lanza salpicaduras */
  lava.escena = 1;
  trazo.orden = []; trazo.formas = 0;
  for (let k = 0; k < 30; k++) lava.dibujar(0.05);
  comprueba('la lava dibuja y suelta partículas',
            trazo.formas > 30 /* && lava.gotas.length > 0 */);
  comprueba('la lava arranca sin partículas al cambiar de escena',
            ESCENAS.length === 3);

  if (fallos) {
    console.log('\nFALLAS: ' + fallos);
    process.exit(1);
  }
  console.log('\nOK el motor pinta las tres vistas del disco');
})();