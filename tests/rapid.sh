#!/bin/bash
# Chequeo RÁPIDO (~1-2 min): lo que se puede romper en un cambio pequeño.
#
# La SUITE COMPLETA (20+ min en el Mac de Albert) se corre SOLO antes de desplegar, una vez por paquete. Para cada paso del camino, esto:
#
#   1. todo el JS compila como módulo (el fallo silencioso más caro);
#   2. todo el Python compila;
#   3. las pruebas de las piezas que se están tocando HOY (IA, mix, changelog, sello Hi-Res, arranque del paquete).
#
# Uso: bash tests/rapid.sh        # desde soundds/
set -u
cd "$(dirname "$0")/.." || exit 1
fallos=0

paso() { printf '\033[1m%s\033[0m\n' "$*"; }
verde() { printf '  \033[32m✓\033[0m %s\n' "$*"; }
rojo()  { printf '  \033[31m✗\033[0m %s\n' "$*"; fallos=$((fallos + 1)); }

paso "1) JavaScript compila (módulo)"
for f in js/*.js lab/*.js; do
  node --input-type=module --check < "$f" 2>/dev/null || { rojo "$f no compila"; continue; }
done
verde "$(ls js/*.js lab/*.js | wc -l | tr -d ' ') ficheros JS"

paso "2) Python compila"
for f in servidor.py motor/*.py; do
  python3 -m py_compile "$f" 2>/dev/null || rojo "$f no compila"
done
verde "servidor.py + motor/"

paso "3) Pruebas de lo que se toca hoy (rápidas)"
python3 tests/test_animo.py >/dev/null 2>&1 && verde "test_animo.py" || rojo "test_animo.py"
for t in tests/test_modo_mix.js tests/test_voto_salto.js tests/test_volumen_equilibrado.js tests/test_temas_default.js tests/test_media_session.js tests/test_espera_cobertura.js tests/test_vistas_disco.js tests/test_audio_precarga.js tests/test_intro.js tests/test_anterior.js tests/test_buscar_inicio.js tests/test_primera_cancion.js tests/test_cola_top10.js tests/test_saltar_intro.js tests/test_mix_sidefind.js tests/test_paritat_478_479.js tests/test_aeri.js tests/test_compartir_sin_cobertura.js tests/test_login_tv.js tests/test_centrat_tv.js tests/test_pista_anunci_tv.js tests/test_fletxes_tv.js tests/test_bingo_tv.js tests/test_grup_tv.js tests/test_presentador_tv.js tests/test_buscar_anadir_lista.js tests/test_anadir_a_lista_flujo.js tests/test_recon_micro_iphone.js tests/test_karaoke_puntos.js; do
  node "$t" >/dev/null 2>&1 && verde "$(basename $t)" || rojo "$(basename $t)"
done
for t in tests/test_orquestador_ia.py tests/test_novedades_changelog.py \
         tests/test_audio_specs.py tests/test_arranque_js.py \
         tests/test_tv_referencias.py tests/test_rechazo_403.py tests/test_estrangulamiento.py tests/test_cola_casa.py tests/test_sponsorblock.py tests/test_plataformas.py tests/test_mix_sidefind.py tests/test_aeri.py tests/test_enlaces_tiktok.py tests/test_codi_tv.py; do
  python3 -m pytest "$t" -q >/dev/null 2>&1 && verde "$(basename $t)" || rojo "$(basename $t)"
done

echo
if [ "$fallos" -eq 0 ]; then
  printf '\033[32mRÁPIDO EN VERDE\033[0m (la completa, solo antes de desplegar)\n'
  exit 0
fi
printf '\033[31m%d fallos\033[0m — nada de commitear\n' "$fallos"
exit 1