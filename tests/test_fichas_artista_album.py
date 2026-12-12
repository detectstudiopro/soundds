"""Pruebas del bloque 1: fichas de artista y de álbum + enriquecimiento.

Se comprueba con datos reales y un servidor de verdad:

 * la ficha de artista agrupa las canciones por álbum (lo de casa manda);
 * la ficha de álbum lista SUS canciones y falla claro si no está;
 * MusicBrainz APAGADO: sin datos de fuera, se dice y no se inventa;
 * sin sesión, ni artista ni álbum;
 * la coincidencia exigida para los datos de fuera (0.9) y la comparación de
   textos («Alfa» no es «Alfa Beta»);
 * el enriquecimiento solo rellena lo que falta y, en modo seco, no escribe.

Uso: python3 -m unittest tests.test_fichas_artista_album
"""

import json
import atexit
import shutil
import os
import sqlite3
import sys
import time
import unittest
from urllib.parse import quote

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from tests.test_servidor import Cliente, ServidorDePrueba  # noqa: E402
import servidor  # noqa: E402


class PruebasFichas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # MusicBrainz apagado: las pruebas no dependen de la red
        cls.srv = ServidorDePrueba(env_extra={"SOUNDDS_MB_APAGADO": "1"})
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        estado, _ = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert estado == 200, "no se pudo entrar como admin"
        cls.n = 0
        db = sqlite3.connect(cls.srv.ruta_datos("soundds.db"))
        filas = [
            ("a1", "Uno", "Alfa", "Disco A", 200.0, "", "2026-01-01 00:00:00"),
            ("a2", "Dos", "Alfa", "Disco A", 210.0, "", "2026-01-01 00:00:00"),
            ("a3", "Tres", "Alfa", "Disco B", 190.0, "", "2026-01-02 00:00:00"),
            ("b1", "Cuatro", "Beta", "Único", 180.0, "", "2026-01-03 00:00:00"),
            # sin álbum, para que el enriquecimiento tenga algo que hacer
            ("c1", "Cinco", "Gamma", "", 175.0, "", "2026-01-04 00:00:00"),
        ]
        db.executemany("INSERT OR REPLACE INTO canciones (id,titulo,artista,"
                       "album,duracion,portada,anadido) VALUES (?,?,?,?,?,?,?)",
                       filas)
        db.commit()
        db.close()

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def _usuario(self):
        PruebasFichas.n += 1
        nom = "fa%d" % self.n
        estado, _ = self.admin.post("/api/admin/crear-usuario",
                                    {"usuario": nom, "rol": "pro",
                                     "clave": "clave-larga-1"})
        self.assertEqual(estado, 200)
        c = Cliente(self.puerto)
        self.assertEqual(c.entrar(nom, "clave-larga-1")[0], 200)
        return nom, c

    # ------------------------------------------------------------ la API
    def test_la_ficha_de_artista_agrupa_por_album(self):
        nom, c = self._usuario()
        estado, js = c.get("/api/artista?nombre=" + quote("Alfa"))
        self.assertEqual(estado, 200, js)
        art = js["artista"]
        self.assertEqual(art["total"], 3)
        self.assertEqual([a["album"] for a in art["albumes"]],
                         ["Disco A", "Disco B"])
        self.assertEqual(art["albumes"][0]["canciones"], 2)
        self.assertTrue(art["sin_datos_fuera"])
        self.assertIsNone(art["externo"])
        self.assertEqual(art["albumes_fuera"], [])

    def test_la_ficha_de_album_lista_sus_canciones(self):
        nom, c = self._usuario()
        estado, js = c.get("/api/album?artista=" + quote("Alfa") +
                           "&album=" + quote("Disco A"))
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["album"]["total"], 2)
        self.assertEqual([x["titulo"] for x in js["album"]["canciones"]],
                         ["Dos", "Uno"])

    def test_album_que_no_esta_lo_dice(self):
        nom, c = self._usuario()
        estado, js = c.get("/api/album?artista=" + quote("Alfa") +
                           "&album=" + quote("No existe"))
        self.assertEqual(estado, 404, js)

    def test_artista_sin_nombre_da_error_claro(self):
        nom, c = self._usuario()
        estado, js = c.get("/api/artista")
        self.assertEqual(estado, 400, js)
        self.assertIn("artista", js["error"].lower())

    def test_sin_sesion_no_hay_ficha(self):
        anon = Cliente(self.puerto)
        self.assertEqual(anon.get("/api/artista?nombre=X")[0], 401)
        self.assertEqual(anon.get("/api/album?artista=X&album=Y")[0], 401)

    # ------------------------------------------- coincidencias y textos
    def test_los_textos_se_comparan_sin_signos_ni_mayusculas(self):
        self.assertGreaterEqual(servidor._parecido("Alfa", "Alfa"), 0.99)
        self.assertLessEqual(servidor._parecido("Alfa", "Alfa Beta"), 0.5)
        self.assertGreaterEqual(
            servidor._parecido("Cañón Real", "Canon Real"), 0.99)
        self.assertEqual(servidor._fuentes_norm("  ÑAME  "), "name")

    def test_la_coincidencia_de_artista_exige_casi_identidad(self):
        self.assertEqual(servidor._coincidencia_artista("Alfa", "Alfa"), 1.0)
        self.assertLess(servidor._coincidencia_artista("Alfa", "Alfa Beta"), 0.9)
        self.assertEqual(servidor._coincidencia_artista("Alfa", ""), 0.0)

    def test_las_duraciones_tienen_que_cuadrar(self):
        self.assertTrue(servidor._duraciones_cercanas(200, 202))
        self.assertFalse(servidor._duraciones_cercanas(200, 240))
        # si no se sabe una de las dos, no estorba
        self.assertTrue(servidor._duraciones_cercanas(0, 240))
        self.assertTrue(servidor._duraciones_cercanas(None, None))

    # --------------------------------------------------- enriquecimiento
    def test_enriquecer_en_seco_no_escribe_nada(self):
        """El modo seco dice qué haría: no toca la base ni con un pincel.

        La fuente es de mentita A PROPÓSITO: con la de verdad la prueba
        dependía de internet y de que las canciones sembradas tuvieran o no
        género (justo lo que pasó el 06/12/2026 al añadir el género a lo que
        se completa: las sembradas se volvieron «pendientes» y el test se puso
        a buscar en Deezer)."""
        antes = sqlite3.connect(self.srv.ruta_datos("soundds.db")).execute(
            "SELECT COUNT(*) FROM canciones WHERE album=''").fetchone()[0]
        res = servidor._enriquecer_biblioteca(limite=10, seco=True,
                                              buscador=lambda *a, **k: [])
        self.assertTrue(res["seco"])
        self.assertEqual(res["completadas"], 0)
        self.assertEqual(res["cambios"], [])
        despues = sqlite3.connect(self.srv.ruta_datos("soundds.db")).execute(
            "SELECT COUNT(*) FROM canciones WHERE album=''").fetchone()[0]
        self.assertEqual(antes, despues)

    def _base_propia(self):
        """Una base de datos temporal propia para las pruebas del ayudante.

        El servidor de pruebas tiene la suya; este proceso apunta a otra con
        `SOUNDDS_DATOS`, que es justo el mecanismo que la aplicación ya usa
        para poder probarse sin tocar los datos de casa."""
        import tempfile
        d = tempfile.mkdtemp(prefix="soundds-fichas-")
        atexit.register(shutil.rmtree, d, ignore_errors=True)
        os.environ["SOUNDDS_DATOS"] = d
        servidor.DATOS = d
        servidor._conn.c = sqlite3.connect(os.path.join(d, "soundds.db"))
        servidor._conn.c.row_factory = sqlite3.Row
        db = sqlite3.connect(os.path.join(d, "soundds.db"))
        db.executescript("""
        CREATE TABLE canciones (id TEXT PRIMARY KEY, titulo TEXT,
          artista TEXT, album TEXT, duracion REAL, archivo TEXT,
          portada TEXT, anadido TEXT, genero TEXT, anio TEXT);
        CREATE TABLE favoritos (usuario_id TEXT, cancion_id TEXT, cuando TEXT);
        CREATE TABLE listas (id TEXT PRIMARY KEY, usuario_id TEXT,
          nombre TEXT, compartida INTEGER, cuando TEXT);
        CREATE TABLE lista_canciones (lista_id TEXT, cancion_id TEXT,
          orden INTEGER);
        """)
        db.executemany("INSERT INTO canciones VALUES (?,?,?,?,?,?,?,?,?,?)",
                       [("a1", "Uno", "Alfa", "Disco A", 200.0, "", "",
                         "2026-01-01 00:00:00", "Pop", "2001"),
                        ("c1", "Cinco", "Gamma", "", 175.0, "", "",
                         "2026-01-04 00:00:00", "", "")])
        db.commit()
        db.close()
        return d

    def test_enriquecer_solo_rellena_campos_vacios(self):
        """El ayudante, con una fuente de mentira, completa el álbum que falta
        y NO pisa el que ya está.

        Se usa una base de datos temporal PROPIA: el servidor de pruebas tiene
        la suya, y el ayudante trabaja sobre el directorio de datos del
        proceso, que no es el mismo."""
        self._base_propia()

        def buscar_falso(texto, limite=8, incluir=None, **kwargs):
            return [{"fuente": "musicbrainz", "id_externo": "x",
                     "titulo": texto, "artista": "", "album": "Disco De Prueba",
                     "duracion": 0, "portada": "", "referencia": "x",
                     "previa": "", "anio": "2020", "confianza": 1.0,
                     "completa": False, "soloPrevia": False}]

        res = servidor._enriquecer_biblioteca(limite=10, seco=False,
                                             buscador=buscar_falso)
        self.assertGreaterEqual(res["completadas"], 1)
        # la canción sin álbum ha ganado el disco de prueba
        db = sqlite3.connect(os.path.join(servidor.DATOS, "soundds.db"))
        fila = db.execute("SELECT album FROM canciones WHERE id='c1'").fetchone()
        db.close()
        self.assertEqual(fila[0], "Disco De Prueba")
        # ...y las que ya tenían disco siguen igual
        db = sqlite3.connect(os.path.join(servidor.DATOS, "soundds.db"))
        fila = db.execute("SELECT album FROM canciones WHERE id='a1'").fetchone()
        db.close()
        self.assertEqual(fila[0], "Disco A")

    def test_enriquecer_no_inventa_cuando_hay_varias_opciones(self):
        """Dos candidatas que encajan igual de bien: no se elige ninguna."""
        self._base_propia()

        def buscar_ambiguo(texto, limite=8, incluir=None, **kwargs):
            base = {"fuente": "musicbrainz", "id_externo": "x",
                    "titulo": texto, "artista": "", "duracion": 0,
                    "portada": "", "referencia": "x", "previa": "",
                    "anio": "2020", "confianza": 1.0, "completa": False,
                    "soloPrevia": False}
            return [dict(base, album="Disco Uno"),
                    dict(base, album="Disco Dos")]

        db = sqlite3.connect(os.path.join(servidor.DATOS, "soundds.db"))
        db.execute("UPDATE canciones SET album='' WHERE id='c1'")
        db.commit()
        db.close()
        res = servidor._enriquecer_biblioteca(limite=10, seco=False,
                                              buscador=buscar_ambiguo)
        self.assertEqual(res["completadas"], 0)
        self.assertGreaterEqual(res["ambiguas"], 1)
        db = sqlite3.connect(os.path.join(servidor.DATOS, "soundds.db"))
        fila = db.execute("SELECT album FROM canciones WHERE id='c1'").fetchone()
        db.close()
        self.assertEqual(fila[0], "")

    def test_el_endpoint_de_enriquecer_es_solo_de_admin(self):
        nom, c = self._usuario()
        self.assertEqual(c.post("/api/admin/biblioteca-enriquecer",
                                {"seco": True})[0], 403)
        estado, js = self.admin.post("/api/admin/biblioteca-enriquecer",
                                     {"seco": True, "limite": 5})
        self.assertEqual(estado, 200, js)
        self.assertIn("revisadas", js)

    def test_el_enriquecimiento_no_toca_lo_que_ya_esta_bien(self):
        """Con MusicBrainz apagado y sin red, no se cambia nada de lo que ya
        tiene datos: la biblioteca se queda como está."""
        db = sqlite3.connect(self.srv.ruta_datos("soundds.db"))
        antes = dict(db.execute("SELECT id, album || '/' || portada FROM canciones")
                     .fetchall())
        db.close()
        estado, js = self.admin.post("/api/admin/biblioteca-enriquecer",
                                     {"seco": False, "limite": 5})
        self.assertEqual(estado, 200, js)
        db = sqlite3.connect(self.srv.ruta_datos("soundds.db"))
        despues = dict(db.execute("SELECT id, album || '/' || portada FROM canciones")
                       .fetchall())
        db.close()
        self.assertEqual(antes, despues)


if __name__ == "__main__":
    unittest.main()