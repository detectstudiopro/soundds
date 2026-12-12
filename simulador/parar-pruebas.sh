#!/bin/bash
# Para la instancia de PRUEBA de SoundDS (y solo ella).
# No toca producción ni otros proyectos.

set -u
PUERTO="${1:-8951}"

# Busca el proceso que escucha en ese puerto y lo para.
PID=$(lsof -ti tcp:"$PUERTO" -sTCP:LISTEN 2>/dev/null || true)
if [ -z "$PID" ]; then
  echo "No había nada escuchando en el puerto $PUERTO."
  exit 0
fi

echo "Parando SoundDS de prueba (PID $PID, puerto $PUERTO)…"
kill "$PID" 2>/dev/null || true
sleep 1
if lsof -ti tcp:"$PUERTO" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "Aún seguía arriba: forzando la parada."
  kill -9 "$PID" 2>/dev/null || true
fi
echo "Parado."