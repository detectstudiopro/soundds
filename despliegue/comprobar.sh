#!/bin/bash
# Comprobaciones rápidas del estado de los dos servicios (sin secretos).
PUERTO="${SOUNDDS_PUERTO:-8210}"
echo "=== procesos ==="
ps -o pid,rss,etime,command -C python3 2>/dev/null | head -6
echo "=== puertos abiertos ==="
(ss -ltnp 2>/dev/null || netstat -ltnp 2>/dev/null) | grep -E ":$PUERTO|:8206" || echo "  (ss/netstat no disponibles en el contenedor)"
echo "=== SkateDS ==="
curl -s -m 5 -o /dev/null -w "  skateds.duckdns.org: %{http_code}\n" https://skateds.duckdns.org/ || echo "  sin salida a internet"
echo "=== SoundDS local ==="
curl -s -m 5 "http://127.0.0.1:$PUERTO/api/salud" || echo "  SoundDS no responde en $PUERTO"
echo
curl -s -m 5 "http://127.0.0.1:$PUERTO/api/estado" || true
echo
