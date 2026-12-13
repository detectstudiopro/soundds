/* Guardián del tema POR DEFECTO (Albert: «no te olvides del tema x defecto»).

   El tema de una cuenta SIN preferencia es «original»: oscuro de siempre,
   SIN cielo (ni estrellas ni luna). Estas pruebas clavan las tres piezas que
   lo hacen posible, porque el fallo de hoy (original lleno de estrellas,
   11/12/2026) salió de tocar la zona sin este filet.

   Uso: node tests/test_temas_default.js
*/
'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
const CIELO = fs.readFileSync(path.join(BASE, 'js', 'cielo.js'), 'utf8');
const INICIO = fs.readFileSync(path.join(BASE, 'js', 'inicio-v3.js'), 'utf8');
const TEMAS_CSS = fs.readFileSync(path.join(BASE, 'css', 'temas.css'), 'utf8');

let fallos = 0;
const ok = (n, c, x) => {
  if (c) { console.log('  OK  ' + n); return; }
  fallos++;
  console.log('  FALLA ' + n + (x ? ' -> ' + x : ''));
};

/* 1. el por defecto: la elección guardada manda; sin elección, en diciembre
      se pone «nadal» solo y el resto del año «original» (Albert, 12/12/2026). */
ok('temaActual(): una elección de verdad manda; «original»/«oscuro» son defecto',
   /const esDefecto = !elegido \|\| elegido === 'original' \|\| elegido === 'oscuro';\s*\n\s*if \(!esDefecto\) return elegido;/.test(APP));
ok('sin elección en diciembre: «nadal» automático',
   /hoy\.getMonth\(\) === 11 \|\| \(hoy\.getMonth\(\) === 0 && hoy\.getDate\(\) <= 6\)/.test(APP));
ok('reyes: clase en el body del 1 al 6 de enero',
   /esTemporadaReyes\(\)[\s\S]{0,120}getMonth\(\) === 0 && hoy\.getDate\(\) <= 6/.test(APP)
   && /classList\.toggle\('reyes', esTemporadaReyes\(\)\)/.test(APP));
ok('reyes: la escena cruza sobre el buscador del inicio',
   /reyes-escena/.test(INICIO) && /rey-camello/.test(INICIO) && /reyes-estrella/.test(INICIO));
ok('reyes: el muñeco de nieve vive en la tarjeta grande',
   /muneco-navidad/.test(INICIO) && /muneco-cabeza/.test(INICIO) && /muneco-sonrisa-grande/.test(INICIO));
ok('los camellos andan de verdad (patas con paso, no carteles)',
   /rey-pata-delantera-cercana/.test(INICIO) && /@keyframes reyPaso/.test(TEMAS_CSS)
   && /rey-cuello/.test(TEMAS_CSS));
ok('el muñeco pasea y la cabeza cae al lado, sobre la nieve',
   /@keyframes munecoPaseo/.test(TEMAS_CSS) && /munecoPaseo 24s/.test(TEMAS_CSS)
   && /transform: translate\(-26px, 58px\) rotate\(-38deg\)/.test(TEMAS_CSS));
ok('la estrella luce con todo el tema Navidad (no solo del 1 al 6)',
   /\[data-tema="nadal"\] \.reyes-estrella \{/.test(TEMAS_CSS)
   && !/body\.reyes \.reyes-estrella/.test(TEMAS_CSS));
ok('sin elección fuera de diciembre: «original»',
   /return elegido \|\| 'original';/.test(APP));
ok('«original» es el PRIMER tema del catálogo',
   /\{ clave: 'original' \}/.test(APP));

/* 2. la marca del cielo */
ok('aplicar «original» borra el tema y marca cielo=no',
   /clave === 'original'[\s\S]{0,120}delete document\.documentElement\.dataset\.tema;[\s\S]{0,220}dataset\.cielo = 'no'/.test(APP));
ok('cualquier otro tema LIMPIA la marca (no deja cielo apagado de un original anterior)',
   /delete document\.documentElement\.dataset\.cielo;/.test(APP));
ok('al entrar con original: marca + cielo parado',
   /if \(clave === 'original'\) \{\s*\n\s*delete document\.documentElement\.dataset\.tema;[\s\S]{0,320}?cieloParar\(\)/.test(APP));

/* 3. el cielo respeta la marca */
ok('cieloQuiere(): noche → estrellas, pero la marca cielo=no manda',
   /if \(tema === 'noche'\) return 'estrellas';\s*\n\s*if \(document\.documentElement\.dataset\.cielo === 'no'\) return '';/.test(CIELO));

/* 4. el tema de PRUEBA (sin guardar) también pasa por temaAplicar */
ok('probar un tema llama a temaAplicar (y la marca se actualiza sola)',
   /temaPrevia = clave;\s*\n\s*temaAplicar\(clave\);/.test(APP));

console.log(fallos === 0 ? '\nTEMA POR DEFECTO EN VERDE'
                         : '\n' + fallos + ' EN ROJO');
process.exit(fallos ? 1 : 0);
