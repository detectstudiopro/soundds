# 21/12/2026 — Pantalla de bloqueo, velocidad, seguridad y auditoría

Jornada completa: Albert entrega el bug de la pantalla de bloqueo del iPhone
tras ~14 h y ~15 commits de otra instancia (v4.3.67→v4.3.81) que lo dejaron
peor. Se arregla, se audita la app entera y se cierran los hallazgos por
impacto, todo desplegado en producción el mismo día (v4.3.86→v4.4.3).

## Resueltos

### 1. Pantalla de bloqueo / CarPlay: no pausaba, contador a 0 (v4.3.82→4.3.86)
- **Síntoma:** en producción v4.3.81 no se podía pausar desde la pantalla de
  bloqueo; la barra y el contador parpadeaban a 0 cada 0,5–1 s. En CarPlay
  el audio iba bien pero la línea de tiempo saltaba adelante/atrás.
- **Causas raíz (verificadas en código):**
  1. Dos dueños de MediaSession peleando: `lab/SoundDSPlayer.js` y
     `js/app.js` publicaban la posición en cada `timeupdate` (~8 veces/s)
     con fuentes de duración distintas.
  2. Metadatos y manejadores recreados cada 5 s.
  3. Un elemento de audio silencioso en bucle (keep-alive) que iOS trataba
     como fuente Now Playing rival en 0:00.
  4. El manejador de pausa de la pantalla de bloqueo saltaba
     `player.pause()`/`pausarYGuardar()`.
- **Probado y descartado por el camino:** cada versión 4.3.82→4.3.85 arregló
  un síntoma y destapó el siguiente (sesión perdida al pausar, icono que
  volvía a ⏸, doble toque para reanudar, contador a cero tras pausa→play,
  canción que desaparecía de la pantalla de bloqueo segundos después).
- **Solución (v4.3.86):** fuera el elemento silencioso, sustituido por un
  oscilador WebAudio casi inaudible (20 Hz, ganancia 0,0001); único dueño de
  MediaSession en `app.js` (`mediaSession:false` en SoundDSPlayer); posición
  solo en play/pause/seek/rate/metadatos, nunca en `timeupdate`;
  manejadores re-registrados en el evento `playing`.
- **Verificación:** Albert en su iPhone: «TODO VA BIEN!!!!» (21/12 19:58).
  **CarPlay: pendiente de su veredicto en el coche.**

### 2. Lista de Estela que no sonaba (v4.3.87)
- **Síntoma:** lista «Lo Mejor del 2026» (94 canciones) sin reproducir y sin
  botones de editar/borrar; etiqueta «Privada».
- **Causa:** la lista es **pública, de otro usuario** (mal etiquetada), y
  `/api/resolver` rechazaba canciones fuera de su biblioteca (403) en
  silencio.
- **Solución:** `_cancion_visible` también acepta canciones de listas que el
  usuario puede ver (pública/compartida/propia); etiqueta «Pública»; botones
  de gestión solo si `puedoEditar`.
- **Verificación:** probado como Estela en producción; la primera canción
  resolvía y sonaba (tardaba 17,5 s: ver punto 3).

### 3. Tiempo hasta la primera canción: ~16,5 s → 1,7–2,4 s (v4.3.88→4.3.89)
- **Sospecha de Albert:** throttling de YouTube a la IP. **No era eso:** era
  el orden de clientes de yt-dlp. `android`/`web` ya no entregan audio
  (~1,5 s perdidos cada uno); `tv`/`mweb` tardan ~12 s (reto JS vía
  QuickJS). El cliente sin usar **`android_vr` entrega en ~1,3 s a
  ~5 MB/s**, sin signos de throttling.
- **Solución:** orden `("android_vr", "tv", "mweb", "android", "web", None)`
  + recordar el último cliente que funcionó y probarlo primero.
- **Fallo propio:** v4.3.88 inicializaba el cliente recordado a `None`, que
  también está en la tupla, así que el lento por defecto iba primero
  (~14 s). v4.3.89 corrigió el centinela.
- **Verificación:** medido en producción tras v4.3.89: 1,7–2,4 s, canciones
  enteras (`parcial=False`). Veredicto de Albert con canción nueva:
  pendiente.
- **Comportamiento ante throttling real (ya existía):** se mide la velocidad
  de cada URL; <150 KB/s descarta ese cliente; 3 fallos de YouTube en
  10 min marcan la IP como limitada 5 min y se va directo a la cadena de
  reserva (resolvedor de casa → SoundCloud → youtubei/newpipe/archive →
  fragmento de 30 s el último). Ahora hay menos peticiones a YouTube por
  canción, así que menos riesgo de throttling, no más.

### 4. Fragmento de 30 s solo con aviso claro (v4.3.90)
- Albert no quiere canciones de 30 s; acepta el fragmento solo si se avisa.
  Aviso en el idioma de la app: «Ara mateix només es poden reproduir 30
  segons d'aquesta cançó» / equivalente en castellano, en vez de la nota
  corta del servidor.

### 5. Seguridad: límite de intentos y cabeceras (v4.4.1)
- **Hallazgo de auditoría nº 1:** sin límite de intentos de entrada (fuerza
  bruta ilimitada).
- **Solución:** 5 fallos por usuario+IP → espera de 1, luego 5, luego
  15 min; el acierto reinicia el contador; 429 con mensaje i18n
  `err.esperaLogin`. El código de recuperación muere tras 5 intentos
  fallidos; pedir códigos también tiene límite (respuesta genérica
  «enviado» siempre). Restablecimiento existente: «he olvidado la clave» →
  código de 6 dígitos por correo (15 min, guardado con hash) → clave nueva;
  el admin también puede fijar la clave desde el panel.
- Cabeceras: `X-Content-Type-Options: nosniff`, `X-Frame-Options:
  SAMEORIGIN`, `Referrer-Policy: same-origin`.
- Anti-CSRF: POST con `Origin` ajeno → 403; sin Origin (nativo/TV) se
  permite.
- **Verificación:** en producción, 5 claves malas seguidas y la sexta
  responde 429 con espera de 1 minuto.

### 6. Gzip + caché: arranque rápido (v4.4.1 + nginx)
- **Hallazgo:** 1,4 MB de JS sin comprimir, `no-cache` revalidando en cada
  apertura. nginx tenía `gzip on` pero tipos comentados y `gzip_proxied`
  apagado.
- **Solución:** gzip de texto en el vhost de SoundDS (el audio no se toca:
  ya viene comprimido y es streaming); JS/CSS con `?v=versión` con
  `Cache-Control: public, max-age=31536000, immutable`.
- **Medido:** `app.js` 750 KB → 227 KB.

### 7. Ningún error en silencio (v4.4.2)
- **Hallazgo:** 82 `catch` vacíos en `app.js`, 42 `except: pass` en
  `servidor.py`: causa raíz de «no sona i calla».
- **Solución:** `window.onerror` y `unhandledrejection` reportan a
  `/api/reporte-fallo`; las respuestas de error de la API también (menos
  401). Freno: máximo 10 por sesión y sin repetir el mismo fallo.

### 8. `/musica/` solo con sesión (v4.4.3)
- **Hallazgo:** quien tenía el enlace de una canción subida la descargaba
  sin entrar. Ahora exige sesión (401 sin ella). El enlace suelto deja de
  funcionar fuera de la app: decisión de Albert.

### 9. Accesibilidad (v4.4.3)
- Ya estaba casi hecha: 62 botones con `aria-label` en `index.html`.
  Faltaba el corazón de favorito de la radio: añadido.

## Despliegue (cómo llega a producción)
- Muse sube a GitHub `detectstudiopro/soundds` main (el conector de GitHub
  no tiene escritura: 403; se usa el Chrome de Albert con sesión iniciada).
- El VPS (Time4VPS) sincroniza cada minuto con `soundds-sync.timer`
  (`git fetch` + `reset --hard origin/main`, reinicia solo si cambia
  `version.txt`). Producción: https://soundds.duckdns.org
  (`/srv/apps/soundds`, servicio systemd `soundds`).
- **Trampa encontrada:** el temporizador fallaba en silencio por git
  «dubious ownership» (repo de `albert`, sincroniza root). Arreglado con
  `git config --system --add safe.directory /srv/apps/soundds`.
- **Trampa 2:** desplegar por SSH antes de que el código esté en GitHub lo
  revierte el temporizador en un minuto.
- Verificar siempre `version.txt` + `/api/salud` antes de decir «prueba».

## Regresión
- Suite rápida `tests/rapid.sh` corrida entera el 21/12: **en verde**
  (incluido `test_media_session.js`).
- Cazó una falta propia: no había entrada de novedades en `CHANGELOG.md`
  para las versiones del día. Escrita (4.4.3, es+ca).
- Norma desde hoy: correr la suite **antes** de cada subida, no después.

## Sin resolver / pendiente, y por qué
- **CarPlay:** arreglo aplicado (misma causa que pantalla de bloqueo), pero
  sin veredicto de Albert en el coche no se da por bueno.
- **Resolvedor de casa (Pi/Mac):** configurado en producción, pero
  `_preguntar_a_casa` devolvió no-ok en 0,6 s al probarlo la noche del
  21/12 (equipo apagado o sin responder). Solo está en la cadena de
  reserva, tras los clientes de yt-dlp, así que no bloquea nada. Revisar
  con Albert cuando quiera.
- **youtubei inerte:** no hay Node en el VPS; el puente no hace nada.
  SoundCloud/newpipe medidos fallando para la canción de prueba.
- **APK de TV:** su código no está en este repo; no se pudo auditar aquí.
  SoundDS TV lo construye otra instancia; veredicto en FireTV pendiente.
- **Monolitos:** `servidor.py` ~17,7k líneas, `js/app.js` ~17,9k. Funciona,
  pero cualquier cambio grande pide partirlos; no se tocó por riesgo.
- **Token externo en `localStorage`:** hallazgo menor de la auditoría, sin
  tocar (cambiarlo puede romper clientes externos).
- **Polling:** coste de batería conocido, sin tocar.
- **`PENDIENTES.md` desactualizado:** no refleja el estado tras esta jornada.
