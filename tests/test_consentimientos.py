"""Pruebas del consentimiento por defecto (decisión del 24/11/2026).

Regla que se comprueba: **una cuenta nueva nace con todo activado**. Quien no
quiera que se recojan sus datos tiene que desactivarlo a mano en «Privacidad y
mis datos». No es al revés.

Antes pasaba al contrario: sin un registro guardado, el consentimiento se daba
por «sin confirmar» y la casilla salía desmarcada.

Uso: python3 -m unittest tests.test_consentimientos
"""

import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, "tests", "simulado"))

from tests.test_servidor import Cliente, ServidorDePrueba  # noqa: E402
import servidor  # noqa: E402


class PruebasConsentimiento(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        assert cls.admin.entrar("admin", cls.srv.clave_admin)[0] == 200

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def _usuario(self):
        nom = "cons%d" % (PruebasConsentimiento.n + 1)
        PruebasConsentimiento.n += 1
        estado, _ = self.admin.post("/api/admin/crear-usuario",
                                    {"usuario": nom, "rol": "pro",
                                     "clave": "clave-larga-1"})
        assert estado == 200
        c = Cliente(self.puerto)
        assert c.entrar(nom, "clave-larga-1")[0] == 200
        return nom, c

    n = 0

    def test_cuenta_nueva_nace_con_todo_activo(self):
        nom, c = self._usuario()
        estado, js = c.get("/api/consentimientos")
        self.assertEqual(estado, 200, js)
        f = js["finalidades"]
        for fin in ("personalizacion", "resumenes", "comunicaciones"):
            self.assertEqual(f[fin]["estado"], "activo",
                             "%s debería nacer activo: %r" % (fin, f[fin]))
        # servicio no es elegible: va implícito.
        self.assertEqual(f["servicio"]["estado"], "implicito")

    def test_se_puede_quitar_y_queda_guardado(self):
        nom, c = self._usuario()
        estado, _ = c.post("/api/consentimientos",
                           {"finalidad": "comunicaciones",
                            "accion": "revocar"})
        self.assertEqual(estado, 200)
        estado, js = c.get("/api/consentimientos")
        self.assertEqual(js["finalidades"]["comunicaciones"]["estado"],
                         "sin_confirmar")
        # Y se puede volver a activar.
        c.post("/api/consentimientos",
               {"finalidad": "comunicaciones", "accion": "aceptar"})
        estado, js = c.get("/api/consentimientos")
        self.assertEqual(js["finalidades"]["comunicaciones"]["estado"],
                         "activo")

    def test_quitar_uno_no_quita_los_demas(self):
        nom, c = self._usuario()
        c.post("/api/consentimientos",
               {"finalidad": "resumenes", "accion": "revocar"})
        estado, js = c.get("/api/consentimientos")
        f = js["finalidades"]
        self.assertEqual(f["resumenes"]["estado"], "sin_confirmar")
        self.assertEqual(f["personalizacion"]["estado"], "activo")
        self.assertEqual(f["comunicaciones"]["estado"], "activo")

    def test_sin_registro_previo_sigue_activo(self):
        """Una cuenta ANTIGUA, de cuando el consentimiento nacía apagado, tiene
        que seguir viendo todo activado: la regla es del servicio, no de cuándo
        se creó la cuenta. Se prueba a nivel de unidad porque es la regla, no el
        cableado HTTP, lo que se está comprobando."""
        # Un id que no tiene ningún registro guardado.
        self.assertTrue(servidor.consent_activo("u_inexistente", "personalizacion"))
        self.assertTrue(servidor.consent_activo("u_inexistente", "resumenes"))
        self.assertTrue(servidor.consent_activo("u_inexistente", "comunicaciones"))
        # Y «servicio» siempre, que sin ella la app no arranca.
        self.assertTrue(servidor.consent_activo("u_inexistente", "servicio"))

    def test_servidor_no_acepta_servicio_como_finalidad(self):
        nom, c = self._usuario()
        estado, js = c.post("/api/consentimientos",
                            {"finalidad": "servicio", "accion": "revocar"})
        self.assertEqual(estado, 400, js)


if __name__ == "__main__":
    unittest.main(verbosity=2)