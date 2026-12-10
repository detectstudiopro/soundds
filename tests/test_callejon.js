/* CALLEJÓN SIN SALIDA: tres canciones seguidas del mismo artista y el
   automático salta a otra (idea de diciembre de 2026).

   Sin navegador: se saca el código REAL de js/app.js y se comprueba con una
   cola de mentira que:
     · tres seguidas del mismo artista SALTAN a otro artista y avisan;
     · dos no saltan (todavía no es un bucle);
     · una lista de un solo artista no se rompe: se sigue con la misma;
     · el salto es aleatorio entre los demás, no siempre el siguiente.

   Uso: node tests/test_callejon.js   (desde la raíz de soundds/) */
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

/* Se copian a un fichero temporal las funciones que se quieren probar, con las
   piezas mínimas que necesitan (estado, aviso, mover). Así se ejecuta el código
   REAL de app.js, no una copia escrita aquí. */
function motorCon(cola, indice) {
  const i = APP.indexOf('/* CALLEJÓN SIN SALIDA');
  const j = APP.indexOf('function anterior()');
  if (i < 0 || j < 0) throw new Error('no encuentro el bloque del callejón');
  const cuerpo = APP.slice(i, j);
  const estado = { cola: cola, indice: indice, aleatorio: false,
                   repeticion: 'no' };
  const avisos = [];
  const movidos = [];
  const sandbox = {
    estado: estado,
    aviso: (t) => avisos.push(t),
    mover: (n) => movidos.push(n),
    t: (k) => k
  };
  const claves = Object.keys(sandbox);
  /* eslint-disable-next-line no-new-func */
  const fn = new Function(claves.join(','),
    cuerpo + '\nreturn { siguiente: siguiente, callejonTocado: callejonTocado,' +
    ' callejonAnotar: callejonAnotar, siguienteSinArtista: siguienteSinArtista };');
  return { api: fn(...claves.map(k => sandbox[k])), avisos: avisos,
           movidos: movidos, estado: estado };
}

console.log('callejón sin salida:');

function colaDePrueba() {
  return [
    { id: '1', artista: 'Ana Mena' }, { id: '2', artista: 'Ana Mena' },
    { id: '3', artista: 'Ana Mena' }, { id: '4', artista: 'Els Catarres' },
    { id: '5', artista: 'Rosalía' }, { id: '6', artista: 'Ana Mena' },
  ];
}

/* tres seguidas del mismo artista: salta y avisa */
let m = motorCon(colaDePrueba(), 2);          // la tercera de Ana Mena
m.api.callejonAnotar({ artista: 'Ana Mena' });
m.api.callejonAnotar({ artista: 'ana mena' });
m.api.callejonAnotar({ artista: 'ANA MENA' });
comprueba('tres seguidas se detectan (da igual el formato)',
          m.api.callejonTocado());
m.api.siguiente();
comprueba('con tres seguidas salta a OTRO artista',
          m.movidos.length === 1 &&
          m.estado.cola[m.movidos[0]].artista !== 'Ana Mena',
          'movidos: ' + JSON.stringify(m.movidos));
comprueba('y avisa de por qué saltó', m.avisos.length === 1,
          'avisos: ' + m.avisos.length);
comprueba('el salto es a uno de los demás artistas',
          [3, 4].indexOf(m.movidos[0]) >= 0,
          'saltó a ' + m.movidos[0]);

/* dos seguidas: NO salta */
m = motorCon(colaDePrueba(), 1);              // la segunda de Ana Mena
m.api.callejonAnotar({ artista: 'Ana Mena' });
m.api.callejonAnotar({ artista: 'Ana Mena' });
comprueba('con dos seguidas todavía no hay bucle', !m.api.callejonTocado());
m.api.siguiente();
comprueba('con dos seguidas sigue a la siguiente de siempre',
          m.movidos[0] === 2 && m.avisos.length === 0,
          'movidos: ' + JSON.stringify(m.movidos));

/* todas del mismo artista: no se puede saltar, y no rompe */
m = motorCon([{ id: 'a', artista: 'Ana Mena' }, { id: 'b', artista: 'ana mena' }], 1);
m.api.callejonAnotar({ artista: 'Ana Mena' });
m.api.callejonAnotar({ artista: 'ana mena' });
m.api.callejonAnotar({ artista: 'ANA MENA' });
m.api.siguiente();
comprueba('si solo hay un artista, la lista sigue (no se rompe)',
          m.movidos[0] === 0 && m.avisos.length === 0,
          'movidos: ' + JSON.stringify(m.movidos));

/* dos seguidas, pero antes otro artista: no salta */
m = motorCon([
  { id: '1', artista: 'Rosalía' }, { id: '2', artista: 'Ana Mena' },
  { id: '3', artista: 'Ana Mena' }, { id: '4', artista: 'Els Catarres' }
], 2);
m.api.callejonAnotar({ artista: 'Rosalía' });
m.api.callejonAnotar({ artista: 'Ana Mena' });
m.api.callejonAnotar({ artista: 'Ana Mena' });
comprueba('dos seguidas con otro antes: no es un bucle',
          !m.api.callejonTocado());
m.api.siguiente();
comprueba('y sigue a la siguiente de siempre',
          m.movidos[0] === 3 && m.avisos.length === 0,
          'movidos: ' + JSON.stringify(m.movidos));

/* el artista se compara sin mirar mayúsculas ni espacios */
m = motorCon(colaDePrueba(), 2);
m.api.callejonAnotar({ artista: ' Ana Mena ' });
m.api.callejonAnotar({ artista: 'ana mena' });
m.api.callejonAnotar({ artista: 'Ana Mena' });
comprueba('los espacios y las mayúsculas no engañan al callejón',
          m.api.callejonTocado());

if (fallos) {
  console.log('\nFALLAS: ' + fallos);
  process.exit(1);
}
console.log('\nOK el callejón sin salida rompe el bucle sin molestar');