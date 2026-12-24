"""Pruebas del importador universal de listas (adaptadores de plataforma).

Se prueban las TRES cosas que el encargo exige, sin salir a la red (la red
se mockea; una prueba que dependa de Internet no es una prueba):

  1. El contrato: cada adaptador reconoce sus enlaces y devuelve el formato
     crudo normalizado (sin «archivo», sin bytes: solo metadatos).
  2. Los límites: Apple Music, Amazon, Tidal, SoundCloud y Qobuz explican su
     motivo con una clave traducible. Nunca devuelven una lista inventada.
  3. El cableado: `fuentes.importar_lista` / `importar_lista_completa` y los
     endpoints del servidor reparten bien según el desplegable.

Uso: python3 -m unittest tests.test_plataformas
"""

import json
import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, "tests", "simulado"))

# Los adaptadores son código real (motor/plataformas/) y el lector de Deezer
# llama a motor.fuentes: aquí hace falta el doble, no el de producción.
# (La higiene del proceso compartido está explicada en
# tests/test_importar_archivo.py: si `motor` real ya está cargado, este
# fichero lo usa tal cual —no se purga— para no romper los demás.)
import motor                                                 # noqa: E402

from motor import plataformas                      # noqa: E402
from motor.plataformas import apple, base, spotify, youtube  # noqa: E402

SPOTIFY_URL = "https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M"
YOUTUBE_URL = ("https://music.youtube.com/playlist?list="
               "PLFgquLnL59alCl_2TQvOiD5Vgm1hCaGSI")
DEEZER_URL = "https://www.deezer.com/playlist/1976454162"


def _html_spotify(nombre, pistas):
    """La página embed de Spotify con el JSON que trae de verdad."""
    entidad = {"name": nombre,
               "trackList": [{"uri": "spotify:track:%d" % i,
                              "title": t, "subtitle": a,
                              "duration": int(d * 1000),
                              "entityType": e}
                             for i, (t, a, d, e) in enumerate(pistas)]}
    datos = {"props": {"pageProps": {"state": {"data": {"entity": entidad}}}}}
    return ('<html><script id="__NEXT_DATA__" type="application/json">'
            + json.dumps(datos) + "</script></html>")


class PruebasContrato(unittest.TestCase):
    """El contrato común: todos los adaptadores hablan igual."""

    def test_todos_las_plataformas_estan_en_el_registro(self):
        for clave in ("spotify", "youtube", "youtube_music", "deezer",
                      "apple", "amazon", "tidal", "soundcloud", "qobuz"):
            self.assertIn(clave, plataformas.ADAPTADORES, clave)
            self.assertTrue(callable(plataformas.ADAPTADORES[clave].obtener))

    def test_viables_son_las_que_no_necesitan_credenciales(self):
        self.assertEqual(set(plataformas.VIABLES),
                         {"spotify", "youtube", "youtube_music", "deezer",
                          "apple"})

    def test_reconocimiento_de_enlaces(self):
        self.assertTrue(plataformas.reconoce("spotify", SPOTIFY_URL))
        self.assertTrue(plataformas.reconoce(
            "spotify", "spotify:playlist:37i9dQZF1DXcBWIGoYBM5M"))
        self.assertTrue(plataformas.reconoce("youtube", YOUTUBE_URL))
        self.assertTrue(plataformas.reconoce("youtube",
                                             "https://www.youtube.com/"
                                             "playlist?list=PL123"))
        self.assertTrue(plataformas.reconoce("deezer", DEEZER_URL))
        self.assertTrue(plataformas.reconoce(
            "apple", "https://music.apple.com/us/playlist/x/pl.abc"))
        # un enlace de Spotify NO se reconoce como de Deezer
        self.assertFalse(plataformas.reconoce("deezer", SPOTIFY_URL))

    def test_formato_crudo_sin_audio(self):
        c = base.cancion("Título", "Artista", duracion=200, origen="spotify",
                         id_externo="abc")
        self.assertEqual(set(c), {"titulo", "artista", "album", "duracion",
                                  "portada", "origen", "id_externo"})
        self.assertNotIn("archivo", c)


class PruebasSpotify(unittest.TestCase):
    """El adaptador de Spotify lee la página embed (mockeada)."""

    def setUp(self):
        self._http = base.http_texto
        base.http_texto = lambda url, cabeceras=None, timeout=25: self.html

    def tearDown(self):
        base.http_texto = self._http

    def test_lee_nombre_y_canciones(self):
        self.html = _html_spotify(
            "Today’s Top Hits",
            [("Flower In A Hurricane", "Justice", 224.877, "track"),
             ("Otra", "Bad Bunny", 180.0, "track")])
        r = spotify.obtener(SPOTIFY_URL)
        self.assertEqual(r["nombre"], "Today’s Top Hits")
        self.assertEqual(r["plataforma"], "spotify")
        self.assertEqual(len(r["canciones"]), 2)
        c = r["canciones"][0]
        self.assertEqual(c["titulo"], "Flower In A Hurricane")
        self.assertEqual(c["artista"], "Justice")
        self.assertAlmostEqual(c["duracion"], 224.877, places=1)   # ms → s
        self.assertEqual(c["origen"], "spotify")
        self.assertEqual(c["id_externo"], "0")

    def test_saca_los_podcasts(self):
        self.html = _html_spotify(
            "Lista", [("Episodio 1", "Pódcast X", 3600.0, "episode")])
        with self.assertRaises(base.Limitacion):
            spotify.obtener(SPOTIFY_URL)

    def test_avisa_con_cien_canciones(self):
        pistas = [("C%d" % i, "A", 120.0, "track") for i in range(100)]
        self.html = _html_spotify("Lista grande", pistas)
        r = spotify.obtener(SPOTIFY_URL)
        self.assertEqual(r["aviso"], "spotify.aviso100")

    def test_lista_privada_explica_el_motivo(self):
        self.html = "<html>Page not found</html>"
        with self.assertRaises(base.Limitacion) as ctx:
            spotify.obtener(SPOTIFY_URL)
        self.assertEqual(ctx.exception.clave, "importar.spotifyNoPublica")

    def test_sin_red_explica_el_motivo(self):
        self.html = None
        with self.assertRaises(base.Limitacion) as ctx:
            spotify.obtener(SPOTIFY_URL)
        self.assertEqual(ctx.exception.clave, "importar.sinRespuesta")

    def test_enlace_que_no_es_de_spotify(self):
        self.html = None
        with self.assertRaises(base.Limitacion) as ctx:
            spotify.obtener("https://example.com/playlist/1")
        self.assertEqual(ctx.exception.clave, "importar.enlaceSpotify")


class PruebasYoutube(unittest.TestCase):
    """El adaptador de YouTube con yt-dlp mockeado (sin red)."""

    def setUp(self):
        self._cargar = youtube._cargar_ytdlp
        self._datos = None
        self._lanza = None
        youtube._cargar_ytdlp = lambda: self._falso_ytdlp()

    def tearDown(self):
        youtube._cargar_ytdlp = self._cargar

    def _falso_ytdlp(self):
        datos, lanza = self._datos, self._lanza

        class FalsoYDL:
            def __init__(self, opciones):
                self.opciones = opciones

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def extract_info(self, url, download=False):
                if lanza:
                    raise lanza
                return datos

        class Falso:
            YoutubeDL = FalsoYDL
        return Falso

    def test_lee_nombre_y_canciones(self):
        self._datos = {
            "title": "Popular Music Videos",
            "entries": [
                {"title": "BELLAKEO (Video Oficial) - Peso Pluma, Anitta",
                 "channel": "Peso Pluma", "duration": 235, "id": "v1"},
                {"title": "Sin separador", "channel": "Canal", "duration": 0,
                 "id": "v2"}]}
        r = youtube.obtener(YOUTUBE_URL)
        self.assertEqual(r["nombre"], "Popular Music Videos")
        self.assertEqual(r["plataforma"], "youtube")
        self.assertEqual(len(r["canciones"]), 2)
        # el ruido del título se quita y el canal hace de artista
        self.assertEqual(r["canciones"][0]["titulo"], "BELLAKEO")
        self.assertEqual(r["canciones"][0]["artista"], "Peso Pluma")
        self.assertEqual(r["canciones"][0]["origen"], "youtube")
        self.assertEqual(r["canciones"][1]["titulo"], "Sin separador")

    def test_avisa_si_la_lista_es_muy_larga(self):
        self._datos = {"title": "Larga",
                       "entries": [{"title": "C%d" % i, "channel": "A",
                                    "duration": 120, "id": str(i)}
                                   for i in range(youtube.MAX_ENTRADAS)]}
        r = youtube.obtener(YOUTUBE_URL)
        self.assertEqual(r["aviso"], "youtube.avisoCorte")

    def test_error_de_youtube_explica_el_motivo(self):
        self._lanza = RuntimeError("playlist does not exist")
        with self.assertRaises(base.Limitacion) as ctx:
            youtube.obtener(YOUTUBE_URL)
        self.assertEqual(ctx.exception.clave, "importar.youtubeError")

    def test_sin_lector_explica_el_motivo(self):
        youtube._cargar_ytdlp = lambda: None
        with self.assertRaises(base.Limitacion) as ctx:
            youtube.obtener(YOUTUBE_URL)
        self.assertEqual(ctx.exception.clave, "importar.sinLector")

    def test_enlace_que_no_es_de_youtube(self):
        with self.assertRaises(base.Limitacion) as ctx:
            youtube.obtener("https://example.com/playlist?list=1")
        self.assertEqual(ctx.exception.clave, "importar.enlaceYouTube")

    def test_limpieza_de_titulos(self):
        # se quita el ruido del vídeo… pero NO las versiones
        self.assertEqual(base.limpiar_titulo(
            "Song (Official Video)"), "Song")
        self.assertEqual(base.limpiar_titulo(
            "Song - Lyric Video"), "Song")
        self.assertEqual(base.limpiar_titulo(
            "Bohemian Rhapsody (Remastered 2011)"),
            "Bohemian Rhapsody (Remastered 2011)")
        self.assertEqual(base.limpiar_titulo("Take Five (Live)"),
                         "Take Five (Live)")


def _html_apple(nombre="Today’s Hits", pistas=None):
    pistas = pistas if pistas is not None else [
        ("Housewife", "Tate McRae", "Housewife - Single", 208810, "111"),
        ("Otra", "Bad Bunny", "Álbum", 180000, "222")]
    items = [{"title": ti, "artistName": ar, "duration": du,
              "tertiaryLinks": [{"title": al}],
              "artwork": {"dictionary": {"url": "https://img.test/{w}x{h}bb.{f}"}},
              "contentDescriptor": {"kind": "song",
                                    "identifiers": {"storeAdamID": i}}}
             for ti, ar, al, du, i in pistas]
    datos = {"data": [{"data": {"sections": [
        {"id": "playlist-detail-header-section - pl.x",
         "items": [{"title": nombre}]},
        {"id": "track-list - pl.x", "items": items}]}}]}
    return ('<html><script type="application/json" '
            'id="serialized-server-data">' + json.dumps(datos)
            + "</script></html>")


class PruebasApple(unittest.TestCase):
    """Apple se lee de su página pública (mockeada), sin token."""

    URL = "https://music.apple.com/us/playlist/todays-hits/pl.abc123"

    def setUp(self):
        self._http = base.http_texto
        base.http_texto = lambda url, cabeceras=None, timeout=25: self.html

    def tearDown(self):
        base.http_texto = self._http

    def test_lee_nombre_y_canciones(self):
        self.html = _html_apple()
        r = apple.obtener(self.URL)
        self.assertEqual(r["nombre"], "Today’s Hits")
        self.assertEqual(r["plataforma"], "apple")
        self.assertEqual(len(r["canciones"]), 2)
        c = r["canciones"][0]
        self.assertEqual((c["titulo"], c["artista"], c["album"]),
                         ("Housewife", "Tate McRae", "Housewife - Single"))
        self.assertAlmostEqual(c["duracion"], 208.81, places=1)
        self.assertEqual(c["origen"], "apple")
        self.assertEqual(c["id_externo"], "111")
        self.assertIn("500x500bb.jpg", c["portada"])
        self.assertNotIn("archivo", c)

    def test_lista_privada_explica_el_motivo(self):
        self.html = "<html>Page not found</html>"
        with self.assertRaises(base.Limitacion) as ctx:
            apple.obtener(self.URL)
        self.assertEqual(ctx.exception.clave, "importar.appleNoPublica")

    def test_sin_red_explica_el_motivo(self):
        self.html = None
        with self.assertRaises(base.Limitacion) as ctx:
            apple.obtener(self.URL)
        self.assertEqual(ctx.exception.clave, "importar.sinRespuesta")

    def test_enlace_que_no_es_de_apple(self):
        self.html = None
        with self.assertRaises(base.Limitacion) as ctx:
            apple.obtener("https://example.com/playlist/pl.1")
        self.assertEqual(ctx.exception.clave, "importar.enlaceApple")


class PruebasPlataformasLimitadas(unittest.TestCase):
    """Las plataformas sin salida explican su motivo: nada de fingir."""

    def test_amazon_tidal_soundcloud_qobuz_no_leen(self):
        casos = (("amazon", "https://music.amazon.com/playlists/B07VQZ2M6B",
                  "importar.limiteAmazon"),
                 ("tidal", "https://tidal.com/playlist/aaaa-bbbb",
                  "importar.limiteTidal"),
                 ("soundcloud", "https://soundcloud.com/u/sets/liga",
                  "importar.limiteSoundcloud"),
                 ("qobuz", "https://www.qobuz.com/es-es/playlist/xyz",
                  "importar.limiteQobuz"))
        for plataforma, url, clave in casos:
            with self.subTest(plataforma=plataforma):
                self.assertTrue(plataformas.reconoce(plataforma, url))
                with self.assertRaises(base.Limitacion) as ctx:
                    plataformas.obtener(plataforma, url)
                self.assertEqual(ctx.exception.clave, clave)

    def test_un_enlace_de_apple_pegado_en_spotify_se_lee_como_apple(self):
        """El enlace manda: si el usuario elige mal el desplegable, se lee
        con el adaptador de la plataforma REAL del enlace."""
        viejo = base.http_texto
        base.http_texto = lambda url, cabeceras=None, timeout=25: _html_apple()
        try:
            r = plataformas.obtener(
                "spotify", "https://music.apple.com/us/playlist/x/pl.abc123")
        finally:
            base.http_texto = viejo
        self.assertEqual(r["plataforma"], "apple")

    def test_plataforma_desconocida(self):
        with self.assertRaises(base.Limitacion) as ctx:
            plataformas.obtener("otracosa", "https://example.com/1")
        self.assertEqual(ctx.exception.clave, "importar.formato")


class PruebasCableado(unittest.TestCase):
    """`fuentes` y el servidor reparten bien (con el motor simulado)."""

    def test_importar_lista_admite_las_plataformas(self):
        from motor import fuentes
        r = fuentes.importar_lista("spotify", SPOTIFY_URL)
        self.assertTrue(r)
        self.assertEqual(r[0]["origen"], "spotify")
        r = fuentes.importar_lista("youtube", YOUTUBE_URL)
        self.assertEqual(r[0]["origen"], "youtube")

    def test_importar_lista_completa_trae_el_nombre(self):
        from motor import fuentes
        r = fuentes.importar_lista_completa("spotify", SPOTIFY_URL)
        self.assertEqual(r["plataforma"], "spotify")
        self.assertTrue(r["nombre"])
        self.assertTrue(r["canciones"])
        # texto y m3u no traen nombre de plataforma
        r2 = fuentes.importar_lista_completa("texto", "A - B")
        self.assertEqual(r2["nombre"], "")

    def test_formato_desconocido_sigue_siendo_error(self):
        from motor import fuentes
        with self.assertRaises(ValueError):
            fuentes.importar_lista("karaoke", "cosas")

    def test_endpoints_devuelven_nombre_y_plataforma(self):
        from tests.test_servidor import Cliente, ServidorDePrueba
        srv = ServidorDePrueba()
        try:
            c = Cliente(srv.puerto)
            assert c.entrar("admin", srv.clave_admin)[0] == 200
            estado, js = c.post("/api/importar",
                                {"origen": "spotify",
                                 "datos": SPOTIFY_URL})
            self.assertEqual(estado, 200, js)
            self.assertEqual(js["plataforma"], "spotify")
            self.assertTrue(js["nombre"])
            self.assertTrue(js["total"] >= 1)
            # y sigue sin traer audio
            self.assertNotIn("archivo", js["canciones"][0])
        finally:
            srv.parar()

    def test_endpoint_de_plataforma_limitada_da_su_motivo(self):
        from tests.test_servidor import Cliente, ServidorDePrueba
        srv = ServidorDePrueba()
        try:
            c = Cliente(srv.puerto)
            assert c.entrar("admin", srv.clave_admin)[0] == 200
            estado, js = c.post("/api/importar",
                                {"origen": "amazon",
                                 "datos": "https://music.amazon.com/"
                                          "playlists/B07VQZ2M6B"})
            # con el motor simulado el motivo viene del adaptador real de
            # limitadas: se comprueba que llega CLAVE traducible, no un
            # error genérico
            self.assertEqual(estado, 400, js)
            self.assertTrue(js.get("clave"), js)
        finally:
            srv.parar()


class PruebasDeezer(unittest.TestCase):
    """El adaptador de Deezer envuelve al lector de siempre."""

    def test_reconoce_sus_enlaces(self):
        self.assertTrue(plataformas.reconoce(
            "deezer", "https://www.deezer.com/es/playlist/123"))
        self.assertTrue(plataformas.reconoce(
            "deezer", "https://link.deezer.com/s/AbCd"))

    def test_sin_enlace_de_lista_no_devuelve_nada(self):
        from motor.plataformas import deezer
        from motor import fuentes
        # el lector de siempre devuelve [] ante un enlace que no es de una
        # lista: el adaptador lo convierte en un motivo claro (no en una
        # lista vacía que se interpretaría como «esta lista no tiene
        # canciones»). Se mockea el lector para no depender de la red.
        original = fuentes.importar_lista_deezer
        fuentes.importar_lista_deezer = lambda datos: []
        try:
            with self.assertRaises(base.Limitacion) as ctx:
                deezer.obtener("https://example.com/nada")
        finally:
            fuentes.importar_lista_deezer = original
        self.assertEqual(ctx.exception.clave, "importar.deezerVacia")


if __name__ == "__main__":
    unittest.main(verbosity=2)
