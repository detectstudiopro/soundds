#!/bin/bash
# SoundDS — RESOLVEDOR DE CASA EN LA PI (24/7, sin depender del Mac).
#
# Vive en /config/resolvedor/ de la Pi (Home Assistant OS, addon SSH):
#   arrancar-pi.sh   este guion (vigila el túnel y avisa al servidor)
#   casa.env         TOKEN, CLAVE y BASE_URL (permisos 600)
#   cloudflared      binario linux-arm64 oficial
#   utilidades/resolvedor-casa.py + motor/ (fuentes.py, yt_dlp, plataformas)
#
# Lo arranca el servicio s6 del addon SSH (/etc/services.d/resolvedor/run).
# Si el addon SSH se actualiza y se pierde el servicio, se reinstala con:
#   mkdir -p /etc/services.d/resolvedor
#   printf '#!/usr/bin/with-contenv bash\nexec /bin/bash /config/resolvedor/arrancar-pi.sh\n' \
#     > /etc/services.d/resolvedor/run && chmod +x /etc/services.d/resolvedor/run
#
# OJO: HA manda. El resolvedor es 1 solo hilo, con semáforo de 1 en 1 y
# picos de RAM medidos de ~81 MB (12/12/2026): no debe notarse en la casa.
set -u

# Si el addon SSH se actualizó y perdió Python, se reinstala solo.
command -v python3 >/dev/null 2>&1 || apk add --no-cache python3

BASE="/config/resolvedor"
PUERTO="${PUERTO:-8787}"
CF="$BASE/cloudflared"

if [ -f "$BASE/casa.env" ]; then
  # shellcheck disable=SC1091
  . "$BASE/casa.env"
fi
: "${TOKEN:?falta TOKEN en $BASE/casa.env}"
: "${CLAVE:?falta CLAVE en $BASE/casa.env}"
BASE_URL="${BASE_URL:-https://soundds.duckdns.org}"

avisar() {
  local url="$1" intento resp
  for intento in 1 2 3; do
    resp="$(curl -s -m 20 -X POST "$BASE_URL/api/resolver-casa-auto" \
      -H "Content-Type: application/json" \
      -d "{\"clave\":\"$CLAVE\",\"url\":\"$url\",\"token\":\"$TOKEN\"}" 2>/dev/null)"
    echo "[pi] aviso al servidor ($intento): ${resp:-sin respuesta}"
    case "${resp:-}" in
      *'"ok": true'*|*'"ok":true'*) return 0 ;;
    esac
    sleep 15
  done
  return 1
}

python3 "$BASE/utilidades/resolvedor-casa.py" --token "$TOKEN" --puerto "$PUERTO" &
PID_LOCAL=$!
echo "[pi] resolvedor local en http://127.0.0.1:$PUERTO"

"$CF" tunnel --url "http://127.0.0.1:$PUERTO" --no-autoupdate \
  > "$BASE/tunel.log" 2>&1 &
PID_TUNEL=$!

URL=""
for _ in $(seq 1 30); do
  sleep 2
  URL="$(grep -o 'https://[a-z0-9.-]*trycloudflare.com' "$BASE/tunel.log" 2>/dev/null | head -1)"
  [ -n "$URL" ] && break
done

if [ -z "$URL" ]; then
  echo "[pi] sin dirección de túnel; reintento en 10 s"
  kill $PID_LOCAL $PID_TUNEL 2>/dev/null
  sleep 10
  exec "$0" "$@"
fi

echo "[pi] túnel: $URL"
avisar "$URL"

PARANDO=0
parar() {
  PARANDO=1
  kill $PID_LOCAL $PID_TUNEL 2>/dev/null
  exit 0
}
trap parar INT TERM

# VIGILANCIA: si el túnel se cae, el script se reabre entero (dirección
# nueva avisada al servidor). Así la Pi no necesita que nadie la mire.
wait $PID_TUNEL
if [ "$PARANDO" = 1 ]; then exit 0; fi
echo "[pi] el túnel se ha caído: lo reabro…"
kill $PID_LOCAL 2>/dev/null
sleep 2
exec "$0" "$@"
