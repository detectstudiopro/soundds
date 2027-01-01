/* 5.0.26: Android Auto temps/barra + anterior/següent, sense ±10.
   Combinació comunitat: posició publicada + seekto + prev/next,
   seekbackward/seekforward null sempre. */
'use strict';
const fs=require('fs'),path=require('path');
const BASE=path.dirname(path.dirname(__filename));
const APP=fs.readFileSync(path.join(BASE,'js','app.js'),'utf8');
let f=0; const ok=(q,c)=>{console.log((c?'  OK  ':'  FALLA ')+q); if(!c)f++;};
const iPos=APP.indexOf('function publicarPosicionSistema()');
const pos=APP.slice(iPos,iPos+1400);
ok('posició publicada sense excepció Android', pos.includes('duration: dur') && !pos.includes('setPositionState(null)'));
const iPub=APP.indexOf('function publicarMediaSession');
const pub=APP.slice(iPub,iPub+9500);
ok('publicar: posició amb durada', pub.includes('duration: durSesion'));
ok('publicar: seekto handler només no-Android (5.0.27)', pub.includes("_esAndroid") && pub.includes("setActionHandler('seekto', null)"));
ok('seek null abans de previoustrack', pub.indexOf("'seekbackward', 'seekforward'") < pub.indexOf("'previoustrack', anterior"));
ok('cap seekforward amb handler', !/setActionHandler\('seekforward', \(/.test(APP));
ok('cap seekbackward amb handler', !/setActionHandler\('seekbackward', \(/.test(APP));
ok('pont crossfade reassert amb retard', APP.includes('reassert amb retard'));
ok('ràdio neteja posició (directe sense final)', /radPublicarSesion[\s\S]{0,1200}setPositionState\(null\)/.test(APP));
ok('finals sencers 5.0.24 intactes', APP.includes('function duracionFinReal()'));
console.log(f?f+' fallos':'todo verde'); process.exit(f?1:0);
