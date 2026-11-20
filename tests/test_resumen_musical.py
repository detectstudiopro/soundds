#!/usr/bin/env python3
"""Pruebas de las rutas del Resumen Musical (fase 3).

Habla por HTTP de verdad con un servidor arrancado aparte, sobre un
directorio de datos temporal. No toca los datos reales.

    python3 tests/test_resumen_musical.py -v
"""

import http.client
import json
import os
import re
import secrets
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVIDOR = os.path.join(BASE, "servidor.py")

TMP = tempfile.mkdtemp(prefix="soundds-resumen-test-")
os.environ["SOUNDDS_DATOS"] = os.path.join(TMP, "unitario")
sys.path.insert(0, BASE)
import servidor  # noqa: E402


def puerto_libre():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class ServidorDePrueba:
    def __init__(self):
        self.datos = os.path.join(TMP, "srv-%d" % puerto_libre())
        os.makedirs(self.datos, exist_ok=True)
        self.puerto = puerto_libre()
        env = dict(os.environ, SOUNDDS_DATOS=self.datos, PYTHONUNBUFFERED="1")
        self.clave_admin = "admin-12345678"
        # Siembrar un administrador en usuarios.json antes de arrancar.
        d = {"usuarios": []}
        sal = secrets.token_hex(16)
        d["usuarios"].append({
            "id": "u_admin",
            "usuario": "admin",
            "email": "admin@ejemplo.com",
            "sal": sal,
            "hash": servidor.hash_clave(self.clave_admin, sal),
            "rol": "admin",
            "estado": "activo",
            "creado": time.strftime("%Y-%m-%d %H:%M:%S"),
            "pro": True,
            "pref": {"idioma": "es", "vista": "iconos", "tema": "oscuro"},
        })
        servidor._escribir_json(os.path.join(self.datos, "usuarios.json"), d)
        self.proc = subprocess.Popen(
            [sys.executable, SERVIDOR, str(self.puerto)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, env=env, cwd=BASE)
        self._hilo = threading.Thread(target=self._leer, daemon=True)
        self._hilo.start()
        self._esperar_listo()

    def _leer(self):
        for linea in self.proc.stdout:
            pass

    def _esperar_listo(self, segundos=15):
        fin = time.time() + segundos
        while time.time() < fin:
            try:
                c = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=2)
                c.request("GET", "/api/estado")
                c.getresponse().read()
                c.close()
                return
            except Exception:
                time.sleep(0.1)
        raise RuntimeError("el servidor de prueba no arrancó")

    def parar(self):
        self.proc.terminate()
        try:
            self.proc.wait(timeout=5)
        except Exception:
            self.proc.kill()


class Cliente:
    def __init__(self, puerto):
        self.puerto = puerto
        self.galleta = None

    def pedir(self, metodo, ruta, cuerpo=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=15)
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

    def get(self, ruta):
        return self.pedir("GET", ruta)

    def post(self, ruta, cuerpo=None):
        return self.pedir("POST", ruta, cuerpo)

    def entrar(self, usuario, clave):
        return self.post("/api/entrar", {"usuario": usuario, "clave": clave})

    def registrar(self, usuario, clave, email="", rol="familiar"):
        return self.post("/api/registrar",
                         {"usuario": usuario, "clave": clave,
                          "email": email, "rol": rol})


def crear_usuario(admin, c, nombre, captura=True):
    admin.post("/api/admin/crear-usuario",
               {"usuario": nombre, "rol": "familiar",
                "clave": "clave-inicial-1",
                "email": nombre + "@ejemplo.com"})
    c.entrar(nombre, "clave-inicial-1")
    c.post("/api/preferencias", {"pref": {"captura_musica": captura}})
    return nombre, c


def subir_cancion(admin, titulo, artista, album, genero, anio):
    """Sube una canción real y devuelve su id."""
    import base64
    mp3 = b"ID3\x03\x00\x00\x00\x00" + b"\x00" * 500
    params = urllib.parse.urlencode({"titulo": titulo, "artista": artista,
                                     "album": album, "genero": genero,
                                     "anio": anio})
    conn = http.client.HTTPConnection("127.0.0.1", admin.puerto, timeout=15)
    cab = {}
    if admin.galleta:
        cab["Cookie"] = admin.galleta
    cab["Content-Type"] = "application/octet-stream"
    conn.request("POST",
                 "/api/admin/subir-audio?" + params,
                 body=mp3, headers=cab)
    r = conn.getresponse()
    js = json.loads(r.read().decode("utf-8"))
    conn.close()
    return js["cancion"]["id"]


def insertar_evento_directo(c, cancion_id, tipo="fin", segundos=120,
                            duracion=180, porcentaje=1.0, origen="buscador",
                            actividad="estudio", dispositivo="pc",
                            session_id="s1"):
    c.post("/api/musica/evento", {
        "tipo": tipo, "cancion": str(cancion_id),
        "segundos": segundos, "duracion": duracion,
        "porcentaje": porcentaje, "origen": origen,
        "actividad": actividad, "dispositivo": dispositivo,
        "session_id": session_id})


class PruebasResumenMusical(unittest.TestCase):
    """Resumen musical individual: memoria, preferencias, reinicio."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        estado, _ = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert estado == 200, "no se pudo entrar como admin"
        cls.n = 0

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def nombre(self):
        PruebasResumenMusical.n += 1
        return "res%d" % PruebasResumenMusical.n

    def _usuario_con_memoria(self):
        nom = self.nombre()
        _, c = crear_usuario(self.admin, Cliente(self.puerto), nom, captura=True)
        # Canciones de prueba
        c1 = subir_cancion(self.admin, "Cancion A", "Artista 1", "Album X", "Pop", 2020)
        c2 = subir_cancion(self.admin, "Cancion B", "Artista 1", "Album X", "Pop", 2020)
        c3 = subir_cancion(self.admin, "Cancion C", "Artista 2", "Album Y", "Rock", 2015)
        # Eventos de escucha
        insertar_evento_directo(c, c1, tipo="fin", segundos=120, duracion=180, porcentaje=1.0)
        insertar_evento_directo(c, c2, tipo="salto", segundos=30, duracion=180, porcentaje=0.1)
        insertar_evento_directo(c, c1, tipo="fin", segundos=200, duracion=180, porcentaje=1.0)
        insertar_evento_directo(c, c3, tipo="repeticion", segundos=180, duracion=180, porcentaje=1.0, actividad="relax")
        return nom, c

    def test_memoria_perfil_extendido(self):
        nom, c = self._usuario_con_memoria()
        estado, js = c.get("/api/musica/memoria")
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"], js)
        mem = js["memoria"]
        self.assertEqual(mem["resumen"]["canciones_distintas"], 3)
        self.assertEqual(mem["resumen"]["descubrimientos"], 3)
        self.assertIn("Artista 1", mem["afinidades"]["artista"])
        self.assertIn("Pop", mem["afinidades"]["genero"])
        self.assertGreaterEqual(mem["resumen"]["completas"], 2)

    def test_preferencia_expresa(self):
        nom, c = self._usuario_con_memoria()
        estado, js = c.post("/api/musica/preferencia",
                            {"objeto": "Artista 1", "tipo": "gusto", "valor": "alto"})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"], js)

    def test_resumen_mensual(self):
        nom, c = self._usuario_con_memoria()
        estado, js = c.post("/api/musica/resumen-mensual", {})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"], js)
        r = js["resumen"]
        self.assertIn("mes", r)
        self.assertIn("afinidades", r)
        self.assertIn("canciones", r)
        self.assertIn("comportamiento", r)
        self.assertIn("actividad", r)
        self.assertIn("evolucion", r)

    def test_resumen_anual(self):
        nom, c = self._usuario_con_memoria()
        estado, js = c.post("/api/musica/resumen-anual", {})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"], js)
        r = js["resumen"]
        self.assertIn("anio", r)
        self.assertIn("evolucion", r)

    def test_memoria_sin_sesion(self):
        srv = ServidorDePrueba()
        try:
            anon = Cliente(srv.puerto)
            estado, js = anon.get("/api/musica/memoria")
            self.assertEqual(estado, 401, js)
        finally:
            srv.parar()

    def test_reiniciar_memoria_borra_eventos(self):
        nom, c = self._usuario_con_memoria()
        # Ver que hay memoria
        estado, js = c.get("/api/musica/memoria")
        self.assertTrue(js["memoria"]["resumen"]["total_eventos"] > 0)
        # Reiniciar
        estado, js = c.post("/api/musica/memoria-reiniciar", {"confirmar": True})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"], js)
        # Ver que se borró
        estado, js = c.get("/api/musica/memoria")
        self.assertEqual(js["memoria"]["resumen"]["total_eventos"], 0)

    def test_reiniciar_requiere_confirmar(self):
        nom, c = self._usuario_con_memoria()
        estado, js = c.post("/api/musica/memoria-reiniciar", {})
        self.assertEqual(estado, 400, js)

    def test_evento_detallado_guardado(self):
        nom, c = self._usuario_con_memoria()
        estado, js = c.post("/api/musica/evento", {
            "tipo": "inicio", "cancion": "1",
            "segundos": 10, "duracion": 200, "porcentaje": 0.05,
            "origen": "recomendador", "actividad": "deporte",
            "dispositivo": "movil", "session_id": "sX"})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["guardado"], js)

    def test_estadisticas_globales_solo_admin(self):
        nom, c = crear_usuario(self.admin, Cliente(self.puerto), "noadmin", captura=True)
        estado, js = c.get("/api/estadisticas-globales")
        self.assertEqual(estado, 403, js)
        # Admin sí puede
        estado, js = self.admin.get("/api/estadisticas-globales")
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"], js)
        self.assertIn("estadisticas", js)


if __name__ == "__main__":
    unittest.main()
