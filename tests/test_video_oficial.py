"""Regla del «vídeo oficial» al importar: que quite dudas sin preguntar.

Cuando una canción está dudosa, si UNA sola de las opciones lleva «vídeo
oficial» en el nombre, se carga esa y no se pregunta. Con dos o más, se sigue
preguntando (decidir en silencio ahí sería inventar).

Uso: python3 tests/test_video_oficial.py
"""

import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

import servidor  # noqa: E402


class PruebasVideoOficial(unittest.TestCase):
    def test_una_sola_oficial_se_elige(self):
        cands = [{"titulo": "BERET - Lo siento", "album": "", "fuente": "deezer"},
                 {"titulo": "BERET - Lo siento (Video Oficial)",
                  "album": "", "fuente": "youtube"}]
        self.assertIsNotNone(servidor._candidato_video_oficial(cands),
                             "con una sola opción oficial se debe elegir")

    def test_elige_la_oficial_ninguna_otra(self):
        cands = [{"titulo": "BERET - Lo siento", "album": "", "fuente": "deezer"},
                 {"titulo": "BERET - Lo siento (Video Oficial)",
                  "album": "", "fuente": "youtube"},
                 {"titulo": "BERET - Lo siento (Directo)", "album": "",
                  "fuente": "youtube"}]
        elegido = servidor._candidato_video_oficial(cands)
        self.assertIn("Oficial", elegido["titulo"])

    def test_dos_oficiales_no_se_decide(self):
        """Audio oficial y vídeo oficial de la misma canción: no está claro
        cuál quiere la persona, así que se sigue preguntando."""
        cands = [{"titulo": "BERET - Lo siento (Audio Oficial)",
                  "album": "", "fuente": "youtube"},
                 {"titulo": "BERET - Lo siento (Video Oficial)",
                  "album": "", "fuente": "youtube"}]
        self.assertIsNone(servidor._candidato_video_oficial(cands),
                          "con dos oficiales NO se decide en silencio")

    def test_ninguna_oficial_no_se_decide(self):
        cands = [{"titulo": "BERET - Lo siento", "album": "", "fuente": "deezer"},
                 {"titulo": "BERET - Lo siento (En directo)", "album": "",
                  "fuente": "youtube"}]
        self.assertIsNone(servidor._candidato_video_oficial(cands))

    def test_acepta_las_formas_de_escribirlo(self):
        """«vídeo oficial» con acento, en inglés o como «video clip
        oficial»: la gente lo escribe de todas esas maneras."""
        for nombre in ("BERET - Lo siento (Vídeo Oficial)",
                       "BERET - Lo siento (Official Video)",
                       "BERET - Lo siento (Official Audio)",
                       "BERET - Lo siento (Video Clip Oficial)"):
            cands = [{"titulo": "otra versión", "album": "", "fuente": "x"},
                     {"titulo": nombre, "album": "", "fuente": "youtube"}]
            self.assertIsNotNone(servidor._candidato_video_oficial(cands),
                                 "no reconoce: %s" % nombre)

    def test_vacio(self):
        self.assertIsNone(servidor._candidato_video_oficial([]))
        self.assertIsNone(servidor._candidato_video_oficial(None))


if __name__ == "__main__":
    unittest.main(verbosity=2)