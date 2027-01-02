/* 5.0.29: autoavance silencioso (Albert, vídeo CarPlay 02/01/2027:
   primera canción suena, al pasar automáticamente a la segunda queda
   sin audio corriendo minutos; tirar atrás/reiniciar la hace sonar).
   Causa: el fundido de final/automix bajaba el volumen ESCRIBIÉNDOLO
   como volumen de la persona (volPoner(0,06) => _volPuro=0,06) y la
   restauración dependía de que la rampa rAF acabara; en segundo
   plano/CarPlay la rampa se congela y la siguiente heredaba el mute.
   Ahora el fundido es un FACTOR que compone en volPoner() y se
   restaura siempre al entrar canción nueva (sonarFicha, reproducir,
   emptied, playing). Y la vigía de silencio medido vale para todo
   origen, no solo copias locales.
   Android Auto NO se toca: sigue ±10 con 5.0.27 en el coche de
   Albert; pendiente su elección tiempo+±10 o anterior/siguiente sin
   tiempo. iPhone/CarPlay botones perfectos según Albert.

   Uso: node tests/test_5029_autoavance_sonando.js */
'use strict';
const fs = require('fs');
const path = require('path');
const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');

let fallos = 0;
function ok(que, cond) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que); fallos++; }
}

/* Lógica pura: volPoner compone el factor sin tocar _volPuro. */
function motorVolumen() {
  const i = APP.indexOf('function volPoner(v)');
  const j = APP.indexOf('/* Cambiar el ajuste despacio');
  const cuerpo = APP.slice(i, j);
  const sandbox = {
    _volPuro: 1, _volUsuario: 1, _equilibrio: 1, _eqActivado: true,
    _juegoFundido: 1, _fundidoFactor: 1, _enFundido: false,
    suenoFactorActual: () => 1,
    audio: { volume: 1 },
  };
  const claves = Object.keys(sandbox);
  const fn = new Function(claves.join(','),
    cuerpo + '\nreturn { volPoner, fundidoReset, estado: () => ({'
    + ' puro: _volPuro, factor: _fundidoFactor, vol: audio.volume,'
    + ' setFactor: (f) => { _fundidoFactor = f; } }) };');
  return fn(...claves.map(k => sandbox[k]));
}

const m = motorVolumen();
m.volPoner(1);
ok('volumen normal 1', m.estado().vol === 1);
m.estado().setFactor(0.06);          /* fundido de final */
m.volPoner(m.estado().puro);         /* la vigía reaplica */
ok('en fundido suena bajo', Math.abs(m.estado().vol - 0.06) < 1e-9);
ok('el fundido NO escribe el volumen de la persona',
  m.estado().puro === 1);
m.fundidoReset();                    /* entra la siguiente */
ok('al entrar la siguiente, volumen restaurado',
  m.estado().vol === 1 && m.estado().factor === 1);

ok('fundido de vigía usa factor, no volPoner bajo',
  APP.includes('_fundidoFactor = Math.max(0.06, queda / 3.0);')
  && !APP.includes('volPoner(Math.min(_volPuro, vol))'));
ok('automix usa factor, no volPoner(1-k)',
  APP.includes('_fundidoFactor = Math.max(0, 1 - k);')
  && !APP.includes('volPoner(Math.max(0, 1 - k))'));
ok('sonarFicha y reproducir resetean el fundido',
  (APP.match(/fundidoReset\(\);   \/\* la nueva nunca hereda el fundido \*\//g) || []).length >= 2);
ok('emptied cancela rampa congelada y resetea',
  APP.includes('cancelAnimationFrame(AUTOMIX.rampa)')
  && APP.includes('AUTOMIX.cruzando = false;'));
ok('playing restaura si la nueva hereda factor bajo',
  APP.includes("if (_fundidoFactor < 1 && !_enFundido) fundidoReset();"));
ok('vigía de silencio medido para todo origen',
  APP.includes('const copiaLocal =')
  && APP.includes("canción muda corriendo (silencio medido)"));
ok('anterior sigue a la canción anterior (5.0.28 intacto)',
  APP.includes("setActionHandler('previoustrack', anterior)")
  && !APP.slice(APP.indexOf('function anterior()'),
                APP.indexOf('function pintarPlayerVaciaTiempos()'))
       .includes('seekTo'));
ok('Android Auto intacto: seekto null en Android (5.0.27)',
  APP.includes("setActionHandler('seekto', null)"));

if (fallos) { console.log('\n' + fallos + ' fallos'); process.exit(1); }
console.log('\nOK autoavance sonando');
