#!/usr/bin/env python3
"""SoundDS — adaptador de autenticación con Google (OAuth 2.0 / OpenID Connect).

Flujo:
1. El navegador se redirige a la URL de autorización de Google.
2. Google redirige de vuelta al callback con `code` (o `id_token` en flujo implícito)
   y el `estado` generado por el servidor.
3. El servidor intercambia el `code` por tokens en el endpoint de token de Google.
4. Valida el `id_token` criptográficamente (issuer, audience, expiración, nonce)
   usando el endpoint público `tokeninfo` de Google, que verifica la firma.
5. Obtiene el identificador estable (`sub`) y el correo del usuario de Google.
6. Vincula o crea la cuenta SoundDS y crea la sesión (`soundds_sesion`).

No solicita accesos a Google Graph ni a datos del usuario más allá de lo
necesario para identificarlo (openid, email, profile).

Variables de entorno:
  GOOGLE_CLIENT_ID     ID de cliente de Google Cloud Console (obligatorio)
  GOOGLE_CLIENT_SECRET Secreto del cliente (obligatorio)

Si faltan las credenciales, el servidor arranca normalmente y el acceso por
Google simplemente no está disponible (el formulario usuario/contraseña sigue
funcionando).
"""

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

from motor.auth_externo import (
    TTL_ESTADO, TTL_NONCE, _aleatorio_urlsafe, _hash_sha256,
    _get_json, _peticion_http, NucleoAuthExterno, ResultadoAuth,
)

# ------------------------------------------------------------------ endpoints

GOOGLE_AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_TOKENINFO_URL = "https://oauth2.googleapis.com/tokeninfo"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"

# Alcances mínimos: solo lo imprescindible para identificar al usuario.
GOOGLE_SCOPE = "openid email profile"


class AdaptadorGoogle:
    """Adaptador concreto de Google sobre el núcleo común de auth externa."""

    def __init__(self, nucleo, redirect_uri, client_id=None, client_secret=None):
        self.nucleo = nucleo
        self.redirect_uri = redirect_uri
        self.client_id = client_id or os.environ.get("GOOGLE_CLIENT_ID") or ""
        self.client_secret = client_secret or os.environ.get("GOOGLE_CLIENT_SECRET") or ""
        self.configurado = bool(self.client_id and self.client_secret)

    # ------------------------------------------------------------- inicio

    def url_autorizacion(self):
        """Devuelve la URL de autorización de Google o None si no está configurado."""
        if not self.configurado:
            return None
        estado = _aleatorio_urlsafe()
        nonce = _aleatorio_urlsafe()
        self.nucleo.estados.guardar_estado(estado, "google")
        self.nucleo.estados.guardar_nonce(nonce, "google")
        params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "scope": GOOGLE_SCOPE,
            "response_type": "code",
            "access_type": "offline",
            "prompt": "consent",
            "state": estado,
            "nonce": nonce,
        }
        return GOOGLE_AUTHORIZE_URL + "?" + urllib.parse.urlencode(params)

    # ------------------------------------------------------------- callback

    def procesar_callback(self, query):
        """Procesa el callback de Google.

        `query` es el dict de parámetros de la URL de callback (state, code,
        error, error_description, ...).

        Devuelve (ResultadoAuth, session_token_o_None).
        """
        if not self.configurado:
            return ResultadoAuth(False, "proveedor_no_configurado",
                                 proveedor="google"), None

        # Error devuelto por Google (usuario canceló, acceso denegado, etc.)
        if query.get("error"):
            return ResultadoAuth(False, "error_proveedor: " + str(query.get("error")),
                                 proveedor="google"), None

        estado = query.get("state")
        codigo = query.get("code")
        if not estado or not codigo:
            return ResultadoAuth(False, "parametros_faltantes",
                                 proveedor="google"), None

        # Validar estado (anti-CSRF)
        if not self.nucleo.estados.consumir_estado(estado, "google"):
            return ResultadoAuth(False, "estado_invalido_o_expirado",
                                 proveedor="google"), None

        # Intercambiar code por tokens
        try:
            tokens = self._intercambiar_codigo(codigo)
        except Exception:
            return ResultadoAuth(False, "error_intercambio_codigo",
                                 proveedor="google"), None

        id_token = tokens.get("id_token")
        access_token = tokens.get("access_token")
        if not id_token:
            return ResultadoAuth(False, "token_id_faltante",
                                 proveedor="google"), None

        # Validar id_token criptográricamente con el endpoint tokeninfo de Google
        try:
            claims = self._validar_id_token(id_token)
        except Exception:
            return ResultadoAuth(False, "token_invalido",
                                 proveedor="google"), None

        # Consumir nonce del token
        nonce_claim = claims.get("nonce")
        if nonce_claim:
            self.nucleo.estados.consumir_nonce(nonce_claim, "google")

        # Crear o vincular cuenta SoundDS
        resultado = self._crear_o_vincular(claims)
        if not resultado.ok:
            return resultado, None

        usuario = resultado.usuario
        if not usuario:
            return ResultadoAuth(False, "usuario_no_resuelto",
                                 proveedor="google"), None

        token = self.nucleo._crear_sesion(usuario["id"])
        self.nucleo._auditoria("login_google", usuario["id"], "google",
                               "autenticacion con Google exitosa")
        return ResultadoAuth(True, usuario=usuario, proveedor="google",
                             identidad_nueva=resultado.identidad_nueva), token

    # ------------------------------------------------------------- validación

    def _intercambiar_codigo(self, codigo):
        """Intercambia el código de autorización por tokens de Google."""
        datos = {
            "code": codigo,
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "redirect_uri": self.redirect_uri,
            "grant_type": "authorization_code",
        }
        cuerpo = urllib.parse.urlencode(datos).encode("utf-8")
        req = urllib.request.Request(
            GOOGLE_TOKEN_URL, data=cuerpo,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def _validar_id_token(self, id_token):
        """Valida el id_token de Google usando el endpoint público tokeninfo.

        Google valida firma, issuer, audience, expiración y devuelve los claims.
        """
        params = {"id_token": id_token}
        url = GOOGLE_TOKENINFO_URL + "?" + urllib.parse.urlencode(params)
        status, data = _get_json(url, timeout=10)
        if status != 200 or not data:
            raise ValueError("tokeninfo rechazado por Google")
        # Verificar audience contra nuestro client_id
        aud = data.get("aud")
        if aud and aud != self.client_id:
            raise ValueError("audience no coincide")
        # Verificar issuer
        iss = data.get("iss")
        if iss not in ("accounts.google.com", "https://accounts.google.com"):
            raise ValueError("issuer no valido")
        # Verificar expiración
        exp = data.get("exp")
        if exp:
            import time
            if float(exp) < time.time():
                raise ValueError("token caducado")
        return data

    # ------------------------------------------------------------- crear/vincular

    def _crear_o_vincular(self, claims):
        """Crea o vincula la cuenta SoundDS a partir de los claims de Google.

        Lógica de vinculación:
        1. Si el id_externo (sub) ya está vinculado a una cuenta, entrar en esa cuenta.
        2. Si el correo de Google coincide con una cuenta existente, NO vincular
           automáticamente: se requiere verificación de titularidad (el usuario
           debe entrar con su clave y luego vincular desde su perfil).
        3. Si no existe ninguna cuenta, crear una nueva vinculada a Google.
        """
        id_externo = claims.get("sub")
        email = (claims.get("email") or "").strip().lower()
        nombre_visual = claims.get("name") or claims.get("given_name") or email or "usuario"
        # Nombre de usuario válido para SoundDS: sin espacios, solo alfanumérico
        # y . _ -. Se deriva del email (parte antes de @) o del nombre visual.
        nombre = re.sub(r"[^a-zA-Z0-9._-]", "_", email.split("@")[0] if email else nombre_visual)
        # Recorte a 24 (emails largos superaban el limite y la cuenta no
        # se creaba: error_crear_cuenta con «3-24 caracteres», Albert
        # 19/12/2026). Si aun asi no cumpliera, se deriva del id externo.
        nombre = nombre[:24].strip("._-")
        if len(nombre) < 3 or not re.fullmatch(r"[a-zA-Z0-9._-]{3,24}", nombre):
            nombre = "usuario" + (id_externo or "")[:8].replace("-", "_")
        # Colision de nombre con una cuenta existente: sufijo numerico.
        usuarios_existentes = self.nucleo._usuarios().get("usuarios", [])
        ocupados = {str(x.get("usuario") or "").lower() for x in usuarios_existentes}
        if nombre.lower() in ocupados:
            base_n = nombre[:20]
            n = 2
            while (base_n + str(n)).lower() in ocupados and n < 100:
                n += 1
            nombre = base_n + str(n)
        if not id_externo:
            return ResultadoAuth(False, "identidad_google_faltante",
                                 proveedor="google")

        # 1. ¿Ya está vinculada esta identidad externa?
        usuario_id = self.nucleo.usuario_por_identidad("google", id_externo)
        if usuario_id:
            usuario = self.nucleo._usuario_por_id(usuario_id)
            if usuario and usuario.get("estado") == "activo":
                return ResultadoAuth(True, usuario=usuario, proveedor="google",
                                     identidad_nueva=False)
            return ResultadoAuth(False, "cuenta_inactiva", proveedor="google")

        # 2. ¿Existe una cuenta SoundDS con este correo?
        if email:
            existente = self.nucleo.existe_usuario_por_email(email)
            if existente:
                # No vincular automáticamente: requiere verificación segura.
                # Devolvemos señal para que el frontend pida vinculación explícita.
                return ResultadoAuth(
                    False, "correo_ya_existe_requiere_vinculacion",
                    proveedor="google", necesita_vinculacion=True,
                    email=email, id_externo=id_externo)

        # 3. Crear cuenta nueva vinculada a Google
        # Como LibraryDS: las cuentas externas nacen FREE con su periodo de
        # prueba (30 dias en SoundDS), nunca pro directo (Albert, 19/12/2026).
        # En SoundDS el «free» es la MODALIDAD (el rol solo admite admin|pro):
        # crear_usuario con modalidad='free' pone el periodo de prueba.
        usuario, err = self.nucleo.crear_usuario_sin_clave_free(nombre, email)
        if err:
            return ResultadoAuth(False, "error_crear_cuenta: " + err,
                                 proveedor="google")
        # Vincular la identidad externa a la nueva cuenta
        ok, err2 = self.nucleo.identidades.vincular("google", id_externo, email,
                                                    usuario["id"])
        if not ok:
            return ResultadoAuth(False, "error_vincular: " + (err2 or ""),
                                 proveedor="google")
        self.nucleo._auditoria("crear_cuenta_google", usuario["id"], "google",
                               "cuenta creada y vinculada con Google")
        return ResultadoAuth(True, usuario=usuario, proveedor="google",
                             identidad_nueva=True, email=email,
                             id_externo=id_externo)
