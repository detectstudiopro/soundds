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
