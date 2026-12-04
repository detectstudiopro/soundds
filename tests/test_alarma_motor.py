# /* Prueba de la ALARMA del motor de resolución (04/12/2026).

#    Lo que pidió Albert: «ponle una alarma, no?». Que si el motor de YouTube
#    falla seguido, llegue un correo — y que no llegue una pila de ellos.

#    Se prueba con dobles: ni SMTP ni correo real. Uso:
#        python3 tests/test_alarma_motor.py */

import io
import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from motor import vigia_ytdlp                              # noqa: E402


class ServidorFalso:
    """Lo mínimo de `servidor` que la alarma usa, con memoria de envíos."""

    def __init__(self, destino="admin@ejemplo.test"):
        self.destino = destino
        self.enviados = []

    def smtp_cfg(self):
        return {"aviso_fallos_a": self.destino} if self.destino else {}

    def enviar_correo_detallado(self, destino, asunto, texto):
        self.enviados.append({"a": destino, "asunto": asunto,
                              "texto": texto})
        return True, ""


class PruebasAlarma(unittest.TestCase):
    def setUp(self):
        vigia_ytdlp._FALLOS.clear()
        vigia_ytdlp._ULTIMO_AVISO[0] = 0.0
        self.viejo = sys.modules.get("servidor")
        self.falso = ServidorFalso()
        sys.modules["servidor"] = self.falso

    def tearDown(self):
        if self.viejo is not None:
            sys.modules["servidor"] = self.viejo
        elif "servidor" in sys.modules:
            del sys.modules["servidor"]
        vigia_ytdlp._FALLOS.clear()
        vigia_ytdlp._ULTIMO_AVISO[0] = 0.0

    def _fallos(self, n):
        ahora = vigia_ytdlp.time.time()
        for i in range(n):
            vigia_ytdlp._FALLOS.append(ahora - i)

    def test_con_tres_fallos_llega_un_correo(self):
        self._fallos(3)
        vigia_ytdlp.alarma_si_toca()
        self.assertEqual(len(self.falso.enviados), 1)
        self.assertEqual(self.falso.enviados[0]["a"], "admin@ejemplo.test")
        self.assertIn("3", self.falso.enviados[0]["texto"])
        self.assertIn("respaldo", self.falso.enviados[0]["texto"])  # y que no cunda el pánico

    def test_con_menos_fallos_no_molesta(self):
        self._fallos(2)
        vigia_ytdlp.alarma_si_toca()
        self.assertEqual(self.falso.enviados, [])

    def test_no_manda_uno_cada_vez(self):
        self._fallos(3)
        vigia_ytdlp.alarma_si_toca()
        self._fallos(4)
        vigia_ytdlp.alarma_si_toca()
        self.assertEqual(len(self.falso.enviados), 1, "máximo uno por hora")

    def test_sin_correo_configurado_no_finge_el_aviso(self):
        sys.modules["servidor"] = ServidorFalso(destino="")
        self._fallos(3)
        vigia_ytdlp.alarma_si_toca()          # no debe reventar ni mentir
        self.assertEqual(sys.modules["servidor"].enviados, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)