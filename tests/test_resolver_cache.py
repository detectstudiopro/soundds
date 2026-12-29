"""La memoria corta de resoluciones: que el segundo «play» sea instantáneo.

De esto depende que volver a poner una canción no espere otros 5-6 segundos
(Albert, 06/12/2026). Si una dirección guardada caduca, el frontal reintenta
solo (falloDeAudio), así que esta memoria nunca deja a nadie sin música.

Uso: python3 tests/test_resolver_cache.py
"""

import os
import sys
import time
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

os.environ.setdefault("SOUNDDS_DATOS", os.path.join(
    BASE, "tests", "tmp-resolver-datos"))

import servidor  # noqa: E402


class PruebasMemoria(unittest.TestCase):
    def setUp(self):
        servidor._RESUELTOS.clear()
        self.llamadas = []

        def falso(ficha, forzar=False):
            self.llamadas.append((dict(ficha), forzar))
            time.sleep(0.05)          # para que se note el ahorro
            return {"ok": True, "url": "https://ejemplo.test/audio.m4a"}

        self.viejo = servidor.fuentes.resolver
        servidor.fuentes.resolver = falso

    def tearDown(self):
        servidor.fuentes.resolver = self.viejo
        servidor._RESUELTOS.clear()

    def test_la_segunda_vez_no_llama_al_resolver(self):
        f = {"fuente": "youtube", "id_externo": "abc", "id": "m_1",
             "titulo": "Viva la Vida", "artista": "Coldplay"}
        r1 = servidor._resolver_con_memoria(f)
        r2 = servidor._resolver_con_memoria(f)
        self.assertTrue(r1.get("ok") and r2.get("ok"))
        self.assertEqual(r1["url"], r2["url"])
        self.assertEqual(len(self.llamadas), 1,
                         "la segunda vez tenía que salir de la memoria")

    def test_canciones_distintas_se_resuelven_aparte(self):
        a = {"fuente": "youtube", "id_externo": "abc", "id": "m_1",
             "titulo": "Viva la Vida", "artista": "Coldplay"}
        b = {"fuente": "youtube", "id_externo": "xyz", "id": "m_2",
             "titulo": "Otra", "artista": "Otro"}
        servidor._resolver_con_memoria(a)
        servidor._resolver_con_memoria(b)
        self.assertEqual(len(self.llamadas), 2)

    def test_los_fallos_no_se_guardan(self):
        def malo(ficha, forzar=False):
            self.llamadas.append((dict(ficha), forzar))
            return {"ok": False, "error": "sin audio"}
        servidor.fuentes.resolver = malo
        f = {"fuente": "youtube", "id_externo": "abc", "id": "m_1",
             "titulo": "Viva la Vida", "artista": "Coldplay"}
        servidor._resolver_con_memoria(f)
        servidor._resolver_con_memoria(f)
        self.assertEqual(len(self.llamadas), 2,
                         "un fallo no debe quedarse guardado")


    def test_forzar_no_lee_la_memoria(self):
        # Reintento tras fallo de audio: la dirección cacheada es la que
        # acaba de fallar; forzar tiene que resolver de verdad otra vez.
        f = {"fuente": "youtube", "id_externo": "xyz", "id": "m_2",
             "titulo": "Me Vuelves Puto Loco", "artista": "Dani Martin"}
        servidor._resolver_con_memoria(f)
        servidor._resolver_con_memoria(dict(f, forzar=True))
        self.assertEqual(len(self.llamadas), 2)
        self.assertTrue(self.llamadas[1][1], "forzar no llegó al resolvedor")

if __name__ == "__main__":
    unittest.main(verbosity=2)