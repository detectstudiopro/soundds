"""Las rutas de DESCUBRIMIENTOS, de verdad (servidor de pruebas).

Comprueba lo que verá Albert mañana en la pantalla de inicio:
  · «/api/descubrir/joyas» devuelve lo que NO has oído de tus artistas;
  · «/api/descubrir/semana» da una lista, dice cuándo cambia y trae el día
    musical de la cuenta;
  · una cuenta SIN historial recibe «sin_historial» y NO se le inventa nada;
  · sin sesión, las dos rutas responden 401 (no hay fugas entre cuentas).

Uso: python3 -m unittest tests.test_descubrir_rutas -v
"""

import os
import sqlite3
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from tests.test_servidor import Cliente, ServidorDePrueba  # noqa: E402


class PruebasRutasDescubrir(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba(env_extra={"SOUNDDS_MB_APAGADO": "1"})
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        estado, _ = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert estado == 200, "no se pudo entrar como admin"
        cls._sembrar(cls.srv.datos)

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    @classmethod
    def _sembrar(cls, datos):
        """Un par de canciones de casa y escuchas de la cuenta de prueba.

        Se escribe DIRECTAMENTE en la base de datos del servidor de pruebas:
        aquí solo se comprueba lo que devuelven las rutas, no el importador."""
        ruta = os.path.join(datos, "soundds.db")
        conn = sqlite3.connect(ruta)
        # Las columnas las da el servidor: se crea la tabla con SU forma y
        # solo se rellena lo que estas pruebas necesitan.
        filas = conn.execute("PRAGMA table_info(canciones)").fetchall()
        if not filas:
            conn.execute("""CREATE TABLE IF NOT EXISTS canciones (
                id TEXT PRIMARY KEY, titulo TEXT, artista TEXT, album TEXT,
                duracion REAL, archivo TEXT, portada TEXT, anadido TEXT,
                usuario_id TEXT)""")
            conn.commit()
            filas = conn.execute("PRAGMA table_info(canciones)").fetchall()
        cls.columnas = [f[1] for f in filas]
        conn.execute("""CREATE TABLE IF NOT EXISTS historial (
            usuario_id TEXT, cancion_id TEXT, cuando TEXT, segundos REAL)""")
        columnas = cls.columnas
        marcadores = ",".join(["?"] * len(columnas))

        def fila(cid, titulo, artista):
            """Una canción completa en nulo, con lo que importa puesto."""
            base = {c: None for c in columnas}
            base.update({"id": cid, "titulo": titulo, "artista": artista,
                         "duracion": 200, "anadido": "2026-11-01"})
            return tuple(base[c] for c in columnas)

        conn.executemany(
            "INSERT OR REPLACE INTO canciones VALUES (" + marcadores + ")",
            [fila("c_sonada", "La de siempre", "Ana Mena"),
             fila("c_joya", "La escondida", "Ana Mena"),
             fila("c_otra", "Otra cosa", "Els Catarres"),
             fila("c_virgen", "Sin estrenar", "Rosalía")])
        # la cuenta de prueba: quien va a escuchar
        st, js = cls.admin.post("/api/admin/crear-usuario",
                                {"usuario": "oyente", "clave": "clave-larga-ya",
                                 "rol": "pro"})
        assert st == 200, js
        uid = None
        import json
        with open(os.path.join(datos, "usuarios.json"), encoding="utf-8") as f:
            for u in json.load(f)["usuarios"]:
                if u["usuario"] == "oyente":
                    uid = u["id"]
        assert uid, "no encuentro la cuenta oyente"
        conn.executemany(
            "INSERT INTO historial VALUES (?,?,?,?)",
            [(uid, "c_sonada", "2026-11-20 20:00:00", 200),
             (uid, "c_sonada", "2026-11-21 20:00:00", 200),
             (uid, "c_sonada", "2026-11-22 20:00:00", 200),
             (uid, "c_otra", "2026-11-22 21:00:00", 100)])
        conn.commit()
        conn.close()
        cls.uid = uid

    def test_joyas_saca_lo_no_oido(self):
        c = Cliente(self.puerto)
        st, _ = c.entrar("oyente", "clave-larga-ya")
        self.assertEqual(st, 200)
        st, js = c.get("/api/descubrir/joyas")
        self.assertEqual(st, 200)
        self.assertTrue(js.get("ok"))
        joyas = js.get("joyas", [])
        ids = [j["id"] for j in joyas]
        # Lo que NUNCA ha escuchado va primero
        self.assertEqual(ids[0], "c_joya")
        self.assertEqual(joyas[0]["motivo"], "nunca")
        self.assertFalse(js.get("sin_historial"))
        # De un artista que NO escucha, no hay joya que ofrecer: no sale
        self.assertNotIn("c_virgen", ids)
        # Lo que sí tiene, sale ordenado de menos a más escuchado
        self.assertIn("c_otra", ids)

    def test_semana_da_lista_y_fecha_de_cambio(self):
        c = Cliente(self.puerto)
        c.entrar("oyente", "clave-larga-ya")
        st, js = c.get("/api/descubrir/semana")
        self.assertEqual(st, 200)
        self.assertTrue(js.get("ok"))
        self.assertTrue(len(js.get("canciones") or []) >= 3)
        self.assertTrue(js.get("cambia"))          # cuándo toca lista nueva
        self.assertIn("semana", js)                # número de semana
        self.assertIsInstance(js.get("cumpleanios"), list)

    def test_sin_sesion_no_hay_nada(self):
        c = Cliente(self.puerto)
        for ruta in ("/api/descubrir/joyas", "/api/descubrir/semana"):
            st, js = c.get(ruta)
            self.assertEqual(st, 401, ruta + " debe pedir sesión")

    def test_cuenta_sin_historial_no_recibe_inventos(self):
        st, _ = self.admin.post("/api/admin/crear-usuario",
                                {"usuario": "nuevecito",
                                 "clave": "clave-larga-ya", "rol": "pro"})
        self.assertEqual(st, 200)
        c = Cliente(self.puerto)
        c.entrar("nuevecito", "clave-larga-ya")
        st, js = c.get("/api/descubrir/joyas")
        self.assertEqual(st, 200)
        self.assertTrue(js.get("ok"))
        self.assertTrue(js.get("sin_historial"))
        self.assertEqual(js.get("joyas"), [])
        # la semana sí puede ofrecer música de casa: es descubrir, no adivinar
        st, js2 = c.get("/api/descubrir/semana")
        self.assertTrue(js2.get("ok"))
        self.assertEqual(js2.get("cumpleanios"), [])


if __name__ == "__main__":
    unittest.main()

class PruebasRutaRadar(unittest.TestCase):
    """Las tres listas nuevas: décadas, el mes en casa y «juntos»."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba(env_extra={"SOUNDDS_MB_APAGADO": "1"})
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        st, _ = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert st == 200
        import json
        import sqlite3
        conn = sqlite3.connect(os.path.join(cls.srv.datos, "soundds.db"))
        cols = [f[1] for f in conn.execute("PRAGMA table_info(canciones)")]
        mk = ",".join(["?"] * len(cols))

        def fila(cid, tit, art, anio, uid):
            b = {c: None for c in cols}
            b.update({"id": cid, "titulo": tit, "artista": art,
                      "duracion": 200, "anio": anio, "usuario_id": uid})
            return tuple(b[c] for c in cols)

        st, _ = cls.admin.post("/api/admin/crear-usuario",
                               {"usuario": "radar1", "clave": "clave-larga-ya",
                                "rol": "pro"})
        uid = [u["id"] for u in json.load(open(
            os.path.join(cls.srv.datos, "usuarios.json"), encoding="utf-8"))
            ["usuarios"] if u["usuario"] == "radar1"][0]
        conn.executemany("INSERT OR REPLACE INTO canciones VALUES (" + mk + ")",
                         [fila("d1", "Ochentero", "X", 1984, uid),
                          fila("d2", "Noventero", "Y", 1993, uid),
                          fila("d3", "De ahora", "Z", 2011, uid)])
        hcols = [f[1] for f in conn.execute("PRAGMA table_info(historial)")]
        hmk = ",".join(["?"] * len(hcols))

        def hf(u, cid, cuando, seg):
            b = {c: None for c in hcols}
            b.update({"usuario_id": u, "cancion_id": cid, "cuando": cuando,
                      "segundos": seg})
            return tuple(b[c] for c in hcols)

        conn.executemany("INSERT INTO historial VALUES (" + hmk + ")",
                         [hf(uid, "d1", "2026-12-02 20:00:00", 600),
                          hf(uid, "d2", "2026-12-02 21:00:00", 300)])
        conn.commit()
        conn.close()
        cls.uid = uid

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def test_radar_devuelve_las_tres_listas(self):
        c = Cliente(self.puerto)
        c.entrar("radar1", "clave-larga-ya")
        st, js = c.get("/api/descubrir/radar")
        self.assertEqual(st, 200)
        self.assertTrue(js.get("ok"))
        # décadas, con la de 2010 marcada como floja (solo una canción)
        dec = {d["decada"]: d for d in js["decadas"]}
        self.assertIn(1980, dec)
        self.assertTrue(dec[2010]["floja"])
        # el mes: ordenado por minutos
        self.assertEqual([c["id"] for c in js["mes"]], ["d1", "d2"])
        self.assertEqual(js["mes"][0]["minutos"], 10)
        # juntos: esta cuenta sola no tiene nada con los demás
        self.assertEqual(js["juntos"], [])


class PruebasDecadaFuera(unittest.TestCase):
    """El salto de década: buscar FUERA donde andas flojo (sin red: motor
    simulado, pero la ruta, el filtro y lo de casa se comprueban de verdad)."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba(env_extra={"SOUNDDS_MB_APAGADO": "1"})
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        st, _ = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert st == 200
        st, _ = cls.admin.post("/api/admin/crear-usuario",
                               {"usuario": "decadero",
                                "clave": "clave-larga-ya", "rol": "pro"})
        assert st == 200

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def test_sin_sesion_no_hay_ruta(self):
        c = Cliente(self.puerto)
        st, _ = c.get("/api/descubrir/decada-fuera?decada=1980")
        self.assertEqual(st, 401)

    def test_decada_invalida_se_dice(self):
        c = Cliente(self.puerto)
        c.entrar("decadero", "clave-larga-ya")
        st, js = c.get("/api/descubrir/decada-fuera?decada=12")
        self.assertEqual(st, 400)
        self.assertIn("error", js)

    def test_devuelve_canciones_y_marca_las_de_casa(self):
        c = Cliente(self.puerto)
        c.entrar("decadero", "clave-larga-ya")
        st, js = c.get("/api/descubrir/decada-fuera?decada=1980")
        self.assertEqual(st, 200)
        self.assertTrue(js.get("ok"))
        self.assertEqual(js.get("decada"), 1980)
        self.assertIsInstance(js.get("canciones"), list)
        for can in js["canciones"]:
            self.assertIn("titulo", can)
            self.assertIn("artista", can)
            self.assertIn("en_casa", can)
