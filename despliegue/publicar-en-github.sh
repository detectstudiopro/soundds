#!/bin/bash
# PUBLICAR UNA VERSIÓN NUEVA EN GITHUB — un solo mando.
#
# Hace tres cosas, en este orden:
#   1. sincroniza la copia pública con el árbol de trabajo
#   2. comprueba que no se haya colado nada privado (y si se cuela, PARA)
#   3. hace el commit con la versión de turno y lo sube a GitHub
#
# Uso:  bash despliegue/publicar-en-github.sh
set -e
ORIGEN="$(cd "$(dirname "$0")/.." && pwd)"
DESTINO="${SOUNDDS_PUBLICO:-$HOME/MusicDetectStudio/soundds-publico}"

cd "$ORIGEN"
bash despliegue/preparar-publico.sh

VERSION="$(cat version.txt | tr -d '[:space:]')"
echo
echo "Versión que se publica: $VERSION"

# --- el cinturón de seguridad: si algo privado se coló, aquí muere ---
PROHIBIDO=("datos" "audio" "despliegue" "docs" "pruebas" "simulador" "lab")
for p in "${PROHIBIDO[@]}"; do
  if [ -e "$DESTINO/$p" ]; then
    echo
    echo "  ¡ALTO! En la copia pública hay '$p', que es privado."
    echo "  No se publica nada. Avisa a quien mantiene SoundDS."
    exit 1
  fi
done
if ls "$DESTINO"/*.tar.gz >/dev/null 2>&1; then
  echo "  ¡ALTO! Hay un paquete .tar.gz en la copia pública."; exit 1
fi
if grep -rqE "soundds-duckdns|ouiheberg|~/.soundds-despliegue" "$DESTINO" --include="*.sh" --include="*.py" --include="*.md" 2>/dev/null; then
  echo "  ¡ALTO! Hay datos del servidor propio en algún fichero."; exit 1
fi
echo "  revisión de privacidad: limpia"

cd "$DESTINO"
if [ -z "$(git status --short)" ]; then
  echo "  No hay nada nuevo que publicar."
  exit 0
fi

git add -A
git commit -q -m "SoundDS $VERSION"
git push -q origin HEAD

echo
echo "  Publicado en GitHub: SoundDS $VERSION"
git log --oneline | head -3