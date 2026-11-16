#!/bin/bash
# SoundDS — Script de diagnóstico para verificar estado del despliegue

# Configuración
RAIZ="/home/container"
SOUNDDS_DIR="$RAIZ/soundds"
LOGS_DIR="$RAIZ/logs"

# Colores
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log() {
    echo -e "${GREEN}[DIAGNOSTIC] $1${NC}"
}

warn() {
    echo -e "${YELLOW}[DIAGNOSTIC] $1${NC}"
}

error() {
    echo -e "${RED}[DIAGNOSTIC] $1${NC}"
}

echo "======================================================"
echo "SoundDS — Diagnóstico del despliegue"
echo "======================================================"

# 1. Verificar procesos
echo -e "\n1. PROCESOS ACTIVOS:"
ps aux | grep -E "(python|servidor)" | grep -v grep || echo "No se encontraron procesos de Python/SoundDS"

# 2. Verificar puertos
echo -e "\n2. PUERTOS ABIERTOS:"
ss -ltn 2>/dev/null || netstat -ltn 2>/dev/null | grep -E "8206|8210" || echo "No se pudo verificar puertos"

# 3. Verificar directorios
echo -e "\n3. DIRECTORIOS:"
if [ -d "$SOUNDDS_DIR" ]; then
    log "Directorio SoundDS: $SOUNDDS_DIR"
    echo "  - servidor.py: $(ls -la $SOUNDDS_DIR/servidor.py 2>/dev/null | awk '{print $5, $6, $7, $8}')"
    echo "  - motor/yt_dlp: $(ls -la $SOUNDDS_DIR/motor/yt_dlp 2>/dev/null | awk 'NR==1{print $5, $6, $7, $8}')"
    echo "  - despliegue/: $(ls -la $SOUNDDS_DIR/despliegue/ 2>/dev/null | wc -l | xargs echo 'archivos')"
else
    error "Directorio SoundDS no encontrado: $SOUNDDS_DIR"
fi

if [ -d "$LOGS_DIR" ]; then
    log "Directorio logs: $LOGS_DIR"
    echo "  - soundds.log: $(ls -la $LOGS_DIR/soundds.log 2>/dev/null | awk '{print $5, $6, $7, $8}')"
    echo "  - skateds.log: $(ls -la $LOGS_DIR/skateds.log 2>/dev/null | awk '{print $5, $6, $7, $8}')"
else
    warn "Directorio logs no encontrado: $LOGS_DIR"
fi

# 4. Verificar variables de entorno
echo -e "\n4. VARIABLES DE ENTORNO:"
env | grep -E "(SOUNDDS|PYTHON)" || echo "No se encontraron variables SOUNDDS/PYTHON"

# 5. Verificar servicios
echo -e "\n5. SERVICIOS:"
echo "SoundDS:"
curl -s -m 5 http://127.0.0.1:8210/api/salud 2>/dev/null || echo "SoundDS no responde en 8210"
curl -s -m 5 http://127.0.0.1:8210/api/salud 2>/dev/null | grep -o '"ok":true' || echo "SoundDS no responde correctamente"

echo -e "\nSkateDS:"
curl -s -m 5 http://127.0.0.1:8206/ 2>/dev/null | head -1 || echo "SkateDS no responde en 8206"

# 6. Verificar recursos
echo -e "\n6. RECURSOS:"
echo "RAM libre: $(free -h 2>/dev/null | awk '/Mem:/ {print $7}' || echo 'no disponible')"
echo "Disco libre: $(df -h $RAIZ 2>/dev/null | awk 'NR==2 {print $4}' || echo 'no disponible')"

# 7. Verificar logs recientes
echo -e "\n7. LOGS RECIENTES (últimas 5 líneas):"
if [ -f "$LOGS_DIR/soundds.log" ]; then
    echo "SoundDS:"
    tail -n 5 $LOGS_DIR/soundds.log 2>/dev/null | sed 's/^/  /'
else
    warn "Log de SoundDS no encontrado"
fi

if [ -f "$LOGS_DIR/skateds.log" ]; then
    echo -e "\nSkateDS:"
    tail -n 5 $LOGS_DIR/skateds.log 2>/dev/null | sed 's/^/  /'
else
    warn "Log de SkateDS no encontrado"
fi

# 8. Verificar datos
echo -e "\n8. DATOS:"
if [ -d "$SOUNDDS_DIR/datos" ]; then
    echo "  - soundds.db: $(ls -la $SOUNDDS_DIR/datos/soundds.db 2>/dev/null | awk '{print $5}')"
    echo "  - usuarios.json: $(ls -la $SOUNDDS_DIR/datos/usuarios.json 2>/dev/null | awk '{print $5}')"
    echo "  - config.json: $(ls -la $SOUNDDS_DIR/datos/config.json 2>/dev/null | awk '{print $5}')"
else
    warn "Directorio datos no encontrado: $SOUNDDS_DIR/datos"
fi

echo -e "\n======================================================"
echo "Diagnóstico completado"
echo "======================================================"