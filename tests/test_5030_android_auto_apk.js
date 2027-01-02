/* 5.0.30: pont APK Android / Android Auto (Albert, 02/01/2027:
   «Crea la apk d'android... tots els botons q es poden veure a
   pantalla complerta» + auditoria quirúrgica).
   Dins l'APK, la web publica l'estat a window.SoundDSAndroid i rep
   ordres que criden les mateixes funcions de sempre. Fora de l'APK
   no hi ha pont: iPhone/CarPlay i navegador intactes.
   Uso: node tests/test_5030_android_auto_apk.js */
'use strict';
const fs = require('fs');
const path = require('path');
const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
const I18N = fs.readFileSync(path.join(BASE, 'js', 'i18n.js'), 'utf8');
let fallos = 0;
function ok(que, cond) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que); fallos++; }
}
ok('pont només si existeix SoundDSAndroid',
  APP.includes("typeof window.SoundDSAndroid.onState === 'function'"));
ok('ordres del cotxe a les funcions de sempre',
  APP.includes("accion === 'next') siguiente()")
  && APP.includes("accion === 'prev') anterior()")
  && APP.includes("accion === 'repeat') cicloRepetir()")
  && APP.includes('marcarFavorito(c)')
  && APP.includes("accion === 'queue' || accion === 'list') abrirCola()"));
ok('seek de la línia retallat a la durada real',
  APP.includes("Math.min((Number(arg) || 0) / 1000, Math.max(0, d - 0.2))"));
ok('estat amb durada/posició/cua/repeat/shuffle/like',
  APP.includes('durationMs: Math.round(dur * 1000)')
  && APP.includes('positionMs: Math.round(pos * 1000)')
  && APP.includes('repeat: estado.repeticion')
  && APP.includes('shuffle: !!estado.aleatorio')
  && APP.includes('queue: (estado.cola || [])'));
ok('posició publicada mai fora de la durada',
  APP.includes('Math.max(0, Math.min(posicionVisible() || 0, dur || 1e9))'));
ok('i18n ca/es aleatori', I18N.includes("'auto.aleatorioSi': 'Aleatorio activado'")
  && I18N.includes("'auto.aleatorioSi': 'Aleatori activat'"));
/* CarPlay intacte: el pont no toca MediaSession web. */
ok('MediaSession web sense canvis de seek a iOS',
  APP.includes("navigator.mediaSession.setActionHandler('previoustrack', anterior)"));
console.log(fallos === 0 ? 'TOT OK' : fallos + ' FALLOS');
process.exit(fallos ? 1 : 0);
