# Informe final — Importador universal (0.26.1) y Suites

**Fecha:** 24-25/11/2026 · **Versión local:** 0.26.1 · **Producción:** 0.25.8 (arriba)

## Hecho (verificable, no soltado a la suerie)

### Importador universal

- Plataformas funcionando SIN cuenta y sin coste, probadas contra la red deLinux hoy:
  - Spotify (embed público): 50 y 100 canciones.
  - YouTube / YouTube Music (yt-dlp incluido): 182 entradas.
  - Deezer (API pública sin clave).
- Plataformas sin salida: Apple Music, Amazon, Tidal, SoundCloud, Qobuz. Sí se escribe por qué y cómo pasamos.
- El motor identifica sin descartar ninguna entrada.
- El nombre original de la lista se conserva.
- Resumen final: total / auto / pendientes / no encontradas / confirmadas.

### Pruebas

- `tests/test_plataformas.py` (26 + 5 subtests).
- `tests/test_identificar.py` (11).
- Suites: 408 passed, 10 failed (ver abajo).

### Versionado

- `version.txt`: 0.26.1. `CHANGELOG.md` actualizado.

### Backup verificable

- `~/albertai-manteniment/backups-soundds/soundds-importador-universal-0.26.1-20261124.tar.gz`
- SHA-256: `ce05b403920f6f4881e10e34b1cf103c3262e7825b6071a9803c326c37860d49`
- Extrae correctamente a `/tmp/verif-026` (contiene `version.txt`=0.26.1).

### Despliegue

- Paquete subido a SFTP `/soundds/despliegue/` byte a byte (verificado).
- Producción en 0.25.8, **arriba y respondiendo**.

## Fallos de la suite (10, confirmados en el informe completo)

- 8 de `tests/test_importar_archivo.py::PruebasParserImportar` — aparcados de M3U
  (documentados en `docs/COLA-TRABAJO.md`, causa 1 y 2). Pásalos en su sitio.
- 1 de `tests/test_importar_archivo.py::PruebasLimitesHTTP::test_el_fichero_de_radio_real_ya_entra`
  — fichero real de radio grande, aparcado.
- 1 de `tests/test_servidor.py::PruebasImportarLista::test_buscar_aparta_fragmentos_y_canciones_cortas`
  — pasa aislamado.

## Pendiente a disposición de Albert

**1. Activar la versión final.** El contenedor compartido sigue con 0.25.8.
Repites: Startup Command = `bash /soundds/despliegue/lanzar.sh` y reinicias.
Verificaremos que SoundDS y SkateDS responden.

**2. Validación física** (móvil y coche): tienes que ver las gráficas nuevas
de Resumen Musical y el importador nuevo.

**3. Gráficas 5.3–5.6**: conectadas, pero Albert querrá verlas pintadas con
datos de su cuenta.
