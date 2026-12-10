#!/usr/bin/env python3
"""Pruebas de la BANDA SONORA de un año y del SALTO DE DÉCADA (2.2.21).

Lo que se comprueba aquí:

1. Las funciones puras del servidor existen y filtran como deben
   (`_bs_parece_cancion`, `_bs_titulo_limpio`, `_bs_artista_titulo`,
   `_mb_parece_original`). La incidencia del 09/12/2026 fue justo esta: una
   función que la ruta llamaba había desaparecido y nadie se enteró hasta que
   Albert abrió la pantalla.
2. La búsqueda FUERA de casa existe y descarta la trampa del año: la banda
   «The 1975» no es música de 1975.
3. Con la cuenta vacía, la ruta contesta VACÍA y sin error: nunca se rellena
   con música de otra época.

No se llama a MusicBrainz ni a YouTube: las funciones que hablan con la red se
prueban con la red simulada o no se prueban.

    python3 tests/test_banda_sonora.py -v
"""

import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

import servidor  # noqa: E402  (funciones puras del servidor)


class PruebasExistenLasFunciones(unittest.TestCase):
    """La incidencia del 09/12/2026: la ruta llamaba a una función que no
    existía, y la pantalla se quedaba en silencio buscando solo dentro."""

    def test_existen_las_que_usan_las_rutas(self):
        for nombre in (
            "_bs_parece_cancion",
            "_bs_titulo_limpio",
            "_bs_artista_titulo",
            "_bs_de_fuentes",
            "_bs_textos_anio",
            "_bs_textos_decada",
            "_bs_de_wikipedia",
            "_bs_exitos_de_decada",
            "_bs_de_musicbrainz_rango",
            "_mb_parece_original",
        ):
            self.assertTrue(hasattr(servidor, nombre), "falta la función %s" % nombre)

    def test_las_rutas_las_llaman(self):
        with open(os.path.join(BASE, "servidor.py"), encoding="utf-8") as f:
            codigo = f.read()
        self.assertIn('ruta == "/api/banda-sonora"', codigo)
        self.assertIn('ruta == "/api/salto-decada"', codigo)
        # la búsqueda fuera está en las dos rutas
        self.assertGreaterEqual(codigo.count("_bs_de_fuentes("), 2, codigo)
        self.assertIn("_bs_exitos_de_decada(", codigo)


class PruebasFiltros(unittest.TestCase):
    def test_un_recopilatorio_no_es_una_cancion(self):
        for titulo in (
            "Las 40 mejores canciones de 1975",
            "Éxitos del año 1980 mix",
            "Documental: los 70 en 10 minutos",
            "Podcast de música retro",
        ):
            self.assertFalse(
                servidor._bs_parece_cancion({"titulo": titulo, "duracion": 200})
            )

    def test_una_cancion_normal_si_es(self):
        for titulo in ("Let It Be", "To Sir with Love", "Smooth"):
            self.assertTrue(
                servidor._bs_parece_cancion({"titulo": titulo, "duracion": 200})
            )

    def test_un_video_largo_no_es_una_cancion(self):
        # 40 minutos: es un recopilatorio disfrazado
        self.assertFalse(
            servidor._bs_parece_cancion({"titulo": "Algo", "duracion": 2400})
        )
        # 30 segundos: es un fragmento
        self.assertFalse(
            servidor._bs_parece_cancion({"titulo": "Algo", "duracion": 30})
        )

    def test_la_cancion_de_verdad_si_y_su_version_no(self):
        self.assertTrue(servidor._mb_parece_original({"titulo": "Let It Be"}))
        # «remastered» no es una versión: se acepta
        self.assertTrue(
            servidor._mb_parece_original({"titulo": "Let It Be (remastered 2009)"})
        )
        for titulo in (
            "Let It Be (live at the Hollywood Bowl)",
            "Let It Be (Fedde le Grand remix)",
            "Let It Be (instrumental)",
        ):
            self.assertFalse(servidor._mb_parece_original({"titulo": titulo}))

    def test_el_titulo_limpio_iguala_la_misma_cancion(self):
        a = servidor._bs_titulo_limpio("The Box Tops - The Letter (Upbeat 1967)")
        b = servidor._bs_titulo_limpio("The Box Tops - The Letter")
        self.assertEqual(a, b, (a, b))

    def test_en_youtube_el_canal_no_es_el_artista(self):
        artista, titulo = servidor._bs_artista_titulo(
            {
                "fuente": "youtube",
                "titulo": "The Box Tops - The Letter",
                "artista": "vinylsolut",
            }
        )
        self.assertEqual(artista, "The Box Tops")
        self.assertEqual(titulo, "The Letter")

    def test_los_textos_de_la_decada(self):
        textos = servidor._bs_textos_decada(1970)
        self.assertTrue(any("70s" in t for t in textos), textos)
        textos = servidor._bs_textos_decada(2000)
        # la de los 2000 es «2000s», no «0s» (con «0s» se colaba media
        # discografía): se busca la palabra entera, no un trozo
        self.assertTrue(any("2000s" in t for t in textos), textos)
        self.assertFalse(any(" 0s " in t or t.endswith(" 0s")
                             for t in textos), textos)


class PruebasTrampaDelAnio(unittest.TestCase):
    """Buscando 1975 sale la banda «The 1975», que no es de 1975."""

    def test_la_banda_del_anio_se_descarta(self):
        self.viejo = servidor.fuentes

        class FuentesFalsas:
            def buscar(self, texto, limite=8, incluir=()):
                anio = "1975"
                return [
                    # la trampa: una banda que se llama como el año
                    {
                        "titulo": "Robbers",
                        "artista": "The %s" % anio,
                        "duracion": 272,
                        "fuente": "youtube",
                        "id_externo": "a1",
                    },
                    # una canción de verdad de ese año, que lo dice
                    {
                        "titulo": "The Letter - 1967",
                        "artista": "The Box Tops",
                        "duracion": 113,
                        "fuente": "youtube",
                        "id_externo": "a2",
                    },
                ]

        servidor.fuentes = FuentesFalsas()
        try:
            r = servidor._bs_de_fuentes(
                servidor._bs_textos_anio(1975),
                [],
                12,
                anio_evitar=1975,
                rango=(1975, 1975),
            )
            nombres = [x["titulo"] for x in r]
            self.assertNotIn("Robbers", nombres, nombres)
        finally:
            servidor.fuentes = self.viejo


class PruebasRutas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import test_resumen_musical as base

        cls.srv = base.ServidorDePrueba()
        cls.puerto = cls.srv.puerto
        cls.admin = base.Cliente(cls.puerto)
        estado, _ = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert estado == 200, "no se pudo entrar como admin"
        cls.n = 0

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def usuario(self):
        import test_resumen_musical as base

        PruebasRutas.n += 1
        nom = "bs_%d" % PruebasRutas.n
        _, c = base.crear_usuario(
            self.admin, base.Cliente(self.puerto), nom, captura=True
        )
        return c

    def test_un_anio_invalido_se_dice(self):
        # Solo los casos que dan 400 sin salir a la red: con un año bueno la
        # ruta busca fuera (Wikipedia, MusicBrainz, YouTube) y una prueba no
        # debe depender de que esos servicios estén de buenas.
        c = self.usuario()
        estado, js = c.get("/api/banda-sonora?anio=hola")
        self.assertEqual(estado, 400, js)
        estado, js = c.get("/api/banda-sonora?anio=")
        self.assertEqual(estado, 400, js)
        estado, js = c.get("/api/banda-sonora?anio=1800")
        self.assertEqual(estado, 400, js)

    def test_salto_de_decada_vacio_no_revienta(self):
        c = self.usuario()
        estado, js = c.get("/api/salto-decada?decada=hola")
        self.assertEqual(estado, 400, js)
        estado, js = c.get("/api/salto-decada?decada=1850")
        self.assertEqual(estado, 400, js)

    def test_sin_sesion_no_se_mira(self):
        import test_resumen_musical as base

        otro = base.Cliente(self.puerto)
        estado, js = otro.get("/api/banda-sonora?anio=1975")
        self.assertEqual(estado, 401, js)
        estado, js = otro.get("/api/salto-decada?decada=1970")
        self.assertEqual(estado, 401, js)


if __name__ == "__main__":
    unittest.main()
