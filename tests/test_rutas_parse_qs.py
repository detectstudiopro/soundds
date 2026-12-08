"""Regresión: la query de las rutas se lee con `.query`.

El 08/12/2026 el panel de «Pruebas y auditoría» daba «No se ha podido desar o
llegir la configuració» (502 en realidad): la ruta hacía
`parse_qs(urlparse(self.path))` en vez de `parse_qs(urlparse(self.path).query)`.
`urlparse` devuelve un objeto, no la query, así que `parse_qs` reventaba con
TypeError y el servidor se caía en esa petición.

Es el MISMO error que ya tumbó el aviso del resolvedor de casa. Aquí se
comprueba, para todo el servidor, que no quede ni una.

Uso: python3 tests/test_rutas_parse_qs.py   (desde soundds/)
"""

import io
import os
import re
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class PruebasParseQs(unittest.TestCase):
    def setUp(self):
        with io.open(os.path.join(BASE, "servidor.py"), encoding="utf-8") as f:
            self.texto = f.read()

    def test_urlparse_siempre_con_query(self):
        """Todo `parse_qs(urlparse(...))` tiene que llevar `.query` dentro."""
        roto = []
        for m in re.finditer(r"parse_qs\(urlparse\(([^)]*)\)\)", self.texto):
            dentro = m.group(1)
            if ".query" not in dentro:
                linea = self.texto.count("\n", 0, m.start()) + 1
                roto.append((linea, dentro.strip()[:60]))
        self.assertEqual(
            roto,
            [],
            "parse_qs sin .query (revienta con TypeError, 502): %s" % roto,
        )

    def test_la_ruta_de_pruebas_lee_el_usuario(self):
        """La ruta que dio el fallo existe y lee el usuario de la query."""
        self.assertIn('if ruta == "/api/admin/usuario-prueba":', self.texto)
        i = self.texto.find('if ruta == "/api/admin/usuario-prueba":')
        trozo = self.texto[i : i + 700]
        self.assertIn(
            "urlparse(self.path).query",
            trozo,
            "la ruta de pruebas no lee el usuario de la query bien",
        )


if __name__ == "__main__":
    unittest.main()
