/* «Què sona» a l'iPhone (foto d'Albert, 25/12/2026).
 *
 * El fallo era doble: getUserMedia directo (sin la secuencia que el
 * karaoke ya tenía probada en iOS) y un único aviso genérico que mandaba
 * a «Ajustes → SoundDS → Micrófono», camino que una web app no tiene.
 * Aquí se comprueba la escala de permiso de verdad, con un navegador de
 * mentira, y que los textos dicen el camino real en ca y es.
 *
 * Uso: node tests/test_recon_micro_iphone.js
 */
'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const leer = (p) => fs.readFileSync(path.join(BASE, p), 'utf8');
const app = leer('js/app.js');
const i18n = leer('js/i18n.js');
const index = leer('index.html');
let codigo = leer('js/karaoke-puntos.js').replace('export { KaraokePuntos };\n', '');

let fallos = 0;
function bien(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

function cargarKaraoke(navigatorFalso) {
  const modulo = { exports: {} };
  const windowFalso = { AudioContext: class { constructor() { this.sampleRate = 44100; } } };
  new Function('module', 'exports', 'navigator', 'window',
               'requestAnimationFrame', 'cancelAnimationFrame',
               codigo + '\nreturn KaraokePuntos;')(
    modulo, modulo.exports, navigatorFalso, windowFalso,
    () => 0, () => {});
  return modulo.exports.KaraokePuntos;
}

function flujoFalso() {
  const pista = { parada: false, stop() { this.parada = true; } };
  return { active: true, pista, getTracks: () => [pista] };
}

(async () => {
  console.log('la escala de permiso (la del karaoke):');

  /* iOS rechaza los ajustes finos: tiene que caer a audio a secas y
     devolver el flujo para que «Què sona» grabe con él. */
  {
    const flujo = flujoFalso();
    const intentos = [];
    const sesiones = [];
    const nav = {
      audioSession: {},
      mediaDevices: { getUserMedia: async (c) => {
        intentos.push(c);
        if (c.audio !== true) throw { name: 'InvalidStateError' };
        return flujo;
      } }
    };
    Object.defineProperty(nav.audioSession, 'type', {
      set(v) { sesiones.push(v); }, get() { return sesiones[sesiones.length - 1]; }
    });
    const K = cargarKaraoke(nav);
    const r = await K.pedirMicro(null);
    bien('ajustes finos rechazados → audio a secas, con flujo',
         r.ok && r.flujo === flujo && intentos.length === 2,
         JSON.stringify(intentos));
    bien('sesión play-and-record declarada antes de pedir',
         sesiones[0] === 'play-and-record', sesiones.join(','));
    bien('soltarMicro cierra el flujo al acabar de grabar',
         K.soltarMicro() === true && flujo.pista.parada === true);
  }

  /* Permiso denegado de verdad: el nombre llega tal cual, para que la app
     enseñe el camino de Safari/PWA y no un genérico. */
  {
    const nav = { mediaDevices: { getUserMedia: async () => {
      throw { name: 'NotAllowedError' };
    } } };
    const K = cargarKaraoke(nav);
    const r = await K.pedirMicro(null);
    bien('NotAllowedError llega con su nombre',
         !r.ok && r.error === 'NotAllowedError', r.error);
  }

  /* Sin mediaDevices (contexto no seguro): sinMicro, no un TypeError. */
  {
    const K = cargarKaraoke({});
    const r = await K.pedirMicro(null);
    bien('sin mediaDevices → sinMicro', !r.ok && r.error === 'sinMicro', r.error);
  }

  console.log('\n«Què sona» usa esa escala, no la llamada directa:');
  const i = app.indexOf('async function reconocerAhora()');
  const j = app.indexOf('async function reconocerFichero', i);
  const trozo = app.slice(i, j);
  bien('reconocerAhora existe', i > 0 && j > i);
  bien('pide el micro con KaraokePuntos.pedirMicro',
       trozo.includes('KaraokePuntos.pedirMicro(audioCtx)'));
  bien('ya no llama getUserMedia directamente',
       !trozo.includes('navigator.mediaDevices.getUserMedia'));
  bien('pausa la canción propia y suspende su contexto antes de pedir',
       trozo.includes('audio.pause()') && trozo.includes('audioCtx.suspend()'));
  bien('si el permiso falla, la canción vuelve',
       trozo.includes('estabaSonando && !grabado') && trozo.includes('player.resume()'));
  bien('el micro no suena por el altavoz (ganancia cero)',
       trozo.includes('silencio.gain.value = 0'));
  bien('no manda silencio si iOS no entrega muestras',
       trozo.includes('pico < 0.0005'));
  bien('cierra el flujo y restaura la sesión de reproducción',
       trozo.includes('KaraokePuntos.soltarMicro()')
       && trozo.includes("navigator.audioSession.type = 'playback'"));
  bien('el error se queda dentro del panel con la alternativa',
       app.includes("t('recon.alternativa')") && app.includes('reconMostrarErrorMicro'));

  console.log('\nla grabación de Notas de Voz:');
  const k = app.indexOf('async function reconocerFichero');
  const fichero = app.slice(k, k + 1600);
  bien('una grabación corta se manda entera, sin recortar un cuarto',
       fichero.includes('buf.length <= tasa * 15'));
  bien('un archivo largo sigue empezando por un cuarto',
       fichero.includes('buf.length * 0.25'));
  bien('el selector acepta el .m4a de Notas de Voz',
       index.includes('accept="audio/*,.m4a,.caf,.aac,.mp3,.wav"'));

  console.log('\ntextos ca/es: el camino real, sin el ajuste inventado:');
  const claves = ['recon.ayuda', 'recon.sinMicro', 'recon.permisoNegado',
    'recon.permisoIOSSafari', 'recon.permisoIOSApp', 'recon.permisoAndroid',
    'recon.microOcupado', 'recon.microError', 'recon.alternativa',
    'recon.escoger'];
  for (const clave of claves) {
    const veces = i18n.split("'" + clave + "':").length - 1;
    bien(clave + ' en ca y es', veces === 2, veces);
  }
  bien('ya no manda a Ajustes → SoundDS → Micrófono',
       !/Ajust[eo]s (?:de l'iPhone )?→ SoundDS → Micr/.test(i18n));
  bien('ya no dice que iOS cierra el micro a la web app',
       !i18n.includes('recon.enIOS') && !i18n.includes('recon.noLeoSafari'));
  bien('Safari: aA → ajustes del sitio, en las dos lenguas',
       (i18n.match(/«aA»/g) || []).length >= 2);
  bien('alternativa con pasos: Notas de Voz, 10-12 s, Archivos/Fitxers',
       i18n.includes('Guardar en Archivos') && i18n.includes('Desa a Fitxers')
       && (i18n.match(/10-12/g) || []).length >= 2);
  bien('el botón dice 9 segundos también en el HTML',
       index.includes('Escuchar 9 segundos') && !index.includes('Escuchar 8 segundos'));
  bien('la alternativa se ve en el panel sin esperar al error',
       index.includes('data-i18n="recon.alternativa"'));

  console.log(fallos ? '\n' + fallos + ' FALLOS' : '\nOK micrófono iPhone');
  process.exit(fallos ? 1 : 0);
})();
