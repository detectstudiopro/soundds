"""Pruebas del Bloque 3: hitos musicales y calendario musical (fase 2).

Se comprueba con datos reales en una base de datos temporal propia:

 * el calendario suma SOLO los eventos de la cuenta que se pregunta;
 * los hitos solo se afirman cuando hay datos que los respalden;
 * sin datos, se devuelve vacío y se dice (nunca se inventa un hito);
 * el año se puede acotar;
 * un usuario no ve los datos de otro (aislamiento estricto);
 * por HTTP hace falta sesión.

Uso: python3 -m unittest tests.test_hitos
"""

import os
import shutil
import sqlite3
import sys
import tempfile
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, "tests", "simulado"))

from motor.hitos import calendario, hitos                       # noqa: E402
from tests.test_servidor import Cliente, ServidorDePrueba      # noqa: E402
import servidor                                                 # noqa: E402


def _base_propia():
    """Base de datos temporal propia, con SU usuario y SUS eventos."""
    d = tempfile.mkdtemp(prefix="soundds-hitos-")
    os.environ["SOUNDDS_DATOS"] = d
    servidor.DATOS = d
    servidor._conn.c = sqlite3.connect(os.path.join(d, "soundds.db"))
    servidor._conn.c.row_factory = sqlite3.Row
    servidor._conn.c.executescript("""
    CREATE TABLE canciones (id TEXT PRIMARY KEY, titulo TEXT, artista TEXT,
      album TEXT, duracion REAL, archivo TEXT, portada TEXT, anadido TEXT);
    CREATE TABLE escucha_detalle (id INTEGER PRIMARY KEY AUTOINCREMENT,
      usuario_id TEXT, cancion_id TEXT, actividad TEXT, cuando TEXT,
      tipo TEXT, segundos REAL, duracion REAL, porcentaje REAL,
      inicio_en TEXT, fin_en TEXT, origen TEXT, dispositivo TEXT,
      session_id TEXT);
    """)
    canciones = [
        ("c1", "Uno", "Alfa", "Disco A", 200.0),
        ("c2", "Dos", "Alfa", "Disco A", 210.0),
        ("c3", "Tres", "Beta", "Único", 180.0),
    ]
    servidor._conn.c.executemany(
        "INSERT INTO canciones VALUES (?,?,?,?,?, '', '', '')", canciones)
    # Los eventos imitan lo que manda el navegador de verdad: `inicio` con la
    # posición de la que parte (0 al empezar) y un cierre con la posición
    # final. Contar los dos tal cual duplicaría el tiempo escuchado.
    # Usuario A: dos reproducciones el 04 y dos el 05 de 2026.
    eventos_a = [
        ("ua", "c1", "2026-03-04 10:00:00", "inicio", 0.0),
        ("ua", "c1", "2026-03-04 10:05:00", "fin", 200.0),
        ("ua", "c2", "2026-03-04 10:06:00", "inicio", 0.0),
        ("ua", "c2", "2026-03-04 10:10:00", "fin", 210.0),
        # c3 se repite y después termina: dos reproducciones, no cuatro.
        ("ua", "c3", "2026-03-05 09:00:00", "inicio", 0.0),
        ("ua", "c3", "2026-03-05 09:03:00", "repeticion", 180.0),
        ("ua", "c3", "2026-03-05 09:03:01", "inicio", 0.0),
        ("ua", "c3", "2026-03-05 09:06:00", "fin", 180.0),
        # un evento de otro año, para comprobar el filtro por año
        ("ua", "c1", "2025-03-04 10:00:00", "inicio", 0.0),
        ("ua", "c1", "2025-03-04 10:03:20", "fin", 200.0),
    ]
    # Usuario B: una escucha el mismo día. NO debe aparecer en las de A.
    eventos_b = [("ub", "c1", "2026-03-04 11:00:00", "inicio", 0.0)]
    servidor._conn.c.executemany(
        "INSERT INTO escucha_detalle (usuario_id, cancion_id, cuando, tipo,"
        " segundos) VALUES (?,?,?,?,?)", eventos_a + eventos_b)
    servidor._conn.c.commit()
    return d, "ua", "ub"


_ESTADO_ANTES = None        # estado de `servidor` antes de las pruebas


def _aislar():
    """Apunta `servidor` a la base temporal de estas pruebas y recuerda cómo
    estaba antes.

    Hace falta porque `_db` cachea la conexión en un `threading.local`: sin
    restaurarla, estas pruebas dejarían al resto de la suite leyendo una base
    desechable en vez de la suya."""
    global _ESTADO_ANTES
    antes = (servidor.DATOS, getattr(servidor._conn, "c", None),
             os.environ.get("SOUNDDS_DATOS"))
    d, ua, ub = _base_propia()
    _ESTADO_ANTES = (d,) + antes
    return d, ua, ub


def _restaurar():
    """Deshace `_aislar()` y borra la base temporal: una copia suelta en el
    disco no sirve para nada y este Mac va justo."""
    global _ESTADO_ANTES
    if not _ESTADO_ANTES:
        return
    d, datos, conexion, env = _ESTADO_ANTES
    _ESTADO_ANTES = None
    servidor.DATOS = datos
    if conexion is not None:
        servidor._conn.c = conexion
    elif hasattr(servidor._conn, "c"):
        del servidor._conn.c
    if env is None:
        os.environ.pop("SOUNDDS_DATOS", None)
    else:
        os.environ["SOUNDDS_DATOS"] = env
    shutil.rmtree(d, ignore_errors=True)


class PruebasCalendario(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d, cls.ua, cls.ub = _aislar()
        # staticmethod: si se asigna la función plana a la clase, Python la
        # convierte en método enlazado y le mete `self` delante, con lo que
        # _db recibiría tres argumentos en vez de dos.
        cls.db = staticmethod(servidor._db)

    @classmethod
    def tearDownClass(cls):
        _restaurar()

    def test_el_calendario_solo_cuenta_los_dias_con_eventos(self):
        c = calendario(self.db, self.ua, 2026)
        self.assertFalse(c["sin_datos"])
        self.assertEqual([d["fecha"] for d in c["dias"]],
                         ["2026-03-04", "2026-03-05"])
        # El 04: c1 (200 s) y c2 (210 s) terminaron de sonar = 6,8 minutos.
        # Los `inicio` no suman, que es justo lo que evita contar dos veces.
        self.assertEqual(c["dias"][0]["minutos"], round((200 + 210) / 60.0, 1))
        self.assertEqual(c["dias"][0]["eventos"], 2)
        self.assertEqual(c["dias"][1]["eventos"], 2)

    def test_el_dia_de_mas_musica_es_el_que_mas_minutos_tiene(self):
        c = calendario(self.db, self.ua, 2026)
        # No se comprueba una fecha concreta sino la propiedad: el primer
        # día de la lista de máximos es el que más minutos acumula.
        mejor = max(c["dias"], key=lambda d: d["minutos"])
        self.assertEqual(c["dias_top"][0]["fecha"], mejor["fecha"])

    def test_reanudar_no_cuenta_dos_veces_el_mismo_tramo(self):
        # c1 empezó en 0 y sonó 200 s: si se sumara el `inicio` y el `fin`
        # saldrían 400 s de una canción de 200. Es el fallo de «seguir
        # escuchando», que reanuda a mitad y manda la posición de partida.
        c = calendario(self.db, self.ua, 2026)
        dia = [d for d in c["dias"] if d["fecha"] == "2026-03-04"][0]
        self.assertEqual(dia["minutos"], round((200 + 210) / 60.0, 1))

    def test_por_ano_no_se_cuelan_otros_anos(self):
        c = calendario(self.db, self.ua, 2025)
        self.assertEqual([d["fecha"] for d in c["dias"]], ["2025-03-04"])
        self.assertEqual(c["total_minutos"], round(200 / 60.0, 1))

    def test_las_horas_se_agrupan_por_hora_del_dia(self):
        c = calendario(self.db, self.ua, 2026)
        horas = {h["hora"]: h["eventos"] for h in c["horas"]}
        self.assertEqual(horas.get(10), 2)     # c1 y c2 terminaron a las 10
        self.assertEqual(horas.get(9), 2)      # las dos de c3, a las 9

    def test_usuario_sin_eventos_devuelve_vacio(self):
        c = calendario(self.db, "nadie", 2026)
        self.assertTrue(c["sin_datos"])
        self.assertEqual(c["dias"], [])
        self.assertEqual(c["dias_top"], [])


class PruebasHitos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d, cls.ua, cls.ub = _aislar()
        # staticmethod: si se asigna la función plana a la clase, Python la
        # convierte en método enlazado y le mete `self` delante, con lo que
        # _db recibiría tres argumentos en vez de dos.
        cls.db = staticmethod(servidor._db)

    @classmethod
    def tearDownClass(cls):
        _restaurar()

    def test_sin_datos_no_se_inventa_ningun_hito(self):
        h = hitos(self.db, "nadie", 2026)
        self.assertTrue(h["sin_datos"])
        self.assertEqual(h["hitos"], [])
        self.assertEqual(h["eventos_mirados"], 0)

    def test_con_datos_los_hitos_son_los_que_se_pueden_afirmar(self):
        h = hitos(self.db, self.ua, 2026)
        self.assertFalse(h["sin_datos"])
        tipos = [x["tipo"] for x in h["hitos"]]
        # La primera canción, la más repetida, el artista fiel y el día.
        self.assertIn("primera_cancion", tipos)
        self.assertIn("cancion_repetida", tipos)
        self.assertIn("artista_fiel", tipos)
        self.assertIn("dia_entero", tipos)

    def test_la_primera_cancion_es_la_de_la_fecha_mas_antigua(self):
        h = hitos(self.db, self.ua, 2026)
        primero = [x for x in h["hitos"] if x["tipo"] == "primera_cancion"][0]
        self.assertEqual(primero["cuando"], "2026-03-04")
        self.assertEqual(primero["titulo"], "Uno")
        self.assertEqual(primero["artista"], "Alfa")

    def test_la_cancion_mas_repetida_lleva_su_recuento(self):
        h = hitos(self.db, self.ua, 2026)
        repe = [x for x in h["hitos"] if x["tipo"] == "cancion_repetida"][0]
        # c3 terminó de sonar dos veces (una repetición y un fin): dos, no
        # cuatro, que cuatro serían los eventos crudos con su `inicio`.
        self.assertEqual(repe["huella"]["veces"], 2)
        self.assertEqual(repe["titulo"], "Tres")

    def test_el_artista_fiel_es_el_de_mas_escuchas(self):
        h = hitos(self.db, self.ua, 2026)
        artista = [x for x in h["hitos"] if x["tipo"] == "artista_fiel"][0]
        # Alfa y Beta empatan a dos escuchas; gana Alfa por tener dos
        # canciones distintas oídas frente a una de Beta.
        self.assertEqual(artista["titulo"], "Alfa")
        self.assertEqual(artista["huella"]["canciones_distintas"], 2)

    def test_el_dia_entero_solo_si_pasa_de_cinco_minutos(self):
        h = hitos(self.db, self.ua, 2026)
        dia = [x for x in h["hitos"] if x["tipo"] == "dia_entero"][0]
        # Apunta al día con más minutos y solo si supera el umbral.
        c = calendario(self.db, self.ua, 2026)
        mejor = max(c["dias"], key=lambda d: d["minutos"])
        self.assertEqual(dia["cuando"], mejor["fecha"])
        self.assertGreaterEqual(dia["huella"]["minutos"], 5)

    def test_por_ano_los_hitos_no_arrastran_otros_anos(self):
        h = hitos(self.db, self.ua, 2025)
        # En 2025 solo hay UNA escucha de 200 s (3,3 minutos): no demuestra
        # ni repetición, ni artista fiel, ni un día entero de música.
        tipos = [x["tipo"] for x in h["hitos"]]
        self.assertIn("primera_cancion", tipos)
        self.assertNotIn("cancion_repetida", tipos)
        self.assertNotIn("artista_fiel", tipos)
        self.assertNotIn("dia_entero", tipos)

    def test_aislamiento_los_eventos_de_b_no_aparecen_en_a(self):
        h = hitos(self.db, self.ua, 2026)
        c = calendario(self.db, self.ua, 2026)
        # Las 4 reproducciones terminadas de A en 2026 (B no se cuela).
        self.assertEqual(h["eventos_mirados"], 4)
        self.assertEqual(sum(d["eventos"] for d in c["dias"]), 4)


class PruebasEndpoints(unittest.TestCase):
    """Los mismos cálculos, por HTTP y con sesión de verdad."""

    n = 0                     # contador de usuarios, compartido por la clase

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        assert cls.admin.entrar("admin", cls.srv.clave_admin)[0] == 200

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def _usuario(self):
        PruebasEndpoints.n += 1
        nom = "hi%d_%d" % (os.getpid(), PruebasEndpoints.n)
        estado, _ = self.admin.post("/api/admin/crear-usuario",
                                    {"usuario": nom, "rol": "pro",
                                     "clave": "clave-larga-1"})
        assert estado == 200
        c = Cliente(self.puerto)
        assert c.entrar(nom, "clave-larga-1")[0] == 200
        return nom, c

    def test_hitos_sin_sesion_no_se_ven(self):
        anon = Cliente(self.puerto)
        self.assertEqual(anon.get("/api/experience/hitos")[0], 401)
        self.assertEqual(anon.get("/api/experience/calendario")[0], 401)

    def test_hitos_de_cuenta_sin_historial_devuelve_vacio(self):
        nom, c = self._usuario()
        estado, js = c.get("/api/experience/hitos")
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["sin_datos"])
        self.assertEqual(js["hitos"], [])

    def test_calendario_de_cuenta_sin_historial_devuelve_vacio(self):
        nom, c = self._usuario()
        estado, js = c.get("/api/experience/calendario")
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["calendario"]["sin_datos"])
        self.assertEqual(js["calendario"]["dias"], [])

    def test_un_ano_raro_no_rompe_nada(self):
        nom, c = self._usuario()
        estado, js = c.get("/api/experience/hitos?anio=1999")
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["sin_datos"])
        estado, js = c.get("/api/experience/calendario?anio=1999")
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["calendario"]["sin_datos"])


if __name__ == "__main__":
    unittest.main()