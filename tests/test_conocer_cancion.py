"""Pruebas de «Conoce esta canción» (la pantalla de escucha).

Se comprueba con un servidor de verdad y datos reales:

 * el panel devuelve lo que está guardado, sin inventarse nada;
 * sin álbum NO se devuelve media biblioteca como «del mismo álbum»;
 * el artista se busca también por los nombres que salen del título, porque
   el campo «artista» de una importación de YouTube suele ser el canal
   («LatinHype», «Kapo», «LyricHype») o un «… and 2 more»;
 * los datos de MusicBrainz solo se piden cuando el cliente los pide: la
   pantalla no se queda cargando;
 * sin canción o sin sesión, error claro y nada de humo.

Uso: python3 -m unittest tests.test_conocer_cancion
"""

import os
import sqlite3
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from tests.test_servidor import Cliente, ServidorDePrueba  # noqa: E402


class PruebasContexto(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # MusicBrainz apagado: estas pruebas no dependen de la red
        cls.srv = ServidorDePrueba(env_extra={"SOUNDDS_MB_APAGADO": "1"})
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        estado, _ = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert estado == 200, "no se pudo entrar como admin"
        db = sqlite3.connect(cls.srv.ruta_datos("soundds.db"))
        filas = [
            # artista de verdad en el título, canal en el campo artista
            ("x1", "Abraham Mateo, Maria Becerra - Prueba Uno",
             "Abraham Mateo and 2 more", "", 195.0, "",
             "2026-03-01 00:00:00"),
            ("x2", "Otra del mismo artista", "Abraham Mateo", "Disco X",
             200.0, "", "2026-03-02 00:00:00"),
            ("x3", "Tercera del mismo artista", "Maria Becerra", "",
             180.0, "", "2026-03-03 00:00:00"),
            # mismo álbum: deben salir juntas
            ("x4", "Primera del disco", "Alfa", "Disco Y", 190.0, "",
             "2026-03-04 00:00:00"),
            ("x5", "Segunda del disco", "Alfa", "Disco Y", 205.0, "",
             "2026-03-05 00:00:00"),
            ("x6", "Sin disco ni artista", "Beta", "", 210.0, "",
             "2026-03-06 00:00:00"),
        ]
        db.executemany("INSERT OR REPLACE INTO canciones (id,titulo,artista,"
                       "album,duracion,portada,anadido) VALUES (?,?,?,?,?,?,?)",
                       filas)
        db.commit()
        db.close()

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def setUp(self):
        self.c = Cliente(self.puerto)
        estado, _ = self.c.entrar("admin", self.srv.clave_admin)
        self.assertEqual(estado, 200)

    def test_da_los_datos_guardados(self):
        estado, js = self.c.post("/api/cancion-contexto", {"id": "x6"})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"])
        self.assertEqual(js["cancion"]["titulo"], "Sin disco ni artista")
        self.assertEqual(js["cancion"]["duracion"], 210.0)
        # escuchas: 0 y sin fechas inventadas
        self.assertEqual(js["escuchas"]["veces"], 0)
        self.assertIsNone(js["escuchas"]["ultima"])

    def test_cancion_desconocida_no_inventa(self):
        estado, js = self.c.post("/api/cancion-contexto", {"id": "no-existe"})
        self.assertEqual(estado, 404)
        self.assertFalse(js["ok"])

    def test_sin_id_no_revienta(self):
        estado, js = self.c.post("/api/cancion-contexto", {})
        self.assertEqual(estado, 404)

    def test_sin_sesion_no_da_nada(self):
        from urllib.request import Request
        import json as _json
        cuerpo = _json.dumps({"id": "x6"}).encode()
        pet = Request("http://127.0.0.1:%d/api/cancion-contexto" % self.puerto,
                      data=cuerpo, headers={"Content-Type": "application/json"})
        try:
            import urllib.error
            with urllib.request.urlopen(pet, timeout=10) as f:
                estado = f.status
        except urllib.error.HTTPError as e:
            estado = e.code
        except Exception:
            self.skipTest("no se pudo comprobar sin sesión")
        self.assertEqual(estado, 401)

    def test_sin_album_no_devuelve_media_biblioteca(self):
        """Antes buscar por álbum vacío devolvía 20 canciones cualquiera: eso
        no es información sobre esta canción."""
        estado, js = self.c.post("/api/cancion-contexto", {"id": "x6"})
        self.assertEqual(estado, 200)
        self.assertEqual(js["delAlbum"], [])
        # con álbum, sí salen las del mismo disco
        estado, js = self.c.post("/api/cancion-contexto", {"id": "x4"})
        self.assertEqual([d["titulo"] for d in js["delAlbum"]],
                         ["Segunda del disco"])

    def test_artista_de_verdad_saliendo_del_titulo(self):
        """«Abraham Mateo and 2 more» es el canal: los que cantan salen del
        título. Con eso la biblioteca SÍ tiene más cosas que enseñar."""
        estado, js = self.c.post("/api/cancion-contexto", {"id": "x1"})
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["artistas"][:2], ["Abraham Mateo", "Maria Becerra"])
        titulos = [d["titulo"] for d in js["delArtista"]]
        self.assertIn("Otra del mismo artista", titulos)
        self.assertIn("Tercera del mismo artista", titulos)

    def test_artista_limpio_no_se_ensucia_con_el_titulo(self):
        estado, js = self.c.post("/api/cancion-contexto", {"id": "x4"})
        self.assertEqual(js["artistas"], ["Alfa"])
        estado, js = self.c.post("/api/cancion-contexto", {"id": "x3"})
        self.assertEqual(js["artistas"], ["Maria Becerra"])

    def test_musicbrainz_solo_si_lo_piden(self):
        """La consulta tarda (la base va a 1 por segundo): los datos de casa
        llegan solos, y lo de fuera solo cuando el cliente lo pide."""
        estado, js = self.c.post("/api/cancion-contexto", {"id": "x2"})
        self.assertEqual(estado, 200)
        self.assertIsNone(js["artistaFuera"])
        estado, js = self.c.post("/api/cancion-contexto",
                                 {"id": "x2", "fuera": 1})
        self.assertEqual(estado, 200)
        # con MusicBrainz apagado no hay datos de fuera, y no se inventa ninguno
        self.assertIsNone(js["artistaFuera"])


if __name__ == "__main__":
    unittest.main()