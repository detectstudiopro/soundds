"""Propuestas personalizadas (bloque 6 de la misión del 26/11/2026).

SoundDS prepara listas para cada cuenta con sus datos reales; el administrador
las revisa, las edita y decide: aprobar (se crea la lista para esa persona y se
le avisa DENTRO de la aplicación, nunca por correo), descartar o programar.

Uso: python3 -m unittest tests.test_propuestas -v
"""

import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, "tests", "simulado"))

from tests.test_servidor import Cliente, ServidorDePrueba  # noqa: E402
import servidor  # noqa: E402

CLAVE = "Clave-De-Prueba-2026"


def _usuarios(datos, fichas):
    with open(os.path.join(datos, "usuarios.json"), "w", encoding="utf-8") as f:
        json.dump({"usuarios": fichas}, f, ensure_ascii=False, indent=1)


def _ficha(nombre, rol="pro", correo=None, **extra):
    sal = servidor._salt()
    f = {"id": "u_" + nombre, "usuario": nombre,
         "email": correo or (nombre + "@ejemplo.test"),
         "sal": sal, "hash": servidor.hash_clave(CLAVE, sal), "rol": rol,
         "estado": "activo", "creado": "2026-11-01 10:00:00",
         "modalidad": "pro",
         "pref": {"idioma": "es", "vista": "iconos", "tema": "oscuro"}}
    f.update(extra)
    return f


class PruebasPropuestas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.datos = tempfile.mkdtemp(prefix="soundds-props-")
        _usuarios(cls.datos, [
            _ficha("admin", rol="admin", correo="admin@ejemplo.test"),
            _ficha("didac", correo="didac@ejemplo.test"),
            _ficha("nadine", correo="nadine@ejemplo.test"),
        ])
        cls.srv = ServidorDePrueba(datos=cls.datos)
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        estado, _ = cls.admin.entrar("admin", CLAVE)
        assert estado == 200, "no se pudo entrar como admin"

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()
        shutil.rmtree(cls.datos, ignore_errors=True)

    # ---------------------------------------------------------- utilidades
    def _cancion(self, cid, titulo, artista="Artista de prueba"):
        """Una canción de la biblioteca (sin audio: solo su ficha)."""
        self.admin.post("/api/musica/evento", {"cancion": cid, "tipo": "inicio",
                                               "segundos": 1})
        with sqlite3.connect(os.path.join(self.datos, "soundds.db")) as con:
            con.execute(
                "INSERT OR REPLACE INTO canciones "
                "(id, titulo, artista, album, duracion, anadido) "
                "VALUES (?,?,?,?,?,?)",
                (cid, titulo, artista, "", 180.0,
                 "2026-11-20 10:00:00"))
        return cid

    def _escucha(self, uid, cid, minutos):
        """Deja constancia de UNA escucha real de esa cuenta.

        Los eventos se mandan con la sesión de la persona: si no, la
        reproducción quedaría a nombre de quien la ha mandado."""
        c = Cliente(self.puerto)
        estado, _ = c.entrar(uid.replace("u_", ""), CLAVE)
        assert estado == 200, "no se pudo entrar como %s" % uid
        c.post("/api/musica/evento",
               {"cancion": cid, "tipo": "inicio", "segundos": int(minutos * 60)})
        c.post("/api/musica/evento",
               {"cancion": cid, "tipo": "fin", "segundos": int(minutos * 60)})
        return c

    def _propuestas(self):
        estado, js = self.admin.post("/api/admin/propuestas", {})
        self.assertEqual(estado, 200, js)
        return js["propuestas"]

    # ------------------------------------------------------------------ 1
    def test_01_sin_datos_no_se_inventa_ninguna_propuesta(self):
        self.admin.post("/api/admin/propuestas-generar", {})
        self.assertEqual(self._propuestas(), [],
                         "sin escuchas reales no hay propuestas")

    # ------------------------------------------------------------------ 2
    def test_02_con_datos_se_preparan_propuestas(self):
        # tres canciones distintas escuchadas de verdad por didac
        for i, cid in enumerate(("c_a", "c_b", "c_c")):
            self._cancion(cid, "Cancion %d" % i, "Artista %d" % i)
            self._escucha("u_didac", cid, 3 + i)
        self.admin.post("/api/admin/propuestas-generar", {})
        props = self._propuestas()
        self.assertTrue(props, "con datos debería haber alguna propuesta")
        for p in props:
            self.assertEqual(p["usuario"], "didac")
            self.assertTrue(p["numero"] >= 1)

    # ------------------------------------------------------------------ 3
    def test_03_numeracion_correlativa_por_usuario(self):
        nums = sorted(p["numero"] for p in self._propuestas())
        self.assertEqual(nums, list(range(1, len(nums) + 1)),
                         "la numeración es correlativa desde 1 por cuenta")

    # ------------------------------------------------------------------ 4
    def test_04_solo_el_admin_las_ve(self):
        c = Cliente(self.puerto)
        estado, _ = c.entrar("nadine", CLAVE)
        self.assertEqual(estado, 200)
        estado, js = c.post("/api/admin/propuestas", {})
        self.assertEqual(estado, 403, js)

    # ------------------------------------------------------------------ 5
    def test_05_aprobar_crea_la_lista_y_avisa_en_la_app(self):
        props = self._propuestas()
        self.assertTrue(props)
        iid = props[0]["id"]
        estado, js = self.admin.post("/api/admin/propuesta-detalle", {"id": iid})
        canciones = js["propuesta"]["canciones"]
        self.assertTrue(canciones, "la propuesta trae canciones reales")
        # editar antes de aprobar
        estado, js2 = self.admin.post("/api/admin/propuesta-editar",
                                      {"id": iid, "titulo": "Tu mes, elegido"})
        self.assertTrue(js2.get("ok"), js2)
        # aprobar
        estado, js3 = self.admin.post("/api/admin/propuesta-estado",
                                      {"id": iid, "estado": "aprobada"})
        self.assertTrue(js3.get("ok"), js3)
        self.assertTrue(js3.get("lista"), "aprobar crea la lista")
        # la lista existe con las canciones y el título elegido
        c = Cliente(self.puerto)
        c.entrar("didac", CLAVE)
        estado, js4 = c.get("/api/listas")
        mias = [l for l in js4["listas"] if l["id"] == js3["lista"]]
        self.assertEqual(len(mias), 1)
        self.assertEqual(mias[0]["nombre"], "Tu mes, elegido")
        # NADIE recibe correo: el aviso es interno
        with sqlite3.connect(os.path.join(self.datos, "soundds.db")) as con:
            avisos = con.execute("SELECT texto FROM avisos_usuario").fetchall()
        self.assertTrue(avisos, "se deja un aviso dentro de la app")
        self.assertIn("Tu mes, elegido", avisos[0][0])

    # ------------------------------------------------------------------ 6
    def test_06_descartar_no_crea_nada(self):
        props = [p for p in self._propuestas() if p["estado"] == "pendiente"]
        if not props:
            self.skipTest("no queda ninguna pendiente que descartar")
        iid = props[0]["id"]
        antes = len(self._propuestas())
        estado, js = self.admin.post("/api/admin/propuesta-estado",
                                     {"id": iid, "estado": "descartada"})
        self.assertTrue(js.get("ok"), js)
        self.assertEqual(len(self._propuestas()), antes, "descartar no la borra")
        with sqlite3.connect(os.path.join(self.datos, "soundds.db")) as con:
            fila = con.execute("SELECT estado FROM propuestas WHERE id=?",
                               (iid,)).fetchone()
        self.assertEqual(fila[0], "descartada")

    # ------------------------------------------------------------------ 7
    def test_07_no_se_resuelve_dos_veces(self):
        props = self._propuestas()
        resueltas = [p for p in props if p["estado"] != "pendiente"]
        if not resueltas:
            self.skipTest("no hay propuestas resueltas")
        estado, js = self.admin.post("/api/admin/propuesta-estado",
                                     {"id": resueltas[0]["id"],
                                      "estado": "aprobada"})
        self.assertFalse(js.get("ok"), "una propuesta resuelta no se reabre")

    # ------------------------------------------------------------------ 8
    def test_08_la_auditoria_deja_rastro(self):
        props = self._propuestas()
        self.assertTrue(props)
        self.admin.post("/api/admin/propuesta-detalle", {"id": props[0]["id"]})
        estado, js = self.admin.post("/api/admin/auditoria", {"limite": 30})
        acciones = [a["accion"] for a in js["sucesos"]]
        self.assertTrue(any(a.startswith("propuesta-") for a in acciones),
                        "las decisiones sobre propuestas quedan auditadas")


if __name__ == "__main__":
    unittest.main(verbosity=2)