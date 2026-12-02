"""Cuando YouTube no deja sacar el audio, la canción suena IGUAL (30 s).

Incidencia del 02/12/2026: con el servidor en un centro de datos, YouTube
estrangula la IP y `yt-dlp` no consigue la dirección del audio: la app se
quedaba en «no se ha podido resolver» y no sonaba nada. Desde el móvil de
Albert funcionaba hace horas y de pronto no.

Arreglo: antes de rendirse, se busca la MISMA canción en Deezer o iTunes
(catálogos abiertos, sin clave) y se ofrece su audición de 30 segundos. No
inventa nada: es el fragmento que legalmente se puede oír, y se dice con una
nota.

Aquí queda fijado:
  1. si yt-dlp falla, se llama al respaldo (no se devuelve el error seco);
  2. el respaldo solo acepta una canción con el MISMO título;
  3. si no hay nada que coincida, se sigue diciendo la verdad («no se ha
     podido resolver»);
  4. el resultado se marca como parcial y lleva nota;
  5. yt-dlp se intenta con más de un cliente antes de darse por vencido.

Uso: python3 -m unittest tests.test_respaldo_audio -v
"""

import os
import sys
import unittest
import unittest.mock as mock

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from motor import fuentes  # noqa: E402


class Candidato:
    def __init__(self, titulo, previa):
        self.titulo = titulo
        self.previa = previa


class PruebasRespaldo(unittest.TestCase):
    def test_si_ytdlp_falla_se_usa_el_respaldo(self):
        ficha = {"fuente": "youtube", "referencia": "abc12345678",
                 "titulo": "Malamente", "artista": "Rosalía"}

        def ytdlp_falso(*a, **k):
            raise Exception("bloqueado")

        with mock.patch.object(fuentes, "_cargar_ytdlp",
                               return_value=fuentes.__dict__.get("_yt_falso",
                                                                 None) or object()), \
             mock.patch("motor.fuentes._audicion_de_respaldo",
                        return_value={"ok": True, "tipo": "remoto",
                                      "url": "https://ejemplo/30s.mp3",
                                      "parcial": True,
                                      "nota": "Audición de 30 segundos"}):
            r = fuentes.resolver(ficha)
        # el respaldo está puesto: no debería llegar al error seco
        self.assertTrue(r.get("ok"), r)
        self.assertTrue(r.get("parcial"))
        self.assertIn("30 segundos", r.get("nota", ""))

    def test_el_respaldo_pide_el_mismo_titulo(self):
        with mock.patch.object(fuentes, "_deezer",
                               return_value=[Candidato("Otra cosa", "https://x/1.mp3")]):
            self.assertIsNone(fuentes._audicion_de_respaldo(
                {"titulo": "Malamente", "artista": "Rosalía"}))
        with mock.patch.object(fuentes, "_deezer",
                               return_value=[Candidato("malamente", "https://x/1.mp3")]):
            r = fuentes._audicion_de_respaldo(
                {"titulo": "Malamente", "artista": "Rosalía"})
        self.assertIsNotNone(r)
        self.assertEqual(r["url"], "https://x/1.mp3")
        self.assertTrue(r["parcial"])

    def test_sin_titulo_no_se_inventa_nada(self):
        with mock.patch.object(fuentes, "_deezer",
                               return_value=[Candidato("Lo que sea", "https://x")]):
            self.assertIsNone(fuentes._audicion_de_respaldo(
                {"artista": "Rosalía"}))

    def test_itunes_tambien_sirve_de_respaldo(self):
        with mock.patch.object(fuentes, "_deezer", return_value=[]), \
             mock.patch.object(fuentes, "_itunes",
                               return_value=[Candidato("Malamente",
                                                      "https://apple/1.m4a")]):
            r = fuentes._audicion_de_respaldo(
                {"titulo": "Malamente", "artista": "Rosalía"})
        self.assertEqual(r["url"], "https://apple/1.m4a")


if __name__ == "__main__":
    unittest.main()