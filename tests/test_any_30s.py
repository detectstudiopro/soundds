#!/usr/bin/env python3
"""Pruebas de «EL TEU ANY EN 30 SEGONS» (2.2.16).

El resumen rápido del año, en una pantalla y en 30 segundos (Albert,
09/12/2026). Lo que se comprueba aquí:

1. Los números salen de los eventos de verdad, y los MINUTOS solo se cuentan
   de las canciones que se ACABARON (regla de honestidad, la misma que el
   «año musical»).
2. El artista de arriba y la canción más repetida son los que tocan.
3. Con la cuenta vacía no se inventa nada: sale «vacío».
4. Sin sesión, no se deja mirar.

Habla por HTTP con un servidor arrancado aparte, sobre datos temporales.

    python3 tests/test_any_30s.py -v
"""

import os
import sqlite3
import sys
import time
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

import test_resumen_musical as base  # noqa: E402  (comparte la infraestructura)


class PruebasAny30(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = base.ServidorDePrueba()
        cls.puerto = cls.srv.puerto
        cls.admin = base.Cliente(cls.puerto)
        estado, _ = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert estado == 200, "no se pudo entrar como admin"
        cls.bd = os.path.join(cls.srv.datos, "soundds.db")
        cls.n = 0

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def usuario(self):
        PruebasAny30.n += 1
        nom = "any30_%d" % PruebasAny30.n
        _, c = base.crear_usuario(
            self.admin, base.Cliente(self.puerto), nom, captura=True
        )
        return c

    def _evento(self, usuario_id, cancion_id, tipo="fin", segundos=200, cuando=None):
        """Fila de evento de escucha, escrita en la BD directamente.

        `escucha_eventos` es la tabla de la que sale este resumen (la columna
        vertebral de la memoria musical), y no la de analítica.
        """
        conn = sqlite3.connect(self.bd)
        try:
            conn.execute(
                "INSERT INTO escucha_eventos "
                "(usuario_id, cancion_id, actividad, cuando, segundos, tipo, "
                " origen, simulada) VALUES (?,?,?,?,?,?,?,0)",
                (
                    usuario_id,
                    cancion_id,
                    "",
                    cuando or time.strftime("%Y-%m-%d %H:%M:%S"),
                    float(segundos),
                    tipo,
                    "buscador",
                ),
            )
            conn.commit()
        finally:
            conn.close()

    def _emisora(self, usuario_id, uuid):
        conn = sqlite3.connect(self.bd)
        try:
            conn.execute(
                "INSERT OR REPLACE INTO radio_escuchadas "
                "(usuario_id, uuid, cuando) VALUES (?,?,?)",
                (usuario_id, uuid, time.strftime("%Y-%m-%d %H:%M:%S")),
            )
            conn.commit()
        finally:
            conn.close()

    def _emisora_repetida(self, usuario_id, uuid):
        """Escuchar otra vez una emisora ya oída: no suma una nueva."""
        self._emisora(usuario_id, uuid)

    def test_sin_datos_no_se_inventa_nada(self):
        c = self.usuario()
        estado, js = c.post("/api/mi-any-30s", {})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"], js)
        self.assertTrue(js["vacio"], js)
        self.assertEqual(js["datos"]["canciones"], 0, js)
        self.assertEqual(js["datos"]["minutos"], 0, js)
        self.assertIsNone(js["datos"]["artista_top"], js)

    def test_los_minutos_solo_cuentan_las_canciones_acabadas(self):
        """Un «inicio» no suma minutos: solo lo que se acabó de oír."""
        c = self.usuario()
        cancion = base.subir_cancion(
            self.admin, "Any 30 A", "Artista Any30", "Album Any30", "Pop", 2019
        )
        estado, yo = c.get("/api/estado")
        uid = yo["id"]

        # dos canciones ACABADAS, de 300 y 120 segundos
        for seg in (300, 120):
            self._evento(uid, cancion, tipo="fin", segundos=seg)
        # empezadas pero NUNCA acabadas: no deben sumar minutos
        for _ in range(5):
            self._evento(uid, cancion, tipo="inicio", segundos=0)

        estado, js = c.post("/api/mi-any-30s", {})
        self.assertEqual(estado, 200, js)
        d = js["datos"]
        self.assertFalse(js["vacio"], js)
        # 420 segundos = 7 minutos, ni uno más
        self.assertEqual(d["minutos"], 7, d)
        self.assertEqual(d["completas"], 2, d)
        self.assertEqual(d["empezadas"], 5, d)
        self.assertEqual(d["canciones"], 1, d)
        self.assertGreaterEqual(d["dias"], 1, d)
        # el artista y la canción que mandan
        self.assertEqual(d["artista_top"]["nombre"], "Artista Any30", d)
        self.assertEqual(d["cancion_top"]["titulo"], "Any 30 A", d)
        self.assertGreaterEqual(d["cancion_top"]["veces"], 5, d)

    def test_el_artista_que_manda_es_el_de_mas_escuchas(self):
        c = self.usuario()
        a = base.subir_cancion(
            self.admin, "Poco", "Artista Tranquilo", "Album", "Pop", 2010
        )
        b = base.subir_cancion(
            self.admin, "Mucho", "Artista Fuego", "Album", "Rock", 2011
        )
        estado, yo = c.get("/api/estado")
        uid_a = yo["id"]
        self._evento(uid_a, a, tipo="fin", segundos=200)
        for _ in range(4):
            self._evento(uid_a, b, tipo="fin", segundos=200)
        estado, js = c.post("/api/mi-any-30s", {})
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["datos"]["artista_top"]["nombre"], "Artista Fuego", js)

    def test_las_emisoras_oidas_se_cuentan(self):
        c = self.usuario()
        estado, yo = c.get("/api/estado")
        uid = yo["id"]
        for uuid in ("emi-1", "emi-2", "emi-3"):
            self._emisora(uid, uuid)
        # escucharla otra vez no debe contar dos veces (COUNT DISTINCT)
        self._emisora_repetida(uid, "emi-1")
        estado, js = c.post("/api/mi-any-30s", {})
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["datos"]["emisoras"], 3, js)

    def test_sin_sesion_no_se_deja_mirar(self):
        otro = base.Cliente(self.puerto)
        estado, js = otro.post("/api/mi-any-30s", {})
        self.assertEqual(estado, 401, js)
        self.assertFalse(js.get("ok"), js)

    def test_un_anio_concreto_sin_datos_sale_vacio(self):
        c = self.usuario()
        estado, js = c.post("/api/mi-any-30s", {"anio": "1999"})
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["anio"], 1999, js)
        self.assertTrue(js["vacio"], js)


if __name__ == "__main__":
    unittest.main()
