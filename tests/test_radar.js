/* Pruebas del bloque de gráficas del usuario (radar musical y ADN).
 *
 * Sin navegador ni dependencias: lo que se comprueba es que las claves que
 * usa `js/app.js` existen de verdad en los DOS idiomas. Una clave que falle
 * no da error: `t()` la devuelve tal cual y el usuario ve en pantalla
 * «radar.eje.variedad» en lugar de «Variedad», que es justo el tipo de fallo
 * que no se ve al abrir la aplicación.
 *
 * Se ejecuta con: node tests/test_radar.js
 */

import { readFileSync } from 'node:fs';

/* Navegador mínimo de mentira: `js/i18n.js` toca localStorage al cargarse.
   Es el mismo apaño que usa tests/test_i18n_modulo.js. */
globalThis.localStorage = { getItem: () => null, setItem: () => {} };
globalThis.document = {
  documentElement: { lang: 'es' },
  querySelectorAll: () => [],
  getElementById: () => null
};

const BASE = new URL('..', import.meta.url).pathname;

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

const { TEXTOS } = await import('../js/i18n.js');
const es = TEXTOS.es;
const ca = TEXTOS.ca;

/* 1. Las claves del radar y del ADN, escritas a mano en app.js.
 *    Los nombres de los seis ejes NO salen aquí: se componen en tiempo de
 *    ejecución (`t('radar.eje.' + clave)`), así que se comprueban aparte en
 *    el punto 2. */
const app = readFileSync(BASE + 'js/app.js', 'utf8');
const buscadas = [...new Set(
  [...app.matchAll(/\bt\(\s*'(radar|adn)(\.[\w.]+)'\s*\)/g)]
    .map(m => m[1] + m[2])
)].sort();
const esperadas = ['adn.albumes', 'adn.decadas', 'adn.generos',
                   'adn.sinDatos', 'radar.descripcion', 'radar.faltan',
                   'radar.vacio'];
comprueba('app.js usa exactamente estas claves de radar y adn',
          buscadas.length === esperadas.length &&
          esperadas.every(k => buscadas.includes(k)),
          'encontradas: ' + buscadas.join(', '));

const faltanEs = buscadas.filter(k => !(k in es));
const faltanCa = buscadas.filter(k => !(k in ca));
comprueba('todas existen en español', faltanEs.length === 0,
          faltanEs.join(', '));
comprueba('todas existen en catalán', faltanCa.length === 0,
          faltanCa.join(', '));

/* 2. Ninguna explicación de eje puede quedarse vacía: la misión exige que
 *    cada eje esté explicado, y el módulo de traducciones no lo comprueba
 *    porque ahí solo mira que el texto no esté en blanco. */
const ejes = ['variedad', 'fidelidad', 'repeticion', 'descubrimiento',
              'decadas', 'generos'];
const sinExplicaEs = ejes.filter(e => !String(es['radar.eje.' + e + '.explica'] || '').trim());
const sinExplicaCa = ejes.filter(e => !String(ca['radar.eje.' + e + '.explica'] || '').trim());
comprueba('los seis ejes están explicados en español',
          sinExplicaEs.length === 0, sinExplicaEs.join(', '));
comprueba('los seis ejes están explicados en catalán',
          sinExplicaCa.length === 0, sinExplicaCa.join(', '));

/* 3. El estado vacío tiene que decir QUÉ falta (la misión lo exige), y los
 *    dos idiomas deben pedir los mismos datos. */
for (const clave of ['radar.vacio', 'radar.faltan', 'radar.descripcion']) {
  const hEs = (String(es[clave]).match(/\{[\w]+\}/g) || []).sort().join(',');
  const hCa = (String(ca[clave]).match(/\{[\w]+\}/g) || []).sort().join(',');
  comprueba(clave + ' pide los mismos datos en los dos idiomas',
            hEs === hCa && hEs.length > 0, 'es=' + hEs + ' ca=' + hCa);
}

/* 4. Los textos que avisan de lo que NO se mide: la misión prohíbe presentar
 *    una inferencia como medición objetiva, así que tiene que estar dicho. */
const aviso = String(es['radar.sub']) + String(ca['radar.sub']);
comprueba('se advierte de que SoundDS no mide energía ni ritmo',
          /no (medimos|measurem|analiza)/i.test(aviso));

console.log('\n' + (fallos === 0 ? 'OK el radar y sus textos'
                                  : fallos + ' FALLOS'));
process.exit(fallos === 0 ? 0 : 1);