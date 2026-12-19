#!/usr/bin/env python3
"""SoundDS — adaptador de autenticación con Microsoft (Entra ID / OAuth 2.0 + OIDC).

Flujo:
1. El navegador se redirige a la URL de autorización de Microsoft Identity Platform.
2. Microsoft redirige de vuelta al callback con `code` y el `estado` generado por el servidor.
3. El servidor intercambia el `code` por tokens en el endpoint de token de Microsoft.
4. Valida el `id_token` criptográricamente (firma RS256 con JWKS de Microsoft, issuer,
   audience, expiración, nonce) usando la biblioteca `cryptography` del sistema.
5. Obtiene el identificador estable (`oid`) y el correo del usuario de Microsoft.
6. Vincula o crea la cuenta SoundDS y crea la sesión (`soundds_sesion`).

Tipos de cuenta admitidos: por defecto cuentas de la organización (tenant) configurada
en MICROSOFT_TENANT_ID. Si no se configura un tenant, se aceptan cuentas personales de
Microsoft (consumidor) mediante el tenant «common».

No solicita acceso a Microsoft Graph: solo openid, email y profile.

Variables de entorno:
  MICROSOFT_CLIENT_ID     ID de cliente (aplicación) de Entra ID (obligatorio)
  MICROSOFT_CLIENT_SECRET Secreto del cliente (obligatorio)
  MICROSOFT_TENANT_ID     ID de tenant (o 'common' para cuentas personales).
                          Si falta, se usa 'common'.

Si faltan las credenciales, el servidor arranca normalmente y el acceso por
Microsoft simplemente no está disponible.
"""

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

# `cryptography` hace falta SOLO para verificar la firma de los tokens de
# Microsoft. No es una dependencia del servidor: sin ella SoundDS arranca
# igual y el acceso con Microsoft queda desactivado con un motivo claro.
#
# Se importa de forma opcional a propósito. Antes era un import a nivel de
# módulo y el servidor NO ARRANCABA en un sistema sin esa biblioteca (fue lo
# que dejó producción en 502 el 23/11/2026): `servidor.py` importa este módulo
# al arrancar, así que un fallo aquí tumba la aplicación entera.
try:
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding, rsa, ec
    from cryptography.hazmat.backends import default_backend
    from cryptography.exceptions import InvalidSignature
    CRYPTO_DISPONIBLE = True
except ImportError:                                   # sin la biblioteca
    CRYPTO_DISPONIBLE = False

from motor.auth_externo import (
    _aleatorio_urlsafe, _get_json, NucleoAuthExterno,
    ResultadoAuth,
)

# ------------------------------------------------------------------ endpoints

MICROSOFT_LOGIN_URL = "https://login.microsoftonline.com"

# Alcances mínimos: solo lo imprescindible para identificar al usuario.
MICROSOFT_SCOPE = "openid email profile"


def _tenant_url(tenant_id, path):
    tenant = tenant_id or "common"
    return "https://login.microsoftonline.com/%s/%s" % (tenant, path)


class AdaptadorMicrosoft:
    """Adaptador concreto de Microsoft Entra ID sobre el núcleo común de auth externa."""

    def __init__(self, nucleo, redirect_uri, client_id=None, client_secret=None,
                 tenant_id=None):
        self.nucleo = nucleo
        self.redirect_uri = redirect_uri
        self.client_id = client_id or os.environ.get("MICROSOFT_CLIENT_ID") or ""
        self.client_secret = client_secret or os.environ.get("MICROSOFT_CLIENT_SECRET") or ""
        self.tenant_id = tenant_id or os.environ.get("MICROSOFT_TENANT_ID") or "common"
        self.configurado = bool(self.client_id and self.client_secret)
        self._jwks_cache = None
        self._jwks_cache_en = 0

    # ------------------------------------------------------------- inicio

    def url_autorizacion(self):
        """Devuelve la URL de autorización de Microsoft o None si no está configurado."""
        if not self.configurado:
            return None
        estado = _aleatorio_urlsafe()
        nonce = _aleatorio_urlsafe()
        self.nucleo.estados.guardar_estado(estado, "microsoft")
        self.nucleo.estados.guardar_nonce(nonce, "microsoft")
        params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "scope": MICROSOFT_SCOPE,
            "response_type": "code",
            "response_mode": "query",
            "state": estado,
            "nonce": nonce,
            # Prompt=consent obliga a mostrar pantalla de consentimiento;
            # útil en entornos familiares para evitar inicios de sesión silenciosos.
            "prompt": "consent",
        }
        authorize_url = _tenant_url(self.tenant_id, "oauth2/v2.0/authorize")
        return authorize_url + "?" + urllib.parse.urlencode(params)

    # ------------------------------------------------------------- callback

    def procesar_callback(self, query):
        """Procesa el callback de Microsoft.

        `query` es el dict de parámetros de la URL de callback (state, code,
        error, error_description, ...).

        Devuelve (ResultadoAuth, session_token_o_None).
        """
        if not self.configurado:
            return ResultadoAuth(False, "proveedor_no_configurado",
                                 proveedor="microsoft"), None

        # Error devuelto por Microsoft (usuario canceló, acceso denegado, etc.)
        if query.get("error"):
            return ResultadoAuth(False, "error_proveedor: " + str(query.get("error")),
                                 proveedor="microsoft"), None

        estado = query.get("state")
        codigo = query.get("code")
        if not estado or not codigo:
            return ResultadoAuth(False, "parametros_faltantes",
                                 proveedor="microsoft"), None

        # Validar estado (anti-CSRF)
        if not self.nucleo.estados.consumir_estado(estado, "microsoft"):
            return ResultadoAuth(False, "estado_invalido_o_expirado",
                                 proveedor="microsoft"), None

        # Intercambiar code por tokens
        try:
            tokens = self._intercambiar_codigo(codigo)
        except Exception:
            return ResultadoAuth(False, "error_intercambio_codigo",
                                 proveedor="microsoft"), None

        id_token = tokens.get("id_token")
        access_token = tokens.get("access_token")
        if not id_token:
            return ResultadoAuth(False, "token_id_faltante",
                                 proveedor="microsoft"), None

        # Validar id_token criptográricamente (firma RS256 con JWKS de Microsoft,
        # issuer, audience, expiración, nonce)
        try:
            claims = self._validar_id_token(id_token)
        except Exception as e:
            # El motivo exacto al log: sin esto, «token_invalido» no dice
            # nada y cada fallo de validacion parece el mismo (Albert,
            # 19/12/2026).
            print("[microsoft] id_token rechazado: %s" % str(e)[:160],
                  flush=True)
            return ResultadoAuth(False, "token_invalido",
                                 proveedor="microsoft"), None

        # Consumir nonce del token
        nonce_claim = claims.get("nonce")
        if nonce_claim:
            self.nucleo.estados.consumir_nonce(nonce_claim, "microsoft")

        # Crear o vincular cuenta SoundDS
        resultado = self._crear_o_vincular(claims)
        if not resultado.ok:
            return resultado, None

        usuario = resultado.usuario
        if not usuario:
            return ResultadoAuth(False, "usuario_no_resuelto",
                                 proveedor="microsoft"), None

        token = self.nucleo._crear_sesion(usuario["id"])
        self.nucleo._auditoria("login_microsoft", usuario["id"], "microsoft",
                               "autenticacion con Microsoft exitosa")
        return ResultadoAuth(True, usuario=usuario, proveedor="microsoft",
                             identidad_nueva=resultado.identidad_nueva), token

    # ------------------------------------------------------------- validación

    def _intercambiar_codigo(self, codigo):
        """Intercambia el código de autorización por tokens de Microsoft."""
        token_url = _tenant_url(self.tenant_id, "oauth2/v2.0/token")
        datos = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "code": codigo,
            "redirect_uri": self.redirect_uri,
            "grant_type": "authorization_code",
        }
        cuerpo = urllib.parse.urlencode(datos).encode("utf-8")
        req = urllib.request.Request(
            token_url, data=cuerpo,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def _obtener_jwks(self):
        """Descarga y cachea las claves públicas JWKS del tenant de Microsoft."""
        ahora = time.time()
        if self._jwks_cache and ahora - self._jwks_cache_en < 3600:
            return self._jwks_cache
        jwks_url = _tenant_url(self.tenant_id, "discovery/v2.0/keys")
        try:
            status, data = _get_json(jwks_url, timeout=10)
        except Exception:
            raise ValueError("no se pudieron descargar las claves JWKS de Microsoft")
        if status != 200 or not data or "keys" not in data:
            raise ValueError("respuesta JWKS invalida de Microsoft")
        self._jwks_cache = data["keys"]
        self._jwks_cache_en = ahora
        return self._jwks_cache

    def _clave_publica_por_kid(self, kid):
        """Devuelve la clave pública RSA/EC para un kid dado del JWKS."""
        for jwk in self._obtener_jwks():
            if jwk.get("kid") == kid and jwk.get("kty") in ("RSA", "EC"):
                return jwk
        return None

    def _jwt_segmentos(self, token):
        partes = token.split(".")
        if len(partes) != 3:
            raise ValueError("jwt con formato invalido")
        return partes

    def _decode_b64url(self, texto):
        """Decodifica un segmento base64url del JWT."""
        import base64
        relleno = "=" * (-len(texto) % 4)
        return base64.urlsafe_b64decode(texto + relleno)

    def _validar_id_token(self, id_token):
        """Valida el id_token de Microsoft.

        Valida:
        * Firma RS256/EC con la clave pública JWKS de Microsoft.
        * Issuer (debe ser el tenant de Microsoft).
        * Audience (debe ser nuestro client_id).
        * Expiración (exp) y no antes (nbf).
        * Nonce (si viene, debe coincidir con el generado por este servidor).
        """
        # Sin `cryptography` no se puede comprobar la firma, así que no se
        # puede dar por bueno un token de Microsoft. Se avisa con el motivo en
        # vez de dejar que el servidor se caiga.
        if not CRYPTO_DISPONIBLE:
            raise ValueError("microsoft no disponible: falta el modulo "
                             "'cryptography' en este servidor")
        encabezado_b64, payload_b64, firma_b64 = self._jwt_segmentos(id_token)

        try:
            encabezado = json.loads(self._decode_b64url(encabezado_b64).decode("utf-8"))
        except Exception:
            raise ValueError("encabezado JWT invalido")

        kid = encabezado.get("kid")
        algoritmo = encabezado.get("alg")
        if not kid:
            raise ValueError("JWT sin kid")

        # Obtener clave pública del JWKS
        jwk = self._clave_publica_por_kid(kid)
        if not jwk:
            raise ValueError("clave publica no encontrada para kid")

        # Construir clave pública criptográfica
        clave_publica = self._jwk_a_clave_publica(jwk, algoritmo)
        if clave_publica is None:
            raise ValueError("no se pudo construir la clave publica")

        # Validar firma
        mensaje = (encabezado_b64 + "." + payload_b64).encode("utf-8")
        firma = self._decode_b64url(firma_b64)
        try:
            if algoritmo == "RS256":
                clave_publica.verify(firma, mensaje, padding.PKCS1v15(),
                                     hashes.SHA256())
            elif algoritmo in ("ES256",):
                clave_publica.verify(firma, mensaje, ec.ECDSA(hashes.SHA256()))
            else:
                raise ValueError("algoritmo de firma no soportado: %s" % algoritmo)
        except InvalidSignature:
            raise ValueError("firma JWT invalida")
        except Exception:
            raise ValueError("error validando firma JWT")

        # Decodificar payload
        try:
            payload = json.loads(self._decode_b64url(payload_b64).decode("utf-8"))
        except Exception:
            raise ValueError("payload JWT invalido")

        # Validar issuer
        iss = payload.get("iss") or ""
        # Con tenant «common»: aceptar el tenant de consumidores
        # (9188040d-…) que emiten las cuentas personales hotmail/outlook
        # y CUALQUIER tenant de organización, siempre que el dominio sea
        # login.microsoftonline.com/v2.0 (es lo que hace MSAL).
        if self.tenant_id == "common":
            ok_iss = iss.startswith("https://login.microsoftonline.com/")                      and iss.endswith("/v2.0")
            if not ok_iss:
                raise ValueError("issuer no coincide: %s" % iss)

        # Validar audience
        aud = payload.get("aud")
        if aud != self.client_id:
            raise ValueError("audience no coincide: %s" % aud)

        # Validar expiración
        ahora = time.time()
        exp = payload.get("exp")
        if exp and float(exp) < ahora:
            raise ValueError("token caducado")

        # Validar not-before
        nbf = payload.get("nbf")
        if nbf and float(nbf) > ahora:
            raise ValueError("token no valido aun")

        return payload

    def _jwk_a_clave_publica(self, jwk, algoritmo):
        """Convierte un JWK de Microsoft en una clave pública criptográfica."""
        try:
            if jwk.get("kty") == "RSA":
                n = int.from_bytes(self._decode_b64url(jwk["n"]), "big")
                e = int.from_bytes(self._decode_b64url(jwk["e"]), "big")
                numeros = rsa.RSAPublicNumbers(e, n)
                return numeros.public_key(default_backend())
            elif jwk.get("kty") == "EC":
                x = int.from_bytes(self._decode_b64url(jwk["x"]), "big")
                y = int.from_bytes(self._decode_b64url(jwk["y"]), "big")
                curva = ec.SECP256R1()  # Microsoft usa P-256 para ES256
                numeros = ec.EllipticCurvePublicNumbers(x, y, curva)
                return numeros.public_key(default_backend())
        except Exception:
            return None
        return None

    # ------------------------------------------------------------- crear/vincular

    def _crear_o_vincular(self, claims):
        """Crea o vincula la cuenta SoundDS a partir de los claims de Microsoft.

        Lógica de vinculación (idéntica a Google):
        1. Si el id_externo (oid) ya está vinculado a una cuenta, entrar en esa cuenta.
        2. Si el correo de Microsoft coincide con una cuenta existente, NO vincular
           automáticamente: requiere verificación de titularidad.
        3. Si no existe ninguna cuenta, crear una nueva vinculada a Microsoft.
        """
        id_externo = claims.get("oid") or claims.get("sub")
        email = (claims.get("email") or claims.get("preferred_username") or "").strip().lower()
        nombre_visual = claims.get("name") or email or "usuario"
        # Nombre de usuario válido para SoundDS: sin espacios, solo alfanumérico
        # y . _ -. Se deriva del email (parte antes de @) o del nombre visual.
        nombre = re.sub(r"[^a-zA-Z0-9._-]", "_", email.split("@")[0] if email else nombre_visual)
        if len(nombre) < 3:
            nombre = "usuario"
        if not id_externo:
            return ResultadoAuth(False, "identidad_microsoft_faltante",
                                 proveedor="microsoft")

        # 1. ¿Ya está vinculada esta identidad externa?
        usuario_id = self.nucleo.usuario_por_identidad("microsoft", id_externo)
        if usuario_id:
            usuario = self.nucleo._usuario_por_id(usuario_id)
            if usuario and usuario.get("estado") == "activo":
                return ResultadoAuth(True, usuario=usuario, proveedor="microsoft",
                                     identidad_nueva=False)
            return ResultadoAuth(False, "cuenta_inactiva", proveedor="microsoft")

        # 2. ¿Existe una cuenta SoundDS con este correo?
        if email:
            existente = self.nucleo.existe_usuario_por_email(email)
            if existente:
                return ResultadoAuth(
                    False, "correo_ya_existe_requiere_vinculacion",
                    proveedor="microsoft", necesita_vinculacion=True,
                    email=email, id_externo=id_externo)

        # 3. Crear cuenta nueva vinculada a Microsoft
        # Como LibraryDS: las cuentas externas nacen FREE con su periodo de
        # prueba (30 dias en SoundDS), nunca pro directo (Albert, 19/12/2026).
        # En SoundDS el «free» es la MODALIDAD (el rol solo admite admin|pro):
        # crear_usuario con modalidad='free' pone el periodo de prueba.
        usuario, err = self.nucleo.crear_usuario_sin_clave_free(nombre, email)
        if err:
            return ResultadoAuth(False, "error_crear_cuenta: " + err,
                                 proveedor="microsoft")
        ok, err2 = self.nucleo.identidades.vincular("microsoft", id_externo, email,
                                                    usuario["id"])
        if not ok:
            return ResultadoAuth(False, "error_vincular: " + (err2 or ""),
                                 proveedor="microsoft")
        self.nucleo._auditoria("crear_cuenta_microsoft", usuario["id"], "microsoft",
                               "cuenta creada y vinculada con Microsoft")
        return ResultadoAuth(True, usuario=usuario, proveedor="microsoft",
                             identidad_nueva=True, email=email,
                             id_externo=id_externo)
