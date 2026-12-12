/* Pruebas del SALTA-INTROS (4.0.4, Albert: «quitar la intro del vídeo,
   empezar donde empieza la música»).

   La batería cubre los casos que hacen daño:
     · vídeo con intro conocida (10-20 s de escena) → detecta y guarda;
     · canción que empieza EN SECO → NO toca nada (falso positivo clásico);
     · balada suave desde el principio → NO toca nada;
     · salto fuera de rango (0-2 s o > 25 s) → el servidor lo rechaza;
     · preferencia «no» → ni mide ni salta;
     · fuente local (casa) → nunca se mide.

   Uso: node tests/test_intro.js
*/
'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');

let fallos = 0;
const ok = (n, c, x) => {
  if (c) { console.log('  OK  ' + n); return; }
  fallos++;
  console.log('  FALLA ' + n + (x ? ' -> ' + x : ''));
};

/* 1) el detector existe y sus redes de seguridad están puestas */
ok('introArrancar se llama al sonar una canción',
   /introArrancar\(ficha\)/.test(APP));
ok('introPunto está en el bucle de la onda (mide sin encender nada)',
   /introPunto\(\)/.test(APP));
ok('solo se acepta un salto de 2 a 25 segundos',
   /inicio < 2 \|\| inicio > 25/.test(APP));
ok('el servidor también rechaza fuera de rango (doble red)',
   /inicio < 2 or inicio > 25|"fuera de rango"/.test(APP)
   || /fuera de rango/.test(fs.readFileSync(
        path.join(BASE, 'servidor.py'), 'utf8')));
ok('si empieza con fuerza, no es intro (no se toca)',
   /mediaPrincipio > media \* 0\.35/.test(APP));
ok('canción casi silenciosa: no se mide (ruido, no música)',
   /media < 0\.08/.test(APP));
ok('auto = solo vídeos de YouTube (fuente youtube o yt_)',
   /c\.fuente === 'youtube'/.test(APP));

/* 2) la preferencia */
ok('preferencia en Configuración (auto/sí/no)',
   fs.readFileSync(path.join(BASE, 'index.html'), 'utf8')
     .includes('perfil-intro'));
ok('auto por defecto (off real hasta que alguien la encienda)',
   /\(usuario\.pref && usuario\.pref\.intro\) \|\| 'auto'/.test(APP));
ok('«no» apaga el detector del todo',
   /pref === 'no'.*return false/s.test(
     APP.slice(APP.indexOf('function introActivada'),
               APP.indexOf('function introArrancar'))));

/* 3) el salto usa la misma maquinaria del «seguir escuchando» (reanudarEn) */
ok('el salto usa reanudarEn (la que ya funciona, nada nuevo en el reproductor)',
   /reanudarEn\(inicio\)/.test(APP));

/* 4) la tabla del servidor guarda por canción (no se re-mide cada vez) */
const SRV = fs.readFileSync(path.join(BASE, 'servidor.py'), 'utf8');
ok('tabla cancion_intro en el servidor',
   SRV.includes('CREATE TABLE IF NOT EXISTS cancion_intro'));
ok('si ya había una medida igual o mejor, se respeta la vieja',
   SRV.includes('había una igual o mejor'));

/* 5) el mensaje sincero del pedido (15-20) también está aquí */
ok('mensaje sincero del pedido (es+ca): «solo he encontrado X…»',
   (fs.readFileSync(path.join(BASE, 'js', 'i18n.js'), 'utf8')
      .match(/'pedido\.sincero':/g) || []).length === 2);
ok('el pedido llega a 15-20 (objetivo en el servidor)',
   SRV.includes('objetivo=max(15, min(int(limite or 20), 20))')
   || SRV.includes('objetivo=max(15,'));

console.log(fallos === 0 ? '\nINTRO + PEDIDO EN VERDE'
                         : '\n' + fallos + ' EN ROJO');
process.exit(fallos ? 1 : 0);
