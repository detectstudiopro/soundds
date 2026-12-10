/* Prueba de la interfaz de las LISTAS INTELIGENTES (js/app.js).

   Lo que pidió Albert (04/12/2026): «listas inteligentes que se actualicen
   solas… esta tb YA». Antes la lista inteligente se creaba una vez y no se
   movía nunca.

   Cubre:
     1. la ficha de la lista dice «se actualiza sola» cuando tiene regla;
     2. aparece el botón «Actualizar ahora», que llama a /api/lista-refrescar;
     3. la fila de la lista (en Biblioteca) también lleva la insignia;
     4. los textos existen en español y en catalán;
     5. sin regla NO aparece el botón (una lista normal no se «actualiza»).

   Uso: node tests/test_lista_inteligente_ui.js   (desde soundds/) */

'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'UTF8');
const I18N = fs.readFileSync(path.join(BASE, 'js', 'i18n.js'), 'UTF8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* 1) la cabecera de la lista lleva la insignia si hay regla */
comprueba('la cabecera avisa de que se actualiza sola',
  /l\.regla \? ' · ' \+ t\('intel\.seActualizaSola'\)/.test(APP));

/* 2) el botón «Actualizar ahora» solo cuando hay regla */
comprueba('el botón de actualizar solo sale en listas inteligentes',
  /\$\{l\.regla \? `<button class="mini primario" id="lista-actualizar">/.test(APP));

/* 3) el botón llama al endpoint nuevo */
comprueba('el botón pide /api/lista-refrescar',
  /api\('\/api\/lista-refrescar', \{ lista: id \}\)/.test(APP));

/* 4) al terminar, se vuelve a pintar la lista con lo nuevo */
comprueba('tras actualizar se vuelve a abrir la lista',
  /aviso\(t\('intel\.actualizada'\)[\s\S]{0,200}?await abrirLista\(id\)/.test(APP));

/* 5) la fila de la biblioteca también lo dice */
comprueba('la fila de la lista lleva la insignia',
  /l\.regla \? ' · ' \+ t\('intel\.seActualizaSola'\) : ''/.test(APP));

/* 6) los textos están en los dos idiomas */
comprueba('textos en español',
  I18N.includes("'intel.seActualizaSola': 'se actualiza sola'") &&
  I18N.includes("'intel.actualizar': 'Actualizar ahora'") &&
  I18N.includes("'intel.actualizada': 'Lista actualizada: {n} canciones'"));
comprueba('textos en catalán',
  I18N.includes("'intel.seActualizaSola': 's\\'actualitza sola'") &&
  I18N.includes("'intel.actualizar': 'Actualitza ara'") &&
  I18N.includes("'intel.actualizada': 'Llista actualitzada: {n} cançons'"));
/* La apostrofa del catalán lleva escape: sin él, i18n.js no compila y la app
   entera se queda sin textos (fallo real cazado por la suite, 04/12/2026). */
comprueba('la apostrofa del catalán está escapada',
  !/'intel\.seActualizaSola': 's'actualitza sola'/.test(I18N));

/* 7) el servidor tiene el endpoint y guarda la regla */
const SRV = fs.readFileSync(path.join(BASE, 'servidor.py'), 'UTF8');
comprueba('el servidor tiene /api/lista-refrescar',
  SRV.includes('ruta == "/api/lista-refrescar"'));
comprueba('el servidor guarda el criterio en la lista',
  SRV.includes('regla, regla_limite, refrescada, cuando'));
comprueba('el servidor refresca solo al abrir si toca',
  SRV.includes('_lista_inteligente_toca(lid)') &&
  SRV.includes('_lista_inteligente_refrescar(lid)'));
comprueba('el servidor no vacía la lista si el criterio no da nada',
  /def _lista_inteligente_refrescar[\s\S]{0,900}?if not ids:\s*\n\s*return None/.test(SRV));

console.log(fallos === 0 ? '\nTODO EN VERDE' : '\n' + fallos + ' FALLOS');
process.exit(fallos === 0 ? 0 : 1);