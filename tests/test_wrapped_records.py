#!/usr/bin/env python3
"""Pruebas del bloque de RACHAS Y RECORDS de la memoria musical (2.1.26).

Lo que alimenta las tarjetas nuevas de «Tu año musical»: la racha de días
seguidos, el día más musical, la hora sagrada, el día de la semana campeón y
la canción más repetida.

Habla por HTTP de verdad con un servidor arrancado aparte, sobre un
directorio de datos temporal. No toca los datos reales.

    python3 tests/test_wrapped_records.py -v
"""

import os
import secrets
import sqlite3
import sys
import time
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

import test_resumen_musical as base  # noqa: E402  (comparte la infraestructura)


def dia_iso(dias_atras):
    """Fecha en formato AAAA-MM-DD, `dias_atras` días antes de hoy."""
    return time.strftime("%Y-%m-%d",
                         time.localtime(time.time() - dias_atras * 86400))


class PruebasRecords(unittest.TestCase):
    """El endpoint /api/musica/resumen-anual trae records utilizables."""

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

    def nombre(self):
        PruebasRecords.n += 1
        return "rec%d" % PruebasRecords.n

    def _escucha_directa(self, usuario_id, cancion_id, cuando, segundos=300):
        """Fila de escucha con fecha falsa: se escribe en la BD directamente.

        La ruta /api/musica/evento solo acepta fechas de fuera en modo
        simulado; para probar rachas hacen falta días concretos.
        """
        conn = sqlite3.connect(self.bd)
        try:
            conn.execute(
                "INSERT INTO escucha_detalle "
                "(usuario_id, cancion_id, actividad, cuando, tipo, segundos, "
                " duracion, porcentaje, origen, dispositivo, session_id) "
                "VALUES (?,?,?,?,?,?,?,?,'buscador','pc','t1')",
                (usuario_id, cancion_id, "estudio", cuando,
                 "fin", float(segundos), float(segundos + 60), 1.0))
            conn.commit()
        finally:
            conn.close()

    def _usuario(self):
        nom = self.nombre()
        _, c = base.crear_usuario(self.admin, base.Cliente(self.puerto), nom,
                                  captura=True)
        return c

    def test_records_con_racha_de_tres_dias(self):
        c = self._usuario()
        c1 = base.subir_cancion(self.admin, "Racha A", "Artista 1",
                                "Album X", "Pop", 2020)
        c2 = base.subir_cancion(self.admin, "Racha B", "Artista 2",
                                "Album Y", "Rock", 2015)

        estado, yo = c.get("/api/estado")
        self.assertIn("id", yo, yo)
        uid = yo["id"]

        # tres días SEGUIDOS escuchando (ayer, anteayer, antes de ayer)
        for k in (2, 1, 0):
            self._escucha_directa(uid, c1, dia_iso(k) + " 21:30:00", 420)

        # más escuchas de la otra canción, para que sea la más repetida
        for _ in range(4):
            base.insertar_evento_directo(c, c2, tipo="fin", segundos=200,
                                         duracion=240, porcentaje=1.0)

        estado, js = c.post("/api/musica/resumen-anual", {})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"], js)
        rec = js["resumen"].get("records")
        self.assertIsNotNone(rec, "el endpoint tiene que traer records")
        # la racha: hoy (por los eventos de API) más los tres días de atrás
        self.assertGreaterEqual(rec["racha_dias"], 3, rec)
        self.assertTrue(rec["racha_desde"], rec)
        # el día más musical, la hora sagrada y el día de la semana
        self.assertTrue(rec["dia_top"], rec)
        self.assertGreater(rec["dia_top_minutos"], 0, rec)
        self.assertGreaterEqual(rec["hora_top"], 0, rec)
        self.assertTrue(rec["dia_semana_top"], rec)
        # la canción más repetida y cuántas veces
        self.assertEqual(rec["cancion_mas_repetida"], "Racha B", rec)
        self.assertGreaterEqual(rec["cancion_mas_repetida_veces"], 4, rec)
        self.assertGreaterEqual(rec["dias_con_musica"], 1, rec)

    def test_records_sin_datos_no_revienta(self):
        """Con Memory vacía los records salen vacíos, no con error."""
        c = self._usuario()
        estado, js = c.post("/api/musica/resumen-anual", {})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"], js)
        rec = (js["resumen"].get("records") or {})
        self.assertEqual(rec.get("racha_dias", 0), 0, rec)
        self.assertEqual(rec.get("dia_top", ""), "", rec)


if __name__ == "__main__":
    unittest.main(verbosity=2)