/* Carrusel coverflow de vidrio (Albert, 29/12/2026): la lógica pura de
 * js/carrusel.js y que la vista está enganchada sin tocar reproductor,
 * búsqueda ni MediaSession.
 *
 * Uso: node tests/test_carrusel.js   (desde la raíz de soundds/) */
'use strict';
const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
let fallos = 0;
function comprueba(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

(async () => {
  const car = await import(path.join(BASE, 'js', 'carrusel.js'));

  /* Ventana: central + vecinas, con vuelta a la cola. */
  const v = car.ventanaCarrusel(10, 0, 2);
  comprueba('ventana de 5 tarjetas', v.length === 5, JSON.stringify(v));
  comprueba('la central es la que suena',
    v.some(x => x.offset === 0 && x.indice === 0));
  comprueba('la anterior de la primera es la última',
    v.some(x => x.offset === -1 && x.indice === 9));
  comprueba('la siguiente de la última es la primera',
    car.ventanaCarrusel(10, 9, 2).some(x => x.offset === 1 && x.indice === 0));
  comprueba('cola corta no repite tarjetas',
    car.ventanaCarrusel(2, 0, 2).length === 2);
  comprueba('cola de una sola canción',
    car.ventanaCarrusel(1, 0, 2).length === 1);
  comprueba('sin cola no hay ventana', car.ventanaCarrusel(0, 0, 2).length === 0);
  comprueba('centro fuera de rango no hay ventana',
    car.ventanaCarrusel(5, 9, 2).length === 0);

  /* Transformación: central recta y delante; laterales giradas. */
  const c0 = car.transformacionCarrusel(0);
  comprueba('central recta, sin giro ni desplazamiento',
    c0.x === 0 && c0.giroY === 0 && c0.escala === 1 && c0.opacidad === 1);
  const c1 = car.transformacionCarrusel(1);
  const cm1 = car.transformacionCarrusel(-1);
  comprueba('laterales giradas en sentidos opuestos',
    c1.giroY < 0 && cm1.giroY > 0 && c1.x > 0 && cm1.x < 0);
  comprueba('laterales más pequeñas y detrás',
    c1.escala < 1 && c1.capa < c0.capa && c1.opacidad < 1);
  comprueba('fuera de la ventana, invisible',
    car.transformacionCarrusel(3).opacidad === 0);

  /* Toque y deslizamiento. */
  comprueba('tocar la central reproduce/pausa',
    car.accionToqueCarrusel(0) === 'playpause');
  comprueba('tocar una lateral va a ella',
    car.accionToqueCarrusel(1) === 'ir' && car.accionToqueCarrusel(-2) === 'ir');
  comprueba('deslizar a la izquierda avanza', car.pasoSwipeCarrusel(-80) === 1);
  comprueba('deslizar a la derecha retrocede', car.pasoSwipeCarrusel(80) === -1);
  comprueba('deslizamiento corto no hace nada', car.pasoSwipeCarrusel(-10) === 0);

  /* Enganche en la app: pestaña, panel, i18n ca/es y CSS de vidrio. */
  const html = fs.readFileSync(path.join(BASE, 'index.html'), 'utf8');
  const app = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
  const i18n = fs.readFileSync(path.join(BASE, 'js', 'i18n.js'), 'utf8');
  const css = fs.readFileSync(path.join(BASE, 'css', 'acceso.css'), 'utf8');

  comprueba('pestaña Carrusel en la vista de escucha',
    html.includes('data-modo="carrusel"') && html.includes('esc.carrusel'));
  comprueba('panel del carrusel con SOUNDDS detrás',
    html.includes('esc-panel" data-modo="carrusel"') && html.includes('car-fondo'));
  comprueba('app.js importa la lógica pura',
    app.includes("from './carrusel.js?v=__VERSION__'"));
  comprueba('central confirma con mover(), el camino de siempre',
    app.includes('_carSiguiendo = true; _carCentro = indice;')
    && app.includes('mover(indice)'));
  comprueba('lateral y swipe solo miran: no reproducen ni resuelven',
    app.includes('_carCentro = indice;')
    && app.includes('solo carátulas: no suena ni se resuelve nada')
    && !app.includes('destino !== estado.indice) mover(destino)'));
  comprueba('la central usa el mismo play/pausa que esc-play',
    app.includes("accionToqueCarrusel(offset) === 'playpause'"));
  comprueba('textos ca/es del carrusel',
    (i18n.match(/'esc\.carrusel':/g) || []).length === 2
    && (i18n.match(/'ayuda\.escCarrusel':/g) || []).length === 2
    && (i18n.match(/'carrusel\.ayuda':/g) || []).length === 2);
  /* 5.0.12: en el iPhone real el panel salía verde y vacío. Nada de
     preserve-3d/backdrop-filter en las tarjetas, escena que cabe en el
     panel y central visible también con cola de una. */
  const bloqueCar = css.slice(css.indexOf('.car-escena'),
                              css.indexOf('.car-estado'));
  comprueba('tarjetas sin preserve-3d ni backdrop-filter (WebKit iOS)',
    !bloqueCar.includes('preserve-3d') && !bloqueCar.includes('backdrop-filter'));
  comprueba('escena sin alto mínimo que recorte el panel',
    bloqueCar.includes('min-height: 0') && !bloqueCar.includes('340px'));
  comprueba('sin translateZ en el pintado',
    !app.includes("translateZ(' + tr.z"));
  comprueba('cola de una: la central se pinta igual',
    car.ventanaCarrusel(1, 0, 2).length === 1
    && app.includes('cola = [actual]; centro = 0'));
  comprueba('sonarFicha sincroniza la cola (hero de inicio)',
    app.includes('estado.cola = biblioteca.slice(); estado.indice = i;')
    && app.includes('estado.cola = [ficha]; estado.indice = 0;'));
  comprueba('reintento de audio fuerza re-resolución sin caché',
    app.includes('sonarFicha(c, { reintento: true, forzar: true })'));

  /* 5.0.13 (vídeo de l'Albert): cadena de cançons mortes, capçalera
     desajustada i decoració gegant. */
  comprueba('generació anti-cursa a sonarFicha',
    app.includes('const gen = ++_sonarGen;')
    && (app.match(/if \(!vigente\(\)\) return false;/g) || []).length >= 4);
  comprueba('reintent vell no ressuscita la cançó anterior',
    app.includes('sonandoAhora.id === idFallo'));
  comprueba('fallo de resolució salta una vegada, amb topall',
    app.includes('function saltarPorErrorSiCabe()')
    && app.includes('_saltosPorError >= 3'));
  comprueba('capçalera i carrusel sincronitzats en començar',
    app.includes("$('esc-titulo').textContent = ficha.titulo")
    && app.includes("escModo === 'carrusel') carruselPintar()"));
  comprueba('swipe no dispara també el click de la targeta',
    app.includes('swipeHasta'));
  const ini = fs.readFileSync(path.join(BASE, 'js', 'inicio-v3.js'), 'utf8');
  comprueba('decoració amb mides tancades als SVG',
    ini.includes('<svg width="40" height="40" viewBox="0 0 60 60">')
    && ini.includes('width="48" height="31"'));

  /* 5.0.15: carrusel a tot arreu amb cançons + selector 3 vistes. */
  comprueba('component coverflow genèric reutilitzable',
    app.includes('function coverflowMontar(caja, items, alConfirmar, extra)')
    && app.includes('window.coverflowMontar = coverflowMontar'));
  comprueba('selector icones/llista/carrusel persistent',
    app.includes("['iconos','lista','carrusel']")
    && app.includes("localStorage.setItem('soundds.vista', modoVista)"));
  comprueba('biblioteca, favorits, llista, cerca i la teva música en carrusel',
    (app.match(/coverflowMontar\(/g) || []).length >= 6);
  comprueba('«+ Llista» a cada resultat també en carrusel',
    app.includes('anadir-lista') && app.includes('resultados-cf'));
  comprueba('textos ca/es del selector',
    (i18n.match(/'bib\.carrusel':/g) || []).length === 2);
  const ini2 = fs.readFileSync(path.join(BASE, 'js', 'inicio-v3.js'), 'utf8');
  comprueba('secció carrusel a l\'inici v3',
    ini2.includes('v3-coverflow') && ini2.includes('window.coverflowMontar'));

  comprueba('sense variable l fora d\'àmbit a la lletra per paraules',
    app.includes('const linea = letraPalabras[k];')
    && !app.includes('const ini = l.palabras'));
  comprueba('la que sona es distingeix mentre es navega',
    app.includes('car-sonando') && app.includes('const esActual = indice === estado.indice;'));

  console.log(fallos ? 'FALLAS:' + fallos : 'OK');
  process.exit(fallos ? 1 : 0);
})();
