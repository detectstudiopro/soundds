"""Pruebas del «porqué» de las recomendaciones y de la ventana de 30 días.

Dos cosas se comprueban aquí:

1. La frase que explica por qué se pone una canción tiene que ser HONESTA:
   sale de los datos reales del oyente (artistas, géneros, décadas de los
   últimos 30 días) y, si no hay motivo claro, no se dice nada. Nunca se
   inventa.

2. El perfil se construye con lo de los ÚLTIMOS 30 DÍAS. Si en esos 30 días
   no se ha escuchado nada, el perfil sale vacío; la app dirá entonces «no
   hay datos suficientes» en vez de recomendar de memoria.

Uso: python3 tests/test_recomendador_porque.py   (desde soundds/)
"""

import os
import sqlite3
import sys
import tempfile
import atexit
import shutil
import time
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from motor.recomendador import Recomendador, PerfilMusical, _decada_de


class PruebasPorque(unittest.TestCase):
    def setUp(self):
        self.perfil = {
            "afinidad_artista": {"Shakira": 1.0, "Rosalía": 0.5},
            "afinidad_genero": {"pop": 0.4},
            "afinidades_decada": {"1990": 0.9},
        }

    def test_por_artista_es_lo_que_mas_pesa(self):
        r = Recomendador.porque(
            {"artista": "Shakira", "genero": "pop", "anio": 1995}, self.perfil
        )
        self.assertEqual(r["clave"], "rec.porArtista")
        self.assertEqual(r["params"]["artista"], "Shakira")

    def test_si_no_es_artista_conocido_va_al_genero(self):
        r = Recomendador.porque(
            {"artista": "Otra", "genero": "pop", "anio": 2001}, self.perfil
        )
        self.assertEqual(r["clave"], "rec.porGenero")
        self.assertEqual(r["params"]["genero"], "pop")

    def test_la_decada_tambien_cuenta(self):
        r = Recomendador.porque(
            {"artista": "Otra", "genero": "rock", "anio": 1994}, self.perfil
        )
        self.assertEqual(r["clave"], "rec.porDecada")
        self.assertEqual(r["params"]["decada"], "1990")

    def test_con_actividad_se_dice(self):
        r = Recomendador.porque(
            {"artista": "Otra", "genero": "rock", "anio": 2010}, self.perfil, "estudio"
        )
        self.assertEqual(r["clave"], "rec.porActividad")
        self.assertEqual(r["params"]["actividad"], "estudio")

    def test_sin_motivo_no_se_inventa(self):
        r = Recomendador.porque(
            {"artista": "Otra", "genero": "rock", "anio": 2010}, self.perfil
        )
        self.assertIsNone(r)

    def test_perfil_vacio_no_rompe(self):
        self.assertIsNone(Recomendador.porque({"artista": "Alguien"}, {}, "ninguna"))

    def test_campos_raros_no_rompen(self):
        r = Recomendador.porque(
            {"anio": None, "genero": None, "artista": None}, self.perfil
        )
        self.assertIsNone(r)


class PruebasDecada(unittest.TestCase):
    def test_del_ano(self):
        self.assertEqual(_decada_de(1994), "1990")
        self.assertEqual(_decada_de("2003"), "2000")

    def test_de_la_fecha_completa(self):
        self.assertEqual(_decada_de(None, "1987-05-01"), "1980")

    def test_sin_dato_no_se_adivina(self):
        self.assertEqual(_decada_de(None), "")
        self.assertEqual(_decada_de(""), "")
        self.assertEqual(_decada_de("aa-bb"), "")


class PruebasVentana30Dias(unittest.TestCase):
    """El perfil mira solo los últimos 30 días."""

    def setUp(self):
        self.ruta = os.path.join(tempfile.mkdtemp(), "perfil.db")
        atexit.register(shutil.rmtree, os.path.dirname(self.ruta), ignore_errors=True)
        conn = sqlite3.connect(self.ruta)
        conn.row_factory = sqlite3.Row
        conn.executescript("""
            CREATE TABLE canciones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titulo TEXT, artista TEXT, album TEXT DEFAULT '',
                genero TEXT, anio TEXT, fecha TEXT
            );
            CREATE TABLE escucha_eventos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario_id INTEGER, cancion_id INTEGER,
                actividad TEXT, origen TEXT,
                tipo TEXT DEFAULT 'fin', segundos REAL DEFAULT 0,
                cuando TEXT
            );
            CREATE TABLE musica_perfil (
                usuario_id TEXT PRIMARY KEY,
                total_canciones_distintas INTEGER DEFAULT 0,
                total_segundos_escucha REAL DEFAULT 0,
                afinidades_artista TEXT DEFAULT '{}',
                afinidades_genero TEXT DEFAULT '{}',
                afinidades_album TEXT DEFAULT '{}',
                descubrimientos INTEGER DEFAULT 0,
                ultimo_calculo TEXT
            );
        """)
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO canciones (titulo, artista, genero, anio) VALUES (?, ?, ?, ?)",
            ("Reciente", "Shakira", "pop", 1995),
        )
        cur.execute(
            "INSERT INTO canciones (titulo, artista, genero, anio) VALUES (?, ?, ?, ?)",
            ("Vieja", "Queen", "rock", 1975),
        )
        # una canción oída hace 3 días y otra hace 200 días
        cur.execute(
            "INSERT INTO escucha_eventos (usuario_id, cancion_id, cuando) "
            "VALUES (1, 1, datetime('now', '-3 days'))"
        )
        cur.execute(
            "INSERT INTO escucha_eventos (usuario_id, cancion_id, cuando) "
            "VALUES (1, 2, datetime('now', '-200 days'))"
        )
        conn.commit()
        conn.close()

    def _db(self, consulta, params=()):
        conn = sqlite3.connect(self.ruta)
        conn.row_factory = sqlite3.Row
        cur = conn.execute(consulta, params)
        filas = [dict(zip([d[0] for d in cur.description], f)) for f in cur.fetchall()]
        conn.commit()
        conn.close()
        return filas

    def test_solo_cuenta_lo_de_la_ventana(self):
        p = PerfilMusical(self._db).calcular(1, 30)
        self.assertIn("Shakira", p["afinidades_artista"])
        self.assertNotIn("Queen", p["afinidades_artista"])

    def test_la_decada_sale_de_la_ventana(self):
        p = PerfilMusical(self._db).calcular(1, 30)
        self.assertIn("1990", p["afinidades_decada"])

    def test_la_decada_vieja_no_entra(self):
        p = PerfilMusical(self._db).calcular(1, 30)
        self.assertNotIn("1970", p["afinidades_decada"])

    def test_si_no_hay_nada_en_30_dias_el_perfil_esta_vacio(self):
        # el usuario 2 no ha escuchado nada nunca
        p = PerfilMusical(self._db).calcular(2, 30)
        self.assertEqual(p["total_canciones_distintas"], 0)
        self.assertEqual(p["afinidades_artista"], {})
        # y no hay motivo que decir: la app avisará de que faltan datos
        self.assertIsNone(
            Recomendador.porque({"artista": "Shakira", "genero": "pop"}, p)
        )

    def test_el_perfil_se_guarda_con_la_decada(self):
        PerfilMusical(self._db).calcular(1, 30)
        filas = self._db("SELECT * FROM musica_perfil WHERE usuario_id=1")
        self.assertEqual(len(filas), 1)
        self.assertIn("afinidades_decada", filas[0])
        self.assertIn("1990", filas[0]["afinidades_decada"])

    def test_una_ventana_amplia_si_trae_lo_viejo(self):
        p = PerfilMusical(self._db).calcular(1, 365)
        self.assertIn("Queen", p["afinidades_artista"])


if __name__ == "__main__":
    unittest.main()
