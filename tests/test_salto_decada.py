#!/usr/bin/env python3
"""Pruebas de «SALTO DE DÉCADA» (2.2.19).

Una lista con la música de una década que no tienes: lo de casa que encaja en
esos años y lo que TUS artistas publicaron entonces. Lo que se comprueba:

1. El filtro de «canción de verdad» (la función pura del servidor): un remix,
   un instrumental o un directo NO entran; la canción original sí.
2. Las décadas se piden como «1980» y cubren diez años (1980-1989), y una
   década que no lo es se rechaza.
3. Con la cuenta vacía sale vacío y sin error: nunca se rellena con otra época.
4. Sin sesión, no se deja mirar.

MusicBrainz NO se llama: una prueba que dependa de que esté de buenas se
pondría roja sin que hubiese nada roto (y de paso no se martillea un servicio
gratuito, que tiene límite de una petición por segundo).

    python3 tests/test_salto_decada.py -v
"""

import http.client
import json
import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

import servidor  # noqa: E402  (solo para las funciones puras)

import test_resumen_musical as base  # noqa: E402  (comparte la infraestructura)


import test_resumen_musical as base  # noqa: E402  (comparte la infraestructura)


class ClientePaciente(base.Cliente):
    """El mismo cliente, pero con más paciencia.

    Estas rutas buscan FUERA de casa (Wikipedia, MusicBrainz, YouTube), así
    que pueden tardar medio minuto: el timeout de 15 s del cliente de pruebas
    les viene corto."""

    def pedir(self, metodo, ruta, cuerpo=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=180)
        cab = {}
        if self.galleta:
            cab["Cookie"] = self.galleta
        datos = None
        if cuerpo is not None:
            datos = json.dumps(cuerpo)
            cab["Content-Type"] = "application/json"
        conn.request(metodo, ruta, body=datos, headers=cab)
        r = conn.getresponse()
        crudo = r.read().decode("utf-8")
        sc = r.getheader("Set-Cookie")
        if sc:
            self.galleta = sc.split(";")[0]
        try:
            js = json.loads(crudo)
        except Exception:
            js = {"_crudo": crudo[:200]}
        return r.status, js


class PruebasFiltroOriginales(unittest.TestCase):
    """La canción de verdad, no sus versiones."""

    def ficha(self, titulo):
        return {"titulo": titulo, "artista": "Coldplay"}

    def test_la_cancion_normal_entra(self):
        for titulo in ("Paradise", "Yellow", "Don't Panic"):
            self.assertTrue(servidor._mb_parece_original(self.ficha(titulo)), titulo)

    def test_las_versiones_no_entran(self):
        for titulo in (
            "Paradise (Fedde le Grand remix)",
            "Paradise (instrumental)",
            "Paradise (live at Glastonbury)",
            "Paradise (acoustic)",
            "Yellow (8D AUDIO)",
            "Shiver (sped up)",
            "Trouble - karaoke version",
            "Viva la Vida (tour edition)",
        ):
            self.assertFalse(servidor._mb_parece_original(self.ficha(titulo)), titulo)

    def test_sin_titulo_no_entra(self):
        self.assertFalse(servidor._mb_parece_original({"titulo": ""}))
        self.assertFalse(servidor._mb_parece_original({}))

    def test_una_palabra_que_lleva_remix_dentro_no_se_queda_fuera(self):
        """«Remix» como trozo de otra palabra no delata una versión."""
        # «Remixed Memories» sería un falso positivo si se buscase sin límite
        self.assertTrue(servidor._mb_parece_original(self.ficha("Remixed")))


class PruebasRutaDecada(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = base.ServidorDePrueba()
        cls.puerto = cls.srv.puerto
        cls.admin = ClientePaciente(cls.puerto)
        estado, _ = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert estado == 200, "no se pudo entrar como admin"
        cls.n = 0

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def usuario(self):
        PruebasRutaDecada.n += 1
        nom = "decada_%d" % PruebasRutaDecada.n
        _, c = base.crear_usuario(
            self.admin, ClientePaciente(self.puerto), nom, captura=True
        )
        return c

    def test_sin_datos_no_revienta(self):
        """Con la cuenta vacía contesta bien: sale vacía o lo que encuentre
        fuera (desde 2.2.21 busca fuera, así que «vacía» ya no es lo fijo)."""
        c = self.usuario()
        estado, js = c.get("/api/salto-decada?decada=1980")
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"], js)
        self.assertEqual(js["decada"], 1980, js)
        self.assertEqual(js["hasta"], 1989, js)
        # lo que salga, si sale, es de fuera y de esa década
        for cancion in js.get("canciones", []):
            self.assertTrue(cancion.get("de_fuera"), cancion.get("titulo"))
            self.assertTrue(cancion.get("de_decada"), cancion.get("titulo"))

    def test_la_decada_se_redondea(self):
        """1987 cuenta como los años 80 (1980-1989)."""
        c = self.usuario()
        estado, js = c.get("/api/salto-decada?decada=1987")
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["decada"], 1980, js)
        self.assertEqual(js["hasta"], 1989, js)

    def test_decada_invalida_se_dice(self):
        c = self.usuario()
        estado, js = c.get("/api/salto-decada?decada=hola")
        self.assertEqual(estado, 400, js)
        estado, js = c.get("/api/salto-decada?decada=1500")
        self.assertEqual(estado, 400, js)
        estado, js = c.get("/api/salto-decada?decada=")
        self.assertEqual(estado, 400, js)

    def test_sin_sesion_no_se_deja_mirar(self):
        otro = base.Cliente(self.puerto)
        estado, js = otro.get("/api/salto-decada?decada=1980")
        self.assertEqual(estado, 401, js)
        self.assertFalse(js.get("ok"), js)


if __name__ == "__main__":
    unittest.main()
