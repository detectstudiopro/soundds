/* SoundDS — MEDIR EL TEMPO Y LA TONALIDAD mientras suena una canción.

   Para qué: el AutoMix (fundir canciones y encadenar las que encajan). Hace
   falta saber el BPM y la tonalidad de cada canción, y medirlas AQUÍ, en el
   navegador, es gratis: el sonido ya está pasando por el analizador (el mismo
   que usa el karaoke puntuado), así que no se descarga nada, no se gasta disco
   en el servidor y no se molesta a nadie.

   Cómo se mide:
     · cada 50 ms se lee el espectro (getByteFrequencyData, que ya viene con
       la FFT hecha) y se calcula el FLUJO: cuánto SUBE la energía respecto al
       instante anterior. Eso es la envolvente de onsets, donde está el pie de
       la canción.
     · el BPM sale de la autocorrelación de esa envolvente, con la misma idea
       que el analizador de Rust (motor/soundds-audio) pero en JavaScript.
     · la tonalidad sale de acumular la energía en las 12 clases de altura
       (croma) y compararla con los perfiles de Krumhansl-Schmuckler.

   Reglas: si no hay música suficiente o la medida no es clara, se devuelve
   "no sé" y NO se guarda nada: nunca se inventa un número. Y si una canción
   ya tiene su medida guardada, ni se intenta.
*/

export const NOTAS = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];

/* Perfiles de Krumhansl-Schmuckler: cómo se reparte la energía en cada
   tonalidad mayor y menor, medido sobre música real. [mayor, menor]. */
const PERFILES = [
  [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88],
  [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17],
];

/** BPM por autocorrelación de la envolvente de onsets.
 *  `envolvente`: nº por punto (más alto = más sube la energía).
 *  `fps`: puntos por segundo (20 si se mide cada 50 ms).
 *  Devuelve {bpm, confianza} con bpm null si no está claro. */
export function bpmDeEnvolvente(envolvente, fps) {
  const n = envolvente.length;
  if (n < 40 || fps <= 0) return { bpm: null, confianza: 0 };
  // quitar la media: si no, la autocorrelación miente
  let media = 0;
  for (let i = 0; i < n; i++) media += envolvente[i];
  media /= n;
  const x = envolvente.map((v) => v - media);

  let energia = 0;
  for (let i = 0; i < n; i++) energia += x[i] * x[i];
  if (energia <= 0) return { bpm: null, confianza: 0 };

  // 60-190 BPM
  const minLag = Math.max(2, Math.round(fps * 60 / 190));
  const maxLag = Math.min(Math.floor(n / 2), Math.round(fps * 60 / 60));
  if (maxLag <= minLag) return { bpm: null, confianza: 0 };

  const val = (l) => {
    if (l < minLag || l > maxLag || l >= n) return 0;
    let s = 0;
    for (let i = 0; i < n - l; i++) s += x[i] * x[i + l];
    return s / Math.sqrt(energia);
  };

  let mejorLag = 0, mejor = -Infinity, suma = 0;
  for (let l = minLag; l <= maxLag; l++) {
    const v = val(l);
    suma += v;
    if (v > mejor) { mejor = v; mejorLag = l; }
  }
  if (!mejorLag) return { bpm: null, confianza: 0 };

  // interpolación parabólica, para no quedarse en el "pixel"
  const a = val(mejorLag - 1), b = mejor, c = val(mejorLag + 1);
  const denom = a - 2 * b + c;
  const desvio = Math.abs(denom) > 1e-12 ? 0.5 * (a - c) / denom : 0;

  // evitar la octava grave: si al DOBLE de velocidad sigue habiendo correlación
  // alta, la buena es la rápida (es la que se oye)
  let lag = mejorLag;
  while (lag / 2 >= minLag) {
    const lento = val(Math.round(lag));
    let rapido = 0;
    for (let d = -1; d <= 1; d++) {
      const l = Math.round(lag / 2) + d;
      if (l >= minLag && l <= maxLag) rapido = Math.max(rapido, val(l));
    }
    if (rapido >= 0.8 * lento) lag /= 2; else break;
  }

  const bpm = 60 * fps / (lag + Math.max(-0.5, Math.min(0.5, desvio)));
  const conf = (suma / (maxLag - minLag + 1)) > 0
    ? Math.max(0, Math.min(1, mejor / (suma / (maxLag - minLag + 1))))
    : 0;
  return { bpm: Math.round(bpm * 10) / 10, confianza: Math.round(conf * 100) / 100 };
}

/** Tonalidad a partir del croma (12 valores, normalizados). */
export function tonalidadDeCroma(croma) {
  let mejor = null;
  for (let modo = 0; modo < 2; modo++) {
    for (let tónica = 0; tónica < 12; tónica++) {
      let co = 0, na = 0, nb = 0;
      for (let i = 0; i < 12; i++) {
        const a = croma[i] || 0;
        const b = PERFILES[modo][(12 + i - tónica) % 12];
        co += a * b; na += a * a; nb += b * b;
      }
      if (na <= 0 || nb <= 0) continue;
      const r = co / (Math.sqrt(na) * Math.sqrt(nb));
      const nota = NOTAS[tónica], nombreModo = modo === 0 ? 'mayor' : 'menor';
      if (!mejor || r > mejor.confianza) mejor = { nota, modo: nombreModo, confianza: r };
    }
  }
  if (!mejor) return { nota: null, modo: null, confianza: 0 };
  return { nota: mejor.nota, modo: mejor.modo,
           confianza: Math.round(mejor.confianza * 100) / 100 };
}

/** El croma que le toca a un punto del espectro.
 *  `freq`: Uint8Array con getByteFrequencyData. Devuelve 12 sumas. */
export function cromaDeEspectro(freq, sampleRate, fftSize) {
  const c = new Array(12).fill(0);
  if (!freq || !sampleRate || !fftSize) return c;
  const nyquist = sampleRate / 2;
  for (let k = 1; k < freq.length; k++) {
    const hz = k * nyquist / freq.length;
    if (hz < 55 || hz > 5000) continue;
    const v = freq[k];
    if (!v) continue;
    // LA de 440 Hz = clase 9
    let clase = Math.round(12 * Math.log2(hz / 440) + 9);
    clase = ((clase % 12) + 12) % 12;
    c[clase] += v;
  }
  return c;
}

/* ---------------- el medidor en marcha ---------------- */

/** Mide mientras suena la canción.
 *  `analizador`: el AnalyserNode de la app (fftSize 2048).
 *  Llama a `.empezar()`, y cada 50 ms `.punto()`; al final `.resultado()`.
 */
export class MedidorTempo {
  constructor(analizador, audioCtx) {
    this.analizador = analizador;
    this.ctx = audioCtx;
    this.envolvente = [];
    this.croma = new Array(12).fill(0);
    this._anterior = null;
    this._freq = analizador ? new Uint8Array(analizador.frequencyBinCount) : null;
    this._t0 = 0;
    this._fps = 20;
  }

  empezar() {
    this.envolvente = [];
    this.croma = new Array(12).fill(0);
    this._anterior = null;
    this._t0 = Date.now();
  }

  /* Un punto de medida. Devuelve false si el analizador no da señal. */
  punto() {
    if (!this.analizador || !this._freq) return false;
    this.analizador.getByteFrequencyData(this._freq);
    const f = this._freq;
    let flux = 0;
    if (this._anterior) {
      for (let k = 0; k < f.length; k++) {
        const d = f[k] - this._anterior[k];
        if (d > 0) flux += d;
      }
    }
    this._anterior = new Uint8Array(f);
    this.envolvente.push(flux);
    const c = cromaDeEspectro(f, this.ctx ? this.ctx.sampleRate : 0,
                              this.analizador.fftSize || 2048);
    for (let i = 0; i < 12; i++) this.croma[i] += c[i];
    return true;
  }

  segundos() { return (Date.now() - this._t0) / 1000; }

  /* ¿Hay suficiente? Unos 40 s de música dan una medida fiable. */
  bastante() { return this.envolvente.length >= 40 * this._fps; }

  resultado() {
    const r = bpmDeEnvolvente(this.envolvente, this._fps);
    const to = tonalidadDeCroma(this.croma);
    return { bpm: r.bpm, confianza_bpm: r.confianza,
             tonalidad: to.nota, modo: to.modo,
             confianza_tono: to.confianza,
             segundos: Math.round(this.segundos()) };
  }
}