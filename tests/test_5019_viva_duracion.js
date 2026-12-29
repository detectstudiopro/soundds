/* 5.0.19: «Viva la Vida» seguía muda de memoria y la duración crecía
   sola (7:11 → 8:04, 29/12/2026). La 5.0.18 dejó de guardar MP4
   fragmentado, pero la copia vieja ya guardada se seguía sirviendo;
   Safari la «reproduce» en silencio sin dar error a tiempo, y su
   estimación de duración del fragmentado crece mientras suena. */
'use strict';
const fs = require('fs');
let fallas = 0;
const ok = (n, c) => { console.log((c ? '  ✓ ' : '  ✗ ') + n); if (!c) fallas++; };
const app = fs.readFileSync('js/app.js', 'utf8');
const off = fs.readFileSync('js/offline.js', 'utf8');
ok('offline valida fragmentado al leer memoria',
   off.includes('await esAudioFragmentado(d.audio)'));
ok('offline valida fragmentado al leer descarga',
   off.includes('esAudioFragmentado(d.audio)) {\n    await borrarDescarga'));
ok('helper exportado', off.includes('export async function esAudioFragmentado'));
ok('duración: manda la ficha si la estimación se aparta',
   app.includes('d > ficha * 1.12'));
ok('duración: corrección al alza no se acepta',
   app.includes('d < _durFija - Math.max(3, _durFija * 0.03)'));
ok('vigia de silenci present', app.includes('function vigiaSilencio()'));
ok('vigia dispara falloDeAudio', app.includes("e.name = 'NotSupportedError'"));
ok('origen precarga marcat', app.includes("'precarga' : 'red'"));
console.log(fallas ? 'FALLAS:' + fallas : 'OK 5.0.19 Viva duración y silencio');
process.exit(fallas ? 1 : 0);
