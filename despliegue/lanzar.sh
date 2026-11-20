#!/bin/bash
# SoundDS — arranque dentro del contenedor de OuiHeberg (Pterodactyl).
#
# Existe porque la subida se hace por SFTP, y SFTP no sabe descomprimir ni
# ejecutar: solo deja ficheros. Así que este script es el que abre el paquete
# y deja SoundDS funcionando, y es también lo que se pone en el campo
# «Startup Command» del panel.
#
# Uso (panel de OuiHeberg → Startup → Startup Command):
#   bash /home/container/soundds-lanzar.sh
#
# Si SoundDS ya está descomprimido con la MISMA versión del paquete, arranca
# directo; si el paquete trae una versión distinta, se descomprime encima
# (sin tocar nunca datos/, que es la base de datos y los usuarios de la
# familia). Si algo va mal, no toca SkateDS: lo peor que puede pasar es que
# SoundDS no arranque, y eso queda en /home/container/logs/soundds.log.
#
# Variables (panel → Startup → variables de entorno):
#   RAIZ            raíz del contenedor (por omisión /home/container)
#   SOUNDDS_PUERTO  puerto de SoundDS. Si no se pone: puerto.txt o 8210.
#   SOUNDDS_HOST    0.0.0.0 para que entre el proxy (por omisión).

RAIZ="${RAIZ:-/home/container}"
LOG="$RAIZ/logs/soundds.log"

log() { echo "[lanzar $(date '+%F %T')] $*" | tee -a "$LOG" 2>/dev/null || echo "[lanzar $(date '+%F %T')] $*"; }

DIR="$RAIZ/soundds"
PAQUETE="$RAIZ/soundds-paquete.tar.gz"

# 1) Descomprimir cuando toque: la primera vez, o cuando llega un paquete
#    DISTINTO al que hay instalado.
#
#    La comparación se hace por TAMAÑO del paquete, no por su versión: sacar
#    la versión de dentro del tar (tar -O) no funciona igual en todos los
#    tars, y cuando no devuelve nada la extracción se quedaba sin hacer y en
#    producción se quedaba la versión vieja para siempre. El tamaño basta y
#    sobra: cambia en cada paquete nuevo.
#
#    La carpeta datos/ (usuarios, base de datos, música subida) NUNCA se toca:
#    es del servidor, no viene en el paquete.
TAM_PAQUETE=$(wc -c < "$PAQUETE" 2>/dev/null | tr -d '[:space:]')
MARCA="$DIR/.paquete-instalado"
YA_INSTALADO=0
if [ -f "$DIR/servidor.py" ] && [ -f "$MARCA" ] \
   && [ "$(cat "$MARCA" 2>/dev/null | tr -d '[:space:]')" = "$TAM_PAQUETE" ]; then
  YA_INSTALADO=1
fi

if [ "$YA_INSTALADO" = "1" ]; then
  log "SoundDS ya tiene este paquete instalado: se arranca sin descomprimir."
elif [ -f "$PAQUETE" ]; then
  log "descomprimiendo el paquete de SoundDS ($TAM_PAQUETE bytes) en $DIR"
  mkdir -p "$DIR"
  # UNA sola copia del código anterior, por si hay que volver atrás. Se hace
  # con una tubería de tar para no copiar datos/ (la música de la casa puede
  # ser grande y no hay por qué duplicarla).
  rm -rf "$RAIZ/.soundds-codigo-anterior"
  mkdir -p "$RAIZ/.soundds-codigo-anterior"
  if [ -f "$DIR/servidor.py" ]; then
    ( cd "$DIR" && tar -cf - --exclude=./datos --exclude=./puerto.txt . 2>/dev/null ) \
      | ( cd "$RAIZ/.soundds-codigo-anterior" && tar -xf - 2>/dev/null )
  fi
  # Se extrae en un temporal y se copia encima, para no dejar una
  # instalación a medias si algo falla a mitad del proceso.
  TMP="$RAIZ/.soundds-descomprimiendo"
  rm -rf "$TMP"
  mkdir -p "$TMP"
  if tar -xzf "$PAQUETE" -C "$TMP" 2>/dev/null; then
    rm -rf "$TMP/datos"          # por si el paquete la trajera: no se pisa
    ( cd "$TMP" && tar -cf - . 2>/dev/null ) | ( cd "$DIR" && tar -xf - 2>/dev/null )
    rm -rf "$TMP"
    echo "$TAM_PAQUETE" > "$MARCA"
    log "paquete descomprimido: $(find "$DIR" -type f 2>/dev/null | wc -l | tr -d ' ') ficheros"
  else
    log "ERROR: no se pudo descomprimir $PAQUETE (SkateDS no se ha tocado)"
    rm -rf "$TMP"
    exit 0
  fi
else
  log "AVISO: no encuentro el paquete $PAQUETE."
fi

# 2) Delegar en el lanzador de siempre (arranca SkateDS igual que ahora y
#    SoundDS además, con supervisión independiente).
if [ -f "$DIR/despliegue/inicio.sh" ]; then
  exec bash "$DIR/despliegue/inicio.sh"
fi
log "ERROR: falta $DIR/despliegue/inicio.sh tras la extracción."
exit 0