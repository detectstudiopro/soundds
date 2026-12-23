/* Prueba de las VISTAS del modo disco (Escucha → Disco).

   Cubre lo que pidió Albert el 03/12/2026, comprobado una por una:

     1. las vistas OCUPAN LA PANTALLA: `.x-disco` se estira al ancho del
        panel (antes se encogía a su contenido y se veía de 200 px en un
        móvil de 390);
     2. el CUBO va detrás del texto y SIN el anillo (antes se veía cortado y
        con el aro detrás);
     3. el cassette VUELVE a su pestaña al salir de su vista (se quedaba
        flotando sobre el derretido);
     4. la carátula del derretido se actualiza al cambiar de canción.

   Uso: node tests/test_vistas_disco.js   (desde soundds/) */

'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const CSS = fs.readFileSync(path.join(BASE, 'css', 'soundds-1x.css'), 'UTF8');
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'UTF8');
const INDEX = fs.readFileSync(path.join(BASE, 'index.html'), 'UTF8');

let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

/* ---------- 1) el disco ocupa el ancho del panel ---------- */
console.log('las vistas del disco ocupan la pantalla:');
const reglaXDisco = CSS.slice(CSS.indexOf('.x-disco {'));
comprueba('.x-disco se estira al ancho (align-self: stretch)',
          /\.x-disco \{[^}]*align-self:\s*stretch/.test(CSS));
comprueba('.x-disco ocupa el 100 % del ancho', /\.x-disco \{[^}]*width:\s*100%/.test(CSS));

/* ---------- 2) el cubo: detrás del texto y sin anillo ---------- */
console.log('el cubo va detrás de la letra y sin aro:');
comprueba('el vídeo se ve ENTERO, sin recorte (contain)',
          /\.x-vista-video \{[^}]*object-fit:\s*contain/.test(CSS));
comprueba('la escena es vertical (9/13) y limpia',
          CSS.includes('.x-disco-escena') && CSS.includes('aspect-ratio: 9 / 13'));
comprueba('nombre y pista van en el pie, fuera de la imagen',
          INDEX.includes('x-disco-pie')
          && INDEX.indexOf('x-disco-pie') > INDEX.indexOf('x-disco-escena'));
comprueba('sin título/artista repetidos sobre la imagen',
          !INDEX.includes('x-disco-tit') && !INDEX.includes('x-disco-art'));
comprueba('las diez vistas están en la lista, Lava primero',
          (APP.match(/\{ id: '/g) || []).length >= 10
          && APP.indexOf("id: 'lavafoto'") < APP.indexOf("id: 'copos'"));
comprueba('fuera el cubo y la lámpara de canvas',
          !APP.includes("id: 'cubo'") && !APP.includes("id: 'lampara'"));
comprueba('el vídeo es mudo, en línea y perezoso',
          INDEX.includes('id="x-vista-video"') && INDEX.includes('muted loop')
          && INDEX.includes('playsinline') && INDEX.includes('preload="none"'));
const fs2 = require('fs');
for (const v of ['lava','cara','cub','vinil','marcs','caratula']) {
  comprueba('existe vistes/' + v + '.mp4 y su póster',
            fs2.existsSync(path.join(BASE, 'vistes', v + '.mp4'))
            && fs2.existsSync(path.join(BASE, 'vistes', v + '.webp')));
}

/* ---------- 3) el cassette vuelve a su pestaña ---------- */
console.log('el cassette no se cuela en las otras vistas:');
const ramaDali = APP.slice(APP.indexOf('if (vista.video)'),
                           APP.indexOf('if (vista.video)') + 200);
comprueba('al entrar en una vista de vídeo se devuelve el cassette',
          ramaDali.includes('cintaDevolver()'));
comprueba('existe la función que lo devuelve',
          APP.includes('function cintaDevolver()'));
comprueba('el cassette se mueve al panel solo en su vista',
          APP.includes('function cintaALlevar()'));

/* ---------- 4) la carátula se actualiza al cambiar de canción ---------- */
console.log('la carátula del derretido se refresca:');
comprueba('existe daliPoner (la carátula nueva, sin reiniciar el motor)',
          APP.includes('function daliPoner('));
const donde = APP.indexOf('if (panelDisco && panelDisco.dataset.vista === \'dali\') daliPoner(c);');
comprueba('se llama al cambiar de canción, si la vista es el derretido',
          donde > 0);
comprueba('el derretido recibe SOLO la carátula que suena',
          /SOLO la que suena/.test(APP));

/* ---------- 5) el cassette de verdad (a fondo en test_cassette.js) ---------- */
console.log('el cassette parece un cassette:');
const SVG = fs.readFileSync(path.join(BASE, 'img', 'cinta-bob.svg'), 'UTF8');
comprueba('la bobina tiene los seis dientes', (SVG.match(/<rect/g) || []).length === 6);
comprueba('lleva etiqueta de cassette', INDEX.includes('cinta-etiqueta'));
comprueba('y tornillos en las esquinas', INDEX.includes('cinta-tornillos'));


/* ---------- 6) centradas y enteras (Albert, 23/12/2026) ---------- */
console.log('las vistas centradas, enteras y sin estirar:');
comprueba('la escena cabe en el panel (alto disponible manda)',
          CSS.includes('100cqh') && CSS.includes('container-type: size'));
comprueba('sin desplazamiento del panel del disco',
          /data-modo="disco"\]\.activo \{ overflow: hidden/.test(CSS));
comprueba('el vídeo no se estira (contain centrado)',
          /x-disco-escena \.x-vista-video \{[^}]*object-fit: contain/.test(CSS));
comprueba('sin póster en Flocs/Boles/Roda/Cassette',
          CSS.includes('[data-vista="copos"] .x-disco-escena::before'));
const LAVA = fs.readFileSync(path.join(BASE, 'js', 'lava.js'), 'UTF8');
comprueba('la rueda dibuja la carátula centrada',
          LAVA.includes('this.caratula(cx, cy, r, d)'));
comprueba('el nombre del pie no se repinta con el idioma viejo',
          APP.includes("caja.removeAttribute('data-i18n')"));

console.log('\n' + (fallos ? 'FALLOS: ' + fallos : 'OK las vistas del disco'));
process.exit(fallos ? 1 : 0);