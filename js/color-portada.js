/* SoundDS — COLOR DE LA PORTADA.
 *
 * La interfaz se tiñe con los colores de la carátula de la canción que suena.
 * Es la mejora 10 de la cola: barata y se nota mucho.
 *
 * Cómo funciona:
 *   1. se recibe la dirección de la portada (la misma que va al reproductor
 *      del sistema, así que ya está resuelta: local para las de casa y
 *      «/api/caratula» para las de fuera);
 *   2. se baja la imagen y se pinta en un lienzo diminuto (48×48);
 *   3. de todos los píxeles se elige el color más vivo (saturación × cantidad);
 *   4. de ese color se calculan el de hover, la tinta que se lee encima y el
 *      fondo translúcido, y se escriben en las variables de CSS.
 *
 * Si la imagen no se puede leer (se ha ido, es de otro sitio sin permiso, es
 * un SVG…), no se toca nada: la app se queda con sus colores de siempre.
 * Nada de errores en la consola por una carátula.
 */
(function () {
  'use strict';

  var ANCHO = 48, ALTO = 48;

  /* Los colores de siempre, por si hay que volver a ellos. */
  var POR_OMISION = null;

  function vars() {
    var raiz = document.documentElement;
    if (!POR_OMISION) {
      var est = getComputedStyle(raiz);
      POR_OMISION = {
        '--acento': est.getPropertyValue('--acento').trim(),
        '--acento-osc': est.getPropertyValue('--acento-osc').trim(),
        '--acento-texto': est.getPropertyValue('--acento-texto').trim(),
        '--acento-claro': est.getPropertyValue('--acento-claro').trim()
      };
    }
    return raiz;
  }

  function poner(clave, valor) {
    if (!valor) return;
    document.documentElement.style.setProperty(clave, valor);
  }

  /* rgb( r, g, b ) -> "#rrggbb" */
  function aHex(r, g, b) {
    function dos(n) { return ('0' + Math.round(n).toString(16)).slice(-2); }
    return '#' + dos(r) + dos(g) + dos(b);
  }

  /* ¿Es un color que sirve de acento? Se descartan los demasiado oscuros o
     claros: no se verían. */
  function sirve(r, g, b, vistos) {
    if (vistos < 6) return false;               /* muy poco de ese color */
    var max = Math.max(r, g, b), min = Math.min(r, g, b);
    /* Solo fuera el negro casi puro y el blanco puro. Las portadas CLARAS
       valen: si no, la mitad de la biblioteca se quedaría sin color. El
       contraste se arregla al pintar (el acento se oscurece y la tinta se
       elige según su luminancia). */
    if (max < 40 || max > 252) return false;
    var sat = max === 0 ? 0 : (max - min) / max;
    return sat > 0.18;                          /* grises: fuera */
  }

  function calcular(pixeles) {
    var cubos = {};
    for (var i = 0; i < pixeles.length; i += 4) {
      var r = pixeles[i], g = pixeles[i + 1], b = pixeles[i + 2];
      var a = pixeles[i + 3];
      if (a < 128) continue;
      /* Se agrupa en cubos de 32 para que los tonos casi iguales sumen. */
      var clave = (r >> 5) + ',' + (g >> 5) + ',' + (b >> 5);
      var c = cubos[clave] || (cubos[clave] = { r: 0, g: 0, b: 0, n: 0 });
      c.r += r; c.g += g; c.b += b; c.n++;
    }

    var mejor = null, mejorPuntos = 0;
    for (var k in cubos) {
      var c = cubos[k];
      var r = c.r / c.n, g = c.g / c.n, b = c.b / c.n;
      if (!sirve(r, g, b, c.n)) continue;
      var max = Math.max(r, g, b), min = Math.min(r, g, b);
      var sat = (max - min) / max;
      /* Puntúa la saturación y la cantidad de píxeles: un color vivo que
         ocupa mucha portada gana a un par de píxeles chillones. */
      var puntos = sat * Math.min(c.n, 300);
      if (puntos > mejorPuntos) { mejorPuntos = puntos; mejor = { r: r, g: g, b: b }; }
    }
    return mejor;
  }

  function pintar(color) {
    vars();
    var r = color.r, g = color.g, b = color.b;

    /* Para que el texto de encima se lea, el acento se aclara u oscurece
       hasta que contraste de verdad. */
    var lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
    var factor = lum > 0.6 ? 0.62 : (lum < 0.28 ? 1.55 : 1);
    poner('--acento', aHex(r * factor, g * factor, b * factor));

    /* El de hover: un paso más claro (u oscuro) que el acento. */
    var f2 = lum > 0.6 ? 0.82 : 1.28;
    poner('--acento-osc', aHex(r * f2, g * f2, b * f2));

    /* Tinta: blanca sobre acentos oscuros, oscura sobre claros. */
    poner('--acento-texto', lum > 0.55 ? '#12071a' : '#ffffff');

    /* Fondo translúcido del acento, para los sitios que ya lo usaban. */
    poner('--acento-claro', 'rgba(' + Math.round(r) + ',' + Math.round(g) + ','
          + Math.round(b) + ',0.14)');
  }

  /* Volver a los colores de la app (carátula que no se puede leer). */
  function porOmision() {
    if (!POR_OMISION) return;
    for (var k in POR_OMISION) {
      document.documentElement.style.setProperty(k, POR_OMISION[k]);
    }
  }

  function aplicar(url) {
    if (!url || typeof document === 'undefined') return;
    if (!document.createElement('canvas').getContext) { porOmision(); return; }

    var img = new Image();
    /* same-origin o nada: así el lienzo no se contamina y se puede leer. */
    if (/^https?:/.test(url)) { /* de fuera: sin crossOrigin no se puede leer */ }
    else { img.crossOrigin = 'anonymous'; }

    img.onload = function () {
      try {
        var l = document.createElement('canvas');
        l.width = ANCHO; l.height = ALTO;
        var ctx = l.getContext('2d');
        ctx.drawImage(img, 0, 0, ANCHO, ALTO);
        var px = ctx.getImageData(0, 0, ANCHO, ALTO).data;
        var color = calcular(px);
        if (color) pintar(color); else porOmision();
      } catch (e) {
        /* Lienzo contaminado (imagen de otro sitio): colors de siempre. */
        porOmision();
      }
    };
    img.onerror = function () { porOmision(); };
    img.src = url;
  }

  window.ColorPortada = { aplicar: aplicar, porOmision: porOmision };
})();