#!/bin/bash
# Sincroniza la copia PÚBLICA con el árbol de trabajo de SoundDS.
#
# La copia vive FUERA del árbol de trabajo (~/MusicDetectStudio/soundds-publico):
# así ni se empaqueta al desplegar ni se mezcla con lo privado. Y conserva su
# .git, que es el que está conectado a GitHub.
#
# Qué se queda fuera, y por qué:
#   .git/                    el git de la copia (esto NUNCA se toca)
#   datos/                   usuarios, claves, historial y letras reales
#   despliegue/              procedimientos de subida al servidor propio
#   audio/                   música real con derechos de autor
#   docs/                    notas internas de trabajo
#   motor/yt_dlp/            yt-dlp empaquetado (se instala con pip)
#   *.backup-*, *.antes-*    copias que se dejan al parchear a mano
#
# Uso:  bash despliegue/preparar-publico.sh
set -e
ORIGEN="$(cd "$(dirname "$0")/.." && pwd)"
DESTINO="${SOUNDDS_PUBLICO:-$HOME/MusicDetectStudio/soundds-publico}"

mkdir -p "$DESTINO"

cd "$ORIGEN"
# --delete borra de la copia lo que ya no esté en el árbol de trabajo,
# pero --exclude protege el .git: sin eso perderíamos el repo de GitHub.
rsync -a --delete \
  --exclude='.git/' \
  --exclude='datos/' \
  --exclude='despliegue/' \
  --exclude='audio/' \
  --exclude='docs/' \
  --exclude='pruebas/' \
  --exclude='simulador/' \
  --exclude='lab/' \
  --exclude='motor/yt_dlp/' \
  --exclude='motor/sc_v2/' \
  --exclude='motor/youtubei/' \
  --exclude='motor/newpipe/' \
  --exclude='__pycache__/' \
  --exclude='*.backup-*' \
  --exclude='*.antes-*' \
  --exclude='*.orig' \
  --exclude='*.tar.gz' \
  --exclude='*.pyc' \
  --exclude='.DS_Store' \
  --exclude='._*' \
  --exclude='soundds.pid' \
  ./ "$DESTINO/"

cd "$DESTINO"
CAMBIOS=$(git status --short | wc -l | tr -d ' ')
echo "Copia pública sincronizada: $DESTINO"
echo "  ficheros: $(git ls-files --others --exclude-standard 2>/dev/null | wc -l | tr -d ' ') sin seguimiento"
echo "  cambios por preparar: $CAMBIOS"
if [ "$CAMBIOS" != "0" ]; then
  echo
  echo "  Para publicarlos en GitHub:"
  echo "    bash despliegue/publicar-en-github.sh"
fi