/* 5.0.22: «Cadillac solitario» (ya escuchada antes) corría muda
   0:22/3:35 (Albert, 31/12/2026). La vigía solo cazaba readyState<2 o
   duración absurda, y la detección de fragmentado solo miraba la marca
   mayor ftypdash/iso5/iso6: un fragmentado con marca mayor mp42/isom y
   dash entre las compatibles, o con cajas moof, se servía mudo. */
'use strict';
const fs = require('fs');
let fallas = 0;
const ok = (n, c) => { console.log((c ? '  ✓ ' : '  ✗ ') + n); if (!c) fallas++; };
const app = fs.readFileSync('js/app.js', 'utf8');
const off = fs.readFileSync('js/offline.js', 'utf8');

/* --- lògica real de esAudioFragmentado, extreta d'offline.js --- */
const i = off.indexOf('export async function esAudioFragmentado');
const j = off.indexOf('export async function leerDescarga', i);
const bloque = off.slice(i, j).replace('export async function', 'async function');
const esAudioFragmentado = new Function(bloque + '; return esAudioFragmentado;')();

function caja(tipo, carga) {
  const b = Buffer.alloc(8 + (carga || 0));
  b.writeUInt32BE(b.length, 0); b.write(tipo, 4, 'ascii');
  return b;
}
function ftyp(mayor, compatibles) {
  const marcas = [mayor].concat(compatibles || []);
  const b = Buffer.alloc(8 + marcas.length * 4);
  b.writeUInt32BE(b.length, 0); b.write('ftyp', 4, 'ascii');
  marcas.forEach((m, n) => b.write(m, 8 + n * 4, 'ascii'));
  return b;
}
const blob = (buf) => new Blob([buf], { type: 'audio/mp4' });

(async () => {
  ok('ftypdash clásico: fragmentado',
     await esAudioFragmentado(blob(Buffer.concat(
       [ftyp('dash', ['iso6']), caja('moov', 16), caja('moof', 16)]))));
  ok('marca mayor mp42 + dash compatible: fragmentado (el que se escapaba)',
     await esAudioFragmentado(blob(Buffer.concat(
       [ftyp('mp42', ['mp42', 'dash']), caja('moov', 16), caja('mdat', 64)]))));
  ok('isom + iso6 compatible: fragmentado',
     await esAudioFragmentado(blob(Buffer.concat(
       [ftyp('isom', ['isom', 'iso6']), caja('moov', 16), caja('mdat', 64)]))));
  ok('sin marca dash pero con moof: fragmentado',
     await esAudioFragmentado(blob(Buffer.concat(
       [ftyp('mp42', ['mp42', 'isom']), caja('moov', 16), caja('moof', 16),
        caja('mdat', 64)]))));
  ok('m4a normal mp42/isom + moov + mdat: NO fragmentado',
     !(await esAudioFragmentado(blob(Buffer.concat(
       [ftyp('mp42', ['mp42', 'isom']), caja('free', 8), caja('moov', 32),
        caja('mdat', 64)])))));
  ok('mp3 (sin ftyp): no fragmentado',
     !(await esAudioFragmentado(new Blob([Buffer.from('ID3xxxxxxx')],
       { type: 'audio/mpeg' }))));

  /* --- guardado/leído: nunca servir ni guardar la copia muda --- */
  ok('guardarMemoria rechaza fragmentado',
     off.includes('if (await esAudioFragmentado(blob)) return false;'));
  ok('descargar rechaza fragmentado',
     off.includes('esta copia no se puede guardar'));
  ok('precarga y memoria usan la detección central',
     (app.match(/offline\.esAudioFragmentado\(blob\)/g) || []).length >= 2);
  ok('leerMemoria sigue descartando la copia mala',
     off.includes('await esAudioFragmentado(d.audio)'));

  /* --- vigía de silencio medido + graf suspès --- */
  ok('vigía mide silencio digital sostenido',
     app.includes('rms < 0.0015') && app.includes('_mudoMuestras >= 8'));
  ok('vigía solo con volumen y sin fundidos/sueño/juego/trucada',
     app.includes('audio.volume > 0.05') && app.includes('!_enFundido')
     && app.includes('suenoFactorActual() > 0.5')
     && app.includes('_juegoFundido > 0.5'));
  ok('fallo de copia borra y re-resuelve sin memoria (camino existente)',
     app.includes('offline.borrarMemoria(c)')
     && app.includes('sinMemoria: true'));
  ok('graf suspès es desperta mentre sona, mai damunt trucada',
     app.includes('audioCtxDespertar(); } catch (e) {}')
     && app.includes("if (_interrupcionSistema) return;   /* llamada"));
  ok('MediaSession un solo dueño, sin elemento silencioso nuevo',
     !app.includes('silencioMantener2'));

  console.log(fallas ? 'FALLAS:' + fallas : 'OK 5.0.22 memoria muda');
  process.exit(fallas ? 1 : 0);
})();
