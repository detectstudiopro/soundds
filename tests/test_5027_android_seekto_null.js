/* 5.0.27: foto cotxe Albert, 5.0.26 segueix ±10 sense temps.
   Variant: Android seekto null + seek± null, només prev/next,
   posició publicada; iOS/CarPlay seekto intacte. */
'use strict';
const fs=require('fs'),path=require('path');
const BASE=path.dirname(path.dirname(__filename));
const APP=fs.readFileSync(path.join(BASE,'js','app.js'),'utf8');
let f=0; const ok=(q,c)=>{console.log((c?'  OK  ':'  FALLA ')+q); if(!c)f++;};
const iPub=APP.indexOf('function publicarMediaSession');
const pub=APP.slice(iPub,iPub+10000);
ok('publicar Android seekto null', pub.includes("if (_esAndroid)") && pub.includes("setActionHandler('seekto', null)"));
ok('publicar iOS seekto handler', /setActionHandler\('seekto', \(d\)/.test(pub));
ok('posició publicada amb durada', pub.includes('duration: durSesion'));
ok('seek± null abans prev/next', pub.indexOf("'seekbackward', 'seekforward'") < pub.indexOf("'previoustrack', anterior"));
const iPlay=APP.indexOf("audio.addEventListener('playing'");
const play=APP.slice(iPlay,iPlay+3000);
ok('playing Android seekto null', play.includes("/android/i.test") && play.includes("setActionHandler('seekto', null)"));
ok('pont crossfade seekto null abans republicar', APP.includes("'seekbackward', 'seekforward', 'seekto'"));
ok('cap seek± amb handler', !/setActionHandler\('seek(forward|backward)', \(/.test(APP));
ok('finals sencers intactes', APP.includes('function duracionFinReal()'));
const iPos=APP.indexOf('function publicarPosicionSistema()');
ok('temps publicat també Android', APP.slice(iPos,iPos+1400).includes('duration: dur'));
console.log(f?f+' fallos':'todo verde'); process.exit(f?1:0);
