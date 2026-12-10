"""Correos no entregados: UN aviso por dirección, no uno por intento.

Si el buzón de alguien está lleno o la dirección ya no existe, cada tanda
volvía a mandar el mismo aviso y el administrador se encontraba con decenas de
correos iguales. Aquí se comprueba la regla:

  · la primera vez que falla una dirección, SÍ se avisa;
  · las siguientes veces que falle, NO;
  · si un correo se entrega y más adelante vuelve a fallar, SÍ (es nuevo).

Uso: python3 tests/test_correos_fallidos.py
"""

import os
import shutil
import sys
import tempfile
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)


class PruebasAvisoUnico(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="soundds-fallos-")
        os.environ["SOUNDDS_DATOS"] = self.tmp
        # se importa tarde, para que coja el directorio de esta prueba
        for mod in [m for m in list(sys.modules) if m == "servidor"]:
            del sys.modules[mod]
        import servidor
        self.servidor = servidor
        servidor._asegurar_tablas() if hasattr(servidor, "_asegurar_tablas") else None
        # la tabla se crea al abrir la base por primera vez
        servidor._db("CREATE TABLE IF NOT EXISTS correo_fallidos ("
                     "direccion TEXT PRIMARY KEY, motivo TEXT, "
                     "veces INTEGER DEFAULT 1, primero TEXT, ultimo TEXT, "
                     "avisado INTEGER DEFAULT 0)")

    def tearDown(self):
        try:
            shutil.rmtree(self.tmp, ignore_errors=True)
        except Exception:
            pass

    def test_la_primera_vez_avisa(self):
        self.assertTrue(self.servidor.correo_fallido_anotar(
            "lleno@ejemplo.com", "buzón lleno"))

    def test_las_siguientes_no(self):
        s = self.servidor
        s.correo_fallido_anotar("lleno@ejemplo.com", "buzón lleno")
        for _ in range(5):
            self.assertFalse(s.correo_fallido_anotar(
                "lleno@ejemplo.com", "buzón lleno"),
                "cada reintento volvía a avisar")

    def test_si_vuelve_a_funcionar_y_luego_falla_se_avisa_otra_vez(self):
        s = self.servidor
        s.correo_fallido_anotar("vaivén@ejemplo.com", "buzón lleno")
        self.assertFalse(s.correo_fallido_anotar("vaivén@ejemplo.com", "lleno"))
        # el correo se entrega: se olvida el aviso
        s.correo_fallido_olvidar("vaivén@ejemplo.com")
        # y cuando falla de nuevo, es un problema nuevo: se avisa
        self.assertTrue(s.correo_fallido_anotar("vaivén@ejemplo.com",
                                                "ya no existe"))

    def test_cada_direccion_avisa_la_suya(self):
        s = self.servidor
        self.assertTrue(s.correo_fallido_anotar("uno@ejemplo.com", "x"))
        self.assertTrue(s.correo_fallido_anotar("dos@ejemplo.com", "y"))
        self.assertFalse(s.correo_fallido_anotar("uno@ejemplo.com", "x"))

    def test_la_lista_guarda_el_motivo(self):
        s = self.servidor
        s.correo_fallido_anotar("motivo@ejemplo.com", "buzón lleno (5.2.2)")
        filas = s.correos_fallidos_lista()
        self.assertTrue(any(f["direccion"] == "motivo@ejemplo.com"
                            and "lleno" in f["motivo"] for f in filas))


if __name__ == "__main__":
    unittest.main(verbosity=2)