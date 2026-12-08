/* Prueba del medidor de tempo del navegador (js/medir-tempo.js).

   Comprueba las dos cuentas puras (BPM por autocorrelación de la envolvente
   de onsets, y tonalidad por croma + perfiles de Krumhansl-Schmuckler), con
   señales sintéticas de tempo conocido.

   Uso: node tests/test_medir_tempo.js   (desde soundds/)
*/
'use strict';

const importar = async (ruta) => import(ruta);

let fallos = 0;
function comprueba(nombre, cond, detalle) {
  if (cond) { console.log('  ✓ ' + nombre); }
  else { console.log('  ✗ ' + nombre + (detalle ? ' — ' + detalle : '')); fallos++; }
}

(async () => {
  const m = await importar('../js/medir-tempo.js');

  // --- BPM sobre envolventes sintéticas ---
  const fps = 20;
  const clics = (periodo) => {
    const env = [];
    for (let i = 0; i < 40 * fps; i++) env.push((i % periodo) < 2 ? 100 : 5);
    return env;
  };

  const r120 = m.bpmDeEnvolvente(clics(10), fps);        // cada 10 puntos = 0,5 s
  comprueba('120 BPM medido', r120.bpm !== null && Math.abs(r120.bpm - 120) <= 3,
            'dio ' + r120.bpm);

  const r90 = m.bpmDeEnvolvente(clics(13), fps);        // cada 13 puntos ≈ 92 BPM
  comprueba('~90 BPM medido', r90.bpm !== null && Math.abs(r90.bpm - 92) <= 3,
            'dio ' + r90.bpm);

  const rnulo = m.bpmDeEnvolvente([], fps);
  comprueba('sin señal no inventa tempo', rnulo.bpm === null);

  const rplano = m.bpmDeEnvolvente(new Array(200).fill(7), fps);
  comprueba('señal plana no inventa tempo', rplano.bpm === null);

  // --- tonalidad sobre cromas ---
  const domayor = [1, 0.2, 0.5, 0.1, 0.9, 0.3, 0.2, 0.8, 0.15, 0.7, 0.1, 0.4];
  const t = m.tonalidadDeCroma(domayor);
  comprueba('croma de Do → Do mayor',
            t.nota === 'C' && t.modo === 'mayor',
            'dio ' + t.nota + ' ' + t.modo);

  const lamenor = [0.9, 0.1, 0.7, 0.1, 0.8, 0.2, 0.1, 0.7, 0.2, 1.0, 0.15, 0.6];
  const t2 = m.tonalidadDeCroma(lamenor);
  comprueba('croma de La → La menor',
            t2.nota === 'A' && t2.modo === 'menor',
            'dio ' + t2.nota + ' ' + t2.modo);

  // --- cromaDeEspectro: un LA de 440 debe caer en la clase 9 ---
  const nyquist = 22050, bins = 1024;
  const espectro = new Uint8Array(bins);
  const kLa = Math.round(440 / (nyquist / bins));
  espectro[kLa] = 255;
  espectro[kLa - 1] = 60;
  espectro[kLa + 1] = 60;
  const c = m.cromaDeEspectro(espectro, nyquist, 2048);
  let mejorClase = 0;
  for (let i = 1; i < 12; i++) if (c[i] > c[mejorClase]) mejorClase = i;
  comprueba('un LA de 440 cae en su clase (9)', mejorClase === 9,
            'cayó en ' + mejorClase);

  // --- el medidor en marcha, con un analizador falso ---
  const falso = {
    frequencyBinCount: 4,
    fftSize: 2048,
    getByteFrequencyData(arr) { arr.set([250, 100, 60, 10]); },
  };
  const med = new m.MedidorTempo(falso, { sampleRate: 22050 });
  med.empezar();
  let vivos = 0;
  for (let i = 0; i < 50; i++) if (med.punto()) vivos++;
  comprueba('el medidor toma puntos del analizador', vivos === 50, 'tomó ' + vivos);
  comprueba('aún no hay bastante', !med.bastante());

  if (fallos) {
    console.log('\n' + fallos + ' comprobación(es) fallida(s)');
    process.exit(1);
  }
  console.log('\nOK: el medidor de tempo del navegador funciona');
})().catch((e) => { console.error(e); process.exit(1); });