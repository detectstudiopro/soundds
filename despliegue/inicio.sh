#!/bin/bash
# SoundDS — lanzador para OuiHeberg (Pterodactyl), conviviendo con SkateDS.
#
# SkateDS se arranca EXACTAMENTE como hasta ahora:
#     /usr/local/bin/python /home/container/app.py
# SoundDS se arranca además, con su propio puerto, su propio directorio y su
# propia supervisión. Si uno se cae, se levanta solo; si se cae SoundDS,
# SkateDS no se entera.
#
# Variables (en el panel de OuiHeberg, pestaña "Startup"):
#   SOUNDDS_PUERTO   puerto interno de SoundDS (por omisión 8210)
#   SOUNDDS_HOST     0.0.0.0 para que entre el proxy (no cambiar)
#
# Uso:  bash inicio.sh          (arranca los dos)
#       SOUNDDS_PUERTO=8215 bash inicio.sh

cd "$(dirname "$0")/.."            # /home/container/soundds
RAIZ=/home/container
LOGS="$RAIZ/logs"
mkdir -p "$LOGS" "$RAIZ/soundds/datos"

PUERTO="${SOUNDDS_PUERTO:-8210}"
export SOUNDDS_HOST="${SOUNDDS_HOST:-0.0.0.0}"

log() { echo "[$(date '+%F %T')] $*"; }

parar() {
  log "deteniendo los dos servicios…"
  [ -n "$PID_SK" ] && kill "$PID_SK" 2>/dev/null
  [ -n "$PID_SD" ] && kill "$PID_SD" 2>/dev/null
  wait 2>/dev/null
  log "listo, hasta luego."
  exit 0
}
trap parar SIGTERM SIGINT

log "arrancando SkateDS (como siempre): /usr/local/bin/python app.py"
/usr/local/bin/python "$RAIZ/app.py" >> "$LOGS/skateds.log" 2>&1 &
PID_SK=$!

log "arrancando SoundDS en el puerto $PUERTO"
python3 "$PWD/servidor.py" "$PUERTO" >> "$LOGS/soundds.log" 2>&1 &
PID_SD=$!

log "SkateDS pid=$PID_SK · SoundDS pid=$PID_SD"
log "salud de SoundDS: http://127.0.0.1:$PUERTO/api/salud"

# Supervisión: el que se caiga se levanta, el otro sigue.
while true; do
  if ! kill -0 "$PID_SK" 2>/dev/null; then
    log "¡SkateDS se detuvo! levantándolo de nuevo."
    /usr/local/bin/python "$RAIZ/app.py" >> "$LOGS/skateds.log" 2>&1 &
    PID_SK=$!
  fi
  if ! kill -0 "$PID_SD" 2>/dev/null; then
    log "¡SoundDS se detuvo! levantándolo de nuevo (SkateDS no se toca)."
    python3 "$PWD/servidor.py" "$PUERTO" >> "$LOGS/soundds.log" 2>&1 &
    PID_SD=$!
  fi
  sleep 5
done
