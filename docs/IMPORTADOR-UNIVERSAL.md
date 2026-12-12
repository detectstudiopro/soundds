# Importador universal de listas — investigación y diseño (Fases 1 y 2)

**Fecha:** 24/11/2026 · **Versión de partida:** 0.25.9 · **Encargo:** importar
listas de plataformas externas pegando un enlace, sin descargar audio, sin
servicios de pago, preservando todo el trabajo existente.

Todas las comprobaciones de esta página son **pruebas reales ejecutadas el
24/11/2026** desde este Mac contra los servicios indicados. Donde pone «no
viable» se explica el motivo concreto: no se simula nada que no funciona.

---

## Fase 1 — Diagnóstico del importador actual

No se reescribe nada: el importador nuevo **se engancha al que ya funciona**.

| Pieza | Dónde | Qué hace hoy |
|---|---|---|
| Lectura de origen | `motor/fuentes.py` → `importar_lista(origen, datos)` | Orígenes `deezer` (API pública sin clave), `texto` (una canción por línea), `m3u`/`m3u8` (con detección de emisoras para no inventar canciones) |
| Endpoint de lectura | `POST /api/importar` | Devuelve las canciones **crudas** (metadatos, nunca audio) |
| Endpoint a lista | `POST /api/importar-a-lista` | Paso 1 sin `confirmar` (cuántas entrarían), paso 2 con `confirmar` (identifica y da de alta **por tandas** de 5, con avance) |
| Identificación | `motor/fuentes.py` → `buscar()` | Fuentes: iTunes, Deezer, YouTube, MusicBrainZ, Archive. Confianza (umbral 0,6) + **alternativas**; nada dudoso se acepta en silencio |
| Ambigüedades | `js/app.js` → `pedirEleccionAmbiguas()` | Ventana donde la persona elige la correcta (o «ninguna») antes de guardar; la tanda no avanza hasta resolver |
| Listas | tabla `listas` + `_permiso_lista()` | Listas privadas y compartidas (familiar), con permiso de edición separado del de lectura |

**Conclusión:** el esqueleto (leer → identificar por tandas → preguntar lo
dudoso → crear la lista) ya existe y está probado. Lo que falta son los
**adaptadores de plataforma** que conviertan un enlace en ese crudo, y el
**nombre original de la lista** en el resultado.

---

## Fase 1 — Qué expone cada plataforma (pruebas reales)

### Viables sin credenciales ni coste

| Plataforma | Vía comprobada | Autenticación | Coste | Prueba realizada |
|---|---|---|---|---|
| **Deezer** | `api.deezer.com/playlist/<id>` (API pública) | ninguna | 0 € | Lista «Top Spain»: nombre + 100 canciones + **ISRC** + duración + portada |
| **Spotify** | Página **embed** pública `open.spotify.com/embed/playlist/<id>`, que devuelve JSON de servidor (`__NEXT_DATA__`) con `entity.name` y `entity.trackList` | ninguna | 0 € | Listas de 50 (Today's Top Hits) y 100 (New Music Friday) canciones: nombre, título, artistas (`subtitle`), duración en ms, `spotify:track:` id |
| **YouTube / YouTube Music** | `yt-dlp` **ya incluido en SoundDS** (2026.08.19), con `extract_flat` y `skip_download`: solo metadatos | ninguna | 0 € | Lista de 182 entradas: título, canal, duración |

El *embed* de Spotify es la página del reproductor incrustable, pensada para
mostrar listas públicas fuera de Spotify. No usa cookies ni sesión. Si la lista
no es pública, la página no trae datos (se avisa, no se simula).

**Límite de Spotify:** se han verificado listas de hasta 100 canciones. Si el
embed devuelve 100 canciones, el adaptador añade un aviso de que la lista
podría ser más larga y que se importan esas (nada se oculta ni se recorta en
silencio).

### No viables hoy (con el motivo exacto)

| Plataforma | Motivo | Qué se ha probado |
|---|---|---|
| **Apple Music** | La API de catálogo exige un **token de desarrollador de Apple**, que requiere cuenta de desarrollador de pago (>0 €). La página pública se renderiza en el navegador: el HTML no trae las canciones | Página pública: 404 con la URL de prueba y, cuando responde, sin JSON de canciones |
| **Amazon Music** | No hay API pública de listas; la página pública no devuelve canciones en el servidor | `music.amazon.com/playlists/…`: 200 pero 3 KB sin canciones |
| **Tidal** | La API oficial requiere OAuth con credenciales de socio | — |
| **SoundCloud** | La API de resolución exige `client_id` (401 sin él); el oEmbed solo devuelve título y marco, no las canciones | `api-v2.soundcloud.com/resolve` → 401; oEmbed de un set → sin canciones |
| **Qobuz** | No tiene API pública de listas | — |

Estas plataformas **se muestran en el desplegable con su motivo**, para que el
usuario lo entienda. Nunca se finge una importación que no se ha podido hacer.

### Proyectos comunitarios revisados

| Proyecto | Licencia | Estado | Encaje |
|---|---|---|---|
| `watsonbox/exportify` | MIT | 4,3 k★, activo (oct-2026) | Solo referencia: usa la Web API de Spotify con OAuth de usuario (credenciales) |
| `henriquesebastiao/downtify` | **AGPL-3.0** | 933★, activo | **No encaja**: descarga audio (prohibido en este encargo) y licencia AGPL |
| `sple` | — | No se localizó el repositorio descrito (solo un repo de 1★ sin relación) | No se incorpora |
| `promaaa/sonoSync` | MIT | 2★ | Solo referencia de diseño de transferencia |

No se incorpora ningún proyecto completo: solo ideas y formas de normalizar
metadatos.

---

## Fase 2 — Diseño

### Arquitectura de adaptadores

```
enlace del usuario + plataforma elegida (desplegable existente)
        │
        ▼
motor/plataformas/__init__.py   ← registro: {valor: adaptador}
        │        cada adaptador: reconoce(url) · obtener(url)
        ▼
motor/plataformas/{spotify,youtube,deezer}.py    ← solo lectura de metadatos
        │        límite → base.Limitacion(motivo) → error traducido al usuario
        ▼
formato normalizado (mismo que hoy)
  {titulo, artista, album, duracion, portada, origen, id_externo, isrc?}
        │
        ▼
fuentes.importar_lista() → identificación por tandas (SIN CAMBIOS)
        │
        ▼
playlist de SoundDS con el NOMBRE ORIGINAL de la lista
```

Reglas del contrato:

1. **Un adaptador por plataforma**, en su fichero. Añadir una plataforma nueva
   es añadir un fichero y una línea en el registro: el motor central no se toca.
2. **Solo metadatos.** Ningún adaptador descarga, almacena ni reenvía audio.
3. **Motor de identificación nuevo** (`motor/identificar.py`): mide
   interpretaciones, busca y comparas candidatos y deja pendientes con el
   original cuando no hay identificación. Verificado en tres clases de
   probada: buscar, comparación y conservación.
4. **Normalización al final.** El motor de identificación no sabe de qué
   plataforma viene la canción.
4. **Sin credenciales guardadas** en el código: los adaptadores viables no
   necesitan ninguna. Si en el futuro una plataforma las necesita, se
   documentan en `docs/` con su coste y se guardan fuera del repositorio.
5. **Fallo honesto.** `Limitacion` lleva un motivo traducible (`clave`
   i18n): el usuario ve «Apple Music necesita una cuenta de desarrollador de
   Apple (de pago); ahora mismo no se puede importar de ahí».

### Gestión de ambigüedades

Se reutiliza la existente sin duplicarla: el adaptador entrega título/artista
crudos, `fuentes.buscar()` propone alternativas con confianza y
`pedirEleccionAmbiguas()` pregunta a la persona. Versiones en directo,
remasters y homónimos llegan como alternativas distintas; **nunca se elige
una en silencio**.

### Creación de la playlist

- El adaptador devuelve el **nombre original** de la lista (`nombre`).
- La interfaz ofrece crear una **lista nueva con ese nombre** (por omisión
  cuando el origen es una plataforma), respetando el límite de 60 letras y
  naciendo privada, igual que cualquier lista.
- El orden original se conserva: las canciones se añaden por tandas en el
  orden recibido.
- Canciones no encontradas: se informan (`noEncontradas`) y se pueden revisar
  después; la lista se crea igualmente si hay aciertos.

### Interfaz

- **Un solo desplegable** (el que ya existe), ampliado con las plataformas.
- Resumen final: nombre original, plataforma, total, identificadas
  automáticamente, que necesitaron confirmación, no encontradas y resultado de
  la creación.
- Progreso por tandas (ya existente) y aviso si la plataforma está limitada.
- Sin costes, sin claves visibles, es/ca completos.

### Dependencias y licencias

- **Ninguna dependencia nueva.** Se reutiliza `yt-dlp` (Unlicense/Unlicense
  público) ya incluido en `motor/yt_dlp`, y `urllib` de la biblioteca estándar.
- Coste total: **0 €**.
