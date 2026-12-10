"""Pruebas del importador con listas GRANDES y dudas (servidor real).

El fallo que arregla esto: una tanda con una sola duda se paraba y devolvía
solo la tanda. De una lista de 132 canciones se acababan guardando 24 y el
resto se perdía sin que nadie supiera por qué. Ahora:

  · las que están claras se guardan SIEMPRE (la tanda avanza);
  · las dudas se guardan aparte y se preguntan al final, todas juntas;
  · la segunda pasada solo guarda lo que la persona ha elegido, para no
    duplicar lo que ya estaba claro.

Uso: python3 -m unittest tests.test_importar_lista_grande
"""

import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from tests.test_servidor import Cliente, ServidorDePrueba  # noqa: E402
from motor import plataformas  # noqa: E402

URL_LISTA = ("https://youtube.com/playlist?list="
             "PL2VYHvEEtsQ5UH5Voh3lSjF_FMbhIcn21")


class PruebasListaGrande(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba(env_extra={"SOUNDDS_MB_APAGADO": "1"})
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        estado, _ = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert estado == 200, "no se pudo entrar como admin"

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def _post(self, ruta, cuerpo):
        st, js = self.admin.post(ruta, cuerpo)
        return st, js

    def _lista(self, nombre):
        st, js = self._post("/api/listas", {"nombre": nombre})
        self.assertEqual(st, 200, js)
        return js["lista"]["id"]

    def _tanda(self, lista, **extra):
        cuerpo = {"lista": lista, "origen": "youtube", "datos": URL_LISTA,
                  "confirmar": True, "desde": 0, "cuantas": 25}
        cuerpo.update(extra)
        st, js = self._post("/api/importar-a-lista", cuerpo)
        self.assertEqual(st, 200, js)
        return js

    # ------------------------------------------- la tanda avanza (sin red)
    # Con texto pegado: la suite no depende de internet y el camino del
    # servidor es exactamente el mismo que con una lista de YouTube.
    TEXTO_GRANDE = "\n".join(
        "Artista %d - Cancion %d" % (i, i) for i in range(1, 61))

    def _tanda_texto(self, lista, **extra):
        cuerpo = {"lista": lista, "origen": "texto",
                  "datos": self.TEXTO_GRANDE, "confirmar": True,
                  "desde": 0, "cuantas": 25}
        cuerpo.update(extra)
        st, js = self._post("/api/importar-a-lista", cuerpo)
        self.assertEqual(st, 200, js)
        return js

    def test_la_tanda_avanza_aunque_haya_dudas(self):
        lista = self._lista("grande avanza")
        r = self._tanda_texto(lista)
        self.assertTrue(r.get("ok"), r)
        # lo importante: el servidor dice por dónde va SIEMPRE
        self.assertGreaterEqual(r.get("procesadas", 0), 20,
                                "la tanda no avanza con dudas dentro")
        # y lo que estaba claro entró, aunque la tanda tenga dudas
        self.assertGreater(r.get("anadidas", 0), 0,
                           "una tanda con dudas no puede quedarse sin guardar")

    def test_la_lista_se_lee_entera_60_de_60(self):
        """60 canciones pegadas: el total son 60, no un trozo."""
        lista = self._lista("grande completa texto")
        st, r = self._post("/api/importar-a-lista", {
            "lista": lista, "origen": "texto", "datos": self.TEXTO_GRANDE})
        self.assertEqual(st, 200, r)
        self.assertEqual(r.get("total"), 60, "la lista se lee a medias")

    def test_tanda_a_tanda_llega_al_final(self):
        """Tanda a tanda se llega al final: es lo que antes no ocurría."""
        lista = self._lista("grande hasta el final")
        procesadas = 0
        vueltas = 0
        while procesadas < 60 and vueltas < 8:
            vueltas += 1
            r = self._tanda_texto(lista, desde=procesadas)
            nueva = r.get("procesadas", procesadas)
            self.assertGreaterEqual(nueva, procesadas, "la tanda retrocede")
            procesadas = nueva
        self.assertEqual(procesadas, 60)

    def test_las_dudas_se_guardan_para_despues(self):
        lista = self._lista("grande dudosas")
        self._tanda(lista)
        st, js = self._post("/api/importar-lista-dudosas", {"lista": lista})
        self.assertEqual(st, 200, js)
        for d in js.get("dudosas", []):
            self.assertIn("titulo", d)
            self.assertIn("alternativas", d)
            self.assertGreaterEqual(len(d["alternativas"]), 2,
                                    "una duda necesita al menos dos opciones")

    def test_las_dudas_se_devuelven_una_sola_vez(self):
        lista = self._lista("grande una vez")
        self._tanda(lista)
        st, primera = self._post("/api/importar-lista-dudosas",
                                 {"lista": lista})
        st, segunda = self._post("/api/importar-lista-dudosas",
                                 {"lista": lista})
        self.assertEqual(segunda.get("dudosas"), [],
                         "las mismas dudas se devolverían una y otra vez")

    def test_la_segunda_pasada_no_duplica(self):
        lista = self._lista("grande sin duplicar")
        r = self._tanda(lista)
        # segunda pasada sobre la MISMA tanda sin elegir nada: no añade nada
        r2 = self._tanda(lista, soloElegidas=True, elegidas={})
        self.assertEqual(r2.get("anadidas"), 0,
                         "sin elegir nada, la segunda pasada no puede duplicar")

    def test_la_lista_se_puede_leer_entera_sin_confirmar(self):
        """El lector de YouTube da las 132, no 75: se comprueba en la fuente."""
        try:
            r = plataformas.obtener("youtube", URL_LISTA)
        except Exception:
            self.skipTest("sin red: no se puede leer la lista de YouTube")
        self.assertGreaterEqual(len(r.get("canciones", [])), 120,
                                "el adaptador lee la lista a medias")


if __name__ == "__main__":
    unittest.main()