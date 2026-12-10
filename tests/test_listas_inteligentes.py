"""Pruebas de las LISTAS INTELIGENTES que se actualizan solas (servidor real).

Lo que pidió Albert (04/12/2026): «listas inteligentes que se actualicen
solas… esta tb YA». Antes la lista se creaba una vez y ya no se movía nunca.

Ahora:
  · la lista guarda su CRITERIO (lo que más escucho, favoritas…);
  · al abrirla, si ha pasado el tiempo, se recalcula SOLA y en silencio;
  · hay un botón («Actualizar ahora») que la recalcula YA;
  · si el criterio deja de devolver canciones, la lista NO se vacía.

Uso: python3 -m unittest tests.test_listas_inteligentes
"""

import os
import sqlite3
import sys
import time
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from tests.test_servidor import Cliente, ServidorDePrueba  # noqa: E402


class PruebasListasInteligentes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba(env_extra={"SOUNDDS_MB_APAGADO": "1"})
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        estado, js = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert estado == 200, "no se pudo entrar como admin"
        cls.uid = js["id"]
        cls._preparar()

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    @classmethod
    def _bd(cls):
        return os.path.join(cls.srv.datos, "soundds.db")

    @classmethod
    def _preparar(cls):
        """Dos canciones en la biblioteca y una favorita: sin datos no hay
        criterio que pueda cumplirse."""
        con = sqlite3.connect(cls._bd())
        con.executemany("INSERT OR REPLACE INTO canciones "
                        "(id, titulo, artista, album, duracion, anadido, "
                        "usuario_id) VALUES (?,?,?,?,?,?,?)",
                        [("s1", "Una", "Alfa", "", 200.0,
                          "2026-12-01 00:00:00", cls.uid),
                         ("s2", "Dos", "Beta", "", 210.0,
                          "2026-12-02 00:00:00", cls.uid)])
        con.execute("INSERT OR REPLACE INTO favoritos VALUES (?,?,?)",
                    (cls.uid, "s1", "2026-12-02 00:00:00"))
        con.commit()
        con.close()

    def test_la_lista_guarda_su_regla(self):
        _, r = self.admin.post("/api/lista-inteligente",
                               {"criterio": "favoritas",
                                "nombre": "Mis favoritas de hoy"})
        self.assertTrue(r.get("ok"), r)
        lid = r["lista"]["id"]
        # la regla queda guardada en la propia lista
        con = sqlite3.connect(self._bd())
        fila = con.execute("SELECT regla, regla_limite, refrescada "
                           "FROM listas WHERE id=?", (lid,)).fetchone()
        con.close()
        self.assertEqual(fila[0], "favoritas")
        self.assertTrue(fila[2], "la lista nace con fecha de refresco")

    def test_abrir_una_lista_inteligente_devuelve_su_regla(self):
        _, r = self.admin.post("/api/lista-inteligente",
                               {"criterio": "favoritas",
                                "nombre": "Favoritas otra vez"})
        lid = r["lista"]["id"]
        _, d = self.admin.get("/api/lista?id=" + lid)
        self.assertTrue(d.get("ok"), d)
        self.assertEqual(d["lista"].get("regla"), "favoritas")
        # recién refrescada: no se vuelve a tocar
        self.assertFalse(d.get("refrescada"), "no debe recalcularse al nacer")

    def test_se_refresca_sola_cuando_toca(self):
        _, r = self.admin.post("/api/lista-inteligente",
                               {"criterio": "favoritas",
                                "nombre": "Favoritas viejas"})
        lid = r["lista"]["id"]
        # se hace pasar por vieja: 8 horas atrás (el límite son 6)
        con = sqlite3.connect(self._bd())
        con.execute("UPDATE listas SET refrescada=? WHERE id=?",
                    (time.strftime("%Y-%m-%d %H:%M:%S",
                                   time.localtime(time.time() - 8 * 3600)), lid))
        con.commit()
        con.close()
        _, d = self.admin.get("/api/lista?id=" + lid)
        self.assertTrue(d.get("ok"), d)
        self.assertTrue(d.get("refrescada"),
                        "abrir una lista vieja debe refrescarla")

    def test_el_boton_actualizar_recalcula_ya(self):
        _, r = self.admin.post("/api/lista-inteligente",
                               {"criterio": "favoritas",
                                "nombre": "Actualizame"})
        lid = r["lista"]["id"]
        _, d = self.admin.post("/api/lista-refrescar", {"lista": lid})
        self.assertTrue(d.get("ok"), d)
        self.assertIn("canciones", d)
        # una lista normal no se puede «actualizar»: es otra cosa
        _, r2 = self.admin.post("/api/listas",
                                {"nombre": "Lista normal de siempre"})
        _, d2 = self.admin.post("/api/lista-refrescar",
                                {"lista": r2["lista"]["id"]})
        self.assertFalse(d2.get("ok"), d2)
        self.assertIn("no se actualiza sola", d2.get("error", ""))


if __name__ == "__main__":
    unittest.main(verbosity=2)