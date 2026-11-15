#!/usr/bin/env python3
"""Suite de pruebas automáticas de SoundDS (servidor.py).

Sin dependencias: solo la biblioteca estándar de Python, para que corra en
cualquier equipo con `python3 tests/test_servidor.py`.

Cada prueba habla por HTTP de verdad con un servidor arrancado aparte, sobre
un directorio de datos temporal (SOUNDDS_DATOS): ni toca ni ensucia los datos
reales de casa.

    python3 tests/test_servidor.py            # todas
    python3 tests/test_servidor.py -v         # una por una
"""

import hashlib
import http.client
import json
import os
import queue
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVIDOR = os.path.join(BASE, "servidor.py")

# El servidor admite SOUNDDS_DATOS para poder probarlo con datos de mentira.
TMP = tempfile.mkdtemp(prefix="soundds-test-")
os.environ["SOUNDDS_DATOS"] = os.path.join(TMP, "unitario")
sys.path.insert(0, BASE)      # la suite vive en tests/, el servidor un nivel arriba
import servidor  # noqa: E402  (se importa después de fijar SOUNDDS_DATOS)


# ------------------------------------------------------------------ utilidades
def puerto_libre():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class ServidorDePrueba:
    """Servidor real en un puerto libre, con su propio directorio de datos."""

    def __init__(self):
        self.datos = os.path.join(TMP, "srv-%d" % puerto_libre())
        os.makedirs(self.datos, exist_ok=True)
        self.puerto = puerto_libre()
        env = dict(os.environ, SOUNDDS_DATOS=self.datos, PYTHONUNBUFFERED="1")
        self.proc = subprocess.Popen(
            [sys.executable, SERVIDOR, str(self.puerto)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, env=env, cwd=BASE)
        self.lineas = queue.Queue()
        self._hilo = threading.Thread(target=self._leer, daemon=True)
        self._hilo.start()
        self.clave_admin = None
        self._esperar_listo()

    def _leer(self):
        for linea in self.proc.stdout:
            self.lineas.put(linea.rstrip("\n"))
            m = re.search(r"clave:\s+(\S+)", linea)
            if m:
                self.clave_admin = m.group(1)

    def _esperar_listo(self, segundos=15):
        fin = time.time() + segundos
        while time.time() < fin:
            try:
                c = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=2)
                c.request("GET", "/api/estado")
                c.getresponse().read()
                c.close()
                # la clave del primer arranque se imprime justo antes
                for _ in range(40):
                    if self.clave_admin:
                        return
                    time.sleep(0.05)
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

    def ruta_datos(self, *partes):
        return os.path.join(self.datos, *partes)


class Cliente:
    """Cliente HTTP con cabecera de cookie, como un navegador de una sola

    petición: cada pedido abre su conexión pero recuerda la cookie de sesión."""

    def __init__(self, puerto):
        self.puerto = puerto
        self.galleta = None

    def pedir(self, metodo, ruta, cuerpo=None, cabeceras=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=15)
        cab = dict(cabeceras or {})
        if self.galleta:
            cab["Cookie"] = self.galleta
        datos = None
        if cuerpo is not None:
            datos = json.dumps(cuerpo)
            cab["Content-Type"] = "application/json"
        conn.request(metodo, ruta, body=datos, headers=cab)
        r = conn.getresponse()
        crudo = r.read().decode("utf-8")
        setcookie = r.getheader("Set-Cookie")
        if setcookie:
            self.galleta = setcookie.split(";")[0]
        estado = r.status
        conn.close()
        try:
            js = json.loads(crudo)
        except Exception:
            js = {"_crudo": crudo[:200]}
        return estado, js

    def get(self, ruta):
        return self.pedir("GET", ruta)

    def post(self, ruta, cuerpo=None):
        return self.pedir("POST", ruta, cuerpo)

    # --- atajos de la app ---
    def entrar(self, usuario, clave):
        return self.post("/api/entrar", {"usuario": usuario, "clave": clave})

    def registrar(self, usuario, clave, email="", rol="familiar"):
        return self.post("/api/registrar",
                         {"usuario": usuario, "clave": clave,
                          "email": email, "rol": rol})


def codigo_desde_hash(ruta_recuperaciones, email):
    """Averigua el código de 6 cifras a partir del hash guardado.

    Sirve para comprobar dos cosas a la vez: que el código funciona y que en
    disco NO está el código en claro (solo su hash). Recorrer un millón de
    hashes cortos cuesta alrededor de un segundo."""
    with open(ruta_recuperaciones, encoding="utf-8") as f:
        fila = json.load(f).get(email.lower())
    if not fila:
        return None, None
    objetivo = fila["hash"]
    for n in range(1000000):
        cand = "%06d" % n
        if hashlib.sha256(cand.encode()).hexdigest() == objetivo:
            return cand, fila
    return None, fila


# ================================================================== pruebas
class PruebasServidor(unittest.TestCase):
    """Pruebas de extremo a extremo contra un servidor real."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.puerto = cls.srv.puerto
        cls.anon = Cliente(cls.puerto)
        cls.admin = Cliente(cls.puerto)
        estado, js = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert estado == 200, "no se pudo entrar como admin: %s" % js
        cls.n = 0

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def nombre(self):
        """Usuario único por prueba, para que las pruebas no se estorben."""
        PruebasServidor.n += 1
        return "usu%d" % PruebasServidor.n

    def usuario_nuevo(self, email=None, clave="clave-inicial-1"):
        nom = self.nombre()
        estado, js = self.anon.registrar(nom, clave, email or (nom + "@ejemplo.com"))
        self.assertEqual(estado, 200, js)
        c = Cliente(self.puerto)
        return nom, c

    # ------------------------------------------------------------- estado
    def test_estado_version_coincide_con_el_fichero(self):
        with open(os.path.join(BASE, "version.txt"), encoding="utf-8") as f:
            esperada = f.read().strip()
        estado, js = self.anon.get("/api/estado")
        self.assertEqual(estado, 200)
        self.assertEqual(js["version"], esperada)
        self.assertFalse(js["conectado"])
        self.assertIsNone(js["usuario"])

    def test_biblioteca_publica_y_sembrada(self):
        estado, js = self.anon.get("/api/biblioteca")
        self.assertEqual(estado, 200)
        self.assertGreaterEqual(len(js["canciones"]), 3)
        self.assertIn("titulo", js["canciones"][0])

    # ------------------------------------------- datos que nunca se sirven
    def test_no_sirve_ficheros_de_datos(self):
        # La base se crea al arrancar; si no existiera, la prueba sigue valendo
        # porque el 403 llega antes de mirar el disco.
        for ruta in ("/datos/", "/datos/usuarios.json", "/servidor.py",
                     "/datos/soundds.db", "/datos/recuperaciones.json",
                     "/datos/smtp.json"):
            estado, js = self.anon.get(ruta)
            self.assertEqual(estado, 403, "%s devolvió %s" % (ruta, estado))
            self.assertNotIn("_crudo", js, "%s devolvió contenido" % ruta)

    def test_no_sirve_datos_con_rutas_disfrazadas(self):
        """El navegador y `curl` pueden disfrazar la ruta: %2F es una barra.

        Si el filtro mira solo la ruta tal cual, `/datos%2Fusuarios.json`
        cuela y el servidor acaba sirviendo las credenciales."""
        for ruta in ("/datos%2Fusuarios.json", "/datos%2fsoundds.db",
                     "/./datos/usuarios.json", "/datos/../datos/usuarios.json",
                     "//datos/usuarios.json", "/datos/letras/t1.lrc"):
            estado, js = self.anon.get(ruta)
            self.assertEqual(estado, 403, "%s devolvió %s" % (ruta, estado))
            self.assertNotIn("_crudo", js, "%s filtró contenido" % ruta)

    # ------------------------------------------------------------- acceso
    def test_login_con_clave_malas(self):
        for usuario, clave in (("admin", "no-la-tengo"), ("no-existe", "loquesea"),
                               ("", "")):
            estado, js = self.anon.entrar(usuario, clave)
            self.assertEqual(estado, 401, "%r devolvió %s" % ((usuario, clave), estado))
            self.assertEqual(js["error"], "usuario o clave incorrectos")

    def test_login_correcto_galleta_httponly(self):
        nom, c = self.usuario_nuevo()
        estado, js = c.entrar(nom, "clave-inicial-1")
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"])
        self.assertEqual(js["usuario"], nom)
        # la cookie debe ser httpOnly, SameSite y de 30 días
        conn = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=10)
        conn.request("POST", "/api/entrar",
                     body=json.dumps({"usuario": nom, "clave": "clave-inicial-1"}),
                     headers={"Content-Type": "application/json"})
        r = conn.getresponse()
        r.read()
        cookie = r.getheader("Set-Cookie") or ""
        conn.close()
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Lax", cookie)
        self.assertIn("Max-Age=2592000", cookie)   # 30 días
        self.assertTrue(cookie.startswith("soundds_sesion="))

    def test_api_protegida_sin_sesion(self):
        for metodo, ruta, cuerpo in (
                ("GET", "/api/favoritos", None),
                ("POST", "/api/historial", {"cancion": "t1", "segundos": 3}),
                ("POST", "/api/clave", {"actual": "x", "nueva": "xxxxxxxx"}),
                ("GET", "/api/admin/usuarios", None),
                ("POST", "/api/admin/config", {"letras_internet": False}),
                ("GET", "/api/letra?cancion=t1", None)):
            estado, js = self.anon.pedir(metodo, ruta, cuerpo)
            self.assertEqual(estado, 401, "%s %s devolvió %s" % (metodo, ruta, estado))

    def test_sesion_caducada_no_vale(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        self.assertEqual(c.get("/api/favoritos")[0], 200)
        # caducar a mano SOLO las sesiones de ese usuario (si se caducan
        # todas, se llevarían por delante las de las demás pruebas)
        with open(self.srv.ruta_datos("usuarios.json"), encoding="utf-8") as f:
            uid = [u for u in json.load(f)["usuarios"] if u["usuario"] == nom][0]["id"]
        db = sqlite3.connect(self.srv.ruta_datos("soundds.db"))
        db.execute("UPDATE sesiones SET expira_en=1 WHERE usuario_id=?", (uid,))
        db.commit()
        db.close()
        estado, js = c.get("/api/favoritos")
        self.assertEqual(estado, 401, js)

    # ---------------------------------------------------------- registro
    def test_registro_validaciones(self):
        self.assertEqual(self.anon.registrar("ab", "clave-larga-1")[0], 400)
        self.assertEqual(self.anon.registrar("ñaño", "clave-larga-1")[0], 400)
        self.assertEqual(self.anon.registrar("valido1", "1234567")[0], 400)
        estado, _ = self.anon.registrar("valido1", "clave-larga-1")
        self.assertEqual(estado, 200)
        self.assertEqual(self.anon.registrar("valido1", "clave-larga-1")[0], 400)

    def test_registro_no_puede_autoascender_a_admin(self):
        """El formulario de registro es público: si respeta el rol que llega

        en el cuerpo, cualquiera se crea una cuenta de administrador."""
        nom = self.nombre()
        estado, _ = self.anon.registrar(nom, "clave-larga-1",
                                        "asc@ejemplo.com", rol="admin")
        self.assertEqual(estado, 200)
        with open(self.srv.ruta_datos("usuarios.json"), encoding="utf-8") as f:
            usuarios = {u["usuario"]: u for u in json.load(f)["usuarios"]}
        self.assertEqual(usuarios[nom]["rol"], "familiar")

    def test_administrador_puede_crear_usuario_con_clave_generada(self):
        nom = self.nombre()
        estado, js = self.admin.post("/api/admin/crear-usuario",
                                     {"usuario": nom, "email": ""})
        self.assertEqual(estado, 200, js)
        clave = js["clave_inicial"]
        self.assertGreaterEqual(len(clave), 10)
        self.assertFalse(js["correo_enviado"])   # sin correo no se finge envío
        c = Cliente(self.puerto)
        self.assertEqual(c.entrar(nom, "clave-inicial-1")[0], 401)
        self.assertEqual(c.entrar(nom, clave)[0], 200)

    def test_bloquear_usuario_impede_entrar(self):
        nom, _ = self.usuario_nuevo()
        estado, js = self.admin.post("/api/admin/usuario-estado", {"usuario": nom})
        self.assertEqual(estado, 200, js)
        c = Cliente(self.puerto)
        self.assertEqual(c.entrar(nom, "clave-inicial-1")[0], 401)
        self.admin.post("/api/admin/usuario-estado", {"usuario": nom})
        self.assertEqual(c.entrar(nom, "clave-inicial-1")[0], 200)

    def test_admin_no_se_puede_bloquear_a_si_mismo(self):
        estado, js = self.admin.post("/api/admin/usuario-estado", {"usuario": "admin"})
        self.assertEqual(estado, 200, js)
        estado, js = self.admin.entrar("admin", self.srv.clave_admin)
        self.assertEqual(estado, 200, "el admin se bloqueó a sí mismo")

    def test_admin_rechaza_a_quien_no_lo_es(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        for ruta, cuerpo in (("/api/admin/usuarios", None),
                             ("/api/admin/crear-usuario", {"usuario": "x"}),
                             ("/api/admin/usuario-estado", {"usuario": "admin"}),
                             ("/api/admin/smtp", {"host": "smtp.ejemplo.com"}),
                             ("/api/admin/config", {"letras_internet": False}),
                             ("/api/admin/resembrar", None),
                             ("/api/admin/probar-correo", None)):
            estado, js = c.post(ruta, cuerpo)
            self.assertEqual(estado, 403, "%s devolvió %s" % (ruta, estado))
            self.assertEqual(js["error"], "solo administración")

    # ------------------------------------------------------- recuperación
    def test_recuperacion_codigo_de_un_solo_uso(self):
        nom, _ = self.usuario_nuevo(email="rec@ejemplo.com")
        estado, js = self.anon.post("/api/recordar", {"email": "rec@ejemplo.com"})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"])
        self.assertFalse(js["correo"])   # sin SMTP no se finge el envío

        # el código solo vive como hash: se recomprueba así
        ruta = self.srv.ruta_datos("recuperaciones.json")
        codigo, fila = codigo_desde_hash(ruta, "rec@ejemplo.com")
        self.assertIsNotNone(codigo, "el código guardado no coincide con ninguno")
        with open(ruta, encoding="utf-8") as f:
            crudo = f.read()
        self.assertNotIn(codigo, crudo, "el código está guardado en claro")

        # usarlo cambia la clave
        estado, js = self.anon.post("/api/restablecer",
                                    {"email": "rec@ejemplo.com", "codigo": codigo,
                                     "clave": "clave-nueva-2"})
        self.assertEqual(estado, 200, js)
        c = Cliente(self.puerto)
        self.assertEqual(c.entrar(nom, "clave-inicial-1")[0], 401)
        self.assertEqual(c.entrar(nom, "clave-nueva-2")[0], 200)

        # y una segunda vez ya no vale
        estado, js = self.anon.post("/api/restablecer",
                                    {"email": "rec@ejemplo.com", "codigo": codigo,
                                     "clave": "otra-clave-3"})
        self.assertEqual(estado, 401, js)

    def test_recuperacion_codigo_caducado(self):
        self.usuario_nuevo(email="cad@ejemplo.com")
        self.anon.post("/api/recordar", {"email": "cad@ejemplo.com"})
        ruta = self.srv.ruta_datos("recuperaciones.json")
        codigo, _ = codigo_desde_hash(ruta, "cad@ejemplo.com")
        with open(ruta, encoding="utf-8") as f:
            d = json.load(f)
        d["cad@ejemplo.com"]["expira"] = time.time() - 1
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(d, f)
        estado, js = self.anon.post("/api/restablecer",
                                    {"email": "cad@ejemplo.com", "codigo": codigo,
                                     "clave": "clave-nueva-2"})
        self.assertEqual(estado, 401, js)

    def test_recordar_no_revela_si_el_correo_existe(self):
        estado1, js1 = self.anon.post("/api/recordar", {"email": "nadie@ejemplo.com"})
        self.usuario_nuevo(email="alguien@ejemplo.com")
        estado2, js2 = self.anon.post("/api/recordar", {"email": "alguien@ejemplo.com"})
        self.assertEqual(estado1, estado2)
        self.assertEqual(js1.get("estado"), js2.get("estado"))
        self.assertEqual(js1.get("estado"), "enviado")

    # ------------------------------------------------------ cambiar clave
    def test_cambiar_clave(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        estado, js = c.post("/api/clave", {"actual": "mal", "nueva": "clave-nueva-2"})
        self.assertEqual(estado, 401, js)
        estado, js = c.post("/api/clave", {"actual": "clave-inicial-1", "nueva": "corta"})
        self.assertEqual(estado, 400, js)
        estado, js = c.post("/api/clave", {"actual": "clave-inicial-1",
                                           "nueva": "clave-nueva-2"})
        self.assertEqual(estado, 200, js)
        estado, _ = c.entrar(nom, "clave-inicial-1")
        self.assertEqual(estado, 401)
        self.assertEqual(c.entrar(nom, "clave-nueva-2")[0], 200)

    # ------------------------------------------------------- favoritos
    def test_favoritos_por_usuario(self):
        nomA, cA = self.usuario_nuevo()
        nomB, cB = self.usuario_nuevo()
        cA.entrar(nomA, "clave-inicial-1")
        cB.entrar(nomB, "clave-inicial-1")
        estado, js = cA.post("/api/favorito", {"cancion": "t1"})
        self.assertEqual(estado, 200)
        self.assertTrue(js["favorito"])
        estado, js = cA.get("/api/favoritos")
        self.assertEqual(js["ids"], ["t1"])
        estado, js = cB.get("/api/favoritos")
        self.assertEqual(js["ids"], [], "un favorito se ve desde otra cuenta")
        # alternar quita
        estado, js = cA.post("/api/favorito", {"cancion": "t1"})
        self.assertFalse(js["favorito"])
        self.assertEqual(cA.get("/api/favoritos")[1]["ids"], [])
        # canción inexistente: no rompe
        cA.post("/api/favorito", {"cancion": "no-existe"})
        self.assertEqual(cA.get("/api/favoritos")[1]["ids"], ["no-existe"])

    # ------------------------------------------------------- historial
    def test_historial_guarda_segundos(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        estado, js = c.post("/api/historial", {"cancion": "t1", "segundos": 41.5})
        self.assertEqual(estado, 200, js)
        db = sqlite3.connect(self.srv.ruta_datos("soundds.db"))
        filas = db.execute("SELECT cancion_id, segundos FROM historial").fetchall()
        db.close()
        self.assertIn(("t1", 41.5), filas)
        self.assertEqual(c.post("/api/historial", {})[0], 200)

    # ---------------------------------------------------------- preferencias
    def test_preferencias_se_guardan(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        estado, js = c.post("/api/preferencias", {"pref": {"idioma": "ca",
                                                           "vista": "lista"}})
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["pref"]["idioma"], "ca")
        self.assertEqual(js["pref"]["vista"], "lista")
        estado, js = c.get("/api/estado")
        self.assertEqual(js["pref"]["idioma"], "ca")

    # ------------------------------------------------------------- letras
    def test_letra_local_del_equipo(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        estado, js = c.get("/api/letra?cancion=t1")
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["origen"], "local")
        self.assertTrue(js["sincronizada"])
        self.assertTrue(js["ejemplo"])       # los temas de prueba se avisan
        self.assertIn("[00:04.00]", js["letra"])

    def test_letra_no_se_inventa_si_no_hay(self):
        """Sin letra en el equipo y con internet desactivado, la respuesta es

        honrada: letra null. No se rellena con texto inventado."""
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        # canción real sin letra en el equipo
        db = sqlite3.connect(self.srv.ruta_datos("soundds.db"))
        db.execute("INSERT OR REPLACE INTO canciones VALUES (?,?,?,?,?,?,?,?)",
                   ("real1", "Canción sin letra", "Artista", "Álbum", 200.0,
                    "real1.mp3", "", "2026-01-01 00:00:00"))
        db.commit()
        db.close()
        self.admin.post("/api/admin/config", {"letras_internet": False})
        estado, js = c.get("/api/letra?cancion=real1")
        self.assertEqual(estado, 200, js)
        self.assertIsNone(js["letra"])
        self.assertIsNone(js["origen"])

    def test_letra_cancion_inexistente(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        estado, js = c.get("/api/letra?cancion=no-existe")
        self.assertEqual(estado, 404, js)

    def test_config_letras_internet(self):
        estado, js = self.admin.post("/api/admin/config", {"letras_internet": False})
        self.assertEqual(estado, 200, js)
        self.assertFalse(js["cfg"]["letras_internet"])
        with open(self.srv.ruta_datos("config.json"), encoding="utf-8") as f:
            self.assertFalse(json.load(f)["letras_internet"])
        estado, js = self.admin.post("/api/admin/config", {"letras_internet": True})
        self.assertTrue(js["cfg"]["letras_internet"])

    # --------------------------------------------------------------- SMTP
    def test_smtp_nunca_devuelve_la_clave(self):
        estado, js = self.admin.post("/api/admin/smtp",
                                     {"host": "smtp.ejemplo.com", "puerto": 587,
                                      "usuario": "yo", "clave": "secreto-compartido"})
        self.assertEqual(estado, 200, js)
        self.assertNotIn("password", js)
        self.assertNotIn("secreto-compartido", json.dumps(js))
        estado, js = self.admin.get("/api/admin/smtp") if False else self.admin.post("/api/admin/smtp", {})
        self.assertEqual(js["host"], "smtp.ejemplo.com")
        self.assertEqual(js["usuario"], "yo")
        self.assertNotIn("password", js)

    def test_probar_correo_sin_correo_de_admin(self):
        estado, js = self.admin.post("/api/admin/probar-correo", {})
        self.assertEqual(estado, 400, js)

    # ------------------------------------------------------------- varias
    def test_ruta_desconocida(self):
        # sin sesión: 401 (no se revela qué rutas existen)
        estado, js = self.anon.post("/api/no-existe", {})
        self.assertEqual(estado, 401, js)
        # con sesión: 404
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        estado, js = c.post("/api/no-existe", {})
        self.assertEqual(estado, 404, js)
        self.assertEqual(js["error"], "ruta desconocida")

    def test_cuerpo_malformado_no_tira_el_servidor(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=10)
        conn.request("POST", "/api/entrar", body="no es json",
                     headers={"Content-Type": "application/json"})
        r = conn.getresponse()
        r.read()
        self.assertEqual(r.status, 401)   # cuerpo ilegible = credenciales malas
        conn.close()
        self.assertEqual(self.anon.get("/api/estado")[0], 200)


# ========================================================= pruebas unitarias
class PruebasLetraInternet(unittest.TestCase):
    """La búsqueda en lrclib, sin red: se sustituye urlopen por una respuesta

    de mentira. Así se prueba el camino (y sus caídas) sin depender de que

    internet funcione en el momento de pasar la suite."""

    class FakeResp:
        def __init__(self, datos):
            self._datos = json.dumps(datos).encode("utf-8")

        def read(self):
            return self._datos

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def test_devuelve_letra_sincronizada(self):
        resp = {"trackName": "Bohemian Rhapsody", "syncedLyrics": "[00:01.00]Hola\n"}
        with mock.patch("urllib.request.urlopen",
                        return_value=self.FakeResp(resp)):
            self.assertEqual(servidor.letra_internet("Bohemian Rhapsody",
                                                     "Queen", 354),
                             "[00:01.00]Hola\n")

    def test_si_no_hay_sincronizada_busca_y_usa_plana(self):
        resp = {"trackName": "Sin sync", "syncedLyrics": None}
        busqueda = [{"syncedLyrics": None, "plainLyrics": "una\nestrofa"},
                    {"syncedLyrics": None, "plainLyrics": "otra"}]

        def falso(req, timeout=None):
            if "/api/get" in req.full_url:
                return self.FakeResp(resp)
            return self.FakeResp(busqueda)

        with mock.patch("urllib.request.urlopen", side_effect=falso):
            self.assertEqual(servidor.letra_internet("Sin sync", "Nadie", 100),
                             "una\nestrofa")

    def test_sin_red_devuelve_none(self):
        def falso(req, timeout=None):
            raise OSError("sin red")
        with mock.patch("urllib.request.urlopen", side_effect=falso):
            self.assertIsNone(servidor.letra_internet("X", "Y", 1))


class PruebasHash(unittest.TestCase):
    def test_hash_estable_y_distinto_por_sal(self):
        a = servidor.hash_clave("clave-secreta-1", "00" * 16)
        b = servidor.hash_clave("clave-secreta-1", "00" * 16)
        c = servidor.hash_clave("clave-secreta-1", "11" * 16)
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)
        self.assertTrue(servidor.verificar_clave("clave-secreta-1", "00" * 16, a))
        self.assertFalse(servidor.verificar_clave("otra-cosa-999", "00" * 16, a))

    def test_version_del_modulo(self):
        with open(os.path.join(BASE, "version.txt"), encoding="utf-8") as f:
            self.assertEqual(servidor.version(), f.read().strip())


if __name__ == "__main__":
    try:
        unittest.main(verbosity=2, exit=False)
    finally:
        shutil.rmtree(TMP, ignore_errors=True)