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
PY="${PYTHON:-python3}"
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

# --- 5. avisar al servidor, si se le dan los datos ---------------------
#   SOUNDDS_URL=https://soundds.duckdns.org SOUNDDS_ADMIN_TOKEN=... bash …
if [ -n "${SOUNDDS_URL:-}" ]; then
  echo "· Avisando al servidor ($SOUNDDS_URL)…"
  curl -s -m 15 -X POST "$SOUNDDS_URL/api/admin/resolver-casa" \
    -H "Content-Type: application/json" \
    -H "X-SoundDS-Token: ${SOUNDDS_ADMIN_TOKEN:-}" \
    -d "{\"accion\":\"guardar\",\"url\":\"$URL\",\"token\":\"$TOKEN\"}" \
    && echo "  (hecho)" || echo "  (no ha podido: ponlo a mano en el panel)"
fi

echo
echo "· Todo listo. Ctrl+C para parar (el resolvedor y el túnel se cierran)."

parar() {
  echo
  echo "· Parando…"
  kill $PID_LOCAL $PID_TUNEL 2>/dev/null
  exit 0
}
trap parar INT TERM
wait