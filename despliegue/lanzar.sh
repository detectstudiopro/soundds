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

RAIZ="${RAIZ:-/}"
LOG="$RAIZ/logs/soundds.log"

log() { echo "[lanzar $(date '+%F %T')] $*" | tee -a "$LOG" 2>/dev/null || echo "[lanzar $(date '+%F %T')] $*"; }

# --- DÓNDE ESTÁ SOUNDDS DE VERDAD ---
# Se deduce de la posición de ESTE script: si está en /soundds/despliegue/,
# entonces SoundDS es /soundds. Es el mismo criterio que usa `inicio.sh`
# (`DIR="$(cd "$(dirname "$0")/.." && pwd)"`), que es el que funciona aquí.
#
# Antes ponía `$RAIZ/soundds`, y con la RAIZ por omisión eso era
# /home/container/soundds: una carpeta que en este servidor NO EXISTE (comprobado
# por SFTP el 23/11/2026: SoundDS vive en /soundds). Por eso el paquete se subía
# bien —el servidor lo confirmaba byte a byte— y SoundDS seguía en la versión
# vieja: el lanzador no encontraba dónde descomprimir y salía con «ERROR: falta
# … tras la extracción» sin haber tocado nada.
AQUI="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd)"
DIR="$(cd "$AQUI/.." 2>/dev/null && pwd)"
if [ ! -f "$DIR/servidor.py" ]; then
  for CAND in /soundds /home/container/soundds; do
    [ -f "$CAND/servidor.py" ] && { DIR="$CAND"; break; }
  done
fi

# El paquete se busca AL LADO de este script; si no está, junto a SoundDS.
PAQUETE=""
for CAND in "$AQUI/soundds-paquete.tar.gz" "$DIR/soundds-paquete.tar.gz" \
            "$RAIZ/soundds-paquete.tar.gz"; do
  [ -f "$CAND" ] && { PAQUETE="$CAND"; break; }
done

# --- DÓNDE DEJAR EL RESPALDO Y EL TEMPORAL ---
# La raíz del contenedor puede ser de SOLO LECTURA (comprobado en local el
# 23/11/2026: con `$RAIZ/.soundds-…` el mkdir fallaba y la instalación entera
# se abortaba). Se elige el primer sitio donde se pueda escribir de verdad.
BASE_TMP=""
for CAND in "$RAIZ" "$DIR/.." "${TMPDIR:-/tmp}"; do
  [ -z "$CAND" ] && continue
  P="$CAND/.soundds-tmp"
  if mkdir -p "$P" 2>/dev/null && [ -w "$P" ]; then BASE_TMP="$P"; break; fi
done
[ -z "$BASE_TMP" ] && BASE_TMP="${TMPDIR:-/tmp}"
ANTERIOR="$BASE_TMP/codigo-anterior"
TMP="$BASE_TMP/descomprimiendo"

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
  rm -rf "$ANTERIOR"
  mkdir -p "$ANTERIOR"
  if [ -f "$DIR/servidor.py" ]; then
    ( cd "$DIR" && tar -cf - --exclude=./datos --exclude=./puerto.txt . 2>/dev/null ) \
      | ( cd "$ANTERIOR" && tar -xf - 2>/dev/null )
  fi
  # Se extrae en un temporal y se copia encima, para no dejar una
  # instalación a medias si algo falla a mitad del proceso.
  # (TMP ya está definido arriba, en BASE_TMP)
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