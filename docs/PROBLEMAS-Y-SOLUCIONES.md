# Problemas y soluciones — SoundDS

Cosas que nos han pasado de verdad, que están probadas en producción, y que
cualquiera que se encuentre lo mismo puede reutilizar. Nada de teoría: cada
una tiene el síntoma que vio el usuario, la causa real y el arreglo.

---

## 1 · El iPhone no suena la canción siguiente con la pantalla bloqueada

**Síntoma** — Pones una lista, bloqueas el móvil. La canción siguiente empieza,
pero no se oye nada hasta que desbloqueas.

**Causa** — Dos cosas a la vez:

- iOS le retira al navegador el permiso de reproducir cuando lleva un rato sin
  audio. El hueco entre canción y canción es justo ese momento.
- El evento `ended` no siempre llega con la pantalla bloqueada, así que la
  canción se quedaba parada o saltaba a destiempo.

**Arreglo** — Dos piezas:

1. **Una pista de silencio en bucle**, inaudible, que arranca solo cuando la
   persona pone música:

```js
const SILENCIO_WAV = '…';   // WAV de 1 s en base64 (ver generador más abajo)
window.silencioMantener = function () {
  if (window.__silencio) return;
  const a = new Audio();
  a.loop = true; a.preload = 'auto'; a.volume = 0.0001;
  a.src = 'data:audio/wav;base64,' + SILENCIO_WAV;
  a.id = 'silencio'; a.setAttribute('aria-hidden', 'true');
  document.body.appendChild(a);
  window.__silencio = a;
  try { if (navigator.audioSession) navigator.audioSession.type = 'playback'; } catch (e) {}
  const sonar = () => { try { const p = a.play(); if (p && p.catch) p.catch(() => {}); } catch (e) {} };
  sonar();
  ['pointerdown', 'keydown', 'visibilitychange'].forEach(ev =>
    document.addEventListener(ev, () => { if (a.paused) sonar(); }, true));
};
/* Se engancha al PRIMER play de verdad, no al abrir la app: así la app no se
   anuncia como «reproduciendo» sin que nadie haya puesto música. */
audio.addEventListener('play', function unaVez() {
  window.silencioMantener();
  audio.removeEventListener('play', unaVez);
});
```

2. **Saltar un poco antes del final**, con fundido (la idea es de Albert).
   Pulsar «siguiente» a mano SÍ funciona con la pantalla bloqueada; el problema
   es el hueco del final. Así que se hace solo:

```js
const queda = audio.duration - audio.currentTime;
if (queda <= 1.5 && queda > 0.2 && estado.repeticion !== 'una') {
  if (!_enFundido) { _enFundido = true; _volUsuario = audio.volume; }
  const vol = Math.max(0.25, (queda - 0.2) / 1.3) * _volUsuario;
  audio.volume = Math.min(audio.volume, vol);
  if (queda <= 0.35) { siguienteAutomatica(); return; }
}
```

**Generador del WAV de silencio** (Python, 8 kHz mono, 1 segundo):

```python
import base64, struct
sr = n = 8000
datos = bytes([128]) * n
cab  = b'RIFF' + struct.pack('<I', 36 + n) + b'WAVE'
cab += b'fmt ' + struct.pack('<IHHIIHH', 16, 1, 1, sr, sr, 1, 8)
cab += b'data' + struct.pack('<I', n) + datos
print(base64.b64encode(cab).decode())
```

---

## 2 · La cola de reproducción se pierde y suena cualquiera

**Síntoma** — Pones una lista de un artista; al acabar una canción suena otra
que no es de la lista (en nuestra caso, un «sped up» que estaba en la
biblioteca).

**Causa** — Había **tres rutas distintas** para empezar una lista y solo una
recordaba la cola. Las otras dos dejaban la cola a merced del siguiente
camino: una recomendación, un ajuste, o la biblioteca entera.

**Arreglo** — Recordar la lista **tal cual** al empezar, en *todas* las rutas,
y restaurarla si algo la sustituye por el camino:

```js
let colaOrigen = null;   // { nombre, canciones, indice }

// en CADA sitio que pone una cola de lista:
colaOrigen = { nombre: r.lista.nombre, canciones: canciones.slice(), indice: 0 };

// antes de saltar automáticamente:
if (colaOrigen && colaOrigen.canciones.length && estado.cola !== colaOrigen.canciones) {
  estado.cola = colaOrigen.canciones;
  if (estado.indice < 0 || estado.indice >= estado.cola.length) estado.indice = 0;
  aviso(t('listas.reproduciendoLista'));
}
```

Y **soltrar** el recuerdo cuando la persona va a la biblioteca a propósito, para
no molestarla:

```js
// en reproducir() (el camino de la biblioteca)
colaOrigen = null;
```

> **Lección**: si tu app tiene más de un sitio que arma la cola, cada uno tiene
> que dejar constancia. Revisad *todos* los `estado.cola = …`, no el primero.

---

## 3 · El vídeo grabado con MediaRecorder: la línea de tiempo corre y vuelve atrás

**Síntoma** — El vídeo se oye y se ve bien, pero la barra de tiempo avanza un
rato y retrocede; la duración que marca el reproductor no es la real.

**Causa** — Con `canvas.captureStream(25)` el navegador decide los tiempos, pero
si dibujas los fotogramas con `setTimeout` (no a 25 fps exactas), los tiempos se
acumulan mal y el MP4 se escribe con la duración mal calculada.

**Arreglo** — Capturar a ritmo manual: `captureStream(0)` y mandar cada fotograma
con su hora real.

```js
const stream = c.captureStream(0);              // 0 = sin tasa fija
const pista = stream.getVideoTracks()[0];
const pinta = (t) => { /* dibujar… */ pista.requestFrame(); };
// y medio segundo de margen antes de rec.stop(), para que el muxer cierre bien
```

---

## 4 · El teclado del iPhone tapa el final de la lista

**Síntoma** — Al buscar, las últimas filas se quedan debajo del teclado y hay
que deslizar para encontrarlas.

**Causa** — iOS encoge la ventana visible, pero `100dvh` no siempre acompaña.

**Arreglo** — Medir con `visualViewport` y hacer sitio mientras hay un campo
enfocado:

```js
const vv = window.visualViewport, app = document.querySelector('#app');
const altoPleno = vv.height;
const medir = () => {
  const enf = document.activeElement;
  const esCampo = enf && /^(INPUT|TEXTAREA)$/.test(enf.tagName);
  if (!esCampo) { app.style.paddingBottom = ''; return; }
  const teclado = altoPleno - vv.height;
  app.style.paddingBottom = (teclado > 80) ? Math.round(teclado + 20) + 'px' : '';
};
['resize', 'scroll'].forEach(e => vv.addEventListener(e, medir));
document.addEventListener('focusin', medir);
document.addEventListener('focusout', () => setTimeout(medir, 140));
```

---

## 5 · `window.algo` es el dibujo, no tu función

**Síntoma** — `TypeError: window.aviso is not a function … is an instance of
HTMLDivElement`.

**Causa** — Los elementos con `id` se convierten en propiedades de `window`.
Un `<div id="aviso">` pisa tu función `aviso()`.

**Arreglo** — Al cruzar módulos, **expón la función con otro nombre** y no
uses nunca `window.<id>`:

```js
// en el módulo grande:
window.avisoSoundDS = aviso;
// en el módulo pequeño:
if (typeof window.avisoSoundDS === 'function') window.avisoSoundDS(m);
```

---

## 6 · Un apóstrofo catalán deja la app entera sin cargar

**Síntoma** — La app se negaba a arrancar con `Unexpected identifier 'any'`.
`node --check` lo daba por bueno; el navegador no.

**Causa** — `'El teu artista de l'any'` — el apóstrofo dentro de comillas
simples rompe el string. En texto catalán pasa constantemente (`l'any`, `d'any`).

**Arreglo** — Dos costumbres:

- Las comillas dobles cuando el texto lleve apóstrofo, o escapado `\'`.
- **Mejor**: construir las entidades en tiempo de ejecución, para que ninguna
  herramienta que decodifique entidades deje el escapado sin efecto:

```js
const _AMP = String.fromCharCode(38);
function esc(s) {
  return String(s)
    .replace(new RegExp(_AMP, 'g'), _AMP + 'amp;')
    .replace(/</g, _AMP + 'lt;')
    .replace(/>/g, _AMP + 'gt;')
    .replace(/"/g, _AMP + 'quot;');
}
```

---

## 7 · La imagen compartida salía vacía

**Síntoma** — La tarjeta se veía bien en pantalla, pero al compartirla solo
salía la etiqueta; el contenido (una lista de 5) desaparecía.

**Causa** — La función que pintaba la imagen solo leía `<p>` y `<h1>`. Los
`<li>` de la lista no los sacaba nadie.

**Arreglo** — Extraer TODO lo que la tarjeta pueda llevar, no dos etiquetas:

```js
const items = (html.match(/<li>[\s\S]*?<\/li>/g) || []).map(l => { /* número, título, artista */ });
// … y dibujar cada fila con su número, su título y su artista
```

---

## 8 · El servicio de pruebas te hace probar código viejo

**Síntoma** — Cambias un fichero, recargas, y sigue fallando igual.

**Causa** — Dos: el **service worker** devuelve su copia en caché, y a veces
queda un **proceso de servidor viejo** con el puerto (servía ficheros antiguos
de memoria).

**Arreglo** — Limpieza antes de cada prueba:

```bash
pkill -f "servidor.py"            # mata TODOS los que se hayan quedado
lsof -nP -iTCP:8915 -sTCP:LISTEN  # comprueba que el puerto queda libre
```

Y en el navegador: desregistrar el service worker, vaciar `caches` y borrar
`sessionStorage`, antes de recargar.

---

## 9 · Se ven DOS portadas seguidas

**Síntoma** (Albert, 06/12/2026, con captura): «aparece lo nuevo y lo
antiguo». Debajo de la portada nueva seguían saliendo «Seguid escuchando»,
los carruseles, «Ver toda la biblioteca» y las secciones 1.x.

**Causa**: la portada nueva se *monta delante* de lo que ya había, pero nada
escondía lo de atrás. Peor: `pintarInicio1x()` se ejecuta en **cada** visita
a Inicio y vuelve a mostrar lo clásico, así que ocultarlo a mano no basta.

**Solución**: una clase en la vista (`v3-portada`) y las reglas en
`css/v3.css`:

```css
[data-vista="inicio"].v3-portada #inicio-1x > :not(#inicio-v3) { display: none !important; }
```

Como la clase la pone el JS al cargar el módulo, basta con **quitarla** para
volver a lo de antes: el diseño nuevo es reversible en una línea.

## 10 · Una línea que se coló dentro de un oyente

**Síntoma**: la portada nueva solo aparecía si antes ponías música; recargada
la página, Inicio salía **vacío** (lo clásico ocultado y lo nuevo sin pintar).

**Causa**: al insertar `inicioV3().catch(() => {});` al final de `app.js`,
el ancla elegida estaba **dentro** del cuerpo de
`audio.addEventListener('play', ...)`. El módulo se cargaba (por eso se veía
la clase), pero la función solo se llamaba al dispararse el evento `play`.

**Truco para no volver a caer**: si añades una llamada de arranque y luego
compruebas que «se ve pero solo a veces», busca el ancla:

```bash
grep -n -B3 -A3 "laLlamadaQueFalta" js/app.js
```

Si justo encima hay un `addEventListener`, estás dentro del oyente.

## 11 · `Cannot access 'T' before initialization`

**Síntoma**: el módulo nuevo se descarga con 200, pero **no se pinta nada**
y en la consola aparece ese error. La app entera «va lenta» o sale en blanco.

**Causa**: un `const` se usa **arriba** del fichero y se define **abajo**.
En los módulos ES eso no es «undefined», es un error de tiempo de
ejecución (TDZ) que mata el módulo entero, no solo esa línea.

**Solución**: definir el helper antes de usarlo, y mejor aún usarlo al
*pintar* y no al *cargar*:

```js
const T = (k, d) => ...;            // ← arriba
const secciones = () => [ T(...) ]; // ← se calcula al pintar, no al cargar
```

**Ojo con la caché**: si `node --check` pasa y el navegador insiste en el
mismo error, no estás leyendo el fichero nuevo. Las URLs llevan `?v=` con la
versión: sube `version.txt` (y reinicia el servidor local, que lee la versión
al arrancar) o usa otro puerto.

## 12 · La pantalla nueva se pintaba UNA sola vez

**Síntoma** (06/12/2026): los cuadrados de géneros de Buscar y las
Estadísticas salían vacíos o a cero. Recargando la página ya iban bien.

**Causa**: el módulo nuevo recordaba en qué idioma estaba pintado y, si
coincidía, no volvía a pintar. Pero también se llama **al arrancar** la app, y
al arrancar todavía **no hay sesión**: la API responde 401, no hay datos, y
como no se repintaba hasta cambiar de idioma, la pantalla se quedaba en cero
para toda la sesión.

**Solución**: el contenido de estas pantallas se refresca **cada vez que se
entra** (como hacía ya el inicio 1.x), no solo cuando cambia el idioma:

```js
export async function buscarV3() {   // sin «si ya está pintado, vuelve»
  const b = await (await fetch('/api/biblioteca')).json();
  buscarV3Pintar(b.canciones || []);
}
```

**Regla**: en una app donde las pantallas se pintan al entrar (no al cargar),
 cualquier caché de «ya lo pinté» envenena los datos. Los datos van por
dentro; lo único que se pinta una vez es el armazón (pestañas, botones).

## 13 · Medir ANTES de arreglar (los 5-6 segundos del «play»)

**Síntoma** (Albert, 06/12/2026): «al pulsar play tarda 5-6 segundos», y antes
era casi instantáneo.

**Cómo se midió** (sin tocar código, en el navegador de verdad):

```js
// al pulsar play
window.__t0 = performance.now();
// y cuando suena
performance.now() - window.__t0;
// y por recursos: quién se lleva el tiempo
performance.getEntriesByType('resource')
  .filter(e => e.name.includes('/api/'))
  .map(e => ({ url: e.name.slice(0, 60), ms: Math.round(e.responseEnd - e.startTime) }));
```

**Resultado**: `/api/resolver` = **12 s** (local; 5-6 s en producción). Todo lo
demás (el `<audio>`, la interfaz) eran milisegundos. No había nada que
«optimizar» en el cliente: el tiempo se iba en resolver la dirección del
audio, que caduca y hay que resolver cada vez.

**Solución**: memoria corta (10 min) en el servidor para la dirección resuelta,
con el reintento que ya existía como red de seguridad.

**Moraleja**: con dos líneas de `performance.getEntriesByType('resource')` se
sabe dónde está el tiempo. Si no, se «optimiza» lo que ya iba bien.

## 14 · `node --check` NO comprueba los módulos (y te lo tragas)

**Síntoma**: escribes un `<script type="module">` con un error de sintaxis
(una comilla sin cerrar, un texto partido en dos líneas dentro de un string),
ejecutas `node --check js/el-modulo.js` y te dice que **todo está bien**.
Luego el navegador no ejecuta el fichero y la pantalla sale en blanco.

**Causa**: cuando Node ve un `import`, decide que el fichero es un módulo y
`--check` **se sale con código 0 sin comprobarlo** (verificado con Node 24:
`node --check t4.js` → 0 con un SyntaxError dentro; el mismo fichero por la
entrada estándar → error).

**La comprobación que SÍ sirve**:

```bash
node --input-type=module --check < js/app.js
```

(Así es como lo hace ya `tests/test_arranque_js.py`, y por eso la suite
protegía el paquete aunque yo creyera que lo había comprobado a mano.)

**Moraleja**: para módulos ES, `--check` a secas es peor que no comprobar:
te da el visto bueno.

## 15 · Reiniciar el servidor NO actualiza yt-dlp (va vendido)

**Síntoma** (Albert, 06/12/2026): «pero no se supone que debería haberse
actualizado?». La alarma decía que había una versión más nueva, se reinició el
servidor y seguía apareciendo.

**Causa**: yt-dlp no se instala con pip: viaja **dentro del paquete**
(`motor/yt_dlp/`, 15 MB). El servidor arranca desde el paquete que se subió;
reiniciar solo vuelve a abrir el mismo. `motor/fuentes.py` lo busca **primero
en el paquete** (eso se arregló el 02/12/2026: antes mandaba el del sistema y
actualizar no cambiaba nada).

**Solución**: actualizar la copia vendida y **publicar una versión nueva**:

```bash
# 1) bajar la versión publicada (PyPI) y descomprimirla encima
curl -sL -o /tmp/yt.whl "$(curl -s https://pypi.org/pypi/yt-dlp/json | \
  python3 -c "import sys,json;print([u['url'] for u in json.load(sys.stdin)['urls'] if u['filename'].endswith('.whl')][0])")"
cd /tmp && rm -rf ytx && mkdir ytx && cd ytx && unzip -q ../yt.whl
rsync -a --delete yt_dlp/ /ruta/a/soundds/motor/yt_dlp/
rm -rf /ruta/a/soundds/motor/yt_dlp/__pycache__
```

**Y OJO con el arreglo local**: nuestro yt-dlp lleva quitado el extractor
*Shahid* porque su fichero trae incrustada una **clave de API de un tercero**
(se quitó el 30/11/2026). Cada vez que se actualice hay que repetirlo:

1. borrar `motor/yt_dlp/extractor/shahid.py`
2. quitar las clases `ShahidBaseIE/ShahidIE/ShahidShowIE` de
   `motor/yt_dlp/extractor/lazy_extractors.py`
3. quitar el `from .shahid import (...)` de
   `motor/yt_dlp/extractor/_extractors.py`
4. comprobar: `grep -rn Shahid motor/yt_dlp/ --include=*.py` tiene que dar **0**

Y verificar que sigue resolviendo antes de desplegar:

```bash
python3 -c "import sys;sys.path.insert(0,'.');from motor import fuentes;\
print(fuentes.resolver({'fuente':'youtube','id_externo':'y4zdDXPYo0I','titulo':'x'})['ok'])"
```

## 16 · El perfil musical fallaba SIEMPRE (y por eso nada se recomendaba)

**Síntoma** (Albert, 08/12/2026): «Sorpréndeme» decía «no encuentro nada
nuevo que encaje» incluso teniendo años de escucha.

**Causa**: en `motor/recomendador.py`, `PerfilMusical.calcular()` montaba el
diccionario de canciones con una columna que **no existe**:

```python
canciones = {r["cancion_id"]: r for r in self.db(
    "SELECT id, genero, artista, album, anio FROM canciones", ())}
```

El `SELECT` devuelve `id`, no `cancion_id` → `KeyError` en **cada** llamada.
La ruta capturaba la excepción y devolvía `ok: false`, y el cliente enseñaba
el mensaje de «no hay nada». Un fallo que llevaba años ahí sin ruido.

**Solución**: `r["id"]`. Y un test que monta una BD de menta con eventos y
comprueba que el perfil sale con datos (`tests/test_recomendador_porque.py`).

---

## 17 · «Es de {artista}, que escuchas» — el hueco sin rellenar

**Síntoma** (Albert, 08/12/2026): la razón de la canción salía con el
marcador puesto en vez del nombre.

**Causa**: `t(clave, porDefecto)` interpretaba el segundo parámetro como
**texto por defecto**, no como parámetros. Todo el código que llamaba
`t('impLista.resNoEncontradasTitulo', { n: no.length })` llevaba años
devolviendo el objeto tal cual.

**Solución**: si el segundo parámetro es un **objeto**, se rellenan los
`{huecos}`:

```js
export function t(clave, porDefecto) {
  let d = TEXTOS[actual] && TEXTOS[actual][clave];
  if (d === undefined) d = TEXTOS.es && TEXTOS.es[clave];
  if (d === undefined) d = porDefecto;
  if (d === undefined || d === null) return clave;
  if (typeof d === "string" && porDefecto && typeof porDefecto === "object") {
    for (const k of Object.keys(porDefecto)) {
      d = d.split("{" + k + "}").join(String(porDefecto[k]));
    }
  }
  return d;
}
```

Retrocompatible: si el segundo parámetro es una cadena, sigue siendo el texto
por defecto de siempre. `tests/test_i18n_modulo.js` lo comprueba.

---

## 18 · Un botón nuevo que «no hace nada»

**Síntoma** (Albert, 08/12/2026): «no hace nada el sorprèn-me». El panel no
se abría y **no salía ningún error** en consola.

**Causa**: la hoja del «+» asignaba a todas sus filas el mismo manejador:

```js
document.querySelectorAll('.mas-fila').forEach(b => {
  b.onclick = () => irA(b.dataset.ir);      // ← pisa el manejador propio
});
```

El manejador de «Sorpréndeme» se asignaba **antes**, así que el genérico lo
pisaba y el botón navegaba a ninguna parte.

**Solución**: excluirlo por id en el bucle genérico:

```js
if (b.id === 'mas-sorprendeme') return;
```

**Regla**: si una fila no navega a una vista, no puede vivir en una lista cuyo
manejador es «navegar a `data-ir`».

---

## 19 · La app se queda EN BLANCO al mover un botón de sitio

**Síntoma**: tras quitar una fila del HTML, la app no cargaba: pantalla en
blanco, ni un error visible a simple vista.

**Causa**: seguía en el JS `$('mas-sorprendeme').onclick = …` con el elemento
ya borrado → `TypeError` al evaluar el módulo → **todo** `app.js` debajo de
esa línea no se ejecutaba.

**Solución**:

```js
const el = $('mi-boton');
if (el) el.onclick = …;
```

**Y un aviso del test**: `test_no_falta_ningun_elemento_que_el_js_pida` busca
`$('algo')` en todo `js/app.js`, **incluidos los comentarios**. Escribir
`$('mas-sorprendeme')` dentro de un comentario explicativo pone la suite en
rojo. Describe el elemento con palabras, no con código.

---

## 20 · Con la versión despareja, la app se queda MUERTA en el login

**Síntoma** (08/12/2026, desplegando 2.2.0): la sesión era válida
(`/api/estado` decía `conectado: true`) pero la app seguía en la pantalla de
acceso con `#app` oculto. No había forma de entrar.

**Causa**: `comprobarSesion()` comparaba `VERSION_APP` (la versión con la que
se sirvió `app.js`) con la del servidor. Al no cuadrar, recargaba la página
**dos veces** y al final hacía `return`: no entraba nunca. Pasó porque el
proceso del servidor seguía siendo el viejo (no se había reiniciado el
contenedor) y servía `app.js` con la versión anterior.

**Solución**: después de las dos recargas, **entrar igualmente** y avisar 9
segundos con `comun.versionDispar`. Una versión despareja no debe dejar a
nadie fuera de su música.

**Y la lección de despliegue**: subir el paquete **no** cambia la versión que
sirve el proceso en marcha. Hay que reiniciar el contenedor.

---

## 21 · El texto largo se SALE de la caja (la columna `1fr`)

**Síntoma** (Albert, 08/12/2026): «cuando es algo con texto largo, se
desborda fuera de la caja».

**Causa**: en CSS Grid, `1fr` es `minmax(auto, 1fr)`: el ancho **mínimo** de la
columna es el del contenido. Una palabra larguísima (un nombre de artista sin
espacios) ensancha la columna por encima del contenedor y el texto se sale.
Medido: columna de 429 px dentro de una caja de 324 px.

**Solución**: `minmax(0, 1fr)` en todas las columnas que llevan texto, y
`overflow-wrap: anywhere` en los títulos. Sitios corregidos: `.v3-cancion`
(v3.css), `.rejilla` (soundds.css), `.exp-fila` (escritorio.css) y
`.exp-tarjeta` (experience.css).

---

## 22 · En el móvil, canciones dentro de una rejilla de 2 columnas

**Síntoma** (Albert, 08/12/2026): «todo pequeño, cortado y comprimido» en
«Géneros para explorar» (Novedades). Los títulos salían en cuatro letras:
«The ...», «DAN...», «Jor...».

**Causa**: cada género lleva **dentro** su lista de canciones, pero vivía
metida en `.rejilla`, que es `repeat(2, minmax(0, 1fr))`. En un iPhone cada
género se quedaba con 171 px: la foto de 48 px se comía el sitio y el título y
el artista se recortaban.

**Solución**: clase propia, una columna mientras no haya sitio de sobra:

```css
.nov-generos-rejilla { display: grid; grid-template-columns: minmax(0, 1fr); }
@media (min-width: 700px) {
  .nov-generos-rejilla { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
/* y los títulos a dos líneas antes de cortarse */
.nov-generos-rejilla .fila-tit {
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;
  white-space: normal; overflow: hidden; overflow-wrap: anywhere;
}
```

**Regla**: una lista de cosas con foto y texto **nunca** va dentro de una
rejilla de dos columnas.

---

## 23 · Tres textos distintos compartían una clave de traducción

**Síntoma**: al cambiar de idioma, tres textos distintos de la misma pantalla
se convertían en el mismo.

**Causa**: `ayuda.novedades` se usaba para el subtítulo de la vista
«Novedades», para el aviso del panel de administración y para una tarjeta
nueva. Una clave = un texto.

**Solución**: clave propia para cada uno (`exp.novedades`), y el test
`tests/test_idiomas.py` compara que las dos lenguas tengan las mismas claves.

---

## 24 · `afinidad_decada` no existía en ningún sitio

**Síntoma**: la razón «porque te va la música de los 90» nunca salía.

**Causa**: `porque()` leía `perfil.get("afinidad_decada")` (en singular) pero
el perfil guardaba `afinidades_decada` (en plural)… y además **no la calculaba
nunca**: no había contador por década.

**Solución**: contador real a partir del año de la canción
(`_decada_de(anio)`), afinidad normalizada como las demás, columna aditiva en
`musica_perfil` (`ALTER TABLE … ADD COLUMN`, que falla sin más si ya está) y
lectura con el nombre correcto.

**Regla**: si una función lee una clave del perfil, comprueba que otra la
escribe. Un `get()` con valor por defecto esconde este fallo para siempre.

---

## 25 · Las radios: el directorio va a ratos y la radio se quedaba vacía

**Síntoma** (08/12/2026): la pantalla de Radios salía vacía un minuto y con
200 emisoras al siguiente, sin haber cambiado nada.

**Causa**: Radio Browser (el directorio comunitario) reparte la carga entre
nodos y contesta **503 «no available server»** cuando le toca. Además, desde
la red de casa **solo resuelven `de1` y `de2`** por DNS: `nl1`, `fr1`, `at1`…
dan «nodename nor servname provided», así que los nodos de respaldo no servían
de nada allí.

**Solución**: tres capas.

1. **Reintentar el mismo nodo** en 503 y 429 (son «vuelve en un rato», no «no
   existe»), antes de pasar al siguiente.
2. **Copia de la última lista buena en disco**: `datos/radios-cache.json`,
   **un solo fichero que se sustituye** (nunca se acumulan copias) y pesa
   ~75 KB con 200 emisoras. Si el directorio no contesta, se usa la copia; si
   tiene más de 7 días, se descarta.
3. **Caché en memoria** de 10 minutos para no martillear el directorio cada
   vez que se entra en la pantalla.

Comprobado: con todos los nodos caídos, la radio sigue dando las 200 emisoras.

---

## 26 · La radio del proxy daba 502 en una emisora que SÍ responde

**Síntoma**: una emisora sonaba al pedirla a mano y luego daba 502 al
reproducirla.

**Causa**: el paso de audio mandaba la cabecera `Icy-MetaData: 1` — algo que
**todavía no se usa** (los metadatos en vivo son una fase posterior). Algunos
servidores Shoutcast se mosquean si se les pide algo que el cliente no va a
leer.

**Solución**: fuera la cabecera. Se pondrá cuando se lean los metadatos de
verdad (fase 4 de `docs/RADIO-INVESTIGACION.md`).

**Y la parte honrada**: si una emisora está caída de verdad (pasó con
esRadio), la app lo dice («esta emisora no ha respondido, prueba con otra») y
no se queda en silencio.

---

## 27 · Cadena 100 se colaba en «Generalistas» (y CatMúsica en «De comunidad»)

**Síntoma**: al estrenar las radios, «Cadena 100» salía entre las
generalistas y «CatMúsica» entre las de comunidad.

**Causa**: el agrupamiento miraba el **nombre** antes que las etiquetas.
«Cadena 100» se llama Cadena (parece generalista) pero es música; «CatMúsica»
lleva Catalunya en el nombre pero es música clásica.

**Solución**: **las etiquetas mandan sobre el nombre**. El nombre solo decide
en las generalistas y las de comunidad, que las etiquetas no distinguen bien.
Y «ràdio»/«radio» a solas **nunca** va en la lista de comunidades: se lleva
por delante a «Radio Nacional», «esRadio» y a media guía de generalistas.

Cinco pruebas en rojo de golpe lo delataron (`tests/test_radio_browser.py`,
clase `PruebasVolcadoReal`, con un volcado real del directororio).

---

## 28 · Al reiniciar, la radio se quedaba sin emisoras

**Síntoma** (Albert, 09/12/2026): recién reiniciado el contenedor, la pantalla
de Radios decía «No s'ha pogut connectar amb el servidor» y no había ninguna
emisora.

**Causa**: dos fallos encadenados.

1. La copia de emergencia de la lista vivía en `datos/radios-cache.json`, y
   **`datos/` está en `.gitignore`**: no viaja en el paquete. Un contenedor
   recién arrancado no tenía nada guardado.
2. Y encima el servidor se pasaba **hasta un minuto** intentando hablar con el
   directorio (5 nodos × 12 s de espera × reintentos) antes de responder. La
   petición se colgaba y el cliente la daba por perdida.

**Solución**:

- **La lista se pide en segundo plano**, en un hilo aparte
  (`_arrancar_refresco`). `/api/radios/emisoras` **nunca** espera a la red:
  devuelve lo que tenga y se actualiza sola cuando llega.
- Una **semilla** (`motor/semilla-radios.json`, ~70 KB) viaja en el paquete:
  un contenedor recién arrancado tiene las 200 emisoras desde el primer
  segundo.

**Regla**: ningún endpoint debe poder colgarse minuto y medio por una fuente
de fuera. Lo que dependa de la red se pide por detrás y se sirve lo que haya.

**Cómose comprueba**: con todos los nodos caídos y sin copia en disco, la
respuesta tarda 0,65 s y salen las 200 emisoras
(`tests/test_radio_browser.py`, clase `PruebasSinRed`).

---

## 29 · Un fichero NUEVO no se sube solo: la lista del paquete es fija

**Síntoma** (Albert, 09/12/2026): la pantalla de Radios decía «No s'ha pogut
connectar amb el servidor» recién desplegada la 2.2.2, pese a que el paquete se
había subido «correctamente» y verificado por SFTP.

**Causa**: el paquete **no se hace con «todo lo que hay»**: se hace con una
**lista de ficheros fija** (`lista-paquete.txt`). `motor/radio_browser.py`,
que era nuevo, no estaba en esa lista. El servidor hacía
`from motor.radio_browser import …`, no encontraba el módulo, la ruta
devolvía `ok: false` y la app enseña «no me he podido conectar».

**Solución**: añadir a la lista **cada fichero nuevo**:

```
motor/radio_browser.py
motor/semilla-radios.json
```

Y comprobarlo antes de subir, que es lo que vale:

```bash
tar -czf /tmp/p.tgz -T "$TMPDIR/opencode/lista-paquete.txt"
tar -tzf /tmp/p.tgz | grep -E "radio_browser|semilla"   # tiene que salir
```

**Regla**: cada vez que se añade un fichero nuevo al proyecto, se añade a la
lista del paquete **en el mismo cambio**. Si no, la app en producción se
queda sin esa pieza y el síntoma (un error de red que no es de red) no lleva
a ella.

---

## 30 · La radio sonaba pero la pantalla de bloqueo enseñaba la canción anterior

**Síntoma** (Albert, 09/12/2026): «se escucha pero no aparece en pantalla de
bloqueo». En CarPlay y en la pantalla de bloqueo se veía la última canción de
la biblioteca, con su carátula y su barra de progreso.

**Causa**: el reproductor de radio usa **su propio `<audio>`**, y lo que el
sistema enseña en la pantalla de bloqueo lo decide `navigator.mediaSession`,
que solo había montado el reproductor de la biblioteca.

**Solución**: la radio publica su propia sesión al darle a una emisora:

```js
navigator.mediaSession.metadata = new MediaMetadata({
  title: nombre, artist: t('rad.titulo'), album: etiquetas,
  artwork: logo ? [{src: logo, sizes: '512x512', type: 'image/png'}] : []
});
navigator.mediaSession.playbackState = 'playing';
```

Dos detalles que importan:

- **Sin duración**: es música en directo. Si se pusiera una, la barra del
  coche avanzaría hacia un final que no existe.
- **Al parar, se limpia** (`playbackState = 'none'` y `metadata = null`). Si
  no, se queda una sesión fantasma que es justo lo que liaba al sistema y
  abría otra app al tocar el reproductor (la incidencia del 29/11/2026).

---

## 31 · Un texto en catalán con la diéresis SUELTA («ambígu¨s»)

**Síntoma** (Albert, 09/12/2026): en la pantalla de completar metadatos se
leía «5 ambígu¨» y «sense coincidència» con letras pegadas.

**Causa**: en el fichero de traducciones había dos cadenas con el signo de
diéresis **suelto** (U+00A8) o en mayúscula (U+00DC) donde tenía que ir la
**Ü minúscula**:

```js
// MAL (lo que había)
'{a} ambígu¨s i {s} sense coincidència'
'{a} ambíguÜs'
// BIEN
'{a} ambígües i {s} sense coincidència'
```

**Solución**: corregir las dos cadenas y añadir una prueba
(`tests/test_radio_browser.py`, clase `PruebasSinTextoRoto`) que **no deja
pasar** un U+00A8 suelto ni el carácter de reemplazo en `js/i18n.js`, y que
comprueba que donde pone «ambígu» sigue «ambígües».

**Regla**: los caracteres compuestos se escriben compuestos (ü, é, ñ). Nunca
letra + signo suelto, que el navegador los coloca como puede y quedan
separados o desaparecen.

---

## 32 · Faltaban las emisoras de las comunidades (solo 23 de 570)

**Síntoma** (Albert, 09/12/2026): «falta Catalunya Ràdio y otras. Sí aparece
Catalunya Informació, pero no la general».

**Causa**: se pedían las **200 primeras emisoras por votos**, y las de las
comunidades tienen votos casi a cero: en toda España hay **570** emisoras
etiquetadas como locales y solo 12 caían dentro de las 200 primeras. Catalunya
Ràdio como tal no está en el directorio (sí «Catalunya Ràdio Exclusiu»,
CatRàdio, CatMúsica, RAC1, RAC105, iCat…), así que tampoco se veía.

**Solución**:

- Se piden **1.000** emisoras en vez de 200. El reparto pasa a 76 / 95 / 433 /
  66 / 330, y las comunidades suben de 23 a 95.
- Como mil tarjetas en un móvil es una pantalla que no acaba, se enseñan
  **40 por categoría** con un botón «Veure’n {n} més» que saca el resto.
- Más nombres de autonómicas en la lista de comunidades (CCMA, EITB, IB3,
  CRTVG, Canal Sur, RAB…).

**Regla**: no ordenes por popularidad una lista donde lo que buscas es
**variedad**. Si se ordena por votos, lo minoritario desaparece.

**Nota honesta**: Catalunya Ràdio (la cadena general) no está en Radio
Browser. No se inventa: la app enseña las que el directorio tiene.

---

## 33 · El visualizador se quedaba CONGELADO y no decía nada

**Síntoma** (09/12/2026): el dial de la radio se abría, la emisora sonaba, pero
las barras del sonido no se movían ni una sola vez. Sin error en consola.

**Causa**: el dibujo iba con `requestAnimationFrame`. **RAF deja de disparar
cuando la ventana no está a la vista** —el navegador detrás de otra ventana, o
la pantalla del móvil a punto de apagarse— y entonces el visualizador se queda
quieto para siempre. Es el peor de los fallos: no avisa.

**Solución**: un temporizador (`setInterval` a 50 ms = 20 por segundo), que
funcione siempre:

```js
radReloj = setInterval(radDialDibujar, 50);
```

**Regla**: si algo se tiene que mover en pantalla, que no dependa solo de RAF.
RAF es para el máximo de suavidad; un temporizador es para que funcione.

**Cómo se detectó**: midiendo los píxeles pintados en el `<canvas>` dos veces
separadas por 2 s. Si el número no cambia, está congelado:

```js
const d = ctx.getImageData(0, 0, lona.width, lona.height).data;
let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 10) n++;
```

(12.417 píxeles → 9.428: se mueve.)

---

## 34 · El logo que decía «null» y el navegador pidiendo una imagen fantasma

**Síntoma**: en la consola, peticiones a `/null` y a imágenes de emisoras que
daban 404 o 403, docenas cada vez que se entraba en Radios.

**Causa**: algunas emisoras del directorio traen en `favicon` el texto
**«null»** o **«none»** (no vacío: el texto). Al ponerse tal cual en el `src`,
el navegador lo interpreta como una ruta relativa y pide `/null`.

**Solución**: tratar el logo con una función que solo acepta una URL de verdad:

```python
def _logo(e):
    logo = (e.get("favicon") or "").strip()
    if logo.lower() in ("null", "none", "undefined", ""):
        return ""
    if not logo.lower().startswith(("http://", "https://")):
        return ""
    return logo
```

**Regla**: ningún campo que venga de un servicio de fuera se pone en un `src`
sin comprobar que es una URL. «null» como texto es más común de lo que parece.

---

## 35 · «Sorpréndeme con una radio» no hacía nada: la ruta en singular y en plural

**Síntoma** (09/12/2026): al darle al botón salía «ahora mismo no encuentro
ninguna emisora», pese a que el servidor tenía mil.

**Causa**: el servidor escuchaba en `/api/radio/sorpresa` y el cliente pedía
`/api/radios/sorpresa`. Una letra. Las demás rutas de radio iban en plural
(`/api/radios/emisoras`, `/api/radios/favoritas`) y estas dos se habían
colado en singular.

**Solución**: unificar. Todo lo de emisoras va en `/api/radios/…`; solo el
**audio** y el **«suena ahora»** van en `/api/radio/…`, porque son de una
emisora sola.

**Regla**: cuando se añade una familia de rutas, decides el prefijo UNA vez y
lo apuntas. Mirar una por una es exactamente cómo se cuela esta errata.

---

## 36 · No se parte el «StreamTitle» a ojo (o se inventa un artista)

**Síntoma**: la primera versión partía el texto de la emisora por el « - » y
se enseñaba «Artista: La Mejor Variedad Musical».

**Causa**: la mayoría de emisoras ponen su **cuña** en el StreamTitle («La
Mejor Variedad Musical - CADENA 100»), no la canción. Partir eso da un artista
que no existe.

**Solución**: no se parte. Se enseña el texto **tal cual lo dice la emisora**, y
el artista y el título de verdad los pone el **catálogo** (Deezer), que es de
fiar. Si el catálogo no conoce la canción, no hay artista inventado: se ve el
logo de la emisora.

**Regla**: los datos de un servicio de fuera se enseñan como datos, no se
moldean a lo que «parece» que son.

---

## 37 · «Can't find variable: radAhoraParar» (funciones dentro de otra función)

**Síntoma** (Albert, 09/12/2026): al tocar una emisora saltaba el aviso rojo
«⚠ SoundDS no va bé (1): "ReferenceError: Can't find variable: radAhoraParar"
en app.js:1851 (toca per tançar)». La emisora SONABA, pero la carátula de «lo
que suena ahora» no salía.

**Causa**: al añadir las funciones de «lo que suena ahora», se colaron
**dentro de `radEscuchar`** en vez de a nivel de módulo. Una `function`
declarada dentro de otra función es de esa función: `radCerrarAudio`, que está
fuera, no la veía.

**Solución**: sacarlas fuera. Y de paso se comprobó que el cierre de
`radEscuchar` estaba donde toca.

**Cómo se ve la próxima vez**: `node --check` NO detecta esto (el fichero es
válido: las funciones existen, solo que en otro sitio). El síntoma es el aviso
rojo de la app con un `ReferenceError` y un número de línea.

**Regla**: cuando se añaden funciones junto a código existente, se comprueba
**la columna**: si las demás funciones del fichero están en la columna 0 y las
nuevas tienen dos espacios, se han colado dentro de algo.

---

## 38 · La pantalla de bloqueo enseñaba el icono de la app, no la carátula

**Síntoma** (Albert, 09/12/2026): «no se ve la carátula en bloqueo de
pantalla». En el coche y en la pantalla de bloqueo salía el cuadrado con las
barras de colorines de SoundDS.

**Causa**: `navigator.mediaSession.metadata` se montaba con
`artwork: logo ? [{src: logo…}] : []`, pero la función se llamaba con **dos
argumentos** (`radPublicarSesion(nombre, etq)`): el tercero, el logo, llegaba
`undefined`. Sin artwork, iOS pone el icono de la app.

**Solución**: pasar el logo, y de paso **cambiar la sesión del sistema cuando
llega la canción**: la portada del disco es más interesante que el logo de la
emisora. Comprobado: bloqueado, sale «Not Giving Up On Us · Martin Garrix» con
su carátula.

**Regla**: si una función acepta un parámetro opcional, prueba la llamada con
él puesto. Un parámetro que nadie pasa es un parámetro que no existe.

---

## 39 · Emisoras que fallaban pudiendo sonar directas

**Síntoma** (Albert, 09/12/2026): «mira los errores». Emisoras que daban
«esta emisora no ha respondido» pese a estar vivas.

**Causa**: **todo** el audio pasaba por nuestro servidor, incluso el de las
emisoras que emiten en `https` y podrían oírse directas. Cuando nuestro paso
fallaba (la emisora rechaza la petición, se acaba el tiempo…), la emisora se
quedaba muda aunque el móvil podría haber ido a por ella.

**Solución**: las que van en `https` —**753 de 1.000**— se oyen **directas**.
Las 247 que van sin candado siguen pasando por el servidor (el navegador no las
dejaría sonar en una web segura), con cuatro intentos en vez de tres.

**Regla**: un paso intermedio solo para lo que lo necesita de verdad. Si no,
convierte un fallo tuyo en un fallo del usuario.

---

## 40 · La radio se paraba al cabo de un rato y no volvía

**Síntoma** (Albert, 09/12/2026): «cuando lleva un rato se para. Al cabo de
bastante, pero se para».

**Causa**: una emisora en directo no tiene «fin». Si la conexión se cae —el
servidor de la emisora cierra, el móvil cambia de red, el sistema se queda sin
memoria—, el `<audio>` se queda mudo **sin lanzar ningún evento que se note**, y
nadie lo vuelve a poner en marcha.

**Solución**: tres piezas.

1. **Al error, se reconecta**: 1 segundo de espera y se pide la misma emisora.
2. **Un vigilante**: aunque no haya error, una emisora puede quedarse colgada
   (suena, pero el tiempo no avanza). Si en 40 s no ha avanzado, reconecta.
3. **Honestidad**: si a la tercera no hay manera, se dice y se para. No se
   queda en silencio.

**Los tres fallos que salieron probándolo** (y por eso se prueba):

| Fallo | Qué pasaba |
|---|---|
| Escuchaba `stalled` y `abort` | Esos dos saltan cuando **cambiamos la fuente nosotros**, o sea al reconectar: bucle que acaba dando la emisora por perdida |
| Sin candado de tiempo | Dos errores seguidos en 5 s son el **mismo** corte protestando: se contaban como dos cortes |
| El vigilante mezclaba tiempos | Comparaba `currentTime` (segundos de audio) con `Date.now()` (milisegundos de 1970): habría reconectado a lo tonto |

**Cómo se comprobó**: con un gancho de depuración que deja ver el elemento de
audio (`window.radElemento()`), se lanzó un `error` a mano y se miró si el
sonido seguía avanzando: pasó de 2 s a 7 s.

**Regla**: todo lo que sea «en directo» necesita reconexión. Y si se escuchan
eventos de error, comprueba cuáles saltan **tú** al arreglarlo: si no, te
concomes tu propio remedio.

---

## 41 · «no such table: usuarios» (las cuentas NO están en la BD)

**Síntoma** (09/12/2026): la pantalla de la radio de la casa daba 502 y no
enseñaba nada.

**Causa**: para poner el nombre de quien había echado la canción, busqué en una
tabla `usuarios` que **no existe**: las cuentas de SoundDS viven en un **fichero
JSON** (`usuarios()`), no en la base de datos.

**Solución**: leer de `usuarios().get("usuarios", [])` y emparejar por `id`.

**Regla**: en este proyecto, los usuarios están en JSON y la música en SQLite.
Antes de escribir un `SELECT` de cuentas, comprueba dónde vive ese dato: si no
hay tabla, no hay `SELECT`.

---

## 42 · Al insertar código, el ancla quedaba DUPLICADA y el fichero se rompía

**Síntoma** (09/12/2026, dos veces): `node --check` fallaba con
`Unexpected end of input` o `Identifier already declared`, y el fichero entero
quedaba inservible.

**Causa**: al insertar un bloque antes de una línea concreta, el script hacía
`t.replace(ancla, bloque + ancla)`… pero la línea del `assert` o el corte
previo ya habían dejado el ancla partida, y el resultado era
`const _bsTarjeta = $('x');const _bsTarjeta = $('x');` en la misma línea. Con
`node --check` el síntoma es confuso: parece un problema de llaves lejano.

**Solución**: arreglar la línea partida (quedó
`X();X();` → `X();`) y verificarlo al momento.

**Cómo se ve la próxima vez**: si `node --check` dice «Unexpected end of input»
o «already declared» justo después de insertar código nuevo, mira **la línea del
ancla**: casi siempre está duplicada. Y con `wc -l` comparado con la copia de
seguridad sabes si el fichero se ha cortado.

**Regla**: después de cada inserción automática, comprobar SIEMPRE
`node --input-type=module --check` y `wc -l`. Si algo cuadra mal, arreglarlo
antes de seguir escribiendo encima.

---

## 43 · La banda sonora de un año traía canciones de OTRO año

**Síntoma** (Albert, 09/12/2026): poniendo 1967 salían artistas españoles
actuales y cosas «que no tenían nada que ver con el año; no habían ni nacido
los artistas».

**Causa**: se buscaba «artista + año» en YouTube. YouTube no filtra por fecha:
devuelve recopilatorios, conciertos benéficos y vídeos que mencionan el año en
el título. La canción podía ser de 1998 y salir igual.

**Solución**: MusicBrainz **sí** deja filtrar por fecha
(`artist:"X" AND date:[1967-01-01 TO 1967-12-31]`), así que primero se piden
las canciones de TUS artistas publicadas EN ESE AÑO, y se resuelven a la
versión entera por el camino de siempre. Si con eso no hay bastante, se busca
el año en todas las fuentes de Buscar y se **descartan** los recopilatorios
(documentales, «Las 40 mejores…», «mix», vídeos de más de 7 minutos o de menos
de 75 segundos). Si no hay nada de ese año, se dice: «no encuentro canciones
del 1967».

**Cómo se ve la próxima vez**: si una función promete un año, una fecha o un
periodo, la fuente TIENE que poder filtrar por fecha. Si no puede, mejor no
prometerlo.

## 44 · «no such column: creada» (las columnas se inventan de memoria)

**Síntoma** (09/12/2026): una ruta nueva contestaba
`{"ok": false, "error": "no such column: creada"}`.

**Causa**: escribí la consulta de `listas` con `WHERE creada>=?` de memoria.
En esta base de datos esa columna se llama **`cuando`**. Lo peor no es el
error: es que el error solo salía con DATOS (con la tabla vacía, la consulta
pasa).

**Solución**: `PRAGMA table_info(...)` antes de escribir cualquier SQL nuevo, y
probar la ruta con datos de verdad.

**Regla**: ninguna columna se escribe de memoria. Se mira. Siempre.

## 45 · Una ruta se comió el `return` de la de arriba

**Síntoma** (09/12/2026): `tests/test_rutas_return.py` se puso en rojo:
«/api/musica/resumen-mensual → self._json(…)» (sigue ejecutando tras
responder).

**Causa**: al insertar una ruta nueva entre dos `except`, el `return` de la
ruta anterior se quedó FUERA del sitio: la respuesta se mandaba y el código
seguía corriendo hasta la siguiente ruta.

**Solución**: devolver el `return` a su ruta. La prueba ya existía y la pilló
al momento: **no hay que escribir pruebas nuevas para esto si ya están**.

**Lección**: cuando se inserta una rutadelimited entre otras dos, comprobar
que la de arriba sigue teniendo su `return` al final. `py_compile` NO pilla
esto: compila igual.

## 46 · Un mensaje en catalán salía en castellano («sin cartel» de idioma)

**Síntoma** (09/12/2026, dos veces): en la pantalla de Radios, «De
comunidades» en vez de «De comunitats»; y el botón de la banda sonora decía
«Preparar», que no se entiende.

**Causa 1**: el nombre de la categoría se traducía solo a medias: el servidor
manda la clave y el cliente la traduce con `t('rad.cat.' + clave)`, pero había
sitios que se comían la traducción y sacaban el nombre del servidor.

**Causa 2**: «Preparar» era una palabra mía, no la de Albert. Puso
**Buscar / Cercar**.

**Solución**: traducir SIEMPRE con la clave (`t('rad.cat.' + c.clave,
c.nombre)`) y usar las palabras de la casa: **Buscar**, no «Preparar».

**Regla**: si una palabra la he inventado yo, es sospechosa. Mejor la palabra
que todo el mundo usa.

## 47 · Etiquetas de artista: la emisora de época no es de nadie

**Síntoma** (09/12/2026): buscando emisoras de Nirvana salían «DrGnu -
Metallica» y «DrGnu - Gothic», que no tienen nada que ver con Nirvana.

**Causa**: el directorio permite buscar por etiqueta, pero las emisoras de
época (la familia DrGnu y parecidas) llevan **decenas** de etiquetas con cada
artista que suena alguna vez. La etiqueta «nirvana» estaba, pero la emisora no
es de Nirvana.

**Solución**: el artista tiene que aparecer como **palabra entera** (no como
trozo de otra: «zzzz» no encaja con «Fyrozzzz»), y si viene de las etiquetas,
la emisora debe tener **pocas** (seis o menos). Una emisora de un artista de
verdad tiene dos o tres.

**Regla**: cuando se busca por etiquetas, mirar siempre cuántas etiquetas
tiene el resultado: las que tienen muchas son comodines, no señas.

---

## 48 · Una prueba falsa dejó la lista de emisoras en disco y otra se puso roja

**Síntoma** (09/12/2026, de madrugada): `test_sin_red_y_sin_memoria_sale_la_semilla`
se puso en rojo («1 not greater than 50») **sin haber tocado esa prueba**.

**Causa**: una prueba nueva simulaba el directorio con una lista de dos
emisoras y, al ejercicio, el motor guardó esa lista en
`datos/radios-cache.json`. La prueba de la semilla fue después, encontró esa
caché en disco (válida, reciente) y la usó en vez de la semilla: dos emisoras
en lugar de las ciento y pico del paquete.

**Solución**: las pruebas que simulan el directorio **no escriben ni leen la
caché de disco** (`_guardar_cache_en` y `_leer_cache_en` se anulan en el
`setUp`), y limpian la memoria en el `tearDown`.

**Regla para el futuro**: una prueba que falsee una fuente de datos tiene que
falsear también **dónde se guarda**. Si no, deja basura que otra prueba se
cree. Y si una prueba se pone roja sin que hayas tocado nada, mira si la que
corre justo antes ha escrito en disco.

---

## 49 · MusicBrainz empieza a devolver 503 si le hablas de seguido

**Síntoma** (09/12/2026, de madrugada): la banda sonora de un año y el salto
de década devolvían «no encuentro nada», y un rato después, **sin tocar
nada**, volvían a funcionar.

**Causa**: MusicBrainz es gratis pero tiene límite de **una petición por
segundo**, y al probar una función cinco veces seguidas desde el mismo Mac la
IP se quedaba fuera un rato. El código se lo traga (`except: return []`), así
que el síntoma es «no hay canciones», que parece un fallo de la app y no es.

**Solución**: la separación entre consultas es de **1,1 s** (antes 0,8 s, que
ya daba 503). Y quien pruebe a mano, que espere un par de minutos entre
prueba y prueba: si no, verá fallos que no existen.

**Regla**: cuando una función que usa MusicBrainz devuelva vacío, comprueba
primero si es el límite: espera dos minutos y vuelve a probar. Y en las
pruebas automáticas, MusicBrainz va **simulado**: nadie depende de que un
servicio ajeno esté de buenas.

---

## Cómo seguir aportando

Cada arreglo de estos se anota aquí **con el síntoma que vio el usuario**, no
con la teoría. Es lo que sirve cuando otra persona busca a las 2 de la mañana
por qué su app no suena con el móvil bloqueado.
## 50 · En local no reproduce y el tema dice «undefined» (11/12/2026, 00:14)

**Síntomas (Chrome de Albert, 127.0.0.1:8905):** el reproductor no suena nada;
al tocar un tema sale el aviso «Ves el tema undefined»; la vista Biblioteca
queda vacía («Encara no hi ha res a mostrar») aunque la API devuelve canciones.

**Qué está diagnosticado:**
- BD local tenía 262 canciones fantasma de pruebas («Tema 0»…, sin audio ni
  fuente). Limpiadas con copia previa en /tmp/soundds-antes-limpiar.db. Quedan 6.
- «Tema undefined»: el aviso de temas leía `.nombre` de TEMAS, que ya no lo
  lleva (los nombres van por i18n). ARREGLADO en js/app.js (usa temaNombre(clave)).
- El servidor local sirve TODO correcto (verificado por HTTP: app.js 2.2.27 con
  los cambios, resolvedor ok, proxy de audio con rangos ok, audio audible).
- Versión subida a 2.2.27 y SW a r12, con los 8 ficheros nuevos (cielo,
  color-portada, buscar-v3, temas.css…) añadidos al esqueleto de sw.js.

**Lo que queda por encontrar (PENDIENTE, mañana):**
En un Chrome headless con sesión válida: /api/estado responde conectado:true,
el módulo app.js corre (window.pintarBiblioteca expuesta, tema camaleón puesto,
idioma ca, saludo v3 pintado con datos) PERO entrar() muere a mitad: perfil-nombre
queda «—» y pintarTodo() no pinta biblioteca. El error queda TRAGADO por el
try/catch de comprobarSesion() (solo avisa si navigator.onLine === false).
Pasos siguientes: instrumentar dentro de entrar() (o quitar el catch silencioso
de comprobarSesion para que el error sea visible), y mirar proEstado()/casaEstado()/
comprobarNovedades()/experienceEstado() que corren entre línea 298 y 346.
El error se manifiesta igual en el Chrome de Albert («no reproduce nada»).

**Nota:** producción (soundds.duckdns.org) sigue en 2.2.24 y SIN tocar. El
commit de 2.2.27 sigue pendiente (temas + chips + letra-no-es + camaleón).

**CAUSA RAÍZ ENCONTRADA Y ARREGLADA (11/12/2026, 00:35):**
`temaAlEntrar()` llamaba a `nieveArrancar()`, función que DEJÓ DE EXISTIR cuando
js/nieve.js se sustituyó por js/cielo.js (2.2.23). Al entrar, entrar() moría
justo ahí (línea 307): el tema ya estaba puesto, el idioma también, pero
pintarTodo() no llegaba a correr — biblioteca vacía, reproductor mudo. Y el
try/catch de comprobarSesion() se tragaba el error en silencio.

Dos arreglos:
1. `temaAlEntrar()` ahora llama a `cieloArrancar()` (la función que existe).
2. `comprobarSesion()` ya NO traga el fallo de `entrar()`: lo enseña con aviso
   y console.error, para que un fallo así nunca vuelva a quedar invisible.

**Verificado en Chrome headless con sesión real:** perfil «albert», v2.2.27,
biblioteca pintada (6 canciones), Coldplay (YouTube, resolvedor de casa)
SONANDO a los 24 s, Tema 1 (local) SONANDO al instante. El fallo afectaba a
la sesión con tema guardado ≠ noche (entrar() moría siempre); por eso en
producción (tema noche) nadie lo veía.

## 51 · «nombre is not defined» rompía el Inicio 1.x a medias (11/12/2026)

**Síntoma:** al entrar con tema distinto de Noche, en la pantalla salía el aviso
rojo «SoundDS no va bé 1): "nombre is not defined" (toca per tancar)». La app
funcionaba a medias.

**Causa:** `pintarInicio1x()` usaba `nombre` en dos secciones
(`{nombre}` en «Hecho para ti» y «Más como…») sin haberlo declarado: la función
nunca definía esa variable. Con el tema por omisión (Noche) no se llegaba a ese
punto de la función porque la primera versión del Inicio 1.x salía antes; con
los temas que pasan por el camino largo sí.

**Cómo se encontró:** capturando `Runtime.exceptionThrown` con el depurador de
Chrome ANTES de navegar (la página borra el error al recargar). La pila llevaba
directamente a `pintarInicio1x (app.js:15126)`.

**Arreglo:** `const nombre = usuario.nombre || usuario.usuario || ''` al entrar
en la función.

## 52 · La app entraba a medias y no sonaba nada (11/12/2026)

**Síntoma:** «no reproduce nada», Biblioteca vacía, aviso «tema undefined».

**Causa raíz:** `temaAlEntrar()` llamaba a `nieveArrancar()`, función que dejó
de existir cuando `js/nieve.js` se sustituyó por `js/cielo.js` (2.2.23). Al
entrar, `entrar()` moría en esa línea: tema e idioma ya estaban puestos, pero
`pintarTodo()` no llegaba a correr. El `try/catch` de `comprobarSesion()` se
tragaba el error en silencio (solo avisaba si `navigator.onLine === false`).

**Arreglo doble:** (1) `temaAlEntrar()` llama a `cieloArrancar()`;
(2) `comprobarSesion()` ya no traga el fallo de `entrar()`: lo enseña con aviso
y `console.error`.

## 53 · El Camaleón no se teñía con las portadas de internet (11/12/2026)

**Síntoma:** con una canción de YouTube sonando, el tema Camaleón se quedaba
con el color anterior (gris por omisión).

**Causa:** `color-portada.js` cargaba la portada directamente; las imágenes de
otro origen (ytimg, Deezer…) no se pueden leer en un `<canvas>` (el navegador
las marca «contaminadas») y `getImageData()` falla.

**Arreglo:** se piden por `/api/caratula-remota`, el proxy del servidor que
ahora manda `Access-Control-Allow-Origin: *` (y `getImageData` funciona); si la
imagen directa sí se puede leer, se usa la directa (una sola petición menos).
Los SVG locales ya también se leen.

## 54 · Las capturas de textura no cambiaban al renderizar (11/12/2026)

**Síntoma:** al renderizar `docs/capturas/textura-*.svg` en Chrome, salía
SIEMPRE el mismo mosaico antiguo aunque el fichero SVG fuese nuevo.

**Causa:** el servidor solo manda `Cache-Control: no-cache` a `.js/.html/.css/
.webmanifest`: los `.svg` se quedaban en la caché del navegador. La lección
sirve también para el trabajo diario: **para ver un cambio de verdad en Chrome,
hay que forzar la recarga (Cmd+Shift+R o `?forzar=<ts>`)**.

**Arreglo:** en las capturas de esta noche se usó `?b=<timestamp>`.

## 55 · «The operation is not supported.» dejaba la canción parada (11/12/2026, 5:33)

**Síntoma (producción, iPhone):** al dar al play desde una lista, aviso rojo
«Error d'àudio: The operation is not supported.» y la canción no suena.

**Causa:** `SoundDSPlayer.selectTrack()` hacía SIEMPRE
`removeAttribute('src') + load()`, también cuando el elemento todavía no tenía
ningún `src`. Llamar a `load()` sin fuente es justo lo que devuelve
`NotSupportedError` en WebKit, y deja el elemento en un estado en el que la
siguiente canción tampoco arranca.

**Arreglo:** solo se vacía la pista si hay algo que vaciar
(`this.player.src || this.player.currentSrc`).

## 56 · Aviso rojo «nombre is not defined» al entrar (11/12/2026, 5:23)

**Síntoma (producción):** al abrir la app en el móvil, aviso rojo
«SoundDS no va bé (1): "Can't find variable: pintarNombreLista" (toca per
tancar)».

**Causa:** una línea fantasma en `notifMostrar()`:
`const lista = pintarNombreLista ? '' : '';` — variable que no existe en
ningún sitio (resto de una mesa de ediciones). Reventaba cada vez que una
canción empezaba a sonar con las notificaciones activas.

**Arreglo:** línea fuera. Se ha añadido una prueba al arnés: el suite de Node
comprueba que no queden referencias a funciones inexistentes en las líneas de
arranque (`test_texturas_temas.js` vigila los SVG; `test_rutas_return.py`
vigila los `return` perdidos).

## 57 · Faltaba el tema Original (11/12/2026)

**Síntoma:** «En las skins falta algo importante: la vista por defecto, o sea
la de la app, de siempre». Los 12 temas eran TODOS pieles nuevas; no había
forma documentada de volver al aspecto anterior a que existieran las skins.

**Arreglo:** tema **original**, el PRIMERO del selector. No es un tema: es
QUITAR todos (sin atributo `data-tema`, sin cielo, sin textura). Es también el
valor por omisión de una cuenta nueva.

## 58 · El GET de la radio de la casa devolvía 500 al contar los votos (11/12/2026)

**Síntoma:** al abrir la radio de la casa, la cola no se pintaba (respuesta
vacía) y en el log del servidor:

```
AttributeError: 'str' object has no attribute 'get'
  votos, umbral = _votos(actual and actual.get("id"))
```

**Causa:** en `casa_radio`, `cola` guarda **IDs** (cadenas), no fichas: las
fichas completas se montan aparte en `canciones`. Al contar los votos se le
pasó el id a un `.get()` de diccionario.

**Arreglo:** `_votos(actual)` recibe el id tal cual. Añadida prueba: el
`tests/test_volumen_equilibrado.js` cubre el cliente; la votación en sí se
probó contra el servidor con DOS cuentas (una no vota → no salta; las dos →
salta y el índice avanza).

## 59 · El umbral de votos: mayoría estricta (11/12/2026)

**Decisión:** con la regla «la mitad de los oyentes» y2 oyentes bastaba UN
voto: cualquiera podía saltarle la canción al otro. Ahora es **mayoría
estricta** (`oyentes // 2 + 1`): 1 oyente → 1 voto, 2 → 2, 3 → 2, 4 → 3.

Además, quien vota manda su latido de oyente en el mismo momento, para que
el umbral no se ponga por encima de quien hay conectado.

## 60 · El modo mix no tenía de qué elegir: el tempo no se medía (11/12/2026)

**Síntoma:** con el modo mix puesto, la cola seguía su orden de siempre: ni
una canción tenía BPM salvo las que algún día se abrieron con la vista de
escucha.

**Causa:** `tempoMedirSiCabe()` solo se llamaba desde `actualizarEscucha()`,
que **solo corre si la vista de escucha está abierta**. Y el camino normal de
una canción de la biblioteca (`reproducir()`) ni pasa por ahí: va directo a
`player.selectTrack()`.

**Arreglo:** se mide desde los tres caminos por los que empieza una canción
(biblioteca, ficha resuelta y vista de escucha), siempre con el modo mix
puesto: apagado, no se mide nada. Comprobado de verdad: Tema 2 (sin BPM)
midió 136 solo al darle al play, sin abrir nada más.

## 61 · Una lista en reproducción se quedaba sin tempo (11/12/2026)

**Síntoma:** el modo mix saltaba por tempo en la biblioteca, pero al
reproducir una lista no: la cola de la lista no traía el BPM.

**Causa:** `GET /api/lista` devuelve las fichas tal cual de `canciones`, sin
unir `cancion_analisis` (la biblioteca sí lo hace).

**Arreglo:** el GET de la lista une el análisis y devuelve `bpm`, `tonalidad`
y `modo` como la biblioteca. Además, `bpmDe()` en el cliente busca el tempo
en la ficha y, si no viene, en la biblioteca de memoria: así ningún camino se
queda ciego.

## 62 · Casi despliego el paquete viejo: el script busca en `despliegue/` primero (11/12/2026)

**Síntoma:** al subir 2.2.30, el fichero que aterrizó en el servidor medía
30 399 490 bytes y el paquete que acababa de generar medía 30 364 426. No
coincidía, y el script sin embargo decía «transferencia verificada».

**Causa:** `subir-por-sftp.sh` busca el paquete por este orden si no se le
pasa `SOUNDDS_PAQUETE`: primero `…/soundds/despliegue/soundds-paquete.tar.gz`,
después el de `$TMPDIR/opencode`. En `despliegue/` había quedado el paquete de
la madrugada (05:48), así que subió ESE y no el nuevo.

**Arreglo:** al desplegar se pasa siempre el paquete a mano:

    SOUNDDS_PAQUETE="$TMPDIR/opencode/soundds-paquete.tar.gz" \
      SOUNDDS_SFTP_CLAVE='...' bash despliegue/subir-por-sftp.sh

y se comprueba el tamaño EN EL SERVIDOR tras subir (no vale con que el script
diga que sí). Detectado comparando el `ls -l` remoto con el local; la segunda
subida ya coincidió byte a byte (30 364 426).

## 63 · El sello «Hi-Res», y por qué no se pone en casi ninguna canción (11/12/2026)

**Petición:** etiquetar las canciones de 24 bits con su sello «Hi-Res»
(ideas de TamPlay/Prisma).

**Lo que hay que saber antes de prometerlo:** en la biblioteca de SoundDS
**no hay ni una canción de 24 bits**. Las de casa son mp3 de prueba (16 bits)
y el resto se resuelven por internet (YouTube, SoundCloud…), que es audio CON
PÉRDIDA: ni guarda bits ni puede llevar el sello. Las pruebas automáticas
comprueban justo eso: un mp3 no da ningún número y no se etiqueta.

**Cómo se ha hecho para que no sea una etiqueta de adorno:**

1. `motor/audio_specs.py` lee la CABECERA del fichero (WAV, AIFF y FLAC; 4 KB,
   sin ffmpeg ni descargas). Si el formato no guarda bits (mp3, m4a, opus,
   webm…), devuelve None: **no se inventa nada**.
2. Regla del sello, la de la JEITA/JAS: más de 16 bits **o** más de
   44 100 Hz. Un 48 kHz/16 bits sí lo lleva; un CD (44,1 kHz/16 bits) no.
3. El servidor guarda `bits` y `hertz` en `canciones` al arrancar
   (`rellenar_calidad()`), solo de las que tienen fichero en casa. Las de
   internet se quedan a NULL.
4. El cliente pinta el sello en la cabecera de la escucha, con la calidad real
   al lado («24 bits · 96 kHz»).

**Verificado de verdad:** con un WAV real de 24 bits/96 kHz (hecho con
afconvert, que mezcla a 44,1 kHz si no se insiste: la cabecera se reescribió
con Python y afinfo leyó «96000 Hz … 24-bit»), el sello salió con su nota; el
mp3 de Tema 1, el WAV de 16 bits/22 kHz y las de internet no lo llevaron.

Guardado en `tests/test_audio_specs.py` (9 pruebas). Para el futuro: el sello
empezará a verse solo cuando entren a la biblioteca ficheros sin pérdida de
más de CD — hoy no hay ninguno, y está bien que así sea.

## 64 · El panel publicaba las novedades en catalán sin la línea de funciones (11/12/2026)

**Síntoma:** al darle a «Traer del CHANGELOG», la versión en catalán se
quedaba sin el bloque de funciones: el parseo solo reconocía «Noves
funcions:», pero en muchas entradas del CHANGELOG la línea empezaba por
«Funcions:», y esa viñeta se perdía **en silencio**.

**Causa:** el parseo de `_novedades_del_changelog()` acepta una lista fija de
prefijos; «Funcions:» no estaba.

**Arreglo:** se acepta también «Funcions:» (y se ha corregido la entrada en
curso). Con eso las 193 entradas antiguas vuelven a salir completas sin
reescribir la historia. Añadida prueba: `test_el_catalan_lleva_los_tres_bloques`.

**Relacionado:** el bloque cercado debe llevar el nombre EN LA MISMA LÍNEA que
las comillas (```` ```novedades-ca ````), no en la siguiente: si no, no se
encuentra y el catalano se cae al castellano sin avisar.

## 65 · El orquestador de IA: varios proveedores, uno detrás de otro (11/12/2026)

**Petición:** usar las cuotas de IA que Albert ya tiene (Groq, NVIDIA,
FreeInference, RunComputer, Vireonix) más el FreeLLMAPI del servidor, montado
en orquestador, para no quedarse sin IA nunca. Cambio de categoría: 3.0.0.

**Cómo queda montado** (`motor/orquestador_ia.py`, nuevo):

- Proveedores por variables de entorno, TODOS en formato OpenAI (compatible
  `/chat/completions`), así que añadir uno es añadir una línea en el panel:

      SOUNDDS_IA_PROVEEDORES=freellmapi,groq,nvidia,freeinference,runcomputer,vireonix
      SOUNDDS_IA_CLAVE_groq=gsk_...

  Groq, NVIDIA y FreeInference traen URL y modelo por omisión: de esos solo
  hace falta la clave. `SOUNDDS_IA_URL_<nombre>` / `SOUNDDS_IA_MODELO_<nombre>`
  cubren a los demás.

- **Orden y descanso**: se prueba en orden; el último que funcionó se pone el
  primero. El que falla (sin cuota, caído, timeout) descansa 45 s y se va
  doblando hasta 10 min, para no gastar el tiempo en uno muerto.

- **Dos reglas de oro**: (1) la IA solo devuelve una INTENCIÓN validada contra
  una lista cerrada — nunca canciones ni datos—; lo que suena sale siempre de
  lo medido por SoundDS. (2) Las claves no se escriben en ficheros, paquetes
  ni registros: solo se leen del entorno, y en los registros y en el panel
  aparece el nombre del proveedor, nunca la clave.

- **Privacidad**: a la IA solo se manda la frase y la actividad elegida. NO se
  manda el nombre de la cuenta ni nada personal. (FreeInference, de Harvard
  SEAS, guarda los prompts para investigación: se ha tenido en cuenta.)

- **Nuevo en el panel**: `/api/admin/ia` (solo administración) dice qué
  proveedores hay, cuáles responden, aciertos/fallos y cuánto descansa cada
  uno. La respuesta de recomendar ahora trae `ia_proveedor` e `ia_motivo`, y
  el aviso de la app dice con qué proveedor se eligió.

**Fallos encontrados y arreglados por el camino:**

1. El validador daba por VÁLIDA cualquier respuesta, incluso `{}`: salía con
   confianza 0,5 y la app anunciaba «IA usada» cuando la IA no había servido
   de nada. Ahora hace falta que la IA diga algo reconocible.
2. El cliente ya tenía el campo de texto y el botón: la funcionalidad llevaba
   meses montada y apagada por no tener proveedor.

**Verificado de verdad**: con dos proveedores falsos que hablan HTTP, uno
devuelve 429 (sin cuota) y el otro contesta: la intención sale del segundo y
el primero queda descansando. Contra el servidor local con un proveedor
encendido, «algo tranquilo para estudiar» → `actividad: estudio, energia:
menos` y «algo cañero para el gimnasio» → `energia: mas`. Pruebas:
`tests/test_orquestador_ia.py` (18).

**Falta para encenderlo en producción**: las URLs de RunComputer y Vireonix
(no responden como servicio: vireonix.com es un dominio en venta) y la
dirección del FreeLLMAPI del servidor.

## 66 · Las claves de la IA NO van en el panel del hosting (11/12/2026)

**Decisión de Albert:** «No lo voy a hacer así. PARA NADA. Yo no quiero poner
nada en el panel. Es muy limitado, difícil y no voy a exponer claves en el
panel.»

**Arreglo:** se sigue el patrón que ya teníamos para el correo (SMTP). Las
claves de la IA se guardan desde el **panel de administración de la app**:

  - Panel → «Proveedores de IA»: un bloque por proveedor (URL, modelo y
    clave). Con la clave vacía no se cambia la que ya está.
  - Se guardan en `datos/ia.json`, que está en `.gitignore` (comprobado con
    `git check-ignore`): fuera del repositorio y fuera del paquete de
    despliegue. Nunca se suben por SFTP.
  - El GET **nunca** devuelve una clave: solo dice si está puesta.
  - Al guardar, el orquestador se recarga **en caliente**: el proveedor entra
    en marcha sin reiniciar el contenedor.
  - Botón «Probar todos»: hace una llamada de verdad a cada proveedor y dice
    cuáles contestan y cuánto tardan (con una clave falsa da 403, que es la
    respuesta honesta).

Las variables de entorno siguen funcionando para quien las tenga, pero el
fichero manda: por omisión nadie tiene que tocar el panel del hosting.

Verificado: guardar groq con una clave de mentira → el proveedor aparece en
`/api/admin/ia` sin reiniciar, y «Probar todos» devuelve «HTTP Error 403».

## 67 · SoundDS habla con el FreeLLMAPI que YA existe en el contenedor (11/12/2026)

**Decisión de Albert:** FreeLLMAPI (en `/skateds/freellmapi/`, lo arranca
SkateDS) es el ÚNICO sitio con claves de proveedores. SoundDS se limita a
consumir su `/v1` por red interna. Ni una clave de Groq/NVIDIA/FreeInference en
SoundDS: ni en variables de entorno, ni en ficheros, ni en código, ni en
registros, ni en el navegador. SkateDS no se toca.

**Lo verificado en la instalación REAL** (por SFTP, solo lectura):

| Dato | Valor |
|---|---|
| Servidor | `/skateds/freellmapi/server/server.mjs` (4,9 MB, OpenAPI 0.4.1) |
| Entrada Node | `/skateds/freellmapi/server/arrancar.mjs` → `startServer({dbPath, clientDist, host, preferredPort})` |
| Quién lo lanza y lo vigila | `/skateds/flm_arranque.py`, un hilo DENTRO del proceso de SkateDS (revisa cada 60 s y lo relanza si el PID muere; cerrojo de fichero para no lanzar dos) |
| Node | `/skateds/bin/node` (va en el paquete: coste 0) |
| URL que usa SkateDS | `datos/config.json` → `ia.freellmapi_url` = **`http://127.0.0.1:31415/v1/chat/completions`** |
| Endpoints | `/v1/chat/completions`, `/v1/models`, `/v1/completions`, `/v1/embeddings`, `/v1/images/generations`, `/v1/responses`, `/v1/messages`, `/v1/rerank`, `/v1/search`, `/v1/decisions`, `/v1/t/:token` |
| Router | `model: auto` (por omisión) elige proveedor libre; también `auto:*` |
| Estado | **vivo**: `freeapi.db` (13 MB), `freeapi.db-wal` escrito hoy, `datos/freellmapi.log` (680 KB, escrito hoy) |
| Auth | `Authorization: Bearer <clave>` (también `x-api-key` y `x-goog-api-key`). Dos tipos: **clave unificada** (`settings.unified_api_key`, 60 bytes, sincronizada a `datos/freellmapi.token`, permisos 0600) o **perfil de cliente** revocable (`/api/client-profiles`, con token de panel). Límite: 120 peticiones/minuto por IP |
| Puerto | 31415 por omisión; el real sale de `config.json`/`FL_PORT`. Si estuviera ocupado caería al 31416 (el propio router tiene fallback) |

**Cómo queda SoundDS:**

- Proveedor `freellmapi` con URL por omisión `http://127.0.0.1:31415/v1` y
  `model: auto` (ya estaba en el orquestador: se corrió la URL, que estaba
  supuesta en el 8000).
- La clave (UNA, la de FreeLLMAPI) se pega en el panel de administración →
  `datos/ia.json` → recarga en caliente. No hace falta reiniciar nada.
- Si FreeLLMAPI cae, tarda o da 401: no hay intención y el motor convencional
  elige la música como siempre. Comprobado con pruebas (401, timeout,
  respuesta vacía, 500).
- SkateDS: **ni una línea tocada**. Solo se leyeron ficheros por SFTP.

**Pendiente:** la clave para SoundDS. Dos caminos, ambos sin exponer nada:
1. (recomendado) crear un **perfil de cliente** llamado `soundds` en el panel
   de FreeLLMAPI: es revocable por separado y se le puede poner un prompt de
   sistema propio.
2. usar la clave unificada de `datos/freellmapi.token`.

Y las claves de proveedores que Albert quiera añadir, se meten en FreeLLMAPI
(no en SoundDS).

## 68 · «IA central no disponible»: SoundDS cancelaba respuestas buenas (11/12/2026)

**Síntoma:** Albert prueba «Pide lo que quieras» → «IA central no disponible,
usando motor propio». Pero el log del router decía otra cosa:

```
[Proxy] 20:22:48 start e36d62 a0 google - gemini-3.8-flash req=auto
[FallbackLoop] client disconnected mid-attempt on google/gemini-3.8-flash
```

**Causa:** el TIMEOUT de SoundDS eran 8 segundos. FreeLLMAPI hace *fallback*
entre modelos de Google y una respuesta buena tardó 26 s (`lat=26479ms` en el
log): SoundDS la cancelaba a mitad («client disconnected mid-attempt»).

**Arreglo:** TIMEOUT 30 s (configurable con `SOUNDDS_IA_TIMEOUT`). Y el aviso
de la app ahora enseña el motivo exacto cuando la IA no contesta, para no
arreglar a ciegas.

**Hallazgo de regalo:** en el log del router, las claves de GROQ que hay
guardadas en FreeLLMAPI fallan la validación (`HTTP 401: Invalid API Key`, 6
veces). FreeLLMAPI las ignora y usa Google. Cuando se renueven, se cambian
desde el panel de SkateDS, como el resto.

## 69 · Dos fantasmas en Experience (11/12/2026)

**1 · «IA central no disponible» nada más entrar.** `pintarAjustes()`
pintaba SIEMPRE esa etiqueta al abrir Experience, aunque no se hubiera
preguntado nada. Ahora el estado queda **oculto hasta que haya una respuesta
real**, y cuando la hay se fija bajo el campo: «Elegido con IA · freellmapi» o
«IA central no disponible (motivo)». El motivo viene del servidor
(`ia_motivo`), así que si algo falla se ve por qué.

**2 · Una canción en el reproductor del iPhone nada más abrir la app.** Al
cargar el historial se publica la última canción para que la pantalla del
sistema no salga vacía (incidencia del 29/11) — pero la NOTIFICACIÓN saltaba
también, como si algo estuviera sonando. Ahora la notificación solo sale si
el estado es «playing»; en pausa se quita.

## 70 · El globo de «ahora suena» saltaba constantemente (11/12/2026)

**Síntoma:** con la música puesta, la notificación «ahora» del sistema
saltaba una y otra vez mientras sonaba la canción.

**Causa:** `publicarMediaSession()` se llama muchas veces mientras suena (al
cambiar de cola, al aplicar un ajuste, al resolver una descarga…) y cada
llamada relanzaba `notifMostrar()`.

**Arreglo:** la notificación solo si la canción es DISTINTA de la última
avisada (`_notifUltimaId`). Y al pausar se quita y se resetea, para que la
siguiente canción sí avise.

## 71 · La tarjeta grande del inicio no reproducía nada (11/12/2026)

**Síntoma (Albert):** «¿Por qué al darle a Here Comes The Sun no me la
reproduce? ¿Es solo a modo información?»

**Causa:** la tarjeta grande de «LA TEVA MÚSICA» (x-hero) era solo
informativa: el tap no hacía nada — solo el botón ▶ pequeño de dentro
reproducía. Pero quien la toca espera música.

**Arreglo:** tocar la tarjeta entera reproduce la canción (cola con esa
canción sola, como el ▶). El corazón y el ▶ siguen teniendo su función propia
(el ▶ pausa/reanuda si ya suena). Same para las demás tarjetas del carrusel,
que ya respondían al tap.

## 72 · «freellmapi: no venía JSON» — y lo que de verdad pasó (11/12/2026)

**Síntoma:** «IA central no disponible (todos fallaron → freellmapi: no venía
JSON)». El aviso nuevo funcionó: el motivo salió escrito.

**Lo que decía el log del router a las 23:21-23:28:** varias peticiones
`req=auto` encadenando proveedores (google → llmtr → kilo → aion): el router
hace *fallback* y algún modelo contestó algo que no era el JSON pedido (los
modelos pequeños rodean el JSON de explicaciones o lo cierran mal).

**Arreglo en dos capas:**

1. **Plan B de extracción** (`_intencion_del_texto`): si el JSON no sale
   limpio, se buscan las claves UNA POR UNA (`"actividad": "..."`) y lo que
   se recupera se valida con la norma de siempre. Si el modelo contesta en
   texto libre SIN claves, nada: no se inventa.
2. **Registro**: cuando un modelo contesta algo que no se entiende, el
   servidor imprime lo que dijo (200 caracteres) — la próxima vez se sabe
   QUÉ dijo, no solo que no se entendió.

Pruebas: JSON roto recuperado; texto plano sin claves → nada.

## 73 · El tema «Original» salía lleno de estrellas (11/12/2026)

**Síntoma (Albert):** «Como tema original, aparece este. Este no es el
original» — pantalla con cielo estrellado y luna.

**Causa:** `cieloQuiere()` interpretaba «SIN tema» como «noche» → estrellas.
Pero el tema «Original» es precisamente QUITAR el tema (`delete
dataset.tema`): los dos casos se confundían.

**Arreglo:** `temaAplicar()` marca ahora `dataset.cielo = 'no'` cuando el
tema es «original», y el cielo lo respeta. El resto de temas limpian la marca.
`temaAlEntrar()` ya no necesita lógica propia: la marca la pone
`temaAplicar()` y ella solo llama al cielo.

## 74 · La IA funciona pero es irregular: timeout propio para FreeLLMAPI (11/12/2026)

**Lo visto:** una petición de Albert fue atendida («Elegido con IA ·
freellmapi», 22:15, 7,6 s) pero otras se perdían. El log del router muestra
por qué: con `model: auto` el router hace fallback ENTRE proveedores
(google → llmtr → kilo → aion) y algunos tardan o fallan (visto: 60 s
abortado, 503 de Google por demanda).

**Arreglo:** el proveedor `freellmapi` trae TIMEOUT propio de 75 s (el
global sigue en 30 s para los demás). Su trabajo interno de fallback ya lo
hace él; SoundDS solo le tiene que dar tiempo. Configurable:
`SOUNDDS_IA_TIMEOUT_freellmapi`.

Y en el paquete de esta ronda, de regalo: la notificación «ahora suena»
queda por omisión SOLO en Android (en el iPhone duplica el reproductor del
sistema y molesta — Albert). En Configuración hay tres opciones: Automático
/ No / Sí; «Automático» borra la preferencia y vuelve al comportamiento por
omisión (el servidor acepta null y la borra).

## 75 · «Estoy apagado» se entendía con IA: 4.0 lo entiende el diccionario local, en los dos idiomas (12/12/2026)

**Lo pedido (Albert, noche):** «Que cuando me levante le diga a la app "estoy
apagado, hoy. Súbeme el ánimo con música de la que me gusta" y me ponga lo que
ya sabe de mí, y me diga "Esto lo he escogido con mucho mimo para animarte el
día"». Y: «si no tiene suficientes datos, que diga "Aún no has escuchado mucha
música en SoundDS, pero creo que puedo ayudarte con esto, ya me dirás qué te
parece"». Y todo en català i español.

**Arreglo / novedad (4.0.0):** · motor/animo.py con diccionario local es+ca
(apagat/desanimat/trist/zen/tranquil·la/festa/a tot/estudiar…) que entiende la
frase en un milisegundo, SIN depender de IA; el ánimo (animar, calmar,
concentrar, bailar) decide actividad, géneros y CURVA. · La selección usa el
recomendador de siempre (perfil real) y solo cambia el orden: energía BAJA
primero, subiendo por tramos. · Si queda hueco, entran canciones de FUERA
(comunidad / deezer / tus artistas) filtradas por la energía que pide el ánimo,
con su origen en la razón. · Cada canción lleva su RAZÓN con números reales
(veces escuchada = COUNT de escucha_detalle). · Sin memoria suficiente
(<3 eventos en 30 días) la respuesta avisa y no inventa nada: todas las
razones salen con veces=0. · El mensaje se compone en el frontal con
plantillas es/ca: los dos idiomas sin duplicar texto. · Dos botones con la
frase ya escrita en Experience.

**Nota honesta:** no hay BPM guardado (se mide en vivo en el móvil), así que la
energía se ordena por el GÉNERO real de la canción (pop/rock/electrónica arriba,
clásica/ambient/jazz abajo). Es una regla pública y probada en tests, no un dato
inventado.

**Probado (tests/test_animo.py, con historial real insertado):** «estoy apagado,
subeme el animo» → animar, curva subir, 5 canciones de la más suave a la más
alegre, una razón «la has escuchado 6 veces»; «estic nerviosa, tinc una cita
important» → calmar; cuenta nueva → memoria=false, eventos_ventana=0 y ninguna
razón inventa escuchas.

## 76 · La lista FIJA del paquete se dejaba fuera los ficheros nuevos (12/12/2026)

**Lo visto:** el paquete se genera con una lista fija de ficheros
(`lista-paquete.txt`, 2556 líneas, heredada). Al crear `motor/animo.py` para la
4.0.0, el fichero NO entraba en el paquete: el servidor habría dado un error
justo al tocar los botones nuevos («ImportError: motor.animo»). Se detectó
comprobando el tar con `tar -tzf` ANTES de subir (la subida ya estaba hecha con
el tar anterior).

**Arreglo:** 1) el paquete se regeneró con `motor/animo.py` y
`tests/test_animo.py` dentro, verificado con `tar -tzf`; 2) el script
`despliegue/subir-por-sftp.sh` ahora tiene RED DE SEGURIDAD: compara los
ficheros cambiados en git (modificados + nuevos) con el contenido del tar y, si
falta alguno, NO sube y lo dice por su nombre. Nada se vuelve a quedar en el
Mac sin que salte el aviso.

**Lección:** toda subida se comprueba dos veces, no una: tamaño/md5 Y
contenido. Un paquete «coincide con el local» puede coincidir estando
incompleto.

## 77 · El test del voto para saltar exigía el código en UNA línea (12/12/2026)

**Lo visto:** `tests/test_voto_salto.js` se puso en rojo sin que el código
cambiara: la comprobación era `SRV.includes('"saltar": True, "indice": indice')`
y esas dos claves están en línicas separadas. El test miraba el TEXTO del
código, no su comportamiento.

**Arreglo:** la comprobación pasa a expresión regular tolerante a espacios y
saltos de línea (`/"saltar":\s*True,\s*\n?\s*"indice":\s*indice/`).

## 78 · La notificación rompía los controles del coche: `_notifUltimaId` sin declarar cerca (12/12/2026)

**Lo visto (suite completa, no el rápido):** `test_media_session.js` en rojo con
«ReferenceError: _notifUltimaId is not defined» al publicar la sesión. La
variable de la notificación (una vez por canción) estaba declarada a 4 000
líneas de donde se usa, y al cargar solo un trozo del módulo no existía.

**Arreglo:** declarada arriba del módulo, con un «por si acaso» justo donde se
usa, y comentario del porqué. Además `tests/test_media_session.js` entra en
`tests/rapid.sh`: era el fallo real más caro de la ronda y el rápido no lo
miraba.

## 79 · El guardián del paquete era demasiado estricto (12/12/2026)

**Lo visto:** la red de seguridad nueva comparaba TODO lo cambiado en git con
el tar, y los documentos (`docs/*.md`, `.gitignore.deploy`) nunca han viajado
en el paquete: la subida se paraba con una lista de 20 ficheros.

**Arreglo:** exige solo lo que hace FALTA si no va (servidor.py, index.html,
version.txt, CHANGELOG.md, motor/*.py, js/*.js, tests/*, despliegue/*.sh…).
Los docs pueden quedarse en el Mac sin que eso rompa la app.

## 80 · Los tres ánimos daban la MISMA lista (12/12/2026, producción)

**Síntoma (probado con la cuenta de Albert en producción):** «estoy apagado»,
«estic nerviosa» y «vamos de fiesta» devolvían la MISMA lista: todo Pop nunca
escuchado. El recomendador prioriza la NOVEDAD por su cuenta (×1.15 a las no
conocidas) — justo lo contrario de «súbeme el ánimo con música que me gusta»,
donde «me gusta» significa LO QUE YA ESCUCHASTE.

**Arreglo:** el ánimo ordena con DATOS REALES, no con la puntuación genérica:
1.veces reales escuchadas (canción + artista, de escucha_detalle) — lo más
escuchado primero; 2.el género que pide el ánimo desempata (jazz cuando pides
calmar); 3.la curva de energía SOLO desempata. La primera versión tenía el
género primero y la prueba lo cazó: ponía jazz que nunca pusiste antes que tu
favorito de 6 escuchas. Escuchas > género > energía, en ese orden.

**Probado:** «estoy apagado, súbeme el ánimo con música que me gusta» → Viva
La Vida (46 escuchas, favorita) primero, y todas las de la cola con su razón
real. El test test_animo.py clava «el más escuchado sale primero» para que no
se pueda romper sin saberlo.

## 81 · El ánimo no ordenaba por tus escuchas en PRODUCCIÓN (12/12/2026)

**Síntoma (producción, con la cuenta de Albert):** «estoy apagado» devolvía
alfabético y con «veces: 0», igual que antes del arreglo. El fichero en el
servidor ESTABA bien (verificado por SFTP) y en local funcionaba.

**Causa:** el 43 de 50 canciones de su biblioteca NO tienen género (lo normal
en las de YouTube) y mi orden mezclaba canción+artista sin tope: al no haber
género, las canciones empataban a 0 y el orden alfabético del recomendador
quedaba por delante.

**Arreglo:** `_veces_reales` cuenta la canción primero y el artista con TOPE
de 10 (desempata, no manda). Y el paquete sube como 4.0.1: el lanzador solo
descomprime si cambia el TAMAÑO del paquete, y el arreglo anterior se quedó
sin desplegar por eso mismo (mismo tamaño tras el commit).

## 82 · El lanzador no descomprime si el paquete tiene el MISMO tamaño (12/12/2026)

**Lo visto:** un arreglo subido a `/soundds/despliegue/soundds-paquete.tar.gz`
no llegó a `/soundds/`: el fichero en disco estaba bien (verificado por SFTP)
pero la app seguía con el código viejo. El marcador `.paquete-instalado`
guarda el TAMAÑO del paquete: si coincide, el lanzador arranca sin extraer.

**Arreglo:** cada paquete lleva VERSIÓN nueva (4.0.1) y, con el contenido
nuevo, tamaño nuevo → se extrae. Regla que me aplico: versión que se usa,
versión que existe; si el tamaño no cambia, algo va mal.

## 83 · `rapid.sh && git` con un `tail` en medio: el rojo pasó desapercibido (12/12/2026)

**Lo visto:** encadené `bash tests/rapid.sh 2>&1 | tail -2 && git commit …` y
el `&&` solo mira el `tail`, que siempre sale en verde. El rápido tuvo un
fallo real (CHANGELOG sin los tres bloques) y subí el paquete igual.

**Arreglo:** el rojo se corrigió (los tres bloques en los dos idiomas están) y
el paquete se volvió a subir ya en verde. Regla nueva: nunca encadenar la
subida detrás de un pipe; el rojo del rápido se comprueba con los ojos.

## 84 · El ánimo no veía tus escuchas: el perfil lee la tabla VACÍA (12/12/2026)

**Síntoma (producción, 4.0.1):** «estoy apagado» seguía saliendo alfabético
con «veces: 0» aunque `_veces_reales` estuviera bien. En local funcionaba.

**Causa raíz:** `PerfilMusical` (el perfil que usa el Recomendador) lee
`escucha_eventos`, que en PRODUCCIÓN está VACÍA — todos los eventos reales
van a `escucha_detalle` (fase 3 de Experience). Con el perfil vacío, todas
las canciones de la biblioteca empataban a la misma puntuación y el corte de
90 candidatas quedaba ALFABÉTICO: solo entraban las de la «A». En local no se
veía porque esa tabla vieja tenía datos de pruebas.

**Arreglo (4.0.2):** el ánimo ya no depende del recomendador para «lo que te
gusta»: consulta DIRECTAMENTE `escucha_detalle` (los eventos reales), coge
tus canciones más escuchadas (JOIN canciones, GROUP BY, ORDER BY veces) y las
pone PRIMERO en la cola; lo que traiga el recomendador va después. Con esto
«música de la que me gusta» es literalmente lo que más has puesto.

**Lección:** dos tablas de eventos (la vieja `escucha_eventos` y la real
`escucha_detalle`) es una trampa. Falta por hacer: unificar (o al menos
auditar) qué tabla alimenta cada motor.

## 85 · Los tres ánimos daban casi la MISMA lista en producción (12/12/2026)

**Síntoma (probado con las cuentas de Albert y admin en producción, 4.0.2):**
«animar», «calmar» y «bailar» devolvían la misma cola: sus favoritos primero
(correcto) y el ánimo sin verse.

**Arreglo (4.0.3):** SERPENTINA al final del orden: favorito, uno que encaja
con el ánimo, favorito, otro del ánimo… La cola siempre lleva lo tuyo PERO el
ánimo se nota («nerviosa» cuelan tranquilas entre tus favoritas). Nueva
prueba `pruebas_estilo_produccion`: reproduce el caso EXACTO (biblioteca con
una canción de la «A», escuchas reales en las dos tablas como en producción)
y clava tres cosas: primero una de las más escuchadas, la de la «A» no se
cuela de primera, y hay mezcla de favoritas con lo del ánimo.

## 86 · El campo de Experience solo entendía ánimos, no pedidos (12/12/2026)

**Lo pedido (Albert):** «Q no se limite a ánimos. Ej.: ponme música de The
Beatles. O quiero música de navidad. O no sé qué escuchar, pon música de X…».

**Arreglo:** pedido_directo() extrae el pedido expreso (artista o tema, es+ca)
ANTES que el ánimo — y MANDA sobre él. La cola sale de tu biblioteca (con
veces reales) y, si no lo tienes, de FUERA resuelto entero. Con IA (generos
expresos) y «sin X» (exclusiones) por encima de todo.

## 87 · Tus favoritas salían DOBLE en la serpentina (12/12/2026)

**Lo visto:** la serpentina comparaba dicts (recomendador vs SELECT) con
`not in`: tus favoritas estaban en las dos listas como objetos distintos y
salían repetidas. Ahora se compara por ID.

## 88 · «Música de navidad» daba 0 canciones (12/12/2026, producción)

**Síntoma (probado con la cuenta de Albert):** los pedidos de ARTISTA
funcionaban (The Beatles de casa, Metallica de fuera), pero un TEMA
(«quiero música de navidad») daba lista vacía: la búsqueda fuera solo se
hacía con artista.

**Arreglo (4.0.4):** si el pedido es un TEMA, la búsqueda fuera usa el tema
(«villancicos de navidad christmas»…) y se acepta lo que la búsqueda trae
(sin el filtro de artista, que solo aplica a pedidos de artista).

## 89 · La intro de los vídeos (12/12/2026) — con red de seguridad

**Lo pedido (Albert):** «quitar la intro del vídeo, empezar donde empieza la
música… pero si te ves capaz sin errores, lo vemos, lo probamos con una
batería de canciones». Confirmado.

**Arreglo (4.0.5):** el navegador mide la energía del principio (el analizador
ya existe, no enciende nada); si los primeros 10 s van por debajo del 35 % de
la media de la canción, es intro: se guarda el segundo donde sube (≥70 % de la
media) y la próxima vez `reanudarEn()` arranca ahí. NUNCA se toca el fichero.

**Redes de seguridad:** salto solo entre 2 y 25 s (el servidor rechaza fuera
de rango, doble red); OFF por defecto (auto = solo vídeos de YouTube);
preferencia auto/sí/no en Configuración; si ya había una medida igual o mejor,
se respeta la vieja; si empieza con fuerza o la canción es casi silenciosa,
no se toca nada. Batería: tests/test_intro.js (15 comprobaciones), en el
rápido.

## 90 · El pedido llega a 15-20 con la verdad por delante (12/12/2026)

**Lo pedido (Albert):** «quiero que me haga una selección de al menos 15-20
canciones… si no encuentra 20, que sea sincero: solo he encontrado X, pero te
he añadido X del mismo estilo».

**Arreglo:** `_de_pedido` con OBJETIVO 15-20: 1) tu biblioteca (lo escuchado
primero), 2) FUERA del mismo artista/tema (entero), 3) si aún falta, DEL MISMO
ESTILO (el género más común de lo encontrado). Dedup por título normalizado
(la misma canción ya no sale doble). El mensaje lo dice claro: completo o
sincero, con números.

## 91 · «Ponme música de The Beatles» daba 3 canciones en vez de 15-20 (12/12/2026, producción)

**Síntoma (producción):** la búsqueda traía 30 candidatos del artista, 35 se
resolvían enteras… y la cola salía con 2-3.

**Causa:** las fichas resueltas de FUERA llegan con `id: None` — todas caían
en el mismo saco del dedup por id y solo la primera sobrevivía.

**Arreglo (4.0.5 con el fix):** si la ficha no trae id, se le pone el
`id_externo` de YouTube (o título normalizado) como id estable: dedup bien y
el reproductor la resuelve igual que las de Sorpréndeme. Probado con la
búsqueda real: 19 de 20 del artista, con Help!, Paperback Writer, Ticket To
Ride, In My Life… entera cada una.

## 92 · El mensaje del ánimo: cálido y corto, y que SUENE (12/12/2026, iPhone)

**Lo visto (Albert, con captura):** 1) el campo de texto desborda al pulsar;
2) «estoy cansado, q me ponga algo tranquilo» soltaba un paredón de texto con
«freellmapi» al final y NO ponía música; 3) «lo que tiene que poner no es
cuántas veces he escuchado una música. Me tiene que decir: he escogido esto
con mucho mimo, según tus gustos y para algo tranquilo como querías. Ahí va.
Y directamente que empiece a reproducir. ¿Ahora dónde está lo que me ha
escogido? ¿Lo tengo que buscar yo???»

**Causas:** «cansado» no estaba en el diccionario → neutro → cola por defecto
(por eso el paredón raro y sin arranque claro). El mensaje era un informe
técnico. Y el input no tenía box-sizing (el placeholder largo lo desbordaba).

**Arreglos:** 1) «cansado/cansada/cansat/agotado/exhausto» → calmar (al
diccionario); 2) el mensaje es AHORA: «He escogido esto con mucho mimo, según
tus gustos y para algo tranquilo como pediste. Ahí va. 🎶» — nada de números,
nada de freellmapi; 3) la cola empieza a sonar SIEMPRE que haya
recomendaciones (ya estaba; ahora con el ánimo bien reconocido funciona); 4)
input con box-sizing y placeholder corto («Ej: algo tranquilo…»).
