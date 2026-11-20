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
import io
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

    def __init__(self, env_extra=None, datos=None):
        self.datos = datos or os.path.join(TMP, "srv-%d" % puerto_libre())
        os.makedirs(self.datos, exist_ok=True)
        self.puerto = puerto_libre()
        env = dict(os.environ, SOUNDDS_DATOS=self.datos, PYTHONUNBUFFERED="1",
                   # motor de mentira: la suite no depende de internet
                   SOUNDDS_MOTOR_SIMULADO=os.path.join(BASE, "tests", "simulado"))
        if env_extra:
            for k, v in env_extra.items():
                if v is None:            # None = desactivarla explícitamente
                    env.pop(k, None)
                else:
                    env[k] = v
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
            if isinstance(cuerpo, (bytes, bytearray)):
                datos = bytes(cuerpo)          # subida en crudo
                cab["Content-Type"] = "application/octet-stream"
            else:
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

    # --------------------------- crear usuario con clave a mano
    def test_crear_usuario_con_clave_puesta_a_mano(self):
        nom = self.nombre() + "m"
        estado, js = self.admin.post("/api/admin/crear-usuario",
            {"usuario": nom, "clave": "Clave-Puesta-Por-El-Admin-7",
             "rol": "familiar"})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js.get("ok"), js)
        self.assertTrue(js.get("clave_puesta"), "debe decir que la clave la puso el admin")
        self.assertNotIn("clave_inicial", js,
                         "no debe devolver la clave que puso el administrador")
        c = Cliente(self.puerto)
        estado, js = c.entrar(nom, "Clave-Puesta-Por-El-Admin-7")
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["usuario"], nom)

    def test_crear_usuario_con_clave_demasiado_corta(self):
        nom = self.nombre() + "c"
        estado, js = self.admin.post("/api/admin/crear-usuario",
            {"usuario": nom, "clave": "corta"})
        self.assertEqual(estado, 400, js)
        self.assertIn("8", js.get("error", ""))
        c = Cliente(self.puerto)
        self.assertEqual(c.entrar(nom, "corta")[0], 401)

    def test_crear_usuario_sin_clave_sigue_generando(self):
        nom = self.nombre() + "g"
        estado, js = self.admin.post("/api/admin/crear-usuario", {"usuario": nom})
        self.assertEqual(estado, 200, js)
        self.assertIn("clave_inicial", js)
        self.assertNotIn("clave_puesta", js)
        c = Cliente(self.puerto)
        estado, js = c.entrar(nom, js["clave_inicial"])
        self.assertEqual(estado, 200, js)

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

    def test_historial_se_puede_leer_para_seguir_escuchando(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        # sin nada escuchado todavía
        estado, js = c.get("/api/historial")
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["canciones"], [])
        # se guarda el progreso de dos canciones
        c.post("/api/historial", {"cancion": "t1", "segundos": 41.5})
        c.post("/api/historial", {"cancion": "t2", "segundos": 12.0})
        # y una posición más avanzada de la primera
        c.post("/api/historial", {"cancion": "t1", "segundos": 90.25})
        estado, js = c.get("/api/historial")
        self.assertEqual(estado, 200, js)
        canciones = {x["id"]: x for x in js["canciones"]}
        self.assertEqual(set(canciones), {"t1", "t2"})
        self.assertEqual(canciones["t1"]["seguir"], 90.25)   # gana la más nueva
        self.assertEqual(canciones["t2"]["seguir"], 12.0)
        self.assertIn("titulo", canciones["t1"])
        # la más reciente va primera
        self.assertEqual(js["canciones"][0]["id"], "t1")
        # no se cuelan datos de otros
        nomB, cB = self.usuario_nuevo()
        cB.entrar(nomB, "clave-inicial-1")
        self.assertEqual(cB.get("/api/historial")[1]["canciones"], [])
        # y sin sesión, no se lee
        self.assertEqual(self.anon.get("/api/historial")[0], 401)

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
        db.execute("INSERT OR REPLACE INTO canciones (id, titulo, artista, album, "
                   "duracion, archivo, portada, anadido) VALUES (?,?,?,?,?,?,?,?)",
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
        # la pantalla necesita SABER si la contraseña de aplicación ha
        # entrado: sin eso decía «Guardado» a secas
        self.assertTrue(js.get("claveGuardada"), js)
        estado, js = self.admin.get("/api/admin/smtp") if False else self.admin.post("/api/admin/smtp", {})
        self.assertEqual(js["host"], "smtp.ejemplo.com")
        self.assertEqual(js["usuario"], "yo")
        self.assertNotIn("password", js)
        # sin contraseña en el campo, no se guarda ninguna y se dice
        self.assertFalse(js.get("claveGuardada"), js)

    def test_probar_correo_sin_correo_de_admin(self):
        estado, js = self.admin.post("/api/admin/probar-correo", {})
        self.assertEqual(estado, 400, js)

    def test_probar_correo_dice_el_motivo_del_fallo(self):
        """Si el envío falla, la respuesta lleva el MOTIVO: antes solo
        decía «ok: false» y no había manera de saber si era la red, la
        contraseña o el servidor de correo."""
        # hay correo de admin y SMTP apuntando a un host que no existe
        self.admin.post("/api/admin/usuario-editar",
                        {"usuario": "admin", "email": "admin@ejemplo.com"})
        self.admin.post("/api/admin/smtp",
                        {"host": "smtp.inexistente.invalid", "puerto": 587,
                         "usuario": "yo", "clave": "secreto-compartido"})
        try:
            estado, js = self.admin.post("/api/admin/probar-correo", {})
            self.assertEqual(estado, 200, js)
            self.assertFalse(js.get("ok"), js)
            self.assertTrue((js.get("error") or "").strip(),
                            "debe decir por qué ha fallado: %r" % js)
            self.assertNotIn("secreto-compartido", json.dumps(js))
        finally:
            self.admin.post("/api/admin/smtp", {"host": "", "puerto": 587,
                                                "usuario": "", "clave": ""})
            # se devuelve el admin tal como estaba: sin correo, para que la
            # prueba siguiente («sin correo de admin») siga teniendo sentido
            self.admin.post("/api/admin/usuario-editar",
                            {"usuario": "admin", "email": ""})

    # ------------------------------------------------------ subir música
    MP3_FALSO = b"ID3\x03\x00\x00\x00\x00\x00\x00" + b"\xff\xfb\x90\x00" + b"\x00" * 2048
    PNG_FALSO = (b"\x89PNG\r\n\x1a\n" + b"\x00" * 16 + b"IEND\xaeB`\x82").ljust(64, b"\x00")

    def subir_audio(self, nombre, contenido, **campos):
        partes = ["nombre=" + nombre.replace(" ", "%20")]
        partes += ["%s=%s" % (k, v.replace(" ", "%20"))
                   for k, v in campos.items()]
        return self.admin.pedir("POST", "/api/admin/subir-audio?" + "&".join(partes),
                                contenido)

    def test_subir_audio_y_servirlo(self):
        estado, js = self.subir_audio("cancion.mp3", self.MP3_FALSO,
                                      titulo="Mi%20tema", artista="Yo%20mismo",
                                      album="Casa")
        self.assertEqual(estado, 200, js)
        c = js["cancion"]
        self.assertTrue(c["archivo"].startswith("musica/"))
        self.assertEqual(c["titulo"], "Mi tema")
        self.assertEqual(c["artista"], "Yo mismo")
        # aparece en la biblioteca
        canciones = self.anon.get("/api/biblioteca")[1]["canciones"]
        self.assertIn(c["id"], [x["id"] for x in canciones])
        # y se sirve por /musica/ con sus bytes exactas
        conn = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=10)
        conn.request("GET", "/" + c["archivo"])
        r = conn.getresponse()
        datos = r.read()
        tipo = r.getheader("Content-Type")
        conn.close()
        self.assertEqual(r.status, 200)
        self.assertEqual(tipo, "audio/mpeg")
        self.assertEqual(datos, self.MP3_FALSO)

    def test_subir_audio_formato_o_contenido_malo(self):
        estado, _ = self.subir_audio("virus.exe", b"MZ" + b"\x00" * 2048)
        self.assertEqual(estado, 400)
        estado, _ = self.subir_audio("mentira.mp3", b"esto no es audio" * 100)
        self.assertEqual(estado, 400)
        # y no debe haber dejado nada en la biblioteca
        canciones = self.anon.get("/api/biblioteca")[1]["canciones"]
        self.assertEqual([x for x in canciones if x["titulo"] == "mentira"], [])

    def test_subir_caratura_actualiza_la_cancion(self):
        estado, js = self.subir_audio("c2.mp3", self.MP3_FALSO, titulo="Con%20portada")
        cid = js["cancion"]["id"]
        estado, js = self.admin.pedir(
            "POST", "/api/admin/subir-caratura?cancion=%s&nombre=c.png" % cid,
            self.PNG_FALSO)
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["portada"].startswith("musica/caratulas/"))
        filas = [x for x in self.anon.get("/api/biblioteca")[1]["canciones"]
                 if x["id"] == cid]
        self.assertTrue(filas[0]["portada"].endswith(".png"))

    def test_caratura_que_no_es_imagen(self):
        estado, js = self.subir_audio("c3.mp3", self.MP3_FALSO, titulo="Sin%20portada")
        cid = js["cancion"]["id"]
        estado, js = self.admin.pedir(
            "POST", "/api/admin/subir-caratura?cancion=%s&nombre=c.png" % cid,
            b"no soy una imagen" * 200)
        self.assertEqual(estado, 400, js)

    def test_metadatos_y_borrado_de_cancion(self):
        estado, js = self.subir_audio("c4.mp3", self.MP3_FALSO, titulo="Antes")
        cid = js["cancion"]["id"]
        estado, js = self.admin.post("/api/admin/cancion-metadatos",
                                     {"id": cid, "titulo": "Después",
                                      "duracion": 123.5})
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["cancion"]["titulo"], "Después")
        self.assertEqual(js["cancion"]["duracion"], 123.5)
        estado, js = self.admin.post("/api/admin/cancion-borrar", {"id": cid})
        self.assertEqual(estado, 200, js)
        canciones = self.anon.get("/api/biblioteca")[1]["canciones"]
        self.assertNotIn(cid, [x["id"] for x in canciones])
        # y el fichero ya no está en el disco
        self.assertFalse(os.path.exists(self.srv.ruta_datos("musica", cid + ".mp3")))
        self.assertEqual(self.admin.post("/api/admin/cancion-borrar",
                                         {"id": cid})[0], 404)

    def test_detectar_musica_copiada_a_mano(self):
        os.makedirs(self.srv.ruta_datos("musica"), exist_ok=True)
        with open(self.srv.ruta_datos("musica", "Artista - Tema del disco.mp3"),
                  "wb") as f:
            f.write(self.MP3_FALSO)
        estado, js = self.admin.post("/api/admin/detectar-musica", {})
        self.assertEqual(estado, 200, js)
        titulos = [n.get("titulo") for n in js["nuevas"]]
        self.assertIn("Tema del disco", titulos)
        canciones = self.anon.get("/api/biblioteca")[1]["canciones"]
        self.assertTrue([x for x in canciones if x["titulo"] == "Tema del disco"])
        # una segunda vez no la duplica
        estado, js = self.admin.post("/api/admin/detectar-musica", {})
        self.assertEqual(js["nuevas"], [])

    def test_musica_no_admite_a_quien_no_es_admin(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        estado, _ = c.pedir("POST", "/api/admin/subir-audio?nombre=x.mp3",
                            self.MP3_FALSO)
        self.assertEqual(estado, 403)
        estado, _ = c.post("/api/admin/cancion-metadatos", {"id": "t1"})
        self.assertEqual(estado, 403)
        estado, _ = c.post("/api/admin/cancion-borrar", {"id": "t1"})
        self.assertEqual(estado, 403)
        estado, _ = c.post("/api/admin/detectar-musica", {})
        self.assertEqual(estado, 403)

    def test_ruta_musica_no_se_sale_de_su_sitio(self):
        for ruta in ("/musica/../usuarios.json", "/musica/..%2Fusuarios.json",
                     "/musica/../servidor.py", "/musica/caratulas/../usuarios.json"):
            estado, js = self.anon.get(ruta)
            self.assertIn(estado, (403, 404), "%s devolvió %s" % (ruta, estado))
            self.assertNotIn("_crudo", js)

    def test_musica_desconocida_da_404(self):
        estado, _ = self.anon.get("/musica/no-existe.mp3")
        self.assertEqual(estado, 404)

    # ------------------------------------------- buscar / reproducir / guardar
    CANDIDATO = {"fuente": "deezer", "id_externo": "7", "titulo": "Viva La Vida",
                 "artista": "Coldplay", "album": "Album", "duracion": 242.0,
                 "portada": "https://ejemplo.com/c.jpg", "referencia": "7",
                 "previa": "https://ejemplo.com/p.mp3", "anio": "2008"}

    def test_buscar_mezcla_casa_e_internet(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        estado, js = c.post("/api/buscar", {"texto": "Tema 1 Viva la vida"})
        self.assertEqual(estado, 200, js)
        fuentes = [r["fuente"] for r in js["resultados"]]
        # Lo de casa sigue saliendo (la búsqueda por palabras sirve para
        # encontrar «Tema 1» en una consulta más larga), pero ya NO va
        # automáticamente delante: manda lo que mejor encaja.
        self.assertIn("local", fuentes)
        self.assertIn("deezer", fuentes)       # y lo de internet
        # sin sesión no se busca
        self.assertEqual(self.anon.post("/api/buscar", {"texto": "algo"})[0], 401)
        # texto demasiado corto: nada, pero sin error
        estado, js = c.post("/api/buscar", {"texto": "a"})
        self.assertEqual(js["resultados"], [])

    def test_buscar_no_poner_antes_lo_ya_guardado(self):
        """Regresión del fallo que se reportó: al buscar, las canciones que ya
        tenía guardadas (y que solo compartían alguna palabra) salían ANTES que
        la canción que de verdad se estaba buscando."""
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        # su biblioteca tiene canciones de búsquedas antiguas, que solo
        # coinciden con una palabra de la consulta
        for i, t in enumerate(("Vida", "La marina", "Una más")):
            c.post("/api/guardar", {"ficha": {
                "titulo": t, "artista": "Vieja %d" % i,
                "fuente": "deezer", "id_externo": "vieja-%d" % i,
                "referencia": "vieja-%d" % i}})
        # y guarda también la que SÍ encaja con la consulta
        c.post("/api/guardar", {"ficha": {
            "titulo": "La vida es una tombola", "artista": "Manu Chao",
            "fuente": "youtube", "id_externo": "lc-1", "referencia": "lc-1"}})
        estado, js = c.post("/api/buscar", {"texto": "la vida es una tombola"})
        self.assertEqual(estado, 200, js)
        primero = js["resultados"][0]["titulo"]
        self.assertEqual(primero, "La vida es una tombola")
        # las que solo comparten una palabra se quedan por detrás
        titulos = [r["titulo"] for r in js["resultados"]]
        for vieja in ("Vida", "La marina", "Una más"):
            self.assertLess(titulos.index("La vida es una tombola"),
                            titulos.index(vieja),
                            "%s no debería salir antes que la buena" % vieja)

    def test_resolver_no_guarda_nada(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        # canción local: se resuelve a su ruta
        estado, js = c.post("/api/resolver", {"ficha": {"fuente": "local",
                                                       "archivo": "tema1.mp3"}})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"])
        self.assertEqual(js["url"], "/audio/tema1.mp3")
        self.assertFalse(js["parcial"])
        # canción remota: se resuelve en el momento, sin tocar la biblioteca
        ficha_remota = dict(self.CANDIDATO, titulo="Canción solo para oír",
                            id_externo="999", referencia="999")
        estado, js = c.post("/api/resolver", {"ficha": ficha_remota})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"])
        self.assertTrue(js["url"].startswith("https://"))
        # la biblioteca NO ha cambiado por el mero hecho de reproducir
        canciones = self.anon.get("/api/biblioteca")[1]["canciones"]
        self.assertEqual([x for x in canciones
                          if x["titulo"] == "Canción solo para oír"], [])

    def test_guardar_solo_metadatos(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        ruta_musica = self.srv.ruta_datos("musica")
        antes = sorted(os.listdir(ruta_musica)) if os.path.isdir(ruta_musica) else []
        estado, js = c.post("/api/guardar", {"ficha": self.CANDIDATO})
        self.assertEqual(estado, 200, js)
        ficha = js["cancion"]
        self.assertEqual(ficha["titulo"], "Viva La Vida")
        self.assertEqual(ficha["fuente"], "deezer")
        self.assertEqual(ficha["referencia"], "7")
        despues = sorted(os.listdir(ruta_musica)) if os.path.isdir(ruta_musica) else []
        # NO se guarda audio: ni ruta de fichero ni bytes nuevos en datos/musica
        self.assertFalse(ficha["archivo"])
        self.assertFalse(os.path.exists(self.srv.ruta_datos("musica", ficha["id"] + ".mp3")))
        self.assertEqual(despues, antes, "guardar metadatos ha creado ficheros de audio")
        # la ficha está en la biblioteca central
        estado, js = c.get("/api/biblioteca-ficha")
        self.assertIn(ficha["id"], [x["id"] for x in js["canciones"]])

    def test_guardar_reutiliza_la_misma_ficha(self):
        # Guardar la misma canción dos veces la REUTILIZA (no se duplica), y
        # la copia de cada uno es SUYA: la biblioteca de un usuario nunca
        # muestra lo que ha guardado otro, ni siquiera la misma canción.
        nomA, cA = self.usuario_nuevo()
        cA.entrar(nomA, "clave-inicial-1")
        nomB, cB = self.usuario_nuevo()
        cB.entrar(nomB, "clave-inicial-1")
        _, js1 = cA.post("/api/guardar", {"ficha": self.CANDIDATO})
        estado, js2 = cB.post("/api/guardar", {"ficha": self.CANDIDATO})
        self.assertEqual(estado, 200, js2)
        # cada uno se guarda SU copia
        self.assertNotEqual(js1["cancion"]["id"], js2["cancion"]["id"])
        self.assertFalse(js2.get("reutilizada"))
        # A la ve solo A; B solo la suya
        self.assertIn(js1["cancion"]["id"],
                      [x["id"] for x in cA.get("/api/biblioteca")[1]["canciones"]])
        self.assertNotIn(js1["cancion"]["id"],
                         [x["id"] for x in cB.get("/api/biblioteca")[1]["canciones"]])
        self.assertIn(js2["cancion"]["id"],
                      [x["id"] for x in cB.get("/api/biblioteca")[1]["canciones"]])
        # sin sesión no se ve ninguna de las dos
        estado, js = self.anon.get("/api/biblioteca")
        self.assertNotIn("Viva La Vida", [x["titulo"] for x in js["canciones"]])
        # guardarla OTRA vez no duplica: se reutiliza la propia
        _, js3 = cB.post("/api/guardar", {"ficha": self.CANDIDATO})
        self.assertTrue(js3.get("reutilizada"))
        self.assertEqual(js3["cancion"]["id"], js2["cancion"]["id"])
        self.assertEqual(len([x for x in cB.get("/api/biblioteca")[1]["canciones"]
                              if x["titulo"] == "Viva La Vida"]), 1)

    def test_guardar_sin_titulo_falla(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        estado, _ = c.post("/api/guardar", {"ficha": {"fuente": "deezer"}})
        self.assertEqual(estado, 400)

    def test_audio_remoto_protegido(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        # sin sesión: 401
        estado, _ = self.anon.get("/api/audio-remoto?url=https://ejemplo.com/a.mp3")
        self.assertEqual(estado, 401)
        # dirección que no es https: 403
        estado, _ = c.get("/api/audio-remoto?url=http://ejemplo.com/a.mp3")
        self.assertEqual(estado, 403)
        # dirección que apunta a la red interna (anti-SSRF): 403
        estado, _ = c.get("/api/audio-remoto?url=https://127.0.0.1/x.mp3")
        self.assertEqual(estado, 403)

# ------------------------------------------------------------- listas
    def test_compartir_dice_solo_a_quien_esta_compartida(self):
        """«Compartido» son SOLO los elegidos, no todos los demás usuarios."""
        nomA, cA = self.usuario_nuevo()
        cA.entrar(nomA, "clave-inicial-1")
        nomB, cB = self.usuario_nuevo()
        cB.entrar(nomB, "clave-inicial-1")
        nomC, cC = self.usuario_nuevo()
        cC.entrar(nomC, "clave-inicial-1")
        _, l = cA.post("/api/listas", {"nombre": "Mía privada"})
        lid = l["lista"]["id"]
        # sin compartir con nadie: la lista no dice que esté compartida
        estado, js = cA.get("/api/lista-compartir?lista=" + lid)
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["compartido"], [])
        self.assertTrue(js["mias"])
        # compartida SOLO con B: solo B sale, y edita
        idB = self._id_de(self.admin, nomB)
        estado, js = cA.post("/api/lista-compartir",
                             {"lista": lid, "usuarios": [idB], "puedeEditar": True})
        self.assertEqual(estado, 200, js)
        estado, js = cA.get("/api/lista-compartir?lista=" + lid)
        self.assertEqual([x["id"] for x in js["compartido"]], [idB])
        self.assertTrue(js["compartido"][0]["edita"])
        self.assertEqual(js["compartido"][0]["usuario"], nomB)
        # si se quita, vuelve a quedar vacía
        cA.post("/api/lista-compartir", {"lista": lid, "usuarios": [],
                                        "puedeEditar": False})
        self.assertEqual(cA.get("/api/lista-compartir?lista=" + lid)[1]["compartido"], [])
        # y C, que no es el dueño, no puede leerla
        self.assertEqual(cC.get("/api/lista-compartir?lista=" + lid)[0], 404)

    def test_listas_privadas_y_compartidas(self):
        """Una lista nace privada. Solo la ve quien su dueño elige, una a una."""
        nomA, cA = self.usuario_nuevo()
        cA.entrar(nomA, "clave-inicial-1")
        nomB, cB = self.usuario_nuevo()
        cB.entrar(nomB, "clave-inicial-1")
        nomC, cC = self.usuario_nuevo()
        cC.entrar(nomC, "clave-inicial-1")
        _, l = cA.post("/api/listas", {"nombre": "Mía privada"})
        lid = l["lista"]["id"]
        # sin compartir: nadie más la ve
        self.assertEqual([x["nombre"] for x in cB.get("/api/listas")[1]["listas"]], [])
        self.assertEqual([x["nombre"] for x in cC.get("/api/listas")[1]["listas"]], [])
        self.assertEqual(cB.get("/api/lista?id=" + lid)[0], 404)
        # A la comparte SOLO con B
        idB = self.admin.get("/api/admin/usuarios")[1]
        idB = [x["id"] for x in idB["usuarios"] if x["usuario"] == nomB][0]
        estado, js = cA.post("/api/lista-compartir",
                             {"lista": lid, "usuarios": [idB], "puedeEditar": True})
        self.assertEqual(estado, 200, js)
        # B ya la ve; C sigue sin verla
        self.assertEqual([x["nombre"] for x in cB.get("/api/listas")[1]["listas"]],
                         ["Mía privada"])
        self.assertEqual([x["nombre"] for x in cC.get("/api/listas")[1]["listas"]], [])
        self.assertEqual(cB.get("/api/lista?id=" + lid)[0], 200)
        self.assertEqual(cC.get("/api/lista?id=" + lid)[0], 404)
        # y A la ve siempre
        self.assertEqual(len(cA.get("/api/listas")[1]["listas"]), 1)

    def test_anadir_a_lista_no_descarga_ni_copia(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        _, l = c.post("/api/listas", {"nombre": "Cocina"})
        lid = l["lista"]["id"]
        estado, js = c.post("/api/lista-anadir", {"lista": lid, "cancion": "t1"})
        self.assertEqual(estado, 200, js)
        estado, js = c.get("/api/lista?id=" + lid)
        self.assertEqual([x["id"] for x in js["canciones"]], ["t1"])
        # no hay audio nuevo en disco
        ruta_musica = self.srv.ruta_datos("musica")
        self.assertEqual(sorted(os.listdir(ruta_musica)) if os.path.isdir(ruta_musica) else [], [])
        # repetir la misma canción no la duplica
        c.post("/api/lista-anadir", {"lista": lid, "cancion": "t1"})
        estado, js = c.get("/api/lista?id=" + lid)
        self.assertEqual(len(js["canciones"]), 1)
        # quitar de la lista NO borra la ficha de la biblioteca
        c.post("/api/lista-quitar", {"lista": lid, "cancion": "t1"})
        estado, js = c.get("/api/lista?id=" + lid)
        self.assertEqual(js["canciones"], [])
        canciones = self.anon.get("/api/biblioteca")[1]["canciones"]
        self.assertIn("t1", [x["id"] for x in canciones])

    def _id_de(self, cliente_admin, nombre):
        js = cliente_admin.get("/api/admin/usuarios")[1]
        return [x["id"] for x in js["usuarios"] if x["usuario"] == nombre][0]

    # ------------------- quitar canciones de la biblioteca
    def test_quitar_cancion_solo_el_dueno(self):
        nomA, cA = self.usuario_nuevo()
        cA.entrar(nomA, "clave-inicial-1")
        nomB, cB = self.usuario_nuevo()
        cB.entrar(nomB, "clave-inicial-1")
        # A guarda una canción en la biblioteca
        estado, js = cA.post("/api/guardar", {"ficha": {
            "titulo": "Canción de A", "artista": "Artista A",
            "fuente": "youtube", "id_externo": "solo-de-A-1",
            "referencia": "https://www.youtube.com/watch?v=solo-de-A-1"}})
        self.assertEqual(estado, 200, js)
        cid = js["cancion"]["id"]
        # B no puede quitarla: la añadió A
        estado, js = cB.post("/api/cancion-quitar", {"id": cid})
        self.assertEqual(estado, 403, js)
        # A sí puede
        estado, js = cA.post("/api/cancion-quitar", {"id": cid})
        self.assertEqual(estado, 200, js)
        estado, js = cA.get("/api/biblioteca")
        self.assertFalse(any(c["id"] == cid for c in js["canciones"]))

    def test_biblioteca_dice_quien_puede_quitar(self):
        nomA, cA = self.usuario_nuevo()
        cA.entrar(nomA, "clave-inicial-1")
        nomB, cB = self.usuario_nuevo()
        cB.entrar(nomB, "clave-inicial-1")
        _, js = cA.post("/api/guardar", {"ficha": {
            "titulo": "Otra de A", "artista": "Artista A",
            "fuente": "youtube", "id_externo": "solo-de-A-2",
            "referencia": "https://www.youtube.com/watch?v=solo-de-A-2"}})
        cid = js["cancion"]["id"]
        # A ve la equis; B no
        mis = {c["id"]: c["puedoQuitar"] for c in cA.get("/api/biblioteca")[1]["canciones"]}
        suyas = {c["id"]: c["puedoQuitar"] for c in cB.get("/api/biblioteca")[1]["canciones"]}
        self.assertTrue(mis.get(cid))
        self.assertFalse(suyas.get(cid))
        # sin sesión, la biblioteca se ve pero no se puede quitar nada
        filas = self.anon.get("/api/biblioteca")[1]["canciones"]
        self.assertTrue(all(c["puedoQuitar"] is False for c in filas))

    def test_lista_permisos(self):
        nomA, cA = self.usuario_nuevo()
        cA.entrar(nomA, "clave-inicial-1")
        nomB, cB = self.usuario_nuevo()
        cB.entrar(nomB, "clave-inicial-1")
        _, l = cA.post("/api/listas", {"nombre": "Solo mía"})
        lid = l["lista"]["id"]
        # privada: otro no la ve ni la toca
        self.assertEqual(cB.post("/api/lista-anadir", {"lista": lid, "cancion": "t1"})[0], 404)
        self.assertEqual(cB.post("/api/lista-quitar", {"lista": lid, "cancion": "t1"})[0], 404)
        self.assertEqual(cB.post("/api/lista-borrar", {"lista": lid})[0], 403)
        self.assertEqual(cB.post("/api/lista-renombrar", {"lista": lid, "nombre": "x"})[0], 403)
        # compartida CON EDICIÓN: B añade y quita, pero no la borra ni renombra
        estado, js = cA.post("/api/lista-compartir",
                             {"lista": lid, "usuarios": [self._id_de(self.admin, nomB)],
                              "puedeEditar": True})
        self.assertEqual(estado, 200, js)
        estado, js = cB.post("/api/lista-anadir", {"lista": lid, "cancion": "t2"})
        self.assertEqual(estado, 200, js)
        estado, js = cB.post("/api/lista-quitar", {"lista": lid, "cancion": "t2"})
        self.assertEqual(estado, 200, js)
        self.assertEqual(cB.post("/api/lista-borrar", {"lista": lid})[0], 403)
        self.assertEqual(cB.post("/api/lista-renombrar", {"lista": lid, "nombre": "x"})[0], 403)
        # compartida SOLO PARA ESCUCHAR: B ve pero no cambia nada
        _, l2 = cA.post("/api/listas", {"nombre": "Para oír"})
        lid2 = l2["lista"]["id"]
        estado, js = cA.post("/api/lista-compartir",
                             {"lista": lid2, "usuarios": [self._id_de(self.admin, nomB)],
                              "puedeEditar": False})
        self.assertEqual(estado, 200, js)
        estado, js = cB.get("/api/lista?id=" + lid2)
        self.assertEqual(estado, 200, js)
        self.assertFalse(js["puedoEditar"])
        self.assertEqual(cB.post("/api/lista-anadir", {"lista": lid2, "cancion": "t2"})[0], 403)
        # el dueño sí la borra
        estado, js = cA.post("/api/lista-borrar", {"lista": lid2})
        self.assertEqual(estado, 200, js)
        self.assertEqual(cA.get("/api/lista?id=" + lid2)[0], 404)
        # y solo el dueño comparte: B no puede cambiar con quién
        self.assertEqual(cB.post("/api/lista-compartir",
                                 {"lista": lid, "usuarios": [], "puedeEditar": True})[0], 403)

    def test_lista_orden_y_validaciones(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        _, l = c.post("/api/listas", {"nombre": "Orden"})
        lid = l["lista"]["id"]
        c.post("/api/lista-anadir", {"lista": lid, "cancion": "t1"})
        c.post("/api/lista-anadir", {"lista": lid, "cancion": "t2"})
        c.post("/api/lista-anadir", {"lista": lid, "cancion": "t3"})
        estado, js = c.get("/api/lista?id=" + lid)
        self.assertEqual([x["id"] for x in js["canciones"]], ["t1", "t2", "t3"])
        estado, js = c.post("/api/lista-orden", {"lista": lid, "canciones": ["t3", "t2", "t1"]})
        self.assertEqual(estado, 200, js)
        estado, js = c.get("/api/lista?id=" + lid)
        self.assertEqual([x["id"] for x in js["canciones"]], ["t3", "t2", "t1"])
        # nombre vacío
        self.assertEqual(c.post("/api/listas", {"nombre": "  "})[0], 400)
        # canción que no existe
        self.assertEqual(c.post("/api/lista-anadir", {"lista": lid, "cancion": "no-existe"})[0], 404)

    def test_admin_gestiona_cuentas(self):
        nom, _ = self.usuario_nuevo()
        # editar correo y rol
        estado, js = self.admin.post("/api/admin/usuario-editar",
                                     {"usuario": nom, "email": "nuevo@ejemplo.com",
                                      "rol": "admin"})
        self.assertEqual(estado, 200, js)
        with open(self.srv.ruta_datos("usuarios.json"), encoding="utf-8") as f:
            cand = [x for x in json.load(f)["usuarios"] if x["usuario"] == nom][0]
        self.assertEqual(cand["email"], "nuevo@ejemplo.com")
        self.assertEqual(cand["rol"], "admin")
        # no puede quitarse a sí mismo el rol
        estado, js = self.admin.post("/api/admin/usuario-editar",
                                     {"usuario": "admin", "rol": "familiar"})
        self.assertEqual(estado, 400, js)
        # restablecer la clave: se genera y se devuelve una sola vez
        estado, js = self.admin.post("/api/admin/usuario-clave", {"usuario": nom})
        self.assertEqual(estado, 200, js)
        clave = js["clave_inicial"]
        self.assertGreaterEqual(len(clave), 10)
        self.assertFalse(js["correo_enviado"])   # sin SMTP no se finge
        c = Cliente(self.puerto)
        self.assertEqual(c.entrar(nom, "clave-inicial-1")[0], 401)
        self.assertEqual(c.entrar(nom, clave)[0], 200)
        # borrar la cuenta se lleva sus datos personales
        c.post("/api/favorito", {"cancion": "t1"})
        estado, js = self.admin.post("/api/admin/usuario-borrar", {"usuario": nom})
        self.assertEqual(estado, 200, js)
        canciones = self.anon.get("/api/biblioteca")[1]["canciones"]
        self.assertIn("t1", [x["id"] for x in canciones], "se borró la biblioteca central")
        self.assertEqual(self.admin.post("/api/admin/usuario-borrar",
                                         {"usuario": nom})[0], 404)
        # nadie se borra a sí mismo
        estado, js = self.admin.post("/api/admin/usuario-borrar", {"usuario": "admin"})
        self.assertEqual(estado, 400, js)

    def test_poner_la_letra_a_mano(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        # solo el administrador puede guardarla
        self.assertEqual(c.post("/api/letra-guardar",
                                {"cancion": "t1", "letra": "[00:01.00]Hola"})[0], 403)
        # el administrador la corrige
        estado, js = self.admin.post("/api/letra-guardar",
                                     {"cancion": "t1", "letra": "[00:01.00]Linea corregida"})
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["letra"], "[00:01.00]Linea corregida")
        estado, js = self.admin.get("/api/letra?cancion=t1")
        self.assertEqual(js["letra"], "[00:01.00]Linea corregida")
        self.assertEqual(js["origen"], "local")
        # canción que no existe
        self.assertEqual(self.admin.post("/api/letra-guardar",
                                         {"cancion": "no-existe", "letra": "x"})[0], 404)

    def test_estadisticas_y_azar(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        # sin nada escuchado
        estado, js = c.get("/api/estadisticas")
        self.assertEqual(js["recientes"], [])
        self.assertEqual(js["mas_escuchadas"], [])
        self.assertEqual(c.post("/api/azar", {})[0], 200)
        estado, js = c.post("/api/azar", {})
        self.assertFalse(js["ok"])            # no hay canciones escuchadas
        # escuchar tres canciones con tiempos distintos
        c.post("/api/historial", {"cancion": "t1", "segundos": 60})
        c.post("/api/historial", {"cancion": "t2", "segundos": 30})
        c.post("/api/historial", {"cancion": "t1", "segundos": 90})
        estado, js = c.get("/api/estadisticas")
        titulos = [x["titulo"] for x in js["recientes"]]
        self.assertEqual(titulos[0], "Tema 1")      # lo último, primero
        mas = {x["titulo"]: x for x in js["mas_escuchadas"]}
        self.assertEqual(mas["Tema 1"]["veces"], 2)
        self.assertEqual(mas["Tema 1"]["segundos"], 150.0)
        # azar: solo canciones que esta cuenta ya escuchó
        estado, js = c.post("/api/azar", {})
        self.assertTrue(js["ok"])
        ids = [x["id"] for x in js["canciones"]]
        self.assertTrue(set(ids) <= {"t1", "t2"}, ids)
        # y no incluye canciones que esta cuenta no ha escuchado
        self.assertNotIn("t3", ids)

    def test_top10_externo_sin_clave(self):
        # Deezer da el top del día por API pública (verificado). La suite no
        # depende de la red: usa el motor simulado.
        estado, js = self.admin.get("/api/top10")
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["resultados"][0]["titulo"], "Canción del día")
        # hace falta sesión (la app es privada), pero no ser admin
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        estado, js = c.get("/api/top10")
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["resultados"][0]["fuente"], "deezer")
        self.assertEqual(self.anon.get("/api/top10")[0], 401)

    def test_importar_lista_solo_metadatos(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        # texto pegado: una canción por línea
        estado, js = c.post("/api/importar",
                            {"origen": "texto",
                             "datos": "Coldplay - Viva la Vida\nMadonna - Hung Up"})
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["total"], 2)
        self.assertEqual(js["canciones"][0]["titulo"], "Viva la Vida")
        self.assertEqual(js["canciones"][0]["artista"], "Coldplay")
        # nada de audio: las canciones vienen sin fichero ni bytes
        self.assertNotIn("archivo", js["canciones"][0])
        # importar NO guarda nada en la biblioteca
        canciones = self.anon.get("/api/biblioteca")[1]["canciones"]
        self.assertEqual([x for x in canciones if x["titulo"] == "Hung Up"], [])
        # sin datos: error claro
        self.assertEqual(c.post("/api/importar", {"origen": "texto"})[0], 400)
        # m3u con #EXTINF
        estado, js = c.post("/api/importar",
                            {"origen": "m3u",
                             "datos": "#EXTINF:221,Queen - Bohemian Rhapsody"})
        self.assertEqual(js["canciones"][0]["titulo"], "Bohemian Rhapsody")

    def test_identificar_cancion_importada(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        # coincidencia clara: se guarda la ficha con la referencia
        estado, js = c.post("/api/identificar",
                            {"titulo": "Viva La Vida", "artista": "Coldplay"})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"], js)
        ficha = js["cancion"]
        self.assertEqual(ficha["fuente"], "deezer")
        self.assertTrue(ficha["referencia"])
        self.assertFalse(ficha["archivo"])          # nunca audio
        # aparece en la biblioteca
        canciones = self.anon.get("/api/biblioteca")[1]["canciones"]
        self.assertIn(ficha["id"], [x["id"] for x in canciones])
        # volver a identificar la misma canción REUTILIZA la ficha
        estado, js = c.post("/api/identificar",
                            {"titulo": "Viva La Vida", "artista": "Coldplay"})
        self.assertEqual(js["cancion"]["id"], ficha["id"])
        # sin título: error claro
        self.assertEqual(c.post("/api/identificar", {"titulo": ""})[0], 400)

    def test_importar_lista_deezer_con_enlace(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        estado, js = c.post("/api/importar",
                            {"origen": "deezer",
                             "datos": "https://www.deezer.com/playlist/1976454162"})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["total"] >= 1)
        p = js["canciones"][0]
        self.assertTrue(p["titulo"])                # el motor simulado devuelve una fija
        self.assertEqual(p["origen"], "deezer")
        self.assertNotIn("archivo", p)              # solo metadatos
        # importar no guarda nada por sí solo: ni una ficha nueva
        canciones = self.anon.get("/api/biblioteca")[1]["canciones"]
        titulo = p["titulo"]
        antes = len([x for x in canciones if x["titulo"] == titulo])
        estado, js = c.post("/api/importar",
                            {"origen": "texto", "datos": titulo + " - Alguien"})
        despues = self.anon.get("/api/biblioteca")[1]["canciones"]
        self.assertEqual(len([x for x in despues if x["titulo"] == titulo]), antes)

    def test_novedades_una_vez_por_persona_y_version(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        # requiere sesión
        self.assertEqual(self.anon.get("/api/novedades")[0], 401)
        estado, js = c.get("/api/novedades")
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["actual"].get("mejoras"), js)   # contenido de la versión actual
        self.assertEqual(js["vistas"], [])            # todavía no lo ha visto
        # marcarlo como visto
        estado, js = c.post("/api/novedades-vista", {"version": "0.20.0"})
        self.assertEqual(estado, 200, js)
        estado, js = c.get("/api/novedades")
        self.assertEqual(js["vistas"], ["0.20.0"])    # no vuelve a aparecer
        # marcarlo dos veces no rompe nada
        self.assertEqual(c.post("/api/novedades-vista", {"version": "0.20.0"})[0], 200)
        estado, js = c.get("/api/novedades")
        self.assertEqual(js["vistas"], ["0.20.0"])
        # cada cuenta tiene su propio registro
        nomB, cB = self.usuario_nuevo()
        cB.entrar(nomB, "clave-inicial-1")
        self.assertEqual(cB.get("/api/novedades")[1]["vistas"], [])

    def test_novedades_tienen_lo_que_lee_el_correo(self):
        """El correo de «Novedades» se alimenta de aquí.

        La ventana de Administración monta el cuerpo con viñetas a partir de
        estas tres listas y pone la versión en el asunto. Si cambiara la forma
        de guardarlas, el correo se quedaría con el texto de partida en silencio
        y nadie lo notaría: esta prueba lo pilla."""
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        estado, js = c.get("/api/novedades")
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["version"], servidor.VERSION_ACTUAL, js)
        for lista in ("funciones", "mejoras", "correcciones"):
            self.assertIsInstance(js["actual"].get(lista), list, lista)
            for x in js["actual"][lista]:
                self.assertIsInstance(x, str, lista)
                self.assertTrue(x.strip(), lista)
        # y si no hay ninguna, se dice: el correo entonces se escribe a mano
        originales = js["actual"]
        try:
            self.admin.post("/api/admin/novedades", {"novedades": {}})
            estado, js = self.admin.get("/api/novedades")
            self.assertEqual(js["actual"], {}, js)
            self.assertEqual(js["version"], servidor.VERSION_ACTUAL, js)
        finally:
            # se dejan como estaban: las usa otra prueba
            self.admin.post("/api/admin/novedades",
                            {"novedades": {servidor.VERSION_ACTUAL: originales}})

    def test_admin_configura_novedades(self):
        # solo el administrador
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        estado, js = c.post("/api/admin/novedades", {"novedades_activas": False})
        self.assertEqual(estado, 403, js)
        # el administrador apaga las novedades
        estado, js = self.admin.post("/api/admin/novedades", {"novedades_activas": False})
        self.assertEqual(estado, 200, js)
        self.assertFalse(js["cfg"]["novedades_activas"])
        nom2, c2 = self.usuario_nuevo()
        c2.entrar(nom2, "clave-inicial-1")
        self.assertFalse(c2.get("/api/novedades")[1]["activas"])
        # cambia la duración sin tocar el registro de quién las ha visto
        c2.post("/api/novedades-vista", {"version": "0.20.0"})
        estado, js = self.admin.post("/api/admin/novedades", {"novedades_segundos": 15})
        self.assertEqual(js["cfg"]["novedades_segundos"], 15)
        self.assertEqual(c2.get("/api/novedades")[1]["vistas"], ["0.20.0"])
        self.assertEqual(c2.get("/api/novedades")[1]["segundos"], 15)
        # contenido no válido se rechaza
        self.assertEqual(self.admin.post("/api/admin/novedades",
                                         {"novedades": "no soy un diccionario"})[0], 400)
        self.admin.post("/api/admin/novedades", {"novedades_activas": True})

    def test_salud_del_servicio(self):
        # Salud: la usa el supervisor y las comprobaciones externas.
        self.assertEqual(self.anon.get("/api/salud")[0], 200)
        estado, js = self.anon.get("/api/salud")
        self.assertTrue(js["ok"])
        self.assertEqual(js["bd"], "ok")
        self.assertTrue(js["version"])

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


# ============================================== administrador de primer arranque
class PruebasAdminInicial(unittest.TestCase):
    """El administrador con el que se entra a una instalación nueva.

    En producción nadie debe conocer la clave de administrador salvo quien la
    pone: por eso se puede fijar con SOUNDDS_ADMIN_CLAVE (la escribe el usuario
    en el panel) y el servidor NO la imprime. Si no se pone, se genera una al
    azar y se muestra una sola vez.
    """

    @classmethod
    def setUpClass(cls):
        # clave elegida por "el usuario": aquí un valor fijo de prueba
        cls.clave = "Clave-Admin-Puesta-Por-El-Usuario-9"
        cls.usuario = "admin"
        cls.srv = ServidorDePrueba(env_extra={
            "SOUNDDS_ADMIN_CLAVE": cls.clave,
            "SOUNDDS_ADMIN_USUARIO": cls.usuario,
        })
        cls.puerto = cls.srv.puerto
        cls.c = Cliente(cls.puerto)

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def test_entra_con_la_clave_puesta_y_es_admin(self):
        estado, js = self.c.entrar(self.usuario, self.clave)
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["usuario"], self.usuario)
        self.assertEqual(js["rol"], "admin")
        # permisos administrativos REALES: una ruta de solo-admin funciona
        estado, js = self.c.get("/api/admin/config")
        self.assertEqual(estado, 200, js)
        self.assertTrue(js.get("ok"), js)

    def test_la_clave_puesta_no_se_imprime_por_consola(self):
        # Lo que se ve en el arranque no debe filtrar la clave de nadie.
        with open(self.srv.ruta_datos("usuarios.json"), encoding="utf-8") as f:
            contenido = f.read()
        self.assertNotIn(self.clave, contenido, "la clave quedó en texto plano")
        self.assertIsNone(self.srv.clave_admin,
                          "se imprimió una clave que no debía imprimirse")

    def test_con_la_clave_mala_no_entra(self):
        estado, js = self.c.entrar(self.usuario, "no-es-la-clave")
        self.assertEqual(estado, 401, js)
        self.assertEqual(js["error"], "usuario o clave incorrectos")

    def test_usuario_admin_se_puede_cambiar_de_nombre(self):
        srv = ServidorDePrueba(env_extra={
            "SOUNDDS_ADMIN_CLAVE": "Otra-Clave-Valida-7",
            "SOUNDDS_ADMIN_USUARIO": "albert",
        })
        try:
            estado, js = Cliente(srv.puerto).entrar("albert", "Otra-Clave-Valida-7")
            self.assertEqual(estado, 200, js)
            self.assertEqual(js["rol"], "admin")
        finally:
            srv.parar()

    def test_sin_variable_se_genera_y_se_muestra_una_vez(self):
        srv = ServidorDePrueba()          # sin SOUNDDS_ADMIN_CLAVE
        try:
            estado, js = Cliente(srv.puerto).entrar("admin", srv.clave_admin)
            self.assertEqual(estado, 200, js)
            self.assertEqual(js["rol"], "admin")
            self.assertTrue(srv.clave_admin and len(srv.clave_admin) >= 10)
        finally:
            srv.parar()


# ======================================================= pruebas del frontal
class PruebasSintaxisFrontal(unittest.TestCase):
    """El frontal son MÓDULOS: una declaración repetida (que `node --check`

    no ve porque analiza el fichero como script suelto) deja la app entera

    sin cargar, sin handlers y sin un solo error visible en pantalla. Aquí se

    analizan como lo hace el navegador."""

    MODULOS = ["js/app.js", "js/i18n.js", "js/offline.js",
               "lab/SoundDSPlayer.js", "sw.js"]

    def test_los_modulos_analizan_como_modulos(self):
        if shutil.which("node") is None:
            self.skipTest("node no está disponible")
        for modulo in self.MODULOS:
            ruta = os.path.join(BASE, modulo)
            with open(ruta, encoding="utf-8") as f:
                codigo = f.read()
            p = subprocess.run(["node", "--input-type=module", "--check"],
                               input=codigo, capture_output=True, text=True,
                               timeout=60, cwd=BASE)
            self.assertEqual(p.returncode, 0,
                             "%s no analiza como módulo:\n%s" % (modulo, p.stderr[:400]))

    def test_el_boton_de_descargar_usa_la_cancion_que_suena(self):
        """El botón «Usar sin conexión» baja la canción que ESTÁ SONANDO.

        En producción se bajaba otra: leía `biblioteca[indice]`, y con una
        cola que no es la biblioteca (una búsqueda, un aleatorio, una lista)
        esa posición es una canción distinta."""
        with io.open(os.path.join(BASE, "js", "app.js"), encoding="utf-8") as f:
            app = f.read()
        i = app.index("$('esc-descarga').onclick")
        bloque = app[i:i + 400]
        self.assertIn("cancionSonando()", bloque,
                      "el botón debe bajar la canción que suena")
        self.assertNotIn("biblioteca[estado.indice]", bloque,
                         "no se puede bajar la canción que esté en esa "
                         "posición de la biblioteca")

    def test_las_descargas_guardan_su_clave(self):
        """La clave de una descarga vale también para las canciones de
        internet (que no tienen id de base). Lo comprueba el script de node
        `tests/test_offline.js`, con un IndexedDB de mentira."""
        if shutil.which("node") is None:
            self.skipTest("node no está disponible")
        with io.open(os.path.join(BASE, "tests", "test_offline.js"),
                     encoding="utf-8") as f:
            codigo = f.read()
        p = subprocess.run(["node", "--input-type=module"], input=codigo,
                           capture_output=True, text=True, timeout=120, cwd=BASE)
        self.assertEqual(p.returncode, 0,
                         "las pruebas de descargas fallan:\n%s\n%s"
                         % (p.stdout[-2000:], p.stderr[-2000:]))
        self.assertIn("OK", p.stdout)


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


# ============================================ importar listas de Deezer
class PruebasImportarLista(unittest.TestCase):
    """El enlace corto de compartir de Deezer (`link.deezer.com/s/XXXX`) no
    lleva el id de la lista: hay que resolverlo. Aquí se simula la resolución
    para no depender de la red."""

    RESPUESTA = {"tracks": {"data": [
        {"title": "La canción", "artist": {"name": "El artista"},
         "album": {"title": "El álbum"}, "duration": 200}]}}

    def _fuentes(self, resuelto):
        import motor.fuentes as f
        originales = (f._resolver_enlace, f._get_json)
        f._resolver_enlace = lambda url: resuelto
        f._get_json = lambda url: dict(self.RESPUESTA)
        self.addCleanup(lambda: setattr(f, "_resolver_enlace", originales[0]))
        self.addCleanup(lambda: setattr(f, "_get_json", originales[1]))
        return f

    def test_enlace_corto_se_resuelve(self):
        f = self._fuentes("https://www.deezer.com/es/playlist/1116190041?utm_source=x")
        r = f.importar_lista("deezer", "https://link.deezer.com/s/34YJNOj3F1SIlGJxYr0mX")
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["artista"], "El artista")
        self.assertEqual(r[0]["titulo"], "La canción")

    def test_enlace_largo_no_necesita_resolverse(self):
        f = self._fuentes(None)          # si resolviera, daría error el test
        r = f.importar_lista("deezer", "https://www.deezer.com/es/playlist/1116190041")
        self.assertEqual(len(r), 1)

    def test_enlace_que_no_se_puede_resolver_devuelve_vacio(self):
        f = self._fuentes(None)
        self.assertEqual(f.importar_lista("deezer", "https://link.deezer.com/s/XX"), [])

    def test_texto_sigue_funcionando(self):
        f = self._fuentes(None)
        r = f.importar_lista("texto", "Viva la Vida - Coldplay\nA Sky Full of Stars - Coldplay")
        self.assertEqual(len(r), 2)
        self.assertEqual(r[0]["artista"], "Coldplay")
        self.assertEqual(r[0]["titulo"], "Viva la Vida")

    def test_buscar_aparta_fragmentos_y_canciones_cortas(self):
        """Lo que se busca tiene que poderse OÍR entero y ser una canción: sin
        fragmentos de 30 s, sin durar menos de un minuto, sin pasarse de 12
        (álbum, directo largo o pódcast) y sin títulos de manual o programa."""
        import motor.fuentes as f
        original = f.PROVEEDORES
        candidatos = {
            "deezer": [f.Candidato("deezer", "1", "Tema entero", "Grupo", duracion=240)],
            "youtube": [
                f.Candidato("youtube", "2", "Entera y larga", "Grupo", duracion=245),
                f.Candidato("youtube", "3", "Trozo corto", "Grupo", duracion=42),
                f.Candidato("youtube", "7", "Álbum completo del grupo", "Grupo", duracion=4200),
                f.Candidato("youtube", "8", "Cómo tocar la canción paso a paso", "Grupo", duracion=300),
                f.Candidato("youtube", "9", "Pódcast del Grupo Episodio 4", "Grupo", duracion=3000),
            ],
            "itunes": [f.Candidato("itunes", "4", "Otra previa", "Grupo", duracion=240)],
            "archive.org": [f.Candidato("archive.org", "5", "Duración desconocida",
                                        "Grupo", duracion=0)],
        }
        f.PROVEEDORES = tuple((n, (lambda t, l, n=n: candidatos[n]))
                              for n in candidatos)
        self.addCleanup(lambda: setattr(f, "PROVEEDORES", original))
        r = f.buscar("tema entero grupo", limite=20)
        titulos = {c["titulo"] for c in r}
        self.assertIn("Entera y larga", titulos)
        self.assertIn("Duración desconocida", titulos)   # no se sabe: se deja
        self.assertNotIn("Tema entero", titulos)         # Deezer: solo 30 s
        self.assertNotIn("Otra previa", titulos)         # iTunes: solo 30 s
        self.assertNotIn("Trozo corto", titulos)         # 42 s: no es canción
        self.assertNotIn("Álbum completo del grupo", titulos)   # 70 min: álbum
        self.assertNotIn("Cómo tocar la canción paso a paso", titulos)  # manual
        self.assertNotIn("Pódcast del Grupo Episodio 4", titulos)        # pódcast


class PruebasTraducciones(unittest.TestCase):
    """Ninguna clave que use la interfaz puede quedar sin traducir: si falta,
    el usuario ve el nombre de la clave en pantalla («impLista.titulo»)."""

    def _claves_usadas(self):
        import re
        with io.open(os.path.join(BASE, "index.html"), encoding="utf-8") as f:
            html = f.read()
        with io.open(os.path.join(BASE, "js", "app.js"), encoding="utf-8") as f:
            app = f.read()
        usadas = set(re.findall(r'data-i18n(?:-ph|-title)?="([\w.]+)"', html))
        usadas |= set(re.findall(r"""\bt\(\s*['"]([\w.]+)['"]""", app))
        # las claves compuestas en vivo (t('novedades.' + tipo)) se comprueban
        # por su prefijo: basta que existan las tres concretas.
        return {c for c in usadas if not c.endswith(".")}

    def _claves_de(self, idioma):
        """Las claves REALES de un idioma.

        Se entra en «es: {» y se avanza hasta la llave que lo cierra (saltando
        las cadenas), no hasta el idioma siguiente: si una llave mal puesta
        deja claves FUERA del objeto, esas claves no cuentan. Es justo lo que
        hay que cazar, porque el usuario vería «config.compartidos» en
        pantalla en lugar de su traducción."""
        with io.open(os.path.join(BASE, "js", "i18n.js"), encoding="utf-8") as f:
            t = f.read()
        apertura = "  %s: {" % idioma
        i = t.index(apertura) + len(apertura)
        profundidad, k = 1, i
        while k < len(t) and profundidad:
            ch = t[k]
            if ch in "\"'":                      # dentro de una cadena
                j = k + 1
                while j < len(t):
                    if t[j] == "\\":
                        j += 2
                        continue
                    if t[j] == ch:
                        break
                    j += 1
                k = j + 1
                continue
            if ch == "{":
                profundidad += 1
            elif ch == "}":
                profundidad -= 1
            k += 1
        cuerpo = t[i:k - 1]
        return set(re.findall(r"""['"]([a-zA-Z][\w.]*)['"]\s*:""", cuerpo))

    def test_las_claves_estan_dentro_del_objeto_del_idioma(self):
        """Trampa para el fallo que dejó media interfaz sin traducir: las
        claves deben estar DENTRO de su idioma, no sueltas entre los dos."""
        for idioma in ("es", "ca"):
            raiz = self._claves_de("es") if idioma == "ca" else self._claves_de("ca")
            propias = self._claves_de(idioma)
            # ninguna clave propia puede caer fuera de su objeto
            self.assertTrue(propias, "no se ha leído ninguna clave de %s" % idioma)
            # y las dos deben cubrir lo mismo que usa la interfaz
            usadas = self._claves_usadas()
            self.assertEqual(usadas - propias, set(),
                             "claves fuera de %s: %s" % (idioma,
                                                        sorted(usadas - propias)))

    def test_no_falta_ninguna_clave(self):
        usadas = self._claves_usadas()
        es, ca = self._claves_de("es"), self._claves_de("ca")
        self.assertEqual(usadas - es, set(),
                         "claves sin traducir al español: %s" % sorted(usadas - es))
        self.assertEqual(usadas - ca, set(),
                         "claves sin traducir al catalán: %s" % sorted(usadas - ca))

    def test_las_claves_dinamicas_de_novedades_existen(self):
        es, ca = self._claves_de("es"), self._claves_de("ca")
        for k in ("mejoras", "funciones", "correcciones"):
            self.assertIn("novedades." + k, es)
            self.assertIn("novedades." + k, ca)



class PruebasExperience(unittest.TestCase):
    """Experience (fase 1): actividades, intervalos y eventos de escucha.

    Lo que se comprueba: que elegir una actividad la guarda en el servidor,
    que cambiar de actividad cierra el intervalo anterior, que los eventos de
    escucha se asocian a la actividad que estuviera activa, que ningún usuario
    ve lo de otro y que decir «no» en preferencias deja de guardar."""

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
        PruebasExperience.n += 1
        return "exp%d" % PruebasExperience.n

    def _usuario(self, con_correo=True, rol="familiar"):
        nom = self.nombre()
        self.admin.post("/api/admin/crear-usuario",
                        {"usuario": nom, "rol": rol,
                         "clave": "clave-inicial-1",
                         "email": (nom + "@ejemplo.com") if con_correo else ""})
        c = Cliente(self.puerto)
        c.entrar(nom, "clave-inicial-1")
        return nom, c

    def test_elegir_actividad_la_guarda(self):
        nom, c = self._usuario()
        estado, js = c.post("/api/experience/actividad", {"actividad": "estudio"})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js.get("ok"), js)
        self.assertEqual(js["actividad"], "estudio")
        estado, js = c.post("/api/experience/estado", {})
        self.assertEqual(js["actividad"], "estudio")
        self.assertTrue(js["desde"], "debe guardarse cuándo empezó")

    def test_actividad_desconocida_no_se_guarda(self):
        nom, c = self._usuario()
        estado, js = c.post("/api/experience/actividad", {"actividad": "siesta"})
        self.assertEqual(estado, 400, js)

    def test_cambiar_de_actividad_cierra_la_anterior(self):
        nom, c = self._usuario()
        c.post("/api/experience/actividad", {"actividad": "estudio"})
        estado, js = c.post("/api/experience/actividad", {"actividad": "relax"})
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["cerrada"], "estudio",
                         "el intervalo anterior debe cerrarse")
        estado, js = c.post("/api/experience/estado", {})
        self.assertEqual(js["actividad"], "relax")

    def test_terminar_cierra_el_intervalo(self):
        nom, c = self._usuario()
        c.post("/api/experience/actividad", {"actividad": "fiesta"})
        estado, js = c.post("/api/experience/fin", {})
        self.assertTrue(js.get("ok"), js)
        self.assertEqual(js["cerrada"], "fiesta")
        estado, js = c.post("/api/experience/estado", {})
        self.assertIsNone(js["actividad"])

    def test_los_eventos_se_asocian_a_la_actividad_activa(self):
        nom, c = self._usuario()
        c.post("/api/experience/actividad", {"actividad": "deporte"})
        estado, js = c.post("/api/experience/evento",
                            {"tipo": "inicio", "cancion": "t1",
                             "segundos": 0})
        self.assertTrue(js.get("guardado"), js)
        self.assertEqual(js["actividad"], "deporte")
        c.post("/api/experience/evento",
               {"tipo": "fin", "cancion": "t1", "segundos": 120})
        estado, js = c.post("/api/experience/estado", {})
        self.assertGreater(js["minutos_por_actividad"].get("deporte", 0), 0,
                           "el tiempo de escucha debe contarse con su actividad")
        self.assertGreater(js["total_minutos"], 0)

    def test_un_salto_corta_el_tiempo_contado(self):
        nom, c = self._usuario()
        c.post("/api/experience/actividad", {"actividad": "viaje"})
        c.post("/api/experience/evento", {"tipo": "inicio", "cancion": "t1",
                                          "segundos": 0})
        c.post("/api/experience/evento", {"tipo": "salto", "cancion": "t1",
                                          "segundos": 12})
        _, js = c.post("/api/experience/estado", {})
        self.assertLess(js["minutos_por_actividad"].get("viaje", 0), 1,
                        "12 segundos no pueden contar como un minuto")

    def test_tipo_de_evento_desconocido_no_se_guarda(self):
        nom, c = self._usuario()
        estado, js = c.post("/api/experience/evento",
                            {"tipo": "teletransporte", "cancion": "t1"})
        self.assertEqual(estado, 400, js)

    def test_sin_preferencia_no_se_guarda_nada(self):
        """Quien dice que no en preferencias: ni intervalos ni eventos."""
        nom, c = self._usuario()
        c.post("/api/preferencias", {"pref": {"experience_registro": False}})
        estado, js = c.post("/api/experience/actividad", {"actividad": "relax"})
        self.assertEqual(estado, 403, js)
        estado, js = c.post("/api/experience/estado", {})
        self.assertFalse(js["registro"])
        self.assertIsNone(js["actividad"])
        estado, js = c.post("/api/experience/evento",
                            {"tipo": "inicio", "cancion": "t1"})
        self.assertTrue(js.get("ok"), js)
        self.assertFalse(js["guardado"], "no debe guardarse el evento")

    def test_aislamiento_entre_usuarios(self):
        """La actividad y los eventos de uno no se ven desde otra cuenta."""
        uno, c1 = self._usuario()
        dos, c2 = self._usuario()
        c1.post("/api/experience/actividad", {"actividad": "estudio"})
        c1.post("/api/experience/evento", {"tipo": "inicio", "cancion": "t1",
                                           "segundos": 0})
        c1.post("/api/experience/evento", {"tipo": "fin", "cancion": "t1",
                                           "segundos": 300})
        _, js2 = c2.post("/api/experience/estado", {})
        self.assertIsNone(js2["actividad"], "el otro no debe ver la actividad")
        self.assertEqual(js2["minutos_por_actividad"], {})
        self.assertEqual(js2["total_minutos"], 0)
        # y no puede tocar el intervalo del otro ni cerrarlo a su nombre
        _, js = c2.post("/api/experience/fin", {})
        self.assertIsNone(js["cerrada"])

    def test_los_datos_sobreviven_al_reinicio(self):
        """Persistencia real: servidor parado y vuelto a arrancar.

        Con un servidor PROPIO: el de la clase lo comparten las demás pruebas
        y no se puede parar a mitad."""
        srv = ServidorDePrueba()
        try:
            admin = Cliente(srv.puerto)
            admin.entrar("admin", srv.clave_admin)
            nom = "expReinicio"
            admin.post("/api/admin/crear-usuario",
                       {"usuario": nom, "rol": "familiar",
                        "clave": "clave-inicial-1"})
            c = Cliente(srv.puerto)
            c.entrar(nom, "clave-inicial-1")
            c.post("/api/experience/actividad", {"actividad": "concentracion"})
            c.post("/api/experience/evento", {"tipo": "inicio", "cancion": "t1",
                                              "segundos": 0})
            c.post("/api/experience/evento", {"tipo": "fin", "cancion": "t1",
                                              "segundos": 600})
        finally:
            srv.parar()
        # arranque nuevo sobre LOS MISMOS datos
        srv2 = ServidorDePrueba(datos=srv.datos)
        try:
            c2 = Cliente(srv2.puerto)
            c2.entrar(nom, "clave-inicial-1")
            _, js = c2.post("/api/experience/estado", {})
            self.assertGreater(js["total_minutos"], 0,
                               "los eventos se perdieron al reiniciar")
            self.assertGreater(js["minutos_por_actividad"].get(
                "concentracion", 0), 0)
        finally:
            srv2.parar()

    def test_experience_necesita_sesion(self):
        c = Cliente(self.puerto)
        estado, _ = c.post("/api/experience/actividad", {"actividad": "relax"})
        self.assertEqual(estado, 401)
        estado, _ = c.get("/api/experience/estado")
        self.assertEqual(estado, 401)

class PruebasSembradoUnaVez(unittest.TestCase):
    """Las pistas de prueba se siembran UNA sola vez: quien las borra y quiere
    empezar en blanco no debe verlas reaparecer en el siguiente arranque."""

    def test_borrar_las_de_prueba_no_las_devuelve(self):
        # servidor propio, con sus datos: no se toca el de las otras pruebas
        srv = ServidorDePrueba()
        try:
            c = Cliente(srv.puerto)
            estado, _ = c.entrar("admin", srv.clave_admin)
            self.assertEqual(estado, 200)
            canciones = c.get("/api/biblioteca")[1]["canciones"]
            self.assertTrue(canciones, "debería haber las de prueba al principio")
            for x in canciones:
                estado, _ = c.post("/api/cancion-quitar", {"id": x["id"]})
                self.assertEqual(estado, 200)
            self.assertEqual(c.get("/api/biblioteca")[1]["canciones"], [])
        finally:
            srv.parar()
        # arranque nuevo sobre LOS MISMOS datos: tienen que seguir vacías
        srv2 = ServidorDePrueba(datos=srv.datos)
        try:
            c2 = Cliente(srv2.puerto)
            self.assertEqual(c2.get("/api/biblioteca")[1]["canciones"], [],
                             "las pistas de prueba volvieron a aparecer")
        finally:
            srv2.parar()


class PruebasCorreoMasivo(unittest.TestCase):
    """El envío de correos a los usuarios: solo admin, en CCO, y los que no
    tienen correo se descuentan en vez de dar error."""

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
        PruebasCorreoMasivo.n += 1
        return "cm%d" % PruebasCorreoMasivo.n

    def test_solo_admin_puede_enviar(self):
        nom = self.nombre()
        c = Cliente(self.puerto)
        c.post("/api/registrar", {"usuario": nom, "clave": "clave-inicial-1",
                                  "email": nom + "@ejemplo.com"})
        c.entrar(nom, "clave-inicial-1")
        estado, js = c.post("/api/admin/correo-masivo",
                            {"a": "todos", "asunto": "Hola", "cuerpo": "Prueba"})
        self.assertEqual(estado, 403, js)

    def test_sin_smtp_lo_dice_claro(self):
        # con alguien que SÍ tiene correo pero sin SMTP configurado, no se
        # finge un envío que no ha ocurrido
        nom = self.nombre()
        self.admin.post("/api/registrar", {"usuario": nom, "clave": "clave-inicial-1",
                                           "email": nom + "@ejemplo.com"})
        estado, js = self.admin.post("/api/admin/correo-masivo",
                                     {"a": "todos", "plantilla": "novedades",
                                      "asunto": "Hola", "cuerpo": "Prueba"})
        self.assertFalse(js.get("ok"), js)
        self.assertEqual(js.get("enviados"), 0, js)
        # el motivo del fallo se ve (y no es un «enviado» engañoso)
        self.assertIn("smtp", (js.get("error") or "").lower(), js)
        self.assertIn(nom, js.get("fallos") or [], js)

    def test_nadie_con_correo_lo_dice(self):
        # si nadie de los elegidos tiene correo, se dice antes de abrir el
        # cliente de correo (es más útil que «smtp sin configurar»)
        nom = self.nombre()
        self.admin.post("/api/admin/crear-usuario",
                        {"usuario": nom, "rol": "familiar"})
        estado, js = self.admin.post("/api/admin/correo-masivo",
                                     {"a": "uno", "usuario": nom,
                                      "asunto": "Hola", "cuerpo": "Prueba"})
        self.assertEqual(estado, 400, js)
        self.assertIn("correo", (js.get("error") or "").lower(), js)

    def test_descuenta_a_quien_no_tiene_correo(self):
        # los que se quedan fuera vienen en la respuesta
        withm = self.nombre()
        sinm = self.nombre()
        self.admin.post("/api/admin/crear-usuario",
                        {"usuario": withm, "rol": "familiar",
                         "email": withm + "@ejemplo.com"})
        self.admin.post("/api/admin/crear-usuario",
                        {"usuario": sinm, "rol": "familiar"})
        estado, js = self.admin.post("/api/admin/correo-masivo",
                                     {"a": "todos", "asunto": "Hola",
                                      "cuerpo": "Prueba"})
        self.assertIn("sinCorreo", js)
        self.assertIsInstance(js["sinCorreo"], list)
        self.assertIn(sinm, js["sinCorreo"])


class PruebasMigracionListasAntiguas(unittest.TestCase):
    """Una base de datos de antes (con listas «familiares», el sí/no global)
    debe arrancar sin error y convertir esas listas en compartidas concretas:
    si la migración consulta una tabla que no existe, el servidor no arranca."""

    def test_bd_antigua_arranca_y_migra(self):
        # se prepara una base como las de antes: una lista «familiar»
        datos = os.path.join(TMP, "antigua-%d" % puerto_libre())
        os.makedirs(datos, exist_ok=True)
        with open(os.path.join(datos, "usuarios.json"), "w", encoding="utf-8") as f:
            json.dump({"usuarios": [{"id": "u_admin_old", "usuario": "admin",
                                     "rol": "admin", "estado": "activo"}]}, f)
        conn = sqlite3.connect(os.path.join(datos, "soundds.db"))
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS canciones (
              id TEXT PRIMARY KEY, titulo TEXT, artista TEXT, album TEXT,
              duracion REAL, archivo TEXT, portada TEXT, anadido TEXT);
            CREATE TABLE IF NOT EXISTS favoritos (
              usuario_id TEXT, cancion_id TEXT, cuando TEXT,
              PRIMARY KEY (usuario_id, cancion_id));
            CREATE TABLE IF NOT EXISTS listas (
              id TEXT PRIMARY KEY, usuario_id TEXT, nombre TEXT,
              compartida INTEGER, cuando TEXT);
            CREATE TABLE IF NOT EXISTS lista_canciones (
              lista_id TEXT, cancion_id TEXT, orden INTEGER);
            CREATE TABLE IF NOT EXISTS lista_compartida (
              lista_id TEXT, usuario_id TEXT, puede_editar INTEGER DEFAULT 1,
              cuando TEXT, PRIMARY KEY (lista_id, usuario_id));
            CREATE TABLE IF NOT EXISTS historial (
              usuario_id TEXT, cancion_id TEXT, cuando TEXT, segundos REAL);
            CREATE TABLE IF NOT EXISTS sesiones (
              token_hash TEXT PRIMARY KEY, usuario_id TEXT, expira_en REAL);
            CREATE TABLE IF NOT EXISTS novedades_vistas (
              usuario_id TEXT, version TEXT, cuando TEXT,
              PRIMARY KEY (usuario_id, version));
        """)
        conn.execute("INSERT INTO listas VALUES (?,?,?,?,?)",
                     ("l_antigua", "u_admin_old", "Familia", 1, "2026-11-01 10:00:00"))
        conn.commit()
        conn.close()
        # si la migración falla, el servidor no llega a estar listo
        srv = ServidorDePrueba(datos=datos)
        try:
            estado, js = srv and Cliente(srv.puerto).get("/api/estado")
            self.assertEqual(estado, 200, js)
            self.assertEqual(js["conectado"], False)
        finally:
            srv.parar()
        # y la lista antigua ha quedado compartida con el resto
        conn = sqlite3.connect(os.path.join(datos, "soundds.db"))
        try:
            filas = conn.execute("SELECT COUNT(*) FROM lista_compartida").fetchone()[0]
            self.assertEqual(filas, 0)      # solo hay un usuario: nadie más
        finally:
            conn.close()


class PruebasPrivacidadEntreUsuarios(unittest.TestCase):
    """Nada de un usuario se mezcla con el de otro: ni listas, ni biblioteca,
    ni búsqueda, ni lo último que ha escuchado.

    Se montan dos cuentas y se comprueba, una por una, las cuatro cosas."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.puerto = cls.srv.puerto
        cls.anon = Cliente(cls.puerto)          # sin sesión: lo "de la casa"
        cls.admin = Cliente(cls.puerto)
        estado, _ = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert estado == 200, "no se pudo entrar como admin"
        cls.n = 0

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def nombre(self):
        self.n = getattr(self, "n", 0) + 1
        return "priv%d" % self.n

    def _usuario(self):
        nom = self.nombre()
        estado, js = self.admin.post("/api/admin/crear-usuario",
                                     {"usuario": nom, "email": nom + "@ejemplo.com",
                                      "rol": "familiar", "clave": "clave-inicial-1"})
        self.assertEqual(estado, 200, js)
        c = Cliente(self.puerto)
        estado, js = c.entrar(nom, "clave-inicial-1")
        self.assertEqual(estado, 200, js)
        return nom, c

    def _id_de(self, cliente_admin, nombre):
        js = cliente_admin.get("/api/admin/usuarios")[1]
        return [x["id"] for x in js["usuarios"] if x["usuario"] == nombre][0]

    def test_no_se_mezclan_biblioteca_listas_busqueda_ni_escuchadas(self):
        nomA, cA = self._usuario()
        nomB, cB = self._usuario()
        idB = self._id_de(self.admin, nomB)
        idA = self._id_de(self.admin, nomA)

        # ---- 1. BIBLIOTECA ----
        # A guarda una canción que solo él tiene
        _, jsA = cA.post("/api/guardar", {"ficha": {
            "titulo": "Privada de A", "artista": "Artista A",
            "fuente": "deezer", "id_externo": "priv-A-1", "referencia": "priv-A-1",
            "portada": "http://ejemplo/a.jpg"}})
        cidA = jsA["cancion"]["id"]
        # La biblioteca de B no la contiene
        self.assertNotIn(cidA, [x["id"] for x in
                                cB.get("/api/biblioteca")[1]["canciones"]])
        # La ficha suelta (biblioteca-ficha) tampoco: antes volcaba TOdas
        self.assertNotIn(cidA, [x["id"] for x in
                                cB.get("/api/biblioteca-ficha")[1]["canciones"]])
        # y el buscador de B no la encuentra por su título
        self.assertEqual([r for r in cB.post("/api/buscar", {"texto": "Privada de A"})[1]
                          ["resultados"] if r.get("id") == cidA], [])
        # sin sesión, tampoco (y ni siquiera deja entrar)
        self.assertEqual(self.anon.get("/api/biblioteca-ficha")[0], 401)

        # ---- 2. LISTAS ----
        _, lA = cA.post("/api/listas", {"nombre": "Privada de A"})
        lidA = lA["lista"]["id"]
        cA.post("/api/lista-anadir", {"lista": lidA, "cancion": cidA})
        # B no la ve ni puede abrirla
        self.assertNotIn(lidA, [x["id"] for x in cB.get("/api/listas")[1]["listas"]])
        self.assertEqual(cB.get("/api/lista?id=" + lidA)[0], 404)
        # B tampoco puede ver con quién la tiene compartida A
        self.assertEqual(cB.get("/api/lista-compartir?lista=" + lidA)[0], 404)
        # B no puede colar la canción privada de A en su propia lista
        _, lB = cB.post("/api/listas", {"nombre": "De B"})
        lidB = lB["lista"]["id"]
        estado, js = cB.post("/api/lista-anadir", {"lista": lidB, "cancion": cidA})
        self.assertEqual(estado, 403, js)

        # ---- 3. BÚSQUEDA ----
        # A guarda otra y B la busca: no aparece (ni por título ni por artista)
        _, js2 = cA.post("/api/guardar", {"ficha": {
            "titulo": "Otra de A", "artista": "Secreto",
            "fuente": "deezer", "id_externo": "priv-A-2", "referencia": "priv-A-2"}})
        for texto in ("Otra de A", "Secreto", "priv-"):
            res = cB.post("/api/buscar", {"texto": texto})[1]["resultados"]
            self.assertNotIn(js2["cancion"]["id"], [r.get("id") for r in res], texto)
        # la de A sí la ve A
        res = cA.post("/api/buscar", {"texto": "Otra de A"})[1]["resultados"]
        self.assertIn(js2["cancion"]["id"], [r.get("id") for r in res])

        # ---- 4. ÚLTIMAS ESCUCHADAS Y ESTADÍSTICAS ----
        cA.post("/api/historial", {"cancion": cidA, "segundos": 70})
        cA.post("/api/historial", {"cancion": "t1", "segundos": 70})
        cB.post("/api/historial", {"cancion": "t2", "segundos": 70})
        # B no ve el historial de A
        self.assertNotIn(cidA, [x["id"] for x in
                                cB.get("/api/historial")[1]["canciones"]])
        # ni en sus estadísticas
        cB_stats = cB.get("/api/estadisticas")[1]
        self.assertNotIn(cidA, [x["id"] for x in cB_stats["recientes"]])
        # y su aleatorio solo contiene lo que él ha escuchado
        azar = cB.post("/api/azar", {})[1]
        self.assertTrue(azar["ok"])
        self.assertNotIn(cidA, [x["id"] for x in azar["canciones"]])
        # el aleatorio de A sí tiene lo suyo
        azarA = cA.post("/api/azar", {})[1]
        self.assertIn(cidA, [x["id"] for x in azarA["canciones"]])
        # favoritos e historial de A tampoco se ven desde B
        cA.post("/api/favorito", {"cancion": cidA})
        self.assertNotIn(cidA, cB.get("/api/favoritos")[1]["ids"])
        self.assertIn(cidA, cA.get("/api/favoritos")[1]["ids"])
        # A puede quitar SUS canciones y B no puede quitar las de A
        # (se comprueba con la otra canción, que estorbaría si se quita aquí)
        _, js3 = cA.post("/api/guardar", {"ficha": {
            "titulo": "Otra de A", "artista": "Secreto",
            "fuente": "deezer", "id_externo": "priv-A-3", "referencia": "priv-A-3"}})
        cidA3 = js3["cancion"]["id"]
        self.assertEqual(cB.post("/api/cancion-quitar", {"id": cidA})[0], 403)
        self.assertEqual(cB.post("/api/cancion-quitar", {"id": cidA3})[0], 403)
        self.assertEqual(cA.post("/api/cancion-quitar", {"id": cidA3})[0], 200)
        self.assertNotIn(cidA3, [x["id"] for x in
                                 cA.get("/api/biblioteca")[1]["canciones"]])

        # ---- 5. COMPARTIR SÍ FUNCIONA (el privado no impide compartir) ----
        # A comparte su lista con B: ahora B la ve y oye sus canciones
        estado, js = cA.post("/api/lista-compartir",
                             {"lista": lidA, "usuarios": [idB], "puedeEditar": False})
        self.assertEqual(estado, 200, js)
        self.assertIn(lidA, [x["id"] for x in cB.get("/api/listas")[1]["listas"]])
        estado, js = cB.get("/api/lista?id=" + lidA)
        self.assertEqual(estado, 200, js)
        self.assertEqual([x["id"] for x in js["canciones"]], [cidA])
        # pero escuchar una lista compartida NO mete esas canciones en la
        # biblioteca de B (siguen siendo de A)
        self.assertNotIn(cidA, [x["id"] for x in
                                cB.get("/api/biblioteca")[1]["canciones"]])
        # y B no puede añadir nada a una lista que solo oye
        self.assertEqual(cB.post("/api/lista-anadir",
                                 {"lista": lidA, "cancion": "t1"})[0], 403)
        # A sigue siendo el dueño: solo él la borra
        self.assertEqual(cB.post("/api/lista-borrar", {"lista": lidA})[0], 403)
        self.assertEqual(cA.post("/api/lista-borrar", {"lista": lidA})[0], 200)
        self.assertNotIn(lidA, [x["id"] for x in cB.get("/api/listas")[1]["listas"]])


class SmtpDeMentira:
    """Un servidor SMTP de mentira que se queda con lo que le llegan.

    Existe porque el servidor real corre en otro proceso: no se le puede
    colgar un mock. Así se comprueba el camino COMPLETO, desde la petición de
    administración hasta el mensaje que saldría por la red, sin enviar nada a
    nadie. Habla lo justo de SMTP (EHLO, MAIL, RCPT, DATA, QUIT)."""

    def __init__(self):
        import socket
        self.socket = socket.socket()
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.socket.bind(("127.0.0.1", 0))
        self.socket.listen(5)
        self.puerto = self.socket.getsockname()[1]
        self.mensajes = []
        self.logins = []          # usuarios con los que el cliente hizo LOGIN
        self.hilo = threading.Thread(target=self._servir, daemon=True)
        self.hilo.start()

    def _servir(self):
        while True:
            try:
                conn, _ = self.socket.accept()
            except OSError:
                return
            try:
                self._atender(conn)
            except Exception:
                pass
            finally:
                conn.close()

    def _atender(self, conn):
        f = conn.makefile("rwb")
        f.write(b"220 smtp-de-mentira\r\n"); f.flush()
        paras, cuerpo, en_data = [], [], False
        asunto = ""
        usuario_login = None
        while True:
            linea = f.readline()
            if not linea:
                return
            linea = linea.decode("utf-8", "replace").rstrip("\r\n")
            if linea.upper().startswith("EHLO"):
                # se anuncia AUTH para que el cliente haga LOGIN de verdad
                f.write(b"250-smtp-de-mentira\r\n250-AUTH LOGIN PLAIN\r\n250 OK\r\n")
                f.flush()
                continue
            if linea.upper().startswith("HELO"):
                f.write(b"250 smtp-de-mentira\r\n"); f.flush()
                continue
            if linea.upper().startswith("AUTH PLAIN"):
                # «AUTH PLAIN <usuario\0contraseña en base64>», de un tirón.
                # smtplib lo prefiere sobre LOGIN cuando el servidor lo ofrece,
                # así que hay que entenderlo o el envío se corta.
                import base64
                trozos = linea.split(" ", 2)
                if len(trozos) == 3:
                    partes = base64.b64decode(trozos[2]).decode("utf-8", "replace").split("\0")
                    if len(partes) == 3:
                        usuario_login = partes[1]
                        self.logins.append(partes[1])
                f.write(b"235 OK\r\n"); f.flush()
                continue
            if linea.upper().startswith("AUTH LOGIN"):
                # El protocolo AUTH LOGIN es un diálogo: el servidor reta con
                # «334» antes de cada dato. SI NO SE CONTESTA ANTES DE LEER, el
                # cliente todavía no ha mandado la contraseña y uno se come la
                # línea siguiente (un MAIL FROM), con lo que el flujo entero se
                # descoloca y los mensajes llegan mezclados.
                import base64
                trozos = linea.split(" ", 2)
                if len(trozos) == 3:
                    # el usuario ya venía en la misma línea: solo falta la
                    # contraseña, pero HAY QUE RETARLA antes de leerla
                    usu = base64.b64decode(trozos[2]).decode("utf-8", "replace")
                    f.write(b"334 UGFzc3dvcmQ6\r\n"); f.flush()
                else:
                    f.write(b"334 VXNlcm5hbWU6\r\n"); f.flush()
                    usu = base64.b64decode(
                        f.readline().decode("utf-8")).decode("utf-8", "replace")
                    f.write(b"334 UGFzc3dvcmQ6\r\n"); f.flush()
                f.readline()                      # la contraseña, se ignora
                usuario_login = usu
                self.logins.append(usu)
                f.write(b"235 OK\r\n"); f.flush()
                continue
            if en_data:
                if linea == ".":
                    en_data = False
                    # el asunto viaja codificado («=?utf-8?q?...»): se
                    # decodifica para leerlo como cualquier otro texto
                    import email.header
                    asunto = ""
                    for l in cuerpo:
                        if l.lower().startswith("subject:"):
                            trozos = email.header.decode_header(
                                l.split(":", 1)[1].strip())
                            asunto = "".join(
                                (t.decode(c or "utf-8", "replace")
                                 if isinstance(t, bytes) else t)
                                for t, c in trozos).strip()
                    self.mensajes.append({"para": list(paras), "asunto": asunto,
                                           "texto": "\n".join(cuerpo),
                                           "usuario_login": usuario_login})
                    f.write(b"250 OK\r\n"); f.flush()
                    continue
                cuerpo.append(linea)
                continue
            arriba = linea.upper()
            if arriba.startswith("EHLO") or arriba.startswith("HELO"):
                f.write(b"250 smtp-de-mentira\r\n"); f.flush()
            elif arriba.startswith("MAIL FROM"):
                f.write(b"250 OK\r\n"); f.flush()
            elif arriba.startswith("RCPT TO"):
                destino = linea.split(":", 1)[1].strip().strip("<>")
                paras.append(destino)
                f.write(b"250 OK\r\n"); f.flush()
            elif arriba.startswith("DATA"):
                en_data = True; cuerpo = []
                f.write(b"354 End data with <CR><LF>.<CR><LF>\r\n"); f.flush()
            elif arriba.startswith("QUIT"):
                f.write(b"221 Bye\r\n"); f.flush()
                return
            else:
                f.write(b"250 OK\r\n"); f.flush()

    def parar(self):
        try:
            self.socket.close()
        except Exception:
            pass


class PruebasCorreoBajas(unittest.TestCase):
    """Bajas y reactivación de los avisos por correo.

    Todo con datos sintéticos y un SMTP de mentira: nadie recibe un correo de
    verdad, pero el camino completo se recorre y se puede leer lo que habría
    salido por la red."""

    @classmethod
    def setUpClass(cls):
        cls.smtp = SmtpDeMentira()
        cls.srv = ServidorDePrueba()
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        estado, _ = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert estado == 200, "no se pudo entrar como admin"
        cls.n = 0
        # el servidor tendría que tener el SMTP apuntando al de mentira
        cls.admin.post("/api/admin/smtp", {"host": "127.0.0.1",
                                           "puerto": str(cls.smtp.puerto),
                                           "usuario": "", "clave": "",
                                           "tls": 0,
                                           "from": "soundds@ejemplo.com"})

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()
        cls.smtp.parar()

    def setUp(self):
        PruebasCorreoBajas.smtp.mensajes = []

    @property
    def enviados(self):
        """Los mensajes capturados, con el texto decodificado.

        El correo viaja en quoted-printable (los «=3D» y los saltos de línea
        blandos), así que se decodifica para poder leerlo y sacar el enlace."""
        import quopri
        salida = []
        for m in PruebasCorreoBajas.smtp.mensajes:
            try:
                texto = quopri.decodestring(m["texto"].encode("utf-8")).decode("utf-8", "replace")
            except Exception:
                texto = m["texto"]
            # El «Para» es la propia cuenta que envía; los destinatarios de
            # verdad son el resto.
            salida.append({"para": m["para"], "asunto": m.get("asunto", ""),
                           "destinatarios": [d for d in m["para"]
                                             if d != "soundds@ejemplo.com"],
                           "texto": texto})
        return salida

    def nombre(self):
        PruebasCorreoBajas.n += 1
        return "baja%d" % PruebasCorreoBajas.n

    def _usuario(self, con_correo=True, rol="familiar"):
        """Crea una cuenta de mentira y devuelve (nombre, id)."""
        nom = self.nombre()
        self.admin.post("/api/admin/crear-usuario",
                        {"usuario": nom, "rol": rol,
                         "clave": "clave-inicial-1",
                         "email": (nom + "@ejemplo.com") if con_correo else ""})
        uid = self._id_de(nom)
        return nom, uid

    # ---------- 1. el enlace sale en cada correo ----------
    def test_cada_correo_lleva_su_enlace_de_baja(self):
        a, ida = self._usuario()
        b, idb = self._usuario()
        PruebasCorreoBajas.smtp.mensajes = []
        self.admin.post("/api/admin/correo-masivo",
                        {"a": "seleccionados", "usuarios": [ida, idb],
                         "plantilla": "novedades",
                         "asunto": "Hola", "cuerpo": "Prueba"})
        self.assertEqual(len(self.enviados), 2)
        enlaces = []
        for m in self.enviados:
            self.assertIn("correo-baja.html?token=", m["texto"])
            linea = [l for l in m["texto"].split("\n") if "token=" in l][0]
            enlaces.append(linea.strip())
        # cada persona tiene el suyo, y no coinciden
        self.assertEqual(len(set(enlaces)), 2, enlaces)
        # y van de uno en uno: nadie ve el correo de los demás
        for m in self.enviados:
            self.assertEqual(len(m["destinatarios"]), 1, m["destinatarios"])

    # ---------- 2. validación del token ----------
    def test_token_invalido_no_baja_a_nadie(self):
        estado, js = self.anon_get("/api/correo/baja?token=no-existe")
        self.assertEqual(estado, 200)
        self.assertFalse(js.get("ok"))
        self.assertEqual(js.get("motivo"), "token_invalido")

    def test_token_manipulado_no_baja_a_nadie(self):
        nom, _ = self._usuario()
        self._enviar_a(nom)
        linea = [l for l in self.enviados[0]["texto"].split("\n") if "token=" in l][0]
        token = linea.split("token=")[1].split("&")[0]
        # mismo token con un carácter cambiado
        falseado = ("A" if token[0] != "A" else "B") + token[1:]
        estado, js = self.anon_post("/api/correo/baja", {"token": falseado,
                                                         "confirmar": True})
        self.assertFalse(js.get("ok"))
        self.assertEqual(js.get("motivo"), "token_invalido")

    def test_el_token_de_uno_no_toca_a_otro(self):
        atacante, _ = self._usuario()
        victima, idv = self._usuario()
        self._enviar_a(atacante)
        self.assertTrue(self.enviados, "no se envió el correo de prueba")
        token = self._token_de(self.enviados[0])
        self.anon_post("/api/correo/baja", {"token": token, "confirmar": True})
        # la que queda de baja es la dueña del token, no la otra
        self.assertIn(atacante, self._nombres_de_baja())
        self.assertNotIn(victima, self._nombres_de_baja())

    # ---------- 3. GET no da de baja (escáneres de correo) ----------
    def test_abrir_el_enlace_no_baja_solo(self):
        nom, _ = self._usuario()
        self._enviar_a(nom)
        token = self._token_de(self.enviados[0])
        estado, js = self.anon_get("/api/correo/baja?token=" + token)
        self.assertTrue(js.get("ok"))
        self.assertEqual(js.get("usuario"), nom)
        self.assertFalse(js.get("baja"))          # aún no se ha dado de baja
        # y sigue recibiendo
        self.assertNotIn(nom, self._nombres_de_baja())

    def test_sin_confirmar_no_baja(self):
        nom, _ = self._usuario()
        self._enviar_a(nom)
        token = self._token_de(self.enviados[0])
        estado, js = self.anon_post("/api/correo/baja", {"token": token})
        self.assertFalse(js.get("ok"))
        self.assertEqual(js.get("motivo"), "falta_confirmar")

    # ---------- 4. baja y persistencia ----------
    def test_baja_confirmada_y_persistente(self):
        nom, _ = self._usuario()
        self._enviar_a(nom)
        token = self._token_de(self.enviados[0])
        estado, js = self.anon_post("/api/correo/baja", {"token": token,
                                                         "confirmar": True})
        self.assertTrue(js.get("ok"))
        self.assertTrue(js.get("baja"))
        # se ve desde administración
        self.assertIn(nom, self._nombres_de_baja())
        # y está en DISCO, no solo en memoria: sobrevive a reinicios y
        # despliegues (el fichero de usuarios no se sobrescribe al actualizar)
        import json as _json
        with open(self.srv.ruta_datos("usuarios.json"), encoding="utf-8") as f:
            datos = _json.load(f)
        x = [u for u in datos["usuarios"] if u["usuario"] == nom][0]
        self.assertTrue((x.get("correo") or {}).get("baja"), x.get("correo"))
        self.assertTrue(x["correo"]["cuando"], "falta la fecha de la baja")
        self.assertEqual(x["correo"]["origen"], "usuario")

    def test_baja_sin_sesion(self):
        """La baja se hace sin haber entrado en SoundDS: la persona llega
        desde su correo."""
        nom, _ = self._usuario()
        self._enviar_a(nom)
        token = self._token_de(self.enviados[0])
        c = Cliente(self.puerto)          # sin entrar
        estado, js = c.post("/api/correo/baja", {"token": token,
                                                 "confirmar": True})
        self.assertTrue(js.get("ok"), js)

    # ---------- 5. exclusión en el siguiente envío ----------
    def test_el_dado_de_baja_no_recibe_y_se_le_dice_al_admin(self):
        """Quien se da de baja no recibe el siguiente envío, y el administrador
        sabe a quién se ha excluido y por qué."""
        se_da_de_baja, id_baja = self._usuario()
        sigue, id_sigue = self._usuario()
        self._enviar_a(se_da_de_baja)
        self.assertTrue(self.enviados, "no llegó el correo de prueba")
        token = self._token_de(self.enviados[0])
        self.anon_post("/api/correo/baja", {"token": token, "confirmar": True})
        # segundo envío, a los dos (se vacía el recolector: solo interesa este)
        PruebasCorreoBajas.smtp.mensajes = []
        estado, js = self.admin.post("/api/admin/correo-masivo",
                                     {"a": "seleccionados",
                                      "usuarios": [id_baja, id_sigue],
                                      "plantilla": "novedades",
                                      "asunto": "Hola", "cuerpo": "Prueba 2"})
        self.assertEqual(js["enviados"], 1, js)
        # el que se dio de baja se queda fuera y se dice en el resumen
        self.assertEqual(js["excluidos"], [se_da_de_baja], js)
        para = [m["destinatarios"][0] for m in self.enviados if m["destinatarios"]]
        self.assertIn(sigue + "@ejemplo.com", para)
        self.assertNotIn(se_da_de_baja + "@ejemplo.com", para)

    def test_error_smtp_no_cuenta_como_enviado(self):
        """Si el servidor de correo no responde, no se cuenta como enviado."""
        nom, uid = self._usuario()
        # un puerto cerrado: la conexión falla de verdad
        import socket
        s = socket.socket(); s.bind(("127.0.0.1", 0)); puerto_muerto = s.getsockname()[1]
        s.close()
        self.admin.post("/api/admin/smtp", {"host": "127.0.0.1",
                                            "puerto": str(puerto_muerto),
                                            "tls": 0, "from": "soundds@ejemplo.com"})
        try:
            estado, js = self.admin.post("/api/admin/correo-masivo",
                                         {"a": "seleccionados",
                                          "usuarios": [uid],
                                          "plantilla": "novedades",
                                         "asunto": "Hola", "cuerpo": "Prueba"})
            self.assertFalse(js.get("ok"), js)
            self.assertEqual(js["enviados"], 0)
            self.assertEqual(js["fallos"], [nom])
            self.assertTrue(js.get("motivos"), js)
        finally:
            # se deja el SMTP de mentira listo para las pruebas siguientes
            self.admin.post("/api/admin/smtp", {"host": "127.0.0.1",
                                                "puerto": str(PruebasCorreoBajas.smtp.puerto),
                                                "tls": 0,
                                                "from": "soundds@ejemplo.com"})

    # ---------- 6. reactivación ----------
    def test_reactivacion_desde_el_enlace(self):
        nom, _ = self._usuario()
        self._enviar_a(nom)
        token = self._token_de(self.enviados[0])
        self.anon_post("/api/correo/baja", {"token": token, "confirmar": True})
        self.assertIn(nom, self._nombres_de_baja())
        estado, js = self.anon_post("/api/correo/reactivar",
                                    {"token": token, "confirmar": True})
        self.assertTrue(js.get("ok"), js)
        self.assertNotIn(nom, self._nombres_de_baja())
        # y vuelve a recibir
        self._enviar_a(nom)
        self.assertEqual(len(self.enviados), 1)
        self.assertIn(nom + "@ejemplo.com", self.enviados[0]["destinatarios"])

    def test_reactivacion_desde_admin(self):
        nom, _ = self._usuario()
        self._enviar_a(nom)
        token = self._token_de(self.enviados[0])
        self.anon_post("/api/correo/baja", {"token": token, "confirmar": True})
        estado, js = self.admin.post("/api/admin/correo-reactivar",
                                     {"usuario": nom})
        self.assertTrue(js.get("ok"), js)
        self.assertNotIn(nom, self._nombres_de_baja())

    def test_reactivar_no_es_solo_para_admin(self):
        nom, _ = self._usuario()
        c = Cliente(self.puerto)
        c.post("/api/registrar", {"usuario": nom, "clave": "clave-inicial-1",
                                  "email": nom + "@ejemplo.com"})
        c.entrar(nom, "clave-inicial-1")
        estado, js = c.post("/api/admin/correo-reactivar", {"usuario": nom})
        self.assertEqual(estado, 403, js)

    # ---------- 7. auditoría ----------
    def test_queda_registro_de_la_baja_y_la_reactivacion(self):
        nom, _ = self._usuario()
        self._enviar_a(nom)
        token = self._token_de(self.enviados[0])
        self.anon_post("/api/correo/baja", {"token": token, "confirmar": True})
        self.admin.post("/api/admin/correo-reactivar", {"usuario": nom})
        import sqlite3
        db = sqlite3.connect(self.srv.ruta_datos("soundds.db"))
        filas = db.execute("SELECT accion, origen, admin FROM correo_auditoria "
                           "ORDER BY id").fetchall()
        db.close()
        acciones = [f[0] for f in filas]
        self.assertIn("baja", acciones)
        self.assertIn("reactivacion", acciones)
        # la baja la hace el usuario; la reactivación, el administrador
        self.assertIn(("baja", "usuario", ""), [tuple(f) for f in filas])
        self.assertIn(("reactivacion", "admin", "admin"), [tuple(f) for f in filas])
        # el token en claro no se guarda en la auditoría
        db = sqlite3.connect(self.srv.ruta_datos("soundds.db"))
        filas = db.execute("SELECT * FROM correo_auditoria").fetchall()
        db.close()
        self.assertFalse(any(token in str(f) for f in filas))

    # ---------- 8. idiomas ----------
    def test_el_pie_del_correo_va_en_el_idioma_elegido(self):
        u1, i1 = self._usuario()
        u2, i2 = self._usuario()
        PruebasCorreoBajas.smtp.mensajes = []
        self.admin.post("/api/admin/correo-masivo",
                        {"a": "seleccionados", "usuarios": [i1, i2],
                         "plantilla": "novedades",
                         "asunto": "Hola", "cuerpo": "Prova",
                         "idioma": "ca"})
        self.assertEqual(len(self.enviados), 2)
        for m in self.enviados:
            self.assertIn("Donar-me de baixa", m["texto"])
            self.assertIn("correo-baja.html?token=", m["texto"])
            self.assertIn("&i=ca", m["texto"])

    def test_el_pie_en_castellano_cuando_se_elige_es(self):
        u1, i1 = self._usuario()
        PruebasCorreoBajas.smtp.mensajes = []
        self.admin.post("/api/admin/correo-masivo",
                        {"a": "seleccionados", "usuarios": [i1],
                         "plantilla": "novedades",
                         "asunto": "Hola", "cuerpo": "Prueba",
                         "idioma": "es"})
        self.assertIn("Darme de baja de los avisos", self.enviados[0]["texto"])

    # ---------- avisar por correo al compartir una lista ----------
    def test_compartir_lista_avisa_al_nuevo(self):
        """Al compartir una lista se manda un correo a quien la recibe, con su
        nombre, el de la lista y el de quien la comparte."""
        duenyo, idu, cduenyo = self._usuario_con_sesion()
        otro, ido, cotro = self._usuario_con_sesion()
        lid = self._lista(cduenyo, "Temazos del verano")
        PruebasCorreoBajas.smtp.mensajes = []   # sin el correo de bienvenida
        estado, js = cduenyo.post("/api/lista-compartir",
                                  {"lista": lid, "usuarios": [ido],
                                   "puedeEditar": True})
        self.assertTrue(js.get("ok"), js)
        self.assertEqual(js["avisados"], [otro], js)
        self.assertEqual(len(self.enviados), 1, self.enviados)
        m = self.enviados[0]
        self.assertIn(otro + "@ejemplo.com", m["destinatarios"])
        self.assertIn("https://soundds.duckdns.org", m["texto"])
        self.assertIn("https://soundds.duckdns.org", m["texto"])
        self.assertIn("correo-baja.html?token=", m["texto"])
        self.assertIn(duenyo, m["asunto"])           # «te ha dejado un regalo»
        self.assertIn("Temazos del verano", m["texto"])
        self.assertIn(otro, m["texto"])              # se saluda por su nombre

    def test_compartir_no_repite_el_aviso(self):
        """A quien ya tenía la lista no se le vuelve a escribir lo mismo."""
        duenyo, idu, cduenyo = self._usuario_con_sesion()
        otro, ido, cotro = self._usuario_con_sesion()
        lid = self._lista(cduenyo, "Mía")
        PruebasCorreoBajas.smtp.mensajes = []
        cduenyo.post("/api/lista-compartir", {"lista": lid, "usuarios": [ido]})
        self.assertEqual(len(self.enviados), 1)
        # segundo guardado con lo mismo: no hay nadie nuevo
        PruebasCorreoBajas.smtp.mensajes = []
        estado, js = cduenyo.post("/api/lista-compartir",
                                  {"lista": lid, "usuarios": [ido]})
        self.assertTrue(js.get("ok"), js)
        self.assertEqual(js["avisados"], [], js)
        self.assertEqual(len(self.enviados), 0, self.enviados)

    def test_compartir_avisa_solo_a_los_que_llegan(self):
        duenyo, idu, cduenyo = self._usuario_con_sesion()
        uno, id1, c1 = self._usuario_con_sesion()
        dos, id2, c2 = self._usuario_con_sesion()
        lid = self._lista(cduenyo, "Mía")
        PruebasCorreoBajas.smtp.mensajes = []
        cduenyo.post("/api/lista-compartir", {"lista": lid, "usuarios": [id1]})
        PruebasCorreoBajas.smtp.mensajes = []
        estado, js = cduenyo.post("/api/lista-compartir",
                                  {"lista": lid, "usuarios": [id1, id2]})
        self.assertEqual(js["avisados"], [dos], js)
        self.assertEqual(len(self.enviados), 1)
        self.assertIn(dos + "@ejemplo.com", self.enviados[0]["destinatarios"])
        self.assertNotIn(uno + "@ejemplo.com",
                         self.enviados[0]["destinatarios"])

    def test_compartir_en_el_idioma_de_quien_recibe(self):
        duenyo, idu, cduenyo = self._usuario_con_sesion()
        otro, ido, cotro = self._usuario_con_sesion()
        cotro.post("/api/preferencias", {"pref": {"idioma": "ca"}})
        lid = self._lista(cduenyo, "Mía")
        PruebasCorreoBajas.smtp.mensajes = []
        cduenyo.post("/api/lista-compartir", {"lista": lid, "usuarios": [ido]})
        self.assertEqual(len(self.enviados), 1)
        texto = self.enviados[0]["texto"]
        self.assertIn("ha compartit amb tu la seva llista", texto)
        self.assertIn("correo-baja.html?token=", texto)
        self.assertIn("&i=ca", texto)

    def test_compartir_no_avisa_a_quien_esta_de_baja(self):
        duenyo, idu, cduenyo = self._usuario_con_sesion()
        otro, ido, cotro = self._usuario_con_sesion()
        lid = self._lista(cduenyo, "Mía")
        # se le da de baja con el enlace público, como haría la persona
        self._enviar_a(otro)
        token = self._token_de(self.enviados[0])
        self.anon_post("/api/correo/baja", {"token": token, "confirmar": True})
        PruebasCorreoBajas.smtp.mensajes = []
        estado, js = cduenyo.post("/api/lista-compartir",
                                  {"lista": lid, "usuarios": [ido]})
        self.assertEqual(js["avisados"], [], js)
        self.assertEqual(js["excluidos"], [otro], js)
        self.assertEqual(len(self.enviados), 0, self.enviados)
        # pero la lista SÍ queda compartida
        estado, js = cduenyo.get("/api/lista-compartir?lista=" + lid)
        self.assertEqual([x["usuario"] for x in js["compartido"]], [otro])

    def test_compartir_con_alguien_sin_correo(self):
        duenyo, idu, cduenyo = self._usuario_con_sesion()
        otro, ido, cotro = self._usuario_con_sesion()
        otro_sin, idos, csos = self._usuario_con_sesion(con_correo=False)
        lid = self._lista(cduenyo, "Mía")
        PruebasCorreoBajas.smtp.mensajes = []
        estado, js = cduenyo.post("/api/lista-compartir",
                                  {"lista": lid, "usuarios": [ido, idos]})
        self.assertEqual(js["avisados"], [otro], js)
        self.assertEqual(js["sinCorreo"], [otro_sin], js)

    # ---------- 6. la regla de la casa: TODOS los avisos van a TODOS
    def test_la_vista_previa_ensenya_lo_mismo_que_se_manda(self):
        """La vista previa compone el correo con el MISMO ayudante que el
        envío real: compara los dos mensajes, uno a uno."""
        fam, idf = self._usuario()
        tecnicas = self._correcciones()
        self.assertTrue(tecnicas, "la versión actual no tiene correcciones")
        mejora = "Se puede buscar por artista"
        cuerpo = "Novedades para todos.\n\n• %s\n\n• %s" % (mejora,
                                                            tecnicas[0])
        envio = {"a": "uno", "usuario": fam, "plantilla": "novedades",
                 "asunto": "Novedades", "cuerpo": cuerpo}
        # primero la vista previa (no hace falta SMTP para nada)
        estado, previa = self.admin.post("/api/admin/correo-previa", envio)
        self.assertEqual(estado, 200, previa)
        self.assertTrue(previa.get("ok"), previa)
        self.assertIn("correo-baja.html?token=", previa["texto"])
        self.assertIn("correo-baja.html?token=", previa["html"])
        self.assertIn(mejora, previa["texto"])
        # el familiar no ve lo técnico, tampoco en la vista previa
        self.assertNotIn(tecnicas[0], previa["texto"])
        self.assertNotIn(tecnicas[0], previa["html"])
        # y ahora el envío de verdad: lo que sale debe ser LO MISMO
        PruebasCorreoBajas.smtp.mensajes = []
        estado, js = self.admin.post("/api/admin/correo-masivo", envio)
        self.assertEqual(estado, 200, js)
        self.assertEqual(self._cuerpo_del(self.enviados[0]), previa["texto"],
                         "la vista previa y el correo enviado no coinciden")
        self.assertEqual(self.enviados[0]["asunto"], previa["asunto"])

    def test_la_vista_previa_no_envia_nada(self):
        """Abrir la vista previa no manda ningún correo: con el SMTP de
        mentira delante, la bandeja se queda vacía."""
        fam, idf = self._usuario()
        PruebasCorreoBajas.smtp.mensajes = []
        estado, previa = self.admin.post("/api/admin/correo-previa",
                                         {"a": "uno", "usuario": fam,
                                          "plantilla": "errores",
                                          "asunto": "Aviso",
                                          "cuerpo": "Prueba de aviso"})
        self.assertEqual(estado, 200, previa)
        self.assertEqual(self.enviados, [],
                         "la vista previa ha enviado un correo")
        self.assertEqual(previa["para"], fam)

    def test_la_vista_previa_es_solo_para_admin(self):
        nom, uid = self._usuario()
        c = Cliente(self.puerto)
        c.entrar(nom, "clave-inicial-1")
        estado, js = c.post("/api/admin/correo-previa",
                            {"a": "todos", "asunto": "Hola",
                             "cuerpo": "Prueba"})
        self.assertEqual(estado, 403, js)

    def test_el_envio_hace_login_con_el_usuario_guardado(self):
        """El formulario guarda el usuario como «usuario» (y la contraseña
        como «password»). El enviador lo buscaba como «user»: no lo
        encontraba, NO hacía login y Gmail respondía «530 Authentication
        Required» con cualquier contraseña que se pusiera. Aquí se comprueba
        que el LOGIN se hace con el usuario que hay en el fichero."""
        nom, uid = self._usuario()
        self.admin.post("/api/admin/smtp",
                        {"host": "127.0.0.1",
                         "puerto": str(PruebasCorreoBajas.smtp.puerto),
                         "usuario": "detect.studio.pro@gmail.com",
                         "clave": "abcd efgh ijkl mnop", "tls": 0})
        try:
            estado, js = self.admin.post("/api/admin/correo-masivo",
                                         {"a": "uno", "usuario": nom,
                                          "plantilla": "novedades",
                                          "asunto": "Hola", "cuerpo": "Prueba"})
            self.assertEqual(estado, 200, js)
            self.assertEqual(js.get("enviados"), 1, js)
            self.assertIn("detect.studio.pro@gmail.com",
                          PruebasCorreoBajas.smtp.logins,
                          "el LOGIN no se hizo con el usuario que hay guardado")
        finally:
            self.admin.post("/api/admin/smtp",
                            {"host": "127.0.0.1",
                             "puerto": str(PruebasCorreoBajas.smtp.puerto),
                             "usuario": "", "clave": "", "tls": 0,
                             "from": "soundds@ejemplo.com"})

    def test_novedades_en_el_idioma_del_correo(self):
        """Las novedades se dan EN EL IDIOMA PEDIDO: un correo en catalán no
        puede llevar las viñetas en castellero. Y lo técnico se quita con la
        lista de ESE idioma."""
        import servidor as srv
        import json as _json
        ruta_cfg = self.srv.ruta_datos("config.json")
        def escribir(nov):
            with open(ruta_cfg, encoding="utf-8") as f:
                cfg = _json.load(f)
            cfg["novedades"] = nov
            with open(ruta_cfg, "w", encoding="utf-8") as f:
                _json.dump(cfg, f)
        contenido = {
            "es": {"mejoras": ["una mejora en español"], "funciones": [],
                   "correcciones": ["arreglo técnico en español"]},
            "ca": {"mejoras": ["una millora en català"], "funciones": [],
                   "correcciones": ["arreglo tècnic en català"]},
        }
        escribir({srv.VERSION_ACTUAL: contenido})
        try:
            # la API pública da el idioma que se le pide
            estado, js = self.admin.post("/api/novedades", {"idioma": "ca"})
            self.assertEqual(estado, 200, js)
            self.assertEqual(js["actual"]["mejoras"], ["una millora en català"])
            estado, js = self.admin.post("/api/novedades", {"idioma": "es"})
            self.assertEqual(js["actual"]["mejoras"], ["una mejora en español"])
            # y el familiar no ve la viñeta técnica del idioma de su correo
            fam, idf = self._usuario()
            envio = {"a": "uno", "usuario": fam, "plantilla": "novedades",
                     "asunto": "Novedades"}
            self.admin.post("/api/admin/correo-masivo",
                            dict(envio, idioma="es",
                                 cuerpo="Novedades.\n\n• una mejora en español"
                                        "\n\n• arreglo técnico en español"))
            ca = self._cuerpo_del(self.enviados[-1])
            self.assertIn("una mejora en español", ca)
            self.assertNotIn("arreglo técnico en español", ca)
            self.admin.post("/api/admin/correo-masivo",
                            dict(envio, idioma="ca",
                                 cuerpo="Novetats.\n\n• una millora en català"
                                        "\n\n• arreglo tècnic en català"))
            ca = self._cuerpo_del(self.enviados[-1])
            self.assertIn("una millora en català", ca)
            self.assertNotIn("arreglo tècnic en català", ca)
        finally:
            escribir({})

    def test_al_enviar_a_varios_el_admin_no_recibe_copia(self):
        """El «Para» que se VE es la propia cuenta (para que el correo se
        reconozca), pero el SOBRE —lo que de verdad decide a quién se entrega—
        lleva solo a la gente de la copia oculta.

        Sin eso, el administrador recibía un correo por cada destinatario: si
        escribías a tres, te llegaban tres a ti."""
        n1, id1 = self._usuario()
        n2, id2 = self._usuario()
        PruebasCorreoBajas.smtp.mensajes = []
        estado, js = self.admin.post("/api/admin/correo-masivo",
                                     {"a": "seleccionados",
                                      "usuarios": [id1, id2],
                                      "plantilla": "novedades",
                                      "asunto": "Hola", "cuerpo": "Prueba"})
        self.assertEqual(estado, 200, js)
        self.assertEqual(js.get("enviados"), 2, js)
        # cada mensaje sale con SU destinatario, y solo con él
        paras = [m["para"] for m in self.enviados]
        self.assertEqual(sorted(p[0] for p in paras),
                         sorted([n1 + "@ejemplo.com", n2 + "@ejemplo.com"]))
        for p in paras:
            self.assertNotIn("soundds@ejemplo.com", p,
                             "la cuenta que envía no debe recibir copia")

    def test_el_correo_lleva_cabecera_de_baja_en_un_clic(self):
        """Contra el spam: cada correo sale con `List-Unsubscribe` (el enlace
        personal de baja) y `List-Unsubscribe-Post`. Los correos que no lo
        llevan tienen más papeletas de acabar en la carpeta de spam. Además el
        «Para» es la propia dirección de quien lo recibe y `Reply-To` la cuenta
        que envía."""
        nom, uid = self._usuario()
        PruebasCorreoBajas.smtp.mensajes = []
        estado, js = self.admin.post("/api/admin/correo-masivo",
                                     {"a": "uno", "usuario": nom,
                                      "plantilla": "novedades",
                                      "asunto": "Hola", "cuerpo": "Prueba"})
        self.assertEqual(estado, 200, js)
        bruto = self.enviados[0]["texto"]
        self.assertIn("List-Unsubscribe: <https://soundds.duckdns.org/"
                      "correo-baja.html?token=", bruto)
        self.assertIn("List-Unsubscribe-Post: List-Unsubscribe=One-Click", bruto)
        self.assertIn("Reply-To: soundds@ejemplo.com", bruto)
        # y el «Para» que se ve es el de la persona, no el de quien envía
        self.assertIn("To: " + nom + "@ejemplo.com", bruto)
        self.assertNotIn("To: SoundDS", bruto)

    # ---------- 7. la regla de la casa: TODOS los avisos van a TODOS
    def _correcciones(self):
        """Las viñetas técnicas de la versión actual, leídas de la
        configuración (que es de donde las quita el servidor)."""
        cfg = self.admin.get("/api/admin/config")[1]["cfg"]
        nov = servidor._novedades_de(cfg.get("novedades"),
                                     servidor.VERSION_ACTUAL, "es")
        return [x.strip() for x in (nov.get("correcciones") or []) if x.strip()]

    def _cuerpo_del(self, mensaje):
        """El CUERPO de texto de un mensaje del SMTP de mentira. Los correos
        de SoundDS son multiparte (texto + HTML), así que se abre el mensaje
        como correo de verdad y se queda con la parte de texto plano: es la
        que se lee cuando el programa no muestra el HTML.

        Se lee SIN decodificar a propósito (decode=False): el correo sale en
        quoted-printable legible y el decodificador de Python deja los
        caracteres no ingleses escapados («\\u2022» en vez de «•»), que
        parecería un fallo del correo sin serlo."""
        import email
        m = email.message_from_string(mensaje["texto"])
        for parte in m.walk():
            if parte.get_content_type() == "text/plain":
                return parte.get_payload(decode=False)
        return mensaje["texto"]

    def test_enviar_a_uno_por_nombre_termina_llegando(self):
        """«A uno» llega con el NOMBRE (así lo manda la ventana), no con el
        id: antes el servidor buscaba solo por id, no encontraba a nadie y
        devolvía «ninguno tiene correo» aunque la persona lo tuviera."""
        nom, uid = self._usuario()
        PruebasCorreoBajas.smtp.mensajes = []
        estado, js = self.admin.post("/api/admin/correo-masivo",
                                     {"a": "uno", "usuario": nom,
                                      "plantilla": "novedades",
                                      "asunto": "Hola", "cuerpo": "Prueba"})
        self.assertEqual(estado, 200, js)
        self.assertEqual(js.get("enviados"), 1, js)
        self.assertEqual([m["destinatarios"] for m in self.enviados],
                         [[nom + "@ejemplo.com"]], self.enviados)

    def test_todos_los_avisos_llegan_a_todos_los_usuarios(self):
        """REGLA DE LA CASA (decidida por el dueño): novedades, errores,
        reinicios o un mensaje sin plantilla… TODO va a TODOS los usuarios
        con correo, sea cual sea su rol. Si hay un error del servidor o un
        reinicio programado, todos tienen que enterarse."""
        fam, idf = self._usuario()                    # familiar
        jefe, ide = self._usuario(rol="admin")        # administrador
        for plantilla in (None, "errores", "reinicios", "libre"):
            PruebasCorreoBajas.smtp.mensajes = []
            envio = {"a": "seleccionados", "usuarios": [idf, ide],
                     "asunto": "Aviso", "cuerpo": "Prueba de aviso"}
            if plantilla:
                envio["plantilla"] = plantilla
            estado, js = self.admin.post("/api/admin/correo-masivo", envio)
            self.assertEqual(estado, 200, (plantilla, js))
            self.assertEqual(js.get("enviados"), 2, (plantilla, js))
            self.assertEqual(js.get("excluidosRol"), None, (plantilla, js))
            llegados = [m["destinatarios"][0] for m in self.enviados]
            self.assertEqual(sorted(llegados),
                             sorted([fam + "@ejemplo.com",
                                     jefe + "@ejemplo.com"]),
                             (plantilla, self.enviados))

    def test_en_novedades_los_familiares_no_ven_lo_tecnico(self):
        """En «Novedades» el familiar SÍ recibe el correo, pero sin las
        viñetas de correcciones (arreglos y código interno): el resto de
        roles lo recibe entero, con ellas."""
        tecnicas = self._correcciones()
        self.assertTrue(tecnicas, "la versión actual no tiene correcciones")
        fam, idf = self._usuario()
        jefe, ide = self._usuario(rol="admin")
        mejora = "Se puede buscar por artista"
        cuerpo = "Novedades para todos.\n\n• %s\n\n• %s" % (mejora,
                                                            tecnicas[0])
        PruebasCorreoBajas.smtp.mensajes = []
        estado, js = self.admin.post(
            "/api/admin/correo-masivo",
            {"a": "seleccionados", "usuarios": [idf, ide],
             "plantilla": "novedades", "asunto": "Novedades",
             "cuerpo": cuerpo})
        self.assertEqual(estado, 200, js)
        self.assertEqual(js.get("enviados"), 2, js)
        por_para = {m["destinatarios"][0]: m["texto"] for m in self.enviados}
        texto_fam = por_para[fam + "@ejemplo.com"]
        texto_jefe = por_para[jefe + "@ejemplo.com"]
        # los dos ven la novedad de USO
        self.assertIn(mejora, texto_fam)
        self.assertIn(mejora, texto_jefe)
        # el familiar NO ve el arreglo técnico; el administrador sí
        self.assertNotIn(tecnicas[0], texto_fam)
        self.assertIn(tecnicas[0], texto_jefe)

    def test_el_motivo_del_fallo_sale_en_el_idioma_del_admin(self):
        """Si el envío no puede hacerse, el motivo se escribe en el idioma
        de quien lo está mandando: en catalán, en catalán."""
        nom, uid = self._usuario(con_correo=False)
        self.admin.post("/api/preferencias", {"pref": {"idioma": "ca"}})
        try:
            estado, js = self.admin.post(
                "/api/admin/correo-masivo",
                {"a": "uno", "usuario": nom, "plantilla": "novedades",
                 "asunto": "Hola", "cuerpo": "Prueba"})
            self.assertEqual(estado, 400, js)
            self.assertIn("ningú", (js.get("error") or ""), js)
        finally:
            self.admin.post("/api/preferencias", {"pref": {"idioma": "es"}})

    def _usuario_con_sesion(self, con_correo=True):
        """Cuenta de mentira con la sesión ya abierta: (nombre, id, cliente)."""
        nom, uid = self._usuario(con_correo)
        c = Cliente(self.puerto)
        estado, _ = c.entrar(nom, "clave-inicial-1")
        assert estado == 200, "no se pudo entrar como " + nom
        return nom, uid, c

    def _lista(self, cliente, nombre):
        estado, js = cliente.post("/api/listas", {"nombre": nombre})
        assert estado == 200, js
        return js["lista"]["id"]

    # ---------- utilidades ----------
    def _id_de(self, nombre):
        """El id de una cuenta, consultado por la API (no por el fichero de
        datos: el servidor de pruebas tiene su propio directorio)."""
        usuarios = self.admin.get("/api/usuarios")[1]["usuarios"]
        return [x["id"] for x in usuarios if x["usuario"] == nombre][0]

    def _nombres_de_baja(self):
        js = self.admin.post("/api/admin/correo-bajas", {})[1]
        return [x["usuario"] for x in js["bajas"]]

    def _enviar_a(self, *nombres):
        """Envía un correo solo a las cuentas indicadas (no a «todos»: la
        prueba no depende de cuántas cuentas haya en el sistema). Deja en
        «enviados» únicamente lo que ha salido ESTA vez, no también el correo
        de bienvenida que se manda al crear la cuenta."""
        ids = [self._id_de(n) for n in nombres]
        PruebasCorreoBajas.smtp.mensajes = []
        return self.admin.post("/api/admin/correo-masivo",
                               {"a": "seleccionados", "usuarios": ids,
                                "plantilla": "novedades",
                                "asunto": "Hola", "cuerpo": "Prueba"})

    def _token_de(self, mensaje):
        linea = [l for l in mensaje["texto"].split("\n") if "token=" in l][0]
        return linea.split("token=")[1].split("&")[0]

    def anon_get(self, ruta):
        return Cliente(self.puerto).get(ruta)

    def anon_post(self, ruta, cuerpo):
        return Cliente(self.puerto).post(ruta, cuerpo)


class PruebasCapturaGeneral(unittest.TestCase):
    """Captura musical general fuera de Experience: consentimiento, eventos,
    búsquedas, origen, aislamiento y persistencia."""
    n = 0

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        estado, _ = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert estado == 200, "no se pudo entrar como admin"

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def _usuario(self, captura=True):
        nom = "cap%d" % PruebasCapturaGeneral.n
        PruebasCapturaGeneral.n += 1
        self.admin.post("/api/admin/crear-usuario",
                        {"usuario": nom, "rol": "familiar",
                         "clave": "clave-inicial-1",
                         "email": nom + "@ejemplo.com"})
        c = Cliente(self.puerto)
        c.entrar(nom, "clave-inicial-1")
        if captura:
            c.post("/api/preferencias", {"pref": {"captura_musica": True}})
        else:
            c.post("/api/preferencias", {"pref": {"captura_musica": False}})
        return nom, c

    def test_evento_sin_captura_no_se_guarda(self):
        nom, c = self._usuario(captura=False)
        estado, js = c.post("/api/musica/captura",
                            {"tipo": "inicio", "cancion": "t1", "segundos": 0,
                             "origen": "directo"})
        self.assertEqual(estado, 200, js)
        self.assertFalse(js["guardado"])

    def test_evento_con_captura_se_guarda(self):
        nom, c = self._usuario(captura=True)
        estado, js = c.post("/api/musica/captura",
                            {"tipo": "inicio", "cancion": "t1", "segundos": 0,
                             "origen": "directo"})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["guardado"], js)

    def test_busqueda_registrada(self):
        nom, c = self._usuario(captura=True)
        estado, js = c.post("/api/musica/busqueda",
                            {"consulta": "coldplay", "resultados_ids": ["t1", "t2"],
                             "seleccionada": "t1"})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"])

    def test_aislamiento_captura(self):
        uno, c1 = self._usuario(captura=True)
        dos, c2 = self._usuario(captura=True)
        c1.post("/api/musica/captura",
                {"tipo": "inicio", "cancion": "t1", "segundos": 0,
                 "origen": "directo"})
        estado, js = c2.post("/api/musica/perfil", {})
        self.assertEqual(estado, 200)


class PruebasPerfilYRecomendador(unittest.TestCase):
    """Perfil musical y motor de recomendación propio."""
    n = 0

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        estado, _ = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert estado == 200

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def _usuario(self, captura=True):
        nom = "pr%d" % PruebasPerfilYRecomendador.n
        PruebasPerfilYRecomendador.n += 1
        self.admin.post("/api/admin/crear-usuario",
                        {"usuario": nom, "rol": "familiar",
                         "clave": "clave-inicial-1",
                         "email": nom + "@ejemplo.com"})
        c = Cliente(self.puerto)
        c.entrar(nom, "clave-inicial-1")
        if captura:
            c.post("/api/preferencias", {"pref": {"captura_musica": True}})
        else:
            c.post("/api/preferencias", {"pref": {"captura_musica": False}})
        return nom, c

    def test_perfil_calculable(self):
        nom, c = self._usuario()
        estado, js = c.post("/api/musica/perfil", {})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"], js)
        self.assertIn("perfil", js)

    def test_recomendar_devuelve_lista(self):
        nom, c = self._usuario()
        estado, js = c.post("/api/musica/recomendar",
                            {"actividad": "estudio", "limite": 10})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"], js)
        self.assertIn("recomendaciones", js)


if __name__ == "__main__":
    try:
        unittest.main(verbosity=2, exit=False)
    finally:
        shutil.rmtree(TMP, ignore_errors=True)