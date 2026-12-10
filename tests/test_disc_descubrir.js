/* El disco que quedaba cortado, el «Descobrir» sin biblioteca y el
   «Coneix aquesta cançó» vacío (Albert, 01/12/2026).

   Uso: node tests/test_disc_descubrir.js   (desde la raíz de soundds/) */
'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
const CSS = fs.readFileSync(path.join(BASE, 'css', 'soundds-1x.css'), 'utf8');
const I18N = fs.readFileSync(path.join(BASE, 'js', 'i18n.js'), 'utf8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* ---------- 1) el disco no se corta por abajo ---------- */
console.log('modo disco (quedaba medio cortado):');
const iDisco = CSS.indexOf('.esc-panel[data-modo="disco"].activo');
const bloqueDisco = iDisco < 0 ? ''
  : CSS.slice(iDisco, CSS.indexOf('}', iDisco));
comprueba('se encuentra la regla del panel de disco activo', bloqueDisco.length > 0);
if (bloqueDisco) {
  comprueba('NO fuerza overflow: hidden (era lo que cortaba la lava)',
    !/overflow:\s*hidden/.test(bloqueDisco), bloqueDisco.trim());
  comprueba('se puede desplazar hacia abajo cuando no cabe',
    /overflow-y:\s*auto/.test(bloqueDisco));
  comprueba('y no se desborda hacia los lados',
    /overflow-x:\s*hidden/.test(bloqueDisco));
}

/* ---------- 2) «Descobrir» sin biblioteca: segunda oportunidad ---------- */
console.log('«Descobrir» sin nada en la biblioteca:');
const desc = APP.slice(APP.indexOf('async function descubrirAhora'),
                       APP.indexOf("if ($('esc-descubrir'))"));
comprueba('se encuentra descubrirAhora', desc.includes('async function descubrirAhora'));
comprueba('si no hay nada, prueba Novedades antes de rendirse',
  /api\/musica\/novedades/.test(desc));
comprueba('no se inventa nada: si sigue vacío, lo dice',
  /descubrir\.vacia/.test(desc));
comprueba('dice de dónde ha salido la lista',
  /descubrir\.novedades/.test(desc));

/* ---------- 3) «Coneix aquesta cançó» nunca queda vacío ---------- */
console.log('«Coneix aquesta cançó»:');
const ctx = APP.slice(APP.indexOf('async function abrirContextoCancion'),
                      APP.indexOf('function xContextoHTML'));
const anadir = APP.slice(APP.indexOf('async function ctxAnadirInternet'),
                         APP.indexOf('async function abrirContextoCancion'));
comprueba('se encuentra abrirContextoCancion', ctx.includes('async function abrirContextoCancion'));
comprueba('se encuentra ctxAnadirInternet', anadir.includes('async function ctxAnadirInternet'));
comprueba('la de fuera busca la biografía del artista',
  /api\/biografia/.test(anadir));
comprueba('enseña el resumen de la Wikipedia',
  /ctx\.segunWiki/.test(anadir));
comprueba('y un enlace para seguir leyendo',
  /ctx\.seguirLeyendo/.test(anadir));
/* Las dos ramas tienen que llamarla: con datos en casa y sin datos. */
const veces = (ctx.match(/ctxAnadirInternet\(/g) || []).length;
comprueba('se llama en las dos ramas (con datos y sin datos)', veces >= 2,
          'se llama ' + veces + ' veces');
comprueba('no deja la pantalla en blanco: pone el título y el artista',
  /esc\(c\.titulo/.test(ctx) && /esc\(artista\)/.test(ctx));

/* ---------- 4) las claves nuevas están traducidas ---------- */
console.log('claves nuevas:');
const es = I18N.split('ca: {')[0];
const ca = I18N.split('ca: {')[1] || '';
for (const k of ['descubrir.novedades', 'ctx.segunWiki', 'ctx.seguirLeyendo']) {
  const enEs = new RegExp("'" + k.replace('.', '\\.') + "':").test(es);
  const enCa = new RegExp("'" + k.replace('.', '\\.') + "':").test(ca);
  comprueba(k + ' en ES y CA', enEs && enCa,
            'ES ' + (enEs ? 'sí' : 'NO') + ', CA ' + (enCa ? 'sí' : 'NO'));
}

if (fallos) {
  console.log('\nFALLAS: ' + fallos);
  process.exit(1);
}
console.log('\nOK el disco no se corta, «Descobrir» busca fuera y el contexto');
console.log('OK nunca queda vacío');