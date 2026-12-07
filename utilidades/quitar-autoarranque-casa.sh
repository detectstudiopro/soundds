#!/bin/bash
# Quitar el autoarranque del resolvedor de casa (Mac).
set -u
SERVICIO="com.soundds.resolvedorcasa"
PLIST="$HOME/Library/LaunchAgents/$SERVICIO.plist"
launchctl unload "$PLIST" 2>/dev/null
rm -f "$PLIST"
echo "Autoarranque quitado. Mientras tanto, el resolvedor que esté corriendo seguirá hasta que cierres su terminal."
