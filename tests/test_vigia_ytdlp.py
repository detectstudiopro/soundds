"""La alarma del motor de resolución: versión vieja o estrangulamiento.

Lo que pidió Albert (02/12/2026): «guarda en algún sitio que cada X tiempo
comprobemos el tema del estrangulamiento y si hay versiones nuevas. Que nos
suene una alarma (ficticia) cuando sea esa posibilidad, así lo vamos cambiando
cuando haya versiones nuevas».

Aquí queda fijado:
  · si la versión publicada es más nueva que la nuestra → alarma;
  · si hay 3 o más fallos de YouTube en una hora → alarma (estrangulamiento);
  · con las dos cosas → alarma y se dice cuál es el motivo;
  · sin fallos y con la versión al día → no hay alarma;
  · la comparación de versiones no depende de nadie («2026.11.23» >
    «2026.08.19»);
  · si no se puede consultar la red, NO salta la alarma (no se inventa).

Uso: python3 -m unittest tests.test_vigia_ytdlp -v
"""

import os
import sys
import time
import unittest
import unittest.mock as mock

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from motor import vigia_ytdlp as V   # noqa: E402


class PruebasComparacion(unittest.TestCase):
    def test_compara_versiones_sin_depender_de_nadie(self):
        self.assertTrue(V._mas_nuevo("2026.11.23", "2026.08.19"))
        self.assertTrue(V._mas_nuevo("2027.01.01", "2026.12.31"))
        self.assertFalse(V._mas_nuevo("2026.08.19", "2026.11.23"))
        self.assertFalse(V._mas_nuevo("2026.11.23", "2026.11.23"))

    def test_sin_datos_no_explota(self):
        self.assertFalse(V._mas_nuevo("", "2026.11.23"))
        self.assertFalse(V._mas_nuevo("2026.11.23", ""))


class PruebasAlarma(unittest.TestCase):
    def setUp(self):
        V._FALLOS.clear()
        V._ULTIMA["cuando"] = 0.0
        V._ULTIMA["version"] = ""

    def test_version_nueva_salta_la_alarma(self):
        with mock.patch.object(V, "version_vendida",
                               return_value="2026.08.19"), \
             mock.patch.object(V, "version_nueva", return_value="2026.11.23"):
            e = V.estado()
        self.assertTrue(e["alarma"])
        self.assertTrue(e["hay_nueva"])
        self.assertEqual(e["motivo"], "version")

    def test_estrangulamiento_salta_la_alarma(self):
        for _ in range(V.FALLOS_ALARMA):
            V.anotar_fallo()
        with mock.patch.object(V, "version_vendida",
                               return_value="2026.11.23"), \
             mock.patch.object(V, "version_nueva", return_value=""):
            e = V.estado()
        self.assertTrue(e["alarma"])
        self.assertTrue(e["estrangulando"])
        self.assertEqual(e["motivo"], "estrangulamiento")
        self.assertEqual(e["fallos_hora"], V.FALLOS_ALARMA)

    def test_las_dos_cosas_a_la_vez(self):
        for _ in range(5):
            V.anotar_fallo()
        with mock.patch.object(V, "version_vendida",
                               return_value="2026.08.19"), \
             mock.patch.object(V, "version_nueva", return_value="2026.11.23"):
            e = V.estado()
        self.assertTrue(e["alarma"])
        self.assertEqual(e["motivo"], "ambas cosas")

    def test_todo_en_orden_no_salta(self):
        with mock.patch.object(V, "version_vendida",
                               return_value="2026.11.23"), \
             mock.patch.object(V, "version_en_uso",
                               return_value="2026.11.23"), \
             mock.patch.object(V, "version_nueva", return_value="2026.11.23"):
            e = V.estado()
        self.assertFalse(e["alarma"])
        self.assertFalse(e["hay_nueva"])
        self.assertFalse(e["estrangulando"])
        self.assertEqual(e["motivo"], "")

    def test_salta_si_la_que_se_usa_es_vieja(self):
        """Aunque el paquete vaya al día, si el servidor usa otra más vieja
        (instalada aparte), la alarma salta: es esa la que hay que cambiar."""
        with mock.patch.object(V, "version_vendida",
                               return_value="2026.11.23"), \
             mock.patch.object(V, "version_en_uso",
                               return_value="2026.10.26"), \
             mock.patch.object(V, "version_nueva", return_value="2026.11.23"):
            e = V.estado()
        self.assertTrue(e["alarma"])
        self.assertTrue(e["hay_nueva"])

    def test_sin_red_no_hay_alarma_inventada(self):
        with mock.patch.object(V, "version_vendida",
                               return_value="2026.08.19"), \
             mock.patch.object(V, "version_nueva", return_value=""):
            e = V.estado()
        self.assertFalse(e["alarma"], "si no se puede consultar, no se inventa")

    def test_los_fallos_viejos_no_cuentan(self):
        V._FALLOS.append(time.time() - 7200)      # hace dos horas
        self.assertEqual(V.fallos_ultima_hora(), 0)

    def test_la_version_de_verdad_se_lee(self):
        v = V.version_vendida()
        self.assertRegex(v, r"^\d{4}\.\d{2}\.\d{2}")


if __name__ == "__main__":
    unittest.main()