/* Zona sin cobertura al cambiar de canción (Albert, 23/12/2026):
   la siguiente se veía con el tiempo corriendo y sin sonar.
   Se comprueba: 1) el audio de la siguiente se precarga entero,
   2) un fallo de red se distingue de un fallo de fuente,
   3) la espera reintenta con espera creciente y al volver la red,
   4) en espera no se finge reproducción (pausa + aviso + MediaSession). */
'use strict';
const fs = require('fs');
const path = require('path');
const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
let fallos = 0;
const ok = (q, c, x) => { console.log((c ? '  OK  ' : '  FALLA ') + q + (c ? '' : ' → ' + x)); if (!c) fallos++; };

const INICIO = APP.indexOf('function urlDeAudio');
const FIN = APP.indexOf('/* La ficha que sonará después');
const modulo = APP.slice(INICIO, FIN);

(async () => {
  let pedidosAudio = 0;
  const aren = {
    precarga: null, precargaT: 0, precargas: new Map(), precargando: new Set(),
    precargaAudio: null, _precargandoAudioId: null, PRECARGA_AUDIO_MAX: 30 * 1024 * 1024,
    api: async () => ({ ok: true, tipo: 'remoto', url: 'https://fuente/x', mime: 'audio/mp4' }),
    fetch: async () => { pedidosAudio++; return { ok: true,
      headers: { get: () => '1234567' },
      blob: async () => ({ size: 1234567 }) }; },
    navigator: { onLine: true, connection: {} },
    URL: { createObjectURL: () => 'blob:precargada', revokeObjectURL: () => {} },
    setTimeout: (f) => { f(); return 1; }, clearTimeout: () => {},
    siguienteFicha: () => ({ id: 'm_sig', fuente: 'youtube', titulo: 'La siguiente' }),
    estado: { cola: [], indice: -1, aleatorio: false },
  };
  const fn = new Function('aren', 'with (aren) { ' + modulo +
    '\nreturn { precargarSiguiente, precargarAudioDe, esFalloDeRed, esperaRedSegundos,' +
    ' get precargaAudio() { return precargaAudio; } }; }');
  const m = fn(aren);
  m.precargarSiguiente(true);
  await new Promise(r => setImmediate(r)); await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  ok('el audio de la siguiente se precarga entero', pedidosAudio === 1 && m.precargaAudio
     && m.precargaAudio.id === 'm_sig' && m.precargaAudio.url === 'blob:precargada',
     pedidosAudio + ' peticiones, ' + JSON.stringify(m.precargaAudio));

  /* Ahorro de datos: no se precarga */
  aren.navigator.connection = { saveData: true };
  aren.precargaAudio = null;
  await m.precargarAudioDe({ id: 'm_otra', url: 'https://fuente/y', tipo: 'remoto' });
  ok('con ahorro de datos no se precarga audio', pedidosAudio === 1, pedidosAudio + '');

  /* Fallo de red vs fallo de fuente */
  aren.navigator.onLine = false;
  ok('sin conexión es fallo de red', m.esFalloDeRed(new Error('lo que sea')));
  aren.navigator.onLine = true;
  ok('TypeError de fetch es fallo de red', m.esFalloDeRed(new TypeError('Failed to fetch')));
  ok('un 403 de la fuente no es fallo de red', !m.esFalloDeRed(new Error('403 dirección no permitida')));
  ok('espera creciente 5/10/20/30', [0,1,2,3,9].map(i => m.esperaRedSegundos(i)).join() === '5,10,20,30,30');

  /* Cableado de la espera en app.js */
  ok('resolver sin red entra en espera', APP.includes('if (esFalloDeRed(ultimoError))'));
  ok('error de audio sin red entra en espera', APP.includes('if (c && esFalloDeRed(e))'));
  ok('en espera el sistema ve pausa', APP.includes("publicarMediaSession(ficha, 'paused');   /* el sistema: en pausa, verdad */"));
  ok('en espera el tiempo no corre', APP.includes('pararSonido();                 /* el reloj no corre en silencio */'));
  ok('al volver la cobertura reintenta solo', APP.includes('if (_esperaRed) { reintentarEsperaRed(); return; }'));
  ok('la precargada suena desde el aparato', APP.includes("tipo: 'blob'"));
  ok('pausa a mano cancela la espera', APP.includes('salirEsperaRed();       /* y tampoco la espera sin cobertura */'));

  console.log(fallos ? '\nFALLAS:' + fallos : '\nOK espera sin cobertura y precarga de audio');
  process.exit(fallos ? 1 : 0);
})().catch(e => { console.log('  FALLA excepción: ' + e.stack); process.exit(1); });
