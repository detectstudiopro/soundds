"""Pruebas del bloque de importación desde archivo del dispositivo.

Dos fallos reales encontrados con un M3U de verdad (top_radio_spain.m3u,
una lista de emisoras de radio en directo de 1 MB y ~1.400 entradas):

 1. El límite de 1.000 KB rechazaba el fichero entero.
 2. El parser trataba cada emisora como una canción y devolvía 5.014
    "canciones" inventadas. Ahora las direcciones de stream se apartan.

Se prueba con el fichero real si está, y con casos construidos para el
resto de formatos, codificaciones y errores.

Uso: python3 -m unittest tests.test_importar_archivo
"""

import os
import sqlite3
import sys
import unittest
from urllib.parse import quote

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, "tests", "simulado"))

# AVISO DE HIGIENE (no se toca, ver docs/COLA-TRABAJO.md): si en este proceso
# ya hay cargado un `motor` real —lo deja test_buscador_real.py, que necesita
# hablar con la red de verdad— las pruebas del parser se ejecutan con el motor
# de PRODUCCIÓN y fallan dos que no tienen que ver. Se intentó forzar la
# recarga del doble y empeoró (rompía tests/test_servidor.py, que comparte el
# módulo `servidor` ya cargado). El arreglo de verdad es que cada fichero de
# prueba corra en su propio proceso. Hasta entonces, estas pruebas SOLAS
# (`python3 -m pytest tests/test_importar_archivo.py`) usan el doble y pasan.
import motor                                                 # noqa: E402
_FICHERO = getattr(getattr(motor, "fuentes", None), "__file__", "") or ""
if "simulado" not in _FICHERO:
    import warnings
    warnings.warn("test_importar_archivo corre con el motor REAL (%s): las "
                  "dos pruebas del parser fallarán sin relación"
                  % _FICHERO, stacklevel=1)

from motor import fuentes                                    # noqa: E402
from tests.test_servidor import Cliente, ServidorDePrueba    # noqa: E402

RUTA_REAL = os.path.join(os.path.expanduser("~"), "Downloads",
                         "top_radio_spain.m3u")


class PruebasParserImportar(unittest.TestCase):
    """El parser: formatos, codificaciones, errores y el caso de la radio."""

    # ---------------------------------------------------------- formatos
    def test_m3u_con_extinf_y_comentarios(self):
        texto = ("#EXTM3U\n"
                 "# una lista de la familia\n"
                 "\n"
                 "#EXTINF:210,Ñu - Camión de la sierra\n"
                 "/musica/nu/camion.mp3\n"
                 "#EXTINF:-1,Amistades Ñetas - Verdad\n"
                 "/musica/an/verdad.mp3\n"
                 "# comentario final\n")
        r = fuentes.importar_lista("m3u", texto)
        self.assertEqual([c["titulo"] for c in r],
                         ["Camión de la sierra", "Verdad"])
        self.assertEqual([c["artista"] for c in r], ["Ñu", "Amistades Ñetas"])

    def test_m3u_sin_extinf_usa_el_nombre_del_fichero(self):
        texto = "#EXTM3U\n/musica/Alfa - Uno.mp3\n/musica/Beta - Dos.mp3\n"
        r = fuentes.importar_lista("m3u", texto)
        self.assertEqual([c["titulo"] for c in r], ["Uno", "Dos"])
        self.assertEqual([c["artista"] for c in r], ["Alfa", "Beta"])

    def test_m3u8_con_bOM_y_tildes(self):
        # El BOM al principio es lo que rompía la primera línea.
        texto = ("\ufeff#EXTM3U\n"
                 "#EXTINF:200,Cañón - español\n"
                 "http://ejemplo/cancion.mp3\n")
        for origen in ("m3u", "m3u8"):
            r = fuentes.importar_lista(origen, texto)
            self.assertEqual([c["titulo"] for c in r], ["español"], origen)

    def test_texto_una_cancion_por_linea(self):
        texto = "Alfa - Uno\nBeta - Dos\n\n# esto es un comentario\nGamma - Tres"
        r = fuentes.importar_lista("texto", texto)
        self.assertEqual([(c["artista"], c["titulo"]) for c in r],
                         [("Alfa", "Uno"), ("Beta", "Dos"), ("Gamma", "Tres")])

    # ------------------------------------------------- el fallo de la radio
    def test_las_direcciones_de_emisora_no_son_canciones(self):
        """Una lista de radio en directo no debe generar canciones falsas."""
        texto = ("#EXTM3U\n"
                 "#EXTINF:-1,Cadena 100\n"
                 "http://cadena100-streamers-mp3.flumotion.com/cope/cadena100.mp3\n"
                 "#EXTINF:-1,Los 40\n"
                 "https://playerservices.streamtheworld.com/api/livestream-redirect/Los40.mp3\n"
                 "#EXTINF:-1,Chocolate FM\n"
                 "http://streaming5.elitecomunicacion.es:8082/live.mp3\n"
                 "#EXTINF:-1,Una emisora sin extensión\n"
                 "https://panel.retrolandigital.com/radio/8110/listen\n")
        r = fuentes.importar_lista("m3u", texto)
        # Ninguna de esas entradas es una canción.
        self.assertEqual(r, [], r)

    def test_mezcla_de_radio_y_canciones_solo_se_queda_las_canciones(self):
        texto = ("#EXTM3U\n"
                 "#EXTINF:200,Alfa - Uno\n"
                 "/musica/alfa-uno.mp3\n"
                 "#EXTINF:-1,Cadena 100\n"
                 "http://cadena100.flumotion.com/cope/cadena100.mp3\n")
        r = fuentes.importar_lista("m3u", texto)
        self.assertEqual([c["titulo"] for c in r], ["Uno"], r)

    def test_una_url_no_es_una_cancion_tampoco_en_texto(self):
        texto = "http://emisora.example/stream.mp3\nhttp://otra.example/live"
        self.assertEqual(fuentes.importar_lista("texto", texto), [])

    def test_el_fichero_real_de_radio_no_genera_canciones(self):
        """El fichero que enseñó Albert: ~1.400 emisoras, ninguna canción."""
        if not os.path.exists(RUTA_REAL):
            self.skipTest("no está el fichero de radio en Descargas")
        with open(RUTA_REAL, encoding="utf-8", errors="replace") as f:
            datos = f.read()
        r = fuentes.importar_lista("m3u", datos)
        self.assertEqual(r, [],
                         "una lista de emisoras no debe dar canciones: %d"
                         % len(r))

    # ------------------------------------------------------------ errores
    def test_fichero_vacio_o_solo_comentarios(self):
        self.assertEqual(fuentes.importar_lista("m3u", ""), [])
        self.assertEqual(fuentes.importar_lista("texto", ""), [])
        self.assertEqual(fuentes.importar_lista("m3u", "#EXTM3U\n# hola\n"), [])
        self.assertEqual(fuentes.importar_lista("texto", "\n\n   \n"), [])

    def test_basura_no_explota(self):
        r = fuentes.importar_lista("texto", "\x00\x01 basura \xff\xfe")
        self.assertIsInstance(r, list)

    def test_formato_no_admitido_se_dice(self):
        with self.assertRaises(ValueError):
            fuentes.importar_lista("mp4", "lo que sea")

    def test_lineas_largas_y_repeticiones(self):
        # Una lista grande no debe explotar ni duplicar sin sentido.
        lineas = []
        for i in range(300):
            lineas.append("Artista %d - Canción %d" % (i % 10, i))
        r = fuentes.importar_lista("texto", "\n".join(lineas))
        self.assertEqual(len(r), 300)


class PruebasLimitesHTTP(unittest.TestCase):
    """Los límites, por HTTP de verdad, como los manda el navegador."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        assert cls.admin.entrar("admin", cls.srv.clave_admin)[0] == 200
        cls.n = 0
        nom = "imp%d" % int(os.getpid())
        cls.admin.post("/api/admin/crear-usuario",
                       {"usuario": nom, "rol": "pro",
                        "clave": "clave-larga-1"})
        cls.c = Cliente(cls.puerto)
        assert cls.c.entrar(nom, "clave-larga-1")[0] == 200
        cls.nombre = nom

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def _lista(self):
        estado, js = self.c.post("/api/listas", {"nombre": "Importada"})
        self.assertEqual(estado, 200, js)
        return js["lista"]["id"]

    def test_el_fichero_de_radio_real_ya_entra(self):
        """El límite nuevo (3 MB) admite el M3U de 1 MB que fallaba."""
        if not os.path.exists(RUTA_REAL):
            self.skipTest("no está el fichero de radio en Descargas")
        with open(RUTA_REAL, encoding="utf-8", errors="replace") as f:
            datos = f.read()
        lid = self._lista()
        estado, js = self.c.post("/api/importar-a-lista",
                                 {"lista": lid, "origen": "m3u",
                                  "datos": datos})
        self.assertEqual(estado, 200, js)
        # Sin canciones que añadir: se dice claro, no se inventa ninguna.
        self.assertEqual(js.get("total", 0), 0)

    def test_una_lista_de_canciones_de_verdad_si_se_importa(self):
        texto = ("#EXTM3U\n"
                 "#EXTINF:200,Alfa - Uno\n"
                 "/musica/alfa-uno.mp3\n"
                 "#EXTINF:210,Alfa - Dos\n"
                 "/musica/alfa-dos.mp3\n")
        lid = self._lista()
        estado, js = self.c.post("/api/importar-a-lista",
                                 {"lista": lid, "origen": "m3u",
                                  "datos": texto})
        self.assertEqual(estado, 200, js)
        self.assertEqual(js.get("total"), 2, js)

    def test_un_fichero_enorme_sigue_rechazandose(self):
        # 3,5 MB: por encima del límite de 3 MB, debe seguir diciendo que no.
        # (Con 4 MB el servidor corta la conexión antes de responder y el
        # cliente se lleva un BrokenPipe: eso también es un "no", pero no se
        # puede leer el mensaje.)
        datos = "#EXTM3U\n" + ("A%d - B%d\n" % (1, 2)) * 800000
        lid = self._lista()
        try:
            estado, js = self.c.post("/api/importar-a-lista",
                                     {"lista": lid, "origen": "texto",
                                      "datos": datos})
        except Exception:
            return          # el servidor colgó: el fichero no entró, vale
        self.assertEqual(estado, 400, js)
        self.assertIn("pasa de", js["error"])

    def test_sin_sesion_no_se_importa(self):
        anon = Cliente(self.puerto)
        estado, _ = anon.post("/api/importar-a-lista",
                              {"lista": "x", "origen": "texto",
                               "datos": "Alfa - Uno"})
        self.assertEqual(estado, 401)

    def test_no_se_puede_importar_en_lista_de_otro(self):
        # Aislamiento: la lista del administrador no es del usuario normal.
        estado, js = self.admin.post("/api/listas",
                                     {"nombre": "Del admin"})
        lid = js["lista"]["id"]
        estado, _ = self.c.post("/api/importar-a-lista",
                                {"lista": lid, "origen": "texto",
                                 "datos": "Alfa - Uno"})
        self.assertEqual(estado, 404)


if __name__ == "__main__":
    unittest.main()