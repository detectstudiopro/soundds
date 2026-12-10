/* Reproducir una lista: ▶ debe sonar DIRECTA, y la canción debe pasar a la
   siguiente sola —incluso con la pantalla bloqueada en el iPhone, donde el
   evento «ended» no siempre llega (Albert, 01/12/2026).

   Uso: node tests/test_lista_y_salto.js   (desde la raíz de soundds/) */
'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
const I18N = fs.readFileSync(path.join(BASE, 'js', 'i18n.js'), 'utf8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* ---------- 1) ▶ de la lista reproduce directo ---------- */
console.log('reproducir una lista:');
const iRep = APP.indexOf('async function reproducirLista');
const iFin = APP.indexOf('\nasync function abrirLista', iRep);
const rep = APP.slice(iRep, iFin < 0 ? iRep + 2000 : iFin);
comprueba('se encuentra reproducirLista', rep.includes('async function reproducirLista'));
comprueba('NO abre la ventana del orden (esa era la que molestaba)',
  !/abrirOrdenLista\(/.test(rep), 'sigue llamando a abrirOrdenLista');
comprueba('monta la cola con la lista', /estado\.cola\s*=\s*canciones/.test(rep));
comprueba('y la hace sonar', /sonarFicha\(canciones\[0\]\)/.test(rep));
comprueba('avisa de qué está sonando', /listas\.reproduciendoLista/.test(rep));

console.log('elegir el orden (la excepción, con su propio botón):');
comprueba('hay botón «Elegir orden» en la lista abierta',
  /id="lista-orden"/.test(APP));
comprueba('y ese botón sí abre la ventana del orden',
  /\$\('lista-orden'\)\.onclick\s*=\s*\(\)\s*=>\s*abrirOrdenLista\(id\)/.test(APP));
comprueba('la ventana del orden sigue existiendo',
  /async function ponerListaEnOrden/.test(APP));

/* ---------- 2) el salto a la siguiente no se pierde ---------- */
console.log('salto a la siguiente:');
comprueba('hay respaldo por tiempo cuando «ended» no llega',
  /currentTime\s*>=\s*audio\.duration\s*-\s*0\.4/.test(APP));
comprueba('el respaldo solo salta si está sonando',
  /!audio\.paused\s*&&\s*audio\.duration/.test(APP.replace(/\n\s+/g, ' ')));
comprueba('el salto no se duplica (los dos caminos pueden coincidir)',
  /_ultimoSaltoAuto/.test(APP) && /ahora\s*-\s*_ultimoSaltoAuto\s*<\s*1500/.test(APP));
comprueba('siguienteAutomatico sigue existiendo',
  /function siguienteAutomatico\(\)/.test(APP));
comprueba('y «ended» sigue enganchado al reproductor',
  /onTrackEnded:\s*\(\)\s*=>\s*siguienteAutomatico\(\)/.test(APP));

/* ---------- 3) la clave del botón ---------- */
console.log('clave nueva:');
const es = I18N.split('ca: {')[0];
const ca = I18N.split('ca: {')[1] || '';
comprueba('listas.elegirOrden en ES y CA',
  /'listas\.elegirOrden':/.test(es) && /'listas\.elegirOrden':/.test(ca));

/* ---------- 4) ningún onclick/onchange asignado dos veces ----------
 * Es el patrón que más ha mordido: dos funciones para el mismo botón y la
 * segunda pisa la primera (pasó con el DJ, con la Ayuda y con el perfil). */
console.log('asignaciones duplicadas:');
const todas = [];
const lineasJS = APP.split('\n');
const porElemento = {};
lineasJS.forEach((l, n) => {
  const m = l.match(/\$\('([a-zA-Z0-9_-]+)'\)\.(onclick|onchange|oninput)\s*=/);
  if (m) {
    const clave = m[1] + '.' + m[2];
    (porElemento[clave] = porElemento[clave] || []).push(n + 1);
    todas.push(clave);
  }
});
const duplicados = Object.keys(porElemento).filter(k => porElemento[k].length > 1);
comprueba('ningún botón tiene dos manejadores', duplicados.length === 0,
          duplicados.map(k => k + ' en ' + porElemento[k].join(' y ')).join(' | '));

/* La Ayuda tiene UN solo cierre, y ese cierre sabe devolver el contenido. */
console.log('Ayuda y Novedades comparten un solo cierre:');
const APP_SIN = APP.replace(/\/\*[\s\S]*?\*\//g, '').replace(/\/\/[^\n]*/g, '');
comprueba('abrirNovedades no reasigna ayuda-cerrar',
  !/abrirNovedades[\s\S]{0,900}\$\('ayuda-cerrar'\)\.onclick/.test(APP_SIN));
comprueba('hay una variable para el contenido previo',
  /_ayudaPrevio/.test(APP));
comprueba('el cierre devuelve ese contenido',
  /_ayudaPrevio !== null[\s\S]{0,300}cuerpo\.innerHTML = _ayudaPrevio/.test(APP));
comprueba('perfil-bloqueo se rellena al abrir Config',
  /\$\('btn-perfil'\)\.onclick[\s\S]{0,600}perfil-bloqueo/.test(APP));

if (fallos) {
  console.log('\nFALLAS: ' + fallos);
  process.exit(1);
}
console.log('\nOK ▶ reproduce la lista directa, el salto no se pierde');
console.log('OK y no quedan botones con dos manejadores');

/* ---------- 5) el audio no puede cortarse con la pantalla bloqueada ----------
 * En el iPhone, si el reproductor entra en el grafo de WebAudio, iOS suspende
 * ese grafo al bloquear la pantalla y la música SE CORTA. Donde hace falta
 * medir, se mide SOLO si se puede copiar el sonido sin meterlo en el grafo. */
console.log('reproducción con la pantalla bloqueada:');
comprueba('hay una función para saber si se puede copiar el sonido',
  /function sePuedeCopiar\(\)/.test(APP));
comprueba('y se basa en captureStream',
  /captureStream/.test(APP_SIN));
const iAseg = APP.indexOf('function asegurarAnalizador');
const iFinAseg = APP.indexOf('\n}\n', iAseg);
const aseg = APP.slice(iAseg, iFinAseg < 0 ? iAseg + 3000 : iFinAseg);
comprueba('asegurarAnalizador acepta «pedido»',
  /function asegurarAnalizador\(pedido\)/.test(aseg));
comprueba('sin pedido y sin poder copiar, NO crea el grafo',
  /if \(!sePuedeCopiar\(\) && !pedido\) return;/.test(aseg.replace(/\n\s+/g, ' '))
  || /!sePuedeCopiar\(\) && !pedido/.test(aseg));
/* El modo disco era el que forzaba el grafo sin que nadie lo pidiera. */
const disco = APP.slice(APP.indexOf("if (m === 'disco') {"),
                        APP.indexOf("} else {", APP.indexOf("if (m === 'disco') {")));
comprueba('el modo disco NO fuerza el analizador sin más',
  /if \(sePuedeCopiar\(\)\) arrancarEcualizador\(\);/.test(disco),
  'sigue llamando a arrancarEcualizador sin condición');
/* Las tres cosas que el usuario abre A MANO sí lo piden. */
const eq = APP.slice(APP.indexOf('function eqAsegurar'), APP.indexOf('/* La cadena va ENTRE'));
const kar = APP.slice(APP.indexOf('// El analizador de la canción'), APP.indexOf('const r = await KaraokePuntos'));
const an = APP.slice(APP.indexOf('/* El analizador lo crea el ecualizador'), APP.indexOf("dom.nota.textContent"));
comprueba('el ecualizador (a mano) sí lo pide', /asegurarAnalizador\(true\)/.test(eq));
comprueba('el karaoke puntuado sí lo pide', /asegurarAnalizador\(true\)/.test(kar));
comprueba('el análisis (a mano) sí lo pide', /asegurarAnalizador\(true\)/.test(an));
comprueba('y cuando no se puede medir, se avisa',
  /aviso\(t\('an\.sinAudio'\), true\)/.test(APP_SIN));

if (fallos) {
  console.log('\nFALLAS: ' + fallos);
  process.exit(1);
}
console.log('\nOK ▶ reproduce la lista directa, el salto no se pierde');
console.log('OK y el audio no se corta con la pantalla bloqueada');

/* ---------- 6) «Descobrir» se entiende y «Ràdio» no pide permiso ---------- */
console.log('Descobrir y Ràdio (claridad):');
const iDesc = APP.indexOf('async function descubrirAhora');
const iFinDesc = APP.indexOf('\n}\n', iDesc);
const desc2 = APP.slice(iDesc, iFinDesc);
comprueba('Descobrir avisa de que está buscando',
  /descubrir\.preparando/.test(desc2));
comprueba('y ABRE la cola para ver qué va a sonar',
  /abrirCola\(\)/.test(desc2));

const iRa = APP.indexOf("$('esc-radio').onclick");
const iFinRa = APP.indexOf('\n};\n', iRa);
const rad = APP.slice(iRa, iFinRa);
comprueba('se encuentra el manejador de Ràdio', rad.includes('esc-radio'));
comprueba('sin canción sonando NO se rinde: coge una semilla',
  /radio\.sinCancionCoge/.test(rad));
comprueba('la semilla sale de la biblioteca (favoritos primero)',
  /biblioteca\.find\(c => favoritos\.has\(c\.id\)\)/.test(rad));
comprueba('y avisa de con cuál empieza',
  /aviso\(t\('radio\.sinCancionCoge'\)/.test(rad));
comprueba('también abre la cola', /abrirCola\(\)/.test(rad));

console.log('la cola se titula con lo que suena:');
comprueba('abrirCola pone el nombre de la lista en el título',
  /notifListaActual \|\| t\('cola\.siguientes'\)/.test(APP));

if (fallos) {
  console.log('\nFALLAS: ' + fallos);
  process.exit(1);
}
console.log('\nOK ▶ reproduce la lista directa, el salto no se pierde');
console.log('OK el audio no se corta con la pantalla bloqueada');
console.log('OK y «Descobrir»/«Ràdio» se entienden sin adivinar');
