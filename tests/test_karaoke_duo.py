"""Dúo de karaoke: DOS móviles, la misma canción, cada uno con su mitad.

El servidor es el que manda la sincronía y el que junta las DOS notas, para
que las dos pantallas vean lo mismo sin depender del reloj de cada móvil:

  · crear/unir con código de 5 letras (como «Amb els teus»);
  · un dúo admite DOS personas: el tercero recibe `duo_lleno`;
  · «listo» de los DOS y el servidor fija la hora de empezar (t0 + 2,5 s);
  · solo el anfitrión manda la posición (latir);
  · la nota de cada mitad y el resultado JUNTADO (suma de puntos, nota media).

Uso: python3 -m unittest tests.test_karaoke_duo -v
"""

import os
import sys
import time
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from tests.test_servidor import Cliente, ServidorDePrueba  # noqa: E402


class PruebasDuoKaraoke(unittest.TestCase):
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

    def _duo(self, sufijo):
        """Dos cuentas y el dúo ya abierto por la primera. Devuelve
        (anfitrión, invitado, código)."""
        a = self._cuenta("duo_anfitrion_" + sufijo)
        b = self._cuenta("duo_invitado_" + sufijo)
        st, js = a.post("/api/duo/crear", {"cancion": "c1"})
        self.assertEqual(st, 200, js)
        self.assertTrue(js.get("ok"))
        codigo = js["sala"]
        self.assertEqual(len(codigo), 5, "el código son 5 letras")
        return a, b, codigo

    # ---------------------------------------------------------- abrir y unir
    def test_abrir_y_unir_con_codigo(self):
        a, b, codigo = self._duo("abrir")
        st, js = b.post("/api/duo/unir", {"sala": codigo})
        self.assertEqual(st, 200, js)
        self.assertEqual(js["mitad"], 1, "el anfitrion canta la mitad 0")
        self.assertEqual(js["anfitrion"], "duo_anfitrion_abrir")

        # el anfitrión, al unirse a SU dúo, sigue siendo la mitad 0
        st, js = a.post("/api/duo/unir", {"sala": codigo})
        self.assertEqual(st, 200, js)
        self.assertEqual(js["mitad"], 0)

        st, js = a.get("/api/duo/estado?sala=" + codigo)
        self.assertEqual(st, 200, js)
        self.assertEqual(js["invitado"], "duo_invitado_abrir")
        self.assertEqual(js["cancion"], "c1")

    def test_sin_sesion_no_hay_duo(self):
        suelto = Cliente(self.puerto)
        st, _ = suelto.post("/api/duo/crear", {"cancion": "c1"})
        self.assertEqual(st, 401)
        st, _ = suelto.post("/api/duo/unir", {"sala": "AAAAA"})
        self.assertEqual(st, 401)

    def test_codigo_inexistente(self):
        a = self._cuenta("duo_fantasma")
        st, js = a.post("/api/duo/unir", {"sala": "ZZZZZ"})
        self.assertEqual(st, 404, js)
        self.assertEqual(js.get("error"), "sala_no_existe")

    def test_un_duo_admite_dos_y_no_tres(self):
        a, b, codigo = self._duo("lleno")
        st, js = b.post("/api/duo/unir", {"sala": codigo})
        self.assertEqual(st, 200)
        c = self._cuenta("duo_tercero")
        st, js = c.post("/api/duo/unir", {"sala": codigo})
        self.assertEqual(st, 409, js)
        self.assertEqual(js.get("error"), "duo_lleno")

    def test_salir_cierra_el_duo(self):
        a, b, codigo = self._duo("salir")
        st, js = a.post("/api/duo/salir", {"sala": codigo})
        self.assertEqual(st, 200)
        st, js = a.get("/api/duo/estado?sala=" + codigo)
        self.assertEqual(st, 404, "fuera de la sala no hay estado")
        self.assertEqual(js.get("error"), "sala_no_existe")

    # ------------------------------------------------------------- sincronía
    def test_listo_de_los_dos_fija_la_hora_de_empezar(self):
        a, b, codigo = self._duo("t0")
        b.post("/api/duo/unir", {"sala": codigo})
        antes = time.time()
        st, js = a.post("/api/duo/listo", {"sala": codigo, "cancion": "c1"})
        self.assertEqual(st, 200, js)
        self.assertEqual(js["listos"], 1)
        self.assertIsNone(js["t0"], "con uno solo no se empieza")

        st, js = b.post("/api/duo/listo", {"sala": codigo})
        self.assertEqual(st, 200, js)
        self.assertEqual(js["listos"], 2)
        self.assertIsNotNone(js["t0"], "los DOS listos: ya se cuándo se empieza")
        # la hora la fija el servidor, con margen para que ambos móviles
        # lleguen a arrancar
        self.assertGreaterEqual(js["t0"], antes + 2.0)
        self.assertLessEqual(js["t0"], time.time() + 4.0)

        # los dos ven la MISMA hora al leer el estado
        _, js_a = a.get("/api/duo/estado?sala=" + codigo)
        _, js_b = b.get("/api/duo/estado?sala=" + codigo)
        self.assertEqual(js_a["t0"], js["t0"])
        self.assertEqual(js_b["t0"], js["t0"])

    def test_listo_de_alguien_de_fuera_no_cuenta(self):
        a, b, codigo = self._duo("fuera")
        c = self._cuenta("duo_intruso")
        st, js = c.post("/api/duo/listo", {"sala": codigo})
        self.assertEqual(st, 403, js)

    def test_solo_el_anfitrion_manda_posicion(self):
        a, b, codigo = self._duo("latir")
        b.post("/api/duo/unir", {"sala": codigo})
        st, _ = b.post("/api/duo/latir",
                       {"sala": codigo, "cancion": "c1",
                        "segundos": 12, "sonando": True})
        self.assertEqual(st, 403, "la posición la manda el anfitrión")

        st, js = a.post("/api/duo/latir",
                        {"sala": codigo, "cancion": "c1",
                         "segundos": 12, "sonando": True})
        self.assertEqual(st, 200, js)
        _, estado = a.get("/api/duo/estado?sala=" + codigo)
        self.assertEqual(estado["estado"]["segundos"], 12)
        self.assertTrue(estado["estado"]["sonando"])
        self.assertEqual(estado["estado"]["cancion"], "c1")

    # ------------------------------------------------------------------ notas
    def test_las_dos_notas_se_juntan_en_un_solo_resultado(self):
        a, b, codigo = self._duo("notas")
        b.post("/api/duo/unir", {"sala": codigo})

        # la primera mitad manda su nota: todavía no hay resultado
        st, js = a.post("/api/duo/nota",
                        {"sala": codigo, "nota": 80, "afinacion": 90,
                         "precision": 70, "puntos": 600, "frases": 10})
        self.assertEqual(st, 200, js)
        self.assertEqual(js["cuantas"], 1)
        self.assertIsNone(js["resultado"], "falta la otra mitad")

        # la segunda: ya hay LAS DOS y el servidor junta
        st, js = b.post("/api/duo/nota",
                        {"sala": codigo, "nota": 60, "afinacion": 70,
                         "precision": 50, "puntos": 400, "frases": 6})
        self.assertEqual(st, 200, js)
        self.assertEqual(js["cuantas"], 2)
        r = js["resultado"]
        self.assertIsNotNone(r, "con las DOS mitades hay resultado")
        self.assertEqual(r["puntos"], 1000, "los puntos se SUMAN")
        self.assertEqual(r["frases"], 16, "las frases se SUMAN")
        self.assertEqual(r["nota"], 70, "la nota es la MEDIA")
        self.assertEqual(r["afinacion"], 80)
        self.assertEqual(r["precision"], 60)
        self.assertEqual(sorted(g["nombre"] for g in r["gente"]),
                         ["duo_anfitrion_notas", "duo_invitado_notas"])

        # y el resultado es el MISMO si lo vuelve a leer la otra mitad
        _, estado = b.get("/api/duo/estado?sala=" + codigo)
        self.assertEqual(len(estado["notas"]), 2)
        self.assertEqual(estado["resultado"]["puntos"], 1000)

    def test_la_nota_la_da_solo_quien_canta(self):
        a, b, codigo = self._duo("solo")
        c = self._cuenta("duo_miron")
        st, js = c.post("/api/duo/nota",
                        {"sala": codigo, "nota": 99, "puntos": 1})
        self.assertEqual(st, 403, js)

    def test_las_notas_no_se_pasan_de_100(self):
        a, b, codigo = self._duo("tope")
        st, js = a.post("/api/duo/nota",
                        {"sala": codigo, "nota": 5000, "afinacion": -3,
                         "precision": 999999999, "puntos": "mucho",
                         "frases": None})
        self.assertEqual(st, 200, js)
        # resultado es None con una sola mitad: leer el estado directamente
        _, estado = a.get("/api/duo/estado?sala=" + codigo)
        mia = [g for g in estado["notas"] if g["nombre"] == "duo_anfitrion_tope"]
        self.assertEqual(len(mia), 1)
        self.assertEqual(mia[0]["nota"], 100, "tope de 100")
        self.assertEqual(mia[0]["afinacion"], 0, "nada por debajo de 0")
        self.assertEqual(mia[0]["precision"], 1000000)
        self.assertEqual(mia[0]["puntos"], 0, "texto no es número")
        self.assertEqual(mia[0]["frases"], 0, "None no es número")


if __name__ == "__main__":
    unittest.main()
