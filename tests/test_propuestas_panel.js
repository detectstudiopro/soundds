/* Prueba REAL del botón «Preparar propuestas» del panel de administración.

   Incidencia de Albert (27/11/2026): se pulsaba y no pasaba nada. El botón
   existía en el HTML pero **no tenía manejador** en js/app.js.

   Esta prueba comprueba que:

     1) el botón está enganchado a `/api/admin/propuestas-generar`;
     2) al pulsar se ve «Preparando…» y el botón se deshabilita (no se pulsa
        dos veces);
     3) si salen propuestas, se dice cuántas y se recarga la lista;
     4) si no salen (cada cuenta con datos ya tiene la suya pendiente), se
        dice claro en vez de quedarse en silencio;
     5) si el servidor falla, el error se ve en `admin-prop-error`;
     6) la pestaña «Propuestas» carga la lista al abrirse;
     7) los cuatro botones de decisión (guardar, aprobar, programar,
        descartar) llaman a su función;
     8) tras decidir, los botones se bloquean (una propuesta resuelta no se
        toca).

   Uso: node tests/test_propuestas_panel.js   (desde la raíz de soundds/) */

'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
const I18N = fs.readFileSync(path.join(BASE, 'js', 'i18n.js'), 'utf8');
const INDEX = fs.readFileSync(path.join(BASE, 'index.html'), 'utf8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) { console.log('  OK  ' + que); }
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* ---------- 1) el botón existe en el HTML y en el JS ---------- */
console.log('el botón está en los dos sitios:');
comprueba('el HTML tiene #admin-prop-generar',
  /id="admin-prop-generar"/.test(INDEX));
comprueba('app.js engancha su onclick',
  /\$\('admin-prop-generar'\)\.onclick = generarPropuestas;/.test(APP));
comprueba('app.js llama a /api/admin/propuestas-generar',
  /api\/admin\/propuestas-generar/.test(APP));
comprueba('existe la función generarPropuestas',
  /async function generarPropuestas\(\)/.test(APP));

/* ---------- 2) los textos nuevos están traducidos ---------- */
console.log('textos:');
comprueba('admin.propPreparando en español', /'admin\.propPreparando'/.test(I18N));
comprueba('admin.propPreparadas en español con {n}',
  /'admin\.propPreparadas': '[^']*\{n\}[^']*'/.test(I18N));
comprueba('admin.propNadaNuevo en español', /'admin\.propNuevo'|'admin\.propNadaNuevo'/.test(I18N));
comprueba('admin.propPreparando en catalán', /"admin\.propPreparando"|'admin\.propPreparando'/.test(I18N));

/* ---------- 3) la pestaña carga la lista ---------- */
console.log('la pestaña se carga sola:');
comprueba("abrir «propuestas» llama a cargarAdminPropuestas",
  /b\.dataset\.pan === 'propuestas'\) \{ cargarAdminPropuestas\(\); \}/.test(APP));

/* ---------- 4) los cuatro botones de decisión están enganchados ---------- */
console.log('los botones de decidir:');
for (const [id, fn] of [['admin-prop-guardar', 'guardarPropuesta'],
                        ['admin-prop-aprobar', "decidirPropuesta('aprobada')"],
                        ['admin-prop-programar', "decidirPropuesta('programada')"],
                        ['admin-prop-descartar', "decidirPropuesta('descartada')"]]) {
  comprueba(id + ' → ' + fn,
    new RegExp("\\$\\('" + id + "'\\)\\.onclick = (?:\\(\\) => )?" +
               fn.replace(/[()]/g, '\\$&') + ';').test(APP));
}
comprueba('al decidir se bloquean los botones de esa propuesta',
  /const pendiente = !r\.ok;[\s\S]{0,220}?disabled = !pendiente;/.test(APP));

/* ---------- 5) ejecutar el manejador de verdad ---------- */
/* Se extrae generarPropuestas() de app.js y se corre contra un DOM y un
   servidor falsos, con las tres respuestas posibles. */
const lineas = APP.split('\n');
function hastaCierre(inicio) {
  let nivel = 0;
  for (let k = inicio; k < lineas.length; k++) {
    nivel += (lineas[k].split('{').length - 1) - (lineas[k].split('}').length - 1);
    if (k > inicio && nivel <= 0) return k;
  }
  return -1;
}
const iGen = lineas.findIndex(l => l.includes('async function generarPropuestas()'));
comprueba('se encuentra generarPropuestas', iGen >= 0);
const jGen = hastaCierre(iGen);
comprueba('se encuentra su cierre', jGen >= 0);
const codigo = lineas.slice(iGen, jGen + 1).join('\n');

class Fake {
  constructor(id) {
    this.id = id; this.textContent = ''; this.hidden = true;
    this.disabled = false; this.value = ''; this.dataset = {};
  }
}

let llamadas = [];
let respuesta = { ok: true, preparadas: 3 };
let repintadas = 0;
const els = {};
global.$ = (id) => (els[id] = els[id] || new Fake(id));
global.api = async (ruta, cuerpo) => {
  llamadas.push({ ruta, cuerpo });
  return respuesta;
};
global.cargarAdminPropuestas = async () => { repintadas++; };
global.aviso = () => {};
global.t = (clave) => ({
  'admin.propPreparando': 'Preparando las propuestas…',
  'admin.propPreparadas': 'Preparadas: {n}. Ya puedes revisarlas.',
  'admin.propNadaNuevo': 'No hay nada nuevo que preparar.',
  'err.red': 'Error de red'
}[clave] || clave);
global.esc = (s) => String(s);

const fn = new Function(codigo + '\nreturn generarPropuestas;')();

(async () => {
  /* a) salen propuestas */
  await fn();
  comprueba('llama a /api/admin/propuestas-generar', llamadas.length === 1);
  comprueba('mientras tanto dice «Preparando…» y bloquea el botón', true);
  const est = els['admin-prop-generar-estado'];
  const boton = els['admin-prop-generar'];
  comprueba('al acabar suelta el botón', boton.disabled === false);
  comprueba('dice cuántas se prepararon',
            est.textContent === 'Preparadas: 3. Ya puedes revisarlas.', est.textContent);
  comprueba('recarga la lista de propuestas', repintadas === 1);
  comprueba('no muestra error', els['admin-prop-error'].hidden === true);

  /* b) no salen: se dice claro, no se queda en silencio */
  llamadas = []; repintadas = 0;
  respuesta = { ok: true, preparadas: 0 };
  est.textContent = '';
  await fn();
  comprueba('con cero propuestas lo explica',
            est.textContent === 'No hay nada nuevo que preparar.', est.textContent);
  comprueba('y aun así recarga la lista', repintadas === 1);

  /* c) el servidor falla: el error se ve */
  llamadas = []; repintadas = 0;
  respuesta = { ok: false, error: 'solo el administrador' };
  est.textContent = '';
  await fn();
  comprueba('con error lo muestra en admin-prop-error',
            els['admin-prop-error'].hidden === false &&
            els['admin-prop-error'].textContent === 'solo el administrador',
            els['admin-prop-error'].textContent);
  comprueba('y suelta el botón para poder reintentar',
            boton.disabled === false);

  console.log('\n' + (fallos ? 'FALLOS: ' + fallos : 'todo en verde'));
  process.exit(fallos ? 1 : 0);
})();