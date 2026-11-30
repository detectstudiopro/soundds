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

console.log('\n' + (fallos === 0 ? 'OK las traducciones' : fallos + ' FALLOS'));
process.exit(fallos === 0 ? 0 : 1);
