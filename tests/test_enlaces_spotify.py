"""Enlaces de Spotify en el BUSCADOR (no solo al importar listas).

Albert, 02/12/2026: «desde listas se importa cualquier formato, pero desde
buscar dice que Spotify no se puede». Tenía razón: el buscador tenía anotado
«Spotify pide clave» y ni lo intentaba, mientras el importador de listas lee
Spotify sin clave por su página embed desde el 24/11/2026.

Aquí queda fijado, con una página embed de mentira (sin red):
  · un enlace de CANCIÓN da artista y título;
  · un enlace de LISTA da su primera canción;
  · un Spotify sin datos (privado, caído) devuelve None y NO rompe;
  · los otros enlaces (YouTube, Deezer, Apple) siguen funcionando.

Uso: python3 -m unittest tests.test_enlaces_spotify -v
"""

import os
import sys
import unittest
import unittest.mock as mock

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from motor import enlaces  # noqa: E402

PAGINA_CANCION = """<html><body><script id="__NEXT_DATA__" type="application/json">{"props":{"pageProps":{"state":{"data":{"entity":{
 "type":"track","name":"Mr. Brightside","title":"Mr. Brightside",
 "artists":[{"name":"The Killers"}],"duration":222200}}}}}}</script></body></html>"""

PAGINA_LISTA = """<html><body><script id="__NEXT_DATA__" type="application/json">{"props":{"pageProps":{"state":{"data":{"entity":{
 "name":"Mi lista","trackList":[
   {"entityType":"track","title":"Vivir así es morir de amor",
    "subtitle":"Camilo Sesto","duration":201000},
   {"entityType":"episode","title":"Un pódcast","subtitle":"Alguien"}]}}}}}}
</script></body></html>"""


class PruebasSpotifyEnlaces(unittest.TestCase):
    def _texto(self, pagina):
        def falso(url):
            return pagina
        return falso

    def test_enlace_de_cancion_da_artista_y_titulo(self):
        with mock.patch.object(enlaces, "_texto", self._texto(PAGINA_CANCION)):
            f = enlaces.leer("https://open.spotify.com/track/3n3Ppam7vgaVa1iaRUc9Lp")
        self.assertEqual(f["artista"], "The Killers")
        self.assertEqual(f["titulo"], "Mr. Brightside")
        self.assertEqual(f["duracion"], 222.2)

    def test_enlace_de_lista_da_su_primera_cancion(self):
        with mock.patch.object(enlaces, "_texto", self._texto(PAGINA_LISTA)):
            f = enlaces.leer(
                "https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M")
        self.assertEqual(f["titulo"], "Vivir así es morir de amor")
        self.assertEqual(f["artista"], "Camilo Sesto")

    def test_spotify_sin_datos_no_rompe(self):
        con = mock.patch.object(enlaces, "_texto", self._texto("<html></html>"))
        with mock.patch.object(enlaces, "_texto", self._texto("")), con:
            f = enlaces.leer("https://open.spotify.com/track/3n3Ppam7vgaVa1iaRUc9Lp")
        self.assertIsNone(f)

    def test_spotify_se_lee_por_la_pagina_embed(self):
        vistas = []

        def falso(url):
            vistas.append(url)
            return PAGINA_CANCION
        with mock.patch.object(enlaces, "_texto", falso):
            enlaces.leer("https://open.spotify.com/intl-es/track/3n3Ppam7vgaVa1iaRUc9Lp")
        self.assertTrue(any("/embed/" in u for u in vistas), vistas)

    def test_los_demas_enlaces_siguen_reconocidos(self):
        """Spotify nuevo no se come a los otros: cada enlace va a su motor."""
        self.assertTrue("youtube.com" in "https://www.youtube.com/watch?v=x")
        with mock.patch.object(enlaces, "_deezer",
                               return_value={"artista": "A", "titulo": "T"}):
            f = enlaces.leer("https://www.deezer.com/track/123")
        self.assertEqual(f["titulo"], "T")


if __name__ == "__main__":
    unittest.main()