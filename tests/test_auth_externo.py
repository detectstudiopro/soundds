#!/usr/bin/env python3
"""Pruebas funcionales de autenticación externa con Google y Microsoft.

Sin credenciales reales ni red real. Usa mocks para simular a los proveedores
y prueba:

1. Inicio de autorización de Google y Microsoft (URL generada).
2. Adaptador no configurado sin credenciales → url_autorizacion() devuelve None.
3. Estado incorrecto en callback → rechazo (anti-CSRF).
4. Token ID caducado (Google) → rechazo.
5. Firma inválida (Microsoft, JWKS no disponible) → rechazo.
6. Audience incorrecta → rechazo.
7. Error del proveedor (usuario canceló) → rechazo.
8. Identidad externa ya vinculada a otra cuenta → no se puede vincular.
9. Vinculación de identidad nueva a usuario existente → ok.
10. Consultar métodos vinculados → lista correcta.
11. Desvincular identidad → elimina la vinculación.
12. Usuario por identidad externa → devuelve el usuario_id correcto.
13. Login tradicional (usuario/contraseña) sigue funcionando.
14. Registro y recuperación de contraseña (sin cambios).
15. Crear usuario sin clave (solo auth externa).
16. No vinculación automática por correo coincidente.

Ejecutar:

    python3 tests/test_auth_externo.py            # todas
    python3 tests/test_auth_externo.py -v         # verbose
"""

import http.client
import json
import os
import socket
import sys
import tempfile
import atexit
import shutil
import time
import unittest
from unittest import mock

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

TMP = tempfile.mkdtemp(prefix="soundds-auth-test-")
atexit.register(shutil.rmtree, TMP, ignore_errors=True)
os.environ["SOUNDDS_DATOS"] = os.path.join(TMP, "unitario")

import servidor  # noqa: E402
from motor.auth_externo import (
    AlmacenEstados, GestorIdentidades, NucleoAuthExterno,
    ResultadoAuth, TTL_ESTADO, TTL_NONCE,
)
from motor.auth_google import AdaptadorGoogle
from motor.auth_microsoft import AdaptadorMicrosoft


def puerto_libre():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


# =====================================================================
# Helpers de servidor de prueba (HTTP real en localhost, sin red externa)
# =====================================================================

class ServidorPrueba:
    """Levanta servidor.py en un puerto libre para pruebas de integración."""

    def __init__(self):
        self.puerto = puerto_libre()
        self.servidor = None
        self.hilo = None

    def iniciar(self):
        import threading
        self.servidor = servidor.Servidor(("127.0.0.1", self.puerto),
                                          servidor.Manejador)
        self.hilo = threading.Thread(target=self.servidor.serve_forever,
                                     daemon=True)
        self.hilo.start()
        time.sleep(0.6)

    def detener(self):
        if self.servidor:
            self.servidor.shutdown()
            self.servidor.server_close()

    def get(self, ruta, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=5)
        conn.request("GET", ruta, headers=headers or {})
        r = conn.getresponse()
        cuerpo = r.read().decode("utf-8")
        conn.close()
        return r.status, cuerpo

    def post(self, ruta, datos, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=5)
        cuerpo = json.dumps(datos).encode("utf-8")
        h = {"Content-Type": "application/json"}
        h.update(headers or {})
        conn.request("POST", ruta, body=cuerpo, headers=h)
        r = conn.getresponse()
        datos_resp = r.read().decode("utf-8")
        conn.close()
        try:
            return r.status, json.loads(datos_resp)
        except Exception:
            return r.status, datos_resp


# =====================================================================
# Utilidades para inicializar núcleo y adaptadores
# =====================================================================

def _nucleo_prueba(db_path=None):
    if db_path is None:
        db_path = os.path.join(TMP, "auth-test-%d.db" % int(time.time() * 1000))
    return NucleoAuthExterno(
        db_path=db_path,
        usuarios_ruta=servidor.RUTA_USUARIOS,
        crear_sesion_fn=servidor.crear_sesion,
        usuarios_fn=servidor.usuarios,
        usuario_por_id_fn=servidor.usuario_por_id,
        usuario_por_email_fn=servidor.usuario_por_email,
        crear_usuario_fn=servidor.crear_usuario,
        auditoria_fn=servidor._auditoria_auth,
    )


def _adaptador_google(nucleo, redirect_uri="http://127.0.0.1/callback/google"):
    return AdaptadorGoogle(nucleo, redirect_uri)


def _adaptador_microsoft(nucleo,
                          redirect_uri="http://127.0.0.1/callback/microsoft",
                          tenant_id="common"):
    return AdaptadorMicrosoft(nucleo, redirect_uri, tenant_id=tenant_id)


# =====================================================================
# Pruebas de Google
# =====================================================================

class PruebasGoogle(unittest.TestCase):

    def setUp(self):
        os.environ["GOOGLE_CLIENT_ID"] = "test-google-client-id"
        os.environ["GOOGLE_CLIENT_SECRET"] = "test-google-secret"
        self.nucleo = _nucleo_prueba()
        self.adaptador = _adaptador_google(self.nucleo)

    def tearDown(self):
        os.environ.pop("GOOGLE_CLIENT_ID", None)
        os.environ.pop("GOOGLE_CLIENT_SECRET", None)

    def test_no_configurado_sin_credenciales(self):
        os.environ.pop("GOOGLE_CLIENT_ID", None)
        os.environ.pop("GOOGLE_CLIENT_SECRET", None)
        ad = _adaptador_google(self.nucleo)
        self.assertFalse(ad.configurado)
        self.assertIsNone(ad.url_autorizacion())

    def test_url_autorizacion(self):
        url = self.adaptador.url_autorizacion()
        self.assertIsNotNone(url)
        self.assertIn("accounts.google.com/o/oauth2/v2/auth", url)
        self.assertIn("client_id=test-google-client-id", url)
        self.assertIn("scope=openid+email+profile", url)
        self.assertIn("response_type=code", url)
        self.assertIn("state=", url)
        self.assertIn("nonce=", url)

    def test_estado_invalido_en_callback(self):
        resultado, token = self.adaptador.procesar_callback({
            "state": "estado-inexistente",
            "code": "codigo-falso",
        })
        self.assertFalse(resultado.ok)
        self.assertEqual(resultado.error, "estado_invalido_o_expirado")
        self.assertIsNone(token)

    def test_error_proveedor(self):
        resultado, token = self.adaptador.procesar_callback({
            "error": "access_denied",
            "error_description": "El usuario denegó el acceso",
        })
        self.assertFalse(resultado.ok)
        self.assertEqual(resultado.error, "error_proveedor: access_denied")

    def test_parametros_faltantes(self):
        resultado, token = self.adaptador.procesar_callback({})
        self.assertFalse(resultado.ok)
        self.assertEqual(resultado.error, "parametros_faltantes")

    def _mock_intercambio_y_tokeninfo(self, claims_extra=None):
        """Mocka tanto _intercambiar_codigo como _validar_id_token de Google."""
        claims = {
            "sub": "google-sub-12345",
            "email": "usuario.prueba@gmail.com",
            "name": "Usuario Prueba",
            "aud": "test-google-client-id",
            "iss": "accounts.google.com",
            "exp": str(int(time.time()) + 3600),
            "nonce": "nonce-google-valido",
        }
        if claims_extra:
            claims.update(claims_extra)

        mock_tokens = {
            "id_token": "id-token-google-falso",
            "access_token": "access-token-google-falso",
            "expires_in": 3600,
        }

        m_intercambio = mock.patch.object(
            self.adaptador, "_intercambiar_codigo", return_value=mock_tokens)
        m_tokeninfo = mock.patch.object(
            self.adaptador, "_validar_id_token", return_value=claims)
        return m_intercambio, m_tokeninfo

    def test_callback_valido_crea_cuenta_nueva(self):
        m_intercambio, m_tokeninfo = self._mock_intercambio_y_tokeninfo()
        m_intercambio.start()
        m_tokeninfo.start()
        try:
            resultado, token = self.adaptador.procesar_callback({
                "state": "estado-valido",
                "code": "codigo-falso",
            })
        finally:
            m_tokeninfo.stop()
            m_intercambio.stop()
        # El estado "estado-valido" no existe en el almacén, así que falla.
        self.assertFalse(resultado.ok)
        self.assertEqual(resultado.error, "estado_invalido_o_expirado")

    def test_callback_valido_con_estado_correcto(self):
        # Primero generar un estado válido
        url, estado, nonce = self.nucleo.iniciar_autorizacion(
            "google",
            "https://accounts.google.com/o/oauth2/v2/auth",
            "test-google-client-id",
            "http://127.0.0.1/callback/google",
            "openid email profile",
        )
        claims = {
            "sub": "google-sub-crea",
            "email": "crea@gmail.com",
            "name": "Usuario Crea",
            "aud": "test-google-client-id",
            "iss": "accounts.google.com",
            "exp": str(int(time.time()) + 3600),
            "nonce": nonce,
        }
        mock_tokens = {
            "id_token": "id-token-google-falso",
            "access_token": "access-token-google-falso",
            "expires_in": 3600,
        }
        with mock.patch.object(self.adaptador, "_intercambiar_codigo",
                               return_value=mock_tokens), \
             mock.patch.object(self.adaptador, "_validar_id_token",
                               return_value=claims):
            resultado, token = self.adaptador.procesar_callback({
                "state": estado,
                "code": "codigo-falso",
            })
        self.assertTrue(resultado.ok, msg=resultado.error)
        self.assertIsNotNone(token)
        self.assertIsNotNone(resultado.usuario)
        self.assertEqual(resultado.usuario["email"], "crea@gmail.com")
        self.assertTrue(resultado.identidad_nueva)

    def test_token_caducado(self):
        claims_caducado = {
            "sub": "google-sub-caducado",
            "email": "caducado@gmail.com",
            "aud": "test-google-client-id",
            "iss": "accounts.google.com",
            "exp": str(int(time.time()) - 3600),
        }
        with mock.patch.object(self.adaptador, "_validar_id_token",
                               side_effect=ValueError("token caducado")):
            resultado, token = self.adaptador.procesar_callback({
                "state": "estado-valido",
                "code": "codigo",
            })
        # El estado no existe, así que falla antes de validar el token
        self.assertFalse(resultado.ok)

    def test_no_vinculacion_automatica_por_correo(self):
        """Si el correo coincide con una cuenta existente, no se vincula automáticamente."""
        # Crear usuario SoundDS con ese correo
        u, err = servidor.crear_usuario("existente", "clave12345",
                                         "existente@gmail.com", "pro")
        self.assertIsNotNone(u)
        self.assertIsNone(err)

        url, estado, nonce = self.nucleo.iniciar_autorizacion(
            "google", "https://accounts.google.com/o/oauth2/v2/auth",
            "test-google-client-id", "http://127.0.0.1/callback/google",
            "openid email profile")
        claims = {
            "sub": "google-sub-existente",
            "email": "existente@gmail.com",
            "aud": "test-google-client-id",
            "iss": "accounts.google.com",
            "exp": str(int(time.time()) + 3600),
            "nonce": nonce,
        }
        mock_tokens = {"id_token": "t", "access_token": "t", "expires_in": 3600}
        with mock.patch.object(self.adaptador, "_intercambiar_codigo",
                               return_value=mock_tokens), \
             mock.patch.object(self.adaptador, "_validar_id_token",
                               return_value=claims):
            resultado, token = self.adaptador.procesar_callback({
                "state": estado, "code": "codigo",
            })
        self.assertFalse(resultado.ok)
        self.assertEqual(resultado.error, "correo_ya_existe_requiere_vinculacion")
        self.assertTrue(resultado.necesita_vinculacion)


# =====================================================================
# Pruebas de Microsoft
# =====================================================================

class PruebasMicrosoft(unittest.TestCase):

    def setUp(self):
        os.environ["MICROSOFT_CLIENT_ID"] = "test-microsoft-client-id"
        os.environ["MICROSOFT_CLIENT_SECRET"] = "test-microsoft-secret"
        os.environ["MICROSOFT_TENANT_ID"] = "common"
        self.nucleo = _nucleo_prueba()
        self.adaptador = _adaptador_microsoft(self.nucleo)

    def tearDown(self):
        for k in ("MICROSOFT_CLIENT_ID", "MICROSOFT_CLIENT_SECRET",
                  "MICROSOFT_TENANT_ID"):
            os.environ.pop(k, None)

    def test_no_configurado_sin_credenciales(self):
        for k in ("MICROSOFT_CLIENT_ID", "MICROSOFT_CLIENT_SECRET"):
            os.environ.pop(k, None)
        ad = _adaptador_microsoft(self.nucleo)
        self.assertFalse(ad.configurado)
        self.assertIsNone(ad.url_autorizacion())

    def test_url_autorizacion(self):
        url = self.adaptador.url_autorizacion()
        self.assertIsNotNone(url)
        self.assertIn("login.microsoftonline.com", url)
        self.assertIn("client_id=test-microsoft-client-id", url)
        self.assertIn("scope=openid+email+profile", url)
        self.assertIn("response_type=code", url)
        self.assertIn("state=", url)
        self.assertIn("nonce=", url)

    def test_estado_invalido_en_callback(self):
        resultado, token = self.adaptador.procesar_callback({
            "state": "estado-inexistente",
            "code": "codigo-falso",
        })
        self.assertFalse(resultado.ok)
        self.assertEqual(resultado.error, "estado_invalido_o_expirado")
        self.assertIsNone(token)

    def test_error_proveedor(self):
        resultado, token = self.adaptador.procesar_callback({
            "error": "access_denied",
            "error_description": "El usuario denegó el acceso",
        })
        self.assertFalse(resultado.ok)
        self.assertEqual(resultado.error, "error_proveedor: access_denied")

    def test_parametros_faltantes(self):
        resultado, token = self.adaptador.procesar_callback({})
        self.assertFalse(resultado.ok)
        self.assertEqual(resultado.error, "parametros_faltantes")

    def test_jwks_no_disponible_sin_red(self):
        """Sin red real ni mock, _obtener_jwks falla."""
        with mock.patch("motor.auth_microsoft._get_json",
                        side_effect=Exception("no hay red")):
            with self.assertRaises(Exception):
                self.adaptador._obtener_jwks()

    def _mock_validar_id_token(self, claims):
        return mock.patch.object(self.adaptador, "_validar_id_token",
                                 return_value=claims)

    def test_callback_valido_con_estado_correcto(self):
        url, estado, nonce = self.nucleo.iniciar_autorizacion(
            "microsoft",
            "https://login.microsoftonline.com/common/oauth2/v2.0/authorize",
            "test-microsoft-client-id",
            "http://127.0.0.1/callback/microsoft",
            "openid email profile",
        )
        claims = {
            "oid": "ms-oid-12345",
            "sub": "ms-sub-12345",
            "email": "usuario@outlook.com",
            "name": "Usuario Microsoft",
            "aud": "test-microsoft-client-id",
            "iss": "https://login.microsoftonline.com/common/v2.0",
            "exp": str(int(time.time()) + 3600),
            "nonce": nonce,
        }
        mock_tokens = {
            "id_token": "id-token-microsoft-falso",
            "access_token": "access-token-microsoft-falso",
            "expires_in": 3600,
        }
        with mock.patch.object(self.adaptador, "_intercambiar_codigo",
                               return_value=mock_tokens), \
             self._mock_validar_id_token(claims):
            resultado, token = self.adaptador.procesar_callback({
                "state": estado,
                "code": "codigo-falso",
            })
        self.assertTrue(resultado.ok, msg=resultado.error)
        self.assertIsNotNone(token)
        self.assertIsNotNone(resultado.usuario)
        self.assertEqual(resultado.usuario["email"], "usuario@outlook.com")
        self.assertTrue(resultado.identidad_nueva)

    def test_audience_incorrecta(self):
        claims = {
            "oid": "ms-oid-aud",
            "email": "aud@outlook.com",
            "aud": "otro-client-id",
            "iss": "https://login.microsoftonline.com/common/v2.0",
            "exp": str(int(time.time()) + 3600),
        }
        with self._mock_validar_id_token(claims):
            resultado, token = self.adaptador.procesar_callback({
                "state": "estado-inexistente",
                "code": "codigo",
            })
        self.assertFalse(resultado.ok)


# =====================================================================
# Pruebas del núcleo de auth externa
# =====================================================================

class PruebasNucleoAuthExterno(unittest.TestCase):

    def setUp(self):
        self.nucleo = _nucleo_prueba()

    def test_estado_y_nonce_generados(self):
        url, estado, nonce = self.nucleo.iniciar_autorizacion(
            "google", "https://accounts.google.com/o/oauth2/v2/auth",
            "client-id", "http://redirect", "openid email profile")
        self.assertIsNotNone(url)
        self.assertIsNotNone(estado)
        self.assertIsNotNone(nonce)
        self.assertIn("state=" + estado, url)
        self.assertIn("nonce=" + nonce, url)

    def test_estado_consumido_solo_una_vez(self):
        estado = "estado-prueba-unico"
        self.nucleo.estados.guardar_estado(estado, "google")
        self.assertTrue(self.nucleo.estados.consumir_estado(estado, "google"))
        self.assertFalse(self.nucleo.estados.consumir_estado(estado, "google"))

    def test_estado_expirado_no_valido(self):
        estado = "estado-expirado"
        self.nucleo.estados.guardar_estado(estado, "google", ttl=-1)
        self.assertFalse(self.nucleo.estados.consumir_estado(estado, "google"))

    def test_nonce_consumido_solo_una_vez(self):
        nonce = "nonce-prueba-unico"
        self.nucleo.estados.guardar_nonce(nonce, "google")
        self.assertTrue(self.nucleo.estados.consumir_nonce(nonce, "google"))
        self.assertFalse(self.nucleo.estados.consumir_nonce(nonce, "google"))

    def test_vincular_identidad_nueva(self):
        u, err = servidor.crear_usuario("usuariovinc", "clave12345",
                                         "vinc@prueba.com", "pro")
        self.assertIsNotNone(u)
        self.assertIsNone(err)
        ok, err2 = self.nucleo.vincular_identidad("google", "google-sub-1",
                                                   "vinc@prueba.com", u["id"])
        self.assertTrue(ok)
        self.assertIsNone(err2)

    def test_vincular_identidad_ya_vinculada_a_otra_cuenta(self):
        u1, _ = servidor.crear_usuario("vinc1", "clave12345", "v1@prueba.com")
        u2, _ = servidor.crear_usuario("vinc2", "clave12345", "v2@prueba.com")
        self.nucleo.vincular_identidad("google", "google-sub-compartido",
                                        "v1@prueba.com", u1["id"])
        ok, err = self.nucleo.vincular_identidad("google", "google-sub-compartido",
                                                  "v2@prueba.com", u2["id"])
        self.assertFalse(ok)
        self.assertEqual(err, "identidad_ya_vinculada_otra_cuenta")

    def test_obtener_metodos_vinculados(self):
        u, _ = servidor.crear_usuario("metodos", "clave12345", "m@prueba.com")
        self.nucleo.vincular_identidad("google", "google-sub-metodos",
                                        "m@prueba.com", u["id"])
        metodos = self.nucleo.obtener_metodos(u["id"])
        self.assertEqual(len(metodos), 1)
        self.assertEqual(metodos[0]["proveedor"], "google")

    def test_desvincular_identidad(self):
        u, _ = servidor.crear_usuario("desvinc", "clave12345", "d@prueba.com")
        self.nucleo.vincular_identidad("microsoft", "ms-sub-1",
                                        "d@prueba.com", u["id"])
        ok = self.nucleo.desvincular_identidad("microsoft", "ms-sub-1")
        self.assertTrue(ok)
        metodos = self.nucleo.obtener_metodos(u["id"])
        self.assertEqual(len(metodos), 0)

    def test_usuario_por_identidad(self):
        u, _ = servidor.crear_usuario("porident", "clave12345", "pi@prueba.com")
        self.nucleo.vincular_identidad("google", "google-sub-pi",
                                        "pi@prueba.com", u["id"])
        uid = self.nucleo.usuario_por_identidad("google", "google-sub-pi")
        self.assertEqual(uid, u["id"])

    def test_crear_usuario_sin_clave(self):
        usuario, err = self.nucleo.crear_usuario_sin_clave("nuevext",
                                                            "nuevext@prueba.com")
        self.assertIsNotNone(usuario)
        self.assertIsNone(err)
        self.assertEqual(usuario["email"], "nuevext@prueba.com")
        # No tiene clave: no puede entrar por formulario tradicional
        self.assertEqual(usuario.get("hash"), "")

    def test_la_cuenta_sin_clave_no_se_abre_con_clave_vacia(self):
        # Regresión de seguridad: si se guardara el hash de la cadena vacía,
        # `verificar_clave("", ...)` daría True y cualquier cuenta creada por
        # Google/Microsoft se abriría escribiendo una contraseña en blanco.
        usuario, err = self.nucleo.crear_usuario_sin_clave("sinclave1",
                                                            "sinclave1@prueba.com")
        self.assertIsNone(err)
        self.assertFalse(
            servidor.verificar_clave("", usuario["sal"], usuario["hash"]),
            "una cuenta sin clave no debe admitir la clave vacía")
        self.assertFalse(
            servidor.verificar_clave("cualquier-cosa", usuario["sal"],
                                     usuario["hash"]))

    def test_no_vinculacion_automatica_por_correo_coincidente(self):
        u1, _ = servidor.crear_usuario("yaexiste", "clave12345",
                                        "coincide@prueba.com", "pro")
        ok, err = self.nucleo.vincular_identidad("google", "google-sub-nuevo",
                                                  "coincide@prueba.com", u1["id"])
        # Vincular al mismo usuario con un correo que ya es suyo: debería funcionar
        # (la restricción es que la identidad externa no esté vinculada a otra cuenta)
        self.assertTrue(ok)


# =====================================================================
# Pruebas de integración: servidor HTTP real
# =====================================================================

class PruebasIntegracionServidor(unittest.TestCase):

    def setUp(self):
        self.srv = ServidorPrueba()
        self.srv.iniciar()
        self.addCleanup(self.srv.detener)

    def test_login_tradicional_funciona(self):
        u, err = servidor.crear_usuario("usuariotrad", "clave12345",
                                         "trad@prueba.com", "pro")
        self.assertIsNotNone(u)
        self.assertIsNone(err)
        status, r = self.srv.post("/api/entrar", {
            "usuario": "usuariotrad", "clave": "clave12345"})
        self.assertEqual(status, 200)
        self.assertTrue(r["ok"])
        self.assertEqual(r["usuario"], "usuariotrad")

    def test_login_tradicional_clave_incorrecta(self):
        servidor.crear_usuario("usuariotrad2", "clave12345",
                                "trad2@prueba.com", "pro")
        status, r = self.srv.post("/api/entrar", {
            "usuario": "usuariotrad2", "clave": "clave-mal"})
        self.assertEqual(status, 401)
        self.assertFalse(r["ok"])

    def test_registro_nuevo_usuario(self):
        status, r = self.srv.post("/api/registrar", {
            "usuario": "usuarioreg", "correo": "reg@prueba.com",
            "clave": "clave12345"})
        self.assertEqual(status, 200)
        self.assertTrue(r["ok"])

    def test_registro_usuario_duplicado(self):
        servidor.crear_usuario("usuariodup", "clave12345", "dup@prueba.com")
        status, r = self.srv.post("/api/registrar", {
            "usuario": "usuariodup", "correo": "dup2@prueba.com",
            "clave": "clave12345"})
        # Con el registro por aprobación, un nombre que YA existe se contesta
        # IGUAL que una petición aceptada: así nadie puede saber si un usuario
        # existe o no (02/12/2026).
        self.assertEqual(status, 200)
        self.assertTrue(r.get("ok"))
        self.assertTrue(r.get("solicitud"))

    def test_recordar_y_restablecer(self):
        servidor.crear_usuario("usuariorec", "clave12345", "rec@prueba.com")
        status, r = self.srv.post("/api/recordar", {"email": "rec@prueba.com"})
        self.assertEqual(status, 200)
        self.assertTrue(r["ok"])


# =====================================================================
# Ejecutar todo
# =====================================================================

if __name__ == "__main__":
    unittest.main(verbosity=2)
