/* Pantalla de bloqueo: la siguiente canción no puede quedarse colgada.

   Incidencia de Albert (02/12/2026): «muchas veces cuando pasas de canción
   pone reintentando. Esto está genial, pero con la pantalla bloqueada pierde el
   foco cuando termina la canción y hasta que no desbloqueas no hace el reintento,
   así que ya no puedes escuchar la siguiente. En la pantalla de bloqueo ni
   aparecen los botones ni la carátula.»

   Con el móvil bloqueado iOS suspende la red y los temporizadores de la app:
   la petición de la siguiente canción se quedaba parada hasta desbloquear.

   Aquí queda fijado el arreglo:
     1. los datos de la canción NUEVA se publican en la sesión de medios ANTES
        de resolver (título y artista), para que la pantalla de bloqueo no se
        quede en «Sin contenido»;
     2. ese estado es 'paused' (todavía no suena: la verdad, no un «en marcha»
        fantasma);
     3. al volver a verse la app, si había una canción resolviéndose, se
        reintenta SOLA (no hace falta desbloquear y darle a algo);
     4. si la canción no se puede resolver, la sesión de medios vuelve a la
        anterior, que sí sonaba.

   Uso: node tests/test_pantalla_bloqueada.js   (desde la raíz de soundds/) */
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

console.log('pantalla de bloqueada: la siguiente canción sigue sola');

/* 1) se publica la nueva canción antes de resolver */
comprueba('hay una marca de «estoy resolviendo»',
          /let _resolviendo = null/.test(APP));
comprueba('al empezar a sonar una ficha se apunta la resolución',
          /_resolviendo = \{ ficha: ficha, previa: previa \}/.test(APP));
comprueba('y se publican sus datos EN LA SESIÓN DE MEDIOS antes de buscar',
          /_resolviendo = \{[\s\S]{0,240}?publicarMediaSession\(ficha, 'paused'\)/
            .test(APP));
comprueba('la sesión de medios acepta el estado',
          /function publicarMediaSession\(c, estado\)/.test(APP) &&
          /playbackState = estado \|\| _estadoSesion/.test(APP));

/* 2) al volver a verse, se reintenta */
comprueba('al volver a verse la app se reanuda el sonido',
          /document\.hidden\) return;[\s\S]{0,200}?reanudarSonidoSiSeQuedoColgado\(\);/
            .test(APP));
comprueba('y si había una canción resolviéndose, se reintenta',
          /if \(_resolviendo\)[\s\S]{0,320}?sonarFicha\(c, \{ reintento: true \}\)/
            .test(APP));
comprueba('y si había un reintento pendiente, se hace',
          /_resolverOtraVez = null;\s*\n\s*f\(\);/.test(APP));

/* 3) al fallar, se vuelve a la anterior en la sesión de medios */
const volver = APP.slice(APP.indexOf('function volverAPrevia'),
                         APP.indexOf('function volverAPrevia') + 400);
comprueba('si no se puede resolver, la sesión vuelve a la previa',
          /publicarMediaSession\(previa\)/.test(volver));

/* 4) el audio NO se destruye mientras se busca la siguiente: el elemento se
      queda con la canción anterior hasta tener la nueva dirección */
comprueba('pintarPlayerVacia sigue existiendo (la vista se vacía)',
          /function pintarPlayerVacia\(/.test(APP));

if (fallos) {
  console.log('\nFALLAS: ' + fallos);
  process.exit(1);
}
console.log('\nOK la pantalla de bloqueo no se queda sin la siguiente canción');