#!/bin/bash
# Còpia de referència (27/12/2026, auditoria): el script viu a
# /srv/apps/soundds/soundds-sync.sh a la VPS, sense trackejar, i el
# crida soundds-sync.timer cada minut. Si es perd (git clean -fd),
# restaurar-lo des d'aquí a l'arrel de l'app i chmod +x.
cd /srv/apps/soundds
LOG=/var/log/soundds-sync.log
PREV=$(cat version.txt 2>/dev/null || echo '')
git fetch origin main 2>&1 >> "$LOG" || echo "$(date): fetch failed" >> "$LOG"
git reset --hard origin/main 2>&1 >> "$LOG"
CUR=$(cat version.txt)
if [ "$CUR" != "$PREV" ]; then
    echo "$(date): version ${PREV:-none} to ${CUR:-none} -> restart" >> "$LOG"
    systemctl restart soundds
else
    echo "$(date): no version change" >> "$LOG"
fi
