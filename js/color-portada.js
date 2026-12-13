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

  /* ---- Contraste real (WCAG) para que el acento se LEA como texto ----
   * Un color saturado de luminancia media (un azul o un rojo vivos de
   * portada) sobre el fondo oscuro de la app quedaba a ~2-3:1: el texto
   * con var(--acento) era inleíble (Albert, 13/12/2026). La solución no
   * es quitar el color de la portada, sino mover su LUMINOSIDAD (misma
   * tinta) hasta que contraste de verdad contra los fondos del tema. */
  function luminancia(c) {
    function lin(v) {
      v /= 255;
      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
    }
    return 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2]);
  }

  function contraste(a, b) {
    var x = luminancia(a), y = luminancia(b);
    if (x < y) { var t = x; x = y; y = t; }
    return (x + 0.05) / (y + 0.05);
  }

  function parseColor(str) {
    if (!str) return null;
    str = String(str).trim();
    var m = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(str);
    if (m) {
      var h = m[1];
      if (h.length === 3) h = h[0] + h[0] + h[1] + h[1] + h[2] + h[2];
      return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16),
              parseInt(h.slice(4, 6), 16)];
    }
    m = /^rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)/i.exec(str);
    if (m) return [+m[1], +m[2], +m[3]];
    return null;
  }

  function rgbAHsl(r, g, b) {
    r /= 255; g /= 255; b /= 255;
    var max = Math.max(r, g, b), min = Math.min(r, g, b), h = 0, s = 0;
    var l = (max + min) / 2;
    if (max !== min) {
      var d = max - min;
      s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
      if (max === r) h = (g - b) / d + (g < b ? 6 : 0);
      else if (max === g) h = (b - r) / d + 2;
      else h = (r - g) / d + 4;
      h *= 60;
    }
    return { h: h, s: s, l: l };
  }

  function hslARgb(h, s, l) {
    h = ((h % 360) + 360) % 360;
    var c = (1 - Math.abs(2 * l - 1)) * s;
    var x = c * (1 - Math.abs((h / 60) % 2 - 1));
    var m = l - c / 2;
    var rgb;
    if (h < 60) rgb = [c, x, 0];
    else if (h < 120) rgb = [x, c, 0];
    else if (h < 180) rgb = [0, c, x];
    else if (h < 240) rgb = [0, x, c];
    else if (h < 300) rgb = [x, 0, c];
    else rgb = [c, 0, x];
    return [Math.round((rgb[0] + m) * 255), Math.round((rgb[1] + m) * 255),
            Math.round((rgb[2] + m) * 255)];
  }

  /* Mueve la luminosidad hasta 4,5:1 contra TODAS las superficies; elige
     la dirección que llega con menos pasos (o el mejor contraste si el
     4,5 no existe porque las superficies tiran a lados opuestos). */
  function ajustarParaContraste(r, g, b, superficies) {
    var hsl = rgbAHsl(r, g, b);
    var mejor = null;
    [-1, 1].forEach(function (dir) {
      for (var paso = 0; paso <= 50; paso++) {
        var l = Math.max(0, Math.min(1, hsl.l + dir * paso * 0.02));
        var rgb = hslARgb(hsl.h, hsl.s, l);
        var ratio = Math.min.apply(null, superficies.map(function (s) {
          return contraste(rgb, s);
        }));
        var cand = { rgb: rgb, dir: dir, paso: paso, ratio: ratio,
                     llega: ratio >= 4.5 };
        if (!mejor || (cand.llega && !mejor.llega) ||
            (cand.llega === mejor.llega &&
             (cand.llega ? cand.paso < mejor.paso : cand.ratio > mejor.ratio))) {
          mejor = cand;
        }
        if (cand.llega || l <= 0 || l >= 1) break;
      }
    });
    return mejor;
  }

  /* Los fondos CONTRA los que el acento tiene que leerse en este tema. */
  function superficiesDe(r, g, b) {
    var tema = (document.documentElement.dataset || {}).tema;
    if (tema === 'camaleon') {
      var t = function (v, k, base) { return Math.round(v * k + base); };
      return [[t(r, 0.22, 8), t(g, 0.22, 8), t(b, 0.22, 8)],
              [t(r, 0.30, 12), t(g, 0.30, 12), t(b, 0.30, 12)]];
    }
    var est = getComputedStyle(document.documentElement);
    var fondo = parseColor(est.getPropertyValue('--fondo'));
    var alto = parseColor(est.getPropertyValue('--fondo-alto'));
    var s = [];
    if (fondo) s.push(fondo);
    if (alto) s.push(alto);
    return s.length ? s : [[18, 18, 26], [26, 26, 36]];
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

    /* Contraste REAL del acento como texto (4.3.1): se mueve su
       luminosidad (misma tinta) hasta 4,5:1 contra los fondos del tema
       activo. Antes los tonos medios quedaban a ~2-3:1 e inleíbles. */
    var ajustado = ajustarParaContraste(r, g, b, superficiesDe(r, g, b));
    poner('--acento', aHex(ajustado.rgb[0], ajustado.rgb[1], ajustado.rgb[2]));

    /* El de hover: un paso más en la dirección que ya contrastó. */
    var hslOsc = rgbAHsl(ajustado.rgb[0], ajustado.rgb[1], ajustado.rgb[2]);
    hslOsc.l = Math.max(0, Math.min(1, hslOsc.l + ajustado.dir * 0.07));
    var osc = hslARgb(hslOsc.h, hslOsc.s, hslOsc.l);
    poner('--acento-osc', aHex(osc[0], osc[1], osc[2]));

    /* Tinta sobre el acento: la que más contraste dé de verdad. */
    var tintaBlanca = contraste([255, 255, 255], ajustado.rgb);
    var tintaOscura = contraste([18, 7, 26], ajustado.rgb);
    poner('--acento-texto', tintaOscura > tintaBlanca ? '#12071a' : '#ffffff');

    /* Fondo translúcido del acento, para los sitios que ya lo usaban. */
    poner('--acento-claro', 'rgba(' + Math.round(r) + ',' + Math.round(g) + ','
          + Math.round(b) + ',0.14)');

    /* TEMA CAMALEÓN (de TamPlay, 10/12/2026): con esta piel, la app entera
       se tiñe con la portada, no solo el acento. Tarjetas, bordes y los tres
       globos del centro toman el color de lo que suena. */
    if ((document.documentElement.dataset || {}).tema === 'camaleon') {
      var Rc = Math.round(r), Gc = Math.round(g), Bc = Math.round(b);
      poner('--tarjeta', 'rgba(' + Rc + ',' + Gc + ',' + Bc + ',0.16)');
      poner('--tarjeta-hover', 'rgba(' + Rc + ',' + Gc + ',' + Bc + ',0.26)');
      poner('--borde', 'rgba(' + Rc + ',' + Gc + ',' + Bc + ',0.34)');
      poner('--borde-hover', 'rgba(' + Rc + ',' + Gc + ',' + Bc + ',0.55)');
      poner('--v3-tarjeta', 'rgba(' + Rc + ',' + Gc + ',' + Bc + ',0.10)');
      poner('--v3-tarjeta-fuerte', 'rgba(' + Rc + ',' + Gc + ',' + Bc + ',0.18)');
      poner('--v3-borde', 'rgba(' + Rc + ',' + Gc + ',' + Bc + ',0.28)');
      poner('--v3-borde-fuerte', 'rgba(' + Rc + ',' + Gc + ',' + Bc + ',0.48)');
      poner('--globo-1', 'rgba(' + Rc + ',' + Gc + ',' + Bc + ',0.20)');
      poner('--globo-2', 'rgba(' + Math.min(255, Rc + 40) + ',' +
            Math.min(255, Gc + 40) + ',' + Math.min(255, Bc + 40) + ',0.13)');

      /* FONDO TEÑIDO SUAVE: el fondo no es el color literal (una portada
         clara lo dejaría todo ilegible) sino una mezcla MUY OSCURA con el
         tinte de la portada: portada roja → fondo casi negro con tinte
         rojo. Siempre se lee, y se nota que «la app es de ese color». */
      function tinte(v) { return Math.round(v * 0.22 + 8); }   // 22% del color, mínimo 8
      poner('--fondo', 'rgb(' + tinte(Rc) + ',' + tinte(Gc) + ',' + tinte(Bc) + ')');
      var t2 = function (v) { return Math.round(v * 0.30 + 12); };
      poner('--fondo-alto', 'rgb(' + t2(Rc) + ',' + t2(Gc) + ',' + t2(Bc) + ')');
      var t3 = function (v) { return Math.round(v * 0.26 + 9); };
      poner('--v3-fondo', 'rgb(' + t3(Rc) + ',' + t3(Gc) + ',' + t3(Bc) + ')');
      var t4 = function (v) { return Math.round(v * 0.34 + 14); };
      poner('--v3-fondo2', 'rgb(' + t4(Rc) + ',' + t4(Gc) + ',' + t4(Bc) + ')');
      poner('--tapa-oscura', 'rgba(' + tinte(Rc) + ',' + tinte(Gc) + ',' + tinte(Bc) + ',0.86)');
      poner('--panel-solido', 'rgba(' + t2(Rc) + ',' + t2(Gc) + ',' + t2(Bc) + ',0.97)');
    }
  }

  /* Volver a los colores de la app (carátula que no se puede leer). */
  function porOmision() {
    if (!POR_OMISION) return;
    for (var k in POR_OMISION) {
      document.documentElement.style.setProperty(k, POR_OMISION[k]);
    }
  }

  /* Las imágenes de FUERA (ytimg, Deezer…) no se pueden leer en un lienzo si
     se cargan directas: el navegador las marca «contaminadas» y
     getImageData() revienta. Se piden con crossOrigin=anonymous; si la
     fuente no lo permite (no manda cabeceras CORS), se pide por el proxy de
     casa (/api/caratula-remota), que sirve la imagen CON esas cabeceras
     (11/12/2026: con portadas de YouTube el camaleón no se teñía). */
  function urlLegible(url) {
    if (!/^https?:/.test(url)) return url;         // de casa: tal cual
    return '/api/caratula-remota?u=' + encodeURIComponent(url);
  }

  function aplicar(url) {
    if (!url || typeof document === 'undefined') return;
    if (!document.createElement('canvas').getContext) { porOmision(); return; }

    var img = new Image();
    img.crossOrigin = 'anonymous';

    var probado = { directo: false, proxy: false };
    var urlDirecta = url;

    function cargar(u, esProxy) {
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
          /* Lienzo contaminado: intento por proxy (una vez). */
          if (!esProxy) cargar(urlLegible(urlDirecta), true);
          else porOmision();
        }
      };
      img.onerror = function () {
        if (!esProxy) cargar(urlLegible(urlDirecta), true);
        else porOmision();
      };
      img.src = u;
    }

    cargar(urlLegible(url), /^https?:/.test(url));
  }

  window.ColorPortada = { aplicar: aplicar, porOmision: porOmision };
})();