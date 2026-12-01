/* El radar se veía con las claves CRUDAS en pantalla (Albert, 01/12/2026):
   «radar.eje.novedad», «radar.eje.profundidad»… en lugar de los nombres.

  La causa no era que faltaran traducciones: están, pero con OTRO prefijo.
   Hay dos radares:
     · el de perfil    → `radar.eje.variedad`, `radar.eje.fidelidad`…
     · el de descubrim. → `radarDesc.eje.novedad`, `radarDesc.eje.profundidad`…

   El front los pedía TODOS como `radar.eje.<clave>` con un `||` de emergencia:
       t('radar.eje.' + clave) || t('radarDesc.eje.' + clave)
   pero `t()` NUNCA devuelve vacío ni falso: si la clave no está, devuelve la
   clave misma. Así que el primer término siempre era verdadero y el segundo
   no llegaba a usarse JAMÁS.

   Uso: node tests/test_radar_idiomas.js   (desde la raíz de soundds/) */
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

/* ---------- 1) los dos radares tienen sus claves traducidas ---------- */
const I18N = fs.readFileSync(path.join(BASE, 'js', 'i18n.js'), 'utf8');
const es = I18N.split('ca: {')[0];
const ca = I18N.split('ca: {')[1] || '';
const clavesEn = txt => new Set([...txt.matchAll(/'([^']+)':/g)].map(x => x[1]));

const PERFIL = ['variedad', 'fidelidad', 'repeticion', 'descubrimiento',
                'decadas', 'generos'];
const DESCUBRE = ['novedad', 'exploracion', 'amplitud', 'profundidad',
                  'retorno', 'permanencia'];

console.log('claves de los dos radares:');
const esK = clavesEn(es), caK = clavesEn(ca);
for (const eje of PERFIL.concat(DESCUBRE)) {
  const pre = PERFIL.indexOf(eje) >= 0 ? 'radar.eje.' : 'radarDesc.eje.';
  const okEs = esK.has(pre + eje) && esK.has(pre + eje + '.explica');
  const okCa = caK.has(pre + eje) && caK.has(pre + eje + '.explica');
  comprueba(pre + eje + ' (nombre y explicación) en ES y CA', okEs && okCa,
            'ES ' + (okEs ? 'sí' : 'NO') + ', CA ' + (okCa ? 'sí' : 'NO'));
}

/* ---------- 2) el front compara el resultado con la clave pedida ----------
 * Sin esa comparación, el `||` de emergencia no salta nunca (ver arriba). */
console.log('el front sabe si una clave ha fallado:');
const nombre = APP.slice(APP.indexOf('function _radarNombreEje'),
                         APP.indexOf('function _radarDescripcion'));
comprueba('se encuentra _radarNombreEje', nombre.includes('function _radarNombreEje'));
comprueba('compara el resultado con la clave pedida antes de Emergenciar',
  /===?\s*(a|'[^']*'?\s*\+?\s*clave)/.test(nombre) && /return\s+clave/.test(nombre),
  nombre.slice(0, 500));

const expli = APP.slice(APP.indexOf('function _radarExplica'),
                        APP.indexOf('function _radarDescripcion'));
comprueba('se encuentra _radarExplica', expli.includes('function _radarExplica'));
comprueba('también compara antes de Emergenciar',
  /===?\s*a/.test(expli) || /n\s*===\s*[ab]/.test(expli));

/* ---------- 3) no queda ningún `t(...) || t(...)` suelto ---------- */
console.log('patrón peligroso en todo el frontal:');
/* Con concatenación dentro: t('pre.' + x) || t('otro'). Se busca el `|| t(`. */
const sospechosos = [];
APP.split('\n').forEach((l, n) => {
  if (/^\s*(\/\/|\*|\/\*)/.test(l)) return;            // comentarios, no cuentan
  if (/\|\|\s*t\(/.test(l) && /t\(['"][^)]*\+/.test(l)) {
    sospechosos.push((n + 1) + ': ' + l.trim());
  }
});
comprueba('no queda ningún t(concatenado) || t(...) sin comparar',
  sospechosos.length === 0, sospechosos.join(' | '));

/* ---------- 4) la lista de días del calendario no se ve en pantalla ----------
 * El nombre accesible del calendario llevaba los 56 días uno a uno y la clase
 * `.sr` (que debía ocultarlo) no existía en ningún CSS: se veía y desbordaba. */
console.log('el nombre accesible del calendario:');
const CSSBASE = fs.readFileSync(path.join(BASE, 'css', 'soundds.css'), 'utf8');
comprueba('la clase .sr está definida (oculta sin dejar de leerse)',
  /\.sr \{[^}]*clip-path:\s*inset\(50%\)/.test(CSSBASE));
const cal = APP.slice(APP.indexOf('rejilla.innerHTML = dias.map'),
                      APP.indexOf("if (texto) texto.textContent"));
comprueba('el texto accesible es un resumen, no los 56 días',
  /t\('graf\.calendarioAccesible'\)/.test(cal));
comprueba('ya no se lista día por día',
  !/d\.fecha \+ ':'/.test(cal));
comprueba('la clave del resumen existe en ES y CA',
  esK.has('graf.calendarioAccesible') && caK.has('graf.calendarioAccesible'));

if (fallos) {
  console.log('\nFALLAS: ' + fallos);
  process.exit(1);
}
console.log('\nOK los dos radares se traducen y las claves nunca se ven crudas');