"""El atajo de estrangulamiento: cuando YouTube falla seguido, no se insiste.

Con la IP del servidor estrangulada, cada intento de yt-dlp se pasaba decenas
de segundos para acabar fallando: el usuario esperaba 5-6 s (o más) y encima
no sonaba. Con esto, a los pocos fallos se va DIRECTO a la cadena de respaldo
durante unos minutos (Albert, 06/12/2026).

Uso: python3 tests/test_estrangulamiento.py
"""

import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

os.environ.setdefault("SOUNDDS_DATOS", os.path.join(BASE, "tests", "tmp-estrang-datos"))

from motor import fuentes  # noqa: E402


class PruebasEstrangulamiento(unittest.TestCase):
    def setUp(self):
        fuentes._fallos_youtube.clear()
        fuentes._estrangulado_hasta = 0.0
        self.intentos = {"yt": 0, "respaldo": 0}

        # yt-dlp «de mentira»: nunca consigue nada (como cuando estrangula)
        self.viejo_extraer = fuentes._extraer_youtube
        self.viejo_cargar = fuentes._cargar_ytdlp
        self.viejo_respaldo = fuentes._cadena_de_respaldo

        def extraer_falso(yt_dlp, referencia, cliente):
            self.intentos["yt"] += 1
            return None

        def respaldo_falso(ficha):
            self.intentos["respaldo"] += 1
            return {"ok": True, "tipo": "remoto", "url": "https://ejemplo.test/audio.mp3"}

        fuentes._extraer_youtube = extraer_falso
        fuentes._cargar_ytdlp = lambda: object()
        fuentes._cadena_de_respaldo = respaldo_falso

    def tearDown(self):
        fuentes._extraer_youtube = self.viejo_extraer
        fuentes._cargar_ytdlp = self.viejo_cargar
        fuentes._cadena_de_respaldo = self.viejo_respaldo
        fuentes._fallos_youtube.clear()
        fuentes._estrangulado_hasta = 0.0

    def _resolver(self):
        return fuentes._resolver_sin_cache({
            "fuente": "youtube", "referencia": "abc123",
            "id_externo": "abc123", "titulo": "Prueba", "artista": "Alfa"})

    def test_con_tres_fallos_se_deja_de_insistir(self):
        # las tres primeras: se intenta con los 5 clientes igual (y se apunta)
        for _ in range(3):
            r = self._resolver()
            self.assertTrue(r.get("ok"), r)
        self.assertEqual(self.intentos["yt"], 3 * len(fuentes.CLIENTES_YOUTUBE),
                         "tres canciones x todos los clientes")
        self.assertTrue(fuentes.youtube_estrangulado())

        # a partir de aquí, ni se llama a yt-dlp: respaldo directo
        antes = self.intentos["yt"]
        r = self._resolver()
        self.assertTrue(r.get("ok"))
        self.assertEqual(self.intentos["yt"], antes,
                         "con la IP estrangulada no se debería volver a yt-dlp")
        self.assertGreater(self.intentos["respaldo"], 0)

    def test_un_fallo_suelto_no_estrangula(self):
        self._resolver()
        self.assertFalse(fuentes.youtube_estrangulado())
        self.assertGreater(self.intentos["yt"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)