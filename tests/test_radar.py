"""Pruebas del radar musical (motor/radar.py).

Comprueban la regla que hace que el radar no mienta:

  * un eje cuyo denominador es cero NO vale 0, vale «no disponible» con su
    motivo (0 sería afirmar algo que los datos no dicen);
  * los ejes faltantes se declaran, no se rellenan con números de adorno;
  * todos los valores caben entre 0 y 1;
  * el radar no se dibuja si no hay ejes suficientes.

Sin dependencias ni base de datos: la memoria se construye a mano, que es
justo lo que permite fijar los valores exactos.

Uso: python3 -m unittest tests.test_radar
"""

import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from motor.radar import radar_desde_memoria, ORDEN    # noqa: E402


def memoria(canciones=10, eventos=20, artistas=6, completas=15, saltos=3,
            repeticiones=2, pct_nuevas=40.0, decadas=4, generos=5):
    """Una memoria musical como la que devuelve MemoriaMusical.calcular()."""
    afin = {}
    for clave, cuantos in (("artista", artistas), ("decada", decadas),
                           ("genero", generos)):
        afin[clave] = {"x%d" % i: 1.0 / (i + 1) for i in range(cuantos)}
    return {
        "resumen": {"total_eventos": eventos, "canciones_distintas": canciones,
                    "pct_nuevas": pct_nuevas},
        "afinidades": afin,
        "comportamiento": {"completas": completas, "parciales": 0,
                           "saltos": saltos, "repeticiones": repeticiones},
    }


class PruebasRadar(unittest.TestCase):
    def test_sin_memoria_no_hay_radar(self):
        r = radar_desde_memoria(None)
        self.assertFalse(r["suficiente"])
        self.assertEqual(r["motivo"], "sin_memoria")
        self.assertEqual(r["ejes"], [])
        self.assertFalse(r["dibujable"])

    def test_con_datos_se_calculan_los_seis_ejes(self):
        r = radar_desde_memoria(memoria())
        self.assertTrue(r["suficiente"])
        self.assertTrue(r["dibujable"])
        self.assertEqual([e["clave"] for e in r["ejes"]], list(ORDEN))
        self.assertEqual(r["faltan"], [])
        for e in r["ejes"]:
            self.assertGreaterEqual(e["valor"], 0.0)
            self.assertLessEqual(e["valor"], 1.0)

    def test_los_valores_son_los_que_se_pueden_explicar(self):
        # 6 artistas entre 10 canciones = 0,6 de variedad.
        # 15 completas entre 20 cierres = 0,75 de fidelidad.
        # 2 repeticiones entre 20 eventos = 0,1.
        # 40 % nuevas = 0,4.
        r = radar_desde_memoria(memoria())
        ejes = {e["clave"]: e["valor"] for e in r["ejes"]}
        self.assertEqual(ejes["variedad"], 0.6)
        self.assertEqual(ejes["fidelidad"], 0.75)
        self.assertEqual(ejes["repeticion"], 0.1)
        self.assertEqual(ejes["descubrimiento"], 0.4)

    def test_denominador_cero_no_da_cero_da_no_disponible(self):
        # Una cuenta sin ni un evento: no se puede afirmar que no repita ni
        # que no termine las canciones. Se dice que no hay datos.
        m = memoria(canciones=0, eventos=0, completas=0, saltos=0,
                    repeticiones=0, artistas=0, decadas=0, generos=0)
        m["resumen"]["pct_nuevas"] = None
        r = radar_desde_memoria(m)
        motivos = {e["clave"]: (e["disponible"], e["motivo"])
                   for e in r["ejes"]}
        self.assertEqual(motivos["variedad"], (False, "sin_canciones"))
        self.assertEqual(motivos["fidelidad"], (False, "sin_cierres"))
        self.assertEqual(motivos["repeticion"], (False, "sin_eventos"))
        self.assertEqual(motivos["descubrimiento"], (False, "sin_datos"))
        self.assertEqual(motivos["decadas"], (False, "sin_decadas"))
        self.assertEqual(motivos["generos"], (False, "sin_generos"))
        self.assertFalse(r["dibujable"])
        self.assertFalse(r["suficiente"])
        self.assertEqual(len(r["faltan"]), 6)

    def test_lo_que_falta_se_declara_no_se_rellena(self):
        # SoundDS solo sabe el género cuando la fuente lo da, y la década
        # solo si la canción guardó el año: es normal que falten.
        r = radar_desde_memoria(memoria(decadas=0, generos=0))
        faltan = sorted(f["clave"] for f in r["faltan"])
        self.assertEqual(faltan, ["decadas", "generos"])
        ejes = {e["clave"]: e for e in r["ejes"]}
        self.assertFalse(ejes["decadas"]["disponible"])
        self.assertEqual(ejes["decadas"]["motivo"], "sin_decadas")
        # Los que sí hay se calculan igual.
        self.assertTrue(ejes["variedad"]["disponible"])

    def test_no_se_dibuja_con_menos_de_tres_ejes(self):
        # Con cuatro ejes disponibles sí se dibuja.
        r = radar_desde_memoria(memoria(decadas=0, generos=0, artistas=0))
        self.assertTrue(r["dibujable"])
        # Con uno solo, no: un polígono de un punto no es un radar.
        r2 = radar_desde_memoria(memoria(canciones=1, artistas=1, decadas=0,
                                         generos=0, eventos=0,
                                         completas=0, saltos=0,
                                         repeticiones=0, pct_nuevas=None))
        self.assertFalse(r2["dibujable"])
        self.assertFalse(r2["suficiente"])
        self.assertEqual([e["clave"] for e in r2["ejes"]
                          if e["disponible"]], ["variedad"])

    def test_valores_fuera_de_rango_se_recortan(self):
        r = radar_desde_memoria(memoria(artistas=99, decadas=99, generos=99))
        for e in r["ejes"]:
            self.assertLessEqual(e["valor"], 1.0,
                                 "%s se sale de rango: %s" % (e["clave"],
                                                              e["valor"]))

    def test_con_pocas_canciones_no_es_suficiente(self):
        r = radar_desde_memoria(memoria(canciones=1))
        self.assertFalse(r["suficiente"])
        self.assertEqual(r["minimo_canciones"], 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)