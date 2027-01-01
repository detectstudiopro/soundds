/* 5.0.25 (Albert 01/01/2027): finals sencers OK a 5.0.24, però Android
   Auto continua +10/-10. Causa: publicar posició/durada marca el mitjà
   «seekable» per a Chrome i AA tria ±10 tot i handlers seek a null.
   A Android no es publica posició; iOS/CarPlay intacte. */
'use strict';
const fs = require('fs'); const path = require('path');
const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
let fallos = 0;
function ok(q, c) { console.log((c ? '  OK  ' : '  FALLA ') + q); if (!c) fallos++; }
const iPos = APP.indexOf('function publicarPosicionSistema()');
const pos = APP.slice(iPos, iPos + 1600);
ok('publicarPosicionSistema: Android setPositionState(null) i return',
   /android[\s\S]{0,200}setPositionState\(null\)[\s\S]{0,80}return;/.test(pos));
ok('publicarPosicionSistema: iOS continua publicant durada',
   pos.includes('duration: dur'));
const iPub = APP.indexOf('function publicarMediaSession');
const pub = APP.slice(iPub, iPub + 9000);
ok('publicarMediaSession: Android no publica durada',
   pub.includes('if (_esAndroid && navigator.mediaSession.setPositionState)'));
ok('seek null abans de previoustrack a publicar',
   pub.indexOf("'seekbackward', 'seekforward'") < pub.indexOf("'previoustrack', anterior"));
const iPlay = APP.indexOf("audio.addEventListener('playing'");
const play = APP.slice(iPlay, iPlay + 2200);
ok('playing: seek null abans de previoustrack',
   play.indexOf("'seekbackward', 'seekforward'") < play.indexOf("'previoustrack', anterior"));
ok('playing: seekto null a Android', play.includes("setActionHandler('seekto', null)"));
ok('cap ruta registra seekforward amb handler',
   !/setActionHandler\('seekforward', \(/.test(APP));
ok('cap ruta registra seekbackward amb handler',
   !/setActionHandler\('seekbackward', \(/.test(APP));
ok('finals sencers 5.0.24 intactes', APP.includes('function duracionFinReal()'));
console.log(fallos ? fallos + ' fallos' : 'todo verde');
process.exit(fallos ? 1 : 0);
