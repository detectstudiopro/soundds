#!/bin/bash
# SoundDS — arranque del servidor de desarrollo con supervisión.
#
# El servidor se cayó varias veces durante el desarrollo (el sistema terminaba
# el proceso). En lugar de levantarlo a mano cada vez, este script:
#   · lo arranca,
#   · si se cae, lo vuelve a levantar AUTOMÁTICAMENTE,
#   · apunta en el log la hora y el motivo de cada caída.
#
# No es para producción: en producción el supervisor es del sistema (systemd
# o el panel de OuiHeberg). Para desarrollo basta.
#
# Uso:  ./arrancar.sh            (puerto 8901)
#       PUERTO=8902 ./arrancar.sh

cd "$(dirname "$0")"
PUERTO="${PUERTO:-8901}"
LOG="${LOG:-/tmp/soundds.log}"

# Un solo supervisor a la vez.
for pid in $(lsof -ti:$PUERTO 2>/dev/null); do kill -9 "$pid" 2>/dev/null; done
sleep 1

echo "[arrancar] SoundDS en el puerto $PUERTO — log en $LOG"
INTENTO=0
while true; do
  INTENTO=$((INTENTO + 1))
  echo "[arrancar] $(date '+%F %T') arranque #$INTENTO" >> "$LOG"
  python3 -u servidor.py "$PUERTO" >> "$LOG" 2>&1
  CODIGO=$?
  echo "[arrancar] $(date '+%F %T') el servidor se detuvo (código $CODIGO). Reiniciando en 3 s." >> "$LOG"
  sleep 3
done