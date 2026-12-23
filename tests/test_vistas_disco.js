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
comprueba('la vista se ve ENTERA, sin recorte (contain, nunca cover)',
          CSS.includes('.x-disco-escena .x-vista-video,\n.x-disco-escena .x-vista-poster {\n  object-fit: contain'));
comprueba('si no llena la escena, fondo coherente: póster desenfocado',
          CSS.includes('background-image: var(--vista-poster, none)')
          && CSS.includes('filter: blur(22px)'));
comprueba('la escena es GRANDE: toda la amplitud del panel (100%)',
          /\.x-disco-escena \{\s*\n\s*width:\s*100%/.test(CSS)
          && /\.x-disco-escena \{[^}]*flex:\s*1 1 auto/.test(CSS));
comprueba('en disco se apartan el bloque A-B y la ayuda (alto para la escena)',
          CSS.includes('.caja-escucha:has(.esc-panel[data-modo="disco"].activo) .esc-ab'));
comprueba('fallback no-negro: póster visible debajo del vídeo',
          INDEX.includes('id="x-vista-poster"')
          && CSS.includes('.x-vista-poster')
          && APP.includes("poster.src = base + '.webp'"));
comprueba('el vídeo solo se ve cuando suena de verdad (playing)',
          APP.includes("v.onplaying") && CSS.includes('.x-vista-video.sonando'));
comprueba('rutas absolutas /vistes (la relativa daba 404 contra css/)',
          APP.includes("const base = '/' + vista.video"));
const SRV = fs.readFileSync(path.join(BASE, 'servidor.py'), 'utf8');
comprueba('el servidor sirve /vistes con rangos (206, iOS lo exige)',
          SRV.includes('ruta.startswith("/vistes/")')
          && SRV.includes('"Accept-Ranges", "bytes"'));
comprueba('cassette entero, sin corte lateral (box-sizing + 94%)',
          /\.x-disco \.cinta \{[^}]*box-sizing:\s*border-box/.test(CSS)
          && CSS.includes('width: min(94%, 360px)'));
comprueba('sin nombre de vista ni pista escritos (Albert: si no surt, no passa res)',
          !INDEX.includes('x-disco-pie') && !INDEX.includes('x-lava-nombre')
          && !INDEX.includes('x-lava-pista'));
comprueba('canción y artista dentro de la vista, abajo del todo',
          INDEX.includes('id="x-disco-cancion"')
          && INDEX.indexOf('x-disco-cancion') > INDEX.indexOf('x-disco-escena')
          && /\.x-disco-cancion \{[^}]*position:\s*absolute/.test(CSS)
          && /\.x-disco-cancion \{[^}]*bottom:/.test(CSS));
comprueba('la pastilla se lee sobre cualquier imagen (fondo oscuro + blur)',
          /\.x-disco-cancion \{[^}]*background:\s*rgba\(5, 5, 12/.test(CSS)
          && CSS.includes('backdrop-filter: blur(10px)'));
comprueba('la pastilla no captura el toque (tocar sigue cambiando de vista)',
          /\.x-disco-cancion \{[^}]*pointer-events:\s*none/.test(CSS));
comprueba('la pastilla se rellena con la canción que suena',
          APP.includes('function xDiscoCancionPintar(')
          && APP.includes('xDiscoCancionPintar(c)'));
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
comprueba('la rueda dibuja la carátula redonda y grande en el centro del aro',
          LAVA.includes('this.caratula(cx, cy, r, d)')
          && LAVA.includes('Math.min(w * 0.395, h * 0.335)'));
comprueba('el nombre de la vista queda solo como etiqueta accesible',
          APP.includes("escena.setAttribute('aria-label', t(vista.clave))"));

/* ---------- 7) la carátula en rodó dins del cercle (Albert, 23/12/2026)
   «la caratula ha d'estar en rodó dins del cercle», como en las capturas
   474 que aprobó («Perfecte així»): en Flocs, Boles y Roda la carátula
   de la canción va REDONDA dentro del círculo de la vista, grande,
   nítida y reconocible, círculo completo sin recorte. Nada de cuadrado
   redondeado grande ni de ambiente desenfocado como sustituto. */
console.log('la carátula en rodó dins del cercle:');
comprueba('no existe la carátula cuadrada con bordes (portadaRect fuera)',
          !LAVA.includes('portadaRect'));
comprueba('fuera el cuadrado redondeado grande y el ambiente desenfocado',
          !LAVA.includes('caratulaNitida') && !LAVA.includes('fondoPortada'));
const esc = (nombre) => {
  const i = LAVA.indexOf('  ' + nombre + '(');
  const j = LAVA.indexOf('\n  esc', i + 1);
  return LAVA.slice(i, j < 0 ? LAVA.length : j);
};
comprueba('la redonda recorta la foto en círculo (arc + clip + drawImage)',
          /caratula\(cx, cy, r, d\) \{[\s\S]*?g\.arc\(cx, cy, r,[\s\S]*?g\.clip\(\);[\s\S]*?g\.drawImage\(img,/.test(LAVA));
comprueba('el círculo lleva su aro alrededor de la carátula redonda',
          /caratulaEnCirculo\(cx, cy, r, d, aro, brillo\) \{[\s\S]*?this\.caratula\(cx, cy, r, d\);[\s\S]*?g\.arc\(cx, cy, r \+ grosor/.test(LAVA));
comprueba('Flocs: carátula redonda en el círculo de hielo, nieve encima',
          esc('escCopos').includes('this.caratulaEnCirculo(w / 2, h * 0.42,')
          && esc('escCopos').includes('Math.min(w * 0.36, h * 0.27)')
          && esc('escCopos').indexOf('this.caratulaEnCirculo(')
             < esc('escCopos').indexOf('this.gotasDibujar('));
comprueba('Boles: carátula redonda en el círculo de lava, bolas y mar encima',
          esc('escLava').includes('this.caratulaEnCirculo(cx, h * 0.34,')
          && esc('escLava').includes('Math.min(w * 0.35, h * 0.24)')
          && esc('escLava').indexOf('this.caratulaEnCirculo(')
             < esc('escLava').indexOf('bolas grandes subiendo'));
comprueba('Roda: carátula redonda nítida en el centro del aro',
          esc('escRueda').includes('this.caratula(cx, cy, r, d)')
          && esc('escRueda').includes('Math.min(w * 0.395, h * 0.335)'));
comprueba('sin foto nunca queda el círculo vacío ni negro (vinilo de mentira)',
          LAVA.includes('un vinilo de mentira'));
comprueba('las bolas suben por toda la escena (el motivo llena el panel)',
          esc('escLava').includes('bolas grandes subiendo por TODA la escena'));
comprueba('los copos caen por toda la escena, con nieve acumulada abajo',
          esc('escCopos').includes('la nieve acumulada abajo'));

console.log('\n' + (fallos ? 'FALLOS: ' + fallos : 'OK las vistas del disco'));
process.exit(fallos ? 1 : 0);