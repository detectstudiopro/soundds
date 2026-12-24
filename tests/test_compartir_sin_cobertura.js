(async () => {
// Compartir enlace a SoundDS + copia temporal sin cobertura (24/12/2026).
// Condición dura de Albert: no ralentizar buscar->suena, sobre todo en
// estrangulamiento. La preparación nunca compite con la tocada.
const fs = require('fs'), assert = require('assert');
const app = fs.readFileSync('js/app.js', 'utf8');
const off = fs.readFileSync('js/offline.js', 'utf8');
const man = JSON.parse(fs.readFileSync('manifest.webmanifest', 'utf8'));

// Share target Android (GET, parámetros propios)
assert(man.share_target && man.share_target.method === 'GET', 'share_target GET');
assert.strictEqual(man.share_target.params.url, 'compartido_url');
assert(app.includes('enlaceCompartidoAlEntrar()'), 'se lee al entrar');
assert(app.includes("params.get('compartido_texto')"), 'texto compartido');
assert(app.includes('history.replaceState'), 'barra limpia tras compartir');
// Pegar enlace (iPhone) sigue y ahora guarda en biblioteca
assert(app.includes("id=\"enlace-guardar\""), 'botón guardar enlace');
assert(app.includes("api('/api/guardar', { ficha: c })"), 'guarda la ficha');

// Copia temporal: NO sale como fichero repartible
assert(!off.includes('exportarFichero'), 'sin exportar fichero');
assert(!app.includes('data-exportar-descarga'), 'sin botón exportar');
assert(off.includes('borrarTodas'), 'borrar todo');
assert(app.includes('descargas-borrar-todo'), 'botón borrar todo');
assert(app.includes("t('descargas.limite')"), 'límite claro en pantalla');
assert(off.includes('MAX_CANCIONES = 300') && off.includes('MAX_MB_TOTAL = 3000'),
       'límites 300 / 3 GB');

// Nunca competir con la tocada: freno + aborto al tocar
assert(app.includes('_esperarCalma'), 'freno de calma');
assert(app.includes('precargando.size'), 'espera a la precarga');
assert(app.includes('_prepararControl.abort()'), 'aborta al tocar');
const sonar = app.slice(app.indexOf('async function sonarFicha'));
assert(sonar.indexOf('_prepararControl.abort()') < 400,
       'el aborto va al principio de sonarFicha');
assert(off.includes('signal: senal'), 'descarga abortable');
// Una a una, no en paralelo
assert(!/prepararSinCobertura[\s\S]{0,2000}Promise\.all/.test(app),
       'preparar no va en paralelo');

// MediaSession intacta (sigue habiendo un solo publicador)
assert(app.includes('function publicarMediaSession'), 'MediaSession sigue');

// Paridad ca/es de las claves nuevas
global.localStorage = { getItem: () => null, setItem: () => {} };
global.document = { documentElement: {}, querySelectorAll: () => [] };
const { TEXTOS } = await import('../js/i18n.js');
['descargas.temporal', 'descargas.limite', 'descargas.prepararBiblioteca',
 'descargas.prepararCola', 'descargas.pararPreparar', 'descargas.preparando',
 'descargas.preparadas', 'descargas.nadaQuePreparar', 'descargas.borrarTodo',
 'descargas.borrarTodoSeguro', 'descargas.borradasTodas',
 'enlace.guardar', 'enlace.guardada'].forEach(k => {
  assert(TEXTOS.es[k], k + ' es');
  assert(TEXTOS.ca[k], k + ' ca');
});
assert(!TEXTOS.es['descargas.exportar'] && !TEXTOS.ca['descargas.exportar'],
       'claves de exportar fuera en los dos');
console.log('test_compartir_sin_cobertura OK');
})();
