#!/bin/bash
# SoundDS — subida del paquete a OuiHeberg por SFTP.
#
# SFTP solo sabe dejar ficheros: no ejecuta ni descomprime. Por eso se suben
# DOS cosas y nada más, y el arranque lo hace el contenedor (soundds-lanzar.sh,
# que el panel ejecuta al reiniciar):
#
#   1) …/soundds-paquete.tar.gz   el paquete completo
#   2) …/lanzar.sh                lo abre y arranca SoundDS
#
# …es /soundds/despliegue: SoundDS vive en /soundds/. El destino se puede
# cambiar con SOUNDDS_SFTP_DIR (por omisión /home/container, que en este
# servidor es solo donde aterriza el SFTP, no donde está la aplicación).
#
# No toca SkateDS: ni lo lee, ni lo mueve, ni lo para.
#
# La contraseña NUNCA se guarda en este fichero ni en ningún otro. Si no se pasa
# por variable de entorno, la pregunta el propio sftp en el terminal (ssh la lee
# de /dev/tty, no de la entrada estándar), así que este script ni la ve ni la
# imprime.
#
#   # lo normal: la pregunta el terminal y se sube todo
#   bash subir-por-sftp.sh
#
#   # con la clave pública autorizada (no pregunta nada):
#   SOUNDDS_SFTP_CON_CLAVE=1 bash subir-por-sftp.sh
#
#   # con la contraseña ya sabida (automatización o pruebas):
#   SOUNDDS_SFTP_CLAVE='...' bash subir-por-sftp.sh
#
#   # ver qué haría sin subir nada:
#   bash subir-por-sftp.sh --dry-run
#
# Las órdenes SFTP van por la entrada estándar, NUNCA con «sftp -b»: el modo
# batch activa BatchMode, y en modo batch ssh no llega a preguntar la
# contraseña (verificado con ssh -v), así que la sesión se rechaza sin más.

set -u

HOST="${SOUNDDS_SFTP_HOST:-gm08-dc04.ouiheberg.com}"
PUERTO="${SOUNDDS_SFTP_PORT:-2022}"
USUARIO="${SOUNDDS_SFTP_USER:-f5suqrs7.a721612f}"
CLAVE="${SOUNDDS_SFTP_CLAVE:-}"
# Destino real de SoundDS en este servidor (comprobado por SFTP el 23/11/2026).
# El valor antiguo era /home/container: ahí solo aterriza el SFTP, y SoundDS no
# está ahí. Subir el paquete a ese sitio «funcionaba» y no cambiaba nada.
REMOTO="${SOUNDDS_SFTP_DIR:-/soundds/despliegue}"

# Clave dedicada a SoundDS: privada, solo en este equipo. Si existe se usa
# siempre, y solo ella (IdentitiesOnly), para no ofrecer otras claves al
# servidor. La huella esperada del servidor, para poder comprobarla:
#   256 SHA256:rY1cbWF84Si1x/KZcfvMh84hVTrhNes9GhNDIS37QXE [gm08-dc04...]:2022
HUELLA_ESPERADA="${SOUNDDS_SFTP_HUELLA:-SHA256:rY1cbWF84Si1x/KZcfvMh84hVTrhNes9GhNDIS37QXE}"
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

# ¿Se entra con la clave dedicada? Solo si se pide a propósito
# (SOUNDDS_SFTP_CON_CLAVE=1): esa clave dejó de estar autorizada en el
# servidor el 18/11/2026, así que la vía normal es la contraseña.
CON_CLAVE="${SOUNDDS_SFTP_CON_CLAVE:-0}"
if [ "$CON_CLAVE" != "1" ]; then
  # Si no se ha pasado por variable de entorno, se pregunta aquí: no se
  # muestra en pantalla ni se guarda en ningún fichero. Así basta con
  # ejecutar el script y escribirla cuando la pida.
  if [ -z "$CLAVE" ]; then
    read -r -s -p "Contraseña del SFTP de SoundDS: " CLAVE
    echo
    if [ -z "$CLAVE" ]; then
      no "hace falta la contraseña para entrar."
      exit 1
    fi
  fi
  # IMPRESCINDIBLE: expect lee la contraseña del ENTORNO, no de una variable
  # del shell. Sin exportar, recibía una cadena vacía y el servidor rechazaba
  # la conexión aunque la contraseña tecleada fuera la correcta.
  export SOUNDDS_SFTP_CLAVE="$CLAVE"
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

# --- RED DE SEGURIDAD: nada importante se queda fuera del paquete ---
# La lista de ficheros del paquete es FIJA (lista-paquete.txt): si se crea un
# fichero nuevo (un motor, un test) y no se añade a la lista, se queda en el
# Mac y el servidor corre sin él — la app daría error justo al usarlo (pasó
# con motor/animo.py en 4.0.0, 12/12/2026). Aquí se compara lo que ha cambiado
# en git con lo que DENTRO del tar, y si falta algo, NO se sube.
if command -v git >/dev/null 2>&1 && [ -d "$AQUI/.git" ]; then
  FALTAN=""
  # Lo MÍO de esta ronda: los ficheros que tocan los últimos commits (8) y lo
  # que queda sin commitear en el código. Así el guardián no persigue los
  # ficheros viejos que el Mac tiene borrados a medias (yt_dlp, .gitignore).
  CAMBIADOS="$(cd "$AQUI" && { git diff --name-only HEAD~8..HEAD; git diff --name-only; git ls-files --others --exclude-standard; } | sort -u | grep -v "^motor/yt_dlp/\|^\.gitignore")"
  for f in $CAMBIADOS; do
    # Lo que DEBE viajar sí o sí: si falta, la app se rompe al usarlo.
    case "$f" in
      servidor.py|index.html|version.txt|CHANGELOG.md|\
      motor/*.py|js/*.js|css/*.css|lab/*.js|tests/*|despliegue/*.sh|\
      utilidades/*.py|docs/PROBLEMAS-Y-SOLUCIONES.md|docs/PARA-ALBERT-MANANA.md)
        tar -tzf "$PAQUETE_LOCAL" 2>/dev/null | grep -qx "$f" && continue
        tar -tzf "$PAQUETE_LOCAL" 2>/dev/null | grep -qx "./$f" && continue
        FALTAN="$FALTAN $f"
        ;;
    esac
  done
  if [ -n "$FALTAN" ]; then
    no "ESTOS ficheros no están en el paquete y NO se sube:"
    for f in $FALTAN; do echo "     falta: $f"; done
    echo "     Añádelos a la lista del paquete y vuelve a generar el tar."
    exit 1
  fi
  ok "todo lo cambiado de git está dentro del paquete"
fi

# --- lote de órdenes SFTP ---
# Antes de sobrescribir, si en el servidor ya hay algo, se deja UNA copia (y se
# borra la anterior) para no acumular. El rename solo falla la primera vez, y
# en este modo sftp continúa: lo que había queda a salvo en backups_soundds/.
LOTE="$(mktemp -t soundds-sftp)"
# El lanzador se sube con los DOS nombres: `soundds-lanzar.sh` y el clásico
# `lanzar.sh`, que es el que estaba puesto en el servidor. Así da igual cuál
# llame el panel: si solo se subiera uno, el otro seguiría siendo la versión
# vieja del lanzador y el paquete nunca se descomprimiría.
cat > "$LOTE" <<EOF
mkdir $REMOTO/backups_soundds
rename $REMOTO/soundds-paquete.tar.gz $REMOTO/backups_soundds/paquete-anterior.tar.gz
rename $REMOTO/soundds-lanzar.sh $REMOTO/backups_soundds/lanzar-anterior.sh
put -P "$PAQUETE_LOCAL" "$REMOTO/soundds-paquete.tar.gz"
put "$LANZAR_LOCAL" "$REMOTO/soundds-lanzar.sh"
put "$LANZAR_LOCAL" "$REMOTO/lanzar.sh"
ls -l $REMOTO/soundds-paquete.tar.gz
ls -l $REMOTO/soundds-lanzar.sh
bye
EOF

# Dónde deja el servidor la versión instalada (para no degradarla sin querer).
# Tiene que existir ANTES de escribir el lote: con «set -u», usarla dentro del
# aquí-doc abortaba la escritura y el lote de lectura se quedaba vacío.
VERSION_REMOTA="$(mktemp -t soundds-version-remota)"

# Lote de SOLO LECTURA: sirve para autenticar y comprobar qué versión hay
# instalada ANTES de tocar nada.
LOTE_LECTURA="$(mktemp -t soundds-sftp-lectura)"
cat > "$LOTE_LECTURA" <<EOF
get $REMOTO/soundds/version.txt $VERSION_REMOTA
ls -l $REMOTO/soundds/servidor.py
bye
EOF

# expect lee la ruta del lote del entorno; se le pasa antes de conectar.
# Qué lote toca ahora: primero la lectura, después la subida.

if [ "$SECO" = "1" ]; then
  b "DRY-RUN: no se conecta a ningún sitio. Esto es lo que se ejecutaría:"
  echo "  autenticación: sftp -P $PUERTO $OPC_CONEXION $USUARIO@$HOST (SIN -b)"
  echo "                 con las órdenes de $LOTE_LECTURA y luego las de $LOTE"
  echo
  echo "  lote de lectura (primero, para no tocar nada sin estar dentro):"
  sed 's/^/    /' "$LOTE_LECTURA"
  echo
  echo "  lote de subida (solo si la lectura va bien):"
  sed 's/^/    /' "$LOTE"
  rm -f "$LOTE" "$LOTE_LECTURA" "$VERSION_REMOTA"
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

# --- una sesión SFTP completa: autentica y ejecuta las órdenes del lote ---
# $1 = ruta del lote. La salida queda en $SALIDA. Devuelve el código del error
# real de sftp/expect (no el de un grep intermedio).
SALIDA="$(mktemp -t soundds-sftp-out)"
sftp_sesion() {
  local lote="$1"
  if [ -n "$CLAVE" ]; then
    # Contraseña conocida (automatización o pruebas): expect lleva una sesión
    # SFTP INTERACTIVA. Primero responde a «password:» y DESPUÉS manda las
    # órdenes, esperando el indicador «sftp>» entre una y otra.
    #
    # OJO: nunca se usa «sftp -b». Eso activa BatchMode, y en modo batch ssh NO
    # pregunta la contraseña (comprobado con ssh -v: no aparece «Next
    # authentication method»), así que expect se queda sin prompt al que
    # responder y la conexión se rechaza sin más.
    SOUNDDS_LOTE="$lote" expect - > "$SALIDA" 2>&1 <<EOF
      log_user 1
      set timeout 300
      spawn -noecho sftp -P $PUERTO $OPC_CONEXION \\
           -o StrictHostKeyChecking=accept-new -o NumberOfPasswordPrompts=1 \\
           $USUARIO@$HOST
      expect {
        -re "(?i)password:" { send -- "\$env(SOUNDDS_SFTP_CLAVE)\r" }
        timeout { puts "TIMEOUT-ESPERANDO-CLAVE"; exit 1 }
        eof     { puts "SIN-PROMPT-DE-CLAVE"; exit 1 }
      }
      set fp [open "\$env(SOUNDDS_LOTE)" r]
      foreach o [split [read \$fp] "\\n"] {
        if {\$o eq ""} continue
        expect {
          -re "sftp> " { send -- "\$o\\r" }
          timeout { puts "TIMEOUT-EN-ORDEN: \$o"; exit 1 }
          eof     { puts "SESION-CORTADA-EN: \$o"; exit 1 }
        }
      }
      close \$fp
      expect eof
EOF
    return $?
  fi
  # Sin contraseña: sftp la pregunta ÉL en el terminal (ssh la lee de
  # /dev/tty, no de la entrada estándar) y las órdenes se leen del fichero por
  # stdin. El script no ve la contraseña en ningún momento.
  sftp -P "$PUERTO" $OPC_CONEXION -o StrictHostKeyChecking=accept-new \
       "$USUARIO@$HOST" < "$lote" > "$SALIDA" 2>&1
  return $?
}

# --- modo inspección: SOLO lee. No sube ni cambia nada. ---
# Sirve para ver qué hay de verdad en el servidor: de qué carpeta cuelga el
# arranque, qué versión está instalada y dónde vive `soundds/`. Hace falta
# cuando la subida «va bien» pero producción no cambia, que es justo lo que
# pasaba: el paquete estaba en el servidor y nadie lo descomprimía.
if [ "${1:-}" = "--inspeccionar" ]; then
  b "Inspeccionando el servidor (solo lectura)…"
  LOTE_INSPECCION="$(mktemp -t soundds-sftp-inspeccion)"
  {
    echo "pwd"
    echo "get /soundds/puerto.txt /tmp/puerto-soundds.txt"
    echo "get /soundds/version.txt /tmp/version-instalada.txt"
    echo "get /soundds/.paquete-instalado /tmp/marca.txt"
    echo "get /soundds/despliegue/inicio.sh /tmp/inicio-remoto.sh"
    echo "get /soundds/logs/soundds.log /tmp/log-soundds.txt"
    echo "get /logs/soundds.log /tmp/log-soundds2.txt"
    echo "bye"
    echo "get /home/container/version.txt /tmp/version-remota-inspec.txt"
    echo "bye"
  } > "$LOTE_INSPECCION"
  sftp_sesion "$LOTE_INSPECCION"
  echo
  grep -iv "password" "$SALIDA" | sed 's/^/  /'
  echo
  b "Lo que se ha bajado a /tmp:"
  for f in /tmp/arrancar-remoto.sh /tmp/version-remota-inspec.txt; do
    if [ -s "$f" ]; then ok "$f ($(wc -c < "$f" | tr -d ' ') bytes)"; else no "$f no se ha bajado"; fi
  done
  rm -f "$LOTE_INSPECCION" "$SALIDA"
  exit 0
fi

# 1) PRIMERO se lee qué hay dentro: si no se puede entrar, no se toca nada.
b "Conectando y comprobando qué hay instalado…"
sftp_sesion "$LOTE_LECTURA"

# --- errores de autenticación: nada se ha transferido todavía ---
if grep -qi "permission denied\|authentication fail\|no supported authentication\|SIN-PROMPT-DE-CLAVE" "$SALIDA"; then
  echo
  no "El servidor rechazó la contraseña (Permission denied)."
  echo "     No se ha transferido NADA."
  echo "     Comprueba la contraseña (la del SFTP en los ajustes del servidor)."
  rm -f "$LOTE" "$LOTE_LECTURA" "$VERSION_REMOTA" "$SALIDA"
  exit 1
fi
if grep -qi "TIMEOUT-ESPERANDO-CLAVE\|TIMEOUT-EN-ORDEN\|SESION-CORTADA" "$SALIDA"; then
  echo
  no "La sesión se cortó o no respondió."
  echo "     No se ha transferido NADA."
  rm -f "$LOTE" "$LOTE_LECTURA" "$VERSION_REMOTA" "$SALIDA"
  exit 1
fi

# --- qué versión hay en el servidor (para no degradarla sin querer) ---
REMOTA_LEIDA="$(tr -d '[:space:]' < "$VERSION_REMOTA" 2>/dev/null || echo "")"
LOCAL="$(tr -d '[:space:]' < "$(dirname "$PAQUETE_LOCAL")/../version.txt" 2>/dev/null || echo "")"
if [ -n "$REMOTA_LEIDA" ]; then
  ok "en el servidor hay la versión $REMOTA_LEIDA"
  if [ -n "$LOCAL" ] && [ "$REMOTA_LEIDA" = "$LOCAL" ]; then
    av "el paquete es la MISMA versión: no hay nada nuevo que subir."
    rm -f "$LOTE" "$LOTE_LECTURA" "$VERSION_REMOTA" "$SALIDA"
    exit 0
  fi
  if [ -n "$LOCAL" ] && [ "${SOUNDDS_SFTP_PERMITIR_BAJADA:-0}" != "1" ] \
     && [ "$(printf '%s\n%s\n' "$REMOTA_LEIDA" "$LOCAL" | sort -V | head -1)" = "$LOCAL" ] \
     && [ "$REMOTA_LEIDA" != "$LOCAL" ]; then
    no "el paquete ($LOCAL) es MÁS ANTIGUO que el servidor ($REMOTA_LEIDA)."
    echo "     No se sube: sería degradar producción."
    echo "     Si es lo que quieres de verdad:"
    echo "       SOUNDDS_SFTP_PERMITIR_BAJADA=1 bash despliegue/subir-por-sftp.sh"
    rm -f "$LOTE" "$LOTE_LECTURA" "$VERSION_REMOTA" "$SALIDA"
    exit 1
  fi
else
  av "no he podido leer la versión del servidor (¿primer despliegue?)."
fi

# 2) Ya dentro y con la versión comprobada: se suben los dos ficheros.
b "Subiendo el paquete y el lanzador…"
sftp_sesion "$LOTE"

# --- verificación: comparar el tamaño que dice el servidor con el local ---
echo
b "Lo que dice el servidor de los dos ficheros:"
# Se quita cualquier línea que pueda contener la contraseña tecleada.
grep -iv "password" "$SALIDA" | sed 's/^/  /'

b "Verificación de tamaños:"
TAM_LANZ=$(stat -f%z "$LANZAR_LOCAL" 2>/dev/null || stat -c%s "$LANZAR_LOCAL")
falla=0
for f in "soundds-paquete.tar.gz:$TAM_LOCAL" "soundds-lanzar.sh:$TAM_LANZ" "lanzar.sh:$TAM_LANZ"; do
  NOM="${f%%:*}"; ESP="${f##*:}"
  # El tamaño es el número que va justo antes de la fecha (Jan..Dec).
  # OJO con dos detalles que hacían fallar la verificación incluso cuando la
  # subida era correcta:
  #   1. la línea del COMANDO (`sftp> ls -l .../soundds-paquete.tar.gz`)
  #      también acaba en el nombre, y su campo 5 está vacío: hay que exigir
  #      que la línea empiece por los permisos (`-rw…`), que es ls -l;
  #   2. el servidor manda las líneas con `\r` final, así que el patrón `$`
  #      no encuentra el final si no se lo quita antes.
  REM=$(awk -v n="$NOM" '{ sub(/\r$/, "") }
        /^-/ && $0 ~ n"$" {
          for (i = 2; i < NF; i++)
            if ($i ~ /^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)$/) {
              print $(i-1); exit
            }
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

rm -f "$LOTE" "$LOTE_LECTURA" "$VERSION_REMOTA" "$VERSION_REMOTA" "$SALIDA"
[ "$falla" = "0" ] || exit 1
echo
b "Subida terminada. SkateDS no se ha tocado."
cat <<'NOTA'

  LO QUE FALTA LO HACES TÚ EN EL PANEL (SoundDS no arranca con solo subir):

  1. OuiPanel → contenedor a721612f → pestaña "Startup"
  2. Variables de entorno:
        SOUNDDS_HOST=0.0.0.0
        SOUNDDS_PUERTO=          (vacío: usa 8210)
  3. Startup Command:
        bash /soundds/despliegue/lanzar.sh
  4. Reiniciar el contenedor.
  5. En la consola saldrá la clave de administrador UNA sola vez: guárdala.

  Comprobado por SFTP el 23/11/2026: SoundDS vive en /soundds/, NO en
  /home/container/soundds (esa carpeta no existe). El lanzador se sube a
  /soundds/despliegue/lanzar.sh y el paquete junto a él. Con la ruta vieja el
  paquete se subía correctamente y SoundDS no se enteraba nunca.

  SkateDS lo arranca el mismo lanzador, igual que ahora, y si ya estaba
  respondiendo en el 8206 no lo arranca por duplicado.
NOTA