#!/bin/bash
# SoundDS — Script de rollback para OuiHeberg
#
# Uso: bash ROLLBACK-SCRIPT.sh [dry-run]
#
 dry-run: muestra los comandos sin ejecutarlos

set -e  # Salir en caso de error

# Configuración
RAIZ="/home/container"
SOUNDDS_DIR="$RAIZ/soundds"
BACKUP_DIR="$RAIZ/backups_soundds"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
DRY_RUN=${1:-false}

# Colores para salida
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log() {
    echo -e "${GREEN}[$(date '+%F %T')] $1${NC}"
}

warn() {
    echo -e "${YELLOW}[$(date '+%F %T')] $1${NC}"
}

error() {
    echo -e "${RED}[$(date '+%F %T')] $1${NC}"
    exit 1
}

# Verificar si es dry-run
if [ "$DRY_RUN" = "dry-run" ]; then
    log "MODO DRY-RUN: solo se muestran los comandos, no se ejecuta nada"
    DRY_RUN=true
fi

log "=== INICIANDO ROLLBACK DE SOUNDS ==="

# 1. Verificar acceso al contenedor
log "Verificando acceso al contenedor..."
if [ "$DRY_RUN" = false ]; then
    ssh -o BatchMode=yes -o ConnectTimeout=5 $USER@$HOST "echo 'Acceso OK'" || error "No se puede acceder al contenedor. Verificar credenciales."
else
    echo "ssh -o BatchMode=yes -o ConnectTimeout=5 $USER@$HOST \"echo 'Acceso OK'\""
fi

# 2. Verificar que SoundDS está funcionando (para poder detenerlo)
log "Verificando que SoundDS está funcionando..."
if [ "$DRY_RUN" = false ]; then
    # Verificar si el proceso está activo
    SOUND_PID=$(ssh $USER@$HOST "cat $SOUNDDS_DIR/soundds.pid 2>/dev/null || echo ''")
    if [ -n "$SOUND_PID" ]; then
        log "SoundDS detectado con PID: $SOUND_PID"
    else
        warn "No se encontró archivo de PID de SoundDS. Buscando proceso manualmente..."
        SOUND_PID=$(ssh $USER@$HOST "ps aux | grep 'servidor.py' | grep -v grep | awk '{print \$2}' | head -1 || echo ''")
        if [ -n "$SOUND_PID" ]; then
            log "SoundDS encontrado con PID: $SOUND_PID"
        else
            warn "No se encontró proceso de SoundDS. Continuando con rollback..."
        fi
    fi
else
    echo "ssh \$USER@\$HOST \"cat \$SOUNDDS_DIR/soundds.pid 2>/dev/null || echo ''\""
    echo "ssh \$USER@\$HOST \"ps aux | grep 'servidor.py' | grep -v grep | awk '{print \\$2}' | head -1 || echo ''\""
fi

# 3. Detener SoundDS
log "Deteniendo SoundDS..."
if [ "$DRY_RUN" = false ]; then
    if [ -n "$SOUND_PID" ]; then
        ssh $USER@$HOST "kill -9 $SOUND_PID 2>/dev/null || true"
        log "SoundDS detenido (PID: $SOUND_PID)"
    else
        warn "No se pudo detener SoundDS (no se encontró PID)"
    fi
else
    echo "ssh \$USER@\$HOST \"kill -9 \$SOUND_PID 2>/dev/null || true\""
fi

# 4. Eliminar archivo de PID
log "Eliminando archivo de PID..."
if [ "$DRY_RUN" = false ]; then
    ssh $USER@$HOST "rm -f $SOUNDDS_DIR/soundds.pid"
else
    echo "ssh \$USER@\$HOST \"rm -f \$SOUNDDS_DIR/soundds.pid\""
fi

# 5. Restaurar arranque original (SkateDS)
log "Restaurando arranque original (SkateDS)..."
if [ "$DRY_RUN" = false ]; then
    # En el panel de OuiHeberg, esto se haría manualmente
    ssh $USER@$HOST "echo '#!/bin/bash' > $RAIZ/startup.sh"
    ssh $USER@$HOST "echo '/usr/local/bin/python $RAIZ/app.py' >> $RAIZ/startup.sh"
    ssh $USER@$HOST "chmod +x $RAIZ/startup.sh"
    log "Arranque restaurado: /usr/local/bin/python $RAIZ/app.py"
else
    echo "ssh \$USER@\$HOST \"echo '#!/bin/bash' > \$RAIZ/startup.sh\""
    echo "ssh \$USER@\$HOST \"echo '/usr/local/bin/python \$RAIZ/app.py' >> \$RAIZ/startup.sh\""
    echo "ssh \$USER@\$HOST \"chmod +x \$RAIZ/startup.sh\""
fi

# 6. Verificar SkateDS
log "Verificando SkateDS..."
if [ "$DRY_RUN" = false ]; then
    # Esperar a que SkateDS se recupere si fue afectado
    sleep 5
    SKATE_CHECK=$(ssh $USER@$HOST "curl -s -m 5 http://127.0.0.1:8206/ || echo 'error'")
    if [[ $SKATE_CHECK == *"200"* ]]; then
        log "SkateDS OK: $SKATE_CHECK"
    else
        warn "SkateDS no responde: $SKATE_CHECK. Puede requerir reinicio manual."
    fi
else
    echo "ssh \$USER@\$HOST \"curl -s -m 5 http://127.0.0.1:8206/ || echo 'error'\""
fi

# 7. Opcional: respaldar datos de SoundDS antes de eliminar
log "Respaldo opcional de datos de SoundDS..."
if [ "$DRY_RUN" = false ]; then
    ssh $USER@$HOST "mkdir -p $BACKUP_DIR/soundds-data.$TIMESTAMP"
    ssh $USER@$HOST "cp -a $SOUNDDS_DIR/datos $BACKUP_DIR/soundds-data.$TIMESTAMP/ 2>/dev/null || true"
    log "Datos de SoundDS respaldados en $BACKUP_DIR/soundds-data.$TIMESTAMP"
else
    echo "ssh \$USER@\$HOST \"mkdir -p \$BACKUP_DIR/soundds-data.$TIMESTAMP\""
    echo "ssh \$USER@\$HOST \"cp -a \$SOUNDDS_DIR/datos \$BACKUP_DIR/soundds-data.$TIMESTAMP/ 2>/dev/null || true\""
fi

# 8. Eliminar SoundDS (opcional)
log "Eliminando SoundDS (opcional)..."
if [ "$DRY_RUN" = false ]; then
    read -p "¿Eliminar completamente SoundDS? (s/n): " DELETE_SOUND
    if [[ $DELETE_SOUND =~ ^[Ss]$ ]]; then
        ssh $USER@$HOST "rm -rf $SOUNDDS_DIR"
        log "SoundDS eliminado completamente"
    else
        log "SoundDS conservado en $SOUNDDS_DIR"
    fi
else
    echo "ssh \$USER@\$HOST \"rm -rf \$SOUNDDS_DIR\""
fi

log "=== ROLLBACK COMPLETADO ==="
log "SkateDS debería estar funcionando en https://skateds.duckdns.org"
log "Si SoundDS sigue presente, sus datos están en $BACKUP_DIR/soundds-data.$TIMESTAMP"
log "Para completar el rollback, reinicia el contenedor manualmente si es necesario"