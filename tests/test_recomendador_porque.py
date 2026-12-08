"""Prueba del «porqué» de las recomendaciones (motor/recomendador.py).

La frase que explica por qué se pone una canción tiene que ser HONESTA: sale
de los datos reales del oyente (artistas, géneros, décadas) y, si no hay
motivo claro, no se dice nada. Nunca se inventa.

Uso: python3 tests/test_recomendador_porque.py   (desde soundds/)
"""

import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from motor.recomendador import Recomendador


class PruebasPorque(unittest.TestCase):
    def setUp(self):
        self.perfil = {
            "afinidad_artista": {"Shakira": 1.0, "Rosalía": 0.5},
            "afinidad_genero": {"pop": 0.4},
            "afinidad_decada": {"1990": 0.9},
        }

    def test_por_artista_es_lo_que_mas_pesa(self):
        r = Recomendador.porque(
            {"artista": "Shakira", "genero": "pop", "anio": 1995}, self.perfil
        )
        self.assertEqual(r["clave"], "rec.porArtista")
        self.assertEqual(r["params"]["artista"], "Shakira")

    def test_si_no_es_artista_conocido_va_al_genero(self):
        r = Recomendador.porque(
            {"artista": "Otra", "genero": "pop", "anio": 2001}, self.perfil
        )
        self.assertEqual(r["clave"], "rec.porGenero")
        self.assertEqual(r["params"]["genero"], "pop")

    def test_la_decada_tambien_cuenta(self):
        r = Recomendador.porque(
            {"artista": "Otra", "genero": "rock", "anio": 1994}, self.perfil
        )
        self.assertEqual(r["clave"], "rec.porDecada")
        self.assertEqual(r["params"]["decada"], "1990")

    def test_con_actividad_se_dice(self):
        r = Recomendador.porque(
            {"artista": "Otra", "genero": "rock", "anio": 2010}, self.perfil, "estudio"
        )
        self.assertEqual(r["clave"], "rec.porActividad")
        self.assertEqual(r["params"]["actividad"], "estudio")

    def test_sin_motivo_no_se_inventa(self):
        r = Recomendador.porque(
            {"artista": "Otra", "genero": "rock", "anio": 2010}, self.perfil
        )
        self.assertIsNone(r)

    def test_perfil_vacio_no_rompe(self):
        self.assertIsNone(Recomendador.porque({"artista": "Alguien"}, {}, "ninguna"))

    def test_campos_raros_no_rompen(self):
        r = Recomendador.porque(
            {"anio": None, "genero": None, "artista": None}, self.perfil
        )
        self.assertIsNone(r)


if __name__ == "__main__":
    unittest.main()
