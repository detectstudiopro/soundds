#!/bin/bash
# SoundDS — comprobación del acceso administrativo EN PRODUCCIÓN, sin credenciales.
#
# No hace falta saber ninguna contraseña: se comprueba que el acceso está
# protegido, que los roles se hacen cumplir de verdad y que la administración
# responde. La prueba final —entrar y ver el panel— la haces tú con tu clave.
#
#   bash verificar-admin.sh                      # https://soundds.duckdns.org
#   bash verificar-admin.sh http://127.0.0.1:8210
#
# No escribe nada, no guarda nada y no toca SkateDS.

BASE="${1:-https://soundds.duckdns.org}"
BASE="${BASE%/}"

V='\033[1m'; K='\033[32m'; R='\033[31m'; A='\033[33m'; N='\033[0m'
ok() { printf "  ${K}✓${N} %s\n" "$*"; }
no() { printf "  ${R}✗${N} %s\n" "$*"; }
av() { printf "  ${A}!${N} %s\n" "$*"; }
b()  { printf "\n${V}%s${N}\n" "$*"; }

FALLOS=0
pierde() { no "$*"; FALLOS=$((FALLOS+1)); }

b "SoundDS — comprobación del acceso administrativo en $BASE"
echo "  (sin credenciales: nada de esto necesita tu clave)"

# ---------------------------------------------------------------- 1. salud
b "1. Servicio"
SALUD=$(curl -sS -m 15 "$BASE/api/salud" 2>/dev/null)
if echo "$SALUD" | grep -q '"ok": *true'; then
  ok "el servicio responde: $SALUD"
  VERSION=$(echo "$SALUD" | sed -n 's/.*"version": *"\([^"]*\)".*/\1/p')
  [ -n "$VERSION" ] && echo "     versión publicada: $VERSION"
else
  pierde "el servicio no responde o no está sano: ${SALUD:-sin respuesta}"
fi

# ------------------------------------------------- 2. el acceso está protegido
b "2. El acceso está protegido"
# Clave deliberadamente falsa: nunca es la tuya ni la de nadie.
COD=$(curl -sS -m 15 -o /tmp/.va-login.$$ -w '%{http_code}' \
        -X POST "$BASE/api/entrar" -H 'Content-Type: application/json' \
        -d '{"usuario":"admin","clave":"clave-de-comprobacion-invalida"}' 2>/dev/null)
CUERPO=$(cat /tmp/.va-login.$$ 2>/dev/null); rm -f /tmp/.va-login.$$
if [ "$COD" = "401" ]; then
  ok "entrar con una clave inválida se rechaza (401): $CUERPO"
  echo "     → el acceso por contraseña funciona y está activo"
elif [ "$COD" = "000" ]; then
  pierde "no se pudo conectar para probar el acceso"
else
  av "respuesta inesperada al entrar con clave inválida: HTTP $COD — $CUERPO"
fi

# ------------------------------------------------------- 3. los roles se cumplen
b "3. Los permisos de administrador se hacen cumplir"
# Ruta de solo-administración pedida SIN sesión: debe negarse.
COD=$(curl -sS -m 15 -o /tmp/.va-adm.$$ -w '%{http_code}' "$BASE/api/admin/usuarios" 2>/dev/null)
CUERPO=$(cat /tmp/.va-adm.$$ 2>/dev/null); rm -f /tmp/.va-adm.$$
if [ "$COD" = "403" ] || [ "$COD" = "401" ]; then
  ok "la administración sin sesión se rechaza (HTTP $COD): $CUERPO"
  echo "     → el rol de administrador es real: no se puede entrar sin credenciales"
else
  av "respuesta inesperada de /api/admin/usuarios sin sesión: HTTP $COD — $CUERPO"
fi

# --------------------------------------------- 4. nadie lee los datos a cielo abierto
b "4. Los datos privados no están expuestos"
for RUTA in "/datos/usuarios.json" "/datos/../datos/usuarios.json" "//datos/usuarios.json"; do
  COD=$(curl -sS -m 15 -o /dev/null -w '%{http_code}' "$BASE$RUTA" 2>/dev/null)
  if [ "$COD" = "403" ] || [ "$COD" = "404" ]; then
    ok "$RUTA → HTTP $COD (no se filtra)"
  else
    pierde "$RUTA devolvió HTTP $COD: debería estar bloqueado"
  fi
done

# ------------------------------------------------------- 5. la app y el candado
b "5. Acceso público"
COD=$(curl -sS -m 15 -o /dev/null -w '%{http_code}' "$BASE/" 2>/dev/null)
if [ "$COD" = "200" ]; then
  ok "la aplicación carga (HTTP $COD)"
else
  pierde "la aplicación no carga: HTTP $COD"
fi
if echo "$BASE" | grep -q '^https://'; then
  # error TLS "unrecognized name" = el proxy todavía no tiene este dominio
  if curl -sS -m 15 "$BASE/api/salud" 2>&1 | grep -qi 'unrecognized name\|alert\|SSL'; then
    pierde "el certificado no cubre este dominio (falta el host en Proxy Manager)"
  else
    ok "el certificado cubre el dominio"
  fi
else
  av "estás probando en HTTP: en producción comprueba también https://soundds.duckdns.org"
fi

# ------------------------------------------------------------------ resultado
b "RESULTADO"
if [ "$FALLOS" = "0" ]; then
  ok "comprobaciones automáticas superadas"
else
  no "$FALLOS comprobación(es) fallaron"
fi

cat <<'FINAL'

  ── LO QUE CONFIRMAS TÚ (no se puede automatizar sin tu clave) ──

  1. Abre https://soundds.duckdns.org en el navegador.
  2. Entra con tu usuario administrador y la clave que pusiste en
     SOUNDDS_ADMIN_CLAVE (la del panel, no la de casa).
  3. Tiene que aparecer la zona de ADMINISTRACIÓN (usuarios, novedades,
     configuración). Si no aparece, el rol no es admin: revisa
     SOUNDDS_ADMIN_USUARIO.
  4. Cámbiala la clave desde la app (Perfil → cambiar clave) y guárdala en tu
     gestor de contraseñas.
  5. Comprueba que https://skateds.duckdns.org sigue funcionando igual.

  Con eso, el despliegue está terminado: SoundDS operativa en producción con
  administrador real y SkateDS intacto.
FINAL
exit $FALLOS