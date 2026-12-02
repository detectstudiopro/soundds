"""El panel familiar, visible o no, cuenta por cuenta.

Pedido de Albert (02/12/2026): «vamos a poner el panel familiar con opción de
ocultarlo a cada usuario. En el mismo sitio donde gestionamos los usuarios, un
check de activado o no activado para que sea visible por el usuario o no».

Aquí queda fijado:
  1. por omisión SÍ se ve (nada cambia para las cuentas de siempre);
  2. quien administra lo puede apagar cuenta por cuenta;
  3. la cuenta lo recibe en su sesión (`/api/estado` → `panel_familiar`), para
     que el botón ni aparezca;
  4. apagarlo no toca nada más (rol, modalidad, música);
  5. en el panel de administración hay un interruptor por fila;
  6. sin sesión de administrador no se puede cambiar.

Uso: python3 -m unittest tests.test_panel_familiar -v
"""

import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from tests.test_servidor import Cliente, ServidorDePrueba  # noqa: E402


class PruebasPanelFamiliar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba(env_extra={"SOUNDDS_MB_APAGADO": "1"})
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        st, _ = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert st == 200
        st, _ = cls.admin.post("/api/admin/crear-usuario",
                               {"usuario": "vecino", "clave": "clave-larga-ya",
                                "rol": "pro"})
        assert st == 200
        cls.vecino = Cliente(cls.puerto)
        st, _ = cls.vecino.entrar("vecino", "clave-larga-ya")
        assert st == 200

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def tearDown(self):
        # Cada prueba empieza con el panel visible: si no, la que apaga el
        # panel estorba a la que comprueba el valor por omisión.
        self.admin.post("/api/admin/usuario-editar",
                        {"usuario": "vecino", "panel_familiar": True})

    def test_por_omision_se_ve(self):
        st, js = self.vecino.get("/api/estado")
        self.assertTrue(js.get("conectado"))
        self.assertTrue(js.get("panel_familiar"),
                        "las cuentas de siempre deben seguir viéndolo")

    def test_apagarlo_se_guarda_y_llega_a_la_cuenta(self):
        st, js = self.admin.post("/api/admin/usuario-editar",
                                 {"usuario": "vecino",
                                  "panel_familiar": False})
        self.assertEqual(st, 200, js)
        st, js = self.vecino.get("/api/estado")
        self.assertFalse(js.get("panel_familiar"))
        # y la preferencia queda en la ficha
        st, js = self.admin.get("/api/admin/usuarios")
        reg = [u for u in js["usuarios"] if u["usuario"] == "vecino"][0]
        self.assertFalse(reg["pref"].get("panel_familiar"))

    def test_volver_a_encenderlo(self):
        self.admin.post("/api/admin/usuario-editar",
                        {"usuario": "vecino", "panel_familiar": False})
        st, js = self.admin.post("/api/admin/usuario-editar",
                                 {"usuario": "vecino", "panel_familiar": True})
        self.assertEqual(st, 200, js)
        st, js = self.vecino.get("/api/estado")
        self.assertTrue(js.get("panel_familiar"))

    def test_apagarlo_no_toca_el_resto(self):
        antes = self.vecino.get("/api/estado")[1]
        self.admin.post("/api/admin/usuario-editar",
                        {"usuario": "vecino", "panel_familiar": False})
        despues = self.vecino.get("/api/estado")[1]
        for k in ("usuario", "id", "rol", "modalidad", "pro"):
            self.assertEqual(antes.get(k), despues.get(k),
                             "apagar el panel no debe cambiar " + k)
        # y la música sigue sonando
        self.assertEqual(self.vecino.get("/api/biblioteca")[0], 200)

    def test_sin_sesion_de_admin_no_se_cambia(self):
        c = Cliente(self.puerto)
        st, _ = c.post("/api/admin/usuario-editar",
                       {"usuario": "vecino", "panel_familiar": False})
        self.assertIn(st, (401, 403))


class PruebasInterfazPanelFamiliar(unittest.TestCase):
    """El panel de administración: un interruptor por fila, y el botón del
    usuario solo aparece si le toca."""

    @classmethod
    def setUpClass(cls):
        cls.BASE = BASE
        with open(os.path.join(BASE, "js", "app.js"), encoding="utf-8") as f:
            cls.app = f.read()
        with open(os.path.join(BASE, "index.html"), encoding="utf-8") as f:
            cls.html = f.read()

    def test_hay_interruptor_por_fila(self):
        self.assertIn('data-familiar="', self.app)
        self.assertIn("'admin.panelFamiliar'", self.app)

    def test_el_boton_del_usuario_se_oculta_si_no_toca(self):
        i = self.app.index("$('fam-ver')")
        trozo = self.app[i - 300:i + 200]
        self.assertIn("hidden = usuario.panel_familiar === false", trozo)

    def test_la_columna_nueva_esta_en_la_tabla(self):
        self.assertIn("admin.thPanelFamiliar", self.html)
        self.assertIn("ayuda.panelFamiliar", self.html)


if __name__ == "__main__":
    unittest.main()