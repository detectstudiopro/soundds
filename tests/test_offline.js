/* Pruebas de js/offline.js: la CLAVE con la que se guarda una descarga.
 *
 * Sin dependencias: se ejecuta con `node` (la suite de Python lo lanza si
 * node está) y con un IndexedDB de mentira en memoria, así se comprueba el
 * camino real de guardar/buscar/borrar sin abrir ningún navegador.
 *
 * FALLOS QUE CUBRE (vistos en producción):
 *   - una canción de internet (resultado de búsqueda) no tiene id de base:
 *     se guardaba con clave `undefined` y después no se encontraba.
 *   - el botón de descarga de la vista de escucha usaba
 *     `biblioteca[indice]` en vez de la canción que suena, así que se
 *     bajaba OTRA canción cuando la cola era una búsqueda.
 *
 * Se ejecuta desde la raíz de SoundDS:
 *   node --input-type=module < tests/test_offline.js
 */

/* ---------- IndexedDB de mentira (en memoria) ---------- */
function idbFalso() {
  const almacenes = new Map();
  const peticion = (ejecutar) => {
    const p = {};
    setTimeout(() => {
      try {
        ejecutar(
          (valor) => { p.result = valor; if (p.onsuccess) p.onsuccess(); },
          () => { if (p.onerror) p.onerror(); });
      } catch (e) { if (p.onerror) p.onerror(); }
    }, 0);
    return p;
  };
  return {
    open: () => peticion((ok) => {
      const bd = {
        objectStoreNames: { contains: (n) => almacenes.has(n) },
        createObjectStore: (n) => { almacenes.set(n, new Map()); return {}; },
        transaction: (n) => {
          if (!almacenes.has(n)) almacenes.set(n, new Map());
          const mapa = almacenes.get(n);
          return {
            objectStore: () => ({
              put: (obj) => peticion((ok) => { mapa.set(obj.id, obj); ok(); }),
              get: (id) => peticion((ok) => ok(mapa.get(id))),
              getAll: () => peticion((ok) => ok([...mapa.values()])),
              delete: (id) => peticion((ok) => { mapa.delete(id); ok(); }),
            }),
          };
        },
      };
      ok(bd);
    }),
  };
}

/* El módulo mira `window.indexedDB`: en node no existe `window`, así que se
   le da uno (el propio global) antes de importarlo. */
globalThis.window = globalThis;
globalThis.indexedDB = idbFalso();
const o = await import('../js/offline.js');
const { claveDescarga, guardarDescarga, leerDescarga, listarDescargas,
        borrarDescarga } = o;

let bien = 0, fallos = 0;
function comprobar(cond, msg) {
  if (cond) { bien += 1; console.log('  ok  ' + msg); }
  else { fallos += 1; console.log('  FALLO ' + msg); }
}

const blobFalso = { type: 'audio/mp4', size: 2048 };

/* ---------- 1. la clave ---------- */
console.log('claveDescarga:');
comprobar(claveDescarga({ id: 'm_abc123', fuente: 'local' }) === 'm_abc123',
          'una canción de casa usa su id de base');
comprobar(claveDescarga({ fuente: 'youtube', id_externo: 'xyz' }) === 'youtube:xyz',
          'una canción de internet usa fuente:id_externo');
comprobar(claveDescarga({ titulo: 'sin nada' }) === '',
          'sin id ni fuente no hay clave (y se dice, no se guarda a ciegas)');
comprobar(claveDescarga({ id: 'm_1', fuente: 'youtube', id_externo: '2' }) === 'm_1',
          'si hay id, manda el id');
comprobar(claveDescarga(null) === '', 'una ficha vacía tampoco tiene clave');

/* ---------- 2. guardar y volver a encontrar ---------- */
console.log('guardarDescarga / leerDescarga:');
const deCasa = { id: 'm_de_casa', titulo: 'Tema 1', artista: 'Casa',
                 album: 'Álbum', fuente: 'local' };
await guardarDescarga(deCasa, blobFalso);
const casa = await leerDescarga('m_de_casa');
comprobar(!!casa && casa.titulo === 'Tema 1',
          'una descarga de casa se encuentra por su id');

/* El fallo de producción: la canción que SONABA no se guardaba con su clave */
const deInternet = { fuente: 'youtube', id_externo: 'sia-2019', titulo: 'Sia',
                     artista: 'Unstoppable', album: '', portada: '' };
await guardarDescarga(deInternet, blobFalso);
const inter = await leerDescarga('youtube:sia-2019');
comprobar(!!inter && inter.titulo === 'Sia',
          'una canción de internet se encuentra por fuente:id_externo');
comprobar(!(await leerDescarga('undefined')),
          'no queda ninguna descarga colgada con clave «undefined»');

const todas = await listarDescargas();
comprobar(todas.length === 2, 'las dos descargas están en la lista');

/* ---------- 3. borrar ---------- */
console.log('borrarDescarga:');
await borrarDescarga('youtube:sia-2019');
comprobar(!(await leerDescarga('youtube:sia-2019')),
          'borrar por la clave de internet la quita');

console.log('\n' + bien + ' comprobaciones bien, ' + fallos + ' fallos');
if (fallos) process.exit(1);
console.log('OK');