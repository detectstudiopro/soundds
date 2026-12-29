# Carrusel coverflow de vidrio — 5.0.11 (29/12/2026, en producción; veredicto iPhone pendiente)

Albert aprobó el 29/12/2026, tras ver una prueba interactiva, una vista
nueva de carrusel de canciones tipo coverflow de vidrio: la canción que
suena en el centro, grande y recta; las vecinas de la cola a los lados,
giradas en 3D (rotateY) y más pequeñas; tarjetas de vidrio
(glassmorphism, `backdrop-filter` con fallback de fondo sólido); el
nombre SOUNDDS gigante semitransparente detrás; deslizar con el dedo y
tocar una tarjeta lateral para moverse; tocar la central
reproduce/pausa.

## Dónde encaja (punto de integración elegido)

Pestaña nueva **«Carrusel»** en la vista de escucha, al lado de
Carátula / Letra / Ecualizador / Karaoke / Disco / Análisis. Es el punto
menos invasivo: la vista de escucha ya es «formas de mirar lo que
suena», el panel se pinta solo cuando su pestaña está activa y no se
toca ninguna vista existente. Las vistas del disco (grandes, enteras,
sin recortar, cámara quieta) quedan como estaban: el carrusel es una
vista **añadida**, no sustituye nada.

También entra en el ciclo de tocar la carátula/ecualizador
(`ORDEN_MODO`), entre Disco y Análisis, en el orden de las pestañas.

## Qué se ha tocado

- `js/carrusel.js` (nuevo): lógica pura — ventana de tarjetas con
  vuelta a la cola, transformación 3D por offset, acción de toque y
  paso de deslizamiento. Sin DOM, sin reproductor, sin red.
- `index.html`: pestaña `data-modo="carrusel"` y panel con escena,
  fondo SOUNDDS y contenedor de tarjetas.
- `css/acceso.css`: escena con `perspective`, tarjetas de vidrio con
  `backdrop-filter` y fallback `@supports not` de fondo sólido;
  animación solo con `transform`/`opacity`;
  `prefers-reduced-motion` sin transición.
- `js/app.js`: import de la lógica pura, `carruselPintar()` y
  `carruselEnganchar()` (swipe), pintado al entrar en la pestaña y al
  cambiar de canción si la pestaña está activa.
- `js/i18n.js`: `esc.carrusel`, `ayuda.escCarrusel` y `carrusel.ayuda`
  en castellano y catalán (paridad ca/es).
- `tests/test_carrusel.js` (nuevo): lógica pura y enganche.

## Reglas duras respetadas

- **Reproductor intacto**: tocar una lateral llama a `mover(indice)`,
  el mismo camino que «siguiente»/«anterior»; tocar la central hace lo
  mismo que el botón `esc-play` (`pausarYGuardar()` / `player.resume()`).
- **Lock screen / MediaSession intactos**: `app.js` sigue siendo el
  único propietario; el carrusel no publica nada.
- **Búsqueda y resolución de audio intactas**: el carrusel solo lee
  `estado.cola`/`estado.indice` y las portadas ya conocidas
  (`portada(c)`); no hace peticiones ni entra en buscar→sonar.
- **Paridad ca/es** en todo texto nuevo.
- Sin coste en las demás vistas: solo se pinta con la pestaña activa.

## Verificación local (29/12/2026)

- `node tests/test_carrusel.js`: 24/24 en verde (ventana con vuelta,
  cola corta/de una/sin cola, transformación central/laterales, toque,
  swipe, pestaña/panel/i18n/CSS presentes).
- `node --check js/app.js` y `js/carrusel.js`: sintaxis correcta.
- Suite de regresión completa sin red (`SKIP_RED=1
  tests/correr_suite.sh -q`): **SUITE EN VERDE, 0 en rojo**.
- `tests/comprobar_idiomas.py`: sin errores (solo la lista habitual de
  textos iguales a revisar a mano).

## Pendiente de verificar en iPhone real (Albert)

Nada de esto se da por bueno hasta su veredicto:

1. La pestaña «Carrusel» se ve y entra sin romper la fila de pestañas.
2. Las tarjetas laterales se ven giradas en 3D y el vidrio se lee bien
   sobre el fondo (y el SOUNDDS gigante detrás no molesta).
3. Deslizar cambia de canción en el sentido esperado y tocar una
   lateral va a esa canción; tocar la central pausa/reanuda.
4. Al cambiar de canción (siguiente, fin de pista, lock screen), la
   tarjeta central sigue siendo la que suena.
5. Con la pantalla bloqueada / CarPlay, todo sigue como antes.
6. Rendimiento: entrar/salir de la pestaña no congela ni retrasa el
   sonido.

## Estado

Versión **5.0.11 en producción** (29/12/2026), verificada localmente
antes de subir. Pendiente el veredicto de Albert en su iPhone real.
