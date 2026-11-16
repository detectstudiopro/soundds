#!/bin/bash
# SoundDS — Script de verificación de estado del despliegue

# Configuración
RAIZ="/home/container"
SOUNDDS_DIR="$RAIZ/soundds"
LOGS_DIR="$RAIZ/logs"

# Colores
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log() {
    echo -e "${GREEN}[OK] $1${NC}"
}

error() {
    echo -e "${RED}[ERROR] $1${NC}"
}

warn() {
    echo -e "${YELLOW}[ADVERTENCIA] $1${NC}"
}

check() {
    local description="$1"
    local command="$2"
    local expected="$3"
    
    if eval "$command" >/dev/null 2>&1; then
        log "$description: ✓"
        return 0
    else
        error "$description: ✗"
        return 1
    fi
}

echo "======================================================"
echo "SoundDS — Verificación de estado del despliegue"
echo "======================================================"

# 1. Verificar directorio principal
check "Directorio SoundDS" "[ -d '$SOUNDDS_DIR' ]" "true"
check "Servidor.py" "[ -f '$SOUNDDS_DIR/servidor.py' ]" "true"
check "Motor yt-dlp" "[ -d '$SOUNDDS_DIR/motor/yt_dlp' ]" "true"
check "Script de inicio" "[ -f '$SOUNDDS_DIR/despliegue/inicio.sh' ]" "true"

# 2. Verificar procesos
check "Proceso SoundDS" "ps aux | grep 'servidor.py' | grep -v grep" "found"
check "Proceso SkateDS" "ps aux | grep 'app.py' | grep -v grep" "found"

# 3. Verificar puertos
check "Puerto SoundDS" "ss -ltn | grep 8210" "found"
check "Puerto SkateDS" "ss -ltn | grep 8206" "found"

# 4. Verificar servicios
check "Salud SoundDS" "curl -s 'http://127.0.0.1:8210/api/salud' | grep -q '\"ok\":true'" "true"
check "SkateDS accesible" "curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8206/ | grep -q '200'" "true"

# 5. Verificar variables de entorno
check "Variable SOUNDDS_HOST" "env | grep -q 'SOUNDDS_HOST=0.0.0.0'" "true"
check "Variable SOUNDDS_PUERTO" "env | grep -q 'SOUNDDS_PUERTO='" "true"

# 6. Verificar datos
check "Base de datos" "[ -f '$SOUNDDS_DIR/datos/soundds.db' ]" "true"
check "Usuarios" "[ -f '$SOUNDDS_DIR/datos/usuarios.json' ]" "true"
check "Configuración" "[ -f '$SOUNDDS_DIR/datos/config.json' ]" "true"

# 7. Verificar logs
check "Log SoundDS" "[ -f '$LOGS_DIR/soundds.log' ]" "true"
check "Log SkateDS" "[ -f '$LOGS_DIR/skateds.log' ]" "true"

# 8. Verificar recursos
echo -e "\nRecursos utilizados:"
echo "RAM SoundDS: $(ps -o rss= -p $(pgrep -f "servidor.py" | head -1) 2>/dev/null | awk '{printf "%.1f MB", $1/1024}' || echo 'no disponible')"
echo "RAM SkateDS: $(ps -o rss= -p $(pgrep -f "app.py" | head -1) 2>/dev/null | awk '{printf "%.1f MB", $1/1024}' || echo 'no disponible')"
echo "Disco SoundDS: $(du -sh $SOUNDDS_DIR/datos 2>/dev/null | cut -f1 || echo 'no disponible')"

# 9. Verificar versión
echo -e "\nVersiones:"
VERSION_SOUNDS=$(curl -s 'http://127.0.0.1:8210/api/salud' 2>/dev/null | grep -o '"version":"[^"]*"' | cut -d'"' -f4 || echo 'no disponible')
echo "SoundDS: $VERSION_SOUNDS"

# 10. Resumen
echo -e "\n======================================================"
echo "Resumen del estado:"
OK_COUNT=$(grep -c "\[OK\]" <<< "$(echo "$0")" || echo "0")
ERROR_COUNT=$(grep -c "\[ERROR\]" <<< "$(echo "$0")" || echo "0")
WARN_COUNT=$(grep -c "\[ADVERTENCIA\]" <<< "$(echo "$0")" || echo "0")

echo "Elementos verificados: $((OK_COUNT + ERROR_COUNT + WARN_COUNT))"
echo "  - OK: $OK_COUNT"
echo "  - Errores: $ERROR_COUNT"
echo "  - Advertencias: $WARN_COUNT"

if [ "$ERROR_COUNT" -eq 0 ]; then
    log "¡El despliegue de SoundDS está operativo!"
    if [ "$WARN_COUNT" -gt 0 ]; then
        warn "Hay algunas advertencias que revisar."
    fi
else
    error "Hay errores que necesitan ser corregidos."
    echo "Consultar el log de errores: tail -n 20 $LOGS_DIR/soundds.log"
fi

echo "======================================================"