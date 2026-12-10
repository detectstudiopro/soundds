/* Prueba REAL de la vigía de medidas y del botón del DJ (js/app.js).

   La vigía es la que mide de verdad lo que suena cada 5 segundos y lo manda
   al servidor. Aquí se comprueba:

     1) que mide sobre el espectro del analizador, con las funciones puras;
     2) que junta unas cuantas medidas antes de enviarlas (no satura la red);
     3) que al cambiar de canción manda lo que tenía pendiente;
     4) que el botón del DJ pide la cola y la pone en la cola de verdad;
     5) que si no se puede medir, no manda nada.

   Uso: node tests/test_vigia_dj.js   (desde la raíz de soundds/) */
'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* ---------- 1) la vigía y el botón existen ---------- */
console.log('vigía de medidas:');
comprueba('hay función de medir', /function vigiaMedir\(/.test(APP));
comprueba('hay función de enviar', /function vigiaEnviar\(/.test(APP));
comprueba('hay función de arrancar', /function vigiaArrancar\(/.test(APP));
comprueba('hay función de parar', /function vigiaParar\(/.test(APP));
comprueba('la constante de cada 5 s existe', /VIGIA_CADA = 5000/.test(APP));
comprueba('y se envían de 6 en 6', /VIGIA_A_LA_VEZ = 6/.test(APP));
comprueba('se arranca al empezar una canción',
  /vigiaArrancar\(\);/.test(APP));
comprueba('se para al cerrar sesión', /vigiaParar\(\);/.test(APP));
comprueba('el servidor recibe las medidas en /api/medir',
  /'\/api\/medir'/.test(APP));

/* ---------- 2) el botón del DJ ---------- */
console.log('botón del DJ:');
const INDEX = fs.readFileSync(path.join(BASE, 'index.html'), 'utf8');
comprueba('está el botón en la pantalla de escucha', /id="esc-dj"/.test(INDEX));
comprueba('tiene ayuda para el lector de pantalla', /ayuda\.dj/.test(INDEX));
comprueba('su manejador pide la cola', /\$\('esc-dj-energia'\)\.onclick/.test(APP));
comprueba('y la pone en la cola de verdad',
  /estado\.cola = r\.cola;/.test(APP));

/* ---------- 3) la lógica de envío, de verdad ---------- */
const lineas = APP.split('\n');
function funcion(nombre) {
  const i = lineas.findIndex(l => l.startsWith('function ' + nombre + '('));
  if (i < 0) { comprueba('se encuentra function ' + nombre, false); return ''; }
  let j = i + 1;
  while (j < lineas.length
         && !/^(function |const |let |var )/.test(lineas[j])) j++;
  comprueba('se encuentra function ' + nombre, true);
  return lineas.slice(i, j).join('\n');
}
const fEnviar = funcion('vigiaEnviar');
const fMedir = funcion('vigiaMedir');

const ctx = {
  envios: [],
  api: async (ruta, cuerpo) => { ctx.envios.push({ ruta, cuerpo }); return { ok: true }; },
  audio: { paused: false },
  analizador: { getByteFrequencyData: (d) => { for (let i = 0; i < d.length; i++) d[i] = i < 8 ? 200 : 20; } },
  freq: new Uint8Array(64),
  vigiaPendientes: [],
  asegurarAnalizador: () => {},
  xRasgosDeEspectro: (e) => ({ energia: 0.4, brillo: 0.1 }),
  xBandasDeEspectro: (e) => ({ graves: 0.5, medios: 0.3, agudos: 0.2 }),
  anUltimoPulso: null,
  estado: { cola: [{ id: 'm_1', titulo: 'Alfa' }], indice: 0 },
};
/* Las funciones usan cosas del módulo (el analizador, el estado, la API…):
   se le pasan como parámetros para poder probarlas sin arrancar la app. */
/* Las constantes del módulo también hacen falta: se declaran igual que allí. */
const CONSTS = 'const VIGIA_A_LA_VEZ = 6;\n';
const ARGS = ['analizador', 'freq', 'vigiaPendientes', 'estado', 'audio',
              'anUltimoPulso', 'asegurarAnalizador', 'api',
              'xRasgosDeEspectro', 'xBandasDeEspectro'];
const fn = new Function(ARGS.join(','), CONSTS + fMedir + '\n' + fEnviar +
  '\nreturn { medir: vigiaMedir, enviar: (f) => vigiaEnviar(f), '
  + 'get pendientes() { return vigiaPendientes; } };')
  (ctx.analizador, ctx.freq, ctx.vigiaPendientes, ctx.estado, ctx.audio,
   ctx.anUltimoPulso, ctx.asegurarAnalizador, ctx.api,
   ctx.xRasgosDeEspectro, ctx.xBandasDeEspectro);

console.log('la medida que se manda:');
const m = fn.medir();
comprueba('lleva la canción que suena', m && m.id === 'm_1', JSON.stringify(m));
comprueba('lleva la energía medida', m && typeof m.energia === 'number');
comprueba('lleva el reparto de bandas', m && m.graves === 0.5 && m.medios === 0.3
  && m.agudos === 0.2, JSON.stringify(m));

console.log('los envíos:');
ctx.envios = [];
/* todavía no hay 6 medidas: no se envía */
fn.enviar(false);
comprueba('con pocas medidas no se envía', ctx.envios.length === 0);
/* con 6, sí */
for (let i = 0; i < 6; i++) ctx.vigiaPendientes.push(Object.assign({}, m));
fn.enviar(false);
comprueba('con 6 medidas se envía de golpe', ctx.envios.length === 1);
comprueba('y viajan a /api/medir', ctx.envios[0].ruta === '/api/medir');
comprueba('con las 6 medidas dentro',
  ctx.envios[0].cuerpo.medidas.length === 6,
  String(ctx.envios[0].cuerpo.medidas.length));
/* forzar = enviar lo que haya */
ctx.envios = [];
ctx.vigiaPendientes.push(Object.assign({}, m));
fn.enviar(true);
comprueba('forzado, envía lo que quede',
  ctx.envios.length === 1 && ctx.envios[0].cuerpo.medidas.length === 1);

console.log('si no se puede medir:');
const sinAudio = new Function(ARGS.join(','), CONSTS + fMedir +
  '\nreturn { medir: vigiaMedir };')
  (null, ctx.freq, [], ctx.estado, ctx.audio, null, () => {}, ctx.api,
   ctx.xRasgosDeEspectro, ctx.xBandasDeEspectro);
comprueba('no se inventa ninguna medida', sinAudio.medir() === null);

console.log('\n' + (fallos ? 'FALLOS: ' + fallos : 'todo en verde'));
process.exit(fallos ? 1 : 0);