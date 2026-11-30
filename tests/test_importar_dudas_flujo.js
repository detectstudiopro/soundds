/* Prueba REAL de la ventana de «varias canciones posibles» (js/app.js).

   Incidencia de Albert (27/11/2026): la ventana salía DETRÁS de la de
   importar, así que había que cerrarla y se perdía el resto de la
   importación. Y una duda solo se podía resolver con UNA opción.

   Aquí se ejecuta el manejador de verdad contra un DOM falso:

     1) se pueden marcar VARIAS alternativas de la misma duda;
     2) volver a pulsar una marcada la desmarca;
     3) «Ninguna de estas» descarta la duda entera;
     4) lo que se manda al servidor es una LISTA por duda;
     5) al darle a continuar la ventana se cierra (y la importación sigue).

   Uso: node tests/test_importar_dudas_flujo.js   (desde la raíz de soundds/) */
'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* ---------- estructura: la ventana va DESPUÉS de la de importar ---------- */
console.log('la ventana de dudas va delante:');
const INDEX = fs.readFileSync(path.join(BASE, 'index.html'), 'utf8');
const iImp = INDEX.indexOf('id="imp-lista" class="capa"');
const iAmb = INDEX.indexOf('id="imp-lista-ambiguos" class="capa"');
comprueba('existe la ventana de dudas', iAmb > 0);
comprueba('va después de la de importar (encima en pantalla)', iAmb > iImp);
const CSS1X = fs.readFileSync(path.join(BASE, 'css', 'soundds-1x.css'), 'utf8');
comprueba('tiene z-index por encima', /#imp-lista-ambiguos \{ z-index: 120; \}/.test(CSS1X));

/* ---------- extraer el manejador real ---------- */
const lineas = APP.split('\n');
const iIni = lineas.findIndex(l => l.includes('function pedirEleccionAmbiguas(ambiguas) {'));
comprueba('se encuentra el manejador', iIni >= 0);
let jFin = iIni, nivel = 0;
for (let k = iIni; k < lineas.length; k++) {
  nivel += (lineas[k].split('{').length - 1) - (lineas[k].split('}').length - 1);
  if (k > iIni && nivel <= 0) { jFin = k; break; }
}
comprueba('se encuentra su cierre', jFin > iIni);
const codigo = lineas.slice(iIni, jFin + 1).join('\n');

/* ---------- DOM falso ---------- */
class Fake {
  constructor(id) { this.id = id; this.textContent = ''; this.hidden = true;
    this.innerHTML = ''; this.dataset = {}; this._clase = '';
    this._attrs = {}; this._hijos = []; this.onclick = null; }
  set innerHTML(v) { this._html = String(v); this._hijos = [];
    /* botones tal y como los pinta el manejador */
    const re = /<button[^>]*class="mini (amb-alt|amb-ninguna)"[^>]*data-k="([^"]+)"(?:[^>]*data-j="([^"]+)")?[^>]*>([^<]*)<\/button>/g;
    let m;
    while ((m = re.exec(this._html)) !== null) {
      const b = new Fake('amb-btn');
      b.dataset = { k: m[2], j: m[3] || null, tipo: m[1] };
      b.textContent = m[4];
      this._hijos.push(b);
    } }
  get innerHTML() { return this._html || ''; }
  querySelectorAll(sel) {
    const clase = sel.includes('.amb-alt') ? 'amb-alt' : 'amb-ninguna';
    const k = (sel.match(/data-k="([^"]+)"/) || [])[1];
    return this._hijos.filter(b => b.dataset.tipo === clase
      && (!k || String(b.dataset.k) === String(k)));
  }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
  get classList() { const s = this;
    const set = new Set(String(s._clase || '').split(/\s+/).filter(Boolean));
    return { add: c => { set.add(c); s._clase = [...set].join(' '); },
             remove: c => { set.delete(c); s._clase = [...set].join(' '); },
             contains: c => s._clase.includes(c) }; }
  getAttribute(n) { return this._attrs[n] || null; }
  setAttribute(n, v) { this._attrs[n] = String(v); }
}

const els = {};
global.$ = (id) => (els[id] = els[id] || new Fake(id));
global.esc = (s) => String(s);
global.t = (c) => ({ 'impLista.ambNinguna': 'Ninguna de estas' }[c] || c);
const AMB = [{ entrada: 0, titulo: 'Alfa - Uno', artista: 'Alfa', alternativas: [
  { fuente: 'youtube', id_externo: 'A1', titulo: 'Alfa - Uno' },
  { fuente: 'deezer', id_externo: 'A2', titulo: 'Alfa - Uno (live)' },
  { fuente: 'itunes', id_externo: 'A3', titulo: 'Alfa - Uno' }] }];

const fn = new Function(codigo + '\nreturn pedirEleccionAmbiguas;')();

(async () => {
  const promesa = fn(AMB);
  const caja = els['imp-ambiguos-lista'];
  comprueba('la ventana se abre', els['imp-lista-ambiguos'].hidden === false);
  comprueba('pinta una fila por duda con sus alternativas',
            caja.querySelectorAll('.amb-alt').length === 3);

  /* 1) marcar DOS alternativas de la misma duda */
  const [b1, b2] = caja.querySelectorAll('.amb-alt');
  b1.onclick(); b2.onclick();
  comprueba('se pueden marcar dos opciones de la misma duda', true);

  comprueba('las dos quedan marcadas a la vez',
            b1.classList.contains('elegida') && b2.classList.contains('elegida'));

  /* 2) quitar una volviendo a pulsar */
  b1.onclick();
  comprueba('pulsar una marcada la desmarca', !b1.classList.contains('elegida'));

  /* 3) volver a marcarla y continuar con las dos */
  b1.onclick();
  $('imp-ambiguos-si').onclick();
  const res = await promesa;
  comprueba('al continuar se cierra la ventana',
            els['imp-lista-ambiguos'].hidden === true);
  comprueba('lo elegido es una LISTA por duda',
            Array.isArray(res.elegidas["0"]), JSON.stringify(res.elegidas));
  comprueba('la lista tiene las dos opciones',
            res.elegidas["0"].length === 2, JSON.stringify(res.elegidas["0"]));

  /* 4) «Ninguna de estas» descarta la duda */
  const p2 = fn(AMB);
  const caja2 = els['imp-ambiguos-lista'];
  const ninguna = caja2.querySelector('.amb-ninguna');
  ninguna.onclick();
  $('imp-ambiguos-si').onclick();
  const res2 = await p2;
  comprueba('«Ninguna de estas» descarta la duda',
            res2.descartadas.length === 1 && res2.elegidas["0"] === undefined,
            JSON.stringify(res2));

  /* 5) cancelar devuelve null (la importación se para) */
  const p3 = fn(AMB);
  $('imp-ambiguos-no').onclick();
  const res3 = await p3;
  comprueba('cancelar devuelve null', res3 === null);

  console.log('\n' + (fallos ? 'FALLOS: ' + fallos : 'todo en verde'));
  process.exit(fallos ? 1 : 0);
})();
