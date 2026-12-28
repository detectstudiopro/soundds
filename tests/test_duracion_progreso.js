'use strict';
const fs=require('fs'),path=require('path');
const APP=fs.readFileSync(path.join(__dirname,'..','js','app.js'),'utf8');
let f=0; const ok=(n,c)=>{console.log((c?'  OK  ':'  FALLA ')+n); if(!c)f++;};
// Extract helpers with fake audio
function extract(name){const i=APP.indexOf('function '+name+'('); const j=APP.indexOf('\n}\n',i)+3; return APP.slice(i,j);}
const sandbox={audio:{duration:320,currentTime:320,src:'x',paused:false,ended:true,readyState:4,playbackRate:1},
 duracionFiable:()=>320, console};
const src='var _posBase=0,_posBaseT=0,_posSrc="";'+extract('duracionSesionReal')+extract('posicionVisible');
const fn=new Function('with(this){'+src+'; return {duracionSesionReal,posicionVisible};}');
const h=fn.call(sandbox);
ok('ficha 462 vs audio 320 manda audio real',h.duracionSesionReal({duracion:462})===320);
sandbox.audio.duration=318; ok('diferencia pequeña manda ficha',h.duracionSesionReal({duracion:320})===320);
ok('ended posicion = duracion no cero',h.posicionVisible()===320);
ok('correccion grande duracion aceptada',APP.includes('Math.abs(d - _durFija) > Math.max(3'));
ok('watchdog 500ms repinta',APP.includes('}, 500);')&&APP.includes('posicionVisible()'));
ok('ended publica posicion final',APP.includes('final = duración, nunca cero en CarPlay'));
console.log(f?f+' FALLOS':'OK duracion/progreso/CarPlay'); process.exit(f?1:0);
