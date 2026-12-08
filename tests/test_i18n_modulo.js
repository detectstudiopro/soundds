/* Prueba REAL del módulo de traducciones.

   No basta con que el fichero tenga sintaxis válida: `node --check` acepta
   una referencia a una variable que no existe, y el navegador se queda sin
   toda la interfaz al evaluar el módulo. Aquí se importa de verdad (con un
   navegador mínimo de mentira) y se comprueba:
     · que el módulo se evalúa sin errores,
     · que es y ca tienen exactamente las mismas claves,
     · que ninguna traducción está vacía,
     · que los huecos ({n}, {artista}…) coinciden en los dos idiomas.

   Uso: node tests/test_i18n_modulo.js   (desde la raíz de soundds/) */

'use strict';

globalThis.localStorage = { getItem: () => null, setItem: () => {} };
globalThis.document = {
  documentElement: { lang: 'es' },
  querySelectorAll: () => [],
  getElementById: () => null
};

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

const { TEXTOS } = await import('../js/i18n.js');

const es = Object.keys(TEXTOS.es);
const ca = Object.keys(TEXTOS.ca);
comprueba('el módulo se evalúa sin errores', !!TEXTOS && !!TEXTOS.es && !!TEXTOS.ca);
comprueba('es y ca tienen las mismas claves',
          es.length === ca.length && es.every(k => k in TEXTOS.ca),
          'es=' + es.length + ' ca=' + ca.length);
comprueba('hay un número razonable de claves', es.length > 600, String(es.length));

const vacias = es.filter(k => !String(TEXTOS.es[k]).trim() ||
                              !String(TEXTOS.ca[k]).trim());
comprueba('ninguna traducción está vacía', vacias.length === 0,
          vacias.slice(0, 5).join(', '));

const huecos = (texto) => (String(texto).match(/\{[\w.]+\}/g) || []).sort().join(',');
const distintos = es.filter(k => huecos(TEXTOS.es[k]) !== huecos(TEXTOS.ca[k]));
comprueba('los huecos coinciden en los dos idiomas', distintos.length === 0,
          distintos.slice(0, 5).join(', '));

// ---- t() rellena los huecos de verdad ----
// «Es de {artista}, que escuchas» tenía que salir con el nombre puesto. Antes
// el segundo parámetro se interpretaba como texto por defecto y el hueco se
// quedaba tal cual (Albert, 08/12/2026: «no me dice por qué me la pone»).
// el idioma por defecto del módulo es el español: no hace falta cambiarlo
// (cambiarIdioma() toca el DOM y aquí no hay).
const { t } = await import('../js/i18n.js');
const razon = t('sorp.artistas', { artista: 'Shakira' });
comprueba('t() rellena los huecos', razon === 'Es de Shakira, que escuchas',
          razon);
comprueba('t() no deja el hueco puesto', !/\\{.*\\}/.test(razon), razon);
comprueba('t() sin parámetros devuelve el texto',
          t('sorp.comunidad') === 'Lo escuchan otras casas', t('sorp.comunidad'));
comprueba('t() con clave ausente devuelve la clave',
          t('no.existe.esta.clave') === 'no.existe.esta.clave');
comprueba('t() con texto por defecto (cadena) lo usa',
          t('no.existe.esta.clave', 'por defecto') === 'por defecto');

console.log('\n' + (fallos === 0 ? 'OK las traducciones' : fallos + ' FALLOS'));
process.exit(fallos === 0 ? 0 : 1);
