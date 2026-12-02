"""Los id de cuenta tienen que ser ÚNICOS.

Dos cuentas con el mismo id comparten, sin querer, la memoria musical, las
listas y las sesiones: es lo que hizo que un usuario nuevo viera el historial
del administrador (Albert, 02/12/2026: «usuario nuevo y le sale mi memoria
musical»). Aquí queda fijado que una cuenta nueva NUNCA nace con un id que ya
exista, aunque el fichero venga de una copa restaurada.

Uso: python3 -m unittest tests.test_ids_usuario -v
"""

import os
import sys
import unittest
import unittest.mock as mock

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

import servidor  # noqa: E402


class PruebasIdUnico(unittest.TestCase):
    def test_no_repite_el_id_de_otra_cuenta(self):
        """Con un fichero que YA tiene unos cuantos id, el nuevo es otro."""
        existentes = [{"id": "u_%012x" % i} for i in range(5)]
        with mock.patch.object(servidor, "usuarios",
                               return_value={"usuarios": existentes}):
            nuevo = servidor._id_usuario_unico()
        self.assertNotIn(nuevo, {u["id"] for u in existentes})
        self.assertTrue(nuevo.startswith("u_"))

    def test_no_repite_aunque_el_azar_insista(self):
        """Si el «azar» devuelve ids que ya están, se sigue probando hasta
        encontrar uno libre: no se sale con un id repetido."""
        existentes = [{"id": "u_colision"}, {"id": "u_colision2"}]
        # tres intentos fallidos y el cuarto libre
        with mock.patch.object(servidor, "secrets") as falso, \
             mock.patch.object(servidor, "usuarios",
                               return_value={"usuarios": existentes}):
            falso.token_hex.side_effect = ["colision", "colision2", "colision",
                                           "libre"]
            nuevo = servidor._id_usuario_unico()
        self.assertEqual(nuevo, "u_libre")
        self.assertEqual(falso.token_hex.call_count, 4)

    def test_dos_cuentas_nuevas_no_comparten_id(self):
        """Crear dos cuentas seguidas da dos id distintos (memoria separada)."""
        datos = os.path.join(BASE, "datos")
        with mock.patch.object(servidor, "RUTA_USUARIOS",
                               os.path.join(BASE, "tests", "_tmp_usuarios.json")):
            try:
                u1, e1 = servidor.crear_usuario("cuentau1", "clave-larga-ya",
                                                "", "pro", "pro")
                self.assertIsNone(e1)
                u2, e2 = servidor.crear_usuario("cuentau2", "clave-larga-ya",
                                                "", "pro", "pro")
                self.assertIsNone(e2)
                self.assertNotEqual(u1["id"], u2["id"])
                ids = [u["id"] for u in servidor.usuarios()["usuarios"]]
                self.assertEqual(len(ids), len(set(ids)))
            finally:
                ruta = os.path.join(BASE, "tests", "_tmp_usuarios.json")
                if os.path.exists(ruta):
                    os.remove(ruta)


if __name__ == "__main__":
    unittest.main()