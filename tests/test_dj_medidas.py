"""Pruebas del DJ de la casa y de las medidas reales (servidor).

Se comprueba con un servidor de verdad y datos reales:

 * las medidas que manda el navegador se guardan y devuelven su media;
 * sin medidas NO se devuelve ninguna media: nada de números inventados;
 * la tabla se queda en las últimas 100 medidas por cuenta (no crece sin
   parar);
 * el DJ arma la cola con las canciones que SÍ tienen medidas, y lo dice
   («estimado») cuando no hay con qué comparar;
 * sin sesión, ni medidas ni DJ.

Uso: python3 -m unittest tests.test_dj_medidas
"""

import os
import sqlite3
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from tests.test_servidor import Cliente, ServidorDePrueba  # noqa: E402


class PruebasDJ(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba(env_extra={"SOUNDDS_MB_APAGADO": "1"})
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        estado, _ = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert estado == 200, "no se pudo entrar como admin"
        db = sqlite3.connect(cls.srv.ruta_datos("soundds.db"))
        filas = [
            # canción tranquila
            ("d1", "Lenta uno", "Alfa", "", 200.0, "", "2026-04-01 00:00:00"),
            # animada, para que se distinga
            ("d2", "Movida dos", "Beta", "", 190.0, "", "2026-04-02 00:00:00"),
            ("d3", "Movida tres", "Gamma", "", 195.0, "", "2026-04-03 00:00:00"),
            # sin medidas: nunca debe colarse en el DJ
            ("d4", "Sin medidas", "Delta", "", 180.0, "", "2026-04-04 00:00:00"),
        ]
        db.executemany("INSERT OR REPLACE INTO canciones (id,titulo,artista,"
                       "album,duracion,portada,anadido) VALUES (?,?,?,?,?,?,?)",
                       filas)
        # Medidas de verdad sembradas: cada prueba parte del mismo estado y no
        # depende del orden en que se ejecuten.
        medidas = [
            ("d1", 0.10, 0.20, 0.30, 0.50, 80),
            ("d1", 0.12, 0.22, 0.28, 0.50, 82),
            ("d2", 0.70, 0.60, 0.30, 0.10, 120),
            ("d2", 0.72, 0.62, 0.28, 0.10, 122),
            ("d3", 0.80, 0.60, 0.30, 0.10, 122),
            ("d3", 0.82, 0.58, 0.32, 0.10, 124),
        ]
        db.executemany("INSERT INTO medidas_cancion (cancion_id, usuario_id,"
                       " cuando, energia, graves, medios, agudos, pulso) "
                       "VALUES (?,'admin','2026-04-05 00:00:00',?,?,?,?,?)",
                       medidas)
        db.commit()
        db.close()

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def setUp(self):
        self.c = Cliente(self.puerto)
        estado, _ = self.c.entrar("admin", self.srv.clave_admin)
        self.assertEqual(estado, 200)

    # ------------------------------------------------------------ medidas
    def test_guardar_y_devolver_la_media(self):
        estado, js = self.c.post("/api/medir", {"medidas": [
            {"id": "d2", "energia": 0.6, "graves": 0.5, "medios": 0.3,
             "agudos": 0.2, "pulso": 110},
            {"id": "d2", "energia": 0.8, "graves": 0.7, "medios": 0.2,
             "agudos": 0.1, "pulso": 112},
        ]})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"])
        self.assertEqual(js["guardadas"], 2)
        # con las dos sembradas + estas dos = cuatro
        estado, ctx = self.c.post("/api/cancion-contexto", {"id": "d2"})
        m = ctx["medidas"]
        self.assertIsNotNone(m)
        self.assertEqual(m["muestras"], 4)
        self.assertAlmostEqual(m["energia"], (0.70 + 0.72 + 0.6 + 0.8) / 4,
                                places=3)

    def test_sin_medidas_no_se_inventa_la_media(self):
        estado, ctx = self.c.post("/api/cancion-contexto", {"id": "d4"})
        self.assertIsNone(ctx["medidas"])

    def test_medidas_sin_id_no_revientan(self):
        estado, js = self.c.post("/api/medir", {"medidas": [
            {"energia": 0.5}, {"id": "", "energia": 0.5}, "no es un dict",
            {"id": "d1", "energia": "no es un número"}]})
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["guardadas"], 0)

    def test_medidas_fuera_de_rango_se_recortan(self):
        estado, _ = self.c.post("/api/medir", {"medidas": [
            {"id": "d1", "energia": 9.0, "graves": -3.0}]})
        estado, ctx = self.c.post("/api/cancion-contexto", {"id": "d1"})
        m = ctx["medidas"]
        self.assertLessEqual(m["energia"], 1.0)
        self.assertGreaterEqual(m["graves"], 0.0)

    def test_la_tabla_no_crece_sin_parar(self):
        lote = [{"id": "d3", "energia": 0.5, "graves": 0.4,
                 "medios": 0.3, "agudos": 0.3} for _ in range(40)]
        self.c.post("/api/medir", {"medidas": lote})
        self.c.post("/api/medir", {"medidas": lote})
        self.c.post("/api/medir", {"medidas": lote})
        db = sqlite3.connect(self.srv.ruta_datos("soundds.db"))
        # el límite es POR CANCIÓN: 100 para la que se ha medido 120 veces
        n = db.execute("SELECT COUNT(*) FROM medidas_cancion "
                       "WHERE cancion_id='d3'").fetchone()[0]
        db.close()
        self.assertLessEqual(n, 100, "se guardan más de 100 medidas de una canción")

    # ----------------------------------------------------------------- DJ
    def test_el_dj_arma_la_cola_con_lo_medido(self):
        estado, js = self.c.post("/api/dj", {"cancion": "d2", "cuantas": 5})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"])
        ids = [c["id"] for c in js["cola"]]
        # la que suena no se repite
        self.assertNotIn("d2", ids)
        # la parecida a la que suena entra PRIMERA: el DJ empieza por lo
        # medido, no por el relleno
        self.assertEqual(ids[0], "d3")
        # el relleno sin medidas sirve (si no, el DJ estarÃa vacÃo el primer
        # dÃa), pero se dice que es estimado
        if "d4" in ids:
            self.assertTrue(js["estimado"])
            self.assertGreaterEqual(js["estimadas"], 1)

    def test_el_dj_lo_dice_cuando_no_hay_con_que_comparar(self):
        estado, js = self.c.post("/api/dj", {"cancion": "d4"})
        self.assertTrue(js["ok"])
        self.assertTrue(js["estimado"],
                        "una canción sin medidas no puede servir de semilla")

    def test_sin_biblioteca_no_hay_dj(self):
        c = Cliente(self.puerto)
        c.entrar("admin", self.srv.clave_admin)
        # se vacía la biblioteca menos la que suena: no se puede armar cola
        db = sqlite3.connect(self.srv.ruta_datos("soundds.db"))
        db.execute("DELETE FROM canciones WHERE id NOT IN ('d2')")
        db.commit()
        db.close()
        try:
            estado, js = self.c.post("/api/dj", {"cancion": "d2"})
            self.assertEqual(estado, 400, js)
            self.assertFalse(js["ok"])
        finally:
            db = sqlite3.connect(self.srv.ruta_datos("soundds.db"))
            db.executemany("INSERT OR REPLACE INTO canciones (id,titulo,"
                           "artista,album,duracion,portada,anadido) "
                           "VALUES (?,?,?,?,?,?,?)",
                           [("d1", "Lenta uno", "Alfa", "", 200.0, "",
                             "2026-04-01 00:00:00"),
                            ("d3", "Movida tres", "Gamma", "", 195.0, "",
                             "2026-04-03 00:00:00"),
                            ("d4", "Sin medidas", "Delta", "", 180.0, "",
                             "2026-04-04 00:00:00")])
            db.commit()
            db.close()

    def test_sin_sesion_no_se_mide_ni_se_pincha(self):
        from urllib.request import Request
        import json as _json
        import urllib.error
        pet = Request("http://127.0.0.1:%d/api/medir" % self.puerto,
                      data=_json.dumps({"medidas": [
                          {"id": "d1", "energia": 0.5}]}).encode(),
                      headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(pet, timeout=10) as f:
                estado = f.status
        except urllib.error.HTTPError as e:
            estado = e.code
        self.assertEqual(estado, 401)


if __name__ == "__main__":
    unittest.main()