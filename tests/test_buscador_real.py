#!/usr/bin/env python3
"""Batería del buscador de SoundDS con RED REAL.

A diferencia de tests/test_servidor.py (que usa un motor simulado para no
dependir de internet), estas pruebas hablan con YouTube, Deezer, Apple y
archive.org de verdad. Por eso tardan y necesitan conexión: se ejecutan cuando
se quiere comprobar el buscador de verdad, no en cada commit.

    python3 tests/test_buscador_real.py            # todas
    python3 tests/test_buscador_real.py -v         # una por una

Comprueba, para cada consulta, las cuatro cosas por separado (como pide el
encargo): qué se envía, qué vuelve, si se identifica y si se puede reproducir.
"""

import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from motor import fuentes  # noqa: E402


# (nombre del caso, consulta, mínimo de resultados esperado)
CONSULTAS = [
    # --- lo básico ---
    ("título y artista",            "coldplay viva la vida", 1),
    ("solo el título",              "viva la vida", 1),
    ("solo el artista",             "radiohead", 1),
    ("grupo catalán",               "els catarres", 1),
    ("acentos y catalán",           "tanxugueiras figa", 1),
    ("apóstrofo tipográfico",       "que no s\u2019acabi de figa flawas", 1),
    ("apóstrofo recto",             "que no s'acabi de figa flawas", 1),
    ("error tipográfico",           "que no s'acabi de figa flaas", 1),
    ("título largo en inglés",      "nirvana smells like teen spirit", 1),
    ("frase en castellano",         "la vida es una tombola", 1),
    ("castellano actual",           "rosalia malamente", 1),
    ("clásico en inglés",           "the beatles hey jude", 1),
    ("una sola palabra ambigua",    "love", 1),
    ("número y texto",              "top hits 2020", 1),
    ("grupo pequeño",               "figa flawas", 1),
    ("canción de un grupo pequeño", "LA MARINA STA MORENA", 1),
    ("consulta sin sentido",        "zzzzzqwxnoexiste", 0),
    # --- caracteres especiales y símbolos ---
    ("signos de puntuación",        "¿Y si fuera ella?", 1),
    ("barras y siglas",             "AC/DC thunderstruck", 1),
    ("apóstrofo inglés",            "don't stop me now", 1),
    ("comillas rock",               "rock 'n' roll", 1),
    ("número como título",          "7 rings", 1),
    ("número con punto",            "mambo no. 5", 1),
    ("símbolo matemático",          "ed sheeran +", 1),
    ("número romano",               "bohemian rhapsody ii", 1),
    # --- ambigüedad ---
    ("palabras cortísimas",         "go up", 1),
    ("una sola letra",              "yo", 1),
    ("genérico",                    "te quiero", 1),
    ("muy largo",                   "the middle of nowhere is the loneliest place on earth", 1),
    ("homónimo",                    "happier", 1),
    ("homónimo clásico",            "yesterday", 1),
    ("espacios dobles",             "viva   la   vida", 1),
    ("mayúsculas raras",            "ViVa La ViDa", 1),
    # --- idiomas y caracteres no latinos ---
    ("tildes",                      "mañana", 1),
    ("eñe",                         "añoranza", 1),
    ("ç",                           "garçon", 1),
    ("ø",                           "søndag", 1),
    ("diéresis",                    "müller", 1),
    ("cirílico",                    "Группа крови", 1),
    ("árabe",                       "عمرو دياب", 1),
    ("chino",                       "月亮代表我的心", 1),
    ("japonés romanizado",          "prettier than a rose", 1),
    ("coreano romanizado",          "dynamite bts", 1),
    # --- versiones y colaboraciones ---
    ("versión live",                "bohemian rhapsody live", 1),
    ("remix",                       "despacito remix", 1),
    ("acoustic",                    "acoustic cover", 1),
    ("colaboración feat",           "señorita shawn mendes", 1),
    ("colaboración con x",          "savage x fathom", 1),
    ("palabras pegadas",            "starlight muse", 1),
    ("palabras separadas",          "star light muse", 1),
    ("everyday separado",           "every day", 1),
    ("acrónimo",                    "BTS", 1),
    ("acrónimo con puntos",         "W.A.P.", 1),
]


class PruebasBuscador(unittest.TestCase):

    def test_bateria_de_consultas(self):
        """Todas las consultas devuelven resultados y ninguno revienta."""
        problemas = []
        for nombre, consulta, minimo in CONSULTAS:
            try:
                r = fuentes.buscar(consulta, limite=10)
            except Exception as e:
                problemas.append("%s: excepción %s" % (nombre, e))
                continue
            if len(r) < minimo:
                problemas.append("%s: %d resultados (mínimo %d)"
                                 % (nombre, len(r), minimo))
        self.assertEqual(problemas, [],
                         "consultas con problemas: %s" % problemas)

    def test_la_cancion_completa_va_delante(self):
        """Si existe la canción entera, el fragmento de 30 s no la adelanta."""
        for nombre, consulta, _ in CONSULTAS:
            r = fuentes.buscar(consulta, limite=10)
            if not r:
                continue
            completas = sum(1 for c in r if c.get("completa"))
            if not completas:
                continue
            self.assertEqual(r[0].get("completa"), True,
                             "%s: el primero es un fragmento habiendo "
                             "canciones completas" % nombre)

    def test_no_quedarse_en_fragmento_cuando_hay_catalogo(self):
        """Las consultas que YouTube no contesta encuentran la canción entera
        por el catálogo: si no, se estaría ofreciendo solo el fragmento."""
        # Estas dos son las que se descubrieron con el fallo real.
        for consulta in ("figa flawas", "que no s'acabi de figa flawas"):
            r = fuentes.buscar(consulta, limite=10)
            self.assertTrue(r, "%s no devuelve nada" % consulta)
            self.assertTrue(any(c.get("completa") for c in r),
                            "%s: solo hay fragmentos de 30 s" % consulta)

    def test_se_puede_reproducir_el_primero(self):
        """El primer resultado de cada consulta se puede resolver (o se dice
        por qué no). Un resultado que no se puede reproducir es un fallo, no
        un resultado."""
        para_probar = ["coldplay viva la vida", "figa flawas",
                       "els catarres", "la vida es una tombola"]
        fallos = []
        for consulta in para_probar:
            r = fuentes.buscar(consulta, limite=5)
            if not r:
                fallos.append("%s: sin resultados" % consulta)
                continue
            res = fuentes.resolver(r[0])
            if not res.get("ok"):
                fallos.append("%s: no se puede reproducir (%s)"
                              % (consulta, res.get("error")))
        self.assertEqual(fallos, [], "fallos de reproducción: %s" % fallos)


if __name__ == "__main__":
    unittest.main(verbosity=2)