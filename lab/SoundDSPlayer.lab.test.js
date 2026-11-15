import { describe, it, beforeEach, afterEach } from 'node:test';
import assert from 'node:assert/strict';
import { SoundDSPlayer, SoundDSState, PlaybackIntent } from './SoundDSPlayer.js';

/**
 * Simulador controlado de HTMLAudioElement para pruebas deterministas de laboratorio.
 * Cada llamada a play() queda vinculada a la fuente (src) vigente en el momento de invocarla,
 * evitando que resolver una promesa antigua mutile el estado de una pista nueva.
 */
class MockAudioElement {
  constructor() {
    this.src = '';
    this.paused = true;
    this.ended = false;
    this.readyState = 0; // 0: HAVE_NOTHING, 1: HAVE_METADATA, 2: HAVE_CURRENT_DATA, 3: HAVE_FUTURE_DATA, 4: HAVE_ENOUGH_DATA
    this.currentTime = 0;
    this.duration = 180;
    this.playbackRate = 1;
    this.error = null;
    this.listeners = new Map();
    this.playCallsCount = 0;
    this.playDeferreds = [];
  }

  addEventListener(event, fn) {
    if (!this.listeners.has(event)) this.listeners.set(event, new Set());
    this.listeners.get(event).add(fn);
  }

  removeEventListener(event, fn) {
    this.listeners.get(event)?.delete(fn);
  }

  emit(event) {
    const fns = this.listeners.get(event);
    if (!fns) return;
    for (const fn of [...fns]) fn();
  }

  removeAttribute(attr) {
    if (attr === 'src') this.src = '';
  }

  load() {
    this.ended = false;
    this.error = null;
    this.readyState = this.src ? 1 : 0;
  }

  play() {
    this.playCallsCount++;
    const boundSrc = this.src;
    return new Promise((resolve, reject) => {
      this.playDeferreds.push({ resolve, reject, boundSrc });
    });
  }

  resolveNextPlay(readyState = 4) {
    const deferred = this.playDeferreds.shift();
    if (!deferred) return;
    // Solo muta el elemento físico si la pista vigente sigue siendo la que originó este play()
    if (this.src === deferred.boundSrc) {
      this.paused = false;
      this.readyState = readyState;
    }
    deferred.resolve();
  }

  rejectNextPlay(error) {
    const deferred = this.playDeferreds.shift();
    if (!deferred) return;
    if (this.src === deferred.boundSrc) {
      this.paused = true;
    }
    deferred.reject(error);
  }

  pause() {
    this.paused = true;
  }
}

/* Descriptor original de `navigator`, guardado a nivel de módulo para poder
 * restaurarlo en afterEach (no puede vivir dentro de setupMockMediaSession:
 * allí no sería alcanzable desde el hook). */
let _descriptorNavOriginal = null;

function setupMockMediaSession() {
  const handlers = new Map();
  globalThis.MediaMetadata = class MediaMetadata {
    constructor(data) {
      Object.assign(this, data);
    }
  };
  /* Node 21+ expone `navigator` como propiedad de SOLO LECTURA en el objeto
   * global: asignarla con `globalThis.navigator = ...` lanza
   * «Cannot set property navigator of #<Object> which has only a getter» y la
   * suite entera falla antes de ejecutar una sola prueba. Se instala con
   * defineProperty, que es la única forma de sustituir una propiedad con
   * getter en el ámbito global. Se guarda el descriptor original para
   * restaurarlo y no dejar el global contaminado entre pruebas. */
  _descriptorNavOriginal = Object.getOwnPropertyDescriptor(globalThis, 'navigator');
  Object.defineProperty(globalThis, 'navigator', {
    value: {
    audioSession: { type: 'auto' },
    mediaSession: {
      playbackState: 'none',
      metadata: null,
      positionState: null,
      setActionHandler(action, fn) {
        if (fn) handlers.set(action, fn);
        else handlers.delete(action);
      },
      setPositionState(state) {
        this.positionState = state;
      },
      _triggerAction(action, details) {
        handlers.get(action)?.(details);
      },
      _hasAction(action) {
        return handlers.has(action);
      }
    }
    },
    configurable: true,
    writable: true
  });
  return handlers;
}

describe('Laboratorio SoundDSPlayer - FSM y Concurrencia', () => {
  let audio;
  let player;
  let stateHistory;

  beforeEach(() => {
    setupMockMediaSession();
    audio = new MockAudioElement();
    stateHistory = [];
    player = new SoundDSPlayer(audio, {
      onStateChange: (change) => stateHistory.push(change)
    });
  });

  afterEach(() => {
    if (_descriptorNavOriginal) {
      Object.defineProperty(globalThis, 'navigator', _descriptorNavOriginal);
    } else {
      delete globalThis.navigator;
    }
    if (player && !player.isDestroyed) {
      player.destroy();
    }
  });

  it('1. resolveMimeType extrae correctamente la extensión ignorando query strings', () => {
    assert.equal(player.resolveMimeType('https://cdn.soundds.com/covers/track-01.webp?token=123'), 'image/webp');
    assert.equal(player.resolveMimeType('https://cdn.soundds.com/covers/track-02.PNG?v=2'), 'image/png');
    assert.equal(player.resolveMimeType('https://cdn.soundds.com/covers/track-03.jpg?exp=999'), 'image/jpeg');
    assert.equal(player.resolveMimeType('https://cdn.soundds.com/covers/sin-extension'), 'image/jpeg');
  });

  it('2. Identidad inmutable de OperationToken frente a registro mutable runtime', async () => {
    const identity = await player.selectTrack({ audioUrl: 'https://cdn.test/a.mp3', title: 'A' }, { autoPlay: false });

    assert.equal(Object.isFrozen(identity), true);
    assert.equal(Object.isFrozen(identity.track), true);
    assert.throws(() => {
      identity.id = 999;
    }, TypeError);
  });

  it('3. Eventos residuales y resolución tardía de A no corrompen el estado de B', async () => {
    const promiseA = player.selectTrack({ audioUrl: 'https://cdn.test/a.mp3', title: 'A' });
    assert.equal(player.state, SoundDSState.LOADING);

    // Selecciona B antes de que A resuelva; B deja el elemento físico en pausa y readyState = 1
    const promiseB = player.selectTrack({ audioUrl: 'https://cdn.test/b.mp3', title: 'B' });

    // Resuelve la promesa antigua de A (boundSrc = a.mp3, distinto de b.mp3)
    audio.resolveNextPlay();
    await promiseA;

    // Simula señales tardías despachadas por el navegador mientras B sigue cargando
    audio.emit('playing');
    audio.emit('ended');

    // B debe mantenerse intacta en LOADING
    assert.equal(player.state, SoundDSState.LOADING);
    assert.equal(player.currentOperation.identity.track.title, 'B');

    // Ahora sí resuelve play() de B
    audio.resolveNextPlay();
    await promiseB;
    audio.emit('playing');

    assert.equal(player.state, SoundDSState.PLAYING);
  });

  it('4. Selecciones rápidas consecutivas (A -> B -> C): solo prevalece C', async () => {
    const pA = player.selectTrack({ audioUrl: 'https://cdn.test/a.mp3', title: 'A' });
    const pB = player.selectTrack({ audioUrl: 'https://cdn.test/b.mp3', title: 'B' });
    const pC = player.selectTrack({ audioUrl: 'https://cdn.test/c.mp3', title: 'C' });

    audio.resolveNextPlay();
    audio.resolveNextPlay();
    audio.resolveNextPlay();
    await Promise.all([pA, pB, pC]);

    audio.emit('playing');

    assert.equal(player.currentOperation.identity.track.title, 'C');
    assert.equal(player.state, SoundDSState.PLAYING);
    assert.equal(stateHistory.some((s) => s.state === SoundDSState.ERROR), false);
  });

  it('5. Pausa durante LOADING pasa a READY_PAUSED y detiene el arranque si play() resuelve tarde', async () => {
    const pA = player.selectTrack({ audioUrl: 'https://cdn.test/a.mp3', title: 'A' });
    assert.equal(player.state, SoundDSState.LOADING);

    player.pause();
    assert.equal(player.intent, PlaybackIntent.WANT_PAUSE);
    assert.equal(player.state, SoundDSState.READY_PAUSED);

    audio.resolveNextPlay();
    await pA;

    assert.equal(audio.paused, true);
    assert.equal(player.state, SoundDSState.READY_PAUSED);
  });

  it('6A. Pausa y reanudación con play() pendiente: resolución exitosa sin duplicar play()', async () => {
    const pA = player.selectTrack({ audioUrl: 'https://cdn.test/a.mp3', title: 'A' });
    assert.equal(audio.playCallsCount, 1);

    player.pause();
    assert.equal(player.state, SoundDSState.READY_PAUSED);

    const pResume = player.resume();
    assert.equal(player.intent, PlaybackIntent.WANT_PLAY);
    assert.equal(player.state, SoundDSState.LOADING);
    assert.equal(audio.playCallsCount, 1);

    audio.resolveNextPlay();
    await Promise.all([pA, pResume]);
    audio.emit('playing');

    assert.equal(player.state, SoundDSState.PLAYING);
    assert.equal(audio.paused, false);
  });

  it('6B. Pausa y reanudación con play() pendiente: rechazo por AbortError recupera automáticamente', async () => {
    const pA = player.selectTrack({ audioUrl: 'https://cdn.test/a.mp3', title: 'A' });
    assert.equal(audio.playCallsCount, 1);

    // Usuario pausa y luego reanuda mientras el primer play() sigue pendiente
    player.pause();
    const pResume = player.resume();
    assert.equal(player.intent, PlaybackIntent.WANT_PLAY);

    // El navegador rechaza el primer play() con AbortError debido al pause() intermedio
    audio.rejectNextPlay(Object.assign(new Error('The play() request was interrupted'), { name: 'AbortError' }));

    // Esperamos un microtask para que executePlayForOperation relance el play() de recuperación
    await Promise.resolve();
    assert.equal(audio.playCallsCount, 2);

    // Resuelve el segundo play() de recuperación
    audio.resolveNextPlay();
    await Promise.all([pA, pResume]);
    audio.emit('playing');

    assert.equal(player.state, SoundDSState.PLAYING);
    assert.equal(audio.paused, false);
  });

  it('7. Reanudar una pista ya iniciada y pausada conserva READY_PAUSED hasta confirmar playing', async () => {
    const pA = player.selectTrack({ audioUrl: 'https://cdn.test/a.mp3', title: 'A' });
    audio.resolveNextPlay();
    await pA;
    audio.emit('playing');
    assert.equal(player.state, SoundDSState.PLAYING);

    player.pause();
    assert.equal(player.state, SoundDSState.READY_PAUSED);
    assert.equal(player.currentOperation.runtime.hasStarted, true);

    stateHistory.length = 0;
    const pResume = player.resume();
    assert.equal(stateHistory.some((s) => s.state === SoundDSState.LOADING), false);

    audio.resolveNextPlay();
    await pResume;
    audio.emit('playing');
    assert.equal(player.state, SoundDSState.PLAYING);
  });

  it('8. Recuperación de BUFFERING exige readyState >= 3 (no sale con readyState === 2)', async () => {
    const pA = player.selectTrack({ audioUrl: 'https://cdn.test/a.mp3', title: 'A' });
    audio.resolveNextPlay();
    await pA;
    audio.emit('playing');
    assert.equal(player.state, SoundDSState.PLAYING);

    audio.readyState = 1;
    audio.emit('waiting');
    assert.equal(player.state, SoundDSState.BUFFERING);
    assert.equal(navigator.mediaSession.playbackState, 'playing');

    // Con readyState = 2 (HAVE_CURRENT_DATA) debe permanecer en BUFFERING
    audio.readyState = 2;
    audio.emit('playing');
    assert.equal(player.state, SoundDSState.BUFFERING);

    // Con readyState = 3 (HAVE_FUTURE_DATA) recupera PLAYING
    audio.readyState = 3;
    audio.emit('playing');
    assert.equal(player.state, SoundDSState.PLAYING);
  });

  it('9. Doble evento ended ejecuta onTrackEnded una única vez', async () => {
    player.destroy();

    let endedCalls = 0;
    player = new SoundDSPlayer(audio, {
      onTrackEnded: () => {
        endedCalls++;
      }
    });

    const pA = player.selectTrack({ audioUrl: 'https://cdn.test/a.mp3', title: 'A' });
    audio.resolveNextPlay();
    await pA;
    audio.emit('playing');

    audio.ended = true;
    audio.paused = true;
    audio.emit('ended');
    audio.emit('ended');

    assert.equal(player.state, SoundDSState.ENDED);
    assert.equal(endedCalls, 1);
  });

  it('10. Error irrecuperable transiciona a ERROR y fija WANT_PAUSE', async () => {
    player.destroy();

    let capturedError = null;
    player = new SoundDSPlayer(audio, {
      onError: (err) => {
        capturedError = err;
      }
    });

    const pA = player.selectTrack({ audioUrl: 'https://cdn.test/a.mp3', title: 'A' });
    audio.resolveNextPlay();
    await pA;
    audio.emit('playing');

    audio.error = { code: 4, message: 'MEDIA_ERR_SRC_NOT_SUPPORTED' };
    audio.emit('error');

    assert.equal(player.state, SoundDSState.ERROR);
    assert.equal(player.intent, PlaybackIntent.WANT_PAUSE);
    assert.equal(capturedError.code, 4);
  });

  it('11. Desmontaje y propiedad exclusiva de MediaSession entre instancias', () => {
    const audio2 = new MockAudioElement();
    const player2 = new SoundDSPlayer(audio2);

    assert.equal(navigator.mediaSession._hasAction('play'), true);

    player.destroy();
    assert.equal(navigator.mediaSession._hasAction('play'), true);

    player2.destroy();
    assert.equal(navigator.mediaSession._hasAction('play'), false);
  });
});
