#!/bin/bash
# SoundDS — lanzador para OuiHeberg (Pterodactyl), conviviendo con SkateDS.
#
# SkateDS se arranca EXACTAMENTE como hasta ahora:
#     /usr/local/bin/python $RAIZ/app.py
# SoundDS se arranca además: otro proceso, otro puerto, otra carpeta, otra
# base de datos y supervisión independiente. Si uno cae, se levanta solo; un
# fallo de SoundDS NO afecta a SkateDS.
#
# Variables (panel de OuiHeberg → Startup / pestaña de variables):
#   RAIZ            raíz del contenedor (por omisión /home/container)
#   SOUNDDS_PUERTO  puerto de SoundDS. Si no se pone, se usa puerto.txt
#                   (lo escribe elegir-puerto.sh) o 8210.
#   SOUNDDS_HOST   0.0.0.0 para que entre el proxy.
#
# Uso:  bash inicio.sh                    (dentro del contenedor)
#       RAIZ=/tmp/prueba bash inicio.sh  (prueba local)

RAIZ="${RAIZ:-/home/container}"
APP="$RAIZ/app.py"
DIR="$(cd "$(dirname "$0")/.." && pwd)"          # …/soundds
LOGS="$RAIZ/logs"
mkdir -p "$LOGS" "$DIR/datos"

# --- puerto: variable → puerto.txt → 8210 ---
if [ -z "$SOUNDDS_PUERTO" ]; then
  [ -f "$DIR/puerto.txt" ] && SOUNDDS_PUERTO="$(cat "$DIR/puerto.txt")"
fi
SOUNDDS_PUERTO="${SOUNDDS_PUERTO:-8210}"
if [ "$SOUNDDS_PUERTO" = "8206" ]; then
  echo "[inicio] 8206 es el puerto de SkateDS: usa otro (p. ej. 8210)."
  exit 1
fi
export SOUNDDS_HOST="${SOUNDDS_HOST:-0.0.0.0}"

log() { echo "[$(date '+%F %T')] $*"; }

parar() {
  log "deteniendo los dos servicios…"
  [ -n "$PID_SK" ] && kill "$PID_SK" 2>/dev/null
  [ -n "$PID_SD" ] && kill "$PID_SD" 2>/dev/null
  wait 2>/dev/null
  log "listo."
  exit 0
}
trap parar SIGTERM SIGINT

# --- SkateDS: igual que siempre, PERO sin duplicarlo ---
# Si en el puerto 8206 ya responde alguien (el panel de OuiHeberg arranca
# SkateDS por su cuenta, o ya lo levantó otro lanzador), NO se arranca otro:
# duplicarlo daría conflicto de puerto y ruido en los logs. Se supervisea el
# que ya está.
if curl -s -m 3 -o /dev/null "http://127.0.0.1:8206/" 2>/dev/null; then
  log "SkateDS ya está respondiendo en el 8206: no se arranca otro (se supervisa el que hay)."
  PID_SK=""
  SKATE_SUPERVISADO=1
else
  SKATE_SUPERVISADO=0
  if [ -f "$APP" ]; then
    log "arrancando SkateDS (como siempre): python $APP"
    /usr/local/bin/python "$APP" >> "$LOGS/skateds.log" 2>&1 &
    PID_SK=$!
  else
    log "AVISO: no encuentro $APP y el 8206 no responde (prueba local sin SkateDS)."
  fi
fi

# --- SoundDS: exige que el puerto esté libre, si no, no arranca a medias ---
python3 -c "
import socket, sys
s = socket.socket()
try:
    s.bind(('0.0.0.0', int(sys.argv[1])))
except OSError:
    sys.exit(1)
sys.exit(0)" "$SOUNDDS_PUERTO" || {
  log "El puerto $SOUNDDS_PUERTO está ocupado: SoundDS no arranca (SkateDS sigue)."
  log "Ejecuta elegir-puerto.sh para escoger uno libre."
  SOUNDDS_PUERTO=""
}
if [ -n "$SOUNDDS_PUERTO" ]; then
  log "arrancando SoundDS en el puerto $SOUNDDS_PUERTO"
  python3 "$DIR/servidor.py" "$SOUNDDS_PUERTO" >> "$LOGS/soundds.log" 2>&1 &
  PID_SD=$!
  echo "$PID_SD" > "$DIR/soundds.pid"
  log "salud: http://127.0.0.1:$SOUNDDS_PUERTO/api/salud"
fi

log "SkateDS pid=${PID_SK:-—} · SoundDS pid=${PID_SD:-—}"

# --- supervisión: levanta solo el que se caiga ---
while true; do
  if [ "$SKATE_SUPERVISADO" = "0" ] && [ -n "$PID_SK" ] && ! kill -0 "$PID_SK" 2>/dev/null; then
    log "SkateDS (levantado por mí) se detuvo: levantándolo de nuevo."
    /usr/local/bin/python "$APP" >> "$LOGS/skateds.log" 2>&1 &
    PID_SK=$!
  fi
  if [ -n "$PID_SD" ] && ! kill -0 "$PID_SD" 2>/dev/null; then
    log "SoundDS se detuvo: levantándolo de nuevo (SkateDS no se toca)."
    python3 "$DIR/servidor.py" "$SOUNDDS_PUERTO" >> "$LOGS/soundds.log" 2>&1 &
    PID_SD=$!
    echo "$PID_SD" > "$DIR/soundds.pid"
  fi
  sleep 5
done
