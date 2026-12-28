# Spotify metadatos 5.0.6 — diseño, estrés local y límites

## Qué hace / qué no hace
- Spotify Web API (Client Credentials) solo reconoce el track oficial:
  título, artista, álbum, duración, portada, año, explícita, ISRC.
- Audio intacto: sigue resolviéndose por el camino de siempre. No se toca
  reproductor, lock screen ni CarPlay. Nunca se descarga audio de Spotify.
- Adaptador aislado `motor/spotify_metadatos.py`; integración en
  `motor/fuentes.py:buscar` en paralelo con las demás fuentes.
- Claves solo en entorno servidor: `SPOTIFY_CLIENT_ID`,
  `SPOTIFY_CLIENT_SECRET`. Interruptor: `SOUNDDS_SPOTIFY_METADATOS=0`.
- Una sola intentada, timeout HTTP 1,2 s y espera máxima 1,5 s en búsqueda,
  sin reintentos ni bucles. Fallo → circuito abierto 5 min y camino actual.
- Cache consulta 24 h (negativa 5 min, máx. 500), token en memoria.
- Confianza mínima 0,72; enriquecimiento solo si título/duración encajan.
  Dedupe por ISRC/Spotify ID contando `duplicados`; cover/karaoke/directo/
  remix/acústica se marcan en `version_tipo`, no se ocultan.
- Importador Spotify: playlist + track + album por embed público.

## Estrés LOCAL/mock (máquina Muse, 28/12/2026)
Script reproducible: `python3 tests/estres_spotify_metadatos.py`.
No se saturó producción ni VPS; proveedores y Spotify simulados.

- 600 canciones sintéticas, 20 estilos (pop…funk), 120 búsquedas/medición.
- Antes sin Spotify: media 3,60 ms, p50 3,48, p95 4,02, máx 8,19.
- Después con Spotify mock en paralelo: media 4,03 ms, p50 4,00,
  p95 4,21, máx 4,39. Sobrecoste mock ≈0,43 ms de media.
- Cache caliente: media 3,91 ms (dominan proveedores mock, no Spotify).
- Fallos simulados timeout/429/malformado/vacío/sin coincidencia: en todos,
  1 resultado del camino actual en 3,88–3,95 ms; sin bucle.
- Concurrencia local: 1 usuario 228,8 consultas/s; 8 → 443,6; 32 → 464,5;
  64 → 441,0; 128 → 404,3; 256 → 401,4 consultas/s (1.024 consultas).
  Meseta ≈400–465 consultas/s en este mock; a partir de 32 hilos ya no
  escala y 128–256 degrada ~13 % frente al pico.

## Límites honestos
- Mock no mide red real Spotify/YouTube, throttling, Pi, VPS ni tiempo
  hasta que suena en iPhone/CarPlay. Eso queda veredicto real de Albert.
- Sin claves no hay enriquecimiento: comportamiento actual exacto.
- Si proveedores responden instantáneo desde cache y Spotify tarda, la
  búsqueda puede esperar hasta 1,5 s extra; nunca más por este adaptador.
- Matching conservador: puede no enriquecer remixes/duetos ambiguos antes
  que limpiar mal una canción. Versiones marcadas siguen visibles.
- Rate limit real de Spotify no probado; cache + circuito + una intentada
  reducen llamadas, pero una avalancha de consultas únicas puede dar 429 y
  entonces se degrada al camino actual durante 5 min.

## Activación / rollback
1. Albert crea app gratuita en developer.spotify.com.
2. Poner ID/secret solo en entorno del servicio VPS y reiniciar.
3. Probar «Viva la Vida Coldplay» y que suena como antes.
Rollback sin desplegar: `SOUNDDS_SPOTIFY_METADATOS=0` + reinicio.
Rollback código: revertir commit 5.0.6 (timer sincroniza main).
