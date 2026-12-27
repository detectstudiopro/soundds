# Auditoria 27/12/2026 — arreglos (SoundDS)

Auditoria externa de només lectura verificada punt per punt.
Errors de l'informe: la VPS és Time4VPS (no OuiHeberg, cancel·lat).

## 2. Backups a Google Drive — PENDENT DE REAUTORITZACIÓ D'ALBERT

- Token OAuth de rclone caducat/revocat des del 26/12/2026
  (`invalid_grant`): la pujada diària de la BD de SoundDS a
  drive:mds/soundds falla des de llavors (també SkateDS/LibraryDS).
  La còpia local sí es fa: soundds-20261226.db i -20261227.db a
  /srv/backups. Les dues còpies de rclone.conf tenen el token mort.
- Preparat `/srv/backups/reconnectar-drive.sh`: Albert l'executa,
  autoritza amb el seu compte de Google, i el script puja les
  còpies del 26 i 27/12 de les tres apps. rclone.conf a 600.

## Desplegament: soundds-sync.sh guardat al repo

- L'auditoria assenyalava que `soundds-sync.sh` (timer cada minut,
  fetch + reset --hard, reinici si canvia version.txt) viu sense
  trackejar a /srv/apps/soundds: un `git clean -fd` el perdria.
- Còpia de referència guardada a `despliegue/soundds-sync.sh`
  d'aquest repo, amb instruccions de restauració. El script viu
  no s'ha tocat; producció segueix 5.0.4 sincronitzada amb GitHub.

## Tancament Drive — FET I VERIFICAT (27/12/2026, ~07:30 CET)

- Albert va afegir `http://127.0.0.1:53682/` als URI de
  redireccionament del client OAuth propi i va publicar l'app
  (de «Proves» a «Producció»: era la causa de la caducitat als
  7 dies; el client per defecte de rclone donava
  `rate_limit_exceeded` i es va descartar).
- Reautoritzat amb `reconnectar-drive-mobil.sh` (enllaç a Safari
  + adreça d'error enganxada al xat; callback HTTP 200). Token
  nou desat i sincronitzat a les dues `rclone.conf` (600).
- Pujades i verificades a Drive (`drive:mds/`) les còpies del
  26 i 27/12 de SoundDS, SkateDS i LibraryDS (6 fitxers,
  llistat rclone confirmat amb mides).
- Cron 03:30/03:45 reprèn la pujada diària automàtica.
  Pendent: confirmar la primera pujada automàtica (28/12).
