"""Solicitudes de cuenta Pro: 15 € al año, las aprueba un administrador.

Mismo patrón que LibraryDS (copiado el 02/12/2026): el usuario NUNCA se
concede Pro a sí mismo; lo pide y un administrador lo aprueba cuando tiene el
pago.

Uso: python3 -m unittest tests.test_pro_solicitudes -v
"""

import os
import sqlite3
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from tests.test_servidor import Cliente, ServidorDePrueba  # noqa: E402


class PruebasPro(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba(env_extra={"SOUNDDS_MB_APAGADO": "1"})
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        st, _ = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert st == 200
        st, _ = cls.admin.post("/api/admin/crear-usuario",
                               # cuenta normal: rol pro, MODALIDAD free (la
                               # de prueba). Pedir Pro tiene sentido desde ahí.
                               {"usuario": "quiquiere",
                                "clave": "clave-larga-ya", "rol": "pro",
                                "modalidad": "free",
                                "email": "quiquiere@ejemplo.com"})
        assert st == 200
        cls.yo = Cliente(cls.puerto)
        st, _ = cls.yo.entrar("quiquiere", "clave-larga-ya")
        assert st == 200

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def tearDown(self):
        # Si una prueba ha aprobado el Pro, la cuenta vuelve a su estado
        # normal: si no, las siguientes ya la encuentran «Pro» y no prueban
        # lo suyo.
        self.admin.post("/api/admin/usuario-editar",
                        {"usuario": "quiquiere", "modalidad": "free"})
        conn = sqlite3.connect(os.path.join(self.srv.datos, "soundds.db"))
        for tabla in ("pro_solicitudes", "solicitudes_ingreso"):
            try:
                conn.execute("DELETE FROM " + tabla)
            except sqlite3.OperationalError:
                pass
        conn.commit()
        conn.close()

    def setUp(self):
        # Cada prueba empieza sin solicitudes: si no, la de una prueba
        # estorba a la siguiente («ya tienes una solicitud pendiente»).
        conn = sqlite3.connect(os.path.join(self.srv.datos, "soundds.db"))
        for tabla in ("pro_solicitudes", "solicitudes_ingreso"):
            try:
                conn.execute("DELETE FROM " + tabla)
            except sqlite3.OperationalError:
                pass          # la tabla la crea el servidor al usarla
        conn.commit()
        conn.close()

    def test_pedir_pro_crea_una_solicitud(self):
        st, js = self.yo.post("/api/pro/solicitar", {})
        self.assertEqual(st, 200, js)
        self.assertTrue(js["ok"])
        st, js = self.yo.get("/api/pro/estado")
        self.assertFalse(js["pro"])
        self.assertTrue(js["solicitud_pendiente"])
        self.assertEqual(js["precio"], 15)

    def test_no_puede_pedir_dos_veces(self):
        self.yo.post("/api/pro/solicitar", {})
        st, js = self.yo.post("/api/pro/solicitar", {})
        self.assertEqual(st, 400)
        self.assertIn("error", js)

    def test_un_usuario_no_se_puede_aprobar_a_si_mismo(self):
        self.yo.post("/api/pro/solicitar", {})
        # La ruta de aprobar es de ADMINISTRACIÓN: con cuenta normal, 403
        st, _ = self.yo.post("/api/admin/pro/resolver",
                             {"id": 1, "aprobar": True})
        self.assertEqual(st, 403)

    def test_sin_sesion_las_rutas_de_admin_no_existen(self):
        c = Cliente(self.puerto)
        self.assertEqual(c.post("/api/admin/pro/resolver",
                                {"id": 1, "aprobar": True})[0], 401)
        self.assertEqual(c.get("/api/admin/pro/solicitudes")[0], 401)

    def test_el_admin_aprueba_y_la_cuenta_pasa_a_pro(self):
        self.yo.post("/api/pro/solicitar", {})
        st, js = self.admin.get("/api/admin/pro/solicitudes")
        sol = js["solicitudes"][0]
        st, js = self.admin.post("/api/admin/pro/resolver",
                                 {"id": sol["id"], "aprobar": True})
        self.assertEqual(st, 200, js)
        self.assertTrue(js["ok"])
        st, js = self.yo.get("/api/pro/estado")
        self.assertTrue(js["pro"], "la cuenta debe quedar en Pro")

    def test_rechazar_no_cambia_nada(self):
        self.yo.post("/api/pro/solicitar", {})
        sol = self.admin.get("/api/admin/pro/solicitudes")[1]["solicitudes"][0]
        st, js = self.admin.post("/api/admin/pro/resolver",
                                 {"id": sol["id"], "aprobar": False,
                                  "motivo": "aún no"})
        self.assertEqual(st, 200)
        st, js = self.yo.get("/api/pro/estado")
        self.assertFalse(js["pro"])
        self.assertFalse(js["solicitud_pendiente"])

    def test_sin_sesion_no_hay_ruta(self):
        c = Cliente(self.puerto)
        self.assertEqual(c.get("/api/pro/estado")[0], 401)
        self.assertEqual(c.post("/api/pro/solicitar", {})[0], 401)
        self.assertEqual(c.get("/api/admin/solicitudes")[0], 401)


if __name__ == "__main__":
    unittest.main()