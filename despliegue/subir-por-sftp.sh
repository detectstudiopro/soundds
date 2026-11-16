#!/bin/bash
# SoundDS — subida del paquete a OuiHeberg por SFTP.
#
# SFTP solo sabe dejar ficheros: no ejecuta ni descomprime. Por eso se suben
# DOS cosas y nada más, y el arranque lo hace el contenedor (soundds-lanzar.sh,
# que el panel ejecuta al reiniciar):
#
#   1) /home/container/soundds-paquete.tar.gz   el paquete completo
#   2) /home/container/soundds-lanzar.sh        lo abre y arranca SoundDS
#
# No toca SkateDS: ni lo lee, ni lo mueve, ni lo para.
#
# La contraseña NUNCA se guarda en este fichero ni en ningún otro. Se pasa por
# variable de entorno en el momento de ejecutar, o se deja vacía para usar
# autenticación por clave (lo recomendable).
#
#   # con clave pública autorizada (recomendado, sin contraseña):
#   bash subir-por-sftp.sh
#
#   # con contraseña (se usa una vez, no se guarda en ningún sitio):
#   SOUNDDS_SFTP_CLAVE='...' bash subir-por-sftp.sh
#
#   # ver qué haría sin subir nada:
#   bash subir-por-sftp.sh --dry-run

set -u

HOST="${SOUNDDS_SFTP_HOST:-gm08-dc04.ouiheberg.com}"
PUERTO="${SOUNDDS_SFTP_PORT:-2022}"
USUARIO="${SOUNDDS_SFTP_USER:-f5suqrs7.a721612f}"
CLAVE="${SOUNDDS_SFTP_CLAVE:-}"
REMOTO="${SOUNDDS_SFTP_DIR:-/home/container}"

# Clave dedicada a SoundDS: privada, solo en este equipo. Si existe se usa
# siempre, y solo ella (IdentitiesOnly), para no ofrecer otras claves al
# servidor. La huella esperada del servidor, para poder comprobarla:
#   256 SHA256:rY1cbWF84Si1x/KZcfvMh84hVTrhNes9GhNDIS37QXE [gm08-dc04...]:2022
HUELLA_ESPERADA="SHA256:rY1cbWF84Si1x/KZcfvMh84hVTrhNes9GhNDIS37QXE"
IDENTIDAD="${SOUNDDS_SFTP_IDENTIDAD:-$HOME/.ssh/soundds_despliegue}"
OPC_IDENT=""
if [ -f "$IDENTIDAD" ]; then
  OPC_IDENT="-i $IDENTIDAD -o IdentitiesOnly=yes"
fi

AQUI="$(cd "$(dirname "$0")/.." && pwd)"        # …/soundds
LANZAR_LOCAL="$AQUI/despliegue/lanzar.sh"

# Dónde está el paquete: el que se diga por variable, o el primero que aparezca
# en estos sitios (así el script vale igual en este Mac que en otro).
if [ -z "${SOUNDDS_PAQUETE:-}" ]; then
  for CAND in \
      "$AQUI/despliegue/soundds-paquete.tar.gz" \
      "$AQUI/soundds-paquete.tar.gz" \
      "/private/var/folders/tm/b20sxsz94xg3plv21lb55lrr0000gn/T/opencode/soundds-paquete.tar.gz" \
      "/tmp/soundds-paquete.tar.gz"
  do
    [ -f "$CAND" ] && { SOUNDDS_PAQUETE="$CAND"; break; }
  done
fi
PAQUETE_LOCAL="${SOUNDDS_PAQUETE:-/private/var/folders/tm/b20sxsz94xg3plv21lb55lrr0000gn/T/opencode/soundds-paquete.tar.gz}"

SECO=0
[ "${1:-}" = "--dry-run" ] && SECO=1

b()  { printf '\033[1m%s\033[0m\n' "$*"; }
ok() { printf '  \033[32m✓\033[0m %s\n' "$*"; }
no() { printf '  \033[31m✗\033[0m %s\n' "$*"; }
av() { printf '  \033[33m!\033[0m %s\n' "$*"; }

# Con contraseña NO se ofrece ninguna clave: si está puesta SOUNDDS_SFTP_CLAVE
# se entra por contraseña y se desactiva la autenticación por clave (si no,
# IdentitiesOnly rechazaría el servidor antes de pedir la contraseña).
OPC_CONEXION="$OPC_IDENT"
if [ -n "$CLAVE" ]; then
  OPC_CONEXION="-o PubkeyAuthentication=no"
fi

b "SoundDS — subida por SFTP a OuiHeberg"
echo "  servidor : $USUARIO@$HOST:$PUERTO"
echo "  destino  : $REMOTO"
echo "  paquete  : $PAQUETE_LOCAL"
echo

# --- comprobaciones locales, antes de conectar ---
if [ ! -f "$PAQUETE_LOCAL" ]; then
  no "no encuentro el paquete: $PAQUETE_LOCAL"
  echo "     (genéralo con: tar -czf $PAQUETE_LOCAL -T lista-de-ficheros)"
  exit 1
fi
if [ ! -f "$LANZAR_LOCAL" ]; then
  no "no encuentro el lanzador: $LANZAR_LOCAL"
  exit 1
fi
TAM_LOCAL=$(stat -f%z "$PAQUETE_LOCAL" 2>/dev/null || stat -c%s "$PAQUETE_LOCAL")
ok "paquete local: $(echo "scale=1; $TAM_LOCAL/1048576" | bc) MB"

# --- lote de órdenes SFTP ---
# Antes de sobrescribir, si en el servidor ya hay algo, se deja UNA copia con
# fecha (y se borra la anterior) para no acumular.
LOTE="$(mktemp -t soundds-sftp)"
cat > "$LOTE" <<EOF
mkdir $REMOTO/backups_soundds
-rename $REMOTO/soundds-paquete.tar.gz $REMOTO/backups_soundds/paquete-anterior.tar.gz
-rename $REMOTO/soundds-lanzar.sh $REMOTO/backups_soundds/lanzar-anterior.sh
put -P "$PAQUETE_LOCAL" "$REMOTO/soundds-paquete.tar.gz"
put "$LANZAR_LOCAL" "$REMOTO/soundds-lanzar.sh"
ls -l $REMOTO/soundds-paquete.tar.gz
ls -l $REMOTO/soundds-lanzar.sh
bye
EOF

if [ "$SECO" = "1" ]; then
  b "DRY-RUN: no se conecta a ningún sitio. Esto es lo que se ejecutaría:"
  echo "  sftp -P $PUERTO $OPC_CONEXION -b $LOTE $USUARIO@$HOST"
  echo
  echo "  y el lote contiene:"
  sed 's/^/    /' "$LOTE"
  rm -f "$LOTE"
  echo
  av "Nada se ha subido ni modificado."
  exit 0
fi

# --- comprobar la huella del servidor ANTES de mandarle nada ---
HUELLA_REAL=$(ssh-keyscan -p "$PUERTO" -t ed25519 "$HOST" 2>/dev/null | ssh-keygen -lf - 2>/dev/null | awk '{print $2}')
if [ -z "$HUELLA_REAL" ]; then
  no "no pude obtener la huella del servidor: no se sube nada."
  rm -f "$LOTE"; exit 1
fi
if [ "$HUELLA_REAL" != "$HUELLA_ESPERADA" ]; then
  no "la huella del servidor NO coincide con la esperada: no se sube nada."
  echo "     esperada: $HUELLA_ESPERADA"
  echo "     obtenida: $HUELLA_REAL"
  rm -f "$LOTE"; exit 1
fi
ok "huella del servidor verificada: $HUELLA_REAL"

b "Conectando y subiendo…"
SALIDA="$(mktemp -t soundds-sftp-out)"
if [ -n "$CLAVE" ]; then
  # Contraseña por variable de entorno: se le pasa a expect por un tubo, no
  # queda en ficheros ni en el historial del script.
  expect - <<EOF > "$SALIDA" 2>&1
    log_user 1
    set timeout 300
    spawn sftp -P $PUERTO $OPC_CONEXION -o StrictHostKeyChecking=accept-new -o NumberOfPasswordPrompts=1 -b $LOTE $USUARIO@$HOST
    expect {
      -re "(?i)password:" { send -- "\$env(SOUNDDS_SFTP_CLAVE)\r"; exp_continue }
      eof
    }
EOF
  RC=$?
else
  sftp -P "$PUERTO" $OPC_CONEXION -o StrictHostKeyChecking=accept-new -o NumberOfPasswordPrompts=1 \
       -o BatchMode=yes -b "$LOTE" "$USUARIO@$HOST" > "$SALIDA" 2>&1
  RC=$?
fi

if [ "$RC" != "0" ] && [ -z "$CLAVE" ]; then
  echo
  no "No se pudo conectar con la clave dedicada."
  [ -f "$IDENTIDAD" ] || echo "     (no encuentro la clave: $IDENTIDAD)"
  echo "     Prueba una de estas dos:"
  echo "       a) comprobar que la clave pública está autorizada en el"
  echo "          servidor (ssh-copy-id), o"
  echo "       b) SOUNDDS_SFTP_CLAVE='...' bash subir-por-sftp.sh"
  rm -f "$LOTE" "$SALIDA"
  exit 1
fi

# --- comprobación explícita de la autenticación ---
if grep -qi "permission denied\|authentication fail\|no supported authentication" "$SALIDA"; then
  echo
  no "El servidor rechazó la contraseña (Permission denied)."
  echo "     Nada se ha subido. Comprueba que la contraseña es la de OuiPanel"
  echo "     y que no ha caducado."
  rm -f "$LOTE" "$SALIDA"
  exit 1
fi

# --- verificación: comparar el tamaño que dice el servidor con el local ---
echo
b "Lo que dice el servidor de los dos ficheros:"
# Se quita cualquier línea que pueda contener la contraseña tecleada.
grep -iv "password" "$SALIDA" | sed 's/^/  /'

b "Verificación de tamaños:"
TAM_LANZ=$(stat -f%z "$LANZAR_LOCAL" 2>/dev/null || stat -c%s "$LANZAR_LOCAL")
falla=0
for f in "soundds-paquete.tar.gz:$TAM_LOCAL" "soundds-lanzar.sh:$TAM_LANZ"; do
  NOM="${f%%:*}"; ESP="${f##*:}"
  # El tamaño es el número que va justo antes de la fecha (Jan..Dec). Si el
  # servidor no imprime fecha, se cae al campo 5, que es donde lo pone ls -l.
  REM=$(awk -v n="$NOM" '$0 ~ n"$" {
        for (i = 2; i < NF; i++)
          if ($i ~ /^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)$/) {
            print $(i-1); exit
          }
        print $5
      }' "$SALIDA" | head -1)
  if [ -n "$REM" ] && [ "$REM" = "$ESP" ]; then
    ok "$NOM → $REM bytes, coincide con el local"
  elif [ -z "$REM" ]; then
    no "$NOM → no aparece en la respuesta del servidor: no se subió"
    falla=1
  else
    no "$NOM → el servidor tiene $REM bytes y el local $ESP: NO coincide"
    falla=1
  fi
done

echo
if [ "$falla" = "0" ]; then
  ok "transferencia verificada: los dos ficheros están en el servidor y enteros"
else
  no "la transferencia NO está verificada: hay que repetirla"
fi

rm -f "$LOTE" "$SALIDA"
[ "$falla" = "0" ] || exit 1
echo
b "Subida terminada. SkateDS no se ha tocado."
cat <<'NOTA'

  LO QUE FALTA LO HACES TÚ EN EL PANEL (SoundDS no arranca con solo subir):

  1. OuiPanel → contenedor a721612f → pestaña "Startup"
  2. Variables de entorno:
        SOUNDDS_HOST=0.0.0.0
        SOUNDDS_PUERTO=          (vacío: usa 8210)
  3. Startup Command, cambio de:
        /usr/local/bin/python /home/container/app.py
     a:
        bash /home/container/soundds-lanzar.sh
  4. Reiniciar el contenedor.
  5. En la consola saldrá la clave de administrador UNA sola vez: guárdala.

  SkateDS lo arranca el mismo lanzador, igual que ahora, y si ya estaba
  respondiendo en el 8206 no lo arranca por duplicado.
NOTA