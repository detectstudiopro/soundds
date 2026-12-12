/* Pruebas del CUADRO DE SELECCIÓN del «Digues el que vulguis» (4.1.0).

   Tras pedir con texto se abre un cuadro flotante con el mensaje del ánimo
   («T'he escollit…») y las canciones elegidas: tocar una la pone, hay
   «Modo aleatorio», «Crear lista» (Llista personalitzada 1, 2, 3…) y
   «No me gusta» (busca otra vez excluyendo las ya enseñadas).

   Uso: node tests/test_seleccion_ia.js   (desde soundds/)
*/
'use strict';

const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
const HTML = fs.readFileSync(path.join(BASE, 'index.html'), 'utf8');
const I18N = fs.readFileSync(path.join(BASE, 'js', 'i18n.js'), 'utf8');
const SERVIDOR = fs.readFileSync(path.join(BASE, 'servidor.py'), 'utf8');

let fallos = 0;
function ok(n, c, x) {
  if (c) { console.log('  OK  ' + n); return; }
  fallos++;
  console.log('  FALLA ' + n + (x ? ' -> ' + x : ''));
}

/* --- el cuadro existe en el HTML con sus tres botones --- */
ok('el cuadro existe', HTML.includes('id="experience-seleccion"'));
ok('el mensaje va DENTRO del cuadro', HTML.includes('id="experience-seleccion-msg"'));
ok('la lista de canciones va en el cuadro',
  HTML.includes('id="experience-seleccion-lista"'));
for (const id of ['exp-sel-aleatorio', 'exp-sel-crear', 'exp-sel-no', 'exp-sel-cerrar']) {
  ok('botón ' + id, HTML.includes('id="' + id + '"'));
}

/* --- el flujo: buscar, poner la primera, abrir el cuadro --- */
ok('la búsqueda pide la selección', APP.includes('async function expSelBuscar('));
ok('pide con excluir_ids (para «No me gusta»)', APP.includes('excluir_ids: _expSel.excluidos'));
ok('enviarPeticionIA manda al cuadro', APP.includes('await expSelBuscar(true)'));
ok('el cuadro se abre tras resolver', APP.includes('expSelAbrir(r, arranco, false)'));

/* --- tocar una canción la pone con la cola en su orden --- */
ok('expSelPoner existe', APP.includes('function expSelPoner(i)'));
ok('la cola del cuadro manda al tocar',
  APP.includes('estado.cola = _expSel.canciones;'));
ok('las filas son tocables', APP.includes("lista.querySelectorAll('.exp-sel-fila')"));

/* --- aleatorio --- */
ok('el botón aleatorio enciende el modo', APP.includes("estado.aleatorio = true"));

/* --- crear lista con nombre correlativo --- */
ok('crear lista pide el nombre base por idioma',
  APP.includes("t('experience.selNombreBase')"));
ok('crea la lista por la API', APP.includes("api('/api/listas', { nombre })"));
ok('añade cada canción a la lista', APP.includes("'/api/lista-anadir'"));
ok('avisa con el nombre creado', APP.includes("t('experience.selCreada'"));

/* --- no me gusta: acumula excluidos y vuelve a buscar --- */
ok('«No me gusta» acumula los ids enseñados',
  APP.includes('_expSel.excluidos = Array.from(new Set(['));
ok('y vuelve a buscar', APP.includes('await expSelBuscar(false)'));

/* --- el servidor sabe excluir --- */
ok('el servidor filtra excluir_ids', SERVIDOR.includes('excluir_ids'));
ok('el filtro pone mensajes en servidor', SERVIDOR.includes('mal = {str(x)[:40]'));

/* --- textos en los dos idiomas --- */
for (const k of ['experience.selAleatorio', 'experience.selCrear',
                 'experience.selNo', 'experience.selCreada',
                 'experience.selNombreBase', 'experience.selVacia']) {
  const veces = I18N.split("'" + k + "'").length - 1;
  ok(k + ' en es y ca (2)', veces === 2, 'veces=' + veces);
}

/* --- altavoz y DJ en el menú ⋯ (mismo lote 4.1.0) --- */
ok('el servidor devuelve la petición tal cual',
  SERVIDOR.includes('"peticion": peticion[:120]'));
ok('fila del DJ en el menú ⋯', HTML.includes('id="esc-menu-dj"'));
ok('fila del altavoz (oculta si no hay soporte)',
  HTML.includes('id="esc-menu-altavoz"'));
ok('el altavoz usa setSinkId', APP.includes('audio.setSinkId'));
ok('el DJ del menú conmuta el de verdad', APP.includes('djConmutar();'));
for (const k of ['esc.menuDj', 'esc.menuAltavoz']) {
  const veces = I18N.split("'" + k + "'").length - 1;
  ok(k + ' en es y ca (2)', veces === 2, 'veces=' + veces);
}

/* --- «No es la letra» ya existía: ahora tiene deshacer directo --- */
ok('el botón de la letra se vuelve Restaurar si está bloqueada',
  APP.includes("caja.textContent = bloqueada ? t('letra.restaurar')"));
ok('restaurar desbloquea y recarga', APP.includes('letraDesbloquear(c);'));
for (const k of ['letra.restaurar', 'letra.restaurada']) {
  const veces = I18N.split("'" + k + "'").length - 1;
  ok(k + ' en es y ca (2)', veces === 2, 'veces=' + veces);
}

/* --- batería 4.1.0: el botón de la letra nunca aparecía --- */
ok('la letra repinta el botón al acabar de cargar',
  APP.includes('letraNoEsPintar(c);\n  /* La barra de «compartir versos»'));
ok('el botón se ve también con letra plana',
  APP.includes('letraPalabras || letraLineas || letraPlana || bloqueada'));
ok('al quitar la letra el botón pasa a Restaurar en el acto',
  APP.includes('el botón pasa a «Restaurar» en el acto'));
ok('el panel repinta su mensaje al cambiar de idioma',
  APP.includes('function expSelRepintar()') && APP.includes("attributeFilter: ['lang']"));
ok('el servidor busca de más al excluir y recorta tras filtrar',
  SERVIDOR.includes('limite_devolver = limite')
  && SERVIDOR.includes('lista = lista[:limite_devolver]'));

console.log(fallos ? ('FALLAS:' + fallos) : 'OK');
process.exit(fallos ? 1 : 0);
