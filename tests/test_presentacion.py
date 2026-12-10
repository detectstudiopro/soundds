"""La página pública de presentación existe y dice lo que tiene que decir.

La app es una PWA: Google no indexa su JavaScript. La comunidad pide una
página suelta que sí se indexe, y aquí queda fijado que:
  · existe `presentacion.html` y NO carga la app (es suelta y estática);
  · dice el precio (0 €) y que no hay anuncios;
  · explica cómo se pone el icono en Android y en iPhone;
  · enlaza con la app y con el proyecto en GitHub;
  · no contiene datos de nadie (ni correos, ni claves, ni rutas de datos).

Uso: python3 -m unittest tests.test_presentacion -v
"""

import os
import re
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTA = os.path.join(BASE, "presentacion.html")
RUTA_CA = os.path.join(BASE, "presentacion.ca.html")


class PruebasPresentacion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(RUTA, encoding="utf-8") as f:
            cls.html = f.read()

    def test_existe_y_es_suelta(self):
        self.assertTrue(os.path.exists(RUTA))
        # no depende de la app: ni el módulo ni las hojas de la app
        self.assertNotIn("js/app.js", self.html)
        self.assertNotIn("css/soundds.css", self.html)

    def test_dice_lo_importante(self):
        self.assertIn("0 €", self.html)
        self.assertIn("sin anuncios", self.html.lower())
        self.assertIn("Añadir a pantalla", self.html)
        self.assertIn("Android", self.html)
        self.assertIn("iPhone", self.html)
        self.assertIn("github.com", self.html)

    def test_nada_de_datos_personales(self):
        for prohibido in ("@", "password", "clave", "usuarios.json",
                          "smtp", "datos/"):
            self.assertNotIn(prohibido.lower(), self.html.lower(),
                             "la página pública no lleva " + prohibido)

    def test_las_cinco_vistas_del_disco_estan(self):
        for vista in ("derriti", "cubo", "lava", "rueda", "cassette"):
            self.assertIn(vista, self.html.lower())

    def test_dice_lo_de_este_any(self):
        """Lo nuevo de la ronda de diciembre, que es lo que la gente no sabe."""
        for novedad in ("Radios de España", "radio de la casa",
                        "Bandas sonoras", "30 segundos"):
            self.assertIn(novedad, self.html, novedad)


class PruebasPresentacionCatalan(unittest.TestCase):
    """La misma página en catalán, con las mismas reglas (09/12/2026)."""

    @classmethod
    def setUpClass(cls):
        with open(RUTA_CA, encoding="utf-8") as f:
            cls.html = f.read()

    def test_existe_y_es_suelta(self):
        self.assertTrue(os.path.exists(RUTA_CA))
        self.assertNotIn("js/app.js", self.html)

    def test_dice_lo_importante(self):
        self.assertIn("0 €", self.html)
        self.assertIn("sense anuncis", self.html.lower())
        self.assertIn("Afegir a pantalla", self.html)
        self.assertIn("Android", self.html)
        self.assertIn("iPhone", self.html)
        self.assertIn("github.com", self.html)

    def test_va_y_viene_con_la_de_castellano(self):
        with open(RUTA, encoding="utf-8") as f:
            es = f.read()
        self.assertIn("presentacion.ca.html", es)
        self.assertIn("presentacion.html", self.html)

    def test_nada_de_datos_personales(self):
        for prohibido in ("@", "password", "clave", "usuarios.json",
                          "smtp", "datos/"):
            self.assertNotIn(prohibido.lower(), self.html.lower())


if __name__ == "__main__":
    unittest.main()