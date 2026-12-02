"""El karaoke puntuado guarda la nota en el SERVIDOR (no en el navegador).

Antes el récord vivía en localStorage: se perdía al cambiar de móvil y no
había ranking de la casa. Ahora:
  · la nota se guarda SOLO si supera la anterior de esa cuenta y canción;
  · el ranking de la casa enseña nombre y nota, NADA más (ni correos);
  · sin sesión, no hay rutas que valgan.

Uso: python3 -m unittest tests.test_karaoke_notas -v
"""

import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from tests.test_servidor import Cliente, ServidorDePrueba  # noqa: E402


class PruebasKaraokeNotas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba(env_extra={"SOUNDDS_MB_APAGADO": "1"})
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        st, _ = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert st == 200, "no entra admin"

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def _cuenta(self, nombre):
        st, _ = self.admin.post("/api/admin/crear-usuario",
                                {"usuario": nombre,
                                 "clave": "clave-larga-ya", "rol": "pro"})
        self.assertEqual(st, 200)
        c = Cliente(self.puerto)
        st, _ = c.entrar(nombre, "clave-larga-ya")
        self.assertEqual(st, 200)
        return c

    def test_guarda_y_solo_mejora(self):
        c = self._cuenta("cantante")
        st, js = c.post("/api/karaoke/nota",
                        {"cancion_id": "c1", "nota": 61, "afinacion": 80,
                         "precision": 40, "puntos": 500})
        self.assertEqual(st, 200)
        self.assertTrue(js.get("ok"))
        self.assertTrue(js.get("record"), "la primera siempre es récord")

        # una nota peor NO debe borrar la buena
        st, js = c.post("/api/karaoke/nota",
                        {"cancion_id": "c1", "nota": 40, "afinacion": 50,
                         "precision": 20, "puntos": 100})
        self.assertFalse(js.get("record"))
        self.assertEqual(js.get("anterior"), 61)

        # una mejor sí
        st, js = c.post("/api/karaoke/nota",
                        {"cancion_id": "c1", "nota": 88, "afinacion": 95,
                         "precision": 70, "puntos": 900})
        self.assertTrue(js.get("record"))

        st, js = c.get("/api/karaoke/ranking")
        self.assertTrue(js.get("ok"))
        self.assertEqual(js["mias"][0]["nota"], 88)
        self.assertGreaterEqual(js["media"], 88)

    def test_ranking_de_la_casa_sin_datos_personales(self):
        a = self._cuenta("canta_a")
        b = self._cuenta("canta_b")
        a.post("/api/karaoke/nota", {"cancion_id": "c1", "nota": 70})
        a.post("/api/karaoke/nota", {"cancion_id": "c2", "nota": 90})
        b.post("/api/karaoke/nota", {"cancion_id": "c1", "nota": 80})
        st, js = a.get("/api/karaoke/ranking")
        self.assertEqual(st, 200)
        nombres = [f["usuario"] for f in js["casa"]]
        self.assertIn("canta_a", nombres)
        self.assertIn("canta_b", nombres)
        # ni un correo ni una clave: solo nombre y nota
        crudo = repr(js["casa"])
        self.assertNotIn("@", crudo)
        self.assertNotIn("hash", crudo)
        self.assertNotIn("sal", crudo)
        # el número 1 es el de nota más alta
        self.assertEqual(js["casa"][0]["nota"], max(f["nota"] for f in js["casa"]))

    def test_sin_sesion_no_hay_ruta(self):
        c = Cliente(self.puerto)
        for ruta in ("/api/karaoke/ranking",):
            st, _ = c.get(ruta)
            self.assertEqual(st, 401)
        st, _ = c.post("/api/karaoke/nota", {"cancion_id": "c1", "nota": 50})
        self.assertEqual(st, 401)

    def test_nota_sin_cancion_se_dice(self):
        c = self._cuenta("cantante2")
        st, js = c.post("/api/karaoke/nota", {"nota": 50})
        self.assertEqual(st, 400)


if __name__ == "__main__":
    unittest.main()