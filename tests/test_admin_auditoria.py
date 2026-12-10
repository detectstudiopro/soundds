"""Auditoría de la administración (punto 4.5 del encargo del 26/11/2026).

Cada vez que un administrador abre la ficha de una cuenta, la bloquea, la
activa, le cambia el rol o la modalidad, le amplía la prueba o le restablece
la clave, queda registrado QUIÉN lo hizo y SOBRE QUIÉN, con fecha y detalle.
Sin contraseñas ni hashes en el registro.

Uso: python3 -m unittest tests.test_admin_auditoria -v
"""

import json
import os
import shutil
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
    f = {"id": "u_" + nombre, "usuario": nombre, "email": correo or (nombre + "@ejemplo.test"),
         "sal": sal, "hash": servidor.hash_clave(CLAVE, sal), "rol": rol,
         "estado": "activo", "creado": "2026-11-01 10:00:00",
         "modalidad": "free" if rol == "free" else "pro",
         "pref": {"idioma": "es", "vista": "iconos", "tema": "oscuro"}}
    f.update(extra)
    return f


class PruebasAuditoria(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.datos = tempfile.mkdtemp(prefix="soundds-audit-")
        _usuarios(cls.datos, [
            _ficha("admin", rol="admin", correo="admin@ejemplo.test"),
            _ficha("didac", correo="didac@ejemplo.test"),
            _ficha("nadine", rol="free", correo="nadine@ejemplo.test",
                   prueba_vence="2026-12-31 10:00:00",
                   prueba_inicio="2026-11-01 10:00:00"),
            _ficha("gorka", correo="gorka@ejemplo.test"),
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

    def _leer(self):
        ruta = os.path.join(self.datos, "auditoria.log")
        if not os.path.exists(ruta):
            return []
        with open(ruta, encoding="utf-8") as f:
            return [json.loads(l) for l in f.read().splitlines() if l.strip()]

    def _ultimo(self, accion):
        for a in reversed(self._leer()):
            if a["accion"] == accion:
                return a
        return None

    # --------- cada acción deja rastro con QUIÉN y SOBRE QUIÉN ---------
    def test_01_abrir_una_ficha_queda_registrada(self):
        self.admin.post("/api/admin/ficha-usuario", {"usuario": "didac"})
        a = self._ultimo("ficha-vista")
        self.assertIsNotNone(a, "abrir la ficha no se registró")
        self.assertEqual(a["admin"], "admin")
        self.assertEqual(a["objetivo"], "didac")
        self.assertTrue(a.get("cuando"))
        self.assertIn("detalle", a)

    def test_02_bloquear_y_activar_quedan_registradas(self):
        self.admin.post("/api/admin/usuario-estado", {"usuario": "gorka"})
        self.admin.post("/api/admin/usuario-estado", {"usuario": "gorka"})
        b = self._ultimo("usuario-bloqueado")
        c = self._ultimo("usuario-activo")
        self.assertEqual(b["objetivo"], "gorka")
        self.assertEqual(b["admin"], "admin")
        self.assertEqual(c["objetivo"], "gorka")

    def test_03_cambiar_rol_y_modalidad_se_registra(self):
        self.admin.post("/api/admin/usuario-editar",
                        {"usuario": "didac", "rol": "pro", "modalidad": "free"})
        a = self._ultimo("usuario-editado")
        self.assertIn("modalidad=free", a["detalle"])
        self.assertEqual(a["objetivo"], "didac")
        # y el cambio se conservó
        with open(os.path.join(self.datos, "usuarios.json"), encoding="utf-8") as f:
            cuenta = [x for x in json.load(f)["usuarios"]
                      if x["usuario"] == "didac"][0]
        self.assertEqual(cuenta["modalidad"], "free")
        self.assertEqual(cuenta["rol"], "pro")

    def test_04_ampliar_la_prueba_se_registra(self):
        self.admin.post("/api/admin/usuario-prueba",
                        {"usuario": "nadine", "dias": 15})
        a = self._ultimo("prueba-ampliada")
        self.assertEqual(a["objetivo"], "nadine")
        self.assertIn("15", a["detalle"])

    def test_05_el_registro_nunca_guarda_la_clave(self):
        with open(os.path.join(self.datos, "auditoria.log"), encoding="utf-8") as f:
            texto = f.read()
        self.assertNotIn(CLAVE, texto, "la auditoría no puede llevar claves")
        with open(os.path.join(self.datos, "usuarios.json"), encoding="utf-8") as f:
            self.assertNotIn(CLAVE, f.read())

    # --------- solo el administrador consulta la auditoría ---------
    def test_06_un_usuario_no_puede_leer_la_auditoria(self):
        c = Cliente(self.puerto)
        estado, _ = c.entrar("didac", CLAVE)
        self.assertEqual(estado, 200)
        estado, js = c.post("/api/admin/auditoria", {"limite": 10})
        self.assertEqual(estado, 403, js)

    def test_07_el_admin_si_puede_leerla(self):
        estado, js = self.admin.post("/api/admin/auditoria", {"limite": 10})
        self.assertEqual(estado, 200, js)
        self.assertTrue(len(js["sucesos"]) > 0)

    # --------- el registro no crece sin límite ---------
    def test_08_el_registro_se_recorta(self):
        for i in range(30):
            self.admin.post("/api/admin/ficha-usuario", {"usuario": "didac"})
        ruta = os.path.join(self.datos, "auditoria.log")
        with open(ruta, encoding="utf-8") as f:
            lineas = f.read().splitlines()
        self.assertLessEqual(len(lineas), 500, "el registro debe recortarse")
        self.assertTrue(len(lineas) > 25, "y conservar lo reciente")


if __name__ == "__main__":
    unittest.main(verbosity=2)