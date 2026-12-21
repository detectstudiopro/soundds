export const SoundDSState = Object.freeze({
  IDLE: 'IDLE',
  LOADING: 'LOADING',
  READY_PAUSED: 'READY_PAUSED',
  PLAYING: 'PLAYING',
  BUFFERING: 'BUFFERING',
  ENDED: 'ENDED',
  ERROR: 'ERROR'
});

export const PlaybackIntent = Object.freeze({
  WANT_PLAY: 'WANT_PLAY',
  WANT_PAUSE: 'WANT_PAUSE'
});

let activeMediaSessionOwner = null;

export class SoundDSPlayer {
  constructor(audioElement, options = {}) {
    if (!audioElement || typeof audioElement.play !== 'function' || typeof audioElement.pause !== 'function') {
      throw new Error('[SoundDS] Se requiere un elemento <audio> válido.');
    }

    this.player = audioElement;
    this.onTrackEnded = typeof options.onTrackEnded === 'function' ? options.onTrackEnded : null;
    this.onPrevious = typeof options.onPrevious === 'function' ? options.onPrevious : null;
    this.onNext = typeof options.onNext === 'function' ? options.onNext : null;
    this.onError = typeof options.onError === 'function' ? options.onError : null;
    this.onStateChange = typeof options.onStateChange === 'function' ? options.onStateChange : null;
    this.seekStep = Number.isFinite(options.seekStep) ? options.seekStep : 10;

    this.state = SoundDSState.IDLE;
    this.intent = PlaybackIntent.WANT_PAUSE;

    this.operationSequence = 0;
    this.currentOperation = null;
    this.isDestroyed = false;

    this.boundListeners = {};

    this.initAudioSession();
    /* Un solo dueño de la MediaSession: si la app la gestiona (metadatos,
       handlers y posición), el Player no debe reclamarla ni publicar
       posición por su cuenta. Dos escritores = parpadeo en iOS. */
    if (options.mediaSession !== false) this.claimMediaSessionOwnership();
    this.bindDomSignals();
  }

  initAudioSession() {
    if (typeof navigator !== 'undefined' && 'audioSession' in navigator) {
      try {
        navigator.audioSession.type = 'playback';
      } catch {
        // Ignorado en navegadores sin soporte de Audio Session API
      }
    }
  }

  claimMediaSessionOwnership() {
    if (typeof navigator === 'undefined' || !('mediaSession' in navigator)) return;

    activeMediaSessionOwner = this;

    const handlers = [
      ['play', () => {
        if (activeMediaSessionOwner === this) this.resume();
      }],
      ['pause', () => {
        if (activeMediaSessionOwner === this) this.pause();
      }],
      ['previoustrack', () => {
        if (activeMediaSessionOwner === this && this.onPrevious) {
          this.onPrevious(this.currentOperation?.identity || null);
        }
      }],
      ['nexttrack', () => {
        if (activeMediaSessionOwner === this && this.onNext) {
          this.onNext(this.currentOperation?.identity || null);
        }
      }],
      ['seekto', (details) => {
        if (activeMediaSessionOwner === this && details?.seekTime != null) {
          this.seekTo(details.seekTime);
        }
      }],
      ['seekforward', (details) => {
        if (activeMediaSessionOwner === this) {
          const offset = details?.seekOffset || this.seekStep;
          this.seekTo(this.player.currentTime + offset);
        }
      }],
      ['seekbackward', (details) => {
        if (activeMediaSessionOwner === this) {
          const offset = details?.seekOffset || this.seekStep;
          this.seekTo(this.player.currentTime - offset);
        }
      }]
    ];

    for (const [action, handler] of handlers) {
      try {
        navigator.mediaSession.setActionHandler(action, handler);
      } catch {
        // Acción no soportada por este navegador
      }
    }
  }

  releaseMediaSessionOwnership() {
    if (typeof navigator === 'undefined' || !('mediaSession' in navigator)) return;
    if (activeMediaSessionOwner !== this) return;

    activeMediaSessionOwner = null;
    const actions = ['play', 'pause', 'previoustrack', 'nexttrack', 'seekto', 'seekforward', 'seekbackward'];
    for (const action of actions) {
      try {
        navigator.mediaSession.setActionHandler(action, null);
      } catch {}
    }
  }

  bindDomSignals() {
    const signals = [
      'loadedmetadata',
      'canplay',
      'playing',
      'waiting',
      'stalled',
      'pause',
      'ended',
      'error',
      'timeupdate',
      'ratechange',
      'seeked'
    ];

    for (const signal of signals) {
      const handler = () => this.reconcile(signal);
      this.boundListeners[signal] = handler;
      this.player.addEventListener(signal, handler);
    }
  }

  transitionTo(nextState, operation = this.currentOperation) {
    if (this.state === nextState) return;
    const prevState = this.state;
    this.state = nextState;

    this.syncMediaSessionPlaybackState();

    if (this.onStateChange) {
      this.onStateChange({
        prevState,
        state: nextState,
        intent: this.intent,
        operationId: operation ? operation.identity.id : null
      });
    }
  }

  syncMediaSessionPlaybackState() {
    if (typeof navigator === 'undefined' || !('mediaSession' in navigator)) return;
    if (activeMediaSessionOwner !== this) return;

    const isEffectivelyActive =
      this.state === SoundDSState.PLAYING ||
      this.state === SoundDSState.BUFFERING ||
      (this.state === SoundDSState.LOADING && this.intent === PlaybackIntent.WANT_PLAY);

    navigator.mediaSession.playbackState = isEffectivelyActive ? 'playing' : 'paused';
  }

  syncPositionState() {
    if (typeof navigator === 'undefined' || !('mediaSession' in navigator)) return;
    if (activeMediaSessionOwner !== this) return;
    if (typeof navigator.mediaSession.setPositionState !== 'function') return;

    const { duration, currentTime, playbackRate } = this.player;
    if (!Number.isFinite(duration) || duration <= 0) return;

    const safePosition = Math.max(0, Math.min(currentTime, duration));

    try {
      navigator.mediaSession.setPositionState({
        duration,
        playbackRate: playbackRate || 1,
        position: safePosition
      });
    } catch {}
  }

  reconcile(signal = 'manual') {
    if (this.isDestroyed) return;

    const op = this.currentOperation;
    if (!op) {
      this.transitionTo(SoundDSState.IDLE, null);
      return;
    }

    if (this.state === SoundDSState.ENDED || this.state === SoundDSState.ERROR) {
      return;
    }

    const { runtime, identity } = op;
    const { paused, ended, readyState, error } = this.player;

    // 1. Error irrecuperable del medio (ignorando MEDIA_ERR_ABORTED = 1)
    if (error && error.code !== 1) {
      this.intent = PlaybackIntent.WANT_PAUSE;
      this.transitionTo(SoundDSState.ERROR, op);
      if (this.onError) {
        this.onError(error, identity);
      }
      return;
    }

    // 2. Finalización idempotente de pista
    if (
      ended === true &&
      (runtime.hasStarted || this.state === SoundDSState.PLAYING || this.state === SoundDSState.BUFFERING)
    ) {
      if (!runtime.endedHandled) {
        runtime.endedHandled = true;
        this.intent = PlaybackIntent.WANT_PAUSE;
        this.transitionTo(SoundDSState.ENDED, op);
        if (this.onTrackEnded) {
          this.onTrackEnded(identity);
        }
      }
      return;
    }

    // 3. Intención de PAUSA (WANT_PAUSE)
    if (this.intent === PlaybackIntent.WANT_PAUSE) {
      if (this.state === SoundDSState.LOADING) {
        if (!paused) this.player.pause();
        this.transitionTo(SoundDSState.READY_PAUSED, op);
        return;
      }

      if (paused) {
        this.transitionTo(SoundDSState.READY_PAUSED, op);
      } else {
        this.player.pause();
      }
      return;
    }

    // 4. Intención de REPRODUCCIÓN (WANT_PLAY)
    if (this.intent === PlaybackIntent.WANT_PLAY) {
      if (signal === 'loadedmetadata' || signal === 'timeupdate' || signal === 'seeked' || signal === 'ratechange') {
        this.syncPositionState();
      }

      // Recuperación desde BUFFERING exige readyState >= 3 (HAVE_FUTURE_DATA)
      if (this.state === SoundDSState.BUFFERING) {
        if (!paused && readyState >= 3 && signal !== 'waiting' && signal !== 'stalled') {
          this.transitionTo(SoundDSState.PLAYING, op);
          this.syncPositionState();
        }
        return;
      }

      // Arranque inicial o reanudación desde READY_PAUSED: admite readyState >= 2 (HAVE_CURRENT_DATA)
      const hasCurrentData = readyState >= 2;
      const isPlayingConfirmed = !paused && (runtime.playResolved || signal === 'playing') && hasCurrentData;

      if (isPlayingConfirmed && signal !== 'waiting' && signal !== 'stalled') {
        runtime.hasStarted = true;
        this.transitionTo(SoundDSState.PLAYING, op);
        this.syncPositionState();
        return;
      }

      // Si ya estaba reproduciéndose y sufre falta de datos, pasa a BUFFERING
      if (runtime.hasStarted && (signal === 'waiting' || signal === 'stalled' || readyState < 3)) {
        if (!paused && this.state === SoundDSState.PLAYING) {
          this.transitionTo(SoundDSState.BUFFERING, op);
        }
        return;
      }

      if (!runtime.hasStarted) {
        this.transitionTo(SoundDSState.LOADING, op);
      }
    }
  }

  resolveMimeType(url, explicitType) {
    if (explicitType) return explicitType;
    if (!url) return 'image/jpeg';

    const cleanUrl = url.split('?')[0].toLowerCase();
    if (cleanUrl.endsWith('.webp')) return 'image/webp';
    if (cleanUrl.endsWith('.png')) return 'image/png';
    if (cleanUrl.endsWith('.jpg') || cleanUrl.endsWith('.jpeg')) return 'image/jpeg';
    return 'image/jpeg';
  }

  updateMetadata(track) {
    if (typeof navigator === 'undefined' || !('mediaSession' in navigator)) return;
    if (activeMediaSessionOwner !== this) return;
    if (typeof MediaMetadata === 'undefined') return;

    /* El reproductor es genérico: el laboratorio le pasa los campos en inglés
       (title/artist/coverUrl) y la app en español (titulo/artista/portada).
       Se aceptan los dos. Hasta ahora la app publicaba aquí «Pista sin
       título · Artista desconocido», porque solo se miraban los ingleses.
       Incidencia del 29/11/2026. */
    const titulo = track.title || track.titulo || '';
    const artista = track.artist || track.artista || '';

    /* La portada que se manda al reproductor del sistema tiene que ser una
       dirección DE ESTE SERVIDOR. Si es una dirección de internet cualquiera
       —o un `data:`— el sistema se la va a buscar fuera, y en el iPhone eso
       acababa abriendo otra cosa en lugar de volver a SoundDS (incidencia
       del 29/11/2026, vista en dos iPhone distintos). */
    const portada = track.coverUrl || track.portada || '';
    const portadaSegura = (typeof portada === 'string' && portada
                           && !/^[a-zA-Z][a-zA-Z0-9+.-]*:/.test(portada)
                           && !portada.startsWith('//'))
      ? portada : null;
    const artwork = portadaSegura
      ? [{
          src: portadaSegura,
          sizes: track.coverSize || '512x512',
          type: this.resolveMimeType(portadaSegura, track.coverMimeType)
        }]
      : [];

    navigator.mediaSession.metadata = new MediaMetadata({
      title: titulo || 'Pista sin título',
      artist: artista || 'Artista desconocido',
      album: track.album || 'SoundDS',
      artwork
    });
  }

  createOperation(track) {
    return {
      identity: Object.freeze({
        id: ++this.operationSequence,
        track: Object.freeze({ ...track }),
        createdAt: Date.now()
      }),
      runtime: {
        playInFlight: false,
        playPromise: null,
        playResolved: false,
        hasStarted: false,
        endedHandled: false
      }
    };
  }

  async selectTrack(track, options = {}) {
    if (this.isDestroyed || !track?.audioUrl) return null;

    const autoPlay = options.autoPlay !== false;
    const op = this.createOperation(track);

    this.currentOperation = op;
    this.intent = autoPlay ? PlaybackIntent.WANT_PLAY : PlaybackIntent.WANT_PAUSE;
    this.transitionTo(SoundDSState.LOADING, op);

    this.player.pause();
    /* Vaciar solo si HAY algo: `load()` sin `src` es justo el error «The
       operation is not supported.» que dejaba a Albert con la canción parada
       en el iPhone (11/12/2026). */
    if (this.player.src || this.player.currentSrc) {
      this.player.removeAttribute('src');
      this.player.load();
    }

    if (this.currentOperation !== op || this.isDestroyed) {
      return op.identity;
    }

    this.player.src = track.audioUrl;
    this.updateMetadata(track);
    this.player.load();

    if (this.intent === PlaybackIntent.WANT_PAUSE) {
      this.reconcile('select_paused');
      return op.identity;
    }

    await this.executePlayForOperation(op);
    return op.identity;
  }

  async executePlayForOperation(op) {
    if (this.currentOperation !== op || this.isDestroyed) return;

    if (op.runtime.playInFlight && op.runtime.playPromise) {
      return op.runtime.playPromise;
    }

    op.runtime.playInFlight = true;

    const playPromise = (async () => {
      try {
        await this.player.play();

        if (this.currentOperation !== op || this.isDestroyed) return;

        op.runtime.playResolved = true;

        if (this.intent === PlaybackIntent.WANT_PAUSE) {
          this.player.pause();
          this.reconcile('play_resolved_while_paused');
          return;
        }

        this.reconcile('play_resolved');
      } catch (err) {
        if (this.currentOperation !== op || this.isDestroyed) return;

        if (err?.name === 'NotAllowedError') {
          // iOS/Safari no deja arrancar el audio sin un toque del usuario
          // (sobre todo tras un `await`: el gesto «se enfría»). Antes se
          // quedaba en pausa SIN AVISAR y Albert veía silencio total
          // (12/12/2026: «no arranca ni reproduce nada»). Se avisa y se
          // queda pausada: el toque en ▶ ya funciona porque sí es gesto.
          this.intent = PlaybackIntent.WANT_PAUSE;
          this.transitionTo(SoundDSState.READY_PAUSED, op);
          if (this.onError) this.onError(err, op.identity);
        } else if (err?.name === 'AbortError') {
          // Si fue abortado pero la intención actual sigue siendo WANT_PLAY, reintentamos cleanly tras liberar playInFlight
          if (this.intent === PlaybackIntent.WANT_PLAY) {
            op.runtime.playInFlight = false;
            op.runtime.playPromise = null;
            return this.executePlayForOperation(op);
          }
        } else {
          this.intent = PlaybackIntent.WANT_PAUSE;
          this.transitionTo(SoundDSState.ERROR, op);
          if (this.onError) this.onError(err, op.identity);
        }
      } finally {
        if (op.runtime.playPromise === playPromise) {
          op.runtime.playInFlight = false;
          op.runtime.playPromise = null;
        }
      }
    })();

    op.runtime.playPromise = playPromise;
    return playPromise;
  }

  pause() {
    if (this.isDestroyed || !this.currentOperation) return;
    if (this.state === SoundDSState.ENDED || this.state === SoundDSState.ERROR) return;

    this.intent = PlaybackIntent.WANT_PAUSE;
    this.player.pause();
    this.reconcile('manual_pause');
  }

  async resume() {
    if (this.isDestroyed || !this.currentOperation) return;
    if (this.state === SoundDSState.ENDED) return;

    const op = this.currentOperation;
    this.intent = PlaybackIntent.WANT_PLAY;

    if (this.state === SoundDSState.ERROR) {
      /* Tras un error (dirección caducada, corte de red…) el ▶ no hacía
         NADA: el estado ERROR era terminal hasta elegir otra canción
         (Albert, 14/12/2026: «no me reproduce»). Se sale del estado, se
         recarga el medio para limpiar su error y se reintenta el play;
         si vuelve a fallar, executePlayForOperation lo devuelve a ERROR
         y avisa una vez por toque. */
      try { this.player.load(); } catch (e) {}
      this.transitionTo(SoundDSState.LOADING, op);
    } else if (!op.runtime.hasStarted && this.state === SoundDSState.READY_PAUSED) {
      this.transitionTo(SoundDSState.LOADING, op);
    } else {
      this.syncMediaSessionPlaybackState();
    }

    await this.executePlayForOperation(op);
  }

  seekTo(targetTime) {
    if (this.isDestroyed || !this.currentOperation) return;
    if (this.state === SoundDSState.IDLE || this.state === SoundDSState.LOADING) return;

    const { duration } = this.player;
    if (!Number.isFinite(duration) || duration <= 0 || !Number.isFinite(targetTime)) return;

    this.player.currentTime = Math.max(0, Math.min(targetTime, duration));
    this.syncPositionState();
  }

  destroy() {
    if (this.isDestroyed) return;
    this.isDestroyed = true;
    this.currentOperation = null;
    this.intent = PlaybackIntent.WANT_PAUSE;
    this.state = SoundDSState.IDLE;

    this.player.pause();
    this.player.removeAttribute('src');
    this.player.load();

    for (const [signal, handler] of Object.entries(this.boundListeners)) {
      this.player.removeEventListener(signal, handler);
    }
    this.boundListeners = {};

    this.releaseMediaSessionOwnership();
  }
}
