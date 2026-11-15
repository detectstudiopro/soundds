# SoundDS — investigación de proyectos open source y propuesta de funciones

Fecha: 15/11/2026 · Misón: investigación, rediseño y evolución funcional
Método: Replica (fuentes públicas: documentación propia, demo público, API de
GitHub) + verificación real de endpoints. **Ningún proyecto se ha copiado:
solo se han comprobado licencias, arquitectura y funciones.**

---

## 1. Proyectos verificados (API de GitHub, 15/11/2026)

| Proyecto | ★ | Licencia | Tecnología | Actividad | Qué es |
|---|---:|---|---|---|---|
| **koel/koel** | 17.351 | MIT | Laravel + Vue | muy activa (hoy) | servidor de streaming personal |
| **navidrome/navidrome** | 24.761 | GPL-3.0 | Go | muy activa (hoy) | servidor + UI web + API Subsonic |
| **rootscripts/riff** (antes Sonixd/jeffvli) | 914 | MIT | Electron + JS + WebGL | activa (hoy) | reproductores de escritorio con fuentes YouTube Music / SoundCloud |
| **jeffvli/sonixd** → feishin | 10.426 | GPL-3.0 | TypeScript | activa (hoy) | cliente de escritorio moderno para Navidrome/Jellyfin |
| **xlollx/Trackhop** | 233 | AGPL-3.0 | Kotlin | activa (hoy) | sincronizador de listas entre servicios |
| **xlollx/Trackhop-Bridge** | 2 | AGPL-3.0 | Kotlin | activa | plugin: YouTube Music, Amazon, Spotify, Apple Music |
| **blackcandy-org/blackcandy** | 4.435 | MIT | Ruby | activa (oct 2026) | servidor de streaming |
| **mopidy/mopidy** | 8.612 | Apache-2.0 | Python | activa (nov 2026) | servidor de música extensible |
| **ampache/ampache** | 3.850 | AGPL-3.0 | PHP | activa (nov 2026) | servidor web de audio/vídeo |
| **IrosTheBeggar/mStream** | 2.433 | GPL-3.0 | JavaScript | activa (nov 2026) | servidor de streaming sencillo |
| **clangen/musikcube** | 4.864 | BSD-3 | C++ | activa (mar 2026) | reproductor nativo multiplataforma |
| **supersonic-app/supersonic** | 2.427 | GPL-3.0 | Go | activa (nov 2026) | cliente de escritorio Subsonic |
| **rekkyrosso/ampcast** | 395 | GPL-3.0 | TypeScript | activa (hoy) | reproductor estilo Winamp (PWA) |
| **jellyfin/jellyfin** | 59.404 | GPL-2.0 | C# | muy activa | sistema multimedia libre |
| **beetbox/beets** | 15.941 | MIT | Python | muy activa | gestor de biblioteca + etiquetado MusicBrainz |
| **libretime/libretime** | 939 | AGPL-3.0 | PHP | activa (nov 2026) | automatización de radio |

### Proyectos que nombraste y **no** he podido verificar

| Nombre | Resultado de la búsqueda |
|---|---|
| **MusicSeeker** | Solo repositorios de 0 ★ abandonados (buscadores de Spotify de práctica). **No existe un proyecto con entidad.** |
| **Butler** | Solo un bot de Discord y un reproductor C# de 2018. **No existe un proyecto musical con entidad.** |
| **Lumen** | Ninguno con entidad (proyectos de 2-3 ★, ninguno mantenido). |
| **Elysium** | Ningún repositorio encontrado. |
| **RiffPlayer** | No existe con ese nombre. El proyecto real es **Riff** (914 ★, MIT), que sí encaja con lo que buscabas. |
| **Playlist Converter** | Existen scripts sueltos (MIT, ≤62 ★), no un producto. Trackhop cubre esa necesidad de verdad. |

**Recomendación honesta:** para las funciones que pedías con esos nombres, las
referencias reales y mantenidas son **Riff, Navidrome, Koel, Trackhop y
Feishin/Sonixd**.

---

## 2. Lo que se puede aprovechar de cada uno (a coste cero)

### Navidrome — el modelo de servidor familiar
- **Multi-usuario con contadores, listas y favoritos propios** (aislados).
- **Get/Save Play Queue**: la cola se guarda y se recupera en otro dispositivo
  (Subsonic). Es la referencia exacta de nuestro "seguid escuchando".
- **Transcoding al vuelo** por usuario/reproductor (Opus): ahorra datos en el
  móvil sin que el usuario haga nada.
- **Listas .m3u con autoimportación y sincronización** + **listas inteligentes**.
- **Servidores de imágenes (Last.fm/Deezer)** y letras desde etiquetas o ficheros.
- **Radio por internet**, modo jukebox, compartir enlaces, traducido a 34 idiomas.
- UI web con Material UI + React-Admin.

### Koel — el modelo de biblioteca y listas
- Listas **normales e inteligentes** (reglas tipo iTunes).
- Integraciones Last.fm / Spotify / MusicBrainz, scrobbling, podcasts, radio.
- App móvil oficial (koel/player) con las limitaciones del navegador resueltas.
- Diseño de biblioteca por artistas/álbumes/canciones muy cuidado.

### Riff — el modelo de reproductor moderno
- **1-Click playlist migration: importa y resuelve listas públicas de Spotify,
  Apple Music, Deezer, YouTube Music y SoundCloud.** Justo lo que pide la Fase 3.
- **Material Design 3 con color dinámico extraído de la carátula** (el tema se
  genera solo de cada disco).
- Visualizadores WebGL, "squiggly progress scrubber", karaoke sincronizado.
- EQ de 10 bandas, DSP (velocidad, tono, reverb), reproducción local sin pérdida.
- **Todo en local, sin cuenta ni telemetría.**

### Trackhop — el modelo de importación honesta
- Sincroniza listas entre 15 servicios **y ficheros** (CSV, TSV, M3U, iTunes XML,
  JSON, texto pegado) como puente universal.
- **Las versiones de tienda usan SOLO APIs oficiales**; lo demás va en un plugin
  aparte (Bridge). Es la distinción correcta entre vía oficial y vía alternativa.
- Se ejecuta en el dispositivo: **ningún token sale del móvil**.

### Feishin/Sonixd, Supersonic, Ampcast, mStream, musikcube, Beets, LibreTime
- **Feishin/Sonixd**: UX de escritorio de referencia (arrastrar y soltar en la
  cola, multiselección, temas, teclas multimedia).
- **Ampcast**: Winamp moderno en PWA, visualizadores, gapless, ReplayGain.
- **Beets**: la referencia para **metadatos y carátulas desde MusicBrainz**.
- **LibreTime/mStream/musikcube**: radio, servidores ligeros, reproducción nativa.

---

## 3. Fuentes verificadas para importar listas (Fase 3)

| Fuente | ¿Funciona hoy? | Coste | Qué da |
|---|---|---|---|
| **Deezer API** (`/search/playlist`, `/playlist/{id}`) | ✅ **verificado**: listas públicas con título, artista, álbum, duración y portada | 0 €, sin clave | importar listas públicas por buscador o por enlace |
| **Deezer `/chart`** | ✅ **verificado**: top 10 con artista y duración | 0 €, sin clave | el ranking real del día |
| **Ficheros M3U / CSV / JSON / texto pegado** | ✅ (local, siempre) | 0 € | importación universal sin depender de ninguna plataforma |
| **YouTube (oEmbed)** | ✅ verificado para identificar un enlace | 0 € | identificación; listas completas necesitan clave de API |
| **YouTube Music / Spotify / Apple Music** | APIs oficiales existen, pero **necesitan cuenta de desarrollador y OAuth** | 0 € si se registra, con cuota | vía oficial cuando el propietario las autorice |

**Diseño propuesto (común a todas):** un "importador" con proveedores
registrados (`motor/importar.py`): `fichero`, `deezer`, `texto`. Cada proveedor
devuelve una lista de canciones CRUDAS (título, artista, duración, origen);
luego SoundDS **identifica cada una con sus propias fuentes** (Deezer/iTunes/
MusicBrainz/YouTube) y guarda la ficha con la referencia. **El audio nunca se
copia de la plataforma de origen**: se resuelve con nuestras fuentes.

---

## 4. LISTADO DE FUNCIONES PARA DECIDIR

Mi recomendación y el coste de cada una. Marca **SÍ / NO / MATICES**.

| # | Función | Qué hace | Referencia | Coste | Mi recomendación |
|---|---|---|---|---|---|
| 1 | **Siguiente canción visible** | En el reproductor se ve qué sonará después y se accede a la cola | Navidrome (play queue), Sonixd | 0 € | **SÍ** (ya casi hecho) |
| 2 | **Cola editable** | Ver, reordenar, quitar y añadir; sobrevive al navegar | Navidrome, Feishin | 0 € | **SÍ** |
| 3 | **Muestra de 10 segundos** | Oír 10 s de cada canción para comprobar coincidencias | — (nuestro) | 0 € | **SÍ con matices**: donde la fuente no permite avance fino, se oye el inicio |
| 4 | **Aleatorio de lo ya escuchado** | Cola aleatoria solo con canciones que esta cuenta ha escuchado | Navidrome (Top/Most Played) | 0 € | **SÍ** |
| 5 | **Historial de reproducciones** | Últimas canciones con fecha, hora y tiempo escuchado, por usuario | Navidrome (play counts) | 0 € | **SÍ** |
| 6 | **Más escuchadas / estadísticas** | Ranking personal por reproducciones reales (criterio documentado) | Navidrome, Koel | 0 € | **SÍ** |
| 7 | **Top 10 externo** | Las 10 más populares de Deezer (verificado) con fecha visible | Deezer `/chart` | 0 € | **SÍ con matices**: solo Deezer (YouTube/Spotify no dan ranking sin credenciales) |
| 8 | **Importar listas (Deezer + ficheros)** | Pegar un enlace de lista de Deezer o subir M3U/CSV/JSON; cada canción se identifica con nuestras fuentes | Trackhop, Riff | 0 € | **SÍ** |
| 9 | **Importar de Spotify/YouTube Music/Apple Music** | Igual, pero vía API oficial con cuenta de desarrollador | Trackhop, Riff | 0 € + registro | **MATICES**: hace falta que autorices el registro de las claves |
| 10 | **Modo carrusel** | La biblioteca en carrusel horizontal (tipo Spotify) con portadas grandes | Koel, Riff | 0 € | **SÍ** (es lo que pediste y es barato) |
| 11 | **Color dinámico por carátula** | El tema de la app cambia con la portada del disco que suena | Riff (Material You) | 0 € | **MATICES**: versión ligera (acento desde la carátula), no tema completo |
| 12 | **Pantalla de artista y de álbum** | Fichas propias con sus canciones, como Spotify | Koel, Navidrome | 0 € | **SÍ** (riqueza de biblioteca) |
| 13 | **Cola multidispositivo** | Empiezas en el móvil, sigues en el ordenador | Navidrome (Get/Save Play Queue) | 0 € | **SÍ** |
| 14 | **Transcoding según la red** | Bajar calidad en datos móviles | Navidrome | 0 € | **MATICES**: depende de que la fuente de audio lo permita |
| 15 | **EQ y DSP (velocidad, tono)** | Ecualizador y efectos en el reproductor | Riff, Ampcast | 0 € | **MATICES**: el EQ simple ya existe; el DSP es añadido |
| 16 | **Visualizador WebGL** | Barras/ondas aceleradas por hardware | Riff | 0 € | **MATICES**: ya hay uno con Web Audio; el WebGL es adornar |
| 17 | **Radio por internet** | Emisoras en la biblioteca | Navidrome, Koel | 0 € | **SÍ** si quieres emisoras |
| 18 | **Scrobbling Last.fm** | Enviar lo que oyes a Last.fm | Navidrome, Koel | 0 € + cuenta | **MATICES**: necesita cuenta de Last.fm |
| 19 | **Metadatos/carátulas desde MusicBrainz** | Completar fichas automáticamente | Beets, Navidrome | 0 € | **SÍ** |
| 20 | **Listas inteligentes** | Listas con reglas (p. ej. "artista = X y año > 2000") | Koel, Navidrome | 0 € | **MATICES**: útil pero es más trabajo |

---

## 5. Licencias: qué se puede reutilizar legalmente

| Proyecto | Licencia | ¿Se puede reutilizar código? |
|---|---|---|
| Koel, Riff, Beets, Blackcandy | **MIT** | Sí, con aviso de copyright |
| Mopidy, musikcube | **Apache-2.0 / BSD-3** | Sí, con aviso |
| Navidrome, Trackhop, mStream, Feishin, Supersonic, Ampcast, Ampache, LibreTime, Jellyfin | **GPL/AGPL** | Solo si nuestro proyecto entero adopta esa licencia. **Recomendación: NO reutilizar código; tomar solo ideas y arquitectura.** |

**Decisión de partida:** SoundDS toma **ideas, arquitectura y flujos**, nunca
código, de los proyectos con licencia recíproca (GPL/AGPL). De los MIT se
podrían tomar fragmentos, pero el proyecto ya está escrito y mantenerlo propio
sale mejor.