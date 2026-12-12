# PLAN — MOTORES DE RESPALDO PARA SOUNDDS (lo que necesitamos de cada uno)

**Fecha:** 03/12/2026 · **Para:** Albert, tras revisar
`docs/INVESTIGACION-MOTORES-20261203.md` · **Estado:** plan, nada instalado.

## 0. La buena noticia y la trampa

**Buena noticia:** ninguno de los tres motores que te interesan exige tocar el
sistema del contenedor (nada de `apt`, nada que pueda afectar a SkateDS): los
tres pueden ir **dentro del paquete de SoundDS**, como yt-dlp hoy.

**La trampa, cazada a tiempo:** `scdl` **no es un motor independiente** — su
propio `pyproject.toml` declara `yt-dlp[curl-cffi]>=2026.11.23`. Lo que de verdad
sirve es su pieza de dentro, **`soundcloud-v2`** (wrapper de la API interna v2
de SoundCloud, «does not require an API key», 20 KB, `dacite` +
`python-dateutil` + `curl_cffi`; **cero yt-dlp**). Ahí está la alternativa real
para SoundCloud.

---

## 1. NEWPIPE EXTRACTOR (JVM, GPL-3.0) — el extractor más sólido

**Qué es:** implementación propia en Java. YouTube + SoundCloud + Bandcamp +
PeerTube + media.ccc.de. 2,1k ⭐, push cada 2-3 días (01/12/2026 verificado).

**Qué necesitamos:**

| Pieza | Qué | Tamaño aprox. | Dónde |
|---|---|---|---|
| **Java (JRE/JDK)** | binario estático (tarball Temurin), **sin `apt`**: se pone en `motor/jre/` y se usa con `JAVA_HOME` | ~180 MB | dentro del paquete |
| **NewPipe Extractor** | el `.jar` compilado (o compilarlo con Gradle) | ~5 MB | `motor/newpipe/` |
| **Puente** | mini-servicio HTTP en Java (Javalin o Spark puro) que responde JSON: damos una URL, devuelve la mejor URL de audio + mime | nuestro, ~200 líneas | `motor/newpipe/` + proceso nuevo |

**Cómo se engancha a SoundDS:** igual que SkateDS: un **segundo proceso** que
arranca `despliegue/inicio.sh` y se para con SIGTERM. `motor/fuentes.py` solo
tiene que hacer una petición HTTP a `127.0.0.1:PUERTO/resolver?url=…` y recibir
el mismo contrato de siempre (`{ok, tipo, url, mime}`).

**Alternativa más simple si no queremos un segundo proceso:** **JPype**
(puente Python↔JVM en el mismo proceso). Ventaja: nada que arrancar. Inconveniente:
una caída de la JVM se lleva el servidor entero — **no lo recomiendo** para
producción.

**Coste real:** peso del paquete (+185 MB: hoy subimos 24 MB, pasarían a ~210 MB
por despliegue — el disco del servidor aguanta, pero la subida SFTP tarda más) y
mantener el puente. **Riesgo para SkateDS: cero** (proceso aparte).

**Orden de trabajo estimado:** 1) compilar el jar y probarlo en local con 10
canciones; 2) puente HTTP; 3) conectarlo como eslabón 2 de la cadena; 4)
desplegar con el proceso al lado. *Dificultad: media-alta.*

---

## 2. YOUTUBE.JS / youtubei.js (Node, MIT) — y de paso yt-dlp gana

**Qué es:** cliente propio de la API interna de YouTube (InnerTube).
npm `youtubei.js` **v18.3.0** (23/10/2026), licencia MIT, dependencias **JS
puras** (`fflate`, `meriyah`, `@bufbuild/protobuf`) → corre en cualquier Node
sin compilar nada.

**Qué necesitamos:**

| Pieza | Qué | Tamaño aprox. |
|---|---|---|
| **Node.js** | binario estático oficial (tarball), se pone en `motor/node/` y se llama por ruta. **Sin `apt`** → el sistema no se toca y SkateDS no se entera | ~30 MB |
| **youtubei.js + deps** | `npm install --omit=dev` en `motor/youtubei/` (o lo vendorizamos en el paquete) | ~2 MB |
| **Puente** | un `.mjs` de ~80 líneas: entra URL por argv, sale JSON por stdout (misma estructura que el resolvedor) | nuestro |

**Bonus que pagamos una sola vez:** yt-dlp, para YouTube completo, pide
`yt-dlp-ejs` + un runtime JS (deno/node/quickjs/bun). Con Node en el paquete,
**nuestro yt-dlp actual se vuelve más robusto** sin cambiar nada más.

**Cómo se engancha:** `motor/fuentes.py` → función `_youtubei_respaldo(ficha)` →
`subprocess.run([motor/node/bin/node, puente.mjs, url])` → parsea el JSON →
devuelve `{ok, tipo:'remoto', url, mime}`. Mismo contrato, se enchufa como
eslabón de la cadena sin tocar el reproductor.

**Orden de trabajo:** 1) bajar Node y probar `youtubei.js` en local con 10
canciones; 2) puente `.mjs`; 3) conectarlo como eslabón 2 de YouTube (antes de
la audición de 30 s); 4) desplegar. *Dificultad: media.*

---

## 3. SOUNDCLOUD INDEPENDIENTE: `soundcloud-v2` (Python puro)

**Qué es:** wrapper de la API interna v2 de SoundCloud, sin clave. 20 KB.
`scdl` lo usa por dentro y por eso `scdl` no nos sirve (arrastra yt-dlp), pero
la librería sola **sí** es independiente.

**Qué necesitamos:** `pip download` de `soundcloud-v2` + sus 3 dependencias
(`dacite`, `python-dateutil`, `curl_cffi`) y **vendorizarlas** en
`motor/sc_v2/` dentro del paquete (como hicimos con yt-dlp). Así no hace falta
internet al arrancar ni `pip` en el contenedor.

**Cómo se engancha:** función `_soundcloud_api_respaldo(ficha)` en
`motor/fuentes.py`: busca por «artista título», comprueba que es la misma
canción (`_titulo_parecido`, que ya tenemos) y devuelve la URL de audio con
rangos. **Sustituiría el `scsearch` de yt-dlp** en la cadena.

**Nota honesta:** `curl_cffi` es dependencia compilada: hay ruedas para
linux x86_64, pero hay que **probarlo en el contenedor** antes de prometerlo.
*Dificultad: baja.*

---

## 4. YOUTUBEEXPLODE (.NET, MIT) — solo si algún día hay .NET

**Qué necesitamos:** runtime .NET. Un «self-contained publish» pesa ~70 MB y
compilar el puente C#/Python cuesta más que YouTube.js para el mismo resultado.
**Veredicto: descartado** salvo que el contenedor ya traiga .NET (no lo trae).

---

## 5. ORDEN RECOMENDADO (valor / coste)

| Fase | Qué | Coste | Qué gana SoundDS |
|---|---|---|---|
| **1** | **Node estático + youtubei.js** | ~32 MB en el paquete, dificultad media | respaldo propio para YouTube (nuestra fuente principal) **y** yt-dlp más robusto |
| **2** | **soundcloud-v2 vendido** | ~1 MB (curl_cffi rueda), dificultad baja | respaldo SoundCloud **independiente** de yt-dlp |
| **3** | **NewPipe Extractor + JRE + puente HTTP** | ~185 MB, dificultad media-alta | el extractor más sólido del ecosistema, como proceso aparte |

Ninguna fase obliga a tocar el sistema del contenedor ni afecta a SkateDS.
Cada fase es desplegable **y reversible** por sí sola (volver al paquete anterior).

## 6. Cómo se conecta cada motor (sin reescribir SoundDS)

1. Todos devuelven **el mismo contrato** que hoy: `{ok, tipo, url, mime}`.
2. Una función por motor en `motor/fuentes.py`, registradas en `PROVEEDORES`.
3. La cadena de respaldo (`_cadena_de_respaldo`) solo añade eslabones; se
   mantiene la medida de velocidad (150 KB/s) y el «suena sin que nadie se
   entere».
4. Panel de administración: un motor más en la tarjeta de «Revisar».
5. Pruebas: mismas que las de `test_respaldo_audio.py` (16 verdes hoy) + una
   nueva por motor, con URL real de prueba y sin tocar la de los usuarios.

## 7. Lo que NO hacemos (y por qué)

- **No** instalamos nada con `apt` en la imagen: tocarla afectaría a SkateDS.
- **No** guardamos credenciales de ningún servicio en el servidor.
- **No** tocamos DRM ni paywalls (Apple Music, Tidal Hi-Res…).
- **No** descargamos la canción entera al servidor (ya lo descartaste).

## 8. Siguiente paso concreto (si te parece)

Empezar por la **Fase 1** en local, sin desplegar nada:
1. Bajar el binario estático de Node y `youtubei.js` a `motor/`.
2. Probar en el Mac con 10 canciones (de casa y de internet) y medir tiempos.
3. Escribir el puente `.mjs` y las pruebas.
4. **Aquí paramos y te enseño los números** (cuántas resuelve, cuánto tarda),
   y decides si se despliega.

*Nada de esto está instalado ni modificado: es el plan.*