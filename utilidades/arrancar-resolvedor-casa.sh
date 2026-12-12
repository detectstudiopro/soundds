#!/bin/bash
# SoundDS — ARRANCAR EL RESOLVEDOR DE CASA (para el Mac de Albert).
#
# Hace tres cosas de un tirón:
#   1. arranca el resolvedor local (utilidades/resolvedor-casa.py)
#   2. abre un túnel gratuito con cloudflared (sin abrir puertos)
#   3. le da la dirección al servidor (Admin → Sistema → Resolvedor de casa)
#
# Uso:
#   bash utilidades/arrancar-resolvedor-casa.sh
#   TOKEN=un-texto-largo-y-secreto bash utilidades/arrancar-resolvedor-casa.sh
#
# Se para con Ctrl+C. Vuelve a avisar al servidor de que ya no está.
set -u

AQUI="$(cd "$(dirname "$0")/.." && pwd)"
# Python QUE VALGA: el yt-dlp del paquete exige Python ≥ 3.11 y el de
# /usr/bin/python3 de macOS es 3.9 → con launchd (PATH mínimo) el resolvedor
# arrancaba pero no resolvía NADA («motor de resolución no disponible»,
# cazado el 12/12/2026). Se prueba en orden y se usa el primero que valga.
PY="${PYTHON:-}"
if [ -z "$PY" ]; then
  for CAND in /Library/Frameworks/Python.framework/Versions/3.14/bin/python3 \
              /opt/homebrew/bin/python3 /usr/local/bin/python3 python3; do
    if command -v "$CAND" >/dev/null 2>&1 \
       && "$CAND" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
      PY="$CAND"; break
    fi
  done
fi
[ -n "$PY" ] || PY="python3"
PUERTO="${PUERTO:-8787}"

echo "== SoundDS · resolvedor de casa ===================================="

# --- 1. cloudflared: el del paquete, el del sistema, o brew -----------
CF="${CLOUDFLARED:-}"
if [ -z "$CF" ]; then
  if [ -x "$AQUI/utilidades/bin/cloudflared" ]; then
    CF="$AQUI/utilidades/bin/cloudflared"
  elif command -v cloudflared >/dev/null 2>&1; then
    CF="cloudflared"
  else
    echo "· cloudflared no está: lo bajo de su página oficial (sin brew ni permisos)…"
    mkdir -p "$AQUI/utilidades/bin"
    ARCH="amd64"
    [ "$(uname -m)" = "arm64" ] && ARCH="arm64"
    URL="https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-darwin-$ARCH.tgz"
    if curl -sL -m 240 -o /tmp/cloudflared.tgz "$URL" \
       && tar -xzf /tmp/cloudflared.tgz -C "$AQUI/utilidades/bin/" cloudflared; then
      chmod +x "$AQUI/utilidades/bin/cloudflared"
      CF="$AQUI/utilidades/bin/cloudflared"
      echo "  → guardado en utilidades/bin/cloudflared"
    fi
  fi
  if [ -z "$CF" ]; then
    echo "· cloudflared no está (es el túnel gratuito de Cloudflare)."
    if command -v brew >/dev/null 2>&1; then
      echo "  Lo instalo con brew (tarda un minuto)…"
      brew install cloudflared && CF="cloudflared" || {
        echo "  No se pudo instalar. Bájalo de:"
        echo "  https://github.com/cloudflare/cloudflared/releases"
        exit 1; }
    else
      echo "  Bájalo de https://github.com/cloudflare/cloudflared/releases"
      exit 1
    fi
  fi
fi
"$CF" --version >/dev/null 2>&1 && echo "· Usando $CF ($("$CF" --version 2>/dev/null | head -1))"


# --- 2. el token: si no se pasa, se recuerda en un fichero --------------
RUTA_TOKEN="$HOME/.soundds-casa-token"
if [ -z "${TOKEN:-}" ]; then
  if [ -f "$RUTA_TOKEN" ]; then
    TOKEN="$(cat "$RUTA_TOKEN")"
  else
    TOKEN="$($PY -c 'import secrets;print(secrets.token_urlsafe(24))')"
    echo "$TOKEN" > "$RUTA_TOKEN"
    chmod 600 "$RUTA_TOKEN"
    echo "· Token nuevo guardado en $RUTA_TOKEN (permisos 600)."
  fi
fi
if [ ${#TOKEN} -lt 16 ]; then
  echo "El token es muy corto. Pasa uno largo:  TOKEN=un-texto-largo bash $0"
  exit 1
fi

# --- 3. el resolvedor local --------------------------------------------
$PY "$AQUI/utilidades/resolvedor-casa.py" --token "$TOKEN" --puerto "$PUERTO" &
PID_LOCAL=$!

echo "· Resolvedor local en http://127.0.0.1:$PUERTO"
echo "· Abriendo túnel…"

"$CF" tunnel --url "http://127.0.0.1:$PUERTO" --no-autoupdate > "$AQUI/utilidades/tunel.log" 2>&1 &
PID_TUNEL=$!

# --- 4. esperar la dirección del túnel --------------------------------
URL=""
for _ in $(seq 1 30); do
  sleep 2
  URL="$(grep -o 'https://[a-z0-9.-]*trycloudflare.com' "$AQUI/utilidades/tunel.log" 2>/dev/null | head -1)"
  [ -n "$URL" ] && break
done

if [ -z "$URL" ]; then
  echo "· No he podido ver la dirección del túnel. Mira utilidades/tunel.log"
  kill $PID_LOCAL $PID_TUNEL 2>/dev/null
  exit 1
fi

echo
echo "==============================================================="
echo "  DIRECCIÓN DEL TÚNEL:  $URL"
echo "  TOKEN (el que ya tienes guardado)"
echo "==============================================================="
echo
echo "· Pega la dirección en SoundDS → Admin → Sistema →"
echo "  «Resolvedor de casa» (el token es el de $RUTA_TOKEN)."
echo

# --- 5. avisar al servidor, ÉL SOLO --------------------------------
# Con la «clave de autoarranque» (Admin → Sistema) el script le escribe la
# dirección nueva al servidor: así no hay que copiar nada a mano cada vez
# que el túnel cambia (Albert, 07/12/2026).
if [ -n "${SOUNDDS_CLAVE:-}" ]; then
  BASE="${SOUNDDS_URL:-https://soundds.duckdns.org}"
  echo "· Avisando a $BASE de la dirección nueva…"
  RESp="$(curl -s -m 20 -X POST "$BASE/api/resolver-casa-auto" \
    -H "Content-Type: application/json" \
    -d "{\"clave\":\"$SOUNDDS_CLAVE\",\"url\":\"$URL\",\"token\":\"$TOKEN\"}" 2>/dev/null)"
  echo "  → ${RESp:-sin respuesta}"
  # Si el servidor no ha aceptado el aviso (está reiniciando, la clave aún no
  # es la buena, la red iba fina…), se REINTENTA en segundo plano. Antes, si
  # fallaba una vez al arrancar el Mac, el resolvedor se quedaba sin
  # anunciar hasta el siguiente reinicio: y sin anuncio no hay música
  # (Albert, 08/12/2026: «que no vuelva a fallar»).
  (
    for intento in 2 3 4 5 6 7 8 9 10 11 12; do
      sleep 300
      case "${RESp:-}" in
        *'"ok": true'*|*'"ok":true'*) exit 0 ;;
      esac
      RESp2="$(curl -s -m 20 -X POST "$BASE/api/resolver-casa-auto" \
        -H "Content-Type: application/json" \
        -d "{\"clave\":\"$SOUNDDS_CLAVE\",\"url\":\"$URL\",\"token\":\"$TOKEN\"}" 2>/dev/null)"
      echo "  · reintento $intento del aviso: ${RESp2:-sin respuesta}"
      case "${RESp2:-}" in
        *'"ok": true'*|*'"ok":true'*) exit 0 ;;
      esac
    done
  ) &
else
  echo "· (Sin clave de autoarranque: copia a mano la dirección en Admin → Sistema.)"
fi

echo
echo "· Todo listo. Ctrl+C para parar (el resolvedor y el túnel se cierran)."

PARANDO=0
parar() {
  PARANDO=1
  echo
  echo "· Parando…"
  kill $PID_LOCAL $PID_TUNEL 2>/dev/null
  exit 0
}
trap parar INT TERM
# VIGILANCIA DEL TÚNEL: si cloudflared se cae, el script entero se reabre
# (nuevo túnel, dirección nueva avisada al servidor). Antes el túnel moría
# en silencio y el resolvedor seguía «vivo» sin que nadie pudiera llegarle
# (08/12/2026: túnel caído 4 días sin que nadie se enterara).
wait $PID_TUNEL
CODIGO=$?
if [ "$PARANDO" = 1 ]; then exit 0; fi
echo "· El túnel se ha caído (código $CODIGO): lo reabro…"
kill $PID_LOCAL 2>/dev/null
sleep 2
exec "$0" "$@"