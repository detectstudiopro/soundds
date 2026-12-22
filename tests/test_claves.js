/* Prueba de que no queda NINGUNA clave sin traducir en la interfaz.

   Escanea index.html y comprueba que cada `data-i18n`, `data-i18n-title` y
   `data-i18n-ph` existe en español Y en catalán. Una clave que falte no da
   error: `t()` la devuelve tal cual y el usuario ve en pantalla
   «experience.act.ninguna» en lugar de «Sin actividad», que es justo el fallo
   que el dueño encontró y que aquí queda cubierto para siempre.

   Sin navegador ni dependencias: se ejecuta con node.

   Uso: node tests/test_claves.js   (desde la raíz de soundds/) */

'use strict';

globalThis.localStorage = { getItem: () => null, setItem: () => {} };
globalThis.document = {
  documentElement: { lang: 'es' },
  querySelectorAll: () => [],
  getElementById: () => null
};

import { readFileSync } from 'node:fs';

const BASE = new URL('..', import.meta.url).pathname;
const { TEXTOS } = await import('../js/i18n.js');
const es = TEXTOS.es;
const ca = TEXTOS.ca;

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* 1. Todas las claves que pide el HTML. */
const html = readFileSync(BASE + 'index.html', 'utf8');
const claves = [...new Set(
  [...html.matchAll(/data-i18n(?:-title|-ph|-placeholder)?="([^"]+)"/g)]
    .map(m => m[1])
)].sort();

comprueba('index.html pide claves de traducción', claves.length > 100,
          'encontradas: ' + claves.length);

const faltanEs = claves.filter(k => !(k in es));
const faltanCa = claves.filter(k => !(k in ca));
comprueba('todas existen en español', faltanEs.length === 0,
          faltanEs.slice(0, 8).join(', '));
comprueba('todas existen en catalán', faltanCa.length === 0,
          faltanCa.slice(0, 8).join(', '));

/* 2. Ninguna clave con la cadena vacía: el módulo de traducciones solo mira
 *    que no esté en blanco, pero una clave recién añadida a medias se cuela. */
const vacias = claves.filter(k => !String(es[k] || '').trim() ||
                                  !String(ca[k] || '').trim());
comprueba('ninguna traducción está vacía', vacias.length === 0,
          vacias.slice(0, 8).join(', '));

/* 3. Los huecos ({n}, {lista}…) coinciden en los dos idiomas. */
const huecos = (t) => (String(t).match(/\{[\w]+\}/g) || []).sort().join(',');
const huecosMal = claves.filter(k => huecos(es[k]) !== huecos(ca[k]));
comprueba('los huecos coinciden en los dos idiomas', huecosMal.length === 0,
          huecosMal.slice(0, 8).join(', '));

/* 4. Las claves que NO se ven escaneando el HTML porque se construyen en
 *    tiempo de ejecución: `t('experience.act.' + k)`, `t('hitos.' + tipo)`…
 *    Estas son las que se escapan de una revisión a ojo, y la de
 *    `experience.act.ninguna` se coló así: el usuario vio la clave cruda en
 *    pantalla. Aquí queda fijada la lista de valores que devuelve cada motor. */
const EN_TIEMPO_DE_EJECUCION = {
  'experience.act': ['estudio', 'deporte', 'viaje', 'relax', 'fiesta',
                     'concentracion', 'ninguna'],
  'hitos': ['primera_cancion', 'cancion_repetida', 'artista_fiel',
            'dia_entero', 'horas_de_musica'],
  'radar.eje': ['variedad', 'fidelidad', 'repeticion', 'descubrimiento',
                'decadas', 'generos'],
  /* El radar de descubrimientos se construye con este prefijo (tarea 5.4):
     si falta una clave, el navegador enseñaría la clave cruda. */
  'radarDesc.eje': ['novedad', 'exploracion', 'amplitud', 'profundidad',
                    'retorno', 'permanencia'],
  'graf.dia': ['lunes', 'martes', 'miercoles', 'jueves', 'viernes',
               'sabado', 'domingo'],
  /* Importador universal (24/11/2026): el servidor devuelve una «clave»
     según la plataforma o el motivo, y el cliente la traduce con t(). Si
     faltara, el usuario vería la clave cruda en vez del motivo. */
  'plataforma': ['spotify', 'youtube', 'youtube_music', 'youtubemusic',
                 'deezer', 'apple', 'amazon', 'tidal', 'soundcloud',
                 'qobuz', 'texto', 'm3u'],
  'importar': ['limitacion', 'limiteApple', 'limiteAmazon', 'limiteTidal',
               'limiteSoundcloud', 'limiteQobuz', 'enlaceSpotify',
               'spotifyNoPublica', 'sinRespuesta', 'enlaceYouTube',
               'youtubeError', 'sinLector', 'deezerVacia', 'formato'],
  'impLista': ['resTitulo', 'resNombre', 'resPlataforma', 'resTotal',
               'resAuto', 'resConfirmadas', 'resNoEncontradas', 'resLista',
               'crearNueva'],
  'spotify': ['aviso100'],
  'youtube': ['avisoCorte'],
  /* Las vistas del modo disco: el nombre se pone en ejecución. «Copos» (ES)
     / «Flocs» (CA) sustituyó a la de la portada derritida (Albert, 04/12). */
  'vistas': ['lavaFoto', 'cara', 'cubFoto', 'vinil', 'marcs', 'caratulaFoto',
             'copos', 'lava', 'rueda', 'cinta']
};
let hijos = 0;
const fallosAntesDeEjecucion = fallos;
for (const [prefijo, valores] of Object.entries(EN_TIEMPO_DE_EJECUCION)) {
  for (const v of valores) {
    hijos++;
    const k = prefijo + '.' + v;
    if (!(k in es) || !(k in ca)) {
      console.log('  FALLA ' + k + ' no está en los dos idiomas');
      fallos++;
    }
    /* Los ejes del radar llevan además su explicación. */
    if (prefijo === 'radar.eje') {
      const exp = k + '.explica';
      if (!String(es[exp] || '').trim() || !String(ca[exp] || '').trim()) {
        console.log('  FALLA ' + exp + ' está vacía o no existe');
        fallos++;
      }
    }
  }
}
comprueba('las ' + hijos + ' claves construidas en ejecución existen',
          fallos === fallosAntesDeEjecucion);

console.log('\n' + (fallos === 0
  ? 'OK las ' + claves.length + ' claves del HTML y las de ejecución'
  : fallos + ' FALLOS'));
process.exit(fallos === 0 ? 0 : 1);