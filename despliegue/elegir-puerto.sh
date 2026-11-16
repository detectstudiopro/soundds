#!/bin/bash
# Elige un puerto interno libre para SoundDS sin tocar el de SkateDS (8206).
# Prueba en orden: 8210, 8215, 8220, 8225, 8901. Deja el elegido en puerto.txt.
# Se ejecuta DENTRO del contenedor (Etapa 2), pero también sirve en local.
cd "$(dirname "$0")/.."
CANDIDATOS="${SOUNDDS_PUERTOS:-8210 8215 8220 8225 8901}"
for p in $CANDIDATOS; do
  [ "$p" = "8206" ] && continue                     # el de SkateDS, nunca
  if python3 -c "
import socket, sys
s = socket.socket()
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
try:
    s.bind(('0.0.0.0', int(sys.argv[1]))); s.close(); sys.exit(0)
except OSError:
    sys.exit(1)" "$p"; then
    echo "$p" > puerto.txt
    echo "Puerto elegido para SoundDS: $p (guardado en puerto.txt)"
    exit 0
  fi
done
echo "No hay ningún puerto libre de la lista: $CANDIDATOS" >&2
exit 1
