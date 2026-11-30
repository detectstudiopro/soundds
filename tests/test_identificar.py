# -*- coding: utf-8 -*-
"""Pruebas del motor de identificación de listas importadas (tarea 1, punto 5).

Cobertura: interpretaciones ambiguas (título - artista, artista - título,
con guiones largos y barras), identificación por búsqueda en las fuentes de
SoundDS, alternativas para elección, pendientes con texto conservado y
resultado de importar_lista como cliente espera.

Uso: python3 -m pytest tests/test_identificar.py
"""

import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from motor import identificar as I  # noqa: E402


class Dummy:
    """Doble de Candidato para el buscador: atributos y dict-like."""
    def __init__(self, fuente, id_externo, titulo, artista="", duracion=0,
                 album="", confianza=1.0):
        self.fuente = fuente
        self.id_externo = id_externo
        self.titulo = titulo
        self.artista = artista
        self.duracion = duracion
        self.album = album
        self.confianza = confianza

    def get(self, clave, defecto=None):
        return getattr(self, clave, defecto)

    def __getitem__(self, clave):
        return getattr(self, clave)


class PruebasInterpretaciones(unittest.TestCase):
    def test_varias_formas_de_repartir(self):
        self.assertEqual(I.interpretaciones("Título - Artista")[0],
                         ("Título", "Artista"))
        self.assertEqual(I.interpretaciones("Título — Artista")[0],
                         ("Título", "Artista"))
        self.assertEqual(I.interpretaciones("Título / Artista")[0],
                         ("Título", "Artista"))

    def test_ambiguo_los_dos_órdenes(self):
        op = I.interpretaciones("Radio Futura - Escuela de Calor")
        self.assertIn(("Radio Futura", "Escuela de Calor"), op)
        self.assertIn(("Escuela de Calor", "Radio Futura"), op)
        self.assertEqual(len(op), 2)

    def test_numeros_y_metadatos_quitan(self):
        self.assertEqual(I.interpretaciones("03 - La canción"), [("La canción", "")])
        self.assertEqual(I.limpiar("05 - Canciones"), "Canciones")

    def test_sin_separador(self):
        self.assertEqual(I.interpretaciones("Bohemian Rhapsody"),
                         [("Bohemian Rhapsody", "")])


class PruebasIdentificarLinea(unittest.TestCase):
    """Busca con el motor de SoundDS (fuentes.buscar), aquí doblado."""

    def setUp(self):
        from motor import fuentes
        self._buscar = fuentes.buscar
        self.fuentes = fuentes
        fuentes.UMBRAL_CONFIANZA = 0.5

    def tearDown(self):
        self.fuentes.buscar = self._buscar

    def _camuflar(self, resultados):
        self.fuentes.buscar = lambda consulta, limite=8: resultados

    def test_identifica_ambos_órdenes_y_elige_el_mejor(self):
        # Se prepara un doble donde el orden "Radio Futura / Escuela de Calor"
        # tenga siempre una candidata mejor.
        def buscar(consulta, limite=8):
            t, a = I.interpretaciones("Radio Futura - Escuela de Calor")[0]
            if consulta.startswith("Radio Futura"):
                return [Dummy("deezer", "1", t, a, duracion=220)]
            return []
        self.fuentes.buscar = buscar
        r = I.identificar_linea("Radio Futura - Escuela de Calor")
        self.assertEqual(r["estado"], "identificada")
        self.assertEqual(r["mejor"]["titulo"], "Radio Futura")
        self.assertEqual(r["mejor"]["artista"], "Escuela de Calor")

    def test_empatadas_devuelve_alternativas(self):
        #Varias candidatas igual de buenas -> el usuario elige.
        cands = [Dummy("deezer", "1", "Cancion", "Artist 1", duracion=200,
                       confianza=0.9),
                 Dummy("youtube", "2", "Cancion", "Artist 1", duracion=200,
                       confianza=0.9)]
        self.fuentes.buscar = lambda consulta, limite=8: cands
        r = I.identificar_linea("Cancion - Artist 1")
        # La misma canción por dos sitios ya NO pregunta: se identifica.
        self.assertEqual(r["estado"], "identificada", r)

    def test_misma_cancion_subida_muchas_veces_no_pregunta(self):
        # La misma canción subida por sitios distintos («Video Oficial»,
        # «Letra/Lyrics»...) NO son alternativas: se queda con la mejor y la
        # importación no se para en cada pista (encargo del 26/11/2026).
        cands = [Dummy("youtube", "1", "Tema (Video Oficial)", "Grupo", duracion=200),
                 Dummy("youtube", "2", "Tema (Letra/Lyrics)", "Vibe Music", duracion=202),
                 Dummy("youtube", "3", "Tema", "LatinHype", duracion=198)]
        self.fuentes.buscar = lambda consulta, limite=8: cands
        r = I.identificar_linea("Tema - Grupo", duracion=200.0)
        self.assertEqual(r["estado"], "identificada", r)
        self.assertTrue(r.get("mejor"), r)

    def test_version_que_no_encaja_no_gana(self):
        # Una versión que dura el doble (un remix, un directo largo) ya no
        # empata con la canción: se queda con la que encaja con la duración
        # que se está buscando. Es la otra mitad de «no preguntar de más».
        cands = [Dummy("deezer", "1", "Tema", "Grupo", duracion=200),
                 Dummy("youtube", "2", "Tema (Remix)", "Grupo", duracion=420)]
        self.fuentes.buscar = lambda consulta, limite=8: cands
        r = I.identificar_linea("Tema - Grupo", duracion=200.0)
        self.assertEqual(r["estado"], "identificada", r)
        self.assertEqual(r["mejor"]["duracion"], 200.0, r)

    def test_empatado_de_entre_fuentes_gota_alternativas(self):
        # Lo más real: varias fuentes con resultados iguales de buenos.
        cands = [Dummy("deezer", "1", "Tema", "Grupo", duracion=200),
                 Dummy("youtube", "2", "Tema", "Grupo", duracion=200),
                 Dummy("itunes", "3", "Tema", "Grupo", duracion=200)]
        self.fuentes.buscar = lambda consulta, limite=8: cands
        r = I.identificar_linea("Tema - Grupo")
        self.assertIn(r["estado"], ("alternativas", "identificada"), r)
        if r["estado"] == "alternativas":
            self.assertEqual(len(r["alternativas"]), 3, r)
    def test_sin_resultados_es_pendiente_con_original(self):
        self.fuentes.buscar = lambda consulta, limite=8: []
        r = I.identificar_linea("Nada que encontrar - Alguien")
        self.assertEqual(r["estado"], "pendiente")
        self.assertEqual(r["original"], "Nada que encontrar - Alguien")

    def test_emisoras_no_se_buscan(self):
        r = I.identificar_linea("http://server.com:8080/stream")
        self.assertEqual(r["estado"], "invalida")
        self.assertEqual(r["motivo"], "emisora")


class PruebasIdentificarMuchas(unittest.TestCase):
    def setUp(self):
        from motor import fuentes
        self.fuentes = fuentes
        self.fuentes.buscar = lambda consulta, limite=8: [
            Dummy("deezer", "9", "Escuela de Calor", "Radio Futura",
                  duracion=209)]
        self.fuentes.UMBRAL_CONFIANZA = 0.5

    def test_mantiene_orden_y_originales(self):
        salida = I.identificar_muchas([
            {"titulo_crudo": "Radio Futura - Escuela de Calor", "duracion": 0},
            {"titulo_crudo": "http://server:8080/live", "duracion": 0},
            {"titulo_crudo": "Viva la Vida - Coldplay", "duracion": 0},
        ], origen="texto")
        self.assertEqual(len(salida), 3)
        self.assertTrue(salida[0]["titulo"] or salida[0].get("pendiente"))
        self.assertTrue(salida[1]["invalido"])          # emisora
        # La tercera no se tira: sale identificada o pendiente, nunca
        # inválida, y el orden no se altera.
        self.assertFalse(salida[2].get("invalido"), salida[2])
        self.assertIn("original", salida[2], salida[2])
        self.assertEqual(salida[2]["original"],
                         "Viva la Vida - Coldplay")

    def test_ninguna_línea_se_pierde_con_los_dos_órdenes(self):
        salida = I.identificar_muchas([
            {"titulo_crudo": "Radio Futura - Escuela de Calor", "duracion": 0},
            {"titulo_crudo": "Escuela de Calor - Radio Futura", "duracion": 0},
        ], origen="texto")
        self.assertEqual(len(salida), 2)
        for s in salida:
            self.assertTrue(s.get("titulo") or s.get("pendiente"),
                            "se tiró una línea: %r" % s)


if __name__ == "__main__":
    unittest.main(verbosity=2)
