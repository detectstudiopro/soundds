# Deezer metadatos 5.0.7 — sustitución de Spotify, estrés y límites

## Por qué
Spotify exige Premium al propietario de la app de desarrollador (comprobado
28/12/2026 en el dashboard de Albert) y la casa es 0 €. La API pública de
Deezer no pide claves ni cuenta. `motor/spotify_metadatos.py` queda en el
repo sin uso (el importador de enlaces Spotify sigue activo); el
reconocedor principal es `motor/deezer_metadatos.py`.

## Qué hace / qué no hace
- Deezer solo reconoce el track oficial: título, artista, álbum, duración,
  portada (cover_xl), explícita e ISRC cuando la respuesta lo trae.
- Audio intacto: sigue resolviéndose por el camino de siempre. No se toca
  reproductor, lock screen ni CarPlay. Nunca se descarga audio de Deezer.
- Sin claves. Interruptor: `SOUNDDS_DEEZER_METADATOS=0`.
- Una sola intentada, timeout HTTP 1,2 s y espera máxima 1,5 s en búsqueda,
  sin reintentos ni bucles. Fallo → circuito abierto 5 min y camino actual
  exacto, a la primera.
- Cache consulta 24 h (negativa 5 min, máx. 500). Confianza mínima 0,72.
  Dedupe por ISRC/Deezer ID contando `duplicados`; cover/karaoke/directo/
  remix/acústica se marcan en `version_tipo`, no se ocultan.
- Límite publicado de Deezer: ~50 peticiones/5 s por IP. La cache y el
  circuito mantienen el consumo muy por debajo en uso familiar.

## Estrés LOCAL/mock (máquina Muse, 28/12/2026)
Script reproducible: `python3 tests/estres_deezer_metadatos.py`.
No se saturó producción ni VPS; proveedores y Deezer simulados.

- 600 canciones sintéticas, 20 estilos, 120 búsquedas/medición.
- Antes sin reconocedor: media 3,48 ms, p50 3,39, p95 3,98, máx 7,68.
- Después con Deezer mock en paralelo: media 3,98 ms, p50 3,96, p95 4,23,
  máx 4,58. Sobrecoste mock ≈0,50 ms de media.
- Cache caliente: media 3,89 ms (dominan los proveedores mock).
- Fallos timeout/429/error Deezer/malformado/vacío/sin coincidencia: en
  todos, 1 resultado del camino actual en 3,55–3,85 ms; sin bucle.
- Concurrencia local: pico 483 consultas/s con 32 usuarios simulados;
  256 usuarios → 428/s (degradación ~11 % desde el pico, meseta local).

## Pruebas reales (28/12/2026, máquina Muse)
- **Deezer devuelve HTTP 403 a la IP de esta máquina** (cualquier
  User-Agent): el reconocimiento real no se pudo medir aquí. El script
  `--real` lleva 300 canciones reales de 20 estilos para medirlo donde
  Deezer responda (p. ej. desde la VPS o red residencial).
- Con el 403, el fail-fast se comportó como diseñado: búsqueda real
  «Viva la Vida Coldplay» en 3,0 s con 10 resultados del camino actual,
  sin espera ni bucle; el circuito evita repetir el intento 5 min.
- Resolución de audio del primer resultado: ok, m4a remoto, 10,3 s en
  esta IP estrangulada (cadena de respaldo incluida). El audio no cambió.
- Pendiente: verificar en producción si la IP de la VPS recibe respuesta
  de Deezer (enriquecimiento visible: `metadatos_fuente=deezer`) y el
  veredicto real de Albert buscando «Viva la Vida Coldplay».

## Rollback
Sin desplegar: `SOUNDDS_DEEZER_METADATOS=0` + reinicio. Con despliegue:
volver a 5.0.6 (el reconocedor Spotify sin claves ya era inerte).

## Verificación en VPS/producción 5.0.7 (28/12/2026, ~01:42 CET)

Pruebas controladas sobre la VPS real (carga inicial 0,16/0,08/0,02; final
0,18/0,09/0,03; servicio activo y `/api/salud` 5.0.7 ok después):

- **Deezer responde a la IP de la VPS**: HTTP 200 en 239 ms para
  «Viva la Vida Coldplay» (título limpio, Coldplay, álbum, 241 s, ISRC
  GBAYE0800265 y portada). El 403 era solo de la IP de la máquina Muse.
- **20 estilos, una consulta cada uno** (pop, rock, jazz, clásica, flamenco,
  reguetón, electrónica, folk, metal, blues, soul, punk, indie, country,
  rap, salsa, tango, ópera, ambient, funk): 20/20 reconocidos, 20/20 con
  ISRC y portada; media 208 ms, p95 277 ms, máx. 289 ms. Matiz honesto:
  clásica («Clair de Lune Debussy» → artista «Canon Pachelbel», confianza
  0,80) y ópera («Nessun dorma Puccini» → Steven Mead, 0,80) reconocen la
  obra pero con intérprete de compilación, no el compositor buscado.
- **Búsqueda real antes/después** (2+2 alternas, proveedores reales):
  antes 1.911 y 3.579 ms, 19 resultados, sin enriquecer; después 3.838 y
  1.970 ms, 18 resultados, 1 enriquecido Deezer en primera posición
  (álbum y portada oficiales, ISRC, `duplicados=1`). La varianza de los
  proveedores (1,9–3,8 s) domina; Deezer en paralelo tardó 148 ms, así que
  no se aprecia sobrecoste atribuible al reconocedor.
- **Audio**: resolución del primer resultado enriquecido ok en 2.918 ms;
  primeros 64 KB por HTTP 206 `audio/mp4` en 134 ms. El audio no cambió.
- **Concurrencia real Deezer**: 8 consultas distintas simultáneas, 8/8 ok
  en 513 ms totales (357–501 ms cada una); repetirlas desde cache: 0,11 ms.
- **Estrés mock en la propia VPS** (600 consultas, proveedores simulados):
  antes media 3,12 ms; después 3,82 ms; cache caliente 3,43 ms. Fallos
  timeout/429/error Deezer/malformado/vacío/sin coincidencia: siempre
  1 resultado del camino actual en 3,28–4,20 ms, sin bucle.
  Concurrencia mock: 1→255, 4→591, 8→567, 16→587, 32→603 consultas/s
  (máx. 128 consultas por nivel, sin saturar producción).
- **Salud en producción**: 20 peticiones a `/api/salud` con concurrencia
  10: 20/20 ok en 835 ms totales, máx. 440 ms, versión 5.0.7. Memoria VPS
  tras las pruebas: 1.455 MB usados de 3.915, 2.459 disponibles.

## 5.0.8 — cadena fallback Deezer -> iTunes -> MusicBrainz

Si Deezer falla, tarda, no reconoce o su circuito está abierto, se prueba
iTunes Search y después MusicBrainz. Una sola intentada por proveedor,
timeouts 0,8 / 0,6 / 1,2 s, plazo total de cadena 2,4 s en paralelo a los
proveedores de búsqueda y espera máxima de la búsqueda 2,6 s; sin
reintentos ni bucles. Circuito independiente por proveedor (5 min tras
fallo), cache de consulta 24 h (negativa 5 min), confianza mínima 0,72 y
dedupe por ISRC o `fuente:id`. Interruptores:
`SOUNDDS_METADATOS_CADENA=0` (o el histórico
`SOUNDDS_DEEZER_METADATOS=0`) apaga todo;
`SOUNDDS_ITUNES_METADATOS=0` / `SOUNDDS_MUSICBRAINZ_METADATOS=0` apagan un
eslabón. `metadatos_fuente` dice qué eslabón reconoció (`deezer`,
`itunes` o `musicbrainz`). Audio, reproductor, lock screen y CarPlay
intactos; nunca audio de estos catálogos.

Pruebas 5.0.8:

- Unitarias: 12/12 (cadena, una intentada por proveedor, circuitos sin
  bucle, cache, enriquecimiento iTunes). Suite `SKIP_RED=1`: 72 ficheros,
  152 en verde, 0 en rojo.
- Estrés local/mock: 600 canciones/20 estilos; antes media 3,90 ms,
  después 4,32 ms, cache 4,09 ms; fallos siempre camino actual en
  4,00–4,24 ms; concurrencia hasta 256 usuarios simulados con pico
  483 consultas/s a 64.
- Real en máquina Muse (Deezer 403 allí): la cadena cayó a iTunes y
  reconoció «Viva la Vida» y «Bohemian Rhapsody» con álbum/portada
  oficiales (confianza 1,0); la red de esa máquina es lenta y un tercer
  caso agotó el plazo sin reconocer (camino actual, sin bucle).
- Real en VPS con el módulo 5.0.8 desde /tmp, antes de desplegar: cadena
  completa 163 ms vía Deezer; forzando solo iTunes 136 ms con álbum,
  portada 600×600 y año; forzando solo MusicBrainz, sin reconocimiento.
- **Límite MusicBrainz desde la VPS**: respuestas lentas e inestables
  (0,7–4,7 s, HTTP 503 y timeouts TLS repetidos incluso con User-Agent
  correcto y consultas por campos). Queda como último recurso real pero
  poco fiable desde esta IP; su circuito evita que penalice búsquedas
  siguientes y la espera de la búsqueda está acotada a 2,6 s.
