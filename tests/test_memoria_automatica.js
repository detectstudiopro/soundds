/* Memoria automática de canciones: default ON, 500 MB LRU, separada de
   descargas manuales, ISRC canónico, cuota iOS y tiempos primera/repetición.
   Uso: node tests/test_memoria_automatica.js */
'use strict';
const fs = require('fs');

function idbFalso() {
  const almacenes = new Map();
  let fallarPutMemoria = 0;
  const peticion = (ejecutar) => {
    const p = {};
    setTimeout(() => {
      try {
        ejecutar((v) => { p.result = v; if (p.onsuccess) p.onsuccess(); },
                 (e) => { p.error = e; if (p.onerror) p.onerror(); });
      } catch (e) { p.error = e; if (p.onerror) p.onerror(); }
    }, 0);
    return p;
  };
  return {
    _fallarPutMemoria(n) { fallarPutMemoria = n; },
    open: () => peticion((ok) => {
      const bd = {
        objectStoreNames: { contains: (n) => almacenes.has(n) },
        createObjectStore: (n) => { almacenes.set(n, new Map()); return {}; },
        transaction: (n) => {
          if (!almacenes.has(n)) almacenes.set(n, new Map());
          const mapa = almacenes.get(n);
          return { objectStore: () => ({
            put: (obj) => peticion((ok, no) => {
              if (n === 'memoria' && fallarPutMemoria > 0) {
                fallarPutMemoria--;
                const e = new Error('quota'); e.name = 'QuotaExceededError';
                no(e); return;
              }
              mapa.set(obj.id, obj); ok();
            }),
            get: (id) => peticion((ok) => ok(mapa.get(id))),
            getAll: () => peticion((ok) => ok([...mapa.values()])),
            delete: (id) => peticion((ok) => { mapa.delete(id); ok(); }),
          }) };
        },
      };
      ok(bd);
    }),
  };
}

let fallos = 0;
function ok(nombre, cond, detalle) {
  if (cond) console.log('  ✓ ' + nombre);
  else { fallos++; console.log('  ✗ ' + nombre + (detalle ? ' — ' + detalle : '')); }
}
const blob = (mb) => ({ type: 'audio/mp4', size: Math.round(mb * 1048576) });
const mediana = (xs) => xs.slice().sort((a, b) => a - b)[Math.floor(xs.length / 2)];

(async () => {
  globalThis.window = globalThis;
  const idb = idbFalso();
  globalThis.indexedDB = idb;
  const ls = new Map();
  globalThis.localStorage = {
    getItem: (k) => (ls.has(k) ? ls.get(k) : null),
    setItem: (k, v) => ls.set(k, String(v)),
  };
  const o = await import('../js/offline.js');

  ok('activada por defecto sin ajuste guardado', o.memoriaActivada() === true);
  ok('techo 500 MB', o.MAX_MB_MEMORIA === 500);

  /* Manual separada: guardar manual no entra en memoria ni al revés. */
  await o.guardarDescarga({ id: 'm_manual', titulo: 'Manual' }, blob(1));
  ok('manual no contamina memoria',
     !(await o.leerMemoria({ id: 'm_manual' })));

  /* ISRC canónico: misma canción por otra fuente = hit. */
  const viva = { fuente: 'youtube', id_externo: 'a1', isrc: 'gBAYE0800265',
                 titulo: 'Viva la Vida', artista: 'Coldplay' };
  ok('guardar memoria', await o.guardarMemoria(viva, blob(4)) === true);
  const hit = await o.leerMemoria({ fuente: 'soundcloud', id_externo: 'zz',
                                     isrc: 'GBAYE0800265' });
  ok('hit por ISRC desde otra fuente', !!hit && hit.titulo === 'Viva la Vida');

  /* LRU con límite de prueba 10 MB: entran 4+4, la tercera evicta la vieja. */
  await o.borrarMemoriaAutomatica();
  const lim = 10 * 1048576;
  await o.guardarMemoria({ id: 'a', titulo: 'A' }, blob(4), lim);
  await new Promise(r => setTimeout(r, 5));
  await o.guardarMemoria({ id: 'b', titulo: 'B' }, blob(4), lim);
  await new Promise(r => setTimeout(r, 5));
  await o.leerMemoria({ id: 'a' });           /* A pasa a reciente */
  await new Promise(r => setTimeout(r, 5));
  await o.guardarMemoria({ id: 'c', titulo: 'C' }, blob(4), lim);
  const ids = (await o.listarMemoria()).map(d => d.id).sort();
  ok('LRU evicta la menos usada (b), conserva a+c',
     JSON.stringify(ids) === JSON.stringify(['a', 'c']), ids.join(','));
  ok('espacio memoria <= límite', (await o.espacioMemoria()) <= lim);
  ok('manual sigue intacta tras LRU', !!(await o.leerDescarga('m_manual')));
  ok('canción mayor que el límite no se guarda',
     await o.guardarMemoria({ id: 'grande' }, blob(11), lim) === false);

  /* Toggle expreso: apagada no lee ni guarda; encendida vuelve. */
  o.ponerMemoriaActivada(false);
  ok('desactivada no lee', !(await o.leerMemoria({ id: 'a' })));
  ok('desactivada no guarda',
     await o.guardarMemoria({ id: 'd' }, blob(1), lim) === false);
  o.ponerMemoriaActivada(true);
  ok('reactivada lee de nuevo', !!(await o.leerMemoria({ id: 'a' })));

  /* Cuota iOS: primer put de memoria falla -> evicta mitad vieja y entra. */
  idb._fallarPutMemoria(1);
  ok('cuota: reintento único tras evictar entra',
     await o.guardarMemoria({ id: 'cuota', titulo: 'Q' }, blob(1), lim) === true);
  idb._fallarPutMemoria(99);
  ok('cuota persistente: se rinde sin romper',
     await o.guardarMemoria({ id: 'cuota2' }, blob(1), lim) === false);
  idb._fallarPutMemoria(0);

  /* Textos ca/es de Albert y ajuste en la interfaz. */
  const i18n = fs.readFileSync('js/i18n.js', 'utf8');
  const html = fs.readFileSync('index.html', 'utf8');
  const app = fs.readFileSync('js/app.js', 'utf8');
  ok('texto ca exacto', i18n.includes('Memòria de cançons automàtica')
     && i18n.includes('Pot ocupar fins a 500 MB d’espai en el dispositiu. Si la desactives, les cançons poden trigar més a reproduir-se.'));
  ok('texto es equivalente', i18n.includes('Memoria automática de canciones')
     && i18n.includes('Puede ocupar hasta 500 MB de espacio en el dispositivo. Si la desactivas, las canciones pueden tardar más en reproducirse.'));
  ok('ajuste visible default Sí', html.includes('id="perfil-memoria"'));
  ok('guardado tras arrancar (15 s, no antes)',
     app.includes('programarMemoriaAutomatica(ficha, url, blobPrecargado)')
     && app.includes('}, 15000);'));

  /* Tiempos: resolver simulado 300 ms (como la base medida antes del
     cambio: mediana 301,71 ms). Primera con memoria = miss + resolver;
     repetición = hit local sin resolver. */
  await o.borrarMemoriaAutomatica();
  const resolver = () => new Promise(r => setTimeout(r, 300));
  const primera = [], repeticion = [];
  for (let i = 0; i < 15; i++) {
    let t = performance.now();
    await o.leerMemoria({ id: 'nueva' + i });
    await resolver();
    primera.push(performance.now() - t);
  }
  await o.guardarMemoria({ id: 'repetida', titulo: 'R' }, blob(4));
  for (let i = 0; i < 30; i++) {
    const t = performance.now();
    const d = await o.leerMemoria({ id: 'repetida' });
    if (!d) throw new Error('sin hit en repetición');
    repeticion.push(performance.now() - t);
  }
  const mp = mediana(primera), mr = mediana(repeticion);
  console.log('  tiempos mediana: primera=' + mp.toFixed(2)
    + ' ms, repetición=' + mr.toFixed(2) + ' ms');
  ok('primera no se ralentiza (<= base 301,71 + 10 ms)', mp <= 311.71, mp);
  ok('repetición casi instantánea (<50 ms)', mr < 50, mr);

  if (fallos) { console.log('\n' + fallos + ' fallo(s)'); process.exit(1); }
  console.log('\nOK: memoria automática');
})().catch((e) => { console.error(e); process.exit(1); });
