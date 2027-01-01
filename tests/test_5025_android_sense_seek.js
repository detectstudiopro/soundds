/* 5.0.25 superseded per 5.0.26: Albert vol temps + botons.
   Aquest test queda com a guardià que seek± mai té handler. */
'use strict';
const fs=require('fs'),path=require('path');
const APP=fs.readFileSync(path.join(path.dirname(path.dirname(__filename)),'js','app.js'),'utf8');
let f=0; const ok=(q,c)=>{console.log((c?'  OK  ':'  FALLA ')+q); if(!c)f++;};
ok('cap seekforward amb handler', !/setActionHandler\('seekforward', \(/.test(APP));
ok('cap seekbackward amb handler', !/setActionHandler\('seekbackward', \(/.test(APP));
ok('finals sencers intactes', APP.includes('function duracionFinReal()'));
console.log(f?f+' fallos':'todo verde'); process.exit(f?1:0);
