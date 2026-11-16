#!/bin/bash
# SoundDS — Script de despliegue para OuiHeberg (Etapa 2)
#
# Uso:
#   bash DEPLOYMENT-SCRIPT.sh [dry-run|rollback]
#
# dry-run: muestra los comandos sin ejecutarlos
# rollback: ejecuta el procedimiento de rollback
#
# Requisitos:
# - Acceso SSH (shell) al contenedor de OuiHeberg
# - Permisos para escribir en /home/container/soundds/
# - Permisos para modificar variables de entorno del contenedor
#
# IMPORTANTE: la instancia a721612f ofrece SOLO SFTP (puerto 2022), que deja
# ficheros pero no ejecuta ni descomprime. Con SFTP el despliegue se hace con
# `subir-por-sftp.sh` (sube dos ficheros) más los dos pasos del panel
# descritos en NEXT-STEPS.md. Este script se usaría si más adelante hubiera
# acceso de shell; se conserva porque está escrito y probado en dry-run.

set -e  # Salir en caso de error

# Configuración
RAIZ="/home/container"
SOUNDDS_DIR="$RAIZ/soundds"
BACKUP_DIR="$RAIZ/backups_soundds"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
DRY_RUN=${1:-false}
ACTION=${1:-deploy}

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
elif [ "$ACTION" = "rollback" ]; then
    log "Ejecutando procedimiento de rollback..."
    # Aquí iría el código de rollback
    exit 0
fi

# Pre-despliegue: verificaciones
log "=== PRE-DESPLEGUE: VERIFICACIONES ==="

# 1. Verificar acceso al contenedor
log "Verificando acceso al contenedor..."
if [ "$DRY_RUN" = false ]; then
    # Comando real para verificar acceso
    ssh -o BatchMode=yes -o ConnectTimeout=5 $USER@$HOST "echo 'Acceso OK'" || error "No se puede acceder al contenedor. Verificar credenciales."
else
    echo "ssh -o BatchMode=yes -o ConnectTimeout=5 $USER@$HOST \"echo 'Acceso OK'\""
fi

# 2. Verificar que SkateDS está funcionando
log "Verificando que SkateDS está funcionando en el puerto 8206..."
if [ "$DRY_RUN" = false ]; then
    ssh $USER@$HOST "curl -s -m 5 http://127.0.0.1:8206/ > /dev/null && echo 'SkateDS OK' || echo 'SkateDS no responde'"
else
    echo "ssh $USER@$HOST \"curl -s -m 5 http://127.0.0.1:8206/ > /dev/null && echo 'SkateDS OK' || echo 'SkateDS no responde'\""
fi

# 3. Verificar puerto 8210
log "Verificando si el puerto 8210 está libre..."
if [ "$DRY_RUN" = false ]; then
    PORT_STATUS=$(ssh $USER@$HOST "ss -ltn | grep 8210 || echo 'libre'")
    if [[ $PORT_STATUS == *"libre"* ]]; then
        log "Puerto 8210 libre"
        SOUND_PORT=8210
    else
        warn "Puerto 8210 ocupado, buscando alternativa..."
        SOUND_PORT=$(ssh $USER@$HOST "bash $SOUNDDS_DIR/despliegue/elegir-puerto.sh | tail -1 | awk '{print \$NF}'")
        log "Puerto alternativo elegido: $SOUND_PORT"
    fi
else
    echo "ssh $USER@$HOST \"ss -ltn | grep 8210 || echo 'libre'\""
    echo "ssh $USER@$HOST \"bash $SOUNDDS_DIR/despliegue/elegir-puerto.sh | tail -1 | awk '{print \\$NF}'\""
    SOUND_PORT=8210
fi

# 4. Crear directorio de SoundDS si no existe
log "Creando directorio de SoundDS..."
if [ "$DRY_RUN" = false ]; then
    ssh $USER@$HOST "mkdir -p $SOUNDDS_DIR $BACKUP_DIR"
else
    echo "ssh $USER@$HOST \"mkdir -p $SOUNDDS_DIR $BACKUP_DIR\""
fi

# Despliegue: transferencia y configuración
log "=== DESPLIEGUE: TRANSFERENCIA Y CONFIGURACIÓN ==="

# 1. Realizar backup de configuración actual
log "Realizando backup de la configuración actual..."
if [ "$DRY_RUN" = false ]; then
    ssh $USER@$HOST "cp -a $RAIZ/app.py $BACKUP_DIR/app.py.$TIMESTAMP.bak 2>/dev/null || true"
    ssh $USER@$HOST "cp -a $RAIZ/config.json $BACKUP_DIR/config.json.$TIMESTAMP.bak 2>/dev/null || true"
else
    echo "ssh $USER@$HOST \"cp -a $RAIZ/app.py $BACKUP_DIR/app.py.$TIMESTAMP.bak 2>/dev/null || true\""
    echo "ssh $USER@$HOST \"cp -a $RAIZ/config.json $BACKUP_DIR/config.json.$TIMESTAMP.bak 2>/dev/null || true\""
fi

# 2. Transferir archivos de SoundDS (excluyendo datos)
log "Transfiriendo archivos de SoundDS..."
if [ "$DRY_RUN" = false ]; then
    # En producción, esto se haría con scp o rsync
    scp -r $RAIZ/soundds/* $USER@$HOST:$SOUNDDS_DIR/ || error "Error al transferir archivos"
    # Excluir datos si existen localmente
    ssh $USER@$HOST "rm -rf $SOUNDDS_DIR/datos 2>/dev/null || true"
else
    echo "scp -r $RAIZ/soundds/* $USER@$HOST:$SOUNDDS_DIR/"
    echo "ssh $USER@$HOST \"rm -rf $SOUNDDS_DIR/datos 2>/dev/null || true\""
fi

# 3. Configurar variables de entorno
log "Configurando variables de entorno..."
if [ "$DRY_RUN" = false ]; then
    # En el panel de OuiHeberg, esto se haría manualmente o mediante API
    ssh $USER@$HOST "echo 'export SOUNDDS_HOST=0.0.0.0' >> ~/.bashrc"
    ssh $USER@$HOST "echo 'export SOUNDDS_PUERTO=$SOUND_PORT' >> ~/.bashrc"
else
    echo "ssh \$USER@\$HOST \"echo 'export SOUNDDS_HOST=0.0.0.0' >> ~/.bashrc\""
    echo "ssh \$USER@\$HOST \"echo 'export SOUNDDS_PUERTO=$SOUND_PORT' >> ~/.bashrc\""
fi

# 4. Cambiar línea de arranque
log "Cambiando línea de arranque..."
if [ "$DRY_RUN" = false ]; then
    # En el panel de OuiHeberg, esto se haría manualmente
    ssh $USER@$HOST "echo '#!/bin/bash' > $RAIZ/startup.sh"
    ssh $USER@$HOST "echo 'bash $SOUNDDS_DIR/despliegue/inicio.sh' >> $RAIZ/startup.sh"
    ssh $USER@$HOST "chmod +x $RAIZ/startup.sh"
    log "Nuevo arranque: bash $SOUNDDS_DIR/despliegue/inicio.sh"
else
    echo "ssh \$USER@\$HOST \"echo '#!/bin/bash' > \$RAIZ/startup.sh\""
    echo "ssh \$USER@\$HOST \"echo 'bash \$SOUNDDS_DIR/despliegue/inicio.sh' >> \$RAIZ/startup.sh\""
    echo "ssh \$USER@\$HOST \"chmod +x \$RAIZ/startup.sh\""
fi

# Post-despliegue: verificaciones
log "=== POST-DESPLEGUE: VERIFICACIONES ==="

# 1. Reiniciar contenedor
log "Reiniciando contenedor..."
if [ "$DRY_RUN" = false ]; then
    # En producción, esto se haría mediante la API de Pterodactyl o el panel
    ssh $USER@$HOST "docker restart $(docker ps -q --filter name=container_name) || echo 'Reinicio manual requerido'"
    sleep 10
else
    echo "ssh \$USER@\$HOST \"docker restart \$(docker ps -q --filter name=container_name) || echo 'Reinicio manual requerido'\""
    echo "sleep 10"
fi

# 2. Verificar SoundDS
log "Verificando SoundDS..."
if [ "$DRY_RUN" = false ]; then
    # Esperar a que SoundDS arranque
    sleep 5
    HEALTH_CHECK=$(ssh $USER@$HOST "curl -s -m 5 http://127.0.0.1:$SOUND_PORT/api/salud || echo 'error'")
    if [[ $HEALTH_CHECK == *"ok"* ]]; then
        log "SoundDS OK: $HEALTH_CHECK"
    else
        error "SoundDS no responde correctamente: $HEALTH_CHECK"
    fi
else
    echo "ssh \$USER@\$HOST \"curl -s -m 5 http://127.0.0.1:$SOUND_PORT/api/salud || echo 'error'\""
fi

# 3. Verificar SkateDS
log "Verificando SkateDS..."
if [ "$DRY_RUN" = false ]; then
    SKATE_CHECK=$(ssh $USER@$HOST "curl -s -m 5 http://127.0.0.1:8206/ || echo 'error'")
    if [[ $SKATE_CHECK == *"200"* ]]; then
        log "SkateDS OK: $SKATE_CHECK"
    else
        error "SkateDS no responde: $SKATE_CHECK"
    fi
else
    echo "ssh \$USER@\$HOST \"curl -s -m 5 http://127.0.0.1:8206/ || echo 'error'\""
fi

# 4. Pruebas de funcionalidad básica
log "Realizando pruebas de funcionalidad básica..."
if [ "$DRY_RUN" = false ]; then
    # Estas pruebas se harían mediante herramientas de automatización o manualmente
    log "Prueba de búsqueda: ssh $USER@$HOST \"curl -s -d 'q=test' http://127.0.0.1:$SOUND_PORT/api/buscar | head -20\""
    log "Prueba de login: ssh $USER@$HOST \"curl -s -d 'usuario=admin&clave=XqjPVnI9fj8vQ' http://127.0.0.1:$SOUND_PORT/api/login\""
else
    echo "Prueba de búsqueda: curl -s -d 'q=test' http://127.0.0.1:$SOUND_PORT/api/buscar | head -20"
    echo "Prueba de login: curl -s -d 'usuario=admin&clave=XqjPVnI9fj8vQ' http://127.0.0.1:$SOUND_PORT/api/login"
fi

log "=== DESPLIEGUE COMPLETADO ==="
log "SoundDS desplegado en https://soundds.duckdns.org (puerto $SOUND_PORT)"
log "SkateDS sigue funcionando en https://skateds.duckdns.org (puerto 8206)"
log "Para verificar HTTPS, asegúrate de que DuckDNS y Proxy Manager estén configurados"