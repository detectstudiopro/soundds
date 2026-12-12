#!/bin/bash
# SoundDS — comando de arranque unificado para OuiHeberg (Pterodactyl).
#
# DIFERENCIA SOBRE EL OLD (inicio.sh): antes de arrancar, DESCOMPRIME el
# paquete .tar.gz que esté junto a este script (igual que hace lanzar.sh).
# Así un reinicio activa soundds-paquete.tar.gz sin que se asegure manual.
#
# Order importante (con lo que quedaba oscuro en otras versiones):
#   1) Descomprimir el paquete (sin tocar datos/).
#   2) SkateDS igual que siempre: /usr/local/bin/python $RAIZ/app.py.
#   3) SoundDS en el puerto 8210, supervisión de ambos.
#
# Variables (panel → Startup / variables):
#   SOUNDDS_PUERTO  puerto de SoundDS (por defecto 8210, SkateDS 8206).
#   SOUNDDS_HOST    0.0.0.0 (por defecto) para que entre el proxy.
#
# Uso (dentro del contenedor): bash inicio-combinado.sh

# --- DÓNDE ESTÁ SOUNDDS (deducido de su posición, no de hipótesis) ---
AQUI="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
DIR="$(cd "$AQUI/.." && pwd)"
[ -f "$DIR/servidor.py" ] || { echo "no encuentro $DIR/servidor.py" >&2; exit 1; }

log() { echo "[$(date '+%F %T')] $*"; }

# --- 1) Descomprimir el paquete que trae el SFTP ---
# LOGS: el MISMO directorio que usa inicio.sh ($RAIZ/logs; por omisión
# /home/container/logs). La versión anterior escribía en $AQUI/../logs, es
# decir /home/container/soundds/logs: esa carpeta NO existe en el contenedor.
# Como bash resuelve la redirección antes de ejecutar el comando, el `tar`
# moría con «No such file or directory» y el paquete nunca se descomprimía.
RAIZ="${RAIZ:-/home/container}"
LOG_DEST=""
for CAND_LOGS in "$RAIZ/logs" "$AQUI/../logs" "/tmp"; do
  if mkdir -p "$CAND_LOGS" 2>/dev/null && [ -w "$CAND_LOGS" ]; then
    LOG_DEST="$CAND_LOGS/soundds.log"
    break
  fi
done
[ -n "$LOG_DEST" ] || log "aviso: sin carpeta de logs escribible; se informa solo por consola"

PAQ=""
for CAND in "$AQUI/soundds-paquete.tar.gz" "$DIR/soundds-paquete.tar.gz"; do
  if [ -f "$CAND" ]; then PAQ="$CAND"; break; fi
done
if [ -n "$PAQ" ]; then
  log "paquete detectado: $PAQ (registro: ${LOG_DEST:-consola})"
  mkdir -p "$DIR"
  # datos/ queda SIEMPRE fuera de la extracción: ni se sobrescribe ni se borra.
  if [ -n "$LOG_DEST" ]; then
    tar -xzf "$PAQ" -C "$DIR" \
      --exclude='./datos' --exclude='./datos/*' \
      --exclude='datos'  --exclude='datos/*' 2>>"$LOG_DEST"
    TAR_COD=$?
  else
    tar -xzf "$PAQ" -C "$DIR" \
      --exclude='./datos' --exclude='./datos/*' \
      --exclude='datos'  --exclude='datos/*'
    TAR_COD=$?
  fi
  if [ "$TAR_COD" -eq 0 ]; then
    log "paquete descomprimido en $DIR (datos/ intacto)"
  else
    log "ERROR: tar terminó con código $TAR_COD; NO se ha activado el paquete"
  fi
  # La marca de versión: verificamos qué dice version.txt del paquete
  VER_PAQ=$(tar -xzOf "$PAQ" ./version.txt 2>/dev/null | tr -d '\r\n')
  [ -n "$VER_PAQ" ] || VER_PAQ=$(tar -xzOf "$PAQ" version.txt 2>/dev/null | tr -d '\r\n')
  log "version del paquete: ${VER_PAQ:-no identificada}"
  if [ -n "$VER_PAQ" ] && [ -f "$DIR/version.txt" ]; then
    VER_LOCAL=$(cat "$DIR/version.txt" | tr -d '\n')
    if [ "$VER_PAQ" != "$VER_LOCAL" ]; then
      log "versión distinta: $VER_LOCAL -> $VER_PAQ (descomprimido)."
    else
      log "paquete igual a la versión en disco ($VER_LOCAL)."
    fi
  fi
fi

# --- 2)-3) Arranque (copiado de inicio.sh, igual semántica) ---
exec bash "$AQUI/inicio.sh"
