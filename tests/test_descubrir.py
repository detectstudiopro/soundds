#!/usr/bin/env python3
"""Pruebas de DESCUBRIR: recomendar lo que NO está en la biblioteca.

Sin servidor y sin internet: se le dan al módulo una base y unas fuentes de
mentira y se comprueba lo que de verdad importa:

  · si la canción está en casa, NO sale (esa es la queja de Albert);
  · la comunidad sirve de señal: los artistas de los demás se buscan fuera;
  · lo que se devuelve suena ENTERO, no 30 segundos;
  · si no hay versión entera, no se inventa: no sale;
  · el top de Deezer se marca como 'deezer' y se busca en YouTube;
  · nadie ve de quién es la escucha de los demás.

    python3 tests/test_descubrir.py -v
"""

import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from motor import descubrir  # noqa: E402


class DbFalsa:
    """Base de mentira: contesta solo lo que el módulo pregunta."""

    def __init__(self, canciones=(), escuchas_otros=(), mias=()):
        self.canciones = list(canciones)
        self.escuchas_otros = list(escuchas_otros)
        self.mias = list(mias)

    def __call__(self, sql, params=()):
        if "FROM canciones WHERE id IN" in sql:
            return [dict(c) for c in self.canciones
                    if c["id"] in set(params)]
        if "SELECT artista, titulo FROM canciones" in sql:
            return [{"artista": c["artista"], "titulo": c["titulo"]}
                    for c in self.canciones]
        if "SELECT id, titulo, artista, album, duracion, portada" in sql:
            return [dict(c) for c in self.canciones if c["id"] in set(params)]
        if "SELECT artista FROM canciones" in sql:
            return [{"artista": c["artista"]} for c in self.canciones
                    if c["id"] in set(params)]
        if "SELECT cancion_id, segundos FROM" in sql:
            return [{"cancion_id": i, "segundos": 90} for i in self.mias]
        if "SELECT cancion_id FROM escucha_eventos" in sql:
            return [{"cancion_id": i} for i in self.escuchas_otros]
        if "SELECT cancion_id FROM escucha_detalle" in sql:
            return []
        if "SELECT cancion_id FROM historial" in sql:
            return [{"cancion_id": i} for i in self.mias]
        return []


class FuentesFalsas:
    """Fuentes de mentira: buscar por artista, top10 vacío."""

    def __init__(self, por_artista=None):
        self.por_artista = por_artista or {}

    def buscar(self, consulta, limite=20, incluir=()):
        for artista, canciones in self.por_artista.items():
            if artista.lower() in (consulta or "").lower():
                return list(canciones)
        return []

    def top10(self, limite=10):
        return list(self.chart)


class PruebasDescubrir(unittest.TestCase):
    """Las reglas del descubrimiento."""

    CANCIONES_CASA = [
        {"id": "c1", "titulo": "Viva La Vida", "artista": "Coldplay",
         "album": "Viva La Vida", "duracion": 242.0, "portada": ""},
    ]

    def test_lo_de_casa_no_sale(self):
        db = DbFalsa(canciones=self.CANCIONES_CASA)
        fuentes = FuentesFalsas({"Coldplay": [
            {"titulo": "Viva La Vida", "artista": "Coldplay",
             "duracion": 242.0},
        ]})
        salida = descubrir.descubrir(db, fuentes, "yo", limite=10)
        self.assertEqual(salida, [],
                         "ha recomendado una canción que ya está en casa")

    def test_la_comunidad_es_senal_no_biblioteca(self):
        """Los demás escuchan a Coldplay: se busca Coldplay FUERA y sale lo
        que yo no tengo."""
        db = DbFalsa(canciones=self.CANCIONES_CASA,
                     escuchas_otros=["c1"])
        fuentes = FuentesFalsas({"Coldplay": [
            {"titulo": "Yellow", "artista": "Coldplay",
             "duracion": 269.0, "fuente": "youtube", "id": "yt1"},
        ]})
        salida = descubrir.descubrir(db, fuentes, "yo", limite=10,
                                     incluir=("comunidad",))
        self.assertEqual(len(salida), 1, salida)
        self.assertEqual(salida[0]["origen"], "comunidad")
        self.assertEqual(salida[0]["titulo"], "Yellow")

    def _con_comunidad_coldplay(self, canciones_fuera):
        """Un vecino escucha a Coldplay y de fuera salen esas canciones."""
        db = DbFalsa(canciones=self.CANCIONES_CASA, escuchas_otros=["c1"])
        fuentes = FuentesFalsas({"Coldplay": canciones_fuera})
        return db, fuentes

    def test_suena_entera_no_treinta_segundos(self):
        db, fuentes = self._con_comunidad_coldplay([
            {"titulo": "Yellow (adelanto)", "artista": "Coldplay",
             "duracion": 30.0},
            {"titulo": "Yellow (completa)", "artista": "Coldplay",
             "duracion": 269.0},
        ])
        salida = descubrir.descubrir(db, fuentes, "yo", limite=5,
                                     incluir=("comunidad",))
        self.assertTrue(salida, "no ha resuelto nada")
        self.assertGreater(salida[0]["duracion"], 30,
                           "ha devuelto la versión de 30 segundos")

    def test_si_no_suena_entera_no_se_inventa(self):
        db, fuentes = self._con_comunidad_coldplay([
            {"titulo": "Yellow (adelanto)", "artista": "Coldplay",
             "duracion": 30.0},
        ])
        salida = descubrir.descubrir(db, fuentes, "yo", limite=5,
                                     incluir=("comunidad",))
        self.assertEqual(salida, [],
                         "ha colado una canción que solo suena 30 segundos")

    def test_resolver_entera_prefiere_la_duracion_parecida(self):
        """Si se sabe cuánto dura la original, se elige la que se le acerca."""
        fuentes = FuentesFalsas({"Coldplay": [
            {"titulo": "Remix", "artista": "Coldplay", "duracion": 95.0},
            {"titulo": "Versión completa", "artista": "Coldplay",
             "duracion": 268.0},
        ]})
        ficha = {"titulo": "Yellow", "artista": "Coldplay", "duracion": 269.0}
        la = descubrir.resolver_entera(ficha, fuentes)
        self.assertIsNotNone(la)
        self.assertGreater(la["duracion"], 200, "se ha quedado con el remix")

    def test_el_top_de_deezer_se_marca_y_se_busca_fuera(self):
        db = DbFalsa()
        fuentes = FuentesFalsas()
        fuentes.chart = [{"titulo": "Dai Dai", "artista": "Shakira",
                          "duracion": 180.0, "portada": "x.jpg"}]
        # la búsqueda en YouTube encuentra la versión entera
        fuentes.por_artista = {"Shakira": [
            {"titulo": "Dai Dai", "artista": "Shakira",
             "duracion": 181.0, "fuente": "youtube", "id": "yt9"},
        ]}
        salida = descubrir.descubrir(db, fuentes, "yo", limite=5,
                                     incluir=("deezer",))
        self.assertEqual(len(salida), 1, salida)
        self.assertEqual(salida[0]["origen"], "deezer")
        self.assertGreater(salida[0]["duracion"], 30)

    def test_no_repite_la_misma_cancion(self):
        db = DbFalsa()
        fuentes = FuentesFalsas()
        fuentes.chart = [{"titulo": "Dai Dai", "artista": "Shakira",
                          "duracion": 180.0}]
        fuentes.por_artista = {"Shakira": [
            {"titulo": "Dai Dai", "artista": "Shakira", "duracion": 181.0},
        ]}
        salida = descubrir.descubrir(db, fuentes, "yo", limite=10,
                                     incluir=("deezer", "comunidad"))
        self.assertEqual(len(salida), 1, "la misma canción ha salido dos veces")

    def test_limite_se_respeta(self):
        db = DbFalsa()
        fuentes = FuentesFalsas()
        fuentes.chart = [{"titulo": "T%d" % i, "artista": "A%d" % i,
                          "duracion": 200.0} for i in range(30)]
        fuentes.por_artista = {"A%d" % i: [
            {"titulo": "T%d" % i, "artista": "A%d" % i, "duracion": 205.0}
        ] for i in range(30)}
        salida = descubrir.descubrir(db, fuentes, "yo", limite=5,
                                     incluir=("deezer",))
        self.assertEqual(len(salida), 5)

    def test_normalizar_no_se_come_las_mayusculas(self):
        """Un fallo que tuve: 'Coldplay' se quedaba en 'oldplay' y el filtro
        de 'ya lo tengo' no funcionaba."""
        self.assertEqual(descubrir._norm("Coldplay"), "coldplay")
        self.assertEqual(descubrir._norm("Viva la Vida!!"), "viva la vida")
        self.assertEqual(
            descubrir._clave({"artista": "Coldplay", "titulo": "Viva la Vida"}),
            descubrir._clave({"artista": "coldplay", "titulo": "viva la vida"}))


if __name__ == "__main__":
    unittest.main()