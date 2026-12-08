/* Prueba de los límites de descarga offline (js/offline.js).

   Comprueba la función pura limiteDeDescarga: no inventar, no pasarse del
   máximo de canciones, ni del espacio, ni bajarse una canción enorme.

   Uso: node tests/test_offline_limites.js   (desde soundds/)
*/
'use strict';

const importar = async (ruta) => import(ruta);

let fallos = 0;
function comprueba(nombre, cond, detalle) {
  if (cond) { console.log('  ✓ ' + nombre); }
  else { console.log('  ✗ ' + nombre + (detalle ? ' — ' + detalle : '')); fallos++; }
}

(async () => {
  const o = await importar('../js/offline.js');

  // una descarga ya existente no se repite
  const hay = [{ id: 'm_1', bytes: 3 * 1048576 }];
  const r1 = o.limiteDeDescarga(hay, { id: 'm_1' });
  comprueba('una canción ya descargada no se vuelve a bajar',
            !r1.ok && r1.motivo === 'descargas.yaEstaba', r1.motivo);

  // sin estar: se puede
  const r2 = o.limiteDeDescarga(hay, { id: 'm_2' });
  comprueba('una canción nueva se puede bajar', r2.ok === true);

  // lleno de canciones
  const muchas = [];
  for (let i = 0; i < 300; i++) muchas.push({ id: 'x' + i, bytes: 1048576 });
  const r3 = o.limiteDeDescarga(muchas, { id: 'nueva' });
  comprueba('con 300 canciones se niega',
            !r3.ok && r3.motivo === 'descargas.llenoCanciones', r3.motivo);

  // lleno de espacio
  const pesadas = [{ id: 'a', bytes: 3 * 1024 * 1048576 }];
  const r4 = o.limiteDeDescarga(pesadas, { id: 'nueva' });
  comprueba('con 3 GB se niega',
            !r4.ok && r4.motivo === 'descargas.llenoEspacio', r4.motivo);

  // canción demasiado larga (más de 30 MB estimados: ~31 min a 128 kbps)
  const r5 = o.limiteDeDescarga([], { id: 'larga', duracion: 2500 });
  comprueba('una canción de más de media hora se niega',
            !r5.ok && r5.motivo === 'descargas.muyGrande', r5.motivo);

  // canción normal: pasa
  const r6 = o.limiteDeDescarga([], { id: 'normal', duracion: 210 });
  comprueba('una canción normal pasa', r6.ok === true);

  // sin lista: pasa
  comprueba('sin descargas previas, pasa',
            o.limiteDeDescarga([], { id: 'q' }).ok === true);

  // cuánto queda
  const q = o.cuantoQueda(hay);
  comprueba('queda de verdad (299 canciones)',
            q.canciones === 299, 'dio ' + q.canciones);

  // --- avisos de espacio del móvil ---
  const GB = 1024 * 1048576;
  const e1 = o.avisoEspacio(4 * GB);
  comprueba('con 4 GB libres no avisa', e1.nivel === 'ok', e1.nivel);
  const e2 = o.avisoEspacio(500 * 1048576);
  comprueba('con 500 MB avisa de poco',
            e2.nivel === 'poco' && e2.motivo === 'descargas.movilPoco',
            e2.nivel + '/' + e2.motivo);
  const e3 = o.avisoEspacio(100 * 1048576);
  comprueba('con 100 MB avisa de lleno',
            e3.nivel === 'lleno' && e3.motivo === 'descargas.movilLleno',
            e3.nivel + '/' + e3.motivo);
  const e4 = o.avisoEspacio(0);
  comprueba('si no sabemos el espacio, no molesta', e4.nivel === 'ok', e4.nivel);

  if (fallos) {
    console.log('\n' + fallos + ' comprobación(es) fallida(s)');
    process.exit(1);
  }
  console.log('\nOK: los límites de descarga offline funcionan');
})().catch((e) => { console.error(e); process.exit(1); });
