"""Saltar intro/sponsor (SponsorBlock + capítulos «Intro», 24/12/2026)."""
import io
import json
import os
import sys
import unittest
import urllib.error

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from motor import sponsorblock  # noqa: E402


class Respuesta(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


class Pruebas(unittest.TestCase):
    def setUp(self):
        sponsorblock._cache.clear()

    def test_id_de_video(self):
        self.assertEqual(sponsorblock.id_de_video("dQw4w9WgXcQ"),
                         "dQw4w9WgXcQ")
        self.assertEqual(sponsorblock.id_de_video(
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=3"),
            "dQw4w9WgXcQ")
        self.assertEqual(sponsorblock.id_de_video("no-es-esto"), "")

    def test_segmentos_limpios_y_fusionados(self):
        datos = [
            {"category": "intro", "actionType": "skip",
             "segment": [0, 4.2]},
            {"category": "sponsor", "actionType": "skip",
             "segment": [4.0, 20]},
            {"category": "outro", "actionType": "skip",
             "segment": [200, 220]},
            {"category": "selfpromo", "actionType": "mute",
             "segment": [50, 55]},
        ]
        abrir = lambda req, timeout=4: Respuesta(
            json.dumps(datos).encode())
        r = sponsorblock.segmentos("dQw4w9WgXcQ", _abrir=abrir)
        self.assertEqual(r, [{"inicio": 0.0, "fin": 20.0,
                              "categoria": "intro"},
                             {"inicio": 200.0, "fin": 220.0,
                              "categoria": "outro"}])

    def test_404_es_sin_segmentos_y_se_cachea(self):
        llamadas = {"n": 0}

        def abrir(req, timeout=4):
            llamadas["n"] += 1
            raise urllib.error.HTTPError(req.full_url, 404, "no", {}, None)

        self.assertEqual(sponsorblock.segmentos("dQw4w9WgXcQ",
                                                _abrir=abrir), [])
        self.assertEqual(sponsorblock.segmentos("dQw4w9WgXcQ",
                                                _abrir=abrir), [])
        self.assertEqual(llamadas["n"], 1)

    def test_fallo_de_red_no_bloquea_ni_cachea(self):
        def abrir(req, timeout=4):
            raise OSError("sin red")

        self.assertEqual(sponsorblock.segmentos("dQw4w9WgXcQ",
                                                _abrir=abrir), [])
        self.assertNotIn("dQw4w9WgXcQ", sponsorblock._cache)


if __name__ == "__main__":
    unittest.main(verbosity=2)
