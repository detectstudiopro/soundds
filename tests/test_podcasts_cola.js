/* Pruebas de la COLA AUTOMÁTICA de pódcasts (4.2.0).
   Al tocar un episodio, la lista visible entera se pone como cola (en su
   orden, empezando por el tocado) y al acabar uno suena el siguiente -
   descargado, desde el aparato, si se bajó sin conexión.
   Uso: node tests/test_podcasts_cola.js  (desde soundds/) */
'use strict';

const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
const POD = fs.readFileSync(path.join(BASE, 'js', 'podcasts-v3.js'), 'utf8');

let fallos = 0;
function ok(n, c, x) {
  if (c) { console.log('  OK  ' + n); return; }
  fallos++;
  console.log('  FALLA ' + n + (x ? ' -> ' + x : ''));
}

ok('la app expone ponerColaPodcasts', APP.includes('window.ponerColaPodcasts'));
ok('la cola se pone entera con su índice', APP.includes('estado.cola = fichas;')
  && APP.includes('estado.indice = indice;'));
ok('ponerEpisodio recibe la lista', POD.includes('async function ponerEpisodio(d, lista)'));
ok('el toque pasa la lista visible',
  POD.includes("const lista = [...caja.querySelectorAll('.v3-epi-play')]"));
ok('se pone la cola desde el episodio tocado',
  POD.includes('window.ponerColaPodcasts(lista.map(aFicha)'));
ok('el id de la ficha es la clave de descarga (offline al avanzar)',
  POD.includes("id: x.clave || ('pod_'"));
ok('el avance usa la misma ficha (local primero si está bajada)',
  POD.includes('window.podSonarLocal(fichaLocal, local'));

console.log(fallos ? ('FALLAS:' + fallos) : 'OK');
process.exit(fallos ? 1 : 0);
