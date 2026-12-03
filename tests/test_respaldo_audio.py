"""Cuando YouTube no deja (o va lento), la canción suena IGUAL.

Incidencia del 02/12/2026: con el servidor en un centro de datos, YouTube
estrangula la IP y `yt-dlp` no consigue la dirección del audio: la app se
quedaba en «no se ha podido resolver» y no sonaba nada. Desde el móvil de
Albert funcionaba hace horas y de pronto no.

Arreglo (cadena de respaldo, decisión del propietario): la canción sube por
    yt-dlp con sus CINCO clientes → SoundCloud (audio COMPLETO) →
    archive.org (audio COMPLETO y legal) → audición de 30 segundos →
    decir la verdad.

Y un matiz importante: YouTube puede ENTREGAR la dirección y luego
estrangularla (32 KB/s el 16/11/2026 frente a 14,5 MB/s con otro cliente).
Por eso la dirección se MIDE antes de darla por buena; si va lenta, se salta
al siguiente eslabón. «El usuario que ni se entere.»

Aquí queda fijado:
  1. si yt-dlp falla, se sube la cadena (no se devuelve el error seco);
  2. el orden de la cadena: SoundCloud, luego archive.org, luego 30 s;
  3. el respaldo solo acepta una canción con el MISMO título;
  4. si no hay nada que coincida, se sigue diciendo la verdad;
  5. el resultado se marca como parcial y lleva nota (solo los de 30 s);
  6. yt-dlp se intenta con más de un cliente antes de darse por vencido;
  7. si YouTube va lento, se salta; si va fino, no se toca la cadena;
  8. la velocidad se mide de verdad (servidor local de mentira).

Uso: python3 -m unittest tests.test_respaldo_audio -v
"""

import http.server
import os
import sys
import threading
import unittest
import unittest.mock as mock

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from motor import fuentes  # noqa: E402


class Candidato:
    def __init__(self, titulo, previa, artista="", referencia=""):
        self.titulo = titulo
        self.previa = previa
        self.artista = artista
        self.referencia = referencia
        self.id_externo = referencia


INFO_BUENA = {
    "formats": [{"ext": "m4a", "acodec": "aac", "abr": 128,
                 "url": "https://youtube.example/a.m4a"}],
    "http_headers": {},
}


def _sin_respaldo_audio(parches):
    """Los dos eslabones que no son de 30 s: se apagan para no ir a la red."""
    parches.append(mock.patch.object(fuentes, "_soundcloud_de_respaldo",
                                     return_value=None))
    parches.append(mock.patch.object(fuentes, "_archive_de_respaldo",
                                     return_value=None))


class PruebasRespaldo(unittest.TestCase):
    def setUp(self):
        # La caché de resolver() vive entre pruebas: sin vaciarla, la que
        # viene devolvería el resultado de la anterior.
        fuentes._CACHE_RESOLUCION.clear()

    def test_si_ytdlp_falla_se_usa_el_respaldo(self):
        ficha = {"fuente": "youtube", "referencia": "abc12345678",
                 "titulo": "Malamente", "artista": "Rosalía"}

        parches = [mock.patch.object(fuentes, "_cargar_ytdlp",
                                     return_value=object()),
                   mock.patch.object(fuentes, "_medir_velocidad",
                                     return_value=None),
                   mock.patch("motor.fuentes._audicion_de_respaldo",
                              return_value={"ok": True, "tipo": "remoto",
                                            "url": "https://ejemplo/30s.mp3",
                                            "parcial": True,
                                            "nota": "Audición de 30 segundos"})]
        _sin_respaldo_audio(parches)
        with parches[0], parches[1], parches[2], parches[3], parches[4]:
            r = fuentes.resolver(ficha)
        # el respaldo está puesto: no debería llegar al error seco
        self.assertTrue(r.get("ok"), r)
        self.assertTrue(r.get("parcial"))
        self.assertIn("30 segundos", r.get("nota", ""))

    def test_el_respaldo_pide_el_mismo_titulo(self):
        with mock.patch.object(fuentes, "_deezer",
                               return_value=[Candidato("Otra cosa",
                                                       "https://x/1.mp3")]), \
             mock.patch.object(fuentes, "_itunes", return_value=[]):
            self.assertIsNone(fuentes._audicion_de_respaldo(
                {"titulo": "Malamente", "artista": "Rosalía"}))
        with mock.patch.object(fuentes, "_deezer",
                               return_value=[Candidato("malamente",
                                                       "https://x/1.mp3")]), \
             mock.patch.object(fuentes, "_itunes", return_value=[]):
            r = fuentes._audicion_de_respaldo(
                {"titulo": "Malamente", "artista": "Rosalía"})
        self.assertIsNotNone(r)
        self.assertEqual(r["url"], "https://x/1.mp3")
        self.assertTrue(r["parcial"])

    def test_un_titulo_parecido_pero_de_otro_artista_no_sirve(self):
        """«Malamente Pienso» no es «Malamente» aunque empiece igual."""
        parecida = Candidato("Malamente Pienso (De Aqui no Sales)",
                             "https://x/2.mp3", artista="Varios Artistas")
        justa = Candidato("MALAMENTE Cap.1: Augurio", "https://x/3.mp3",
                          artista="Rosalía")
        with mock.patch.object(fuentes, "_deezer", return_value=[parecida]), \
             mock.patch.object(fuentes, "_itunes", return_value=[]):
            self.assertIsNone(fuentes._audicion_de_respaldo(
                {"titulo": "Malamente", "artista": "Rosalía"}))
        with mock.patch.object(fuentes, "_deezer", return_value=[justa]), \
             mock.patch.object(fuentes, "_itunes", return_value=[]):
            r = fuentes._audicion_de_respaldo(
                {"titulo": "Malamente", "artista": "Rosalía"})
        self.assertEqual(r["url"], "https://x/3.mp3")

    def test_una_version_que_no_se_pidio_no_sirve(self):
        karaoke = Candidato("Malamente (Made Popular By Rosalía) "
                            "[Karaoke Version]", "https://x/4.mp3",
                            artista="Rosalía")
        with mock.patch.object(fuentes, "_deezer", return_value=[karaoke]), \
             mock.patch.object(fuentes, "_itunes", return_value=[]):
            self.assertIsNone(fuentes._audicion_de_respaldo(
                {"titulo": "Malamente", "artista": "Rosalía"}))

    def test_sin_titulo_no_se_inventa_nada(self):
        with mock.patch.object(fuentes, "_deezer",
                               return_value=[Candidato("Lo que sea",
                                                       "https://x")]):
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

    # ------------------------------------------------------- la cadena nueva
    def test_el_orden_es_soundcloud_archive_y_luego_30_segundos(self):
        llamadas = []

        def paso(nombre, respuesta):
            def f(_ficha):
                llamadas.append(nombre)
                return respuesta
            return f

        r_sonando = {"ok": True, "tipo": "remoto", "url": "https://sc/x.mp3",
                     "parcial": False}
        # 1) el primero que suena corta la cadena
        with mock.patch.object(fuentes, "_soundcloud_de_respaldo",
                               side_effect=paso("sc", r_sonando)), \
             mock.patch.object(fuentes, "_archive_de_respaldo",
                               side_effect=paso("ar", None)), \
             mock.patch.object(fuentes, "_audicion_de_respaldo",
                               side_effect=paso("30s", None)):
            r = fuentes._cadena_de_respaldo({"titulo": "Malamente"})
        self.assertEqual(llamadas, ["sc"])
        self.assertEqual(r["url"], "https://sc/x.mp3")

        # 2) si SoundCloud no tiene nada, manda archive.org
        llamadas[:] = []
        r_legal = {"ok": True, "tipo": "remoto", "url": "https://ia/y.mp3",
                   "parcial": False}
        with mock.patch.object(fuentes, "_soundcloud_de_respaldo",
                               side_effect=paso("sc", None)), \
             mock.patch.object(fuentes, "_archive_de_respaldo",
                               side_effect=paso("ar", r_legal)), \
             mock.patch.object(fuentes, "_audicion_de_respaldo",
                               side_effect=paso("30s", None)):
            r = fuentes._cadena_de_respaldo({"titulo": "Malamente"})
        self.assertEqual(llamadas, ["sc", "ar"])
        self.assertEqual(r["url"], "https://ia/y.mp3")

        # 3) la audición de 30 s es el ÚLTIMO recurso
        llamadas[:] = []
        with mock.patch.object(fuentes, "_soundcloud_de_respaldo",
                               side_effect=paso("sc", None)), \
             mock.patch.object(fuentes, "_archive_de_respaldo",
                               side_effect=paso("ar", None)), \
             mock.patch.object(fuentes, "_audicion_de_respaldo",
                               side_effect=paso("30s", None)):
            self.assertIsNone(fuentes._cadena_de_respaldo(
                {"titulo": "Malamente"}))
        self.assertEqual(llamadas, ["sc", "ar", "30s"])

    def test_un_respaldo_que_revienta_no_tumba_la_cadena(self):
        with mock.patch.object(fuentes, "_soundcloud_de_respaldo",
                               side_effect=RuntimeError("algo ha fallado")), \
             mock.patch.object(fuentes, "_archive_de_respaldo",
                               return_value=None), \
             mock.patch.object(fuentes, "_audicion_de_respaldo",
                               return_value={"ok": True, "url": "https://z",
                                             "parcial": True}):
            r = fuentes._cadena_de_respaldo({"titulo": "Malamente"})
        self.assertTrue(r.get("ok"))

    # ------------------------------------------- YouTube lento y YouTube fino
    def test_si_youtube_va_lento_se_salta_al_siguiente_eslabon(self):
        ficha = {"fuente": "youtube", "referencia": "abc12345678",
                 "titulo": "Malamente", "artista": "Rosalía"}
        r_sc = {"ok": True, "tipo": "remoto", "url": "https://sc/mala.mp3",
                "mime": "audio/mpeg", "parcial": False}
        with mock.patch.object(fuentes, "_cargar_ytdlp",
                               return_value=object()), \
             mock.patch.object(fuentes, "_extraer_youtube",
                               return_value=INFO_BUENA) as extrae, \
             mock.patch.object(fuentes, "_medir_velocidad",
                               return_value=32), \
             mock.patch.object(fuentes, "_cadena_de_respaldo",
                               return_value=r_sc) as cadena:
            r = fuentes.resolver(ficha)
        self.assertEqual(r["url"], "https://sc/mala.mp3")
        self.assertFalse(r.get("parcial"))
        # se probaron TODOS los clientes de YouTube antes de rendirse
        self.assertEqual(extrae.call_count, len(fuentes.CLIENTES_YOUTUBE))
        self.assertTrue(cadena.called)

    def test_si_youtube_va_fino_no_se_toca_la_cadena(self):
        ficha = {"fuente": "youtube", "referencia": "abc12345678",
                 "titulo": "Malamente", "artista": "Rosalía"}
        with mock.patch.object(fuentes, "_cargar_ytdlp",
                               return_value=object()), \
             mock.patch.object(fuentes, "_extraer_youtube",
                               return_value=INFO_BUENA), \
             mock.patch.object(fuentes, "_medir_velocidad",
                               return_value=14500), \
             mock.patch.object(fuentes, "_cadena_de_respaldo") as cadena:
            r = fuentes.resolver(ficha)
        self.assertTrue(r.get("ok"), r)
        self.assertEqual(r["url"], "https://youtube.example/a.m4a")
        self.assertFalse(r.get("parcial"))
        self.assertFalse(cadena.called)

    def test_si_no_se_puede_medir_no_se_juzga_a_youtube(self):
        """Sin medida (None) YouTube se acepta: mejor una canción que nada."""
        ficha = {"fuente": "youtube", "referencia": "abc12345678",
                 "titulo": "Malamente", "artista": "Rosalía"}
        with mock.patch.object(fuentes, "_cargar_ytdlp",
                               return_value=object()), \
             mock.patch.object(fuentes, "_extraer_youtube",
                               return_value=INFO_BUENA), \
             mock.patch.object(fuentes, "_medir_velocidad",
                               return_value=None), \
             mock.patch.object(fuentes, "_cadena_de_respaldo") as cadena:
            r = fuentes.resolver(ficha)
        self.assertTrue(r.get("ok"), r)
        self.assertFalse(cadena.called)

    def test_si_todo_falla_se_dice_la_verdad(self):
        ficha = {"fuente": "youtube", "referencia": "abc12345678",
                 "titulo": "Malamente", "artista": "Rosalía"}
        with mock.patch.object(fuentes, "_cargar_ytdlp",
                               return_value=object()), \
             mock.patch.object(fuentes, "_extraer_youtube",
                               return_value=INFO_BUENA), \
             mock.patch.object(fuentes, "_medir_velocidad",
                               return_value=32), \
             mock.patch.object(fuentes, "_cadena_de_respaldo",
                               return_value=None):
            r = fuentes.resolver(ficha)
        self.assertFalse(r.get("ok"))
        self.assertIn("lenta", r.get("error", ""))

    def test_sin_referencia_no_se_inventa_nada(self):
        with mock.patch.object(fuentes, "_cargar_ytdlp",
                               return_value=object()):
            r = fuentes.resolver({"fuente": "youtube", "titulo": "x"})
        self.assertFalse(r.get("ok"))
        self.assertEqual(r.get("error"), "falta la referencia")

    # ------------------------------------------------- los títulos adornados
    def test_un_remix_que_no_se_pidio_no_sirve(self):
        self.assertTrue(fuentes._titulo_parecido("Malamente", "Malamente"))
        self.assertTrue(fuentes._titulo_parecido(
            "Malamente", "malamente (Rosalía) [Official Audio]"))
        self.assertTrue(fuentes._titulo_parecido(
            "Malamente", "Rosalía - Malamente"))
        # lo que NO se pidió, no suena
        self.assertFalse(fuentes._titulo_parecido(
            "Malamente", "Malamente (Tiësto Remix)"))
        self.assertFalse(fuentes._titulo_parecido(
            "Malamente", "Malamente Live at Wembley"))
        self.assertFalse(fuentes._titulo_parecido("Malamente", "Otra cosa"))
        self.assertFalse(fuentes._titulo_parecido("", "Malamente"))

    # ------------------------------------------------------- medir de verdad
    def test_la_velocidad_se_mide_de_verdad(self):
        """Un servidor local sirve 200 KB: la medición da un número real."""
        class Responde(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                cuerpo = b"x" * (200 * 1024)
                self.send_response(200)
                self.send_header("Content-Type", "audio/mpeg")
                self.send_header("Content-Length", str(len(cuerpo)))
                self.end_headers()
                self.wfile.write(cuerpo)

            def log_message(self, *a):
                pass

        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Responde)
        hilo = threading.Thread(target=srv.serve_forever, daemon=True)
        hilo.start()
        try:
            url = "http://127.0.0.1:%d/audio" % srv.server_address[1]
            v = fuentes._medir_velocidad(url)
        finally:
            srv.shutdown()
            srv.server_close()
        self.assertIsNotNone(v, "una fuente que responde hay que medirla")
        self.assertGreater(v, 0)

    def test_sin_fuente_no_se_inventa_velocidad(self):
        self.assertIsNone(fuentes._medir_velocidad(""))
        # puerto cerrado: no hay con qué medir, y eso NO juzga a nadie
        self.assertIsNone(fuentes._medir_velocidad(
            "http://127.0.0.1:1/no-existe"))


if __name__ == "__main__":
    unittest.main()
