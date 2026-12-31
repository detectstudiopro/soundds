/* 5.0.18: «Viva la Vida» repetida de memoria no sonaba (29/12/2026).
   Blob MP4 fragmentado (ftypdash) en Safari = NotSupportedError, tiempo
   corriendo en silencio, reintento cayendo en el mismo blob y salto a
   otra canción (El Canto del Loco). */
'use strict';
const fs = require('fs');
let fallas = 0;
const ok = (n, c) => { console.log((c ? '  ✓ ' : '  ✗ ') + n); if (!c) fallas++; };
const app = fs.readFileSync('js/app.js', 'utf8');
const off = fs.readFileSync('js/offline.js', 'utf8');
ok('no se guarda fragmentado en memoria (detección central 5.0.22)',
   app.includes('offline.esAudioFragmentado(blob)')
   && off.includes("marca === 'dash'"));
ok('blob incompleto no se guarda', app.includes('blob.size < total * 0.98'));
ok('fallo desde memoria borra la copia', app.includes('offline.borrarMemoria(c)'));
ok('reintento sin memoria y forzado', app.includes('sinMemoria: true'));
ok('sonarFicha salta memoria con sinMemoria', app.includes('opciones.sinMemoria'));
ok('origen marcado memoria/descarga/red',
   app.includes("_origenSonando = 'memoria'")
   && app.includes("'precarga' : 'red'"));
ok('tiempo no extrapola con error', app.includes('!audio.error && audio.readyState'));
ok('offline exporta borrarMemoria', off.includes('export async function borrarMemoria'));
ok('leerMemoria descarta copia corrupta', off.includes('d.audio.size !== d.bytes'));
console.log(fallas ? 'FALLAS:' + fallas : 'OK 5.0.18 memoria Viva la Vida');
process.exit(fallas ? 1 : 0);
