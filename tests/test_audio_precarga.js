/* Prueba REAL de la dirección de audio de la canción que viene (la precarga).

   El fallo que aquí se cubre costó una noche entera (03/12/2026): la precarga
   envolvía la dirección en «/api/audio-remoto?url=…» y luego `sonarFicha` la
   envolvía OTRA vez, así que al acabar cada canción el navegador pedía
   «/api/audio-remoto?url=/api/audio-remoto?url=…» y el servidor contestaba
   403 («dirección no permitida»): la siguiente canción no sonaba, y con la
   pantalla bloqueada (temporizadores suspendidos) tampoco al reintento.

   Se comprueba el viaje COMPLETO: resolvedor → precarga → lo que oye el
   navegador. La dirección de la fuente se envuelve UNA sola vez.

   Uso: node tests/test_audio_precarga.js   (desde soundds/) */

'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'UTF8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* ---------- sacar las dos funciones de app.js ---------- */
const INICIO = APP.indexOf('function urlDeAudio');
const FIN = APP.indexOf('/* La ficha que sonará después');
if (INICIO < 0 || FIN < 0) {
  console.log('  FALLA no encuentro urlDeAudio/precargarSiguiente en js/app.js');
  process.exit(1);
}
const modulo = APP.slice(INICIO, FIN);
comprueba('urlDeAudio y precargarSiguiente están en app.js', true,
          modulo.split('\n').length + ' líneas');

/* ---------- el arenero: lo mínimo para que el módulo corra ---------- */
const FUENTE = 'https://rr3---sn-8vq54voxn25po-cjoz.googlevideo.com/videoplayback?expire=1&itag=18&mime=video%2Fmp4&sig=ABC';
function montar(devuelta, extras) {
  const caja = { pedidos: 0 };
  const aren = {
    precarga: null, precargaT: 0,
    precargas: new Map(), precargando: new Set(),
    precargaAudio: null, precargasAudio: new Map(), _precargandoAudioIds: new Set(), PRECARGA_AUDIO_MAX: 30 * 1024 * 1024,
    fetch: async () => ({ ok: true, headers: { get: () => '10' }, blob: async () => ({ size: 10 }) }),
    navigator: { onLine: true, connection: {} },
    URL: { createObjectURL: () => 'blob:x', revokeObjectURL: () => {} },
    api: async (ruta, datos) => { caja.pedidos++; return devuelta; },
    setTimeout: (f) => { f(); return 1; },       // sin esperar los 2,5 s
    clearTimeout: () => {},
    siguienteFicha: () => ({ id: 'm_sig', fuente: 'youtube',
                             referencia: 'https://www.youtube.com/watch?v=sig',
                             id_externo: 'sig', titulo: 'La siguiente',
                             artista: 'Quien sea', duracion: 200 }),
  };
  Object.assign(aren, extras || {});
  const fn = new Function('aren', 'caja',
    'with (aren) { ' + modulo +
    '\nreturn { get precarga() { return precarga; }, ' +
    'get precargas() { return precargas; }, ' +
    'precargarSiguiente: precargarSiguiente, urlDeAudio: urlDeAudio }; }');
  const mango = fn(aren, caja);
  return { caja, mango };
}

/* ---------- 1) la precarga guarda la dirección LIMPIA ---------- */
(async () => {
  const { caja, mango } = montar({ ok: true, tipo: 'remoto', url: FUENTE,
                                   mime: 'audio/mp4', parcial: false });
  mango.precargarSiguiente();          // el arenero ejecuta el temporizador ya
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  const precarga = mango.precarga;

  comprueba('la precarga pide la canción que viene', caja.pedidos === 1,
            caja.pedidos + ' peticiones');
  comprueba('guarda la dirección de la fuente TAL CUAL',
            precarga && precarga.url === FUENTE,
            precarga && precarga.url);
  comprueba('guarda también el mime', precarga && precarga.mime === 'audio/mp4',
            precarga && precarga.mime);
  comprueba('no la envuelve ella (eso es de urlDeAudio)',
            precarga && !String(precarga.url).includes('/api/audio-remoto'),
            precarga && precarga.url);

  /* ---------- 2) el viaje completo: precarga → navegador ---------- */
  const urlDeAudio = mango.urlDeAudio;
  const r = { ok: true, url: precarga.url, mime: precarga.mime,
              tipo: precarga.tipo };
  const oida = urlDeAudio(r);
  const veces = (oida.match(/audio-remoto/g) || []).length;
  comprueba('el navegador oye UNA sola dirección del paso de audio', veces === 1,
            veces + ' veces: ' + oida.slice(0, 80));
  comprueba('empieza por el paso del servidor', oida.startsWith('/api/audio-remoto?url='), oida.slice(0, 40));
  const interior = decodeURIComponent(
    oida.replace('/api/audio-remoto?url=', '').split('&mime=')[0]);
  comprueba('lleva la fuente codificada UNA vez (se decodifica a la original)',
            interior === FUENTE, interior.slice(0, 70));
  comprueba('lleva el mime', oida.includes('mime=audio%2Fmp4'), oida.slice(-40));

  /* ---------- 3) una ficha de casa (fichero propio) no se envuelve ---------- */
  const propia = urlDeAudio({ tipo: 'local', url: '/musica/mi-tema.m4a' });
  comprueba('el audio de casa se oye directo',
            propia === '/musica/mi-tema.m4a', propia);
  const sinNada = urlDeAudio(null);
  comprueba('sin resolvedor no hay dirección', sinNada === '', String(sinNada));

  /* ---------- 4) MODO ALEATORIO: TRES candidatas, no la de al lado ----------
     La precarga antigua preparaba la de al lado (índice + 1) y en aleatorio
     sonaba OTRA: cada canción esperaba los ~6,5 s de YouTube (18/12/2026). */
  const cola = [];
  for (let n = 0; n < 6; n++) {
    cola.push({ id: 'm_' + n, fuente: 'youtube',
                referencia: 'https://www.youtube.com/watch?v=v' + n,
                id_externo: 'v' + n, titulo: 'C' + n, artista: 'A',
                duracion: 100 });
  }
  const az = montar({ ok: true, tipo: 'remoto', url: FUENTE, mime: 'audio/mp4' },
                    { estado: { cola, indice: 0, aleatorio: true } });
  az.mango.precargarSiguiente(true);
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  comprueba('en aleatorio se preparan TRES candidatas',
            az.caja.pedidos === 3, az.caja.pedidos + ' peticiones');
  const ids = [...az.mango.precargas.keys()];
  comprueba('nunca se prepara la que está sonando', !ids.includes('m_0'),
            ids.join(','));
  comprueba('las tres guardan la dirección limpia',
            ids.length === 3 && ids.every(i => az.mango.precargas.get(i).url === FUENTE),
            ids.join(','));

  /* ---------- 5) no se pide dos veces lo mismo ---------- */
  const dup = montar({ ok: true, tipo: 'remoto', url: FUENTE, mime: 'audio/mp4' });
  dup.mango.precargarSiguiente(true);
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  dup.mango.precargarSiguiente(true);
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  comprueba('lo ya preparado no se vuelve a pedir', dup.caja.pedidos === 1,
            dup.caja.pedidos + ' peticiones');

  console.log(fallos ? '\nFALLAS:' + fallos : '\nOK la dirección de audio se envuelve una sola vez');
  process.exit(fallos ? 1 : 0);
})().catch(e => { console.log('  FALLA excepción: ' + e.message); process.exit(1); });