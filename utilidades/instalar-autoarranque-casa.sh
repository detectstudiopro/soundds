#!/bin/bash
# SoundDS — DEJAR EL RESOLVEDOR DE CASA EN AUTOARRANQUE (Mac).
#
# Hace dos cosas:
#   1. comprueba que el script puede avisar solo al servidor (clave + URL)
#   2. instala un lanzador de macOS (launchd) que arranca el resolvedor
#      y el túnel CADA VEZ QUE ENCIENDES EL MAC, en segundo plano
#
# Uso:
#   bash utilidades/instalar-autoarranque-casa.sh
#   SOUNDDS_URL=https://soundds.duckdns.org bash utilidades/instalar-autoarranque-casa.sh
#
# Para quitarlo: bash utilidades/quitar-autoarranque-casa.sh
set -u

AQUI="$(cd "$(dirname "$0")/.." && pwd)"
RUTA_CONFIG="$HOME/.soundds-casa.conf"
SERVICIO="com.soundds.resolvedorcasa"
PLIST="$HOME/Library/LaunchAgents/$SERVICIO.plist"

echo "== SoundDS · autoarranque del resolvedor de casa ===================="

# --- 1. los datos que hacen falta -------------------------------------
if [ ! -f "$RUTA_CONFIG" ]; then
  cat > "$RUTA_CONFIG" <<'EOF'
# Configuración del resolvedor de casa de SoundDS (permisos 600).
# SOUNDDS_URL: la dirección de tu SoundDS (donde avisa del túnel nuevo).
# SOUNDDS_CLAVE: la «Clave de autoarranque» que pusiste en Admin → Sistema.
SOUNDDS_URL=""
SOUNDDS_CLAVE=""
EOF
  chmod 600 "$RUTA_CONFIG"
  echo "· He creado $RUTA_CONFIG (permisos 600)."
fi

. "$RUTA_CONFIG" 2>/dev/null || true

SOUNDDS_URL="${SOUNDDS_URL:-}"
if [ -z "$SOUNDDS_URL" ]; then
  SOUNDDS_URL="https://soundds.duckdns.org"
  sed -i '' "s|^SOUNDDS_URL=.*|SOUNDDS_URL=\"$SOUNDDS_URL\"|" "$RUTA_CONFIG" 2>/dev/null || true
fi

if [ -z "${SOUNDDS_CLAVE:-}" ]; then
  echo
  echo "· Falta la CLAVE de autoarranque (la pusiste en Admin → Sistema →"
  echo "  Resolvedor de casa). Pégala aquí y pulsa Enter:"
  printf "   Clave: "
  read -r CLAVE_TECLADA
  if [ -n "$CLAVE_TECLADA" ]; then
    SOUNDDS_CLAVE="$CLAVE_TECLADA"
    sed -i '' "s|^SOUNDDS_CLAVE=.*|SOUNDDS_CLAVE=\"$CLAVE_TECLADA\"|" "$RUTA_CONFIG" 2>/dev/null || true
  fi
fi
if [ -z "${SOUNDDS_CLAVE:-}" ]; then
  echo "· Sin clave no se puede avisar solo al servidor. Vuelve cuando la tengas."
  echo "  (Puedes ponerla a mano en $RUTA_CONFIG)"
  exit 1
fi
echo "· URL: $SOUNDDS_URL"
echo "· Clave: guardada (${#SOUNDDS_CLAVE} caracteres)"

# --- 2. el lanzador de macOS ------------------------------------------
LOG="$HOME/Library/Logs/soundds-casa.log"
mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"

cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>$SERVICIO</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/bash</string>
    <string>$AQUI/utilidades/arrancar-resolvedor-casa.sh</string>
  </array>
  <key>EnvironmentVariables</key>
  <dict>
    <key>SOUNDDS_URL</key>
    <string>$SOUNDDS_URL</string>
    <key>SOUNDDS_CLAVE</key>
    <string>$SOUNDDS_CLAVE</string>
    <key>PATH</key>
    <string>/Library/Frameworks/Python.framework/Versions/3.14/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
  </dict>
  <key>RunAtLoad</key>
  <true/>
  <key>KeepAlive</key>
  <true/>
  <key>StandardOutPath</key>
  <string>$LOG</string>
  <key>StandardErrorPath</key>
  <string>$LOG</string>
</dict>
</plist>
EOF

launchctl unload "$PLIST" 2>/dev/null
if launchctl load "$PLIST" 2>/dev/null; then
  echo
  echo "· LISTO. El resolvedor arrancará solo cada vez que enciendas el Mac."
  echo "· Ahora mismo ya lo he arrancado (dale unos segundos)."
  echo "· Registro: $LOG"
else
  echo "· No se ha podido cargar el lanzador. Pruébalo a mano con:"
  echo "  launchctl load $PLIST"
  exit 1
fi

echo
echo "==============================================================="
echo "  Ya no tienes que hacer nada más: enciendes el Mac y funciona."
echo "  (Para quitarlo: bash utilidades/quitar-autoarranque-casa.sh)"
echo "==============================================================="