# INVESTIGACIÓN — MOTORES ALTERNATIVOS DE AUDIO PARA SOUNDDS

**Fecha:** 03/12/2026 · **Encargo de Albert** (misión de investigación, sin
implementar nada) · **Para:** siguiente fase, con su autorización expresa.

**Nivel de verificación, dicho claro:** todos los repositorios se han
comprobado contra la API de GitHub el 03/12/2026 (existencia, estrellas,
licencia, fecha del último cambio, si está archivado) y las dependencias se han
leído en el código o en el `README`/`pyproject.toml`. **No se ha instalado ni
ejecutado ningún motor**: la reproducción real de cada candidato *no está
probada*, y donde no se puede afirmar se dice. No se ha tocado SoundDS,
SkateDS, LibraryDS ni PadelDS.

---

## 1. RESUMEN EJECUTIVO

- Hoy **todo el audio completo** de SoundDS pasa por **yt-dlp** (YouTube con 5
  clientes y SoundCloud). Es un punto único de fallo real: yt-dlp se rompe
  cuando YouTube cambia cosas, y nuestra IP de centro de datos ya sufre
  estrangulamiento (por eso existe la cadena de respaldo).
- **Sí existen alternativas independientes**, pero casi ninguna es Python puro
  que se pueda pegar en nuestro contenedor sin más:
  - **NewPipe Extractor** (JVM, GPL-3.0): extractor propio de YouTube +
    SoundCloud + Bandcamp + PeerTube. El más sólido tras yt-dlp. Necesita Java.
  - **YouTube.js / youtubei.js** (Node, MIT): cliente propio de la API interna
    de YouTube. Muy activo. Necesita Node.
  - **YoutubeExplode** (.NET, MIT): propio. Necesita .NET.
  - **scdl** (Python puro, GPL-2.0): alternativa **independiente** para
    SoundCloud. Es la más barata de integrar para nosotros.
  - **ytmusicapi** (Python puro, MIT): catálogo de YouTube Music, no resuelve
    audio.
- ** spotDL NO es una alternativa**: depende de yt-dlp (comprobado en su
  `pyproject.toml`: `yt-dlp[default]>=2026.10.21`). Spotube tampoco hace falta
  como motor (app), aunque su interior usa youtube_explode/youtube.js.
- **Spotify, Tidal, Qobuz, Deezer, Amazon, Apple Music**: o son solo catálogo
  (Amazon Music API, ytmusicapi, MusicBrainz), o exigen cuenta/suscripción y en
  varios casos DRM ( gamdl, streamrip, deemix, Tidal-Media-Downloader,
  librespot). Para SoundDS hoy solo nos sirven como **catálogo + audición de
  30 s**, que ya tenemos.
- **Dato que cambia el análisis:** yt-dlp, para YouTube completo, ya pide un
  motor de JavaScript (`yt-dlp-ejs` + deno/node/quickjs/bun). Es decir: **si
  añadimos Node al contenedor, YouTube.js se vuelve casi gratis de ejecutar** y
  de paso yt-dlp gana robustez.

---

## 2. INVENTARIO POR PLATAFORMA (con evidencia del 03/12/2026)

| Plataforma | Proyecto | ⭐ | Licencia | Último cambio | ¿Existe? |
|---|---|---|---|---|---|
| YouTube | yt-dlp | 212 538 | Unlicense | 02/12/2026 | ✅ |
| YouTube | NewPipe Extractor | 2 093 | GPL-3.0 | 01/12/2026 | ✅ |
| YouTube | YouTube.js (youtubei.js) | 5 452 | MIT | 02/12/2026 | ✅ |
| YouTube | YoutubeExplode | 3 765 | MIT | 02/12/2026 | ✅ |
| YouTube Music | ytmusicapi | 3 156 | MIT | 01/12/2026 | ✅ |
| YouTube | pytubefix (JuanBindez/pytubefix) | 1 659 | MIT | 29/11/2026 | ✅ (se movió de dueño) |
| YouTube | Invidious | 26 261 | AGPL-3.0 | 01/12/2026 | ✅ |
| YouTube | Piped (TeamPiped) | 10 340 | AGPL-3.0 | 02/12/2026 | ✅ |
| YouTube | NewPipe (app Android) | 41 093 | GPL-3.0 | 03/12/2026 | ✅ (app, no librería) |
| Spotify | librespot | 7 418 | MIT | 07/11/2026 | ✅ |
| Spotify | spotDL | 27 050 | MIT | 22/11/2026 | ✅ (**usa yt-dlp**) |
| Spotify | Spotube (team-spotube) | 51 115 | — | 01/12/2026 | ✅ (app) |
| Multiproveedor | streamrip (Qobuz/Tidal/Deezer/SoundCloud) | 5 148 | GPL-3.0 | **04/08/2026** | ✅ (parado 4 meses) |
| Deezer | deemix (bambanah, «revived») | 1 314 | GPL-3.0 | 01/12/2026 | ✅ (necesita ARL) |
| Deezer | ReFreezer | 1 073 | GPL-3.0 | **11/06/2025** | ✅ (parado 18 meses) |
| Apple Music | gamdl | 2 800 | MIT | 30/11/2026 | ✅ (DRM, credenciales) |
| Amazon Music | Amazon-Music-API | 9 | MIT | 12/03/2026 | ✅ (**solo metadatos**) |
| Amazon Music | Amazon-Music-MCP | 1 | GPL-3.0 | 04/09/2026 | ✅ (experimental) |
| SoundCloud | scdl | 4 208 | GPL-2.0 | 24/11/2026 | ✅ |
| Genérico | Streamlink | 12 022 | BSD-2 | 03/12/2026 | ✅ |
| Tidal | Tidal-Media-Downloader | 4 337 | Apache-2.0 | **17/10/2025** | ✅ (parado 14 meses) |
| Tidal | tidekeeper | 108 | Apache-2.0 | 01/12/2026 | ✅ (cuenta) |
| App multi | Grayjay (futo-org) | 908 / 1 881 | — | 03/12/2026 | ✅ (app) |
| URL→stream | unstream | 259 | — | 30/11/2026 | ✅ (no verificado por dentro) |

---

## 3. TABLA COMPARATIVA DE CAPACIDADES

| Proyecto | ¿Resuelve audio? | Streaming progresivo | Sin yt-dlp | Credenciales | GUI | Integrable como |
|---|---|---|---|---|---|---|
| yt-dlp | sí | sí (rangos) | — (él ES el motor) | no | no | librería Python ✅ |
| NewPipe Extractor | sí | sí (DASH/HLS) | **sí** | no | no | JVM / servicio HTTP |
| YouTube.js | sí | sí (DASH) | **sí** | no | no | Node / npm |
| YoutubeExplode | sí | sí | **sí** | no | no | .NET |
| scdl | sí | sí | **sí** | no | no | Python ✅ |
| ytmusicapi | **no** (catálogo) | — | sí | opcional | no | Python ✅ |
| Invidious | sí (por instancia) | sí | **sí** | no | no | HTTP API ✅ |
| Piped | sí (por instancia) | sí | **sí** | no | no | HTTP API ✅ |
| spotDL | sí | no (descarga) | **no** (yt-dlp) | Spotify (listas) | no | Python ✅ (inútil para nosotros) |
| Spotube | sí | sí | no (usa youtube.js) | Spotify (metadatos) | sí | app / servicio |
| librespot | sí (audio cifrado de cuenta) | sí | **sí** | **Premium** | no | librería C |
| streamrip | sí | no (descarga) | sí | **sí (cuenta)** | no | Python |
| deemix | sí | no | sí | **ARL** | no | Python/Node |
| gamdl | sí | no | sí | **cookies/DRM** | no | Python |
| Amazon-Music-API | no | — | sí | no | no | HTTP ✅ |
| Streamlink | sí (HLS) | sí | sí | no | no | Python ✅ |
| Tidal-Media-Downloader | sí | no | sí | **cuenta** | no | Python/C# |

---

## 4. CLASIFICACIÓN A-F (pueden cumplir varias)

| Proyecto | Categorías | Por qué |
|---|---|---|
| **NewPipe Extractor** | **A** | Implementación propia (Java/Kotlin); resuelve YouTube y SoundCloud sin yt-dlp. |
| **YouTube.js** | **A** | Cliente propio de InnerTube (JS); sin yt-dlp. |
| **YoutubeExplode** | **A** | Propio (.NET); sin yt-dlp. |
| **scdl** | **A** | Propio (Python); solo SoundCloud; sin yt-dlp. |
| **Streamlink** | **A/D** | Resuelve HLS por sus plugins; tubería genérica. No es resolvedor de YouTube-DASH. |
| **Invidious** | **D** (con extractor propio) | Frontend alternativo: depende de una instancia (pública o propia) para dar la URL. |
| **Piped** | **D** | Igual: backend intermedio propio, pero la disponibilidad manda. |
| **Spotube** | **D + E-parcial** | App; el audio lo saca de YouTube con youtube.js (no yt-dlp), los metadatos de Spotify. |
| **spotDL** | **E** | Dependencia declarada de yt-dlp (`pyproject.toml`). **No es alternativa.** |
| **unstream** | **D/F** | No verificado por dentro; patrón típico de wrapper. |
| **librespot** | **B/D** | Cliente de reproducción propio de Spotify, con cuenta Premium. Zona gris. |
| **ytmusicapi** | **C** | Catálogo y letras de YouTube Music; no da audio. |
| **Amazon-Music-API** | **C** | Solo metadatos (lo dice su propio README). |
| **Amazon-Music-MCP** | **C/D, F** | 1 ⭐, experimental; puente MCP para controlar Amazon Music. |
| **streamrip** | **B/D + E-parcial** | Descarga con cuentas (Qobuz/Tidal/Deezer/SoundCloud); mantenimiento parado. |
| **deemix / ReFreezer** | **D + F** | Deezer con credenciales (ARL); ReFreezer parado 18 meses. |
| **gamdl** | **D, fuera de alcance** | Apple Music con credenciales y **DRM**: no entramos ahí. |
| **Tidal-Media-Downloader / tidekeeper** | **B/D + F** | Tidal con cuenta; el primero parado 14 meses. |
| **Grayjay** | **D** | App multi con plugins; no es una librería que podamos llamar. |

---

## 5. MATRIZ DE INDEPENDENCIA RESPECTO A yt-dlp

| Proyecto | Depende de yt-dlp | Usa otro extractor | Implementación propia | Da audio reproducible | Streaming | Credenciales | Sin GUI | Integrable | Mantenido |
|---|---|---|---|---|---|---|---|---|---|
| NewPipe Extractor | **no** | no | **sí** | sí | sí | no | sí | JVM/servicio | **sí** |
| YouTube.js | **no** | no | **sí** | sí | sí | no | sí | Node | **sí** |
| YoutubeExplode | **no** | no | **sí** | sí | sí | no | sí | .NET | **sí** |
| scdl | **no** | no | **sí** | sí (SoundCloud) | sí | no | sí | Python | **sí** |
| Invidious | **no** | no | **sí** | sí (vía HTTP) | sí | no | sí | HTTP | **sí** |
| Piped | **no** | no | **sí** | sí (vía HTTP) | sí | no | sí | HTTP | **sí** |
| yt-dlp | — | — | **sí** | sí | sí | no | sí | Python | **sí** |
| spotDL | **SÍ** | — | no | sí | no | Spotify | sí | Python | **sí** |
| Spotube | no (youtube.js) | youtube.js | no | sí | sí | Spotify | no | app | **sí** |
| streamrip | no | varios | no | sí | no | **sí** | sí | Python | **parado** |
| deemix | no | — | no | sí | no | **ARL** | sí | Python | revivido |
| gamdl | no | — | no | sí | no | **DRM** | sí | Python | **sí** |
| Tidal-Media-Downloader | no | — | no | sí | no | **sí** | sí | Python | **parado** |
| Amazon-Music-API | no | — | no | **no (solo catálogo)** | — | no | sí | HTTP | medio |

**Puntos únicos de fallo que se repiten (importante):**

1. **JavaScript runtime.** yt-dlp ya necesita `yt-dlp-ejs` + deno/node/quickjs
   para YouTube completo, y YouTube.js es Node. Nuestro contenedor es
   Python puro: **el día que toque, hará falta Node (o deno) en la imagen**.
   Añadirlo beneficia a los dos.
2. **JVM.** NewPipe Extractor es Java: alternativa excelente pero exige Java en
   la imagen (peso y mantenimiento) o un servicio aparte.
3. **Instancias.** Invidious y Piped no se «integran»: se **consultan**. Una
   instancia pública puede caer o bloquearnos; la estable sería propia (más
   mantenimiento).
4. **Cuentas.** librespot/streamrip/deemix/gamdl/Tidal piden credenciales de
   servicio: para un proyecto familiar privado eso es un riesgo legal y de
   custodia que no recomiendo.
5. **IP de centro de datos.** OuiHeberg está estrangulada por YouTube: **cualquier
   motor deYouTube se puede ver estrangulado aquí**, igual que yt-dlp. No es un
   problema de herramienta, es de red (por eso la audición de 30 s y archive.org
   mandan cuando pasa).

---

## 6. STREAMING, DESCARGA y REPRODUCCIÓN

- SoundDS reproduce con `<audio>` por nuestro `/api/audio-remoto` con rangos:
  necesitamos **URL directa reproducible + rangos**. yt-dlp, NewPipe, YouTube.js,
  YoutubeExplode, Invidious, Piped, scdl y Streamlink encajan.
- Los que **descargan el fichero entero** (spotDL, streamrip, deemix, gamdl,
  Tidal-Media-Downloader) no encajan en el flujo actual sin cambiar el
  reproductor: descargar canción a canción llenaría el disco del servidor (y
  Albert ya descartó guardar audio en el servidor).

## 7. AUTENTICACIÓN Y SUSCRIPCIÓN (resumen)

- **Sin credenciales:** yt-dlp, NewPipe Extractor, YouTube.js, YoutubeExplode,
  scdl, ytmusicapi (para buscar), Invidious, Piped, Amazon-Music-API.
- **Con cuenta/suscripción:** librespot (Premium), streamrip, deemix, gamdl,
  Tidal-Media-Downloader, tidekeeper, Spotube (Spotify).
- **Con DRM:** gamdl (Apple Music). **Fuera de alcance por decisión propia**: no
  implementamos mecanismos para eludir DRM ni paywalls.

## 8. MANTENIMIENTO (actividad real, no la que dice el README)

| Estado | Proyectos |
|---|---|
| Muy activo (push en las últimas 48 h) | yt-dlp, YouTube.js, YoutubeExplode, NewPipe Extractor, Invidious, Piped, NewPipe, Streamlink, scdl, Grayjay |
| Activo (últimas semanas) | ytmusicapi, librespot, spotDL, Spotube, gamdl, deemix, tidekeeper, Amazon-Music-MCP |
| Parado (riesgo) | **streamrip** (ago 2026), **ReFreezer** (jun 2025), **Tidal-Media-Downloader** (oct 2025), Amazon-Music-API (mar 2026), unstream (sin verificar) |

## 9. DIFICULTAD DE INTEGRACIÓN EN SOUNDDS (contendor Python, disco justo)

| Proyecto | Dificultad | Qué haría falta | Nota |
|---|---|---|---|
| **scdl** | **baja** | `pip install scdl` o vendorizarlo (puro Python) | Solo SoundCloud. Cabría como respaldo 1 real de nuestro `scsearch`. |
| **ytmusicapi** | **baja** | pip, sin credenciales para buscar | Catálogo YouTube Music (y letras) para la ficha. |
| **Invidious / Piped** | **baja-media** | cliente HTTP a una instancia | Sin instalación nativa. La estabilidad depende de la instancia. |
| **YouTube.js** | **media** | Node en la imagen + un puente JS↔Python | Y yt-dlp también gana con Node (`ejs`). |
| **NewPipe Extractor** | **media-alta** | Java en la imagen, o servicio HTTP con Javalin/Spark | Es lo más potente, pero pesa. |
| **YoutubeExplode** | **alta** | .NET en la imagen | Cómodo si algún día hubiera .NET; hoy no. |
| spotDL / Spotube / streamrip / deemix / gamdl / Tidal | **alta o inútil** | cuentas, descargas enteras, DRM | No encajan con el reproductor actual. |

## 10. ALTERNATIVAS RECOMENDADAS POR PLATAFORMA (para SoundDS)

| Plataforma | Recomendación | Por qué |
|---|---|---|
| **YouTube** | yt-dlp (hoy) → **NewPipe Extractor** o **YouTube.js** → Invidious/Piped (instancia propia si se quiere) → audición 30 s | Son los únicos motores independientes y vivos. |
| **YouTube Music** | **ytmusicapi** para **catálogo** (búsqueda, carátulas, letras); el audio seguiría viniendo de YouTube | No resuelve audio, pero mejora la búsqueda. |
| **SoundCloud** | yt-dlp `scsearch` (hoy) → **scdl** (Python puro) → NewPipe Extractor | scdl es la integración más barata y es independiente. |
| **Deezer / iTunes** | APIs públicas: catálogo + audición de 30 s (como ahora) | Sin clave, sin cuenta, estable. |
| **archive.org** | Búsqueda y audio completo legal | Ya integrado; subiría de peso si yt-dlp fallara. |
| **Spotify / Tidal / Qobuz / Amazon / Apple** | **Solo catálogo/enlaces** (ya se leen enlaces de Spotify y Deezer para importar listas) | El audio pide cuenta/DRM; no lo hacemos. |

## 11. ARQUITECTURA DE RESPALDO PROPUESTA

Hoy: `YouTube (5 clientes) → SoundCloud → archive.org → 30 s`. Propuesta, en
este orden y **comprobando disponibilidad antes de prometer**:

```
YouTube   : yt-dlp (android→web→tv→mweb→normal)
            → YouTube.js (Node)  [si se añade Node]
            → NewPipe Extractor (JVM)  [si se añade Java]
            → Invidious/Piped (instancia propia o pública con healthcheck)
SoundCloud: yt-dlp scsearch
            → scdl (Python puro)          ← respaldo real e independiente
Deezer/iT. : catálogo + audición de 30 s  (ya existe)
archive.org: audio completo legal          (ya existe)
Catálogo  : MusicBrainz + ytmusicapi + Deezer + iTunes (metadatos y carátulas)
```

Reglas que propongo mantener:
- **Un motor = un adaptador** con el mismo contrato de salida
  (`{ok, tipo, url, mime, …}`) para poder sustituirlos sin tocar el reproductor.
- **Medir la velocidad** antes de entregar (ya lo hacemos: 150 KB/s) y saltar al
  siguiente eslabón sin que nadie se entere.
- **Salud de motores** en el panel: igual que hoy avisa de yt-dlp, que avise de
  cada motor (versión, últimos fallos).
- **Nada de credenciales de servicio** guardadas en el servidor.

## 12. RIESGOS Y LÍMITES (honestos)

1. **No hay magia:** si YouTube estrangula nuestra IP, la estrangula para
   todos los motores. La mejora real de un motor alternativo es *supervivencia
   ante cambios de YouTube*, no *más velocidad*.
2. **yt-dlp se rompe igual** (cambios de YouTube cada pocas semanas); los
   alternativos también. Por eso el respaldo importa más que el motor.
3. **Node/Java en la imagen** = cambio de despliegue: toca reconstruir el
   contenedor y reinstalar SkateDS igual. Es la barrera más alta de todas.
4. **Invidious/Piped** dependen de instancias ajenas: pueden caer sin avisar.
5. **streamrip/deemix/gamdl/Tidal** piden cuentas y varios descargan el fichero
   entero: no encajan (y el DRM de Apple no lo tocamos).
6. **spotDL** es yt-dlp disfrazado: tenerlo no reduciría el riesgo.
7. **No se ha probado reproducción real** de ningún candidato: la fase siguiente
   debería ser un piloto (5 canciones por motor, en local, sin tocar
   producción).

## 13. RANKING FINAL DE CANDIDATOS

| # | Candidato | Para qué | Independiente | Coste de integración | Veredicto |
|---|---|---|---|---|---|
| 1 | **NewPipe Extractor** | YouTube + SoundCloud completos | **sí** | medio-alto (JVM) | el mejor respaldo de audio si se acepta Java |
| 2 | **YouTube.js** | YouTube completo | **sí** | medio (Node) | excelente; y de paso yt-dlp gana con Node |
| 3 | **scdl** | SoundCloud completo | **sí** | **bajo** (Python puro) | el más barato: ponible ya |
| 4 | **Invidious / Piped** | YouTube vía HTTP | **sí** | bajo-medio | sin instalar nada, pero depende de instancias |
| 5 | **ytmusicapi** | catálogo YouTube Music | sí | bajo | solo metadatos (y letras) |
| 6 | **YoutubeExplode** | YouTube | **sí** | alto (.NET) | solo si algún día hay .NET |
| 7 | Streamlink | HLS genérico | sí | bajo | para m3u8 que hoy apartamos |
| — | spotDL, Spotube, streamrip, deemix, gamdl, Tidal-*, Grayjay, unstream | — | no / cuentas / DRM / app | — | **descartados** para el Flujo actual |

## 14. ENLACES CONSULTADOS

- yt-dlp — https://github.com/yt-dlp/yt-dlp
- NewPipe Extractor — https://github.com/TeamNewPipe/NewPipeExtractor
- YouTube.js — https://github.com/LuanRT/YouTube.js
- YoutubeExplode — https://github.com/Tyrrrz/YoutubeExplode
- ytmusicapi — https://github.com/sigma67/ytmusicapi
- pytubefix — https://github.com/JuanBindez/pytubefix
- Invidious — https://github.com/iv-org/invidious
- Piped — https://github.com/TeamPiped/Piped
- NewPipe — https://github.com/teamnewpipe/newpipe
- librespot — https://github.com/librespot-org/librespot
- spotDL — https://github.com/spotDL/spotify-downloader
- Spotube — https://github.com/team-spotube/spotube
- streamrip — https://github.com/nathom/streamrip
- deemix — https://github.com/bambanah/deemix
- ReFreezer — https://github.com/DJDoubleD/refreezer
- gamdl — https://github.com/glomatico/gamdl
- Amazon Music API — https://github.com/notdeltaxd/Amazon-Music-API
- Amazon Music MCP — https://github.com/ShadowsDistant/Amazon-Music-MCP
- scdl — https://github.com/scdl-org/scdl
- Streamlink — https://github.com/streamlink/streamlink
- Tidal-Media-Downloader — https://github.com/yaronzz/Tidal-Media-Downloader
- tidekeeper — https://github.com/OpenNerdz/tidekeeper
- Grayjay Desktop — https://github.com/futo-org/Grayjay.Desktop
- unstream — https://github.com/amiralibg/unstream
- Dependencia de yt-dlp en spotDL (evidencia):
  https://github.com/spotDL/spotify-downloader/blob/master/pyproject.toml

---

*Informe de investigación. No se ha modificado ni una línea de SoundDS.*