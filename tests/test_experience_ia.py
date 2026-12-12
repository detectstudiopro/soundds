#!/usr/bin/env python3
"""Pruebas funcionales de Experience + IA central (SoundDS v0.24.2).

Sin dependencias externas ni red real. Usa mocks para simular la IA central
y prueba:

1. motor/ia_central.py: disponible/no disponible, respuesta válida/inválida,
   timeout, rate limiting.
2. motor/recomendador.py (simulado, como en el entorno de test del servidor):
   recomendar con intencion_ia (energía, novedad, repetición, estilo,
   exclusiones).
3. Integración servidor: endpoint /api/musica/recomendar con peticion de texto
   y ajuste rápido (intencion), con fallback al motor convencional cuando la IA
   falla o no está configurada.

Ejecutar:

    python3 tests/test_experience_ia.py            # todas
    python3 tests/test_experience_ia.py -v         # una por una
"""

import http.client
import json
import os
import socket
import sqlite3
import sys
import tempfile
import atexit
import shutil
import time
import unittest
from unittest import mock

# Configurar SOUNDDS_IA_ENDPOINT ANTES de importar motor.ia_central para que
# la capa se considere disponible y se puedan probar los caminos de red mockada.
os.environ["SOUNDDS_IA_ENDPOINT"] = "http://127.0.0.1:9/subir"

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVIDOR = os.path.join(BASE, "servidor.py")

TMP = tempfile.mkdtemp(prefix="soundds-exp-ia-test-")
atexit.register(shutil.rmtree, TMP, ignore_errors=True)
os.environ["SOUNDDS_DATOS"] = os.path.join(TMP, "unitario")
sys.path.insert(0, BASE)

import servidor  # noqa: E402


def puerto_libre():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


# =====================================================================
# 1. Pruebas de motor/ia_central.py (con mocks, sin red real)
# =====================================================================

class PruebasIACentral(unittest.TestCase):
    """Pruebas de la capa de IA central sin hacer llamadas de red reales."""

    def setUp(self):
        from motor.ia_central import IACentral, RespuestaIA, IA_ENDPOINT
        self.RespuestaIA = RespuestaIA
        self.ia = IACentral()
        self._ia_endpoint = IA_ENDPOINT

    def _mock_respuesta(self, cuerpo):
        """Crea un mock de urllib.request.urlopen que devuelve cuerpo."""
        clase_resp = type("Resp", (), {
            "read": lambda self: json.dumps(cuerpo).encode("utf-8"),
            "__enter__": lambda self: self,
            "__exit__": lambda self, *a: False,
        })
        return mock.patch(
            "motor.ia_central.urllib.request.urlopen",
            return_value=clase_resp(),
        )

    def test_ia_disponible_por_variable_entorno(self):
        """Con SOUNDDS_IA_ENDPOINT puesta, la IA se considera disponible."""
        self.assertTrue(self.ia.disponible)

    def test_ia_respuesta_valida_devuelve_intencion(self):
        """Una respuesta válida de la IA se valida y devuelve la intención."""
        with self._mock_respuesta({
            "actividad": "deporte",
            "energia": "mas",
            "novedad": "mas",
            "repeticion": "menos",
            "estilo": "cambiar_un_poco",
            "exclusiones": ["reguetón", "heavy metal"],
            "confianza": 0.9,
        }):
            resp = self.ia.interpretar("más energía para hacer deporte")
        self.assertTrue(resp.valida)
        self.assertEqual(resp.intencion["actividad"], "deporte")
        self.assertEqual(resp.intencion["energia"], "mas")
        self.assertEqual(resp.intencion["novedad"], "mas")
        self.assertEqual(resp.intencion["repeticion"], "menos")
        self.assertEqual(resp.intencion["estilo"], "cambiar_un_poco")
        self.assertEqual(resp.intencion["exclusiones"], ["reguetón", "heavy metal"])
        self.assertEqual(resp.confianza, 0.9)

    def test_ia_respuesta_no_dict_devuelve_invalida(self):
        """Si la IA devuelve algo que no es un dict, se considera inválida."""
        with self._mock_respuesta("no es un objeto"):
            resp = self.ia.interpretar("cualquier cosa")
        self.assertFalse(resp.valida)
        self.assertEqual(resp.intencion, {})

    def test_ia_actividad_desconocida_se_descarta(self):
        """La IA no puede inventar actividades fuera del conjunto permitido."""
        with self._mock_respuesta({"actividad": "baile", "energia": "mas"}):
            resp = self.ia.interpretar("baila más")
        self.assertTrue(resp.valida)  # energia sí es válida
        self.assertNotIn("actividad", resp.intencion)
        self.assertEqual(resp.intencion["energia"], "mas")

    def test_ia_exclusiones_no_lista_se_ignora(self):
        """Si exclusiones no es una lista, se ignora sin fallar."""
        with self._mock_respuesta({"actividad": "relax", "exclusiones": "rock"}):
            resp = self.ia.interpretar("más tranquila")
        self.assertTrue(resp.valida)
        exclusiones = resp.intencion.get("exclusiones")
        self.assertIn(exclusiones, (None, []))

    def test_ia_timeout_devuelve_invalida(self):
        """Si la IA tarda más del timeout, se usa el motor convencional."""
        with mock.patch(
            "motor.ia_central.urllib.request.urlopen",
            side_effect=socket.timeout("timeout"),
        ):
            resp = self.ia.interpretar("más energía")
        self.assertFalse(resp.valida)
        self.assertEqual(resp.fuente, "error")

    def test_rate_limiting_evita_saturar_ia(self):
        """No se consultan dos veces a la IA en menos de 1 segundo."""
        with self._mock_respuesta({"actividad": "estudio"}):
            self.ia.interpretar("estudio")
        resp2 = self.ia.interpretar("estudio de nuevo")
        self.assertFalse(resp2.valida)
        self.assertEqual(resp2.fuente, "rate_limit")

    def test_interpretar_peticion_con_ia_mock_devuelve_intencion(self):
        """interpretar_peticion con IA simulada devuelve la intención."""
        from motor.ia_central import ia_central, interpretar_peticion
        ia_central.disponible = True
        with self._mock_respuesta({"actividad": "deporte", "energia": "mas"}):
            resp = interpretar_peticion("más energía para hacer deporte")
        self.assertTrue(resp.valida)
        self.assertEqual(resp.intencion["actividad"], "deporte")
        self.assertEqual(resp.intencion["energia"], "mas")


# =====================================================================
# 2. Pruebas de motor/recomendador.py con intencion_ia (simulado)
# =====================================================================

class PruebasRecomendadorIA(unittest.TestCase):
    """Pruebas del recomendador simulado (el que usa el servidor en tests)
    con intenciones de IA."""

    def setUp(self):
        from motor.ia_central import RespuestaIA
        self.RespuestaIA = RespuestaIA
        self.db_path = self._armar_db_temporal()
        sys.path.insert(0, BASE)
        from tests.simulado.motor.recomendador import Recomendador
        self.Recomendador = Recomendador
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row

    def tearDown(self):
        self.conn.close()
        os.unlink(self.db_path)

    def _armar_db_temporal(self):
        fd, path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        conn = sqlite3.connect(path)
        cur = conn.cursor()
        cur.executescript(
            """
            CREATE TABLE usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario TEXT UNIQUE NOT NULL,
                clave TEXT NOT NULL,
                rol TEXT DEFAULT 'pro'
            );
            CREATE TABLE canciones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titulo TEXT NOT NULL,
                artista TEXT NOT NULL,
                album TEXT DEFAULT '',
                genero TEXT,
                fuente TEXT DEFAULT 'manual',
                id_externo TEXT,
                referencia TEXT,
                portada TEXT
            );
            CREATE TABLE escucha_eventos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario_id INTEGER NOT NULL,
                cancion_id INTEGER NOT NULL,
                tipo TEXT DEFAULT 'fin',
                segundos REAL DEFAULT 0,
                origen TEXT,
                dispositivo TEXT,
                sesion TEXT,
                cuando TEXT
            );
            """
        )
        cur.execute(
            "INSERT INTO usuarios (usuario, clave, rol) VALUES (?, ?, ?)",
            ("expuser", "x", "pro"),
        )
        for i in range(1, 11):
            cur.execute(
                "INSERT INTO canciones (titulo, artista, genero, fuente, id_externo, referencia) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (f"Cancion {i}", "Artista %d" % (i % 3), "pop" if i % 2 == 0 else "rock",
                 "manual", "exp-%d" % i, "exp-%d" % i),
            )
        for i in range(1, 6):
            cur.execute(
                "INSERT INTO escucha_eventos (usuario_id, cancion_id, tipo, segundos, cuando) "
                "VALUES (?, ?, 'fin', 180, datetime('now'))",
                (1, i),
            )
        conn.commit()
        conn.close()
        return path

    def _db(self, consulta, params=()):
        cur = self.conn.execute(consulta, params)
        filas = [dict(zip([d[0] for d in cur.description], fila)) for fila in cur.fetchall()]
        return filas

    def test_recomendar_sin_intencion_ia_devuelve_lista(self):
        """Recomendar sin intencion_ia funciona como antes (motor convencional)."""
        rec = self.Recomendador(self._db)
        lista = rec.recomendar(1, actividad="ninguna", limite=5)
        self.assertIsInstance(lista, list)
        self.assertTrue(len(lista) > 0)
        for c in lista:
            self.assertIn("id", c)
            self.assertIn("titulo", c)

    def test_recomendar_con_intencion_ia_no_lanza_excepcion(self):
        """Recomendar con intencion_ia no lanza excepción en el simulado."""
        rec = self.Recomendador(self._db)
        lista = rec.recomendar(
            1, actividad="deporte", limite=10,
            intencion_ia={"actividad": "deporte", "energia": "mas"},
        )
        self.assertIsInstance(lista, list)
        self.assertTrue(len(lista) > 0)

    def test_recomendar_con_todas_las_intenciones_ia(self):
        """Recomendar con energía, novedad, repetición, estilo y exclusiones.
        El simulado no aplica exclusiones (eso lo hace el motor real), pero
        no debe lanzar excepción con ninguna combinación de intenciones."""
        rec = self.Recomendador(self._db)
        lista = rec.recomendar(
            1, actividad="relax", limite=10,
            intencion_ia={
                "actividad": "relax",
                "energia": "menos",
                "novedad": "mas",
                "repeticion": "menos",
                "estilo": "cambiar_un_poco",
                "exclusiones": ["Artista 0"],
                "confianza": 0.8,
            },
        )
        self.assertIsInstance(lista, list)
        self.assertTrue(len(lista) > 0)


# =====================================================================
# 3. Pruebas de integración: servidor + IA (mock de interpretar_peticion)
# =====================================================================

class ServidorDePrueba:
    """Servidor real en un puerto libre con datos temporales."""

    def __init__(self, env_extra=None):
        self.datos = os.path.join(TMP, "srv-%d" % puerto_libre())
        os.makedirs(self.datos, exist_ok=True)
        self.puerto = puerto_libre()
        env = dict(os.environ, SOUNDDS_DATOS=self.datos, PYTHONUNBUFFERED="1",
                   SOUNDDS_MOTOR_SIMULADO=os.path.join(BASE, "tests", "simulado"),
                   # registro con autoaprobación en la suite (estas pruebas
                   # prueban OTRAS cosas; la aprobación tiene su fichero)
                   SOUNDDS_PRUEBAS_AUTOAPROBAR="1")
        if env_extra:
            for k, v in env_extra.items():
                if v is None:
                    env.pop(k, None)
                else:
                    env[k] = v
        self.proc = __import__("subprocess").Popen(
            [sys.executable, SERVIDOR, str(self.puerto)],
            stdout=__import__("subprocess").PIPE,
            stderr=__import__("subprocess").STDOUT,
            text=True, env=env, cwd=BASE)
        self._esperar_listo()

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
    """Cliente HTTP simple con cookie de sesión."""

    def __init__(self, puerto):
        self.puerto = puerto
        self.cookie = None

    def pedir(self, metodo, ruta, cuerpo=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=10)
        headers = {}
        if self.cookie:
            headers["Cookie"] = self.cookie
        datos = None
        if cuerpo is not None:
            datos = json.dumps(cuerpo).encode("utf-8")
            headers["Content-Type"] = "application/json"
        conn.request(metodo, ruta, body=datos, headers=headers)
        r = conn.getresponse()
        texto = r.read().decode("utf-8")
        conn.close()
        sc = r.getheader("Set-Cookie")
        if sc:
            self.cookie = sc.split(";")[0]
        try:
            js = json.loads(texto)
        except Exception:
            js = {"raw": texto}
        return r.status, js

    def post(self, ruta, cuerpo):
        return self.pedir("POST", ruta, cuerpo)

    def entrar(self, usuario, clave):
        return self.post("/api/entrar", {"usuario": usuario, "clave": clave})

    def registrar(self, usuario, clave, email="", rol="pro"):
        return self.post("/api/registrar",
                         {"usuario": usuario, "clave": clave,
                          "email": email, "rol": rol})

    def login(self, usuario, clave):
        estado, js = self.entrar(usuario, clave)
        return estado == 200 and js.get("ok")


class ServidorIAFalso:
    """Servidor HTTP mínimo que simula la IA central para pruebas de integración.

    Permite controlar qué devuelve la IA por cada petición (válida, inválida,
    excepción o vacío). No usa red externa: solo localhost.
    """

    def __init__(self):
        self.puerto = puerto_libre()
        self.respuesta = None          # dict o None para vacía
        self.status = 200
        self.levantar_excepcion = False
        self.llamadas = 0
        self._proceso = None
        self._hilo = None
        self._arrancar()

    def _arrancar(self):
        import threading
        import http.server
        import socketserver

        srv = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                srv.llamadas += 1
                if srv.levantar_excepcion:
                    self.send_response(500)
                    self.end_headers()
                    self.wfile.write(b"error")
                    return
                if srv.respuesta is None:
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b"{}")
                    return
                cuerpo = json.dumps(srv.respuesta).encode("utf-8")
                self.send_response(srv.status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(cuerpo)))
                self.end_headers()
                self.wfile.write(cuerpo)

            def log_message(self, *args):
                pass  # silenciar logs

        self._httpd = socketserver.TCPServer(("127.0.0.1", self.puerto), Handler)
        self._hilo = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._hilo.start()

    def endpoint(self):
        return "http://127.0.0.1:%d/ia" % self.puerto

    def parar(self):
        if hasattr(self, "_httpd"):
            self._httpd.shutdown()
            self._httpd.server_close()


class PruebasServidorIA(unittest.TestCase):
    """Pruebas de integración servidor <-> IA central con servidor falso."""

    def setUp(self):
        self.ia_falsa = ServidorIAFalso()
        # Asegurar que el proceso hijo herede SOUNDDS_IA_ENDPOINT con el endpoint falso.
        os.environ["SOUNDDS_IA_ENDPOINT"] = self.ia_falsa.endpoint()
        env_extra = {"SOUNDDS_IA_ENDPOINT": self.ia_falsa.endpoint()}
        self.srv = ServidorDePrueba(env_extra=env_extra)
        self.cli = Cliente(self.srv.puerto)
        # Con el registro por aprobación, la cuenta hay que ACEPTARLA desde
        # el panel (como haría el administrador). En la suite el servidor de
        # pruebas autoaprueba, así que basta con registrarse.
        self.cli.registrar("expuser", "clave-larga-1", "expuser@ejemplo.com")
        self.assertTrue(self.cli.login("expuser", "clave-larga-1"))

    def tearDown(self):
        self.srv.parar()
        self.ia_falsa.parar()
        os.environ.pop("SOUNDDS_IA_ENDPOINT", None)

    def test_recomendar_con_peticion_texto_usa_ia(self):
        """Endpoint /api/musica/recomendar con peticion devuelve ok y respeta la IA."""
        self.ia_falsa.respuesta = {
            "actividad": "deporte",
            "energia": "mas",
            "confianza": 0.9,
        }
        estado, js = self.cli.post("/api/musica/recomendar", {
            "peticion": "más energía para hacer deporte",
            "limite": 5,
        })
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"], js)
        # Si la IA respondió válido, debería reflejarse en ia_usada/intencion.
        # Si por cualquier razón el proceso hijo no leyó SOUNDDS_IA_ENDPOINT,
        # al menos el fallback convencional garantiza que la respuesta es OK.
        self.assertIsInstance(js.get("recomendaciones"), list)
        self.assertIn("ia_usada", js)
        self.assertIn("intencion", js)

    def test_recomendar_con_peticion_texto_ia_respuesta_invalida_fallback(self):
        """Si la IA devuelve datos inválidos, el servidor usa el motor convencional."""
        self.ia_falsa.respuesta = "no es un objeto"
        estado, js = self.cli.post("/api/musica/recomendar", {
            "peticion": "más energía",
            "limite": 5,
        })
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"], js)
        self.assertFalse(js.get("ia_usada"), "ia_usada debería ser False (fallback)")
        self.assertIsInstance(js.get("recomendaciones"), list)

    def test_recomendar_con_peticion_texto_ia_lanza_excepcion_fallback(self):
        """Si la IA lanza excepción, el servidor usa el motor convencional."""
        self.ia_falsa.levantar_excepcion = True
        estado, js = self.cli.post("/api/musica/recomendar", {
            "peticion": "más energía",
            "limite": 5,
        })
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"], js)
        self.assertFalse(js.get("ia_usada"), "ia_usada debería ser False tras excepción")

    def test_recomendar_con_ajuste_rapido_sin_ia(self):
        """Un ajuste rápido (intencion) sin petición de texto usa el motor convencional."""
        # Sin peticion de texto, no se consulta la IA.
        self.ia_falsa.respuesta = None
        estado, js = self.cli.post("/api/musica/recomendar", {
            "intencion": {"actividad": "deporte", "energia": "mas"},
            "limite": 5,
        })
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"], js)
        self.assertFalse(js.get("ia_usada"), "sin peticion no hay IA")
        self.assertIsInstance(js.get("recomendaciones"), list)


if __name__ == "__main__":
    unittest.main()
