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
        estado, js = self.admin.get("/api/admin/smtp") if False else self.admin.post("/api/admin/smtp", {})
        self.assertEqual(js["host"], "smtp.ejemplo.com")
        self.assertEqual(js["usuario"], "yo")
        self.assertNotIn("password", js)

    def test_probar_correo_sin_correo_de_admin(self):
        estado, js = self.admin.post("/api/admin/probar-correo", {})
        self.assertEqual(estado, 400, js)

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
        self.assertIn("local", fuentes)        # lo de casa, por delante
        self.assertIn("deezer", fuentes)       # y lo de internet
        self.assertEqual(js["resultados"][0]["fuente"], "local")
        # sin sesión no se busca
        self.assertEqual(self.anon.post("/api/buscar", {"texto": "algo"})[0], 401)
        # texto demasiado corto: nada, pero sin error
        estado, js = c.post("/api/buscar", {"texto": "a"})
        self.assertEqual(js["resultados"], [])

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
        nomA, cA = self.usuario_nuevo()
        cA.entrar(nomA, "clave-inicial-1")
        nomB, cB = self.usuario_nuevo()
        cB.entrar(nomB, "clave-inicial-1")
        _, js1 = cA.post("/api/guardar", {"ficha": self.CANDIDATO})
        estado, js2 = cB.post("/api/guardar", {"ficha": self.CANDIDATO})
        self.assertEqual(estado, 200, js2)
        self.assertEqual(js1["cancion"]["id"], js2["cancion"]["id"])
        self.assertTrue(js2.get("reutilizada"))
        estado, js = self.anon.get("/api/biblioteca")
        repetidas = [x for x in js["canciones"] if x["titulo"] == "Viva La Vida"]
        self.assertEqual(len(repetidas), 1, "se ha duplicado la ficha")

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

    MODULOS = ["js/app.js", "js/i18n.js", "lab/SoundDSPlayer.js", "sw.js"]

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
        with io.open(os.path.join(BASE, "js", "i18n.js"), encoding="utf-8") as f:
            t = f.read()
        i = t.index("  %s: {" % idioma)
        j = t.index("  es: {") if idioma == "ca" else t.index("  ca: {")
        if i > j:
            i, j = j, i
        return set(re.findall(r"""['"]([a-zA-Z][\w.]*)['"]\s*:""", t[i:j]))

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
                                     {"a": "todos", "asunto": "Hola",
                                      "cuerpo": "Prueba"})
        self.assertFalse(js.get("ok"), js)
        self.assertEqual(js.get("enviados"), 0, js)
        self.assertIn("smtp", (js.get("error") or "").lower(), js)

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


if __name__ == "__main__":
    try:
        unittest.main(verbosity=2, exit=False)
    finally:
        shutil.rmtree(TMP, ignore_errors=True)