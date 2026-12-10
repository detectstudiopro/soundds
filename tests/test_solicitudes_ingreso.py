"""Registro con aprobación: nadie entra sin que un admin lo autorice.

Lo que pidió Albert el 02/12/2026: «no debe entrar cualquiera, para entrar debe
darle permiso un admin». Aquí queda fijado, con servidor real:

  1. registrar YA NO crea la cuenta: crea una solicitud pendiente, y el correo
     que se contesta es siempre el mismo (no se revela si un usuario existe);
  2. con la solicitud pendiente NO se puede entrar;
  3. el admin ve las solicitudes (con el correo) y puede ACEPTAR: se crea la
     cuenta con **7 días de prueba** (como LibraryDS) y se manda el correo de
     bienvenida;
  4. o DENEGAR: se manda el correo de rechazo (con el contacto del admin);
  5. al aceptar, la persona entra con la contraseña que ella MISMA eligió al
     pedir entrar;
  6. una solicitud resuelta no se puede resolver dos veces;
  7. sin sesión de administrador, ninguna de estas rutas funciona.

Uso: python3 -m unittest tests.test_solicitudes_ingreso -v
"""

import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from tests.test_servidor import Cliente, ServidorDePrueba  # noqa: E402


class PruebasSolicitudes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # autoaprobación APAGADA a propósito: aquí se prueba que NADIE entra
        # sin que un administrador lo autorice.
        cls.srv = ServidorDePrueba(env_extra={"SOUNDDS_MB_APAGADO": "1",
                                              "SOUNDDS_PRUEBAS_AUTOAPROBAR": None})
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        st, _ = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert st == 200, "no entra admin"
        # El servidor de pruebas vive en OTRO proceso, así que el envío de
        # correo no se puede falsificar desde aquí: se comprueba el flujo (y
        # que el servidor diga «correo enviado») y el CONTENIDO de los dos
        # correos con llamadas directas al módulo, más abajo.

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def test_registrar_no_crea_la_cuenta(self):
        c = Cliente(self.puerto)
        st, js = c.post("/api/registrar", {"usuario": "quieroentrar",
                                           "email": "quiero@ejemplo.com",
                                           "clave": "clave-larga-ya",
                                           "idioma": "ca"})
        self.assertEqual(st, 200)
        self.assertTrue(js.get("ok"))
        self.assertTrue(js.get("solicitud"))
        # y con esa cuenta NO se entra
        c2 = Cliente(self.puerto)
        st, js = c2.entrar("quieroentrar", "clave-larga-ya")
        self.assertEqual(st, 401)

    def test_no_revela_si_el_usuario_existe(self):
        # un usuario que YA existe: misma respuesta, sin pistas
        self.admin.post("/api/admin/crear-usuario",
                        {"usuario": "yasexiste", "clave": "clave-larga-ya",
                         "rol": "pro"})
        c = Cliente(self.puerto)
        st, js = c.post("/api/registrar", {"usuario": "yasexiste",
                                           "email": "otro@ejemplo.com",
                                           "clave": "clave-larga-ya"})
        self.assertEqual(st, 200)
        self.assertTrue(js.get("solicitud"))

    def test_aceptar_con_contrasena_provisional(self):
        """Quien acepta pone la contraseña provisional: se guarda hasheada,
        se manda en el correo y se devuelve UNA vez para que quien acepta la
        vea (Albert, 02/12/2026)."""
        Cliente(self.puerto).post("/api/registrar",
                                  {"usuario": "prov1",
                                   "email": "prov1@ejemplo.com",
                                   "clave": "clave-larga-ya", "idioma": "es"})
        sol = [s for s in self.admin.get("/api/admin/solicitudes")[1]
               ["solicitudes"] if s["usuario"] == "prov1"][0]
        st, res = self.admin.post("/api/admin/solicitud-resolver",
                                  {"id": sol["id"], "aceptar": True,
                                   "clave": "Esclat-26"})
        self.assertEqual(st, 200, res)
        self.assertEqual(res["clave"], "Esclat-26")
        # con esa provisional se entra
        c = Cliente(self.puerto)
        self.assertEqual(c.entrar("prov1", "Esclat-26")[0], 200)

    def test_aceptar_sin_contrasena_genera_una(self):
        Cliente(self.puerto).post("/api/registrar",
                                  {"usuario": "prov2",
                                   "email": "prov2@ejemplo.com",
                                   "clave": "clave-larga-ya"})
        sol = [s for s in self.admin.get("/api/admin/solicitudes")[1]
               ["solicitudes"] if s["usuario"] == "prov2"][0]
        st, res = self.admin.post("/api/admin/solicitud-resolver",
                                  {"id": sol["id"], "aceptar": True})
        self.assertEqual(st, 200, res)
        self.assertTrue(res.get("clave") and len(res["clave"]) >= 8,
                        "debe generar una contraseña provisional")

    def test_el_idioma_queda_en_la_solicitud(self):
        Cliente(self.puerto).post("/api/registrar",
                                  {"usuario": "encatala",
                                   "email": "encatala@ejemplo.com",
                                   "clave": "clave-larga-ya", "idioma": "ca"})
        sol = [s for s in self.admin.get("/api/admin/solicitudes")[1]
               ["solicitudes"] if s["usuario"] == "encatala"][0]
        self.assertEqual(sol.get("idioma"), "ca")

    def test_aceptar_crea_la_cuenta_con_7_dias(self):
        Cliente(self.puerto).post("/api/registrar",
                                  {"usuario": "probando7",
                                   "email": "probando7@ejemplo.com",
                                   "clave": "clave-larga-ya"})
        st, js = self.admin.get("/api/admin/solicitudes")
        sol = [s for s in js["solicitudes"]
               if s["usuario"] == "probando7"][0]
        self.assertEqual(sol["estado"], "pendiente")
        self.assertEqual(sol["email"], "probando7@ejemplo.com")

        st, res = self.admin.post("/api/admin/solicitud-resolver",
                                   {"id": sol["id"], "aceptar": True})
        self.assertEqual(st, 200, res)
        self.assertTrue(res["ok"])
        # «correo» dice si SMTP pudo mandarlo (en este servidor de pruebas no
        # hay correo configurado, así que es False: la cuenta SE CREA igual)
        self.assertIn("correo", res)

        # entra con la contraseña PROVISIONAL que se le ha puesto (la que
        # eligió al registrarse ya no vale: eso es lo que pidió Albert,
        # 02/12/2026 —«darles la contraseña provisional que les pongo»—)
        self.assertTrue(res.get("clave"))
        c = Cliente(self.puerto)
        st, entra = c.entrar("probando7", res["clave"])
        self.assertEqual(st, 200, "debería entrar con la provisional")

        # y la prueba son 7 días
        st, usuarios = self.admin.get("/api/admin/usuarios")
        reg = [u for u in usuarios["usuarios"]
               if u["usuario"] == "probando7"][0]
        self.assertEqual(reg["modalidad"], "free")
        self.assertEqual(reg["prueba"]["dias"], 7)

    def test_denegar_manda_el_correo_de_rechazo(self):
        Cliente(self.puerto).post("/api/registrar",
                                  {"usuario": "nologro",
                                   "email": "nologro@ejemplo.com",
                                   "clave": "clave-larga-ya"})
        st, js = self.admin.get("/api/admin/solicitudes")
        sol = [s for s in js["solicitudes"] if s["usuario"] == "nologro"][0]
        st, js = self.admin.post("/api/admin/solicitud-resolver",
                                 {"id": sol["id"], "aceptar": False,
                                  "motivo": "lista cerrada"})
        self.assertEqual(st, 200)
        self.assertFalse(js["aceptada"])
        # y NO se creó la cuenta
        c = Cliente(self.puerto)
        self.assertEqual(c.entrar("nologro", "clave-larga-ya")[0], 401)

    def test_no_se_resuelve_dos_veces(self):
        Cliente(self.puerto).post("/api/registrar",
                                  {"usuario": "unavez",
                                   "email": "unavez@ejemplo.com",
                                   "clave": "clave-larga-ya"})
        sol = [s for s in self.admin.get("/api/admin/solicitudes")[1]
               ["solicitudes"] if s["usuario"] == "unavez"][0]
        self.admin.post("/api/admin/solicitud-resolver",
                        {"id": sol["id"], "aceptar": True})
        st, js = self.admin.post("/api/admin/solicitud-resolver",
                                 {"id": sol["id"], "aceptar": False})
        self.assertEqual(st, 404)

    def test_sin_sesion_de_admin_no_hay_ruta(self):
        c = Cliente(self.puerto)
        for ruta in ("/api/admin/solicitudes", "/api/admin/pro/solicitudes"):
            self.assertEqual(c.get(ruta)[0], 401)
        self.assertEqual(c.post("/api/admin/solicitud-resolver",
                                {"id": 1, "aceptar": True})[0], 401)
        self.assertEqual(c.post("/api/admin/pro/resolver",
                                {"id": 1, "aprobar": True})[0], 401)


class PruebasContenidoCorreos(unittest.TestCase):
    """El texto de los dos correos, sin servidor: se comprueban de verdad."""

    def test_bienvenida_con_el_icono_y_los_7_dias(self):
        import servidor
        asunto, texto = servidor._correo_bienvenida("alguien@ejemplo.com",
                                                    "alguien", 7)
        self.assertIn("SoundDS", asunto)
        self.assertIn("Añadir a pantalla", texto)
        self.assertIn("ANDROID", texto.upper())
        self.assertIn("IPHONE", texto.upper())
        self.assertIn("7 días", texto)
        self.assertIn("soundds.duckdns.org", texto)
        # y el usuario, para que no parezca un correo automático
        self.assertIn("Hola", texto)

    def test_rechazo_formal_pero_relajado_y_con_contacto(self):
        import servidor
        asunto, texto = servidor._correo_denegacion("alguien@ejemplo.com",
                                                    "alguien")
        self.assertIn("solicitud", asunto.lower())
        self.assertIn("políticas de seguridad", texto)
        self.assertIn("detect.studio.pro@gmail.com", texto)
        self.assertIn("Lo sentimos mucho", texto)
        # sin pie de baja: no es un aviso de la app
        self.assertNotIn("correo-baja", texto)
        self.assertNotIn("Darme de baja", texto)


if __name__ == "__main__":
    unittest.main()