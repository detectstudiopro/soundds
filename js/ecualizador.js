/* Ecualizador de verdad: 10 bandas, presets y ajuste POR CANCIÓN.

 * Spotify no tiene ecualizador en su app; Apple Music solo deja el del
 * sistema. Aquí el ecualizador es parte de la app y se puede guardar distinto
 * para cada canción (una voz suave pide-agudos, un tema de electrónica
 * graves), porque el ajuste sigue a la cuenta.

 * Cómo funciona: una cadena de 10 filtros BiquadFilter «peaking» entre la
 * canción y los altavoces. Cada uno sube o baja SU banda hasta ±12 dB. No es
 * un dibujo: cambia el sonido de verdad.
 */

const Ecualizador = (() => {

  const BANDAS = [31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000];
  const NOMBRES = ['31', '62', '125', '250', '500', '1k', '2k', '4k', '8k', '16k'];
  const MAX_DB = 12;

  /* Presets pensados para escuchar de verdad, no para lucirse. */
  const PRESETS = {
    plano:     { nombre: 'plano',    valores: [0,0,0,0,0,0,0,0,0,0] },
    graves:    { nombre: 'graves',   valores: [6,5,3,1,0,0,0,1,2,3] },
    voz:       { nombre: 'voz',      valores: [-3,-2,-1,1,3,4,3,1,0,-1] },
    coche:     { nombre: 'coche',    valores: [5,4,2,0,-1,0,1,3,4,5] },
    noche:     { nombre: 'noche',    valores: [4,3,1,0,-1,-1,0,2,3,3] },
    fiesta:    { nombre: 'fiesta',   valores: [7,6,3,0,-2,-1,1,4,6,7] },
    acustico:  { nombre: 'acustico', valores: [2,2,1,0,1,2,2,3,3,2] },
    podcast:   { nombre: 'podcast',  valores: [-6,-4,0,3,5,5,4,2,0,-3] }
  };

  let ctx = null;
  let entrada = null;          // de donde sale el sonido
  let salida = null;           // a donde va
  let filtros = [];
  let puesto = false;
  let activo = true;
  let valores = [0,0,0,0,0,0,0,0,0,0];

  /* Conecta la cadena al grafo de audio que ya existe. */
  function conectar(grafo) {
    if (!grafo || !grafo.ctx || !grafo.entrada || !grafo.salida) return false;
    ctx = grafo.ctx;
    entrada = grafo.entrada;
    salida = grafo.salida;
    if (puesto) return true;
    try {
      // 10 filtros en serie: cada uno toca solo su banda.
      let anterior = entrada;
      filtros = BANDAS.map((hz, i) => {
        const f = ctx.createBiquadFilter();
        f.type = 'peaking';
        f.frequency.value = hz;
        f.Q.value = 1.1;
        f.gain.value = 0;
        anterior.connect(f);
        anterior = f;
        return f;
      });
      anterior.connect(salida);
      puesto = true;
      return true;
    } catch (e) {
      filtros = [];
      return false;
    }
  }

  /* Aplica unos valores (o los que había) a los filtros de verdad. */
  function aplicar(nums) {
    if (nums) valores = nums.map(v => Math.max(-MAX_DB, Math.min(MAX_DB, +v || 0)));
    filtros.forEach((f, i) => {
      if (f) f.gain.value = activo ? valores[i] : 0;
    });
  }

  function activar(on) {
    activo = on !== false;
    aplicar();
    return activo;
  }

  function estaActivo() { return activo; }

  /* Pone UN preset. */
  function preset(clave) {
    const p = PRESETS[clave];
    if (!p) return null;
    aplicar(p.valores.slice());
    return valores.slice();
  }

  /* Sube o baja UNA banda (los botones de +/− de la interfaz). */
  function banda(i, dB) {
    if (i < 0 || i >= valores.length) return null;
    valores[i] = Math.max(-MAX_DB, Math.min(MAX_DB, valores[i] + dB));
    aplicar();
    return valores.slice();
  }

  function ponerBanda(i, dB) {
    if (i < 0 || i >= valores.length) return null;
    valores[i] = Math.max(-MAX_DB, Math.min(MAX_DB, +dB || 0));
    aplicar();
    return valores.slice();
  }

  function valoresActuales() { return valores.slice(); }

  function presets() {
    return Object.keys(PRESETS).map(k => ({
      clave: k, nombre: PRESETS[k].nombre,
      valores: PRESETS[k].valores.slice()
    }));
  }

  return { conectar, aplicar, activar, estaActivo, preset, banda, ponerBanda,
           valoresActuales, presets, BANDAS, NOMBRES, MAX_DB };
})();

if (typeof window !== 'undefined') window.Ecualizador = Ecualizador;
if (typeof module !== 'undefined' && module.exports) {
  module.exports = { Ecualizador };
}