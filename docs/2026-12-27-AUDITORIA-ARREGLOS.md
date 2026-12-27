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
