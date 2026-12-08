# SoundDS — documento principal de estado

> **Este documento es HISTÓRICO** (versión 0.26.2, 25/11/2026). Se queda como
> está porque explica el origen de muchas piezas que siguen vivas.
>
> El estado de HOY está en:
>
> | Documento | Para qué |
> |---|---|
> | `docs/2.2.0-DECISIONES-Y-LECCIONES.md` | Decisiones de arquitectura, reglas y cómo desplegar (versión **2.2.1**, 08/12/2026) |
> | `docs/PROBLEMAS-Y-SOLUCIONES.md` | Cada fallo real, con el síntoma que vio el usuario, la causa y el arreglo |
> | `CHANGELOG.md` | Qué cambió en cada versión |
> | `version.txt` | La versión que se está sirviendo |

## MAPA DE ESTADO (25/11/2026) — versión **0.26.2**

Estados usados: **Pendiente · En investigación · En desarrollo · Implementado ·
Validado localmente · Validado físicamente · Validado en producción**

| Función | Estado |
|---|---|
| Acceso, roles, aislamiento por usuario | Validado localmente + **probado en navegador real (25/11/2026)** |
| **Incidencia de acceso 0.26.1 (retorno mudo al login)** | **Corregida en 0.26.2 y probada (`docs/INCIDENCIA-LOGIN-0.26.2.md`); falta desplegar** |
| **Cierre de sesión revoca el token en el servidor** | **Implementado y probado (0.26.2)** |
| Móvil (44 px, notch, sin desbordes) | Validado localmente |
| Vista de escucha (carátula/ecualizador/karaoke) | Validado localmente |
| Buscar → oír al momento (streaming) | Validado localmente |
| Guardar en biblioteca sin audio | Validado localmente |
| Importar listas: Deezer, texto y M3U | Validado localmente (M3U aparcado) |
| **Importador universal: Spotify, YouTube/YouTube Music** | **Implementado y probado automáticamente; falta la prueba física de Albert** |
| **Importador universal: Apple, Amazon, Tidal, SoundCloud, Qobuz** | **Limitación documentada y traducida (no viable sin credenciales de pago)** |
| **Consentimiento activo por omisión al crear la cuenta** | **Implementado y probado (5 pruebas)** |
| Listas privadas y familiares | Validado localmente |
| Añadir a lista desde búsqueda/biblioteca | Validado localmente |
| Historial y estadísticas | Validado localmente |
| «Las 10 de hoy» (Deezer) | Validado localmente |
| Cola editable + siguiente canción | Validado localmente |
| Aleatorio de lo escuchado | Validado localmente |
| Sistema de novedades | Validado localmente |
| Carrusel de inicio | Validado localmente |
| Servidor accesible por Wi-Fi + supervisor | Validado localmente |
| Experience — ambientes, fotos IA y registro de actividad (fase 1) | Implementado en 0.23.0, validado localmente en 0.23.1 |
| **Captura musical general, perfil y recomendación propia (fase 2)** | **Implementado en 0.23.2, validado localmente (6 pruebas nuevas)** |
| **SoundDS Resumen Musical: memoria individual, resúmenes mensual/anual, ADN musical, estadísticas globales (fase 3)** | **Implementado en 0.24.0, validado localmente (10 pruebas nuevas)** |
| **I-3: crear lista desde «Añadir a lista»** | **Verificado y fijado en 0.24.10 (prueba real de flujo + HTTP)** |
| **I-4: karaoke, letra de la canción correcta** | **Corregido en 0.24.10 (12 pruebas con lrclib mockeado)** |
| **Correo simulado, historial, consentimientos, mis datos, token de listas** | **Implementado en 0.24.11 (12 pruebas nuevas)** |
| **Prueba Free de 30 días + ampliación + auditoría** | **Implementado en 0.24.10 (11 pruebas nuevas)** |
| **I-2: importar canciones a mano (tandas, elección, orden) — CORREGIDO** | **Resuelto en 0.24.8, validado localmente (prueba real de flujo)** |
| **Importar listas desde archivo del dispositivo (M3U/M3U8/TXT)** | **Implementado en 0.24.7, validado localmente (21 pruebas nuevas)** |
| **OAuth Google/Microsoft administrable desde el panel** | **Implementado en 0.24.6, validado localmente (8 pruebas nuevas)** |
| **Administración: gráficas de uso y ficha de usuario (frontal)** | **Implementado en 0.24.5, validado localmente (7 pruebas nuevas)** |
| **Fichas de artista y de álbum + navegación + MusicBrainz** | **Implementado y validado localmente (13 pruebas)** |
| **Velocidad, tono y muestras de 10 s + cola reordenable** | **Implementado y validado localmente (18 pruebas de la cola)** |
| **Hitos musicales y calendario musical (tiempo efectivo real)** | **Implementado y validado localmente (18 pruebas)** |
| **Radar musical del usuario (6 ejes explicados, SVG sin bibliotecas)** | **Implementado y validado localmente (17 pruebas)** |
| **Ficha de usuario en Administración (se veía en blanco)** | **Corregido en 0.25.1: `id` duplicado en `index.html`** |
| **Cuentas de Google/Microsoft: no se abren con clave vacía** | **Corregido en 0.25.1 (prueba de regresión de seguridad)** |
| **Diagnóstico de Admin: decía «OK» siempre** | **Corregido en 0.25.1 (rutas reales + comprobación de `ok`)** |
| **`js/i18n.js` en catalán: 6 claves partían el módulo** | **Corregido en 0.25.1: la interfaz se quedaba sin textos** |
| **Despliegue en OuiHeberg** | **Preparado (Etapa 1). Falta autorización** |
| Despliegue validado en producción | Pendiente |
| Rediseño visual completo | En desarrollo (0.25.1: accesibilidad, contraste, radar, carátula, barra) |
| Color dinámico | Pendiente |
| Importación de listas M3U/radio | **Aparcado por decisión de Albert (8 pruebas en rojo, ver `docs/COLA-TRABAJO.md`)** |
| Cola multidispositivo | Pendiente |
| Listas inteligentes | **Implementado en 0.24.14, validado localmente** |
| Radio por internet (de una canción) | **Implementado en 0.24.14, validado localmente** |
| Last.fm | Pendiente (necesita cuenta) |
| MusicBrainz (carátulas y metadatos) | **Implementado y validado localmente (fichas de artista/álbum)** |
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
| **Versión local** | 0.25.0 (`version.txt`) |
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
---

## 9. REGISTRO DE CONTINUIDAD — 18/11/2026, versión **0.22.14**

### Versiones
- **Repositorio local**: 0.22.14 (`soundds/version.txt`).
- **Producción** (OuiHeberg, `https://soundds.duckdns.org`): **0.22.14**,
  comprobado por `/api/estado` y `/api/salud` (`{"ok": true, "bd": "ok"}`).
- **SkateDS**: HTTP 200 tras cada reinicio. **No se ha modificado** en ninguna
  de estas versiones: ni su arranque, ni su puerto (8206), ni sus datos.

### Publicación
- Subida por SFTP a las dos rutas que mira el comando de arranque
  (`/home/container/home/container/soundds-paquete.tar.gz` y
  `/home/container/soundds-paquete.tar.gz`) y reinicio desde el panel.
- **La subida NO se considera hecha hasta comprobar la versión que responde la
  web.** Todas las versiones 0.22.10 → 0.22.14 quedaron así verificadas.
- Copia del paquete anterior en
  `soundds/despliegue/copias-de-seguridad/paquete-anterior-*.tar.gz` antes de
  cada subida (una sola copia, se sustituye en cada despliegue).

### Privacidad — probada EN PRODUCCIÓN con cuentas sintéticas
14 comprobaciones, **14 superadas**: biblioteca, listas (ver y abrir por id),
`lista-compartir`, `lista-anadir`, búsqueda, historial, estadísticas, aleatorio,
letra, resolver, `cancion-quitar` y `biblioteca-ficha`. Las cuentas sintéticas
se borraron al terminar: en producción quedan solo las cuentas reales
(`admin`, `albert`, `didac`, `estela`, `gorka`, `alba`).

Además, 92 pruebas automáticas en verde (`tests/test_servidor.py`) incluyendo
una prueba de aislamiento completo entre varios usuarios sintéticos.

### Buscador — batería de 55 consultas
`tests/test_buscador_real.py` (necesita red, se lanza a mano). Cubre: signos de
puntuación (`¿…?`, `AC/DC`, `+`), apóstrofos rectos y tipográficos, números,
palabras cortas, títulos genéricos y larguísimos, homónimos, tildes, `ñ`, `ç`,
`ø`, diéresis, **cirílico, árabe y chino**, versiones live/remix/acoustic,
colaboraciones (`feat.`, `x`), palabras pegadas y separadas, acrónimos y siglas,
espacios dobles y mayúsculas raras. **Todas devuelven canción completa**, y se
comprueba aparte que el primer resultado **se puede resolver** (no solo
encontrarlo).

Cuando la búsqueda de YouTube no contesta, se usa la mejor ficha del catálogo
(Deezer/Apple) para volver a preguntar con el título, «título artista» y
«artista - título»; el orden cambia lo que contesta YouTube. Los fragmentos de
30 s solo aparecen si no existe nada que suene entero.

### Copias de seguridad
- **SkateDS**: conexión con Google Drive recuperada por el usuario
  (187 ficheros, 2 subidos a `drive:mds/skateds`, verificados, temporales
  borrados, correo de confirmación). Copias automáticas reactivadas con cifrado
  y retención de 7 copias. **Intacto: no se ha tocado nada de eso.**
- **SoundDS**: las copias internas de OuiHeberg son del contenedor; SoundDS no
  tiene aún copia externa propia. Pendiente (no bloquea).

### Centro de comunicaciones (Administración)
- Corregido el fallo que hacía inútil el botón «Escribir a los usuarios»: la
  ventana se abría **detrás** del panel de Administración (mismo z-index, Admin
  va después en el HTML).
- Corregido «enviar a uno»: la lista de usuarios solo salía en «varios
  concretos».
- Selector de idioma del correo (castellano / catalán) con **las tres
  plantillas completas en los dos idiomas**.
- `[Nombre del usuario]` se rellena con el nombre real en el servidor, y esos
  envíos van **de uno en uno** (los demás siguen en CCO). Probado con envíos
  reales a direcciones de prueba: individual, colectivo y a uno.

### Pendiente
1. **Controles del iPhone con la pantalla bloqueada**: siguen sin aparecer
   «anterior» y «siguiente» (los de ±10 s sí salen). Hipótesis principal: el
   `artwork` de la sesión multimedia es un **SVG** e iOS no lo carga; la medida
   sería mandar siempre una imagen PNG. **Sin validar en dispositivo físico.**
2. **Carga inicial**: sin diagnosticar.
3. **SoundDS Wrapped**: sin implementar.
4. **Copia externa propia de SoundDS**: sin hacer.
5. **Despliegue automático**: el mecanismo está documentado pero la subida sigue
   haciéndola el usuario (la clave de SFTP no está autorizada para este equipo).

### Bajas y reactivación de los avisos por correo (0.22.19)

- **Token**: uno por cuenta, en la tabla `correo_tokens` (SQLite local, que
  nunca se sirve por HTTP). Se genera con `secrets.token_urlsafe` y se
  compara con `hmac.compare_digest`. No se escribe en los logs.
- **Estado de la baja**: en la ficha del usuario, dentro de `datos/usuarios.json`
  (`correo: {baja, cuando, origen, reactivado}`). Ese fichero no se sobrescribe
  al desplegar, así que la baja sobrevive a todo.
- **Auditoría**: tabla `correo_auditoria` (fecha, usuario, acción, origen,
  administrador). Se guardan las últimas 500.
- **Rutas públicas** (sin sesión):
  - `GET /api/correo/baja?token=…&i=es|ca` → dice si el token vale y si la
    cuenta ya está de baja. No cambia nada.
  - `POST /api/correo/baja` + `confirmar: true` → da de baja.
  - `POST /api/correo/reactivar` + `confirmar: true` → reactiva.
  - Página: `/correo-baja.html` (textos en es/ca según `i`).
- **Rutas de administración** (solo admin):
  - `POST /api/admin/correo-bajas` → lista de excluidos.
  - `POST /api/admin/correo-reactivar` {usuario} → reactiva y lo registra.
- **En los envíos** (`/api/admin/correo-masivo`): se filtra antes del SMTP y
  la respuesta trae `enviados`, `excluidos` (baja), `sinCorreo`, `fallos` y
  `motivos`.

### Despliegue de 0.22.19 verificado (19/11/2026)

- `/api/estado` y `/api/salud` → 0.22.19, base de datos ok.
- `sw.js` → `VERSION = '0.22.19'`; `index.html` sirve `js/app.js?v=0.22.19` (sin
  caché vieja).
- `/correo-baja.html` → 200 con textos en catalán; `/api/correo/baja` con token
  falso responde `token_invalido` (pública y honesta); `/api/admin/*` sin sesión
  rechaza.
- SkateDS → HTTP 200 en skateds.duckdns.org: no se ha tocado.
- Datos de la familia intactos: 5 cuentas, biblioteca OK, ninguna baja activa.
- Subida hecha a mano por SFTP (19 133 337 bytes), reinicio desde el panel.

### Correos y logo (0.22.20, listo para desplegar)

- **Diseño**: dos temas en `_html_aviso(texto, tema)` — `vivo` (fondo oscuro,
  GIF `img/onda-sonido.gif`, botón grande degradado rosa→naranja en
  mayúsculas) y `sereno` (fondo claro, sin animación, sin botón). La plantilla
  decide el tema en `enviar_correo_bcc(…, tema=…, etiqueta=…)`. El HTML se
  genera SIEMPRE del texto plano que se envía y todo va con `html.escape`.
- **Plantillas** (`js/app.js`, `PLANTILLAS_CORREO`, es/ca): novedades (viñetas
  de las novedades de la última versión), errores, reinicios y libre. Los
  `[Hora inicio]`, `[Hora fin]` y `[Zona horaria]` se rellenan desde tres
  campos (`#cm-horas`, solo visibles con «Reinicios programados») y si falta
  alguno se avisa ANTES de enviar.
- **Lista compartida**: el POST de `/api/lista-compartir` calcula los
  `nuevos` (elegidos − anteriores) y `_avisar_lista_compartida` escribe solo
  a esos, en el idioma de cada uno (`pref.idioma`), con token y pie de baja,
  excluyendo bajas y sin-correo. Devuelve `avisados/sinCorreo/excluidos/
  fallos`. En la interfaz ya no se comparte al marcar: botón «Guardar y
  avisar por correo» por lista + aviso al cerrar con cambios sin guardar.
- **Logo nuevo**: fondo verde fuera. Iconos del sistema regenerados con la
  onda de cinco colores sobre fondo oscuro (`img/favicon.png`,
  `icono-192.png`, `icono-512.png`, `icono-maskable.png`); logo animado
  `img/onda-logo.gif` junto al nombre en acceso, cabecera y `correo-baja.html`
  (en caché del `sw.js`); `theme_color` del manifiesto → `#0b0b14`.
  Copias del logo anterior: `despliegue/copias-de-seguridad/img-pre-onda-*`.
- **Pruebas**: 115 en verde (22 en la clase de correos).

### Despliegue de 0.22.20 verificado (19/11/2026)

- Subida manual por SFTP (paquete 19 189 431 bytes + `lanzar.sh` 3 954 bytes;
  copia de 0.22.19 en `backups_soundds/` en el servidor), reinicio del
  contenedor desde el panel.
- `/api/estado` y `/api/salud` → 0.22.20, base de datos ok.
- `sw.js` → `VERSION = '0.22.20'`; `index.html` sirve `js/app.js?v=0.22.20`
  (caché nueva, la vieja se purga sola).
- Logo nuevo en producción: `img/onda-logo.gif` → 200 (38 142 bytes),
  `img/icono-512.png` → 200 (45 599 bytes, el nuevo); se usa en las 3
  referencias de `index.html` y en `correo-baja.html`.
- `manifest.webmanifest` → `theme_color: #0b0b14` (ya sin verde).
- `/correo-baja.html` → 200; `/api/admin/usuarios` sin sesión → 401.
- Datos intactos: 6 cuentas, cero bajas activas. SkateDS → 200 (sin tocar).
- Fallo corregido en `despliegue/subir-por-sftp.sh`: `VERSION_REMOTA` se usaba
  en el lote de lectura antes de crearse y `set -u` abortaba su escritura
  (lote vacío). Ahora se crea primero; la subida de esta vez fue manual.

### Paleta violeta (0.22.21, listo para desplegar)

- El verde se va de la marca: `--acento: #8f74ff` y toda su familia
  (`-osc`, `-claro`, `-oscuro`, `--acento-texto: #17093a`, `--novedad-de`),
  más los fondos de favoritos (`css/soundds.css:191,194`) y el visualizador
  del reproductor (`js/app.js:2679,2680`).
- Carátulas de reserva: `sin-caratula.svg` → violeta `#7c5cff→#1a1033`;
  `caratula-t1.svg` → rosa `#ff5fa8→#331024`.
- Verdes que se quedan (semánticos, no de marca): `lab/index.html` (success)
  y `tests/test_mediasession.html` (`.ok`).
- Contraste del botón comprobado: tinta `#17093a` sobre `#8f74ff` ≈5,4:1 (AA).

**Cola de trabajo abierta**: `docs/COLA-TRABAJO.md` (2 mejoras pendientes:
carátula deformada —falta la captura— y letra karaoke).

### Los cinco avisos de la familia (0.22.22, listo para desplegar)

Producción (0.22.20) reportó cinco cosas con capturas; las cinco están
arregladas y probadas (125 pruebas en verde, 10 nuevas):

1. **«No envía correos»** → la ventana manda el NOMBRE y el servidor solo
   buscaba por id. Ahora se resuelve por nombre o id
   (`/api/admin/correo-masivo`). La prueba `test_enviar_a_uno_por_nombre_termina_llegando`
   lo cubre.
2. **Textos sin idioma** → `app.js` importaba `./i18n.js` SIN versión. Ahora
   los tres imports (`i18n.js`, `offline.js`, `SoundDSPlayer.js`) y el
   precache del `sw.js` llevan `?v=__VERSION__`; `/js/app.js` y
   `/manifest.webmanifest` se sirven por `_servir_con_version`, y `.css`
   entró en la lista `no-cache` de `end_headers`.
3. **Todos los avisos van a TODOS** → regla nueva del dueño: novedades,
   errores, reinicios o un mensaje sin plantilla llegan a todo el mundo con
   correo, sea cual sea su rol; solo quedan fuera quien no tiene correo y
   quien se ha dado de baja (`_quitar_novedades_tecnicas` filtra el
   contenido técnico solo en «Novedades»). Línea de ayuda nueva
   `ayuda.cmFamiliares` bajo `#cm-plantilla`.
4. **Fondo detrás del logo** → el GIF tenía una tarjeta oscura
   (`#151529`/`#0d0c18`): regenerado a negro puro y `mix-blend-mode: screen`
   en `.acceso-logo` y `.cab-logo`.
5. **Icono del móvil** → `favicon`, `apple-touch-icon` y los tres del
   manifiesto llevan `?v=__VERSION__`: URL nueva en cada versión, así el SO
   renueva el icono.

Además: mensajes de error del envío en el idioma del admin
(`_TEXTOS_ENVIO` es/ca), y el botón «Enviar correo de prueba» que ahora
enseña el MOTIVO del fallo (`enviar_correo_detallado`), que antes era
`ok: false` sin más.

**DIAGNÓSTICO REAL (0.22.22 en producción, 20/11)**: el correo de prueba
devolvió `(530, 5.7.0 Authentication Required)`. No era la contraseña ni
Gmail: **el enviador buscaba el usuario con la clave `user` y el formulario
lo guarda como `usuario`**, así que no hacía login NUNCA. Comparado con
`/Users/albertruiz/LibraryDS/backend/correo_envio.py` y con
`/Users/albertruiz/MusicDetectStudio/servidor.py` (SkateDS), que sí envían, y
arreglado en 0.22.23 leyendo las dos claves. También: la contraseña de
aplicación de Google se guarda ya SIN espacios (pegada con espacios, Gmail la
rechazaba). La prueba `test_el_envio_hace_login_con_el_usuario_guardado` lo
cubre: el SMTP de mentira apunta el usuario con el que el cliente hizo LOGIN.

**Nota sobre la regla de avisos** (decidida por el dueño): TODOS los avisos
van a TODOS los usuarios —novedades, errores, reinicios, mensaje sin
plantilla—; solo se aparta quien no tiene correo y quien está de baja. El
único filtro es de contenido en «Novedades» (sin viñetas técnicas para los
familiares), que se aplica en `_quitar_novedades_tecnicas`.

### SoundDS Experience — fase 1 implementada (0.23.0)

**Qué es**: la pestaña de ambientes (Estudio, Deporte, Viaje, Relax, Fiesta,
Concentración) con fotografía realista, y la base de datos que la fase 2
(memoria musical, recomendaciones y SoundDS Wrapped) va a consumir.

**Dónde está cada cosa**
- Interfaz: `index.html` (sección `data-vista="experience"`, botón del nav,
  ajuste en Configuración), `js/app.js` (`ACTIVIDADES`, `pintarExperience`,
  `elegirActividad`, `experienceEvento`, `experienceCerrar`),
  `js/i18n.js` (nombres y textos es/ca), `css/experience.css`.
- Fotos: `img/experience/*.jpg` (6 ficheros, 710 KB en total). Generadas con
  IA (FLUX.2 [klein] 4B por Cloudflare Workers AI, coste 0) y optimizadas a
  900 px / JPEG q80 con Pillow.
- Servidor: `servidor.py` — `ACTIVIDADES`, `_intervalo_abierto`,
  `_cerrar_intervalo`, `_abrir_intervalo`, `_evento_escucha`,
  `_resumen_experience`, `_experience_activa` y las rutas
  `/api/experience/actividad`, `/api/experience/fin`, `/api/experience/estado`
  y `/api/experience/evento`.
- Datos: dos tablas nuevas en la MISMA base de datos SQLite
  (`actividad_intervalos`, `escucha_eventos`), siempre con `usuario_id`.

**El modelo de eventos** (lo que podrá afirmar la fase 2 sin inventar nada)

| Evento | Cuándo se manda | Qué significa |
|---|---|---|
| `inicio` | empieza una canción | la canción entra en el reproductor con un ambiente activo |
| `fin` | la canción llega al final | escuchada (con los segundos alcanzados) |
| `salto` | se cambia de canción a mano | escuchada solo hasta donde se llegó |
| `repeticion` | la misma canción vuelve a empezar | repetición real |

- El tiempo escuchado de una canción = los segundos del evento de cierre
  menos los del de inicio. Menos de 5 segundos no se registra.
- Un intervalo de actividad se abre al elegir el ambiente y se cierra al
  cambiar de ambiente, al pulsar «Terminar» o al salir de la app.

**Privacidad y aislamiento**
- Ajuste «Guardar mi actividad musical» (`pref.experience_registro`, por
  defecto sí). Si está en no, ni intervalos ni eventos se guardan.
- Todas las consultas y escrituras van con el `usuario_id` de la sesión.
- Pruebas: `tests/test_servidor.py.PruebasExperience` (11 pruebas: registro,
  cierre de intervalo, eventos, salto, sin preferencia, **aislamiento entre
  dos cuentas**, **persistencia tras reiniciar el servidor**, sesión
  obligatoria y actividad desconocida).

**Responsive** (`css/escritorio.css`, todo dentro de `@media`)
- ≥1024 px: barra lateral fija (236 px, 264 px a partir de 1600), rejillas
  `auto-fill minmax(180-210px)`, listas a dos columnas, reproductor en barra
  ancha, vista de escucha como ventana centrada.
- 768-1023 px: tres columnas, listas a dos, misma barra de abajo.
- <1024 px: barra de abajo en seis sitios (Inicio · Buscar · Biblioteca ·
  Listas · Tu música · Experience); «Favoritos» se alcanza desde el bloque de
  la pantalla de inicio. Eliminado el atajo `bib-accesos` de la Biblioteca.
- Verificado con capturas reales a 390×844 (móvil) y 1440×900 (escritorio)
  con el navegador sin ventana de REA.

## 10 · REGISTRO DE CONTINUIDAD — 20/11/2026, versión **0.23.2**

**Repositorio local**: 0.23.2 (`soundds/version.txt`).
**Producción** (OuiHeberg, `https://soundds.duckdns.org`): **0.23.0** —
sin tocar, pendiente de autorización expresa del propietario.
**Instancia de validación local**: 8951 (`SOUNDDS_DATOS=/tmp/_sds_validacion`,
cuentas `val-admin`/`val-ana`/`val-beto`, clave `clave-val-1`, motor simulado),
alcanzable por `http://192.168.0.17:8951` (Mac: `http://127.0.0.1:8951`,
iPhone: `http://192.168.0.17:8951`).

**Cambios de 0.23.1 → 0.23.2 (Experience fase 2)**
- Captura musical general con consentimiento explícito (`pref.captura_musica`,
  independiente de `pref.experience_registro`):
  `POST /api/musica/captura` guarda eventos de escucha (inicio, fin, salto,
  repetición) con origen; `POST /api/musica/busqueda` registra búsquedas.
  No se guarda nada si `captura_musica` está desactivado.
- `motor/recomendador.py`: `PerfilMusical` (afinidades artista/género/álbum a
  partir de eventos reales) y `Recomendador` (scorer con contexto de actividad,
  novedad, diversidad, fiabilidad de fuente; sin IA obligatoria).
- Rutas `POST /api/musica/perfil` y `POST /api/musica/recomendar`.
- Migraciones aditivas e idempotentes: `genero` en `canciones`, `origen` en
  `escucha_eventos`, tablas `musica_busquedas` y `musica_perfil`.
- No se duplican archivos de audio: solo eventos, identificadores y metadatos.
- Frontend: `capturaMusica`, `musicaEvento`/`musicaCerrar`, integración en
  `reproducir`, `sonarFicha`, `siguienteAutomatico` y `mover`, handler de
  `perfil-captura`; selector `captura_musica` en el panel de perfil;
  claves i18n es/ca (`perfil.captura`, `ayuda.capturaAyuda`,
  `experience.sinCaptura`).
- Pruebas nuevas: `PruebasCapturaGeneral` (4 pruebas) y
  `PruebasPerfilYRecomendador` (2 pruebas). **Todas OK**.
- **146 pruebas en total** en `tests/test_servidor.py` (~8 min, sin red).
  Los 6 errores + 1 fallo restantes son de pruebas preexistentes del servidor
  original (`RemoteDisconnected` en guardar/buscar/biblioteca/correo), no
  relacionados con Experience ni con la captura.

**Capturas de validación**: `/tmp/capturas/` — D1-D6 (escritorio), M1-M3 (móvil
390×844).

**Backups**: `~/albertai-manteniment/backups-soundds/`
`soundds-pre-experience-20261120.tar.gz` y
`soundds-experience-fase1-0.23.0.tar.gz` (conservar solo una copia cada).

**Despliegue**: `despliegue/soundds-paquete.tar.gz` reconstruido con 0.23.2,
smoke test pendiente. **No desplegar en producción sin autorización expresa.**

**Pendiente abierto (cola #3)**: carátula deformada — esperando captura del
usuario. **Pendiente abierto (cola #5)**: cargar listas desde el dispositivo.


## 11 · VERIFICACIÓN FINAL — 22/11/2026, versión **0.25.0**

Bloques 9-12 de la misión, cerrados en local:

| # | Bloque | Versión | Pruebas nuevas | Estado |
|---|---|---|---|---|
| 9 | Correo simulado, historial, privacidad, «mis datos», listas por token | 0.24.11 | 12 | OK |
| 10 | Rediseño (1ª parte): accesibilidad y reproductor | 0.24.12 | 0 | OK; revisión visual completa pendiente de verse en pantalla |
| — | Android: controles completos y dossier Android Auto | 0.24.13 | 13 | OK; componente nativo bloqueado (sin SDK Android) |
| 11 | Listas inteligentes (5 criterios) y radio de una canción | 0.24.14 | 15 | OK |
| 12 | Estabilización y aceptación | 0.25.0 | 1 | OK |

- **Suite completa: 235 pruebas OK** (`python3 -m unittest tests.test_servidor`).
- **Fallo real encontrado en el bloque 12**: `js/i18n.js` referenciaba una
  variable inexistente (`AP`) dentro de una traducción; el módulo entero
  habría fallado en el navegador. Corregido y ahora cubierto por
  `tests/test_i18n_modulo.js`, que importa el módulo de verdad.
- **Rendimiento medido** (biblioteca de 2.000 canciones, 8.000 escuchas):
  biblioteca 198 ms · listas 7 ms · radio 14 ms · lista inteligente 120 ms ·
  historial 18 ms.
- **Paquete**: `despliegue/soundds-paquete.tar.gz`, 22.9 MB, 1.182 ficheros,
  SHA-256 `66d881c3c8895a4725471af3dfa1251b8001a0abd5f70bcd8ac5360e0f0784fb`,
  sin `datos/` ni `.git`, probado arrancando desde una carpeta vacía
  (`version: 0.25.0`). Procedimiento y reversión:
  `docs/DESPLIEGUE-PENDIENTE-AUTORIZACION.md`.
- **Copias recuperables** en `~/albertai-manteniment/backups-soundds/`
  (`soundds-bloque12-0.25.0-20261122.tar.gz`, 3.8 MB, y
  `soundds-bloque11-0.24.14-20261122.tar.gz`). Las copias antiguas
  anteriores a 0.24.13 ocupan ~105 MB cada una porque incluían
  `despliegue/copias-de-seguridad/`: se pueden regenerar más ligeras si hace
  falta espacio en disco.
- **Producción intacta**: 0.23.0, sin subir nada.
- **Antes de programar funciones nuevas**, consultar primero la biblioteca
  técnica (`python3 ~/biblioteca/indice-byox.py --proyecto soundds`). Para
  audio/DSP y para el componente Android nativo (Media3/MediaLibraryService)
  esa biblioteca no cubre la necesidad: la fuente es la documentación oficial
  de Android.

**Pendiente que no se puede verificar aquí**: capturas (necesitan autorización
para levantar la instancia local 8951), teléfono Android y coche
(`docs/ANDROID-AUTO.md` §7), correo real (sin SMTP) y la **incidencia #3 de la
carátula**, que espera la captura de Albert.

---

## 12 · REGISTRO DE CONTINUIDAD — 24/11/2026 / 25/11/2026, versión **0.26.1**

### Importador universal de listas

Encargo: pegar el enlace de una lista de otra plataforma en el desplegable que
ya existía y que SoundDS la importe. Hecho con **adaptadores independientes**
(`motor/plataformas/`), sin tocar el motor de identificación ni el de listas.

| Plataforma | Estado | Vía |
|---|---|---|
| Spotify | Funciona | Página embed pública (`open.spotify.com/embed/playlist/<id>`), JSON de servidor con nombre + canciones. Sin clave |
| YouTube / YouTube Music | Funciona | `yt-dlp` incluido en SoundDS, en modo solo lectura (no descarga vídeo). Sin clave |
| Deezer | Funciona (ya funcionaba) | API pública sin clave, ahora envuelta en adaptador |
| Apple Music | No viable sin gasto | Su API exige cuenta de desarrollador de Apple (de pago); la página pública no trae las canciones |
| Amazon Music | No viable | Sin API pública de listas |
| Tidal | No viable sin credenciales | API con credenciales de socio |
| SoundCloud | No viable sin clave | Su API de resolución exige `client_id` |
| Qobuz | No viable | Sin API pública |

Todo esto está **probado de verdad**, no supuesto: las tres viables se han
ejecutado contra la red real (Spotify 50 y 100 canciones, YouTube 182
entradas, Deezer 50 con ISRC) y las no viables se han intentado y han fallado
por el motivo que se documenta. Detalle, licencias y costes:
`docs/IMPORTADOR-UNIVERSAL.md`.

**Reglas que se cumplen y que no hay que romper al seguir**:
1. Nunca se descarga ni se guarda audio de las plataformas: solo metadatos.
2. Toda plataforma nueva es un fichero en `motor/plataformas/` + una línea en
   el registro. El resto del sistema no se toca.
3. Si no se puede leer una lista, se lanza `base.Limitacion(motivo, clave)`: la
   interfaz traduce el motivo al español y al catalán. Nunca se finge.
4. El nombre original de la lista se conserva y se puede crear una lista nueva
   con ese nombre; el orden original se mantiene.
5. Los adaptadores no guardan ninguna credencial.

**Pruebas**: `tests/test_plataformas.py` (26) + 3 casos nuevos en el arnés del
flujo real del cliente `tests/test_importar_flujo.js` (56 comprobaciones). La
red está mockeada en todas las pruebas automáticas.

**Pendiente de verificación física**: que Albert abra la app y haga una
importación real de cada plataforma con una lista pública. Hasta entonces el
estado es «implementado y probado automáticamente», no «verificado».

### Consentimiento activo por omisión

Decisión del propietario del 24/11/2026: una cuenta nueva nace con
personalización, resúmenes y comunicaciones activados, con registro de fecha y
versión de los textos; quien no quiera que se recojan sus datos lo desactiva en
«Privacidad y mis datos». Antes era al revés y costaba seis clics.

### Higiene del arnés (detectado, no arreglado)

Las pruebas del parser de M3U/texto usan el motor real o el simulado según el
orden alfabético de los ficheros de prueba (el de red real deja `motor` cargado
en el proceso). Dos pruebas fallan sin relación dentro de la suite completa.
Se intentó forzar el motor correcto y rompió `tests/test_servidor.py`, así que
se revirtió y quedó anotado con el arreglo de verdad en
`docs/COLA-TRABAJO.md`.

### Próximo paso recomendado

Seguir con las gráficas 5.2–5.6 y el rediseño (tareas 2, 3 y 4), y cuando
Albert vuelva a tener el navegador, la prueba física del importador.
