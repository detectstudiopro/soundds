#!/bin/bash
# Levanta SoundDS en modo PRUEBA, con datos separados de los reales y con
# límite de recursos, para no cargar el Mac (i5 1,6 GHz / 8 GB).
#
# Uso:  bash simulador/levantar-pruebas.sh [puerto]
# Parar: bash simulador/parar-pruebas.sh  (o Ctrl+C)
#
# No toca producción. No usa los datos de casa: SOUNDDS_DATOS apunta a
# simulador/datos-sim/, que es la carpeta desechable del simulador.

set -u
AQUI="$(cd "$(dirname "$0")/.." && pwd)"
PUERTO="${1:-8951}"
DATOS="$AQUI/simulador/datos-sim"

mkdir -p "$DATOS"

# Límite de memoria para el proceso (150 MB llegan de sobra para SoundDS).
ulimit -v 307200 2>/dev/null || true

cd "$AQUI"
echo "SoundDS en PRUEBA en http://127.0.0.1:$PUERTO"
echo "  datos : $DATOS  (desechable, no son los de casa)"
echo "  motor : simulado (sin salir a internet)"
echo "  parar : bash simulador/parar-pruebas.sh"
echo

SOUNDDS_DATOS="$DATOS" \
SOUNDDS_MOTOR_SIMULADO="$AQUI/tests/simulado" \
SOUNDDS_HOST=127.0.0.1 \
SOUNDDS_ADMIN_CLAVE="${SOUNDDS_ADMIN_CLAVE:-PruebaLocal-2026}" \
exec python3 servidor.py "$PUERTO"