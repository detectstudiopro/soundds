#!/bin/bash
# Reproduce un clip del presentador para revisarlo.
# OJO: afplay se come el primer medio segundo SIEMPRE (es cosa del
# reproductor del Mac, no del fichero: comprobado midiendo el WAV).
# Por eso aquí se añade 1,2 s de silencio SOLO para escuchar; el fichero
# que va a la tele no se toca.
CLIP="$1"
[ -f "$CLIP" ] || { echo "no existe: $CLIP"; exit 1; }
TMP="$TMPDIR/opencode/revisar"; mkdir -p "$TMP"
W="$TMP/$(basename "$CLIP").wav"
afconvert -f WAVE -d LEI16 "$CLIP" "$W" 2>/dev/null || exit 1
python3 - "$W" <<'PY'
import sys, wave
ruta = sys.argv[1]
w = wave.open(ruta)
n, sr, an, sw = w.getnframes(), w.getframerate(), w.getnchannels(), w.getsampwidth()
datos = w.readframes(n); w.close()
o = wave.open(ruta, 'wb')
o.setnchannels(an); o.setsampwidth(sw); o.setframerate(sr)
o.writeframes(b'\x00' * int(sr * 1.2) * an * sw + datos); o.close()
PY
afplay "$W"
