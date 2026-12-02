/* Las CINCO vistas del modo disco, en el orden que pidió Albert.

   «vista 1, Dalí (solo) con la carátula derritiéndose… vista 2, Cubo, carátula
   y debajo un cubo en 3d… vista 3, Lava… vista 4, rueda del tiempo… y yo
   pondría cassette, dentro de las vistas.» (01/12/2026)

   Aquí queda fijado que:
     · hay cinco vistas y en ESE orden;
     · cada una tiene su nombre en los dos idiomas;
     · el motor de la lava dibuja solo las tres que le tocan;
     · el HTML marca la vista inicial y el CSS enseña una vista cada vez
       (nada de dos cosas a la vez, que era la queja);
     · el cassette se MUEVE al panel del disco y vuelve al suyo.

   Uso: node tests/test_vistas_disco.js   (desde la raíz de soundds/) */
'use strict';
const fs = require('fs');
const path = require('path');

globalThis.localStorage = { getItem: () => null, setItem: () => {} };
globalThis.document = {
  documentElement: { lang: 'es' },
  querySelectorAll: () => [],
  getElementById: () => null
};

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
const HTML = fs.readFileSync(path.join(BASE, 'index.html'), 'utf8');
const CSS = fs.readFileSync(path.join(BASE, 'css', 'soundds-1x.css'), 'utf8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* el cuerpo de una función, como en test_cassette.js */
function cuerpo(nombre) {
  const i = APP.split('\n').findIndex(l =>
    l.startsWith('function ' + nombre + '(') ||
    l.startsWith('async function ' + nombre + '('));
  if (i < 0) return null;
  const lineas = APP.split('\n').slice(i);
  const fin = lineas.findIndex((l, k) => k > 0 && l === '}');
  return fin < 0 ? null : lineas.slice(0, fin + 1).join('\n');
}

(async function () {
  const { TEXTOS } = await import(path.join('file://', BASE, 'js', 'i18n.js'));

  console.log('las cinco vistas:');
  const bloque = APP.slice(APP.indexOf('const VISTAS_DISCO'),
                           APP.indexOf('let xVistaDisco'));
  const ids = [...bloque.matchAll(/id:\s*'([a-z]+)'/g)].map(m => m[1]);
  const claves = [...bloque.matchAll(/clave:\s*'([\w.]+)'/g)].map(m => m[1]);
  comprueba('hay cinco vistas', ids.length === 5, 'encontradas: ' + ids.length);
  comprueba('en el orden pedido: Dalí, Cubo, Lava, Rueda, Cassette',
            ids.join(',') === 'dali,cubo,lava,rueda,cinta', ids.join(','));
  comprueba('cada una tiene su clave de nombre', claves.length === 5);
  const faltan = claves.filter(k => !(k in TEXTOS.es) || !(k in TEXTOS.ca) ||
                                   !String(TEXTOS.es[k]).trim() ||
                                   !String(TEXTOS.ca[k]).trim());
  comprueba('los cinco nombres están en español y catalán', faltan.length === 0,
            faltan.join(', '));

  console.log('el motor dibuja solo las suyas:');
  const lava = fs.readFileSync(path.join(BASE, 'js', 'lava.js'), 'utf8');
  const escenas = [...lava.matchAll(/id:\s*'(\w+)',\s*clave/g)].map(m => m[1]);
  comprueba('cubo, lava y rueda', escenas.join(',') === 'cubo,lava,rueda',
            escenas.join(','));

  console.log('una vista cada vez:');
  const panel = /<div class="esc-panel" data-modo="disco" data-vista="dali">/
                .test(HTML);
  comprueba('el panel del disco arranca en la vista Dalí', panel);
  const ocultan = ['dali .x-disco-anillo', 'cubo .dali-lona',
                   'lava .x-disco-anillo', 'rueda .x-disco-anillo',
                   'cinta .x-lava-lona'];
  for (const o of ocultan) {
    const [vista, que] = o.split(' ');
    const sel = '.esc-panel[data-modo="disco"][data-vista="' + vista + '"] ' + que;
    comprueba('en ' + vista + ' se esconde ' + que,
              CSS.indexOf(sel) >= 0 && CSS.indexOf('display: none',
                CSS.indexOf(sel)) >= 0);
  }
  const reglaLena = '.esc-panel[data-modo="disco"][data-vista="lava"] .x-lava-lona';
  const iRegla = CSS.indexOf(reglaLena);
  comprueba('en Lava el lienzo llena el panel',
            iRegla >= 0 && CSS.slice(iRegla, iRegla + 260)
              .indexOf('position: absolute') >= 0);

  console.log('el cambio de vista:');
  const vista = cuerpo('xDiscoVista');
  comprueba('existe xDiscoVista', !!vista);
  if (vista) {
    comprueba('marca la vista en el panel', /panel\.dataset\.vista/.test(vista));
    comprueba('enciende el derretido solo en Dalí',
              /vista\.id === 'dali'\)\s*\{\s*xLavaParar\(\);\s*daliArrancar\(\)/
                .test(vista.replace(/\n\s*/g, ' ')));
    comprueba('pone la escena del motor que toca',
              /ESCENAS\.findIndex/.test(vista));
  }
  const prep = cuerpo('xDiscoPreparar');
  comprueba('el toque para cambiar está en el panel entero',
            prep && /x-disco'[\s\S]*addEventListener\('click', xVistaSiguiente\)/
              .test(prep.replace(/\s+/g, ' ')) ||
            (prep && /addEventListener\('click', xVistaSiguiente\)/.test(prep)));

  console.log('el cassette se mueve, no se duplica:');
  comprueba('existe cintaALlevar', APP.indexOf('function cintaALlevar()') > 0);
  comprueba('existe cintaDevolver', APP.indexOf('function cintaDevolver()') > 0);
  const modo = cuerpo('cambiarModoEscucha');
  comprueba('al salir del disco el cassette vuelve a su panel',
            modo && /cintaDevolver\(\)/.test(modo));

  if (fallos) {
    console.log('\nFALLAS: ' + fallos);
    process.exit(1);
  }
  console.log('\nOK las cinco vistas del modo disco, como las pidió Albert');
})();