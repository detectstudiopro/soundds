"""Novedades que se traen del CHANGELOG: que el parseo saque lo que se espera.

De esto depende que el botón «Traer del CHANGELOG» del panel de admin
funcione de verdad: si el parseo devuelve vacío, el panel se queda en blanco y
el administrador tiene que escribirlo a mano.

Uso: python3 tests/test_novedades_changelog.py
"""

import io
import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

import servidor  # noqa: E402


class PruebasParseo(unittest.TestCase):
    def _de(self, version):
        return servidor._novedades_del_changelog(version)

    def test_saca_los_tres_bloques_de_la_version_actual(self):
        p = self._de(servidor.VERSION_ACTUAL)
        self.assertTrue(p.get("es"), "la versión actual no tiene novedades")
        for clave in ("mejoras", "funciones", "correcciones"):
            self.assertTrue(p["es"].get(clave),
                            "falta el bloque «%s» de la versión actual" % clave)

    def test_las_viñetas_no_llevan_el_guion(self):
        p = self._de(servidor.VERSION_ACTUAL)
        for clave, lista in p["es"].items():
            for x in lista:
                self.assertFalse(x.startswith(("-", "•", "*")),
                                 "la viñeta %r conserva el guion" % x)
                self.assertTrue(x.strip(), "viñeta vacía en %s" % clave)

    def test_el_catalan_va_por_su_cuenta(self):
        """No vale con copiar el castellano: el bloque cercado
        «```novedades-ca```» tiene que existir y traducirse algo."""
        p = self._de(servidor.VERSION_ACTUAL)
        ca = p.get("ca") or {}
        self.assertTrue(ca, "no hay contenido en catalán")
        # al menos una viñeta distinta a la del castellano
        es_txt = " ".join(x for l in p["es"].values() for x in l)
        ca_txt = " ".join(x for l in ca.values() for x in l)
        self.assertNotEqual(es_txt, ca_txt,
                            "el catalán es una copia del castellano")

    def test_el_catalan_lleva_los_tres_bloques(self):
        """El catalán no puede quedarse sin «funciones»: en muchas entradas
        viejas la línea empezaba por «Funcions:», que no se reconocía, y esa
        viñeta se perdía en silencio al publicar (11/12/2026)."""
        p = self._de(servidor.VERSION_ACTUAL)
        for clave in ("funciones", "mejoras", "correcciones"):
            self.assertTrue(p["ca"].get(clave),
                            "falta el bloque «%s» en catalán" % clave)

    def test_los_titulos_no_se_meten_como_viñetas(self):
        """«## 0.26.38 — La pantalla que se apagaba» es un título, no una
        novedad: no debe aparecer en ninguna lista."""
        p = self._de(servidor.VERSION_ACTUAL)
        todas = [x for l in p["es"].values() for x in l]
        self.assertFalse([x for x in todas if x.startswith("0.")],
                         "se ha colado un título de versión como viñeta")

    def test_una_version_inexistente_devuelve_vacio(self):
        self.assertEqual(self._de("0.0.1-no-existe"), {})


if __name__ == "__main__":
    unittest.main(verbosity=2)