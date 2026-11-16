# SoundDS — documento principal de estado

## MAPA DE ESTADO (16/11/2026) — versión **0.21.0**

Estados usados: **Pendiente · En investigación · En desarrollo · Implementado ·
Validado localmente · Validado físicamente · Validado en producción**

| Función | Estado |
|---|---|
| Acceso, roles, aislamiento por usuario | Validado localmente |
| Móvil (44 px, notch, sin desbordes) | Validado localmente |
| Vista de escucha (carátula/ecualizador/karaoke) | Validado localmente |
| Buscar → oír al momento (streaming) | Validado localmente |
| Guardar en biblioteca sin audio | Validado localmente |
| Listas privadas y familiares | Validado localmente |
| Añadir a lista desde búsqueda/biblioteca | Validado localmente |
| Historial y estadísticas | Validado localmente |
| «Las 10 de hoy» (Deezer) | Validado localmente |
| Cola editable + siguiente canción | Validado localmente |
| Aleatorio de lo escuchado | Validado localmente |
| Importar listas (Deezer/M3U/texto) + identificar | Validado localmente |
| Sistema de novedades | Validado localmente |
| Carrusel de inicio | Validado localmente |
| Servidor accesible por Wi-Fi + supervisor | Validado localmente |
| **Despliegue en OuiHeberg** | **Preparado (Etapa 1). Falta autorización** |
| Despliegue validado en producción | Pendiente |
| Rediseño visual completo | Pendiente |
| Color dinámico | Pendiente |
| Muestra de 10 segundos | Pendiente |
| Velocidad y tono | Pendiente |
| Fichas de artista y álbum | Pendiente |
| Cola multidispositivo | Pendiente |
| Listas inteligentes | Pendiente |
| Radio por internet | Pendiente |
| Last.fm | Pendiente (necesita cuenta) |
| MusicBrainz (carátulas/metadatos) | Pendiente |
| Importar Spotify/YouTube Music/Apple Music | Pendiente (necesita registro de desarrollador) |
| Transcoding según red | Pendiente |
| WebGL (visualizador) | Pendiente |
| Audio con pantalla bloqueada (§6) y AirPlay (§7) | Pendiente |
| Pruebas físicas iPhone/Android | Pendiente |


> Plataforma musical familiar PRIVADA y no comercial. Objetivo de coste
> adicional: **0 €**.
>
> **La distinción fundamental del proyecto:** BUSCAR, REPRODUCIR, GUARDAR EN
> BIBLIOTECA y DESCARGAR son operaciones **independientes**. Ninguna implica
> a las demás. Este documento dice, en cada momento, qué está hecho de verdad
> y qué no.

| | |
|---|---|
| **Versión local** | 0.21.0 (`version.txt`) |
| **Repositorio** | propio (`git` en `soundds/`), `datos/` nunca versionado |
| **Estado** | arrancado en `http://127.0.0.1:8901` para desarrollo |
| **Coste generado** | 0 € (todas las fuentes son gratuitas y sin clave) |

---

## 1. Condición previa: LibraryDS — COMPROBADA (15/11/2026)

Antes de iniciar la fase técnica de SoundDS se comprobó el estado real de
LibraryDS, que es la condición que ponía el encargo:

| Comprobación | Resultado |
|---|---|
| Misión actual de LibraryDS | **entregada**: versión local **3.18.1** con registro en `CHANGELOG.md` (No AI Slop en Escritor, importación de hojas CSV/XLSX/ODS, catálogo de modelos NVIDIA, servicios heredados de DetectStudio) |
| Producción (OuiHeberg #75382) | **viva y en 3.18.1**: `https://libraryds.duckdns.org/health` → `{"status":"ok","version":"3.18.1"}`, `/` → 200, cabeceras de seguridad correctas, **3 lecturas seguidas iguales** |
| Interferencias | **ninguna**: solo comprobaciones de lectura (GET). No se modificó ni reinició nada |
| Incidencia encontrada (de documentación) | `CHANGELOG.md` de LibraryDS decía «producción NO modificada (v3.15.5)»; **la realidad comprobada es 3.18.1**. Queda anotada como discrepancia documental, no de código |

SkateDS: **no tocado** (solo inspección de lectura de su motor musical).

---

## 2. Arquitectura

```
soundds/
├── servidor.py          API + servidor estático (Python estándar, sin dependencias)
├── motor/fuentes.py     MOTOR MUSICAL: buscar, identificar, resolver fuentes
├── js/app.js            cliente (módulo ES): vistas, reproductor, búsqueda, offline
├── js/i18n.js           Español y Català
├── lab/SoundDSPlayer.js reproductor validado del laboratorio (NO se reescribe)
├── css/                 identidad visual propia (turquesa sobre negro)
├── sw.js                service worker: red primero HTML, caché estáticos,
│                        nunca /api ni /datos ni /musica
├── tests/               51 pruebas automáticas (Python estándar) + motor simulado
├── datos/               NUNCA se sirve por HTTP ni se versiona:
│   ├── usuarios.json, sesiones (SQLite), recuperaciones.json, config.json
│   ├── letras/          .lrc de cada canción (local primero, internet si se permite)
│   └── musica/          la música que sube la familia + sus carátulas
└── version.txt          UNA fuente de verdad para la versión
```

### Separación de responsabilidades (lo que pide el encargo)

| Operación | Quién | Dónde está | Qué NO hace |
|---|---|---|---|
| **BUSCAR** | `motor/fuentes.py` + `/api/buscar` | servidor | no reproduce, no guarda |
| **REPRODUCIR** | cliente + `/api/resolver` + `/api/audio-remoto` | servidor | no guarda, no descarga al dispositivo |
| **GUARDAR** | `/api/guardar` | base de datos | **no guarda audio**, solo la ficha y la referencia |
| **DESCARGAR** | *(pendiente, fase D)* | dispositivo del usuario | no toca la biblioteca del servidor |

---

## 3. Fuentes musicales (comprobadas, no supuestas)

| Fuente | Identificación | Metadatos | Audio | ¿Comprobado hoy? |
|---|---|---|---|---|
| **YouTube** (+SoundCloud y compatibles vía yt-dlp) | ✅ | ✅ | **completo** | ✅ búsqueda real, resolución real, reproducción real de 242 s |
| **Deezer** | ✅ | ✅ | audición 30 s | ✅ API real respondida |
| **iTunes** | ✅ | ✅ | audición 30 s | ✅ API real respondida |
| **MusicBrainz** | ✅ | ✅ | — | ✅ |
| **Internet Archive** | ✅ | ✅ | completo y legal | ✅ API respondida (catálogo libre) |
| **local** (`datos/musica`) | — | ✅ | completo | ✅ subida, detección y borrado probados |

Decisión del propietario registrada: SoundDS es privada, no comercial y
funciona como laboratorio propio, por lo que se usan las fuentes potentes
(YouTube incluido) además de las estrictamente libres.

**Lo que NO se hace:** no se elude ningún DRM ni ninguna restricción técnica de
las plataformas que la impongan. Si una fuente deja de permitir la
reproducción, la ficha guardada sigue en la biblioteca y SoundDS lo dice, en
lugar de fingir que suena.

---

## 4. Lo que funciona HOY (con pruebas reales)

- Acceso con usuario y contraseña (PBKDF2 200 000 iteraciones, sal por
  usuario, cookie httpOnly 30 días), registro, recuperación por código de un
  solo uso, cambio de contraseña, Español/Català en toda la interfaz.
- Panel Admin: usuarios (crear, bloquear, rol), correo SMTP, aspecto,
  sistema (versión, interruptor de letras, resiembra, correo de prueba),
  **música** (subir ficheros con portada, detectar copiados a mano, metadatos,
  borrar).
- Reproductor persistente con la máquina de estados validada del laboratorio:
  play/pausa, anterior/siguiente, aleatorio, repetición, barra buscable,
  cola, portada de reserva, MediaSession (pantalla de bloqueo).
- Vista de escucha: carátula, ecualizador real (Web Audio) y karaoke; las
  pestañas se mantienen **y** se cambia tocando la carátula o el ecualizador.
- Letras: primero la del equipo (`datos/letras`), y si no está se busca una
  vez en lrclib.net por título, artista y duración si el administrador lo
  permite; se guarda. Los tres temas de prueba se avisan como ejemplo.
- «Seguid escuchando»: progreso guardado y reanudado.
- Móvil: 44 px en todo lo táctil (87 elementos medidos, 0 por debajo), zonas
  seguras del iPhone, sin zoom al escribir, sin desbordes horizontales.
- Buscador con resultados de casa y de internet, con su origen; oír al
  momento sin guardar; guardar sin descargar.

---

## 5. Pendiente, por fases

| Fase | Qué falta | Estado |
|---|---|---|
| **D — Listas** | ~~listas privadas y familiares~~ **HECHO** (API + interfaz, 55/56→57/57) | ✅ 0.9.0 |
| **D — Descargas offline** | ~~botón «Usar en modo offline», apartado Descargas, espacio, borrado~~ **HECHO** (IndexedDB propia, verificado con 3,7 MB de canción real) | ✅ 0.15.0 |
| **D — Ficha de canción** | pantalla de detalle con metadatos, fuentes y acciones | pendiente |
| **B — Biblioteca** | editar metadatos de una ficha desde la interfaz, volver a resolver cuando la referencia caduca | parcial (Admin ya puede editar/borrar canciones subidas) |
| **C — Reproductor** | volumen, cola editable desde la interfaz | parcial |
| **Admin** | ~~editar correo/rol, restablecer clave, eliminar cuenta~~ **HECHO** | ✅ 0.15.0 |
| **E — Letras** | ~~pantalla para pegar la letra~~ **HECHO** (ventana «Poner la letra» con LRC) | ✅ 0.15.0 |
| **E — Estabilización** | pruebas físicas en iPhone/Android, instalación PWA, incidencias §6 (contexto de audio al bloquear) y §7 (AirPlay) | pendiente |
| **Despliegue** | OuiHeberg: **sin desplegar nada sin autorización expresa** | preparando |

---

## 5bis. Cómo acceder desde el móvil (misma Wi-Fi)

El servidor escucha en **0.0.0.0:8901** (todas las redes) desde la versión
0.18.1, así que cualquier aparato de la casa puede entrar con:

    http://192.168.0.17:8901/

(La IP local del Mac se comprueba con `ipconfig getifaddr en0`; si cambia, hay
que usar la nueva. Para volver a escuchar solo en el Mac: `SOUNDDS_HOST=127.0.0.1`.)

Comprobado el 15/11/2026: la página carga, el inicio de sesión funciona, la
sesión se mantiene al recargar y la API responde igual que por localhost.

**Aviso de seguridad:** 0.0.0.0 deja SoundDS abierto a toda la red local. La
app sigue pidiendo usuario y contraseña por cada cuenta, pero cualquiera en el
mismo Wi-Fi puede intentar entrar. Para producción debería ir detrás de HTTPS.

## 5ter. Usuario temporal de pruebas (Fase 8)

Creado el 15/11/2026: **usuario `pruebas-movil`**, rol administrador,
**clave inicial `ZrF4bDGtvXFGaA`** (se muestra una sola vez; si se pierde, se
genera otra desde Admin → Usuarios → 🔑).

- Es **independiente** de `admin`: al borrarlo no se toca la cuenta real.
- Sirve para las pruebas físicas desde iPhone y Android en la Wi-Fi de casa.
- **Para eliminarlo al terminar:** Admin → Usuarios → 🗑 (se lleva sus
  favoritos, historial y listas; la biblioteca central no se toca), o:

      curl -b <cookie de admin> -X POST -H 'Content-Type: application/json' \
        -d '{"usuario":"pruebas-movil"}' \
        http://127.0.0.1:8901/api/admin/usuario-borrar

## 5cuater. COLA DE TRABAJO (bugs y mejoras pendientes)

| # | Informe del usuario | Estado |
|---|---|---|
| 1 | «Busco una canción, la reproduzco (carátula correcta). Busco una segunda y sigue apareciendo la carátula de la anterior.» | **En curso.** No se ha podido reproducir en el navegador integrado (probado con dos búsquedas reales y la portada cambia). Causa más probable: la imagen anterior sigue visible mientras carga la nueva (red lenta o carátula ausente). **Arreglo aplicado:** se quita la portada anterior antes de poner la nueva (reproductor y vista de escucha). Falta que el usuario lo confirme. |
| 2 | «En karaoke, al pulsar otra vez para volver a carátula, la canción salta a la línea que pulse. Quiero las dos cosas: que el texto siga saltando, pero poder cambiar de vista pulsando.» | **CORREGIDO** (pulsar una línea salta; pulsar el fondo del karaoke cambia de vista) |
| 3 | «Cierro sesión y continúa sonando un rato la canción que estaba escuchando.» | **CORREGIDO** (al salir se guarda el punto, se pausa el reproductor y se corta el audio) |
| 4 | «Recuerda la vista carrusel.» | **HECHA** en 0.19.0: el Inicio se muestra en carruseles horizontales (Segid escuchando / Tu biblioteca / Favoritos) con «Ver todo» al final de cada franja | **Diseño acordado, pendiente de implementar:** en karaoke, pulsar una **línea de letra** salta a ese momento (se mantiene) y pulsar **fuera del texto** (el fondo del panel) cambia de vista. Las pestañas de arriba siguen funcionando igual. |

## 6. Pruebas y cómo se comprueba

```
python3 tests/test_servidor.py          # 57 pruebas, ~20 s, sin red
node --input-type=module --check < js/app.js   # sintaxis de módulo
```

Tipos de prueba incluidos: HTTP de extremo a extremo contra un servidor real
sobre datos temporales; motor **simulado** para las rutas de buscar/resolver/
guardar (la suite no depende de internet); comprobaciones de seguridad
(`/datos` nunca se sirve, tampoco con rutas disfrazadas `%2F`; el registro
público no puede darse rol de admin; anti-SSRF en el paso de audio; la clave
SMTP nunca se devuelve); guardar metadatos sin crear ficheros de audio;
duplicados; sesiones caducadas; código de recuperación de un solo uso.

**Regla de este proyecto:** ninguna funcionalidad se declara terminada sin
prueba verificable. Lo que esté solo simulado se dice.

---

## 7. Recuperación y reversión

- `git` dentro de `soundds/`: cada cambio va con commit descriptivo.
- `datos/` NUNCA entra en git (usuarios, sesiones, config, letras, música):
  se respalda aparte.
- Para volver atrás: `git revert`/`checkout` del commit anterior y reiniciar.
- Las copias de SkateDS y LibraryDS no se tocan.

## 8. Incidencias registradas

| Día | Incidencia | Estado |
|---|---|---|
| 15/11 | Declaración duplicada en `js/app.js` dejaba la app entera sin handlers y sin error visible | **corregida** y ahora lo cubre una prueba |
| 15/11 | `/datos` se servía con rutas disfrazadas (`/datos%2Fusuarios.json`) | **corregido** (403 comprobado) |
| 15/11 | El registro público permitía pedir `rol: admin` | **corregido** (fuerza `familiar`) |
| 15/11 | Los corazones de favorito no tenían CSS: botones nativos de 24×22 px | **corregido** |
| 15/11 | El reproductor tapaba la esquina inferior (barra de navegación + safe-area) | **corregido** |
| 15/11 | Una subida rechazada sin leer su cuerpo desincronizaba la conexión HTTP | **corregido** |
| 15/11 | Documentación de LibraryDS desactualizada (producción) | anotada, no modificada |
| 15/11 | El servidor de desarrollo lo mata el sistema de tanto en tanto | se reinicia; sin pérdida de datos (SQLite). Para producción hace falta un supervisor (systemd / panel de OuiHeberg), anotado como pendiente |
| — | Incidencias §6 (contexto de audio al bloquear la pantalla) y §7 (AirPlay) | **sin investigar** |