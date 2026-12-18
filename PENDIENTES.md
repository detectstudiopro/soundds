# Pendientes — 18/12/2026 (plan de mañana)

Orden acordado con Albert (2:30 de la mañana, queda pendiente de dormir):

1. **Add-on propio en la Pi** — ✅ **HECHO (18/12, 09:00)**: add-on
   `local_soundds_resolvedor` en `/local_apps/soundds_resolvedor/` (config.yaml
   con `map: homeassistant_config`, `watchdog: http://[HOST]:8787/salud`;
   Dockerfile alpine + python3 + curl). Instalado y arrancado con la API del
   Supervisor; servicios viejos s6 borrados (sin duplicados en el 8787).
   Túnel nuevo anunciado y verificado: `/api/resolver` → **YouTube, 6,5 s**.
   *Pendiente menor:* comprobar tras un reinicio de HA que arranca solo
   (`boot: auto`).

2. **Cookies de YouTube en la VPS** — ✅ **HECHO (18/12)**: cuenta de reparto
   creada (perfil «Profile 1» de Chrome del Mac), cookies exportadas con
   `utilidades/exportar-cookies-youtube.py` (solo dominio youtube.com,
   permisos 600) a `datos/youtube-cookies.txt` en la VPS. `motor/fuentes.py`
   las usa en búsqueda y resolución (sin el fichero, no cambia nada).
   *Para renovar (si Google las caduca):* re-ejecutar el script en el Mac y
   volver a subirlas — sin contraseña no hay renovación automática.
   *Ojo al reconstruir la VPS:* hace falta `python3 -m pip install
   --break-system-packages yt-dlp-ejs` (solver de retos de YouTube) y el
   arreglo del detector de QuickJS (quickjs no admite --version).
   Coste . (Opción descartada: guardar su contraseña para auto-login — Google
   lo bloquea con cápcha.)

3. **Despliegue de la tele 4.3.53** — ya commiteado y con suite completa en
   verde (124): falta `git pull` + `systemctl restart soundds` en la VPS y
   verificar `version.txt`. Es la precarga de la tele (abrir lista → 3 primeras
   resueltas, siguiente en paralelo, direcciones compartidas).

4. **Prueba de punta a punta** — reproducir la «Lista personalizada 1» de
   estela completa (web y tele): comprobar que ya NO suena otra canción ni
   salta a los 30 s.

5. **Revisar los 400** — ✅ **RESUELTO (18/12)**: `casaEstado()` en
   `js/app.js` mandaba `POST` con `{}` («guardar» vacío) en vez de `GET`;
   el servidor respondía 400 y el panel se tragaba el error (por eso no
   pintaba «vivo/configurado»). Arreglado: ahora manda GET. Pendiente de
   desplegar con la 4.3.54.

Opcional (decidido 18/12: **deferido**): qué hacer cuando SOLO haya audición
de 30 s — dejarlo como está hasta ver si con las cookies vuelve a haber audio
completo siempre; luego se decide si suena igual o se avisa y no suena.
