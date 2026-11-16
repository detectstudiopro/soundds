#!/bin/bash
# Rollback de SoundDS: lo retira SIN tocar SkateDS.
# Se ejecuta en el servidor (Etapa 2) o en local para probar el procedimiento.
# 1) Para el proceso de SoundDS (por su pid guardado en soundds.pid).
# 2) Vuelve a dejar el arranque de SkateDS como estaba.
# 3) No borra nada de SkateDS ni sus datos.
RAIZ="${RAIZ:-/home/container}"
PID="$RAIZ/soundds/soundds.pid"
echo "[rollback] parando SoundDS…"
[ -f "$PID" ] && kill "$(cat "$PID")" 2>/dev/null && echo "  proceso $(cat "$PID") parado"
rm -f "$PID"
echo "[rollback] SkateDS no se ha tocado (sigue con su arranque original)."
echo "[rollback] Si cambiaste el arranque del panel, déjalo en:"
echo "           /usr/local/bin/python /home/container/app.py"
echo "[rollback] Los datos de SoundDS quedan en soundds/datos (bórralos solo si quieres."
