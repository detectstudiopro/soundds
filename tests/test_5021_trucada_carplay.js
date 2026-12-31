/* 5.0.21: trucada al cotxe (Albert, 31/12/2026): escoltava música a
   CarPlay, el trucaven i la música NO parava; la parava a mà i en
   penjar havia de tornar a donar al play. Causes: ningú escoltava la
   interrupció del sistema i la vigía de cobertura resucitava la
   cançó pausada als ~8 s, damunt la trucada. Ara: interrupció =
   pausa automàtica sense perdre la intenció, cap vigía resucita
   mentre duri, i en tornar la sessió a «active» reprèn sola. */
'use strict';
const fs = require('fs');
let fallas = 0;
const ok = (n, c) => { console.log((c ? '  ✓ ' : '  ✗ ') + n); if (!c) fallas++; };
const app = fs.readFileSync('js/app.js', 'utf8');

/* --- lògica real extreta, amb stubs --- */
const i = app.indexOf('function pausaPorInterrupcionSistema()');
const j = app.indexOf('/* La señal buena en iOS', i);
const bloque = app.slice(i, j);
function escenari(extra) {
  const env = {
    _interrupcionSistema: false, _ctxEstuvoInterrumpido: true,
    _quiereSonar: true, _micPidiendo: false,
    audio: { ended: false, currentSrc: 'x', paused: false },
    sonandoAhora: { id: 1 },
    player: { intent: 'WANT_PLAY', resume() { env.repr = (env.repr || 0) + 1; } },
    navigator: { audioSession: { state: 'interrupted' }, mediaSession: {} },
    audioCtx: null, window: {},
    pausaNuestra() { env.audio.paused = true; },
    publicarPosicionSistema() {}, actualizarBotonPlay() {},
  };
  Object.assign(env, extra || {});
  const fn = new Function(...Object.keys(env),
    bloque + '; return { pausaPorInterrupcionSistema, reanudarTrasInterrupcion,'
    + ' get flag() { return _interrupcionSistema; },'
    + ' get quiere() { return _quiereSonar; } };');
  return { env, api: fn(...Object.values(env)) };
}
let e = escenari();
e.api.pausaPorInterrupcionSistema();
ok('trucada: pausa automàtica', e.env.audio.paused === true && e.api.flag === true);
ok('trucada: intenció de sonar conservada', e.api.quiere === true);
e.api.reanudarTrasInterrupcion();
ok('durant la trucada NO reprèn', !e.env.repr && e.api.flag === true);
e.env.navigator.audioSession.state = 'active';
e.api.reanudarTrasInterrupcion();
ok('en penjar reprèn sola', e.env.repr === 1 && e.api.flag === false);

e = escenari({ _quiereSonar: false, player: { intent: 'WANT_PAUSE', resume() {} } });
e.api.pausaPorInterrupcionSistema();
ok('pausa a mà prèvia: la trucada no crea reanudació', e.api.flag === false);

/* --- guardes al codi --- */
ok('audioSession statechange escoltat',
   app.includes("navigator.audioSession.addEventListener('statechange'"));
ok('AudioContext interrupted escoltat (silenci i analitzador)',
   (app.match(/_ctxEstuvoInterrumpido = true/g) || []).length >= 2);
ok('pausa imposada pel sistema detectada (no nostra)',
   app.includes('Date.now() - _pausaNuestraEn < 1500'));
ok('vigía de cobertura no resucita durant la trucada',
   app.includes('&& !_interrupcionSistema) {')
   && app.includes('if (_interrupcionSistema) return;  /* llamada en curso'));
ok('pausa a mà cancela la reanudació',
   app.includes('_interrupcionSistema = false;  /* pausa a mano'));
ok('despertar del silenci no lluita amb la trucada',
   app.includes('if (_interrupcionSistema) return;  /* llamada: no pelear'));
ok('sense element silenciós en bucle nou',
   !app.includes("createElement('audio')") || app.includes('osc.frequency.value = 20'));
console.log(fallas ? 'FALLAS:' + fallas : 'OK 5.0.21 trucada CarPlay pausa i reprèn');
process.exit(fallas ? 1 : 0);
