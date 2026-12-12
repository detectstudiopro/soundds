"""El resolvedor de casa: que se use solo si está configurado, y con token.

Se levanta un servicio de mentira en 127.0.0.1 (un puerto libre) que imita al
del Mac, para probar el camino entero sin depender de red ni de que el Mac
esté encendido.

Uso: python3 tests/test_resolvedor_casa.py
"""

import json
import os
import sys
import tempfile
import atexit
import shutil
import threading
import unittest
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

TOKEN = "token-de-prueba-largo-1234567890"


class Sirviente(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _json(self, datos):
        cuerpo = json.dumps(datos).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_GET(self):
        self._json({"ok": True, "servicio": "de-mentira"})

    def do_POST(self):
        if self.headers.get("X-Token") != TOKEN:
            self._json({"ok": False, "error": "token no válido"})
            return
        largo = int(self.headers.get("Content-Length") or 0)
        ficha = json.loads(self.rfile.read(largo).decode("utf-8", "replace"))
        self._json({"ok": True, "tipo": "remoto",
                    "url": "https://ejemplo.test/%s.mp3"
                           % (ficha.get("ficha") or {}).get("id_externo", "x"),
                    "mime": "audio/mpeg"})


class PruebasCasa(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp(prefix="soundds-casa-")
        atexit.register(shutil.rmtree, cls.dir, ignore_errors=True)
        os.environ["SOUNDDS_DATOS"] = cls.dir
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), Sirviente)
        cls.url = "http://127.0.0.1:%d" % cls.srv.server_address[1]
        cls.hilo = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.hilo.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def _servidor(self):
        import importlib
        import servidor
        importlib.reload(servidor)          # que lea la config nueva
        return servidor

    def test_sin_configurar_no_se_usa(self):
        srv = self._servidor()
        srv.config_guardar({"resolvedor_casa_url": "", "resolvedor_casa_token": ""})
        import motor.fuentes as fuentes
        self.assertIsNone(fuentes.CASA_DISPONIBLE({"fuente": "youtube",
                                                   "id_externo": "abc"}))

    def test_configurado_resuelve(self):
        srv = self._servidor()
        srv.config_guardar({"resolvedor_casa_url": self.url,
                            "resolvedor_casa_token": TOKEN})
        import motor.fuentes as fuentes
        r = fuentes.CASA_DISPONIBLE({"fuente": "youtube",
                                     "id_externo": "abc123",
                                     "titulo": "Prueba"})
        self.assertTrue(r.get("ok"), r)
        self.assertEqual(r.get("url"), "https://ejemplo.test/abc123.mp3")

    def test_token_malo_no_pasa(self):
        srv = self._servidor()
        srv.config_guardar({"resolvedor_casa_url": self.url,
                            "resolvedor_casa_token": "token-malo"})
        import motor.fuentes as fuentes
        self.assertIsNone(fuentes.CASA_DISPONIBLE({"fuente": "youtube",
                                                   "id_externo": "abc"}))
        srv.config_guardar({"resolvedor_casa_url": "",
                            "resolvedor_casa_token": ""})


if __name__ == "__main__":
    unittest.main(verbosity=2)