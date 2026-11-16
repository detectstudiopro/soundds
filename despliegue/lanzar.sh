#!/bin/bash
# SoundDS — arranque dentro del contenedor de OuiHeberg (Pterodactyl).
#
# Existe porque la subida se hace por SFTP, y SFTP no sabe descomprimir ni
# ejecutar: solo deja ficheros. Así que este script es el que abre el paquete
# y deja SoundDS funcionando, y es también lo que se pone en el campo
# «Startup Command» del panel.
#
# Uso (panel de OuiHeberg → Startup → Startup Command):
#   bash /home/container/soundds-lanzar.sh
#
# Si SoundDS ya está descomprimido, se salta la extracción y arranca directo.
# Si algo va mal, no toca SkateDS: lo peor que puede pasar es que SoundDS no
# arranque, y eso queda en /home/container/logs/soundds.log.
#
# Variables (panel → Startup → variables de entorno):
#   RAIZ            raíz del contenedor (por omisión /home/container)
#   SOUNDDS_PUERTO  puerto de SoundDS. Si no se pone: puerto.txt o 8210.
#   SOUNDDS_HOST    0.0.0.0 para que entre el proxy (por omisión).

RAIZ="${RAIZ:-/home/container}"
LOG="$RAIZ/logs/soundds.log"

log() { echo "[lanzar $(date '+%F %T')] $*" | tee -a "$LOG" 2>/dev/null || echo "[lanzar $(date '+%F %T')] $*"; }

DIR="$RAIZ/soundds"
PAQUETE="$RAIZ/soundds-paquete.tar.gz"

# 1) Descomprimir SOLO si hace falta (nunca sobre una instalación ya hecha).
if [ ! -f "$DIR/servidor.py" ]; then
  if [ -f "$PAQUETE" ]; then
    log "descomprimiendo el paquete de SoundDS en $DIR"
    mkdir -p "$DIR"
    # Se extrae en un temporal y se mueve, para no dejar una instalación a
    # medias si algo falla a mitad del proceso.
    TMP="$RAIZ/.soundds-descomprimiendo"
    rm -rf "$TMP"
    mkdir -p "$TMP"
    if tar -xzf "$PAQUETE" -C "$TMP"; then
      mv "$TMP"/* "$TMP"/.[!.]* "$DIR"/ 2>/dev/null
      rmdir "$TMP" 2>/dev/null
      log "paquete descomprimido: $(find "$DIR" -type f 2>/dev/null | wc -l | tr -d ' ') ficheros"
    else
      log "ERROR: no se pudo descomprimir $PAQUETE ( SkateDS no se ha tocado)"
      rm -rf "$TMP"
      exit 0
    fi
  else
    log "AVISO: no encuentro ni $DIR/servidor.py ni $PAQUETE: no hay nada que arrancar."
  fi
else
  log "SoundDS ya estaba instalado en $DIR: se arranca sin descomprimir."
fi

# 2) Delegar en el lanzador de siempre (arranca SkateDS igual que ahora y
#    SoundDS además, con supervisión independiente).
if [ -f "$DIR/despliegue/inicio.sh" ]; then
  exec bash "$DIR/despliegue/inicio.sh"
fi
log "ERROR: falta $DIR/despliegue/inicio.sh tras la extracción."
exit 0