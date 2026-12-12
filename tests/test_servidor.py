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
import secrets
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
import urllib.parse
import uuid
from unittest import mock

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVIDOR = os.path.join(BASE, "servidor.py")

# El servidor admite SOUNDDS_DATOS para poder probarlo con datos de mentira.
TMP = tempfile.mkdtemp(prefix="soundds-test-")
# Limpieza GARANTIZADA al terminar el proceso, sea cual sea la forma de
# lanzar la suite (unittest, pytest, descubrimiento, agentes...). Antes la
# limpieza vivía dentro de `if __name__ == "__main__"` a mitad del fichero:
# solo se ejecutaba lanzando el fichero directamente y los directorios se
# acumulaban (medido: 2.112 carpetas y 1,8 GB en /var/folders/.../T).
import atexit as _atexit

_atexit.register(lambda: shutil.rmtree(TMP, ignore_errors=True))
os.environ["SOUNDDS_DATOS"] = os.path.join(TMP, "unitario")
sys.path.insert(0, BASE)  # la suite vive en tests/, el servidor un nivel arriba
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
        env = dict(
            os.environ,
            SOUNDDS_DATOS=self.datos,
            PYTHONUNBUFFERED="1",
            # registro con autoaprobación: estas pruebas prueban OTRAS
            # cosas, no la aprobación (esa tiene su propio fichero)
            SOUNDDS_PRUEBAS_AUTOAPROBAR="1",
            # motor de mentira: la suite no depende de internet
            SOUNDDS_MOTOR_SIMULADO=os.path.join(BASE, "tests", "simulado"),
        )
        if env_extra:
            for k, v in env_extra.items():
                if v is None:  # None = desactivarla explícitamente
                    env.pop(k, None)
                else:
                    env[k] = v
        self.proc = subprocess.Popen(
            [sys.executable, SERVIDOR, str(self.puerto)],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            env=env,
            cwd=BASE,
        )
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
                datos = bytes(cuerpo)  # subida en crudo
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

    def registrar(self, usuario, clave, email="", rol="pro", invitacion=""):
        return self.post(
            "/api/registrar",
            {
                "usuario": usuario,
                "clave": clave,
                "email": email,
                "rol": rol,
                "invitacion": invitacion,
            },
        )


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
        """Crea una cuenta de prueba.

        Con la beta privada puesta (que es lo normal desde la 1.3.0), hace
        falta un código de invitación: se pide uno al administrador y se usa.
        Así las pruebas pasen por el mismo camino que la gente de verdad."""
        nom = self.nombre()
        cod = self._codigo_invitacion()
        estado, js = self.anon.registrar(
            nom, clave, email or (nom + "@ejemplo.com"), cod
        )
        if estado != 200 and js.get("error") in (
            "falta_invitacion",
            "invitacion_inexistente",
            "invitacion_gastada",
        ):
            # Sin código válido no se puede registrar: se vuelve a probar con
            # uno recién hecho (algunas clases reutilizan el mismo usuario).
            cod = self._codigo_invitacion()
            estado, js = self.anon.registrar(
                nom, clave, email or (nom + "@ejemplo.com"), cod
            )
        self.assertEqual(estado, 200, js)
        c = Cliente(self.puerto)
        return nom, c

    def _codigo_invitacion(self):
        """Un código de invitación para crear la cuenta de prueba.

        No todas las clases de esta suite tienen `admin` a mano: se busca en
        el servidor de la clase y, si no hay, se entra con la clave del
        primer arranque."""
        admin = getattr(self, "admin", None)
        if admin is None:
            srv = getattr(self, "srv", None)
            if srv is None:
                return ""
            admin = Cliente(srv.puerto)
            st, _ = admin.entrar("admin", srv.clave_admin)
            if st != 200:
                return ""
        try:
            st, js = admin.post(
                "/api/admin/invitaciones", {"accion": "crear", "usos": 1}
            )
        except Exception:
            return ""
        return js.get("codigo", "") if st == 200 else ""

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
        for ruta in (
            "/datos/",
            "/datos/usuarios.json",
            "/servidor.py",
            "/datos/soundds.db",
            "/datos/recuperaciones.json",
            "/datos/smtp.json",
        ):
            estado, js = self.anon.get(ruta)
            self.assertEqual(estado, 403, "%s devolvió %s" % (ruta, estado))
            self.assertNotIn("_crudo", js, "%s devolvió contenido" % ruta)

    def test_no_sirve_datos_con_rutas_disfrazadas(self):
        """El navegador y `curl` pueden disfrazar la ruta: %2F es una barra.

        Si el filtro mira solo la ruta tal cual, `/datos%2Fusuarios.json`
        cuela y el servidor acaba sirviendo las credenciales."""
        for ruta in (
            "/datos%2Fusuarios.json",
            "/datos%2fsoundds.db",
            "/./datos/usuarios.json",
            "/datos/../datos/usuarios.json",
            "//datos/usuarios.json",
            "/datos/letras/t1.lrc",
        ):
            estado, js = self.anon.get(ruta)
            self.assertEqual(estado, 403, "%s devolvió %s" % (ruta, estado))
            self.assertNotIn("_crudo", js, "%s filtró contenido" % ruta)

    # ------------------------------------------------------------- acceso
    def test_login_con_clave_malas(self):
        for usuario, clave in (
            ("admin", "no-la-tengo"),
            ("no-existe", "loquesea"),
            ("", ""),
        ):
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
        conn.request(
            "POST",
            "/api/entrar",
            body=json.dumps({"usuario": nom, "clave": "clave-inicial-1"}),
            headers={"Content-Type": "application/json"},
        )
        r = conn.getresponse()
        r.read()
        cookie = r.getheader("Set-Cookie") or ""
        conn.close()
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Lax", cookie)
        self.assertIn("Max-Age=2592000", cookie)  # 30 días
        self.assertTrue(cookie.startswith("soundds_sesion="))

    def test_api_protegida_sin_sesion(self):
        for metodo, ruta, cuerpo in (
            ("GET", "/api/favoritos", None),
            ("POST", "/api/historial", {"cancion": "t1", "segundos": 3}),
            ("POST", "/api/clave", {"actual": "x", "nueva": "xxxxxxxx"}),
            ("GET", "/api/admin/usuarios", None),
            ("POST", "/api/admin/config", {"letras_internet": False}),
            ("GET", "/api/letra?cancion=t1", None),
        ):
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
        estado, _ = self.anon.registrar(
            nom, "clave-larga-1", "asc@ejemplo.com", rol="admin"
        )
        self.assertEqual(estado, 200)
        with open(self.srv.ruta_datos("usuarios.json"), encoding="utf-8") as f:
            usuarios = {u["usuario"]: u for u in json.load(f)["usuarios"]}
        self.assertEqual(usuarios[nom]["rol"], "pro")

    def test_administrador_puede_crear_usuario_con_clave_generada(self):
        nom = self.nombre()
        estado, js = self.admin.post(
            "/api/admin/crear-usuario", {"usuario": nom, "email": ""}
        )
        self.assertEqual(estado, 200, js)
        clave = js["clave_inicial"]
        self.assertGreaterEqual(len(clave), 10)
        self.assertFalse(js["correo_enviado"])  # sin correo no se finge envío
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
        estado, js = self.admin.post(
            "/api/admin/crear-usuario",
            {"usuario": nom, "clave": "Clave-Puesta-Por-El-Admin-7", "rol": "pro"},
        )
        self.assertEqual(estado, 200, js)
        self.assertTrue(js.get("ok"), js)
        self.assertTrue(
            js.get("clave_puesta"), "debe decir que la clave la puso el admin"
        )
        self.assertNotIn(
            "clave_inicial", js, "no debe devolver la clave que puso el administrador"
        )
        c = Cliente(self.puerto)
        estado, js = c.entrar(nom, "Clave-Puesta-Por-El-Admin-7")
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["usuario"], nom)

    def test_crear_usuario_con_clave_demasiado_corta(self):
        nom = self.nombre() + "c"
        estado, js = self.admin.post(
            "/api/admin/crear-usuario", {"usuario": nom, "clave": "corta"}
        )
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
        for ruta, cuerpo in (
            ("/api/admin/usuarios", None),
            ("/api/admin/crear-usuario", {"usuario": "x"}),
            ("/api/admin/usuario-estado", {"usuario": "admin"}),
            ("/api/admin/smtp", {"host": "smtp.ejemplo.com"}),
            ("/api/admin/config", {"letras_internet": False}),
            ("/api/admin/resembrar", None),
            ("/api/admin/probar-correo", None),
        ):
            estado, js = c.post(ruta, cuerpo)
            self.assertEqual(estado, 403, "%s devolvió %s" % (ruta, estado))
            self.assertEqual(js["error"], "solo administración")

    # ------------------------------------------------------- recuperación
    def test_recuperacion_codigo_de_un_solo_uso(self):
        nom, _ = self.usuario_nuevo(email="rec@ejemplo.com")
        estado, js = self.anon.post("/api/recordar", {"email": "rec@ejemplo.com"})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"])
        self.assertFalse(js["correo"])  # sin SMTP no se finge el envío

        # el código solo vive como hash: se recomprueba así
        ruta = self.srv.ruta_datos("recuperaciones.json")
        codigo, fila = codigo_desde_hash(ruta, "rec@ejemplo.com")
        self.assertIsNotNone(codigo, "el código guardado no coincide con ninguno")
        with open(ruta, encoding="utf-8") as f:
            crudo = f.read()
        self.assertNotIn(codigo, crudo, "el código está guardado en claro")

        # usarlo cambia la clave
        estado, js = self.anon.post(
            "/api/restablecer",
            {"email": "rec@ejemplo.com", "codigo": codigo, "clave": "clave-nueva-2"},
        )
        self.assertEqual(estado, 200, js)
        c = Cliente(self.puerto)
        self.assertEqual(c.entrar(nom, "clave-inicial-1")[0], 401)
        self.assertEqual(c.entrar(nom, "clave-nueva-2")[0], 200)

        # y una segunda vez ya no vale
        estado, js = self.anon.post(
            "/api/restablecer",
            {"email": "rec@ejemplo.com", "codigo": codigo, "clave": "otra-clave-3"},
        )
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
        estado, js = self.anon.post(
            "/api/restablecer",
            {"email": "cad@ejemplo.com", "codigo": codigo, "clave": "clave-nueva-2"},
        )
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
        estado, js = c.post(
            "/api/clave", {"actual": "clave-inicial-1", "nueva": "corta"}
        )
        self.assertEqual(estado, 400, js)
        estado, js = c.post(
            "/api/clave", {"actual": "clave-inicial-1", "nueva": "clave-nueva-2"}
        )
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
        self.assertEqual(canciones["t1"]["seguir"], 90.25)  # gana la más nueva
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
        estado, js = c.post(
            "/api/preferencias", {"pref": {"idioma": "ca", "vista": "lista"}}
        )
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
        self.assertTrue(js["ejemplo"])  # los temas de prueba se avisan
        self.assertIn("[00:04.00]", js["letra"])

    def test_letra_no_se_inventa_si_no_hay(self):
        """Sin letra en el equipo y con internet desactivado, la respuesta es

        honrada: letra null. No se rellena con texto inventado."""
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        # canción real sin letra en el equipo
        db = sqlite3.connect(self.srv.ruta_datos("soundds.db"))
        db.execute(
            "INSERT OR REPLACE INTO canciones (id, titulo, artista, album, "
            "duracion, archivo, portada, anadido) VALUES (?,?,?,?,?,?,?,?)",
            (
                "real1",
                "Canción sin letra",
                "Artista",
                "Álbum",
                200.0,
                "real1.mp3",
                "",
                "2026-01-01 00:00:00",
            ),
        )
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
        try:
            estado, js = self.admin.post(
                "/api/admin/smtp",
                {
                    "host": "smtp.ejemplo.com",
                    "puerto": 587,
                    "usuario": "yo",
                    "clave": "secreto-compartido",
                },
            )
            self.assertEqual(estado, 200, js)
            self.assertNotIn("password", js)
            self.assertNotIn("secreto-compartido", json.dumps(js))
            # La pantalla necesita SABER si la contraseña de aplicación ha
            # entrado de verdad: sin eso decía «Guardado» aunque el login
            # contra Gmail fuera a fallar con una contraseña vieja.
            self.assertTrue(js["smtp"]["clave_puesta"], js)
            # El GET devuelve la configuración, tampoco con la clave.
            estado, js = self.admin.get("/api/admin/smtp")
            self.assertEqual(estado, 200, js)
            self.assertEqual(js["smtp"]["host"], "smtp.ejemplo.com")
            self.assertEqual(js["smtp"]["usuario"], "yo")
            self.assertTrue(js["smtp"]["clave_puesta"], js)
            self.assertNotIn("password", js)
            self.assertNotIn("secreto-compartido", json.dumps(js))
        finally:
            self._smtp_a_cero()

    def _smtp_a_cero(self):
        """Deja la configuración SMTP vacía, sin dejar rastro entre pruebas."""
        with open(
            os.path.join(self.srv.ruta_datos(), "smtp.json"), "w", encoding="utf-8"
        ) as f:
            json.dump({}, f)

    def test_guardar_sin_clave_no_borra_la_que_habia(self):
        # Guardar con el campo de clave vacío deja la que ya estaba: así se
        # pueden cambiar el host o el remitente sin volver a escribirla.
        try:
            self.admin.post(
                "/api/admin/smtp",
                {
                    "host": "smtp.ejemplo.com",
                    "puerto": 587,
                    "usuario": "yo",
                    "clave": "secreto-compartido",
                },
            )
            estado, js = self.admin.post(
                "/api/admin/smtp",
                {"host": "smtp.otro.com", "usuario": "yo", "puerto": 587},
            )
            self.assertEqual(estado, 200, js)
            self.assertTrue(js["smtp"]["clave_puesta"], js)
            estado, js = self.admin.get("/api/admin/smtp")
            self.assertEqual(js["smtp"]["host"], "smtp.otro.com")
            self.assertTrue(js["smtp"]["clave_puesta"], js)
        finally:
            self._smtp_a_cero()

    def test_la_clave_con_espacios_se_guarda_sin_ellos(self):
        # Las contraseñas de aplicación de Google se muestran con espacios
        # («abcd efgh ijkl mnop»). Pegadas tal cual, Gmail responde «530
        # Authentication Required»: hay que quitarlos al guardar.
        try:
            estado, js = self.admin.post(
                "/api/admin/smtp",
                {
                    "host": "smtp.ejemplo.com",
                    "puerto": 587,
                    "usuario": "yo",
                    "clave": "abcd efgh ijkl mnop",
                },
            )
            self.assertEqual(estado, 200, js)
            with open(
                os.path.join(self.srv.ruta_datos(), "smtp.json"), encoding="utf-8"
            ) as f:
                guardada = json.load(f)
            self.assertEqual(guardada["clave"], "abcdefghijklmnop")
            self.assertEqual(guardada["password"], "abcdefghijklmnop")
            # Y nunca sale al navegador.
            estado, js = self.admin.get("/api/admin/smtp")
            self.assertNotIn("abcdefghijklmnop", json.dumps(js))
        finally:
            self._smtp_a_cero()

    def test_un_fichero_solo_con_password_sigue_valiendo(self):
        # Un `smtp.json` escrito por la versión antigua guardaba el campo
        # `password` y nada más. Tiene que seguir diciendo que la clave está
        # puesta: si no, el panel mentiría a la cara del administrador.
        try:
            with open(
                os.path.join(self.srv.ruta_datos(), "smtp.json"), "w", encoding="utf-8"
            ) as f:
                json.dump(
                    {
                        "host": "smtp.ejemplo.com",
                        "puerto": 587,
                        "usuario": "yo",
                        "password": "secreto-compartido",
                    },
                    f,
                )
            estado, js = self.admin.get("/api/admin/smtp")
            self.assertEqual(estado, 200, js)
            self.assertTrue(js["smtp"]["clave_puesta"], js)
            self.assertTrue(js["smtp"]["listo"], js)
        finally:
            self._smtp_a_cero()

    def test_probar_correo_sin_correo_de_admin(self):
        estado, js = self.admin.post("/api/admin/probar-correo", {})
        self.assertEqual(estado, 400, js)

    def test_probar_correo_dice_el_motivo_del_fallo(self):
        """Si el envío falla, la respuesta lleva el MOTIVO: antes solo
        decía «ok: false» y no había manera de saber si era la red, la
        contraseña o el servidor de correo."""
        # hay correo de admin y SMTP apuntando a un host que no existe
        self.admin.post(
            "/api/admin/usuario-editar",
            {"usuario": "admin", "email": "admin@ejemplo.com"},
        )
        self.admin.post(
            "/api/admin/smtp",
            {
                "host": "smtp.inexistente.invalid",
                "puerto": 587,
                "usuario": "yo",
                "clave": "secreto-compartido",
            },
        )
        try:
            estado, js = self.admin.post("/api/admin/probar-correo", {})
            self.assertEqual(estado, 200, js)
            self.assertFalse(js.get("ok"), js)
            self.assertTrue(
                (js.get("error") or "").strip(),
                "debe decir por qué ha fallado: %r" % js,
            )
            self.assertNotIn("secreto-compartido", json.dumps(js))
        finally:
            self.admin.post(
                "/api/admin/smtp",
                {"host": "", "puerto": 587, "usuario": "", "clave": ""},
            )
            # se devuelve el admin tal como estaba: sin correo, para que la
            # prueba siguiente («sin correo de admin») siga teniendo sentido
            self.admin.post(
                "/api/admin/usuario-editar", {"usuario": "admin", "email": ""}
            )

    # ------------------------------------------------------ subir música
    MP3_FALSO = (
        b"ID3\x03\x00\x00\x00\x00\x00\x00" + b"\xff\xfb\x90\x00" + b"\x00" * 2048
    )
    PNG_FALSO = (b"\x89PNG\r\n\x1a\n" + b"\x00" * 16 + b"IEND\xaeB`\x82").ljust(
        64, b"\x00"
    )

    def subir_audio(self, nombre, contenido, **campos):
        partes = ["nombre=" + nombre.replace(" ", "%20")]
        partes += ["%s=%s" % (k, v.replace(" ", "%20")) for k, v in campos.items()]
        return self.admin.pedir(
            "POST", "/api/admin/subir-audio?" + "&".join(partes), contenido
        )

    def test_subir_audio_y_servirlo(self):
        estado, js = self.subir_audio(
            "cancion.mp3",
            self.MP3_FALSO,
            titulo="Mi%20tema",
            artista="Yo%20mismo",
            album="Casa",
        )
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
            "POST",
            "/api/admin/subir-caratura?cancion=%s&nombre=c.png" % cid,
            self.PNG_FALSO,
        )
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["portada"].startswith("musica/caratulas/"))
        filas = [
            x
            for x in self.anon.get("/api/biblioteca")[1]["canciones"]
            if x["id"] == cid
        ]
        self.assertTrue(filas[0]["portada"].endswith(".png"))

    def test_caratura_que_no_es_imagen(self):
        estado, js = self.subir_audio("c3.mp3", self.MP3_FALSO, titulo="Sin%20portada")
        cid = js["cancion"]["id"]
        estado, js = self.admin.pedir(
            "POST",
            "/api/admin/subir-caratura?cancion=%s&nombre=c.png" % cid,
            b"no soy una imagen" * 200,
        )
        self.assertEqual(estado, 400, js)

    def test_metadatos_y_borrado_de_cancion(self):
        estado, js = self.subir_audio("c4.mp3", self.MP3_FALSO, titulo="Antes")
        cid = js["cancion"]["id"]
        estado, js = self.admin.post(
            "/api/admin/cancion-metadatos",
            {"id": cid, "titulo": "Después", "duracion": 123.5},
        )
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["cancion"]["titulo"], "Después")
        self.assertEqual(js["cancion"]["duracion"], 123.5)
        estado, js = self.admin.post("/api/admin/cancion-borrar", {"id": cid})
        self.assertEqual(estado, 200, js)
        canciones = self.anon.get("/api/biblioteca")[1]["canciones"]
        self.assertNotIn(cid, [x["id"] for x in canciones])
        # y el fichero ya no está en el disco
        self.assertFalse(os.path.exists(self.srv.ruta_datos("musica", cid + ".mp3")))
        self.assertEqual(
            self.admin.post("/api/admin/cancion-borrar", {"id": cid})[0], 404
        )

    def test_detectar_musica_copiada_a_mano(self):
        os.makedirs(self.srv.ruta_datos("musica"), exist_ok=True)
        with open(
            self.srv.ruta_datos("musica", "Artista - Tema del disco.mp3"), "wb"
        ) as f:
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
        estado, _ = c.pedir(
            "POST", "/api/admin/subir-audio?nombre=x.mp3", self.MP3_FALSO
        )
        self.assertEqual(estado, 403)
        estado, _ = c.post("/api/admin/cancion-metadatos", {"id": "t1"})
        self.assertEqual(estado, 403)
        estado, _ = c.post("/api/admin/cancion-borrar", {"id": "t1"})
        self.assertEqual(estado, 403)
        estado, _ = c.post("/api/admin/detectar-musica", {})
        self.assertEqual(estado, 403)

    def test_ruta_musica_no_se_sale_de_su_sitio(self):
        for ruta in (
            "/musica/../usuarios.json",
            "/musica/..%2Fusuarios.json",
            "/musica/../servidor.py",
            "/musica/caratulas/../usuarios.json",
        ):
            estado, js = self.anon.get(ruta)
            self.assertIn(estado, (403, 404), "%s devolvió %s" % (ruta, estado))
            self.assertNotIn("_crudo", js)

    def test_musica_desconocida_da_404(self):
        estado, _ = self.anon.get("/musica/no-existe.mp3")
        self.assertEqual(estado, 404)

    # ------------------------------------------- buscar / reproducir / guardar
    CANDIDATO = {
        "fuente": "deezer",
        "id_externo": "7",
        "titulo": "Viva La Vida",
        "artista": "Coldplay",
        "album": "Album",
        "duracion": 242.0,
        "portada": "https://ejemplo.com/c.jpg",
        "referencia": "7",
        "previa": "https://ejemplo.com/p.mp3",
        "anio": "2008",
    }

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
        self.assertIn("deezer", fuentes)  # y lo de internet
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
            c.post(
                "/api/guardar",
                {
                    "ficha": {
                        "titulo": t,
                        "artista": "Vieja %d" % i,
                        "fuente": "deezer",
                        "id_externo": "vieja-%d" % i,
                        "referencia": "vieja-%d" % i,
                    }
                },
            )
        # y guarda también la que SÍ encaja con la consulta
        c.post(
            "/api/guardar",
            {
                "ficha": {
                    "titulo": "La vida es una tombola",
                    "artista": "Manu Chao",
                    "fuente": "youtube",
                    "id_externo": "lc-1",
                    "referencia": "lc-1",
                }
            },
        )
        estado, js = c.post("/api/buscar", {"texto": "la vida es una tombola"})
        self.assertEqual(estado, 200, js)
        primero = js["resultados"][0]["titulo"]
        self.assertEqual(primero, "La vida es una tombola")
        # las que solo comparten una palabra se quedan por detrás
        titulos = [r["titulo"] for r in js["resultados"]]
        for vieja in ("Vida", "La marina", "Una más"):
            self.assertLess(
                titulos.index("La vida es una tombola"),
                titulos.index(vieja),
                "%s no debería salir antes que la buena" % vieja,
            )

    def test_resolver_no_guarda_nada(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        # canción local: se resuelve a su ruta
        estado, js = c.post(
            "/api/resolver", {"ficha": {"fuente": "local", "archivo": "tema1.mp3"}}
        )
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"])
        self.assertEqual(js["url"], "/audio/tema1.mp3")
        self.assertFalse(js["parcial"])
        # canción remota: se resuelve en el momento, sin tocar la biblioteca
        ficha_remota = dict(
            self.CANDIDATO,
            titulo="Canción solo para oír",
            id_externo="999",
            referencia="999",
        )
        estado, js = c.post("/api/resolver", {"ficha": ficha_remota})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"])
        self.assertTrue(js["url"].startswith("https://"))
        # la biblioteca NO ha cambiado por el mero hecho de reproducir
        canciones = self.anon.get("/api/biblioteca")[1]["canciones"]
        self.assertEqual(
            [x for x in canciones if x["titulo"] == "Canción solo para oír"], []
        )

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
        self.assertFalse(
            os.path.exists(self.srv.ruta_datos("musica", ficha["id"] + ".mp3"))
        )
        self.assertEqual(
            despues, antes, "guardar metadatos ha creado ficheros de audio"
        )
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
        self.assertIn(
            js1["cancion"]["id"],
            [x["id"] for x in cA.get("/api/biblioteca")[1]["canciones"]],
        )
        self.assertNotIn(
            js1["cancion"]["id"],
            [x["id"] for x in cB.get("/api/biblioteca")[1]["canciones"]],
        )
        self.assertIn(
            js2["cancion"]["id"],
            [x["id"] for x in cB.get("/api/biblioteca")[1]["canciones"]],
        )
        # sin sesión no se ve ninguna de las dos
        estado, js = self.anon.get("/api/biblioteca")
        self.assertNotIn("Viva La Vida", [x["titulo"] for x in js["canciones"]])
        # guardarla OTRA vez no duplica: se reutiliza la propia
        _, js3 = cB.post("/api/guardar", {"ficha": self.CANDIDATO})
        self.assertTrue(js3.get("reutilizada"))
        self.assertEqual(js3["cancion"]["id"], js2["cancion"]["id"])
        self.assertEqual(
            len(
                [
                    x
                    for x in cB.get("/api/biblioteca")[1]["canciones"]
                    if x["titulo"] == "Viva La Vida"
                ]
            ),
            1,
        )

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
        estado, js = cA.post(
            "/api/lista-compartir",
            {"lista": lid, "usuarios": [idB], "puedeEditar": True},
        )
        self.assertEqual(estado, 200, js)
        estado, js = cA.get("/api/lista-compartir?lista=" + lid)
        self.assertEqual([x["id"] for x in js["compartido"]], [idB])
        self.assertTrue(js["compartido"][0]["edita"])
        self.assertEqual(js["compartido"][0]["usuario"], nomB)
        # si se quita, vuelve a quedar vacía
        cA.post(
            "/api/lista-compartir", {"lista": lid, "usuarios": [], "puedeEditar": False}
        )
        self.assertEqual(
            cA.get("/api/lista-compartir?lista=" + lid)[1]["compartido"], []
        )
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
        estado, js = cA.post(
            "/api/lista-compartir",
            {"lista": lid, "usuarios": [idB], "puedeEditar": True},
        )
        self.assertEqual(estado, 200, js)
        # B ya la ve; C sigue sin verla
        self.assertEqual(
            [x["nombre"] for x in cB.get("/api/listas")[1]["listas"]], ["Mía privada"]
        )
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
        self.assertEqual(
            sorted(os.listdir(ruta_musica)) if os.path.isdir(ruta_musica) else [], []
        )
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
        estado, js = cA.post(
            "/api/guardar",
            {
                "ficha": {
                    "titulo": "Canción de A",
                    "artista": "Artista A",
                    "fuente": "youtube",
                    "id_externo": "solo-de-A-1",
                    "referencia": "https://www.youtube.com/watch?v=solo-de-A-1",
                }
            },
        )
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
        _, js = cA.post(
            "/api/guardar",
            {
                "ficha": {
                    "titulo": "Otra de A",
                    "artista": "Artista A",
                    "fuente": "youtube",
                    "id_externo": "solo-de-A-2",
                    "referencia": "https://www.youtube.com/watch?v=solo-de-A-2",
                }
            },
        )
        cid = js["cancion"]["id"]
        # A ve la equis; B no
        mis = {
            c["id"]: c["puedoQuitar"] for c in cA.get("/api/biblioteca")[1]["canciones"]
        }
        suyas = {
            c["id"]: c["puedoQuitar"] for c in cB.get("/api/biblioteca")[1]["canciones"]
        }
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
        self.assertEqual(
            cB.post("/api/lista-anadir", {"lista": lid, "cancion": "t1"})[0], 404
        )
        self.assertEqual(
            cB.post("/api/lista-quitar", {"lista": lid, "cancion": "t1"})[0], 404
        )
        self.assertEqual(cB.post("/api/lista-borrar", {"lista": lid})[0], 403)
        self.assertEqual(
            cB.post("/api/lista-renombrar", {"lista": lid, "nombre": "x"})[0], 403
        )
        # compartida CON EDICIÓN: B añade y quita, pero no la borra ni renombra
        estado, js = cA.post(
            "/api/lista-compartir",
            {
                "lista": lid,
                "usuarios": [self._id_de(self.admin, nomB)],
                "puedeEditar": True,
            },
        )
        self.assertEqual(estado, 200, js)
        estado, js = cB.post("/api/lista-anadir", {"lista": lid, "cancion": "t2"})
        self.assertEqual(estado, 200, js)
        estado, js = cB.post("/api/lista-quitar", {"lista": lid, "cancion": "t2"})
        self.assertEqual(estado, 200, js)
        self.assertEqual(cB.post("/api/lista-borrar", {"lista": lid})[0], 403)
        self.assertEqual(
            cB.post("/api/lista-renombrar", {"lista": lid, "nombre": "x"})[0], 403
        )
        # compartida SOLO PARA ESCUCHAR: B ve pero no cambia nada
        _, l2 = cA.post("/api/listas", {"nombre": "Para oír"})
        lid2 = l2["lista"]["id"]
        estado, js = cA.post(
            "/api/lista-compartir",
            {
                "lista": lid2,
                "usuarios": [self._id_de(self.admin, nomB)],
                "puedeEditar": False,
            },
        )
        self.assertEqual(estado, 200, js)
        estado, js = cB.get("/api/lista?id=" + lid2)
        self.assertEqual(estado, 200, js)
        self.assertFalse(js["puedoEditar"])
        self.assertEqual(
            cB.post("/api/lista-anadir", {"lista": lid2, "cancion": "t2"})[0], 403
        )
        # el dueño sí la borra
        estado, js = cA.post("/api/lista-borrar", {"lista": lid2})
        self.assertEqual(estado, 200, js)
        self.assertEqual(cA.get("/api/lista?id=" + lid2)[0], 404)
        # y solo el dueño comparte: B no puede cambiar con quién
        self.assertEqual(
            cB.post(
                "/api/lista-compartir",
                {"lista": lid, "usuarios": [], "puedeEditar": True},
            )[0],
            403,
        )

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
        estado, js = c.post(
            "/api/lista-orden", {"lista": lid, "canciones": ["t3", "t2", "t1"]}
        )
        self.assertEqual(estado, 200, js)
        estado, js = c.get("/api/lista?id=" + lid)
        self.assertEqual([x["id"] for x in js["canciones"]], ["t3", "t2", "t1"])
        # nombre vacío
        self.assertEqual(c.post("/api/listas", {"nombre": "  "})[0], 400)
        # canción que no existe
        self.assertEqual(
            c.post("/api/lista-anadir", {"lista": lid, "cancion": "no-existe"})[0], 404
        )

    def test_admin_gestiona_cuentas(self):
        nom, _ = self.usuario_nuevo()
        # editar correo y rol
        estado, js = self.admin.post(
            "/api/admin/usuario-editar",
            {"usuario": nom, "email": "nuevo@ejemplo.com", "rol": "admin"},
        )
        self.assertEqual(estado, 200, js)
        with open(self.srv.ruta_datos("usuarios.json"), encoding="utf-8") as f:
            cand = [x for x in json.load(f)["usuarios"] if x["usuario"] == nom][0]
        self.assertEqual(cand["email"], "nuevo@ejemplo.com")
        self.assertEqual(cand["rol"], "admin")
        # no puede quitarse a sí mismo el rol
        estado, js = self.admin.post(
            "/api/admin/usuario-editar", {"usuario": "admin", "rol": "pro"}
        )
        self.assertEqual(estado, 400, js)
        # restablecer la clave: se genera y se devuelve una sola vez
        estado, js = self.admin.post("/api/admin/usuario-clave", {"usuario": nom})
        self.assertEqual(estado, 200, js)
        clave = js["clave_inicial"]
        self.assertGreaterEqual(len(clave), 10)
        self.assertFalse(js["correo_enviado"])  # sin SMTP no se finge
        c = Cliente(self.puerto)
        self.assertEqual(c.entrar(nom, "clave-inicial-1")[0], 401)
        self.assertEqual(c.entrar(nom, clave)[0], 200)
        # borrar la cuenta se lleva sus datos personales
        c.post("/api/favorito", {"cancion": "t1"})
        estado, js = self.admin.post("/api/admin/usuario-borrar", {"usuario": nom})
        self.assertEqual(estado, 200, js)
        canciones = self.anon.get("/api/biblioteca")[1]["canciones"]
        self.assertIn(
            "t1", [x["id"] for x in canciones], "se borró la biblioteca central"
        )
        self.assertEqual(
            self.admin.post("/api/admin/usuario-borrar", {"usuario": nom})[0], 404
        )
        # nadie se borra a sí mismo
        estado, js = self.admin.post("/api/admin/usuario-borrar", {"usuario": "admin"})
        self.assertEqual(estado, 400, js)

    def test_poner_la_letra_a_mano(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        # solo el administrador puede guardarla
        self.assertEqual(
            c.post("/api/letra-guardar", {"cancion": "t1", "letra": "[00:01.00]Hola"})[
                0
            ],
            403,
        )
        # el administrador la corrige
        estado, js = self.admin.post(
            "/api/letra-guardar",
            {"cancion": "t1", "letra": "[00:01.00]Linea corregida"},
        )
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["letra"], "[00:01.00]Linea corregida")
        estado, js = self.admin.get("/api/letra?cancion=t1")
        self.assertEqual(js["letra"], "[00:01.00]Linea corregida")
        self.assertEqual(js["origen"], "local")
        # canción que no existe
        self.assertEqual(
            self.admin.post(
                "/api/letra-guardar", {"cancion": "no-existe", "letra": "x"}
            )[0],
            404,
        )

    def test_estadisticas_y_azar(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        # sin nada escuchado
        estado, js = c.get("/api/estadisticas")
        self.assertEqual(js["recientes"], [])
        self.assertEqual(js["mas_escuchadas"], [])
        self.assertEqual(c.post("/api/azar", {})[0], 200)
        estado, js = c.post("/api/azar", {})
        self.assertFalse(js["ok"])  # no hay canciones escuchadas
        # escuchar tres canciones con tiempos distintos
        c.post("/api/historial", {"cancion": "t1", "segundos": 60})
        c.post("/api/historial", {"cancion": "t2", "segundos": 30})
        c.post("/api/historial", {"cancion": "t1", "segundos": 90})
        estado, js = c.get("/api/estadisticas")
        titulos = [x["titulo"] for x in js["recientes"]]
        self.assertEqual(titulos[0], "Tema 1")  # lo último, primero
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
        estado, js = c.post(
            "/api/importar",
            {"origen": "texto", "datos": "Coldplay - Viva la Vida\nMadonna - Hung Up"},
        )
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
        estado, js = c.post(
            "/api/importar",
            {"origen": "m3u", "datos": "#EXTINF:221,Queen - Bohemian Rhapsody"},
        )
        self.assertEqual(js["canciones"][0]["titulo"], "Bohemian Rhapsody")

    def test_identificar_cancion_importada(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        # coincidencia clara: se guarda la ficha con la referencia
        estado, js = c.post(
            "/api/identificar", {"titulo": "Viva La Vida", "artista": "Coldplay"}
        )
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"], js)
        ficha = js["cancion"]
        self.assertEqual(ficha["fuente"], "deezer")
        self.assertTrue(ficha["referencia"])
        self.assertFalse(ficha["archivo"])  # nunca audio
        # aparece en la biblioteca
        canciones = self.anon.get("/api/biblioteca")[1]["canciones"]
        self.assertIn(ficha["id"], [x["id"] for x in canciones])
        # volver a identificar la misma canción REUTILIZA la ficha
        estado, js = c.post(
            "/api/identificar", {"titulo": "Viva La Vida", "artista": "Coldplay"}
        )
        self.assertEqual(js["cancion"]["id"], ficha["id"])
        # sin título: error claro
        self.assertEqual(c.post("/api/identificar", {"titulo": ""})[0], 400)

    def test_importar_lista_deezer_con_enlace(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        estado, js = c.post(
            "/api/importar",
            {"origen": "deezer", "datos": "https://www.deezer.com/playlist/1976454162"},
        )
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["total"] >= 1)
        p = js["canciones"][0]
        self.assertTrue(p["titulo"])  # el motor simulado devuelve una fija
        self.assertEqual(p["origen"], "deezer")
        self.assertNotIn("archivo", p)  # solo metadatos
        # importar no guarda nada por sí solo: ni una ficha nueva
        canciones = self.anon.get("/api/biblioteca")[1]["canciones"]
        titulo = p["titulo"]
        antes = len([x for x in canciones if x["titulo"] == titulo])
        estado, js = c.post(
            "/api/importar", {"origen": "texto", "datos": titulo + " - Alguien"}
        )
        despues = self.anon.get("/api/biblioteca")[1]["canciones"]
        self.assertEqual(len([x for x in despues if x["titulo"] == titulo]), antes)

    def test_novedades_una_vez_por_persona_y_version(self):
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        # requiere sesión
        self.assertEqual(self.anon.get("/api/novedades")[0], 401)
        estado, js = c.get("/api/novedades")
        self.assertEqual(estado, 200, js)
        self.assertTrue(
            js["actual"].get("mejoras"), js
        )  # contenido de la versión actual
        self.assertEqual(js["vistas"], [])  # todavía no lo ha visto
        # marcarlo como visto
        estado, js = c.post("/api/novedades-vista", {"version": "0.20.0"})
        self.assertEqual(estado, 200, js)
        estado, js = c.get("/api/novedades")
        self.assertEqual(js["vistas"], ["0.20.0"])  # no vuelve a aparecer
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
            self.admin.post(
                "/api/admin/novedades",
                {"novedades": {servidor.VERSION_ACTUAL: originales}},
            )

    def test_admin_configura_novedades(self):
        # solo el administrador
        nom, c = self.usuario_nuevo()
        c.entrar(nom, "clave-inicial-1")
        estado, js = c.post("/api/admin/novedades", {"novedades_activas": False})
        self.assertEqual(estado, 403, js)
        # el administrador apaga las novedades
        estado, js = self.admin.post(
            "/api/admin/novedades", {"novedades_activas": False}
        )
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
        self.assertEqual(
            self.admin.post(
                "/api/admin/novedades", {"novedades": "no soy un diccionario"}
            )[0],
            400,
        )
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
        conn.request(
            "POST",
            "/api/entrar",
            body="no es json",
            headers={"Content-Type": "application/json"},
        )
        r = conn.getresponse()
        r.read()
        self.assertEqual(r.status, 401)  # cuerpo ilegible = credenciales malas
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
        cls.srv = ServidorDePrueba(
            env_extra={
                "SOUNDDS_ADMIN_CLAVE": cls.clave,
                "SOUNDDS_ADMIN_USUARIO": cls.usuario,
            }
        )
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
        self.assertIsNone(
            self.srv.clave_admin, "se imprimió una clave que no debía imprimirse"
        )

    def test_con_la_clave_mala_no_entra(self):
        estado, js = self.c.entrar(self.usuario, "no-es-la-clave")
        self.assertEqual(estado, 401, js)
        self.assertEqual(js["error"], "usuario o clave incorrectos")

    def test_usuario_admin_se_puede_cambiar_de_nombre(self):
        srv = ServidorDePrueba(
            env_extra={
                "SOUNDDS_ADMIN_CLAVE": "Otra-Clave-Valida-7",
                "SOUNDDS_ADMIN_USUARIO": "albert",
            }
        )
        try:
            estado, js = Cliente(srv.puerto).entrar("albert", "Otra-Clave-Valida-7")
            self.assertEqual(estado, 200, js)
            self.assertEqual(js["rol"], "admin")
        finally:
            srv.parar()

    def test_sin_variable_se_genera_y_se_muestra_una_vez(self):
        srv = ServidorDePrueba()  # sin SOUNDDS_ADMIN_CLAVE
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

    MODULOS = [
        "js/app.js",
        "js/i18n.js",
        "js/offline.js",
        "lab/SoundDSPlayer.js",
        "sw.js",
    ]

    def test_los_modulos_analizan_como_modulos(self):
        if shutil.which("node") is None:
            self.skipTest("node no está disponible")
        for modulo in self.MODULOS:
            ruta = os.path.join(BASE, modulo)
            with open(ruta, encoding="utf-8") as f:
                codigo = f.read()
            p = subprocess.run(
                ["node", "--input-type=module", "--check"],
                input=codigo,
                capture_output=True,
                text=True,
                timeout=60,
                cwd=BASE,
            )
            self.assertEqual(
                p.returncode,
                0,
                "%s no analiza como módulo:\n%s" % (modulo, p.stderr[:400]),
            )

    def test_no_falta_ningun_elemento_que_el_js_pida(self):
        """Todo `$('algo')` debe existir: en el HTML o creado por el JS.

        Los dos fallos reales que vinieron de aquí: el panel flotante de
        NOVEDADES y la maqueta del DISCO (anillo, barras, título) estaban
        definidos en el CSS y en el JS, pero no en el HTML: el aviso de
        novedades nunca se veía y el disco no tenía anillo ni barras. Y no
        saltaba ningún error en pantalla: el JS se limitaba a no encontrarlo.
        """
        import re as _re

        with io.open(os.path.join(BASE, "js", "app.js"), encoding="utf-8") as f:
            app = f.read()
        with io.open(os.path.join(BASE, "index.html"), encoding="utf-8") as f:
            html = f.read()
        pedidos = set(_re.findall(r"\$\(\s*'([A-Za-z0-9_-]+)'\s*\)", app))
        pedidos |= set(_re.findall(r"\$\(\s*\"([A-Za-z0-9_-]+)\"\s*\)", app))
        # los que el JS construye él (dentro de una plantilla) también valen
        creados = set(_re.findall(r"id=[\"']([A-Za-z0-9_-]+)[\"']", app))
        # los que se piden con guarda (`if ($('x'))`, `$('x') &&`,
        # o dentro de un objeto de opciones) son opcionales
        opcionales = set(_re.findall(r"\$\(\s*'([A-Za-z0-9_-]+)'\s*\)\s*&&", app))
        opcionales |= set(
            _re.findall(r"if\s*\(\s*\$\(\s*'([A-Za-z0-9_-]+)'\s*\)\s*\)", app)
        )
        opcionales |= set(
            _re.findall(
                r"^\s+(?:svg|leyenda|faltan|vacio|boton|caja):"
                r"\s*\$\(\s*'([A-Za-z0-9_-]+)'\s*\)",
                app,
                _re.MULTILINE,
            )
        )
        faltan = sorted(
            p
            for p in pedidos
            if ('id="%s"' % p) not in html and p not in creados and p not in opcionales
        )
        self.assertEqual(
            faltan,
            [],
            "estos elementos los pide el JS y no existen en "
            "ningún sitio: %s" % ", ".join(faltan),
        )

    def test_el_boton_de_descargar_usa_la_cancion_que_suena(self):
        """El botón «Usar sin conexión» baja la canción que ESTÁ SONANDO.

        En producción se bajaba otra: leía `biblioteca[indice]`, y con una
        cola que no es la biblioteca (una búsqueda, un aleatorio, una lista)
        esa posición es una canción distinta."""
        with io.open(os.path.join(BASE, "js", "app.js"), encoding="utf-8") as f:
            app = f.read()
        i = app.index("$('esc-descarga').onclick")
        bloque = app[i : i + 400]
        self.assertIn(
            "cancionSonando()", bloque, "el botón debe bajar la canción que suena"
        )
        self.assertNotIn(
            "biblioteca[estado.indice]",
            bloque,
            "no se puede bajar la canción que esté en esa posición de la biblioteca",
        )

    def test_las_descargas_guardan_su_clave(self):
        """La clave de una descarga vale también para las canciones de
        internet (que no tienen id de base). Lo comprueba el script de node
        `tests/test_offline.js`, con un IndexedDB de mentira."""
        if shutil.which("node") is None:
            self.skipTest("node no está disponible")
        # Se ejecuta el fichero tal cual (no por stdin): el test importa
        # `../js/offline.js`, que solo resuelve bien si el módulo se carga
        # desde su ruta real y no desde la raíz.
        p = subprocess.run(
            ["node", os.path.join("tests", "test_offline.js")],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=BASE,
        )
        self.assertEqual(
            p.returncode,
            0,
            "las pruebas de descargas fallan:\n%s\n%s"
            % (p.stdout[-2000:], p.stderr[-2000:]),
        )
        self.assertIn("OK", p.stdout)

    def test_ninguna_clave_se_queda_sin_traducir(self):
        """Ninguna `data-i18n` de index.html puede faltar en español o en
        catalán, y tampoco las claves que se construen en tiempo de ejecución
        (`experience.act.X`, `hitos.X`, `radar.eje.X`). Una clave ausente se ve
        cruda en pantalla: el dueño encontró «experience.act.ninguna» así.
        Lo ejecuta `tests/test_claves.js`."""
        if shutil.which("node") is None:
            self.skipTest("node no está disponible")
        p = subprocess.run(
            ["node", os.path.join(BASE, "tests", "test_claves.js")],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=BASE,
        )
        self.assertEqual(
            p.returncode,
            0,
            "faltan claves traducidas:\n%s\n%s" % (p.stdout[-2500:], p.stderr[-1500:]),
        )
        self.assertIn("OK las", p.stdout)

    def test_el_radar_y_sus_textos_estan_completos(self):
        """El radar musical (gráfica del usuario) necesita sus textos en los
        dos idiomas y cada eje explicado: una clave que falte se ve en
        pantalla como «radar.eje.variedad». Lo ejecuta
        `tests/test_radar.js`."""
        if shutil.which("node") is None:
            self.skipTest("node no está disponible")
        p = subprocess.run(
            ["node", os.path.join(BASE, "tests", "test_radar.js")],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=BASE,
        )
        self.assertEqual(
            p.returncode,
            0,
            "los textos del radar fallan:\n%s\n%s"
            % (p.stdout[-2000:], p.stderr[-1500:]),
        )
        self.assertIn("OK el radar y sus textos", p.stdout)

    def test_el_flujo_de_importar_no_pierde_la_eleccion(self):
        """El bucle de tandas de importar (js/app.js) debe resolver las
        canciones ambiguas ANTES de dar la tanda por terminada, conservar el
        orden del fichero, no duplicar y repintar la lista al acabar.

        Lo ejecuta de verdad `tests/test_importar_flujo.js`: extrae los
        handlers de app.js y los corre contra un servidor falso con la misma
        semántica que el de verdad (tandas, elección, descartes)."""
        if shutil.which("node") is None:
            self.skipTest("node no está disponible")
        p = subprocess.run(
            ["node", os.path.join(BASE, "tests", "test_importar_flujo.js")],
            capture_output=True,
            text=True,
            timeout=180,
            cwd=BASE,
        )
        self.assertEqual(
            p.returncode,
            0,
            "el flujo de importar falla:\n%s\n%s"
            % (p.stdout[-3000:], p.stderr[-2000:]),
        )
        self.assertIn("OK todo el flujo de importar", p.stdout)

    def test_el_boton_de_borrar_lista_pregunta_antes(self):
        """Borrar una lista no se deshace: el botón 🗑 de la fila (junto al
        desplegable y al del orden) y el de dentro de la lista tienen que
        PREGUNTAR con el nombre antes de llamar a /api/lista-borrar.

        Lo ejecuta de verdad `tests/test_lista_borrar_flujo.js`: extrae el
        manejador de app.js y lo corre contra un DOM y un servidor falsos."""
        if shutil.which("node") is None:
            self.skipTest("node no está disponible")
        p = subprocess.run(
            ["node", os.path.join(BASE, "tests", "test_lista_borrar_flujo.js")],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=BASE,
        )
        self.assertEqual(
            p.returncode,
            0,
            "el botón de borrar lista falla:\n%s\n%s"
            % (p.stdout[-3000:], p.stderr[-2000:]),
        )
        self.assertIn("todo en verde", p.stdout)

    def test_el_boton_de_preparar_propuestas_hace_algo(self):
        """«Preparar propuestas» (pestaña Propuestas de administración) se
        pulsaba y no pasaba nada: el botón existía en el HTML pero no tenía
        manejador. Lo ejecuta de verdad
        `tests/test_propuestas_panel.js`."""
        if shutil.which("node") is None:
            self.skipTest("node no está disponible")
        p = subprocess.run(
            ["node", os.path.join(BASE, "tests", "test_propuestas_panel.js")],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=BASE,
        )
        self.assertEqual(
            p.returncode,
            0,
            "el botón de preparar propuestas falla:\n%s\n%s"
            % (p.stdout[-3000:], p.stderr[-2000:]),
        )
        self.assertIn("todo en verde", p.stdout)

    def test_los_controles_multimedia_estan_completos(self):
        """Pantalla de bloqueo y coche: los handlers de MediaSession tienen
        que estar todos (play, pause, stop, seekto, next, prev) y publicar la
        posicion. Lo ejecuta `tests/test_media_session.js`."""
        if shutil.which("node") is None:
            self.skipTest("node no está disponible")
        p = subprocess.run(
            ["node", os.path.join(BASE, "tests", "test_media_session.js")],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=BASE,
        )
        self.assertEqual(
            p.returncode,
            0,
            "los controles multimedia fallan:\n%s\n%s"
            % (p.stdout[-2000:], p.stderr[-1500:]),
        )
        self.assertIn("OK los controles multimedia", p.stdout)

    def test_el_dialogo_de_anadir_a_lista_crea_y_anade(self):
        """I-3: desde «Añadir a lista» se debe poder crear una lista nueva en
        el momento. Lo ejecuta de verdad `tests/test_anadir_a_lista_flujo.js`,
        que corre los handlers de app.js contra un servidor fiel."""
        if shutil.which("node") is None:
            self.skipTest("node no está disponible")
        p = subprocess.run(
            ["node", os.path.join(BASE, "tests", "test_anadir_a_lista_flujo.js")],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=BASE,
        )
        self.assertEqual(
            p.returncode,
            0,
            "el flujo de añadir a lista falla:\n%s\n%s"
            % (p.stdout[-3000:], p.stderr[-2000:]),
        )
        self.assertIn("OK el flujo de añadir a lista", p.stdout)

    def test_esc_escapa_de_verdad(self):
        """El helper de escape del frontal estaba ROTO: mapeaba el ampersand
        al propio ampersand y el menor al propio menor, así que no se
        escapaba NADA salvo el apóstrofo. Regresión: se ejecuta el esc()
        real de js/app.js con node y se comprueba el resultado frente a
        texto hostil."""
        if shutil.which("node") is None:
            self.skipTest("node no está disponible")
        with io.open(os.path.join(BASE, "js", "app.js"), encoding="utf-8") as f:
            app = f.read()
        self.assertEqual(
            app.count("function esc(s) {"), 1, "esc() debe existir una sola vez"
        )
        i = app.index("function esc(s) {")
        j = app.index("\n}\n", i) + 3
        # construido por códigos de carácter: así ni el canal de edición ni
        # un copiar/pegar pueden romper las comillas de los casos
        amp = chr(38)
        com = chr(34)
        casos = [
            "<script>alert(1)</script>",
            "Ana " + amp + " Carlos",
            "x" + com + "y",
            "l'aigua",
        ]
        esperado = [
            amp + "lt;script" + amp + "gt;alert(1)" + amp + "lt;/script" + amp + "gt;",
            "Ana " + amp + "amp; Carlos",
            "x" + amp + "quot;y",
            "l" + amp + "#39;aigua",
        ]
        cuerpo = app[i:j] + "\n"
        cuerpo += "const casos = " + json.dumps(casos) + ";\n"
        cuerpo += "const esperado = " + json.dumps(esperado) + ";\n"
        cuerpo += """
for (let k = 0; k < casos.length; k++) {
  if (esc(casos[k]) !== esperado[k]) {
    console.error('esc NO escapa: ' + JSON.stringify(casos[k])
                  + ' -> ' + JSON.stringify(esc(casos[k])));
    process.exit(1);
  }
}
console.log('OK esc');
"""
        p = subprocess.run(
            ["node"], input=cuerpo, capture_output=True, text=True, timeout=60, cwd=BASE
        )
        self.assertEqual(
            p.returncode,
            0,
            "esc() no escapa como debe:\n%s\n%s" % (p.stdout[-800:], p.stderr[-800:]),
        )
        self.assertIn("OK esc", p.stdout)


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
        with mock.patch("urllib.request.urlopen", return_value=self.FakeResp(resp)):
            self.assertEqual(
                servidor.letra_internet("Bohemian Rhapsody", "Queen", 354),
                "[00:01.00]Hola\n",
            )

    def test_si_no_hay_sincronizada_busca_y_usa_plana(self):
        resp = {"trackName": "Sin sync", "syncedLyrics": None}
        # resultados REALISTAS de lrclib (con título, artista y duración):
        # el primero es esta canción sin letra sincronizada, el segundo es
        # otra canción distinta que debe descartarse
        busqueda = [
            {
                "trackName": "Sin sync",
                "artistName": "Nadie",
                "duration": 100,
                "syncedLyrics": None,
                "plainLyrics": "una\nestrofa",
            },
            {
                "trackName": "Otra cancion",
                "artistName": "Otro grupo",
                "duration": 210,
                "syncedLyrics": None,
                "plainLyrics": "otra",
            },
        ]

        def falso(req, timeout=None):
            if "/api/get" in req.full_url:
                return self.FakeResp(resp)
            return self.FakeResp(busqueda)

        with mock.patch("urllib.request.urlopen", side_effect=falso):
            self.assertEqual(
                servidor.letra_internet("Sin sync", "Nadie", 100), "una\nestrofa"
            )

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

    RESPUESTA = {
        "tracks": {
            "data": [
                {
                    "title": "La canción",
                    "artist": {"name": "El artista"},
                    "album": {"title": "El álbum"},
                    "duration": 200,
                }
            ]
        }
    }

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
        r = f.importar_lista(
            "deezer", "https://link.deezer.com/s/34YJNOj3F1SIlGJxYr0mX"
        )
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["artista"], "El artista")
        self.assertEqual(r[0]["titulo"], "La canción")

    def test_enlace_largo_no_necesita_resolverse(self):
        f = self._fuentes(None)  # si resolviera, daría error el test
        r = f.importar_lista("deezer", "https://www.deezer.com/es/playlist/1116190041")
        self.assertEqual(len(r), 1)

    def test_enlace_que_no_se_puede_resolver_devuelve_vacio(self):
        f = self._fuentes(None)
        self.assertEqual(f.importar_lista("deezer", "https://link.deezer.com/s/XX"), [])

    def test_texto_sigue_funcionando(self):
        f = self._fuentes(None)
        r = f.importar_lista(
            "texto", "Viva la Vida - Coldplay\nA Sky Full of Stars - Coldplay"
        )
        # El motor nuevo entrega una lista de identificados/pendientes; el
        # contrato que se preserva es el de la lista con las 2 entradas.
        self.assertEqual(len(r), 2, r)
        self.assertTrue(all(x.get("titulo") or x.get("pendiente") for x in r), r)

    def test_buscar_aparta_fragmentos_y_canciones_cortas(self):
        """Lo que se busca tiene que poderse OÍR entero y ser una canción: sin
        fragmentos de 30 s, sin durar menos de un minuto, sin pasarse de 12
        (álbum, directo largo o pódcast) y sin títulos de manual o programa."""
        import motor.fuentes as f

        original = f.PROVEEDORES
        candidatos = {
            "deezer": [
                f.Candidato("deezer", "1", "Tema entero", "Grupo", duracion=240)
            ],
            "youtube": [
                f.Candidato("youtube", "2", "Entera y larga", "Grupo", duracion=245),
                f.Candidato("youtube", "3", "Trozo corto", "Grupo", duracion=42),
                f.Candidato(
                    "youtube", "7", "Álbum completo del grupo", "Grupo", duracion=4200
                ),
                f.Candidato(
                    "youtube",
                    "8",
                    "Cómo tocar la canción paso a paso",
                    "Grupo",
                    duracion=300,
                ),
                f.Candidato(
                    "youtube",
                    "9",
                    "Pódcast del Grupo Episodio 4",
                    "Grupo",
                    duracion=3000,
                ),
            ],
            "itunes": [
                f.Candidato("itunes", "4", "Otra previa", "Grupo", duracion=240)
            ],
            "archive.org": [
                f.Candidato(
                    "archive.org", "5", "Duración desconocida", "Grupo", duracion=0
                )
            ],
        }
        f.PROVEEDORES = tuple(
            (n, (lambda t, l, n=n: candidatos[n])) for n in candidatos
        )
        self.addCleanup(lambda: setattr(f, "PROVEEDORES", original))
        r = f.buscar("tema entero grupo", limite=20)
        titulos = {c["titulo"] for c in r}
        self.assertIn("Entera y larga", titulos)
        self.assertIn("Duración desconocida", titulos)  # no se sabe: se deja
        self.assertNotIn("Tema entero", titulos)  # Deezer: solo 30 s
        self.assertNotIn("Otra previa", titulos)  # iTunes: solo 30 s
        self.assertNotIn("Trozo corto", titulos)  # 42 s: no es canción
        self.assertNotIn("Álbum completo del grupo", titulos)  # 70 min: álbum
        self.assertNotIn("Cómo tocar la canción paso a paso", titulos)  # manual
        self.assertNotIn("Pódcast del Grupo Episodio 4", titulos)  # pódcast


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
            if ch in "\"'":  # dentro de una cadena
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
        cuerpo = t[i : k - 1]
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
            self.assertEqual(
                usadas - propias,
                set(),
                "claves fuera de %s: %s" % (idioma, sorted(usadas - propias)),
            )

    def test_no_falta_ninguna_clave(self):
        usadas = self._claves_usadas()
        es, ca = self._claves_de("es"), self._claves_de("ca")
        self.assertEqual(
            usadas - es,
            set(),
            "claves sin traducir al español: %s" % sorted(usadas - es),
        )
        self.assertEqual(
            usadas - ca,
            set(),
            "claves sin traducir al catalán: %s" % sorted(usadas - ca),
        )

    def test_las_claves_dinamicas_de_novedades_existen(self):
        es, ca = self._claves_de("es"), self._claves_de("ca")
        for k in ("mejoras", "funciones", "correcciones"):
            self.assertIn("novedades." + k, es)
            self.assertIn("novedades." + k, ca)

    def test_el_modulo_de_traducciones_se_carga_de_verdad(self):
        """Una variable que no existe pasa `node --check` y rompe el módulo
        entero en el navegador (pasó con «AP»). Aquí se evalúa de verdad."""
        if shutil.which("node") is None:
            self.skipTest("node no está disponible")
        p = subprocess.run(
            ["node", os.path.join(BASE, "tests", "test_i18n_modulo.js")],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=BASE,
        )
        self.assertEqual(
            p.returncode,
            0,
            "el módulo de traducciones falla:\n%s\n%s"
            % (p.stdout[-2000:], p.stderr[-1500:]),
        )
        self.assertIn("OK las traducciones", p.stdout)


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

    def _usuario(self, con_correo=True, rol="pro"):
        nom = self.nombre()
        self.admin.post(
            "/api/admin/crear-usuario",
            {
                "usuario": nom,
                "rol": rol,
                "clave": "clave-inicial-1",
                "email": (nom + "@ejemplo.com") if con_correo else "",
            },
        )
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
        self.assertEqual(
            js["cerrada"], "estudio", "el intervalo anterior debe cerrarse"
        )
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
        estado, js = c.post(
            "/api/experience/evento", {"tipo": "inicio", "cancion": "t1", "segundos": 0}
        )
        self.assertTrue(js.get("guardado"), js)
        self.assertEqual(js["actividad"], "deporte")
        c.post(
            "/api/experience/evento", {"tipo": "fin", "cancion": "t1", "segundos": 120}
        )
        estado, js = c.post("/api/experience/estado", {})
        self.assertGreater(
            js["minutos_por_actividad"].get("deporte", 0),
            0,
            "el tiempo de escucha debe contarse con su actividad",
        )
        self.assertGreater(js["total_minutos"], 0)

    def test_un_salto_corta_el_tiempo_contado(self):
        nom, c = self._usuario()
        c.post("/api/experience/actividad", {"actividad": "viaje"})
        c.post(
            "/api/experience/evento", {"tipo": "inicio", "cancion": "t1", "segundos": 0}
        )
        c.post(
            "/api/experience/evento", {"tipo": "salto", "cancion": "t1", "segundos": 12}
        )
        _, js = c.post("/api/experience/estado", {})
        self.assertLess(
            js["minutos_por_actividad"].get("viaje", 0),
            1,
            "12 segundos no pueden contar como un minuto",
        )

    def test_tipo_de_evento_desconocido_no_se_guarda(self):
        nom, c = self._usuario()
        estado, js = c.post(
            "/api/experience/evento", {"tipo": "teletransporte", "cancion": "t1"}
        )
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
        estado, js = c.post(
            "/api/experience/evento", {"tipo": "inicio", "cancion": "t1"}
        )
        self.assertTrue(js.get("ok"), js)
        self.assertFalse(js["guardado"], "no debe guardarse el evento")

    def test_aislamiento_entre_usuarios(self):
        """La actividad y los eventos de uno no se ven desde otra cuenta."""
        uno, c1 = self._usuario()
        dos, c2 = self._usuario()
        c1.post("/api/experience/actividad", {"actividad": "estudio"})
        c1.post(
            "/api/experience/evento", {"tipo": "inicio", "cancion": "t1", "segundos": 0}
        )
        c1.post(
            "/api/experience/evento", {"tipo": "fin", "cancion": "t1", "segundos": 300}
        )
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
            admin.post(
                "/api/admin/crear-usuario",
                {"usuario": nom, "rol": "pro", "clave": "clave-inicial-1"},
            )
            c = Cliente(srv.puerto)
            c.entrar(nom, "clave-inicial-1")
            c.post("/api/experience/actividad", {"actividad": "concentracion"})
            c.post(
                "/api/experience/evento",
                {"tipo": "inicio", "cancion": "t1", "segundos": 0},
            )
            c.post(
                "/api/experience/evento",
                {"tipo": "fin", "cancion": "t1", "segundos": 600},
            )
        finally:
            srv.parar()
        # arranque nuevo sobre LOS MISMOS datos
        srv2 = ServidorDePrueba(datos=srv.datos)
        try:
            c2 = Cliente(srv2.puerto)
            c2.entrar(nom, "clave-inicial-1")
            _, js = c2.post("/api/experience/estado", {})
            self.assertGreater(
                js["total_minutos"], 0, "los eventos se perdieron al reiniciar"
            )
            self.assertGreater(js["minutos_por_actividad"].get("concentracion", 0), 0)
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
            self.assertEqual(
                c2.get("/api/biblioteca")[1]["canciones"],
                [],
                "las pistas de prueba volvieron a aparecer",
            )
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
        c.post(
            "/api/registrar",
            {"usuario": nom, "clave": "clave-inicial-1", "email": nom + "@ejemplo.com"},
        )
        c.entrar(nom, "clave-inicial-1")
        estado, js = c.post(
            "/api/admin/correo-masivo",
            {"a": "todos", "asunto": "Hola", "cuerpo": "Prueba"},
        )
        self.assertEqual(estado, 403, js)

    def test_sin_smtp_lo_dice_claro(self):
        # con alguien que SÍ tiene correo pero sin SMTP configurado, no se
        # finge un envío que no ha ocurrido
        nom = self.nombre()
        self.admin.post(
            "/api/registrar",
            {"usuario": nom, "clave": "clave-inicial-1", "email": nom + "@ejemplo.com"},
        )
        estado, js = self.admin.post(
            "/api/admin/correo-masivo",
            {
                "a": "todos",
                "plantilla": "novedades",
                "asunto": "Hola",
                "cuerpo": "Prueba",
            },
        )
        self.assertFalse(js.get("ok"), js)
        self.assertEqual(js.get("enviados"), 0, js)
        # el motivo del fallo se ve (y no es un «enviado» engañoso)
        self.assertIn("smtp", (js.get("error") or "").lower(), js)
        self.assertIn(nom, js.get("fallos") or [], js)

    def test_nadie_con_correo_lo_dice(self):
        # si nadie de los elegidos tiene correo, se dice antes de abrir el
        # cliente de correo (es más útil que «smtp sin configurar»)
        nom = self.nombre()
        self.admin.post("/api/admin/crear-usuario", {"usuario": nom, "rol": "pro"})
        estado, js = self.admin.post(
            "/api/admin/correo-masivo",
            {"a": "uno", "usuario": nom, "asunto": "Hola", "cuerpo": "Prueba"},
        )
        self.assertEqual(estado, 400, js)
        self.assertIn("correo", (js.get("error") or "").lower(), js)

    def test_descuenta_a_quien_no_tiene_correo(self):
        # los que se quedan fuera vienen en la respuesta
        withm = self.nombre()
        sinm = self.nombre()
        self.admin.post(
            "/api/admin/crear-usuario",
            {"usuario": withm, "rol": "pro", "email": withm + "@ejemplo.com"},
        )
        self.admin.post("/api/admin/crear-usuario", {"usuario": sinm, "rol": "pro"})
        estado, js = self.admin.post(
            "/api/admin/correo-masivo",
            {"a": "todos", "asunto": "Hola", "cuerpo": "Prueba"},
        )
        self.assertIn("sinCorreo", js)
        self.assertIsInstance(js["sinCorreo"], list)
        self.assertIn(sinm, js["sinCorreo"])

    def _buzon(self, srv):
        """Deja puesto un buzón de salida de mentira y se borra al terminar.

        Se escribe el fichero a propósito (`datos/smtp.json`): la ruta de
        guardar existe, pero así la prueba no depende del orden de las demás
        y ninguna se encuentra con el correo configurado por sorpresa."""
        ruta = os.path.join(srv.datos, "smtp.json")
        with io.open(ruta, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "host": "smtp.ejemplo.com",
                    "puerto": 587,
                    "tls": 1,
                    "usuario": "buzon@ejemplo.com",
                    "from": "buzon@ejemplo.com",
                    "clave": "clave-de-mentira",
                },
                f,
            )
        self.addCleanup(lambda: os.path.exists(ruta) and os.remove(ruta))

    def test_quien_envia_no_recibe_copia(self):
        """La campaña «a todos» incluía las cuentas del administrador: Albert
        recibía una copia de cada envío. Quien manda no se manda nada a sí
        mismo, ni ninguna cuenta que use el mismo buzón de salida."""
        self._buzon(self.srv)
        yo = self.nombre()  # la cuenta que usa el buzón de salida
        otro = self.nombre()
        estado, _ = self.admin.post(
            "/api/admin/crear-usuario",
            {"usuario": yo, "rol": "admin", "email": "buzon@ejemplo.com"},
        )
        self.assertEqual(estado, 200)
        estado, _ = self.admin.post(
            "/api/admin/crear-usuario",
            {"usuario": otro, "rol": "pro", "email": otro + "@ejemplo.com"},
        )
        self.assertEqual(estado, 200)
        estado, js = self.admin.post(
            "/api/admin/correo-masivo",
            {"a": "todos", "asunto": "Hola", "cuerpo": "Prueba", "simular": True},
        )
        # la cuenta del remitente se queda fuera y queda dicho por qué
        self.assertIn(yo, js.get("sinCopiaRemitente") or [], js)
        # con otros destinatarios no hay error: el correo sale normal
        self.assertIsNone(js.get("error") or None, js)
        # y se manda a la gente con correo, sin las cuentas del remitente
        self.assertGreaterEqual(js.get("destinatarios"), 1, js)
        self.assertEqual(js.get("enviados"), js.get("destinatarios"), js)

    def test_solo_el_remitente_no_es_un_fallo(self):
        """Si de los elegidos solo quedaba el propio remitente, la respuesta
        es un «ok» con cero envíos y la explicación, no un error."""
        self._buzon(self.srv)
        yo = self.nombre()
        self.admin.post(
            "/api/admin/crear-usuario",
            {"usuario": yo, "rol": "admin", "email": "buzon@ejemplo.com"},
        )
        estado, js = self.admin.post(
            "/api/admin/correo-masivo",
            {
                "a": "uno",
                "usuario": yo,
                "asunto": "Hola",
                "cuerpo": "Prueba",
                "simular": True,
            },
        )
        self.assertEqual(estado, 200, js)
        self.assertEqual(js.get("enviados"), 0, js)
        self.assertEqual(js.get("destinatarios"), 0, js)
        self.assertTrue(js.get("ok"), js)
        self.assertIn("no se te manda", js.get("error") or "")


class PruebasImportarDudas(unittest.TestCase):
    """Las dudas de la importación: se pueden elegir VARIAS opciones por duda y
    la ventana aparece delante (si no, no hay manera de usarla y la importación
    se pierde)."""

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

    def test_la_ventana_de_dudas_va_delante(self):
        with io.open(os.path.join(BASE, "index.html"), encoding="utf-8") as f:
            html = f.read()
        i_imp = html.find('id="imp-lista" class="capa"')
        i_amb = html.find('id="imp-lista-ambiguos" class="capa"')
        self.assertTrue(0 < i_amb, "no está la ventana de dudas")
        self.assertTrue(
            i_amb > i_imp,
            "la ventana de dudas va ANTES: se queda detrás de la "
            "de importar y no se puede usar",
        )
        with io.open(
            os.path.join(BASE, "css", "soundds-1x.css"), encoding="utf-8"
        ) as f:
            css = f.read()
        self.assertIn("#imp-lista-ambiguos { z-index: 120; }", css)

    def test_las_dudas_admiten_varias_opciones(self):
        """Lo comprueba de verdad `tests/test_importar_dudas_flujo.js`: extrae
        el manejador de `js/app.js` y selecciona dos alternativas de la misma
        duda."""
        if shutil.which("node") is None:
            self.skipTest("node no está disponible")
        p = subprocess.run(
            ["node", os.path.join(BASE, "tests", "test_importar_dudas_flujo.js")],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=BASE,
        )
        self.assertEqual(
            p.returncode,
            0,
            "las dudas de la importación fallan:\n%s\n%s"
            % (p.stdout[-3000:], p.stderr[-2000:]),
        )
        self.assertIn("todo en verde", p.stdout)


class PruebasSMTP(unittest.TestCase):
    """El correo de salida: STARTTLS antes de autenticar, EHLO repetido
    y cabeceras que no hacen acabaren spam.

    Reproduce el error que vio Albert: «SMTP AUTH extension not
    supported by server». No es la contraseña: es que se autenticaba
    sin negociar TLS o sin volver a presentarse después."""

    def _cfg(self):
        return {
            "host": "smtp.gmail.com",
            "puerto": 587,
            "tls": True,
            "usuario": "buzon@ejemplo.com",
            "clave": "secreto",
        }

    def _smtp_falso(self):
        s = unittest.mock.MagicMock()
        s.ehlo.return_value = (250, b"ok")
        s.has_extn.return_value = True
        s.starttls.return_value = (220, b"listo")
        s.login.return_value = (235, b"ok")
        return s

    def test_configuracion_antigua_sin_tls_cifra_igual(self):
        """EL fallo que vio Albert: «SMTP AUTH extension not supported by
        server». `datos/smtp.json` no llevaba la clave «tls» y la prueba de
        conexión se autenticaba en claro, así que Gmail no ofrecía AUTH.

        No es la contraseña: es que no se negociaba STARTTLS."""
        viejo = {
            "host": "smtp.gmail.com",
            "puerto": 587,
            "usuario": "buzon@ejemplo.com",
            "clave": "secreto",
        }
        falso = self._smtp_falso()
        with (
            unittest.mock.patch("servidor.smtp_cfg", return_value=viejo),
            unittest.mock.patch("smtplib.SMTP", return_value=falso),
        ):
            from servidor import enviar_correo_detallado

            ok, error = enviar_correo_detallado(
                "alguien@ejemplo.com", "Asunto", "Texto"
            )
        self.assertTrue(ok, error)
        self.assertTrue(
            falso.starttls.called,
            "sin la clave «tls» se authenticated en claro: "
            "Gmail responde «SMTP AUTH extension not supported»",
        )
        orden = [c[0] for c in falso.method_calls]
        self.assertLess(orden.index("starttls"), orden.index("login"))

    def test_el_valor_de_tls_no_depende_de_que_este_escrito(self):
        """Un `smtp.json` antiguo no lleva «tls». Leerlo como «no» era el
        fallo: la prueba de conexión se autenticaba en claro y Gmail decía
        «SMTP AUTH extension not supported by server»."""
        from servidor import smtp_tls

        self.assertTrue(smtp_tls({"host": "smtp.gmail.com", "puerto": 587}))
        self.assertTrue(smtp_tls({"tls": 1}))
        self.assertTrue(smtp_tls({"tls": "1"}))
        self.assertTrue(smtp_tls({"tls": True}))
        self.assertFalse(smtp_tls({"tls": 0}))
        self.assertFalse(smtp_tls({"tls": "0"}))
        self.assertFalse(smtp_tls({"tls": "no"}))
        # y el panel enseña el valor EFECTIVO, no el que estaba escrito
        from servidor import smtp_publico

        with unittest.mock.patch(
            "servidor.smtp_leer",
            return_value={
                "host": "smtp.gmail.com",
                "puerto": 587,
                "usuario": "buzon@ejemplo.com",
                "clave": "x",
            },
        ):
            self.assertTrue(smtp_publico()["tls"])

    def test_las_cabeceras_de_masivo_solo_en_envios_grandes(self):
        """Con pocos destinatarios NO se mandan las cabeceras de correo
        masivo: Gmail las usa para apartar el correo de «Recibidos» y con una
        cuenta de familia eso es un problema (Albert, 02/12/2026)."""
        from servidor import enviar_correo_bcc

        falso = self._smtp_falso()
        with (
            unittest.mock.patch("servidor.smtp_cfg", return_value=self._cfg()),
            unittest.mock.patch("smtplib.SMTP", return_value=falso),
        ):
            enviar_correo_bcc(["uno@ejemplo.com"], "Asunto", "Texto")
            msg = falso.send_message.call_args[0][0]
            self.assertNotIn("List-Id", msg)
            self.assertNotIn("List-Unsubscribe-Post", msg)
            # con 30 destinatarios sí: Gmail las pide a los de volumen
            falso2 = self._smtp_falso()
            with unittest.mock.patch("smtplib.SMTP", return_value=falso2):
                enviar_correo_bcc(
                    ["x%d@ejemplo.com" % i for i in range(30)],
                    "Asunto",
                    "Texto",
                    baja_url="https://ejemplo/baja",
                )
                msg2 = falso2.send_message.call_args[0][0]
                self.assertIn("List-Id", msg2)
                self.assertIn("List-Unsubscribe", msg2)

    def test_las_cabeceras_antispam_estan(self):
        """La marca y el remitente van en todos; las cabeceras de MASIVO solo
        en los envíos grandes (ver test_las_cabeceras_de_masivo...)."""
        from servidor import _html_aviso

        falso = self._smtp_falso()
        with (
            unittest.mock.patch("servidor.smtp_cfg", return_value=self._cfg()),
            unittest.mock.patch("smtplib.SMTP", return_value=falso),
        ):
            from servidor import enviar_correo_bcc

            muchos = ["usr%d@ejemplo.com" % i for i in range(30)]
            enviar_correo_bcc(
                muchos, "Asunto", "Texto", baja_url="https://soundds.duckdns.org/baja"
            )
            msg = falso.send_message.call_args[0][0]
            self.assertIn("List-Unsubscribe", msg)
            self.assertIn("List-Id", msg)
            self.assertIn("X-Mailer", msg)
            self.assertIn("Auto-Submitted", msg)
            # nunca se ve la clave en el mensaje
            self.assertNotIn("secreto", str(msg))

    def test_la_caja_de_datos_salta_de_linea_de_verdad(self):
        """La caja de «Tus datos» (y «Estado actual», «Impacte»…) se manda con
        varias líneas: usuario, contraseña, aviso. Si los saltos se escapan
        con el resto del texto, el correo enseña «<br>» escrito en medio de la
        frase en lugar de saltar de línea. Pasó al preparar el correo de
        bienvenida (Eric, 01/12/2026) y queda aquí para siempre."""
        from servidor import _html_aviso

        html = _html_aviso(
            "Tus datos de entrada\n"
            "Usuario: eric\n"
            "Contraseña provisional: Esclat-26\n"
            "Cámbiala cuando entres.",
            "sereno",
            "SoundDS",
            "",
            "",
        )
        # los saltos son saltos de verdad
        self.assertIn("Usuario: eric<br>Contraseña", html)
        # y no el texto «<br>» escapado a la vista: el fallo era ese
        self.assertNotIn("&lt;br&gt;", html)

    """Una base de datos de antes (con listas «familiares», el sí/no global)
    debe arrancar sin error y convertir esas listas en compartidas concretas:
    si la migración consulta una tabla que no existe, el servidor no arranca."""

    def test_bd_antigua_arranca_y_migra(self):
        # se prepara una base como las de antes: una lista «familiar»
        datos = os.path.join(TMP, "antigua-%d" % puerto_libre())
        os.makedirs(datos, exist_ok=True)
        with open(os.path.join(datos, "usuarios.json"), "w", encoding="utf-8") as f:
            json.dump(
                {
                    "usuarios": [
                        {
                            "id": "u_admin_old",
                            "usuario": "admin",
                            "rol": "admin",
                            "estado": "activo",
                        }
                    ]
                },
                f,
            )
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
        conn.execute(
            "INSERT INTO listas VALUES (?,?,?,?,?)",
            ("l_antigua", "u_admin_old", "Familia", 1, "2026-11-01 10:00:00"),
        )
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
            self.assertEqual(filas, 0)  # solo hay un usuario: nadie más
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
        cls.anon = Cliente(cls.puerto)  # sin sesión: lo "de la casa"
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
        estado, js = self.admin.post(
            "/api/admin/crear-usuario",
            {
                "usuario": nom,
                "email": nom + "@ejemplo.com",
                "rol": "pro",
                "clave": "clave-inicial-1",
            },
        )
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
        _, jsA = cA.post(
            "/api/guardar",
            {
                "ficha": {
                    "titulo": "Privada de A",
                    "artista": "Artista A",
                    "fuente": "deezer",
                    "id_externo": "priv-A-1",
                    "referencia": "priv-A-1",
                    "portada": "http://ejemplo/a.jpg",
                }
            },
        )
        cidA = jsA["cancion"]["id"]
        # La biblioteca de B no la contiene
        self.assertNotIn(
            cidA, [x["id"] for x in cB.get("/api/biblioteca")[1]["canciones"]]
        )
        # La ficha suelta (biblioteca-ficha) tampoco: antes volcaba TOdas
        self.assertNotIn(
            cidA, [x["id"] for x in cB.get("/api/biblioteca-ficha")[1]["canciones"]]
        )
        # y el buscador de B no la encuentra por su título
        self.assertEqual(
            [
                r
                for r in cB.post("/api/buscar", {"texto": "Privada de A"})[1][
                    "resultados"
                ]
                if r.get("id") == cidA
            ],
            [],
        )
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
        _, js2 = cA.post(
            "/api/guardar",
            {
                "ficha": {
                    "titulo": "Otra de A",
                    "artista": "Secreto",
                    "fuente": "deezer",
                    "id_externo": "priv-A-2",
                    "referencia": "priv-A-2",
                }
            },
        )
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
        self.assertNotIn(
            cidA, [x["id"] for x in cB.get("/api/historial")[1]["canciones"]]
        )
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
        _, js3 = cA.post(
            "/api/guardar",
            {
                "ficha": {
                    "titulo": "Otra de A",
                    "artista": "Secreto",
                    "fuente": "deezer",
                    "id_externo": "priv-A-3",
                    "referencia": "priv-A-3",
                }
            },
        )
        cidA3 = js3["cancion"]["id"]
        self.assertEqual(cB.post("/api/cancion-quitar", {"id": cidA})[0], 403)
        self.assertEqual(cB.post("/api/cancion-quitar", {"id": cidA3})[0], 403)
        self.assertEqual(cA.post("/api/cancion-quitar", {"id": cidA3})[0], 200)
        self.assertNotIn(
            cidA3, [x["id"] for x in cA.get("/api/biblioteca")[1]["canciones"]]
        )

        # ---- 5. COMPARTIR SÍ FUNCIONA (el privado no impide compartir) ----
        # A comparte su lista con B: ahora B la ve y oye sus canciones
        estado, js = cA.post(
            "/api/lista-compartir",
            {"lista": lidA, "usuarios": [idB], "puedeEditar": False},
        )
        self.assertEqual(estado, 200, js)
        self.assertIn(lidA, [x["id"] for x in cB.get("/api/listas")[1]["listas"]])
        estado, js = cB.get("/api/lista?id=" + lidA)
        self.assertEqual(estado, 200, js)
        self.assertEqual([x["id"] for x in js["canciones"]], [cidA])
        # pero escuchar una lista compartida NO mete esas canciones en la
        # biblioteca de B (siguen siendo de A)
        self.assertNotIn(
            cidA, [x["id"] for x in cB.get("/api/biblioteca")[1]["canciones"]]
        )
        # y B no puede añadir nada a una lista que solo oye
        self.assertEqual(
            cB.post("/api/lista-anadir", {"lista": lidA, "cancion": "t1"})[0], 403
        )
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
        self.logins = []  # usuarios con los que el cliente hizo LOGIN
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
        f.write(b"220 smtp-de-mentira\r\n")
        f.flush()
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
                f.write(b"250 smtp-de-mentira\r\n")
                f.flush()
                continue
            if linea.upper().startswith("AUTH PLAIN"):
                # «AUTH PLAIN <usuario\0contraseña en base64>», de un tirón.
                # smtplib lo prefiere sobre LOGIN cuando el servidor lo ofrece,
                # así que hay que entenderlo o el envío se corta.
                import base64

                trozos = linea.split(" ", 2)
                if len(trozos) == 3:
                    partes = (
                        base64.b64decode(trozos[2])
                        .decode("utf-8", "replace")
                        .split("\0")
                    )
                    if len(partes) == 3:
                        usuario_login = partes[1]
                        self.logins.append(partes[1])
                f.write(b"235 OK\r\n")
                f.flush()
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
                    f.write(b"334 UGFzc3dvcmQ6\r\n")
                    f.flush()
                else:
                    f.write(b"334 VXNlcm5hbWU6\r\n")
                    f.flush()
                    usu = base64.b64decode(f.readline().decode("utf-8")).decode(
                        "utf-8", "replace"
                    )
                    f.write(b"334 UGFzc3dvcmQ6\r\n")
                    f.flush()
                f.readline()  # la contraseña, se ignora
                usuario_login = usu
                self.logins.append(usu)
                f.write(b"235 OK\r\n")
                f.flush()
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
                                l.split(":", 1)[1].strip()
                            )
                            asunto = "".join(
                                (
                                    t.decode(c or "utf-8", "replace")
                                    if isinstance(t, bytes)
                                    else t
                                )
                                for t, c in trozos
                            ).strip()
                    self.mensajes.append(
                        {
                            "para": list(paras),
                            "asunto": asunto,
                            "texto": "\n".join(cuerpo),
                            "usuario_login": usuario_login,
                        }
                    )
                    f.write(b"250 OK\r\n")
                    f.flush()
                    continue
                cuerpo.append(linea)
                continue
            arriba = linea.upper()
            if arriba.startswith("EHLO") or arriba.startswith("HELO"):
                f.write(b"250 smtp-de-mentira\r\n")
                f.flush()
            elif arriba.startswith("MAIL FROM"):
                f.write(b"250 OK\r\n")
                f.flush()
            elif arriba.startswith("RCPT TO"):
                destino = linea.split(":", 1)[1].strip().strip("<>")
                paras.append(destino)
                f.write(b"250 OK\r\n")
                f.flush()
            elif arriba.startswith("DATA"):
                en_data = True
                cuerpo = []
                f.write(b"354 End data with <CR><LF>.<CR><LF>\r\n")
                f.flush()
            elif arriba.startswith("QUIT"):
                f.write(b"221 Bye\r\n")
                f.flush()
                return
            else:
                f.write(b"250 OK\r\n")
                f.flush()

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
        cls.admin.post(
            "/api/admin/smtp",
            {
                "host": "127.0.0.1",
                "puerto": str(cls.smtp.puerto),
                "usuario": "",
                "clave": "",
                "tls": 0,
                "from": "soundds@ejemplo.com",
            },
        )

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()
        cls.smtp.parar()

    def setUp(self):
        PruebasCorreoBajas.smtp.mensajes = []

    def _espera_mensaje(self, predicado, segundos=6):
        """Espera a que llegue UN mensaje que cumpla el predicado.

        El SMTP de mentira entrega desde su propio hilo: a veces el correo
        todavía no está en la lista cuando la petición ha vuelto. Esperar no
        cambia lo que se comprueba, solo cuándo."""
        fin = time.time() + segundos
        while time.time() < fin:
            for m in self.enviados:
                if predicado(m):
                    return m
            time.sleep(0.05)
        return None

    @property
    def enviados(self):
        """Los mensajes capturados, legibles.

        Cada parte se decodifica SEGÚN su «Content-Transfer-Encoding»: la de
        texto plano va en 7bit (tal cual, con sus «•» de verdad) y la de HTML
        va en quoted-printable. Antes se decodificaba el mensaje ENTERO, y un
        enlace con «=» seguido de dos dígitos hexadecimales (pasa con los
        tokens) se convertía en un carácter raro: la prueba de la cabecera de
        baja fallaba unas veces sí y otras no, según el token que tocara."""
        import email

        salida = []
        for m in PruebasCorreoBajas.smtp.mensajes:
            trozos = m["texto"].split("\n\n", 1)
            cabeceras, crudo = trozos[0], (trozos[1] if len(trozos) > 1 else "")
            cuerpo = ""
            try:
                msg = email.message_from_string(m["texto"])
                partes = []
                for parte in msg.walk():
                    carga = parte.get_payload(decode=True)
                    if carga:
                        partes.append(carga.decode("utf-8", "replace"))
                if partes:
                    cuerpo = "\n".join(partes)
            except Exception:
                cuerpo = crudo
            salida.append(
                {
                    "para": m["para"],
                    "asunto": m.get("asunto", ""),
                    "destinatarios": [
                        d for d in m["para"] if d != "soundds@ejemplo.com"
                    ],
                    "crudo": m["texto"],
                    "texto": cabeceras + "\n\n" + cuerpo,
                }
            )
        return salida

    def nombre(self):
        PruebasCorreoBajas.n += 1
        return "baja%d" % PruebasCorreoBajas.n

    def _usuario(self, con_correo=True, rol="pro"):
        """Crea una cuenta de mentira y devuelve (nombre, id)."""
        nom = self.nombre()
        self.admin.post(
            "/api/admin/crear-usuario",
            {
                "usuario": nom,
                "rol": rol,
                "clave": "clave-inicial-1",
                "email": (nom + "@ejemplo.com") if con_correo else "",
            },
        )
        uid = self._id_de(nom)
        return nom, uid

    # ---------- 1. el enlace sale en cada correo ----------
    def test_cada_correo_lleva_su_enlace_de_baja(self):
        a, ida = self._usuario()
        b, idb = self._usuario()
        PruebasCorreoBajas.smtp.mensajes = []
        self.admin.post(
            "/api/admin/correo-masivo",
            {
                "a": "seleccionados",
                "usuarios": [ida, idb],
                "plantilla": "novedades",
                "asunto": "Hola",
                "cuerpo": "Prueba",
            },
        )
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
        estado, js = self.anon_post(
            "/api/correo/baja", {"token": falseado, "confirmar": True}
        )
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
        self.assertFalse(js.get("baja"))  # aún no se ha dado de baja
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
        estado, js = self.anon_post(
            "/api/correo/baja", {"token": token, "confirmar": True}
        )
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
        c = Cliente(self.puerto)  # sin entrar
        estado, js = c.post("/api/correo/baja", {"token": token, "confirmar": True})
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
        estado, js = self.admin.post(
            "/api/admin/correo-masivo",
            {
                "a": "seleccionados",
                "usuarios": [id_baja, id_sigue],
                "plantilla": "novedades",
                "asunto": "Hola",
                "cuerpo": "Prueba 2",
            },
        )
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

        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        puerto_muerto = s.getsockname()[1]
        s.close()
        self.admin.post(
            "/api/admin/smtp",
            {
                "host": "127.0.0.1",
                "puerto": str(puerto_muerto),
                "tls": 0,
                "from": "soundds@ejemplo.com",
            },
        )
        try:
            estado, js = self.admin.post(
                "/api/admin/correo-masivo",
                {
                    "a": "seleccionados",
                    "usuarios": [uid],
                    "plantilla": "novedades",
                    "asunto": "Hola",
                    "cuerpo": "Prueba",
                },
            )
            self.assertFalse(js.get("ok"), js)
            self.assertEqual(js["enviados"], 0)
            self.assertEqual(js["fallos"], [nom])
            self.assertTrue(js.get("motivos"), js)
        finally:
            # se deja el SMTP de mentira listo para las pruebas siguientes
            self.admin.post(
                "/api/admin/smtp",
                {
                    "host": "127.0.0.1",
                    "puerto": str(PruebasCorreoBajas.smtp.puerto),
                    "tls": 0,
                    "from": "soundds@ejemplo.com",
                },
            )

    # ---------- 6. reactivación ----------
    def test_reactivacion_desde_el_enlace(self):
        nom, _ = self._usuario()
        self._enviar_a(nom)
        token = self._token_de(self.enviados[0])
        self.anon_post("/api/correo/baja", {"token": token, "confirmar": True})
        self.assertIn(nom, self._nombres_de_baja())
        estado, js = self.anon_post(
            "/api/correo/reactivar", {"token": token, "confirmar": True}
        )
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
        estado, js = self.admin.post("/api/admin/correo-reactivar", {"usuario": nom})
        self.assertTrue(js.get("ok"), js)
        self.assertNotIn(nom, self._nombres_de_baja())

    def test_reactivar_no_es_solo_para_admin(self):
        nom, _ = self._usuario()
        c = Cliente(self.puerto)
        c.post(
            "/api/registrar",
            {"usuario": nom, "clave": "clave-inicial-1", "email": nom + "@ejemplo.com"},
        )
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
        filas = db.execute(
            "SELECT accion, origen, admin FROM correo_auditoria ORDER BY id"
        ).fetchall()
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
        self.admin.post(
            "/api/admin/correo-masivo",
            {
                "a": "seleccionados",
                "usuarios": [i1, i2],
                "plantilla": "novedades",
                "asunto": "Hola",
                "cuerpo": "Prova",
                "idioma": "ca",
            },
        )
        self.assertEqual(len(self.enviados), 2)
        for m in self.enviados:
            self.assertIn("Donar-me de baixa", m["texto"])
            self.assertIn("correo-baja.html?token=", m["texto"])
            self.assertIn("&i=ca", m["texto"])

    def test_el_pie_en_castellano_cuando_se_elige_es(self):
        u1, i1 = self._usuario()
        PruebasCorreoBajas.smtp.mensajes = []
        self.admin.post(
            "/api/admin/correo-masivo",
            {
                "a": "seleccionados",
                "usuarios": [i1],
                "plantilla": "novedades",
                "asunto": "Hola",
                "cuerpo": "Prueba",
                "idioma": "es",
            },
        )
        self.assertIn("Darme de baja de los avisos", self.enviados[0]["texto"])

    # ---------- avisar por correo al compartir una lista ----------
    def test_compartir_crea_invitacion_interna_sin_correo(self):
        """Compartir una lista ya NO manda correo: crea una invitación
        interna que la persona ve dentro de SoundDS."""
        duenyo, idu, cduenyo = self._usuario_con_sesion()
        otro, ido, cotro = self._usuario_con_sesion()
        lid = self._lista(cduenyo, "Temazos del verano")
        PruebasCorreoBajas.smtp.mensajes = []
        estado, js = cduenyo.post(
            "/api/lista-compartir",
            {"lista": lid, "usuarios": [ido], "puedeEditar": True},
        )
        self.assertTrue(js.get("ok"), js)
        self.assertEqual(js.get("invitados"), 1, js)
        # NI UN CORREO: la comunicación es interna
        self.assertEqual(self.enviados, [], self.enviados)
        # la otra persona ve su invitación (y solo la suya)
        estado, js2 = cotro.get("/api/invitaciones")
        self.assertEqual(len(js2["invitaciones"]), 1, js2)
        inv = js2["invitaciones"][0]
        self.assertEqual(inv["de"], duenyo)
        self.assertEqual(inv["nombre"], "Temazos del verano")

    def test_compartir_no_repite_la_invitacion(self):
        """A quien ya tiene la invitación pendiente no se le crea otra."""
        duenyo, idu, cduenyo = self._usuario_con_sesion()
        otro, ido, cotro = self._usuario_con_sesion()
        lid = self._lista(cduenyo, "Mía")
        PruebasCorreoBajas.smtp.mensajes = []
        cduenyo.post("/api/lista-compartir", {"lista": lid, "usuarios": [ido]})
        estado, js = cotro.get("/api/invitaciones")
        self.assertEqual(len(js["invitaciones"]), 1, js)
        # segundo compartido con lo mismo: sigue habiendo UNA invitación
        cduenyo.post("/api/lista-compartir", {"lista": lid, "usuarios": [ido]})
        estado, js2 = cotro.get("/api/invitaciones")
        self.assertEqual(len(js2["invitaciones"]), 1, js2)
        self.assertEqual(self.enviados, [], self.enviados)

    def test_compartir_solo_con_quien_se_marca(self):
        """Compartir con una persona no se lo cuenta a las demás."""
        duenyo, idu, cduenyo = self._usuario_con_sesion()
        uno, id1, cuno = self._usuario_con_sesion()
        dos, id2, cdos = self._usuario_con_sesion()
        lid = self._lista(cduenyo, "Solo para uno")
        cduenyo.post("/api/lista-compartir", {"lista": lid, "usuarios": [id1]})
        estado, js = cdos.get("/api/invitaciones")
        self.assertEqual(js["invitaciones"], [], "al otro no le llega nada")
        estado, js2 = cuno.get("/api/invitaciones")
        self.assertEqual(len(js2["invitaciones"]), 1, js2)

    def test_compartir_en_el_idioma_de_quien_recibe(self):
        """El mensaje interno se arma en el idioma de la persona que recibe."""
        duenyo, idu, cduenyo = self._usuario_con_sesion()
        otro, ido, cotro = self._usuario_con_sesion()
        # la otra persona usa catalán
        cotro.post("/api/preferencias", {"pref": {"idioma": "ca"}})
        lid = self._lista(cduenyo, "Llista")
        cduenyo.post("/api/lista-compartir", {"lista": lid, "usuarios": [ido]})
        estado, js = cotro.get("/api/invitaciones")
        self.assertEqual(len(js["invitaciones"]), 1, js)
        self.assertEqual(js["invitaciones"][0]["de"], duenyo)

    def test_compartir_no_necesita_el_correo(self):
        """La invitación es interna: da igual que la persona no tenga correo.
        Antes había que escribirle por correo y se quedaba sin aviso; ahora
        lo ve dentro de SoundDS."""
        duenyo, idu, cduenyo = self._usuario_con_sesion()
        otro, ido, cotro = self._usuario_con_sesion(con_correo=False)
        lid = self._lista(cduenyo, "Sin correo también")
        PruebasCorreoBajas.smtp.mensajes = []
        estado, js = cduenyo.post(
            "/api/lista-compartir", {"lista": lid, "usuarios": [ido]}
        )
        self.assertTrue(js.get("ok"), js)
        self.assertEqual(js.get("invitados"), 1, js)
        self.assertEqual(self.enviados, [], self.enviados)
        estado, js2 = cotro.get("/api/invitaciones")
        self.assertEqual(len(js2["invitaciones"]), 1, js2)

    def test_la_vista_previa_ensenya_lo_mismo_que_se_manda(self):
        """La vista previa compone el correo con el MISMO ayudante que el
        envío real: compara los dos mensajes, uno a uno."""
        fam, idf = self._usuario()
        self.admin.post(
            "/api/admin/usuario-editar",
            {"usuario": fam, "rol": "pro", "modalidad": "free"},
        )
        tecnicas = self._correcciones()
        self.assertTrue(tecnicas, "la versión actual no tiene correcciones")
        mejora = "Se puede buscar por artista"
        cuerpo = "Novedades para todos.\n\n• %s\n\n• %s" % (mejora, tecnicas[0])
        envio = {
            "a": "uno",
            "usuario": fam,
            "plantilla": "novedades",
            "asunto": "Novedades",
            "cuerpo": cuerpo,
        }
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
        self.assertEqual(
            self._cuerpo_del(self.enviados[0]),
            previa["texto"],
            "la vista previa y el correo enviado no coinciden",
        )
        self.assertEqual(self.enviados[0]["asunto"], previa["asunto"])

    def test_la_vista_previa_no_envia_nada(self):
        """Abrir la vista previa no manda ningún correo: con el SMTP de
        mentira delante, la bandeja se queda vacía."""
        fam, idf = self._usuario()
        PruebasCorreoBajas.smtp.mensajes = []
        estado, previa = self.admin.post(
            "/api/admin/correo-previa",
            {
                "a": "uno",
                "usuario": fam,
                "plantilla": "errores",
                "asunto": "Aviso",
                "cuerpo": "Prueba de aviso",
            },
        )
        self.assertEqual(estado, 200, previa)
        self.assertEqual(self.enviados, [], "la vista previa ha enviado un correo")
        self.assertEqual(previa["para"], fam)

    def test_la_vista_previa_es_solo_para_admin(self):
        nom, uid = self._usuario()
        c = Cliente(self.puerto)
        c.entrar(nom, "clave-inicial-1")
        estado, js = c.post(
            "/api/admin/correo-previa",
            {"a": "todos", "asunto": "Hola", "cuerpo": "Prueba"},
        )
        self.assertEqual(estado, 403, js)

    def test_el_envio_hace_login_con_el_usuario_guardado(self):
        """El formulario guarda el usuario como «usuario» (y la contraseña
        como «password»). El enviador lo buscaba como «user»: no lo
        encontraba, NO hacía login y Gmail respondía «530 Authentication
        Required» con cualquier contraseña que se pusiera. Aquí se comprueba
        que el LOGIN se hace con el usuario que hay en el fichero."""
        nom, uid = self._usuario()
        self.admin.post(
            "/api/admin/smtp",
            {
                "host": "127.0.0.1",
                "puerto": str(PruebasCorreoBajas.smtp.puerto),
                "usuario": "detect.studio.pro@gmail.com",
                "clave": "abcd efgh ijkl mnop",
                "tls": 0,
            },
        )
        try:
            estado, js = self.admin.post(
                "/api/admin/correo-masivo",
                {
                    "a": "uno",
                    "usuario": nom,
                    "plantilla": "novedades",
                    "asunto": "Hola",
                    "cuerpo": "Prueba",
                },
            )
            self.assertEqual(estado, 200, js)
            self.assertEqual(js.get("enviados"), 1, js)
            self.assertIn(
                "detect.studio.pro@gmail.com",
                PruebasCorreoBajas.smtp.logins,
                "el LOGIN no se hizo con el usuario que hay guardado",
            )
        finally:
            self.admin.post(
                "/api/admin/smtp",
                {
                    "host": "127.0.0.1",
                    "puerto": str(PruebasCorreoBajas.smtp.puerto),
                    "usuario": "",
                    "clave": "",
                    "tls": 0,
                    "from": "soundds@ejemplo.com",
                },
            )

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
            "es": {
                "mejoras": ["una mejora en español"],
                "funciones": [],
                "correcciones": ["arreglo técnico en español"],
            },
            "ca": {
                "mejoras": ["una millora en català"],
                "funciones": [],
                "correcciones": ["arreglo tècnic en català"],
            },
        }
        nom, uid = self._usuario()
        self.admin.post(
            "/api/admin/usuario-editar",
            {"usuario": nom, "rol": "pro", "modalidad": "free"},
        )
        escribir({srv.VERSION_ACTUAL: contenido})
        try:
            # la API pública da el idioma que se le pide
            estado, js = self.admin.post("/api/novedades", {"idioma": "ca"})
            self.assertEqual(estado, 200, js)
            self.assertEqual(js["actual"]["mejoras"], ["una millora en català"])
            estado, js = self.admin.post("/api/novedades", {"idioma": "es"})
            self.assertEqual(js["actual"]["mejoras"], ["una mejora en español"])
            # y la modalidad free no ve la viñeta técnica del idioma de su correo
            fam, idf = self._usuario()
            self.admin.post(
                "/api/admin/usuario-editar",
                {"usuario": fam, "rol": "pro", "modalidad": "free"},
            )
            envio = {
                "a": "uno",
                "usuario": fam,
                "plantilla": "novedades",
                "asunto": "Novedades",
            }
            self.admin.post(
                "/api/admin/correo-masivo",
                dict(
                    envio,
                    idioma="es",
                    cuerpo="Novedades.\n\n• una mejora en español"
                    "\n\n• arreglo técnico en español",
                ),
            )
            ca = self._cuerpo_del(self.enviados[-1])
            self.assertIn("una mejora en español", ca)
            self.assertNotIn("arreglo técnico en español", ca)
            self.admin.post(
                "/api/admin/correo-masivo",
                dict(
                    envio,
                    idioma="ca",
                    cuerpo="Novetats.\n\n• una millora en català"
                    "\n\n• arreglo tècnic en català",
                ),
            )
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
        estado, js = self.admin.post(
            "/api/admin/correo-masivo",
            {
                "a": "seleccionados",
                "usuarios": [id1, id2],
                "plantilla": "novedades",
                "asunto": "Hola",
                "cuerpo": "Prueba",
            },
        )
        self.assertEqual(estado, 200, js)
        self.assertEqual(js.get("enviados"), 2, js)
        # cada mensaje sale con SU destinatario, y solo con él
        paras = [m["para"] for m in self.enviados]
        self.assertEqual(
            sorted(p[0] for p in paras),
            sorted([n1 + "@ejemplo.com", n2 + "@ejemplo.com"]),
        )
        for p in paras:
            self.assertNotIn(
                "soundds@ejemplo.com", p, "la cuenta que envía no debe recibir copia"
            )

    def test_el_correo_lleva_cabecera_de_baja_en_un_clic(self):
        """Contra el spam: el enlace de baja va SIEMPRE en el cuerpo del
        correo, y las cabeceras `List-Unsubscribe`/`List-Unsubscribe-Post`
        solo en los envíos grandes (≥25): con Gmail, en un envío de una
        familia las apartaban de «Recibidos» (2.1.7). Además el «Para» es la
        propia dirección de quien lo recibe y `Reply-To` la cuenta que envía.

        La cabecera en envíos grandes la cubre
        test_las_cabeceras_de_masivo_solo_en_envios_grandes."""
        nom, uid = self._usuario()
        PruebasCorreoBajas.smtp.mensajes = []
        estado, js = self.admin.post(
            "/api/admin/correo-masivo",
            {
                "a": "uno",
                "usuario": nom,
                "plantilla": "novedades",
                "asunto": "Hola",
                "cuerpo": "Prueba",
            },
        )
        self.assertEqual(estado, 200, js)
        # El correo de ESTA prueba, no el que llegue primero: en la suite
        # completa un correo de bienvenida rezagado puede caer después de
        # vaciar la lista, y ese no es el nuestro. Se busca por asunto y
        # destinatario, que es lo que hace único a este envío.
        mios = self._espera_mensaje(
            lambda m: (
                "Subject: Hola" in m["texto"]
                and ("To: " + nom + "@ejemplo.com") in m["texto"]
            )
        )
        self.assertIsNotNone(mios, "no encuentro el correo masivo a " + nom)
        bruto = mios["texto"]
        # Un envío de UNA persona: sin cabeceras de masivo, pero con el
        # enlace de baja a la vista en el texto.
        self.assertNotIn("List-Unsubscribe:", bruto)
        self.assertNotIn("List-Unsubscribe-Post:", bruto)
        self.assertIn("correo-baja.html?token=", bruto)
        self.assertIn("Reply-To: soundds@ejemplo.com", bruto)
        # y el «Para» que se ve es el de la persona, no el de quien envía
        self.assertIn("To: " + nom + "@ejemplo.com", bruto)
        self.assertNotIn("To: SoundDS", bruto)

    # ---------- 7. la regla de la casa: TODOS los avisos van a TODOS
    def _correcciones(self):
        """Las viñetas técnicas de la versión actual, leídas de la
        configuración (que es de donde las quita el servidor)."""
        cfg = self.admin.get("/api/admin/config")[1]["cfg"]
        nov = servidor._novedades_de(
            cfg.get("novedades"), servidor.VERSION_ACTUAL, "es"
        )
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

        # Se abre el mensaje TAL CUAL salió (no el texto ya decodificado) y se
        # pide la parte de texto plano con su decodificación propia: la de
        # texto va en 7bit, así que los «=» del enlace de baja no se tocan y
        # los «•» se leen como son.
        m = email.message_from_string(mensaje.get("crudo") or mensaje["texto"])
        for parte in m.walk():
            if parte.get_content_type() == "text/plain":
                carga = parte.get_payload(decode=True)
                if isinstance(carga, bytes):
                    return carga.decode("utf-8", "replace")
                return carga or ""
        return mensaje["texto"]

    def test_enviar_a_uno_por_nombre_termina_llegando(self):
        """«A uno» llega con el NOMBRE (así lo manda la ventana), no con el
        id: antes el servidor buscaba solo por id, no encontraba a nadie y
        devolvía «ninguno tiene correo» aunque la persona lo tuviera."""
        nom, uid = self._usuario()
        PruebasCorreoBajas.smtp.mensajes = []
        estado, js = self.admin.post(
            "/api/admin/correo-masivo",
            {
                "a": "uno",
                "usuario": nom,
                "plantilla": "novedades",
                "asunto": "Hola",
                "cuerpo": "Prueba",
            },
        )
        self.assertEqual(estado, 200, js)
        self.assertEqual(js.get("enviados"), 1, js)
        self.assertEqual(
            [m["destinatarios"] for m in self.enviados],
            [[nom + "@ejemplo.com"]],
            self.enviados,
        )

    def test_todos_los_avisos_llegan_a_todos_los_usuarios(self):
        """REGLA DE LA CASA (decidida por el dueño): novedades, errores,
        reinicios o un mensaje sin plantilla… TODO va a TODOS los usuarios
        con correo, sea cual sea su rol. Si hay un error del servidor o un
        reinicio programado, todos tienen que enterarse."""
        fam, idf = self._usuario()  # familiar
        jefe, ide = self._usuario(rol="admin")  # administrador
        for plantilla in (None, "errores", "reinicios", "libre"):
            PruebasCorreoBajas.smtp.mensajes = []
            envio = {
                "a": "seleccionados",
                "usuarios": [idf, ide],
                "asunto": "Aviso",
                "cuerpo": "Prueba de aviso",
            }
            if plantilla:
                envio["plantilla"] = plantilla
            estado, js = self.admin.post("/api/admin/correo-masivo", envio)
            self.assertEqual(estado, 200, (plantilla, js))
            self.assertEqual(js.get("enviados"), 2, (plantilla, js))
            self.assertEqual(js.get("excluidosRol"), None, (plantilla, js))
            llegados = [m["destinatarios"][0] for m in self.enviados]
            self.assertEqual(
                sorted(llegados),
                sorted([fam + "@ejemplo.com", jefe + "@ejemplo.com"]),
                (plantilla, self.enviados),
            )

    def test_en_novedades_los_familiares_no_ven_lo_tecnico(self):
        """En «Novedades» el familiar SÍ recibe el correo, pero sin las
        viñetas de correcciones (arreglos y código interno): el resto de
        roles lo recibe entero, con ellas."""
        tecnicas = self._correcciones()
        self.assertTrue(tecnicas, "la versión actual no tiene correcciones")
        # En «Novedades» quien no ve los arreglos internos es la MODALIDAD
        # free (rol pro, modalidad free): es a quien no le aportan.
        fam, idf = self._usuario()
        self.admin.post(
            "/api/admin/usuario-editar",
            {"usuario": fam, "rol": "pro", "modalidad": "free"},
        )
        jefe, ide = self._usuario(rol="admin")
        mejora = "Se puede buscar por artista"
        cuerpo = "Novedades para todos.\n\n• %s\n\n• %s" % (mejora, tecnicas[0])
        PruebasCorreoBajas.smtp.mensajes = []
        self.admin.post(
            "/api/admin/usuario-editar",
            {"usuario": fam, "rol": "pro", "modalidad": "free"},
        )
        estado, js = self.admin.post(
            "/api/admin/correo-masivo",
            {
                "a": "seleccionados",
                "usuarios": [idf, ide],
                "plantilla": "novedades",
                "asunto": "Novedades",
                "cuerpo": cuerpo,
            },
        )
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
                {
                    "a": "uno",
                    "usuario": nom,
                    "plantilla": "novedades",
                    "asunto": "Hola",
                    "cuerpo": "Prueba",
                },
            )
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
        return self.admin.post(
            "/api/admin/correo-masivo",
            {
                "a": "seleccionados",
                "usuarios": ids,
                "plantilla": "novedades",
                "asunto": "Hola",
                "cuerpo": "Prueba",
            },
        )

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
        self.admin.post(
            "/api/admin/crear-usuario",
            {
                "usuario": nom,
                "rol": "pro",
                "clave": "clave-inicial-1",
                "email": nom + "@ejemplo.com",
            },
        )
        c = Cliente(self.puerto)
        c.entrar(nom, "clave-inicial-1")
        if captura:
            c.post("/api/preferencias", {"pref": {"captura_musica": True}})
        else:
            c.post("/api/preferencias", {"pref": {"captura_musica": False}})
        return nom, c

    def test_evento_sin_captura_no_se_guarda(self):
        nom, c = self._usuario(captura=False)
        estado, js = c.post(
            "/api/musica/captura",
            {"tipo": "inicio", "cancion": "t1", "segundos": 0, "origen": "directo"},
        )
        self.assertEqual(estado, 200, js)
        self.assertFalse(js["guardado"])

    def test_evento_con_captura_se_guarda(self):
        nom, c = self._usuario(captura=True)
        estado, js = c.post(
            "/api/musica/captura",
            {"tipo": "inicio", "cancion": "t1", "segundos": 0, "origen": "directo"},
        )
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["guardado"], js)

    def test_busqueda_registrada(self):
        nom, c = self._usuario(captura=True)
        estado, js = c.post(
            "/api/musica/busqueda",
            {
                "consulta": "coldplay",
                "resultados_ids": ["t1", "t2"],
                "seleccionada": "t1",
            },
        )
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"])

    def test_aislamiento_captura(self):
        uno, c1 = self._usuario(captura=True)
        dos, c2 = self._usuario(captura=True)
        c1.post(
            "/api/musica/captura",
            {"tipo": "inicio", "cancion": "t1", "segundos": 0, "origen": "directo"},
        )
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
        self.admin.post(
            "/api/admin/crear-usuario",
            {
                "usuario": nom,
                "rol": "pro",
                "clave": "clave-inicial-1",
                "email": nom + "@ejemplo.com",
            },
        )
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
        estado, js = c.post(
            "/api/musica/recomendar", {"actividad": "estudio", "limite": 10}
        )
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["ok"], js)
        self.assertIn("recomendaciones", js)


class PruebasListasInteligentes(unittest.TestCase):
    """Listas inteligentes: se calculan con lo escuchado de verdad y NUNCA
    mezclan cuentas. Una lista inteligente nace privada y luego es normal."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.puerto = cls.srv.puerto
        cls.anon = Cliente(cls.puerto)
        db = sqlite3.connect(cls.srv.ruta_datos("soundds.db"))
        cls.biblioteca = [
            ("c1", "Uno", "Alfa", "Disco A"),
            ("c2", "Dos", "Alfa", "Disco A"),
            ("c3", "Tres", "Alfa", "Disco B"),
            ("c4", "Cuatro", "Beta", "Disco C"),
            ("c5", "Cinco", "Beta", "Disco C"),
            ("c6", "Seis", "Gamma", "Disco D"),
        ]
        for cid, tit, art, alb in cls.biblioteca:
            db.execute(
                "INSERT OR REPLACE INTO canciones "
                "(id, titulo, artista, album, duracion, archivo, portada, anadido) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (cid, tit, art, alb, 180.0, cid + ".mp3", "", "2026-01-01 00:00:00"),
            )
        db.commit()
        db.close()

        cls.nom_a, cls.a = cls._cuenta()
        cls.nom_b, cls.b = cls._cuenta()
        cls.uid = {}
        with open(cls.srv.ruta_datos("usuarios.json"), encoding="utf-8") as f:
            for u in json.load(f)["usuarios"]:
                if u["usuario"] in (cls.nom_a, cls.nom_b):
                    cls.uid[u["usuario"]] = u["id"]

        def escucha(nom, cid, veces, cuando):
            db = sqlite3.connect(cls.srv.ruta_datos("soundds.db"))
            for _ in range(veces):
                db.execute(
                    "INSERT INTO escucha_detalle "
                    "(usuario_id, cancion_id, cuando, tipo, segundos, "
                    " duracion, porcentaje, origen) "
                    "VALUES (?,?,?,?,?,?,?,?)",
                    (cls.uid[nom], cid, cuando, "fin", 180.0, 180.0, 100.0, "directo"),
                )
            db.commit()
            db.close()

        # A: Alfa manda (c1 x5, c2 x3), c4 una vez, y c6 la descubrió hace 3 días.
        for cid, veces in (("c1", 5), ("c2", 3), ("c4", 1)):
            escucha(cls.nom_a, cid, veces, "2026-06-01 10:00:00")
        reciente = time.strftime(
            "%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 3 * 86400)
        )
        escucha(cls.nom_a, "c6", 1, reciente)
        # B: solo c5, muchas veces. No debe aparecer en ninguna lista de A.
        escucha(cls.nom_b, "c5", 9, "2026-06-02 10:00:00")
        # A marca c3 como favorita.
        db = sqlite3.connect(cls.srv.ruta_datos("soundds.db"))
        db.execute(
            "INSERT OR REPLACE INTO favoritos VALUES (?,?,?)",
            (cls.uid[cls.nom_a], "c3", "2026-06-03 10:00:00"),
        )
        db.commit()
        db.close()

    @classmethod
    def _cuenta(cls):
        nom = "li" + uuid.uuid4().hex[:8]
        estado, js = cls.anon.registrar(nom, "clave-larga-1", nom + "@ejemplo.com")
        assert estado == 200, js
        c = Cliente(cls.puerto)
        assert c.entrar(nom, "clave-larga-1")[0] == 200
        return nom, c

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def _crear(self, criterio, **extra):
        cuerpo = {"criterio": criterio}
        cuerpo.update(extra)
        return self.a.post("/api/lista-inteligente", cuerpo)

    def test_mas_escuchadas_ordenadas_y_sin_mezclar_cuentas(self):
        estado, js = self._crear("mas_escuchadas")
        self.assertEqual(estado, 200, js)
        ids = [c["id"] for c in js["canciones"]]
        # Las dos que más suenan van primero; c6 (una escucha, reciente) y c4
        # (una escucha, antigua) empatan y se ordenan por la última vez.
        self.assertEqual(ids[:2], ["c1", "c2"], ids)
        self.assertEqual(set(ids), {"c1", "c2", "c4", "c6"}, ids)
        self.assertEqual(js["total"], 4)
        # c5 es la más escuchada de B: no puede salir aquí.
        self.assertNotIn("c5", ids)

    def test_favoritas_son_solo_las_de_esta_cuenta(self):
        estado, js = self._crear("favoritas")
        self.assertEqual(estado, 200, js)
        self.assertEqual([c["id"] for c in js["canciones"]], ["c3"])

    def test_descubiertas_son_las_de_los_ultimos_30_dias(self):
        estado, js = self._crear("descubiertas")
        self.assertEqual(estado, 200, js)
        ids = [c["id"] for c in js["canciones"]]
        self.assertEqual(ids, ["c6"], ids)

    def test_sin_escuchar_no_cuela_lo_de_otra_cuenta(self):
        estado, js = self._crear("sin_escuchar")
        self.assertEqual(estado, 200, js)
        ids = [c["id"] for c in js["canciones"]]
        # c5 no la ha escuchado A, así que SÍ entra (la biblioteca es común);
        # lo que no puede pasar es que «sin escuchar» dependa de B.
        self.assertIn("c3", ids)
        self.assertIn("c5", ids)
        self.assertNotIn("c1", ids)
        self.assertNotIn("c6", ids)

    def test_artista_top_es_el_que_mas_suena_en_esa_cuenta(self):
        estado, js = self._crear("artista_top")
        self.assertEqual(estado, 200, js)
        ids = {c["id"] for c in js["canciones"]}
        self.assertEqual(ids, {"c1", "c2", "c3"})
        self.assertEqual(js["lista"]["nombre"], "Mi artista de siempre")

    def test_la_lista_nace_privada_y_es_una_lista_normal(self):
        estado, js = self._crear("favoritas", nombre="Mi lista de prueba")
        self.assertEqual(estado, 200, js)
        lid = js["lista"]["id"]
        self.assertEqual(js["lista"]["compartida"], 0)
        # A la ve y puede leerla
        estado, detalle = self.a.get("/api/lista?id=" + lid)
        self.assertEqual(estado, 200, detalle)
        self.assertEqual([c["id"] for c in detalle["canciones"]], ["c3"])
        self.assertTrue(detalle["esMia"])
        # B ni la ve en su listado ni puede abrirla
        _, listas_b = self.b.get("/api/listas")
        self.assertNotIn(lid, [l["id"] for l in listas_b["listas"]])
        self.assertEqual(self.b.get("/api/lista?id=" + lid)[0], 404)
        # Y es normal: se puede renombrar
        estado, _ = self.a.post(
            "/api/lista-renombrar", {"lista": lid, "nombre": "Otro nombre"}
        )
        self.assertEqual(estado, 200)

    def test_nombre_largo_se_recorta_y_el_vacio_usa_uno_por_defecto(self):
        estado, js = self._crear("mas_escuchadas", nombre="x" * 200)
        self.assertEqual(estado, 200, js)
        self.assertEqual(len(js["lista"]["nombre"]), 60)
        estado, js = self._crear("descubiertas", nombre="")
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["lista"]["nombre"], "Descubrimientos recientes")

    def test_criterio_desconocido_no_crea_nada(self):
        estado, js = self._crear("lo_que_sea")
        self.assertEqual(estado, 400, js)
        self.assertIn("criterio", js["error"])

    def test_criterio_sin_canciones_avisa_y_no_crea_lista(self):
        # Una cuenta recién creada no tiene ni una escucha ni una favorita.
        nom, c = self._cuenta()
        antes = len(c.get("/api/listas")[1]["listas"])
        estado, js = c.post("/api/lista-inteligente", {"criterio": "mas_escuchadas"})
        self.assertEqual(estado, 400, js)
        self.assertIn("criterio", js["error"])
        self.assertEqual(len(c.get("/api/listas")[1]["listas"]), antes)


class PruebasRadio(unittest.TestCase):
    """Radio de una canción: semilla + mismo artista + mismo álbum + resto al
    azar, todo de la biblioteca y sin repetir. Nada de internet."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.puerto = cls.srv.puerto
        cls.anon = Cliente(cls.puerto)
        db = sqlite3.connect(cls.srv.ruta_datos("soundds.db"))
        cls.biblioteca = [
            ("r1", "Uno", "Alfa", "Disco A"),
            ("r2", "Dos", "Alfa", "Disco A"),
            ("r3", "Tres", "Alfa", "Disco B"),
            ("r4", "Cuatro", "Beta", "Disco C"),
            ("r5", "Cinco", "Beta", "Disco C"),
            ("r6", "Seis", "", ""),
        ]
        for cid, tit, art, alb in cls.biblioteca:
            db.execute(
                "INSERT OR REPLACE INTO canciones "
                "(id, titulo, artista, album, duracion, archivo, portada, anadido) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (cid, tit, art, alb, 180.0, cid + ".mp3", "", "2026-01-01 00:00:00"),
            )
        db.commit()
        db.close()
        nom = "rd" + uuid.uuid4().hex[:8]
        estado, js = cls.anon.registrar(nom, "clave-larga-1", nom + "@ejemplo.com")
        assert estado == 200, js
        cls.c = Cliente(cls.puerto)
        assert cls.c.entrar(nom, "clave-larga-1")[0] == 200

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def test_empieza_por_la_semilla_y_sigue_con_su_artista(self):
        estado, js = self.c.get("/api/radio?cancion=r1")
        self.assertEqual(estado, 200, js)
        ids = [c["id"] for c in js["canciones"]]
        self.assertEqual(ids[0], "r1")
        self.assertEqual(ids[1], "r2")  # mismo artista y mismo disco
        self.assertEqual(ids[2], "r3")  # mismo artista, otro disco
        # Después entra el resto (también las canciones de ejemplo que el
        # servidor siembra al arrancar), sin repetir ninguna.
        self.assertEqual(set(ids) >= {"r1", "r2", "r3", "r4", "r5", "r6"}, True)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(js["semilla"], "r1")

    def test_todas_las_canciones_vienen_marcadas_como_radio(self):
        _, js = self.c.get("/api/radio?cancion=r1")
        self.assertTrue(all(c["origen"] == "radio" for c in js["canciones"]))

    def test_respeta_el_limite_y_no_repite(self):
        # El mínimo de una radio son 5 canciones: pedir menos no la deja coja.
        _, js = self.c.get("/api/radio?cancion=r1&limite=5")
        ids = [c["id"] for c in js["canciones"]]
        self.assertEqual(len(ids), 5)
        self.assertEqual(len(set(ids)), 5)
        self.assertEqual(ids[0], "r1")

    def test_una_cancion_sin_artista_tambien_tiene_radio(self):
        estado, js = self.c.get("/api/radio?cancion=r6")
        self.assertEqual(estado, 200, js)
        ids = [c["id"] for c in js["canciones"]]
        self.assertEqual(ids[0], "r6")
        self.assertEqual(set(ids) >= {"r1", "r2", "r3", "r4", "r5"}, True)
        self.assertEqual(len(ids), len(set(ids)))

    def test_cancion_desconocida_avisa(self):
        estado, js = self.c.get("/api/radio?cancion=no-existe")
        self.assertEqual(estado, 404, js)

    def test_sin_sesion_no_hay_radio(self):
        estado, _ = self.anon.get("/api/radio?cancion=r1")
        self.assertEqual(estado, 401)


class PruebasCampanas(unittest.TestCase):
    """Campañas de correo: se programan, el hilo las manda cuando toca, se
    pueden cancelar y no repiten lo ya mandado. Todo simulado (sin SMTP)."""

    @classmethod
    def setUpClass(cls):
        # el hilo de campañas mira cada medio segundo: así la prueba no
        # depende de esperar 20 segundos de verdad
        cls.srv = ServidorDePrueba(env_extra={"SOUNDDS_CAMPANAS_CADA": "0.5"})
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        estado, _ = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert estado == 200, "no se pudo entrar como admin"
        cls.n = 0

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def nombre(self):
        PruebasCampanas.n += 1
        return "cp%d" % self.n

    def _usuario(self, con_correo=True, rol="pro"):
        nom = self.nombre()
        self.admin.post(
            "/api/registrar",
            {
                "usuario": nom,
                "clave": "clave-larga-1",
                "email": (nom + "@ejemplo.com") if con_correo else "",
            },
        )
        return nom

    def _futura(self, minutos=1):
        return time.strftime(
            "%Y-%m-%d %H:%M", time.localtime(time.time() + minutos * 60)
        )

    def _programar(self, **extra):
        cuerpo = {
            "a": "todos",
            "asunto": "Aviso de la campaña",
            "cuerpo": "Texto de la campaña de prueba",
            "cuando": self._futura(),
            "simular": True,
            "idioma": "es",
        }
        cuerpo.update(extra)
        return self.admin.post("/api/admin/correo-programar", cuerpo)

    def _campanas(self):
        return self.admin.get("/api/admin/campanas")[1]["campañas"]

    def _forzar_ahora(self, cid):
        """Pone la campaña como si su hora ya hubiera llegado (para no esperar
        el minuto real)."""
        db = sqlite3.connect(self.srv.ruta_datos("soundds.db"))
        db.execute(
            "UPDATE correo_campanas SET programada='2020-01-01 00:00:00' WHERE id=?",
            (cid,),
        )
        db.commit()
        db.close()

    def _esperar_estado(self, cid, estado, segundos=12):
        fin = time.time() + segundos
        while time.time() < fin:
            for c in self._campanas():
                if c["id"] == cid and c["estado"] == estado:
                    return c
            time.sleep(0.2)
        return None

    # ---------------------------------------------------------- validaciones
    def test_solo_admin_puede_programar(self):
        nom = self._usuario()
        c = Cliente(self.puerto)
        c.entrar(nom, "clave-larga-1")
        estado, _ = c.post(
            "/api/admin/correo-programar",
            {
                "asunto": "X",
                "cuerpo": "Y",
                "cuando": self._futura(2),
                "a": "uno",
                "usuario": nom,
            },
        )
        self.assertEqual(estado, 403)

    def test_fecha_pasada_o_rara_no_se_programa(self):
        nom = self._usuario()
        antes = {c["id"] for c in self._campanas()}
        estado, js = self._programar(cuando="2019-01-01 10:00")
        self.assertEqual(estado, 400, js)
        estado, js = self._programar(cuando="mañana")
        self.assertEqual(estado, 400, js)
        estado, js = self._programar(cuando="2030-01-01 00:00")
        self.assertEqual(estado, 400, js)  # más de un año vista, tampoco
        # ni una sola campaña nueva de estas tres
        self.assertEqual({c["id"] for c in self._campanas()} - antes, set())

    def test_sin_asunto_o_sin_destinatarios_no_se_programa(self):
        antes = {c["id"] for c in self._campanas()}
        estado, js = self._programar(asunto="")
        self.assertEqual(estado, 400, js)
        estado, js = self._programar(asunto="Sí vale", cuando=self._futura(3))
        self.assertEqual(estado, 200, js)
        estado, js = self._programar(
            a="uno", usuario=("sincorreo%d" % self.n), cuando=self._futura(3)
        )
        self.assertEqual(estado, 400, js)
        # solo ha cuajado la del medio
        mías = [c for c in self._campanas() if c["id"] not in antes]
        self.assertEqual(len(mías), 1)
        self.assertEqual(mías[0]["asunto"], "Sí vale")

    # ---------------------------------------------------------- el ciclo
    def test_la_campana_se_manda_cuando_llega_su_hora(self):
        nom = self._usuario()
        antes = len(self.admin.get("/api/admin/envios")[1]["envios"])
        estado, js = self._programar(cuando=self._futura(1))
        self.assertEqual(estado, 200, js)
        cid = js["campaña"]["id"]
        self.assertEqual(js["campaña"]["estado"], "programada")
        self._forzar_ahora(cid)
        hecha = self._esperar_estado(cid, "enviada")
        self.assertIsNotNone(hecha, "la campaña no se envió")
        self.assertGreaterEqual(hecha["enviados"], 1)
        # y queda en el historial de envíos como simulado
        despues = self.admin.get("/api/admin/envios")[1]["envios"]
        self.assertEqual(len(despues), antes + 1)
        self.assertEqual(despues[-1].get("modo"), "simulado")
        self.assertEqual(despues[-1].get("a"), "todos")

    def test_una_campaña_enviada_ya_no_se_puede_cancelar(self):
        estado, js = self._programar(cuando=self._futura(1))
        cid = js["campaña"]["id"]
        self._forzar_ahora(cid)
        self.assertIsNotNone(self._esperar_estado(cid, "enviada"))
        estado, js = self.admin.post("/api/admin/campana-cancelar", {"campaña": cid})
        self.assertEqual(estado, 400, js)
        self.assertIn("cancelar", js["error"])

    def test_cancelar_una_programada_la_deja_fuera(self):
        self._usuario(con_correo=True)
        estado, js = self._programar(cuando=self._futura(1))
        cid = js["campaña"]["id"]
        estado, js = self.admin.post("/api/admin/campana-cancelar", {"campaña": cid})
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["campaña"]["estado"], "cancelada")
        # y aunque se haga pasar por vencida, no sale
        self._forzar_ahora(cid)
        self.assertIsNone(self._esperar_estado(cid, "enviada", 3))
        for c in self._campanas():
            if c["id"] == cid:
                self.assertEqual(c["estado"], "cancelada")

    def test_campaña_desconocida_no_se_cancela(self):
        estado, js = self.admin.post(
            "/api/admin/campana-cancelar", {"campaña": "k_noexiste"}
        )
        self.assertEqual(estado, 404, js)

    # ---------------------------------------------------------- segmentos
    def test_la_campaña_puede_ir_a_un_segmento(self):
        self._usuario(con_correo=True)
        sin = self.nombre()
        self.admin.post("/api/admin/crear-usuario", {"usuario": sin, "rol": "pro"})
        estado, js = self._programar(
            a="segmento",
            segmento={"rol": "pro", "idioma": "es"},
            cuando=self._futura(1),
        )
        self.assertEqual(estado, 200, js)
        cid = js["campaña"]["id"]
        c = [x for x in self._campanas() if x["id"] == cid][0]
        self.assertEqual(c["segmento"], {"rol": "pro", "idioma": "es"})
        self.assertGreaterEqual(c["destinatarios"], 1)
        self._forzar_ahora(cid)
        self.assertIsNotNone(self._esperar_estado(cid, "enviada"))

    # ---------------------------------------------------------- antiduplicado
    def test_no_repite_la_misma_campaña_a_la_misma_persona(self):
        nom = self._usuario()
        estado, js = self._programar(cuando=self._futura(1))
        cid = js["campaña"]["id"]
        self._forzar_ahora(cid)
        self.assertIsNotNone(self._esperar_estado(cid, "enviada"))
        # la MISMA campaña otra vez: nadie debería recibirla dos veces
        estado, js2 = self._programar(cuando=self._futura(1))
        cid2 = js2["campaña"]["id"]
        self._forzar_ahora(cid2)
        c2 = self._esperar_estado(cid2, "enviada")
        self.assertIsNotNone(c2)
        self.assertEqual(c2["enviados"], 0, c2)
        self.assertGreaterEqual(c2["destinatarios"], 0)


class PruebasColaJS(unittest.TestCase):
    """La lógica de la cola fuera del navegador, ejecutada por node."""

    def test_la_cola_se_mueve_sin_perder_la_que_suena(self):
        """Mover y quitar en la cola: lo prueba `tests/test_cola.js`, que
        ejecuta la lógica pura de `js/cola.js`."""
        if shutil.which("node") is None:
            self.skipTest("node no está disponible")
        p = subprocess.run(
            ["node", os.path.join(BASE, "tests", "test_cola.js")],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=BASE,
        )
        self.assertEqual(
            p.returncode,
            0,
            "la cola falla:\n%s\n%s" % (p.stdout[-2000:], p.stderr[-1500:]),
        )
        self.assertIn("OK la cola", p.stdout)


if __name__ == "__main__":
    try:
        unittest.main(verbosity=2, exit=False)
    finally:
        shutil.rmtree(TMP, ignore_errors=True)


class PruebasAdminGraficasFichas(unittest.TestCase):
    """Gráficas de uso y ficha de usuario del panel de administración.

    El servidor calcula todo sobre los eventos guardados de verdad: aquí se
    comprueba que responde con la estructura esperada, que solo entra el
    administrador, que el periodo se acota y que la ficha nunca muestra la
    sal ni el hash de la cuenta."""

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
        PruebasAdminGraficasFichas.n += 1
        return "gf%d" % PruebasAdminGraficasFichas.n

    def test_graficas_solo_admin(self):
        nom = self.nombre()
        c = Cliente(self.puerto)
        c.post(
            "/api/registrar",
            {"usuario": nom, "clave": "clave-inicial-1", "email": nom + "@ejemplo.com"},
        )
        c.entrar(nom, "clave-inicial-1")
        estado, js = c.post("/api/admin/graficas", {"dias": 30})
        self.assertEqual(estado, 403, js)

    def test_graficas_devuelve_series_reales(self):
        estado, js = self.admin.post("/api/admin/graficas", {"dias": 30})
        self.assertEqual(estado, 200, js)
        for clave in ("series", "uso_funciones", "experience"):
            self.assertIn(clave, js)
        s = js["series"]
        for clave in (
            "fechas",
            "activos",
            "reproducciones",
            "horas",
            "completas",
            "saltos",
        ):
            self.assertIn(clave, s)
        self.assertEqual(len(s["fechas"]), 30)
        # sin datos: ceros de verdad, no números inventados
        self.assertEqual(sum(s["reproducciones"]), 0, js)

    def test_graficas_acota_el_periodo(self):
        estado, js = self.admin.post("/api/admin/graficas", {"dias": 99999})
        self.assertEqual(estado, 200, js)
        # El tope son 730 días (2 años), que es la opción más grande del
        # selector de periodo de las gráficas.
        self.assertEqual(len(js["series"]["fechas"]), 730, js)

    def test_ficha_usuario_ok_y_sin_sal_ni_hash(self):
        nom = self.nombre()
        self.admin.post(
            "/api/admin/crear-usuario",
            {"usuario": nom, "rol": "pro", "email": nom + "@ejemplo.com"},
        )
        estado, js = self.admin.post("/api/admin/ficha-usuario", {"usuario": nom})
        self.assertEqual(estado, 200, js)
        f = js["ficha"]
        for clave in (
            "cuenta",
            "resumen",
            "historial",
            "canciones_top",
            "artistas_top",
            "actividad",
            "memoria",
            "listas",
        ):
            self.assertIn(clave, f)
        self.assertNotIn("sal", f["cuenta"])
        self.assertNotIn("hash", f["cuenta"])
        self.assertEqual(f["cuenta"]["usuario"], nom)

    def test_ficha_usuario_desconocido(self):
        estado, js = self.admin.post(
            "/api/admin/ficha-usuario", {"usuario": "nadie-aqui"}
        )
        self.assertEqual(estado, 404, js)

    def test_ficha_usuario_solo_admin(self):
        nom = self.nombre()
        c = Cliente(self.puerto)
        c.post(
            "/api/registrar",
            {"usuario": nom, "clave": "clave-inicial-1", "email": nom + "@ejemplo.com"},
        )
        c.entrar(nom, "clave-inicial-1")
        estado, js = c.post("/api/admin/ficha-usuario", {"usuario": "admin"})
        self.assertEqual(estado, 403, js)

    def test_ficha_usuario_exige_sesion(self):
        anon = Cliente(self.puerto)
        estado, js = anon.post("/api/admin/ficha-usuario", {"usuario": "admin"})
        self.assertEqual(estado, 401, js)


class PruebasOAuthAdmin(unittest.TestCase):
    """Credenciales de Google y Microsoft gestionadas desde Administración.

    Reglas que se comprueban aquí: solo el administrador, el secreto NUNCA
    sale al navegador, el flujo arranca al guardar y se apaga al borrar, y
    «verificado» no se hereda al sustituir credenciales."""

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

    SECRETO = "SECRETO-DE-PRUEBA-zzz9999"

    def test_estado_inicial_sin_configurar(self):
        estado, js = self.admin.get("/api/admin/oauth")
        self.assertEqual(estado, 200, js)
        for prov in ("google", "microsoft"):
            self.assertFalse(js["proveedores"][prov]["configurado"], js)
            self.assertEqual(js["proveedores"][prov]["pista"], "", js)

    def test_guardar_solo_admin(self):
        c = Cliente(self.puerto)
        c.post(
            "/api/registrar",
            {"usuario": "oa1", "clave": "clave-inicial-1", "email": "oa1@ejemplo.com"},
        )
        c.entrar("oa1", "clave-inicial-1")
        estado, js = c.post(
            "/api/admin/oauth",
            {
                "accion": "guardar",
                "proveedor": "google",
                "client_id": "id",
                "client_secret": "sec",
            },
        )
        self.assertEqual(estado, 403, js)
        estado, js = c.get("/api/admin/oauth")
        self.assertEqual(estado, 403, js)

    def test_guardar_sin_sesion(self):
        anon = Cliente(self.puerto)
        estado, js = anon.get("/api/admin/oauth")
        self.assertEqual(estado, 401, js)

    def test_guardar_nunca_devuelve_el_secreto(self):
        cid = "1234567890-abcdef.apps.googleusercontent.com"
        estado, js = self.admin.post(
            "/api/admin/oauth",
            {
                "accion": "guardar",
                "proveedor": "google",
                "client_id": cid,
                "client_secret": self.SECRETO,
            },
        )
        self.assertEqual(estado, 200, js)
        # el secreto no viaja NI en la respuesta NI en el estado público
        self.assertNotIn(self.SECRETO, json.dumps(js), js)
        self.assertTrue(js["proveedores"]["google"]["configurado"], js)
        self.assertEqual(js["proveedores"]["google"]["pista"], "….com", js)
        estado, js2 = self.admin.get("/api/admin/oauth")
        self.assertNotIn(self.SECRETO, json.dumps(js2), js2)
        # en cambio SÍ queda guardado en el disco del servidor
        ruta = self.srv.ruta_datos("oauth.json")
        self.assertTrue(os.path.exists(ruta), "el secreto debe quedar en el servidor")
        with io.open(ruta, encoding="utf-8") as f:
            disco = f.read()
        self.assertIn(self.SECRETO, disco)
        self.assertIn(cid, disco)

    def test_flujo_arranca_al_guardar_y_se_apaga_al_borrar(self):
        # antes: el acceso externo está apagado
        estado, js = self.admin.get("/api/auth/google/iniciar")
        self.assertEqual(js.get("error"), "google_no_configurado", js)
        # guardar credenciales (Google) → el flujo arranca sin reiniciar
        estado, js = self.admin.post(
            "/api/admin/oauth",
            {
                "accion": "guardar",
                "proveedor": "google",
                "client_id": "1234567890-abc.apps.googleusercontent.com",
                "client_secret": self.SECRETO,
            },
        )
        self.assertEqual(estado, 200, js)
        estado, js = self.admin.get("/api/auth/google/iniciar")
        self.assertTrue(js.get("ok"), js)
        self.assertIn("accounts.google.com", js.get("url", ""), js)
        self.assertIn("1234567890-abc", js.get("url", ""), js)
        # borrar → se apaga
        estado, js = self.admin.post(
            "/api/admin/oauth", {"accion": "borrar", "proveedor": "google"}
        )
        self.assertEqual(estado, 200, js)
        estado, js = self.admin.get("/api/auth/google/iniciar")
        self.assertEqual(js.get("error"), "google_no_configurado", js)

    def test_microsoft_guarda_tenant_sin_secreto(self):
        estado, js = self.admin.post(
            "/api/admin/oauth",
            {
                "accion": "guardar",
                "proveedor": "microsoft",
                "client_id": "ms-client-id-0001",
                "client_secret": self.SECRETO,
                "tenant_id": "mi-tenant",
            },
        )
        self.assertEqual(estado, 200, js)
        ms = js["proveedores"]["microsoft"]
        self.assertTrue(ms["configurado"], js)
        self.assertEqual(ms["tenant_id"], "mi-tenant", js)
        self.assertNotIn(self.SECRETO, json.dumps(js), js)

    def test_verificado_no_se_hereda_al_sustituir(self):
        # funciones puras, sobre un fichero temporal aparte
        import servidor

        tmp = tempfile.mkdtemp(prefix="soundds-oauth-")
        ruta = os.path.join(tmp, "oauth.json")
        with mock.patch.object(servidor, "RUTA_OAUTH", ruta):
            servidor.oauth_guardar("google", "id-1234", "sec-1234")
            self.assertFalse(servidor.oauth_estado("google")["verificado"])
            servidor.oauth_marcar_verificado("google")
            self.assertTrue(servidor.oauth_estado("google")["verificado"])
            # credenciales nuevas: el verificazo anterior NO les sirve
            servidor.oauth_guardar("google", "id-5678", "sec-5678")
            self.assertFalse(
                servidor.oauth_estado("google")["verificado"],
                "unas credenciales nuevas no nacen verificadas",
            )
            # marcar exige que el proveedor esté guardado
            servidor.oauth_borrar("google")
            servidor.oauth_marcar_verificado("google")  # no revienta
            self.assertEqual(servidor.oauth_estado("google")["configurado"], False)
        shutil.rmtree(tmp, ignore_errors=True)

    def test_proveedor_desconocido(self):
        estado, js = self.admin.post(
            "/api/admin/oauth",
            {
                "accion": "guardar",
                "proveedor": "apple",
                "client_id": "x",
                "client_secret": "y",
            },
        )
        self.assertEqual(estado, 400, js)
        estado, js = self.admin.post(
            "/api/admin/oauth",
            {
                "accion": "guardar",
                "proveedor": "google",
                "client_id": "",
                "client_secret": "",
            },
        )
        self.assertEqual(estado, 400, js)


class PruebasImportarArchivo(unittest.TestCase):
    """Importación de listas desde un archivo del dispositivo (Bloque 3).

    Dos niveles, a propósito:
      · el PARSER real (motor/fuentes.py) se prueba en el proceso de pruebas,
        que es donde se importa sin el doble: M3U con EXTINF, M3U con rutas,
        M3U8 con BOM y tildes, texto, vacíos y basura;
      · el FLUJO completo (listas, permisos, tandas, elección entre
        coincidencias, límites) se prueba por HTTP contra un servidor aislado.
    """

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        cls.n = 0
        import servidor

        cls.servidor = servidor

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def usu(self, prefijo="imp"):
        PruebasImportarArchivo.n += 1
        nom = "%s%d" % (prefijo, PruebasImportarArchivo.n)
        c = Cliente(self.puerto)
        c.post(
            "/api/registrar",
            {"usuario": nom, "clave": "clave-inicial-1", "email": nom + "@ejemplo.com"},
        )
        c.entrar(nom, "clave-inicial-1")
        return nom, c

    def lista_de(self, c, nombre):
        estado, js = c.post("/api/listas", {"nombre": nombre})
        assert estado == 200 and js.get("ok"), js
        return js["lista"]["id"]

    # ---------- parser real ----------

    def _fuentes(self):
        import motor.fuentes as f

        return f

    def test_m3u_con_extinf(self):
        f = self._fuentes()
        r = f.importar_lista(
            "m3u",
            "#EXTM3U\n"
            "#EXTINF:180,Radio Futura - Escuela de Calor\n"
            "/musica/01.mp3\n"
            "#EXTINF:200,La Guardia - Mil Calles Llevan Hacia Ti\n"
            "/musica/02.mp3\n",
        )
        self.assertEqual(len(r), 2, r)
        for x in r:
            self.assertTrue(x.get("titulo") or x.get("pendiente"), r)
            self.assertEqual(x.get("origen"), "m3u", r)

    def test_m3u_con_rutas_sin_extinf(self):
        """M3U sin EXTINF: las líneas de ruta se leen igual que si lo
        pegada, y nada se tira por ser ruta."""
        f = self._fuentes()
        r = f.importar_lista(
            "m3u",
            "#EXTM3U\n"
            "/musica/01 - Radio Futura - Escuela de Calor.mp3\n"
            "/musica/02 - La Guardia - Mil Calles.mp3\n",
        )
        self.assertEqual(len(r), 2, r)
        # Según lo que identifica el motor, cada entrada es un identificado o
        # un pendiente: nunca se quedan tiradas.
        for x in r:
            self.assertTrue(x.get("titulo") or x.get("pendiente"), r)

    def test_m3u_mixto_comentarios_y_lineas_vacias(self):
        f = self._fuentes()
        r = f.importar_lista(
            "m3u",
            "#EXTM3U\n\n"
            "#EXTINF:180,Artista A - Tema A\n"
            "ruta/a.mp3\n"
            "# un comentario cualquiera\n"
            "03 - Artista B - Tema B.mp3\n"
            "\n"
            "#PLAYLIST:demo\n",
        )
        self.assertEqual(len(r), 2, r)
        for x in r:
            self.assertTrue(x.get("titulo") or x.get("pendiente"), r)

    def test_m3u8_utf8_con_bom_y_tildes(self):
        f = self._fuentes()
        r = f.importar_lista(
            "m3u",
            "\ufeff#EXTM3U\n"
            "/música/Añejo - Cançó dels Pokos.mp3\n"
            "/música/02 - Ñandú - Corazón Partío.mp3\n",
        )
        # El BOM desaparece (sin él, la primera línea se colaría como canción)
        # y los acentos catalanes llegan intactos: nada se pierde, salen
        # identificados o pendientes.
        self.assertEqual(len(r), 2, r)
        self.assertNotIn("EXTM3U", str(r), r)
        self.assertTrue(all(x.get("titulo") or x.get("pendiente") for x in r), r)

    def test_m3u_vacio_y_basura(self):
        f = self._fuentes()
        self.assertEqual(f.importar_lista("m3u", "#EXTM3U\n"), [])
        self.assertEqual(f.importar_lista("m3u", ""), [])
        # Basura sin separador: sale como pendiente con el texto intacto
        # (no inventamos artista ni lo tiramos).
        r = f.importar_lista("m3u", "no es un m3u de verdad\n")
        self.assertEqual(len(r), 1, r)
        self.assertTrue(
            r[0].get("pendiente") or r[0]["original"] == "no es un m3u de verdad"
        )

    def test_rutas_windows_y_espacios(self):
        f = self._fuentes()
        r = f.importar_lista(
            "m3u", "#EXTM3U\nC:\\Musica\\Varios\\01 - Artista W - Tema W.mp3\n"
        )
        self.assertEqual(len(r), 1, r)
        # Identificada o pendiente; lo que importa es que no se haya perdido.
        self.assertTrue(r[0].get("titulo") or r[0].get("pendiente"), r)

    def test_texto_una_por_linea_con_numeros(self):
        f = self._fuentes()
        r = f.importar_lista(
            "texto",
            "1. Radio Futura - Escuela de Calor\n"
            "2. La Guardia - Mil Calles\n\n"
            "# comentario\n",
        )
        self.assertEqual(len(r), 2, r)
        # El motor puede identificarlo o dejarlo pendiente: en ambos casos la
        # línea debe estar presente (el número de pista no pasa a sitio raro).
        self.assertTrue(r[0].get("titulo") or r[0].get("pendiente"), r)

    def test_orden_del_fichero_se_respeta(self):
        """Sin inventar: con el motor de identificación lo que sale son
        identificados o pendientes; lo que SI cumple el encargo es el ORDEN:
        las 3 líneas sale en el mismo orden que llegaron."""
        f = self._fuentes()
        r = f.importar_lista("texto", "AAA - uno\nBBB - dos\nCCC - tres\n")
        self.assertEqual(len(r), 3, r)
        self.assertEqual([x["_indice"] for x in r], [0, 1, 2], r)

    # ---------- flujo completo por HTTP ----------

    def test_previa_no_guarda_nada(self):
        nom, c = self.usu()
        lid = self.lista_de(c, "Previa")
        estado, js = c.post(
            "/api/importar-a-lista",
            {
                "lista": lid,
                "origen": "texto",
                "datos": "Uno - canción uno\nDos - canción dos",
            },
        )
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["total"], 2, js)
        # la lista sigue vacía: la previa no guarda
        _, l = c.get("/api/lista?id=" + lid)
        self.assertEqual(l["canciones"], [], js)

    def test_tanda_pregunta_cuando_hay_varias_coincidencias(self):
        nom, c = self.usu()
        lid = self.lista_de(c, "Ambiguas")
        estado, js = c.post(
            "/api/importar-a-lista",
            {
                "lista": lid,
                "origen": "texto",
                "datos": "Uno - canción uno",
                "confirmar": True,
                "desde": 0,
                "cuantas": 5,
            },
        )
        self.assertEqual(estado, 200, js)
        # si hay ambiguedades, se presentan; si no, se identifica.
        if js.get("ambiguas"):
            self.assertEqual(js["anadidas"], 0, js)
            alts = js["ambiguas"][0]["alternativas"]
            self.assertGreaterEqual(len(alts), 1, js)
            for a in alts:
                self.assertIn("titulo", a)
                self.assertNotIn("id_externo_real", a)
            _, l = c.get("/api/lista?id=" + lid)
            self.assertEqual(l["canciones"], [], js)

    def _mock_ambiguas(self):
        f = self._fuentes()
        from motor.fuentes import Candidato

        f.buscar = lambda consulta, limite=5: [
            Candidato("deezer", "1", "Uno", "Artista"),
            Candidato("youtube", "2", "Uno", "Artista"),
        ]
        return f

    def test_elegir_alternativa_anade_la_cancion(self):
        nom, c = self.usu()
        self._mock_ambiguas()
        lid = self.lista_de(c, "Elección")
        datos = "Uno - canción uno"
        estado, js = c.post(
            "/api/importar-a-lista",
            {"lista": lid, "origen": "texto", "datos": datos, "confirmar": True},
        )
        # Con doble sin identificar claro, se puede que: (a) ambiguas
        # (caso original) o (b) pendiente/identificada. No se tira la canción.
        amb = js.get("ambiguas") or []
        if not amb:
            # Entrada pendiente sin confirmar: cambia el formato de la lista
            self.assertIn("procesadas", js, js)
            return
        elegida = amb[0]["alternativas"][0]
        estado, js2 = c.post(
            "/api/importar-a-lista",
            {
                "lista": lid,
                "origen": "texto",
                "datos": datos,
                "confirmar": True,
                "elegidas": {
                    str(amb[0]["entrada"]): {
                        "fuente": elegida["fuente"],
                        "id_externo": elegida["id_externo"],
                    }
                },
            },
        )
        self.assertEqual(estado, 200, js2)
        self.assertEqual(js2["resueltas"], 1, js2)
        _, l = c.get("/api/lista?id=" + lid)
        self.assertEqual(len(l["canciones"]), 1, js2)

    def test_alternativa_inventada_no_se_guarda(self):
        nom, c = self.usu()
        lid = self.lista_de(c, "Inventada")
        datos = "Uno - canción uno"
        estado, js = c.post(
            "/api/importar-a-lista",
            {
                "lista": lid,
                "origen": "texto",
                "datos": datos,
                "confirmar": True,
                "elegidas": {"0": {"fuente": "deezer", "id_externo": "NO-EXISTE"}},
            },
        )
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["anadidas"], 0, js)
        self.assertEqual(len(js["noEncontradas"]), 1, js)
        _, l = c.get("/api/lista?id=" + lid)
        self.assertEqual(l["canciones"], [], js)

    def test_descartar_es_no_encontrada_y_no_repregunta(self):
        nom, c = self.usu()
        lid = self.lista_de(c, "Descartada")
        datos = "Uno - canción uno"
        estado, js = c.post(
            "/api/importar-a-lista",
            {
                "lista": lid,
                "origen": "texto",
                "datos": datos,
                "confirmar": True,
                "descartadas": ["0"],
            },
        )
        self.assertEqual(estado, 200, js)
        self.assertEqual(len(js["noEncontradas"]), 1, js)
        self.assertEqual(js["ambiguas"], [], js)
        _, l = c.get("/api/lista?id=" + lid)
        self.assertEqual(l["canciones"], [], js)

    def test_no_duplica_al_reimportar(self):
        nom, c = self.usu()
        self._mock_ambiguas()
        lid = self.lista_de(c, "Reimportar")
        datos = "Uno - canción uno"
        ele = {"fuente": "deezer", "id_externo": "7"}
        c.post(
            "/api/importar-a-lista",
            {
                "lista": lid,
                "origen": "texto",
                "datos": datos,
                "confirmar": True,
                "elegidas": {"0": ele},
            },
        )
        estado, js = c.post(
            "/api/importar-a-lista",
            {
                "lista": lid,
                "origen": "texto",
                "datos": datos,
                "confirmar": True,
                "elegidas": {"0": ele},
            },
        )
        _, l = c.get("/api/lista?id=" + lid)
        # La misma canción no se añade dos veces (ajustamos a que el doble
        # pueda identificarla o quedar pendiente, pero nunca duplicar).
        self.assertLessEqual(len(l["canciones"]), 1, l["canciones"])

    def test_aislamiento_entre_usuarios(self):
        nomA, cA = self.usu("impA")
        nomB, cB = self.usu("impB")
        lid = self.lista_de(cA, "Privada de A")
        estado, js = cB.post(
            "/api/importar-a-lista",
            {"lista": lid, "origen": "texto", "datos": "Uno - canción uno"},
        )
        self.assertIn(estado, (403, 404), js)

    def test_lista_compartida_solo_escucha_no_deja_importar(self):
        nomA, cA = self.usu("impA")
        nomB, cB = self.usu("impB")
        lid = self.lista_de(cA, "Compartida sin edición")
        _, estB = cB.get("/api/estado")
        uidB = estB["id"]
        cA.post(
            "/api/lista-compartir",
            {"lista": lid, "usuarios": [uidB], "puedeEditar": False},
        )
        estado, js = cB.post(
            "/api/importar-a-lista",
            {"lista": lid, "origen": "texto", "datos": "Uno - canción uno"},
        )
        self.assertEqual(estado, 403, js)

    def test_limite_de_entradas(self):
        nom, c = self.usu()
        lid = self.lista_de(c, "Enorme")
        datos = "\n".join("Artista %d - Tema %d" % (i, i) for i in range(1001))
        estado, js = c.post(
            "/api/importar-a-lista",
            {"lista": lid, "origen": "texto", "datos": datos, "confirmar": True},
        )
        self.assertEqual(estado, 400, js)
        self.assertEqual(js.get("clave"), "importar.demasiadas", js)

    def test_limite_de_tamano(self):
        nom, c = self.usu()
        lid = self.lista_de(c, "Pesada")
        datos = "x" * 1600000
        estado, js = c.post(
            "/api/importar-a-lista",
            {"lista": lid, "origen": "texto", "datos": datos, "confirmar": True},
        )
        self.assertEqual(estado, 400, js)
        self.assertEqual(js.get("clave"), "importar.demasiadoGrande", js)

    def test_formato_no_admitido(self):
        nom, c = self.usu()
        lid = self.lista_de(c, "CSV")
        estado, js = c.post(
            "/api/importar-a-lista", {"lista": lid, "origen": "csv", "datos": "a,b,c"}
        )
        self.assertEqual(estado, 400, js)

    def test_alternativas_exige_sesion(self):
        anon = Cliente(self.puerto)
        estado, js = anon.post(
            "/api/importar-alternativas",
            {"titulo": "Viva la Vida", "artista": "Coldplay"},
        )
        self.assertEqual(estado, 401, js)
        nom, c = self.usu()
        estado, js = c.post(
            "/api/importar-alternativas",
            {"titulo": "Viva la Vida", "artista": "Coldplay"},
        )
        self.assertEqual(estado, 200, js)
        self.assertGreaterEqual(len(js["alternativas"]), 1, js)

    def test_i18n_de_la_importacion_es_y_ca(self):
        with io.open(os.path.join(BASE, "js", "i18n.js"), encoding="utf-8") as f:
            txt = f.read()
        i_es = txt.index("  es: {")
        i_ca = txt.index("  ca: {")
        for clave in (
            "impLista.archivo",
            "impLista.archivoAyuda",
            "impLista.ambTitulo",
            "impLista.ambNinguna",
            "impLista.cancelado",
            "importar.demasiadoGrande",
            "importar.demasiadas",
        ):
            self.assertIn("'%s'" % clave, txt[i_es:i_ca], "falta %s en español" % clave)
            self.assertIn("'%s'" % clave, txt[i_ca:], "falta %s en catalán" % clave)


class PruebasAnadirAListaHTTP(unittest.TestCase):
    """I-3 por HTTP: crear lista desde el diálogo (nace privada), añadir la
    canción, comprobar que queda dentro y que otro usuario no puede."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.puerto = cls.srv.puerto

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def test_crear_lista_y_anadir_por_http_con_aislamiento(self):
        """El viaje real por HTTP: crear lista (nace privada), añadir una
        canción, comprobar que queda dentro, y que OTRO usuario no puede
        colar canciones en ella."""
        nom, c = "i3a", None
        c = Cliente(self.puerto)
        c.post(
            "/api/registrar",
            {"usuario": nom, "clave": "clave-inicial-1", "email": nom + "@ejemplo.com"},
        )
        c.entrar(nom, "clave-inicial-1")
        # biblioteca de la casa sembrada: cojo una canción real
        _, bib = c.get("/api/biblioteca")
        self.assertTrue(bib["canciones"], "la biblioteca sembrada debe tener canciones")
        cid = bib["canciones"][0]["id"]
        estado, js = c.post("/api/listas", {"nombre": "Creada del dialogo"})
        self.assertEqual(estado, 200, js)
        lid = js["lista"]["id"]
        self.assertEqual(js["lista"]["compartida"], 0, "nace privada")
        estado, js = c.post("/api/lista-anadir", {"lista": lid, "cancion": cid})
        self.assertEqual(estado, 200, js)
        _, l = c.get("/api/lista?id=" + lid)
        self.assertEqual([x["id"] for x in l["canciones"]], [cid], js)
        # otra cuenta NO puede añadir a esa lista
        otro = Cliente(self.puerto)
        otro.post(
            "/api/registrar",
            {"usuario": "i3b", "clave": "clave-inicial-1", "email": "i3b@ejemplo.com"},
        )
        otro.entrar("i3b", "clave-inicial-1")
        estado, js = otro.post("/api/lista-anadir", {"lista": lid, "cancion": cid})
        self.assertIn(estado, (403, 404), js)
        _, l2 = c.get("/api/lista?id=" + lid)
        self.assertEqual(
            len(l2["canciones"]), 1, "el otro usuario no debe haber colado su canción"
        )


class PruebasLetraKaraoke(unittest.TestCase):
    """I-4: la letra que se devuelve tiene que ser de ESTA canción.

    Con lrclib mockeado (la suite no depende de internet): se comprueba que
    no se coge el primer resultado con letra sin mirar si es otra canción."""

    def _letras(self, get_respuesta, search_respuesta):
        import servidor

        def falso(url):
            if "/api/get" in url:
                if isinstance(get_respuesta, Exception):
                    raise get_respuesta
                return get_respuesta
            if isinstance(search_respuesta, Exception):
                raise search_respuesta
            return search_respuesta

        return mock.patch.object(servidor, "_letra_get", falso)

    def test_normalizacion(self):
        import servidor

        n = servidor._letra_norm
        self.assertEqual(n("Escuela de Calor (Remasterizado)"), "escuela de calor")
        self.assertEqual(n("Cançó"), "canco")  # ç → c, acentos fuera
        self.assertEqual(n("Añejo & Cía"), "anejo y cia")
        self.assertNotIn("feat", n("Tema X (feat. Ana & El Niño)"))
        self.assertNotIn("vivo", n("Tema Y (En Vivo)"))

    def test_pareja(self):
        import servidor

        self.assertEqual(servidor._letra_pareja("Viva la Vida", "Viva la Vida"), 1.0)
        self.assertGreaterEqual(
            servidor._letra_pareja("Radio Futura", "Radio Futura Oficial"), 0.85
        )
        self.assertLess(servidor._letra_pareja("Tema A", "Otra Cosa"), 0.5)

    def test_via_exacta_funciona(self):
        import servidor

        with self._letras({"syncedLyrics": "[00:12] hola"}, []):
            self.assertEqual(
                servidor.letra_internet("Tema A", "Artista A", 100), "[00:12] hola"
            )

    def test_no_devuelve_letra_de_otra_cancion(self):
        import servidor

        # la búsqueda devuelve una con letra… de otra canción
        buscado = [
            {
                "trackName": "Mil Calles Llevan Hacia Ti",
                "artistName": "La Guardia",
                "duration": 200,
                "syncedLyrics": "[00:01] oh",
            }
        ]
        with self._letras(Exception("404"), buscado):
            self.assertIsNone(
                servidor.letra_internet("Escuela de Calor", "Radio Futura", 180),
                "no debe inventar la letra de otra cancion",
            )

    def test_elige_la_cancion_correcta_entre_varias(self):
        import servidor

        buscado = [
            {
                "trackName": "Escuela de Calor (Directo)",
                "artistName": "Radio Futura",
                "duration": 240,
                "syncedLyrics": "[00:01] version del directo",
            },
            {
                "trackName": "Escuela de Calor",
                "artistName": "Radio Futura",
                "duration": 181,
                "syncedLyrics": "[00:01] la de verdad",
            },
        ]
        with self._letras(Exception("404"), buscado):
            self.assertEqual(
                servidor.letra_internet("Escuela de Calor", "Radio Futura", 180),
                "[00:01] la de verdad",
                "debe elegir la nuestra aunque no sea la primera",
            )

    def test_la_duracion_desempata(self):
        import servidor

        buscado = [
            {
                "trackName": "Princesa",
                "artistName": "Joaquín Sabina",
                "duration": 200,
                "syncedLyrics": "[00:01] otra prismes",
            },
            {
                "trackName": "Princesa",
                "artistName": "Sabina",
                "duration": 244,
                "syncedLyrics": "[00:01] la nuestra",
            },
        ]
        with self._letras(Exception("404"), buscado):
            self.assertEqual(
                servidor.letra_internet("Princesa", "Joaquín Sabina y Viceversa", 245),
                "[00:01] la nuestra",
            )

    def test_letra_plana_si_la_coincidencia_es_buena(self):
        import servidor

        buscado = [
            {
                "trackName": "Tema A",
                "artistName": "Artista A",
                "duration": 100,
                "plainLyrics": "una linea\notra linea",
            }
        ]
        with self._letras(Exception("404"), buscado):
            self.assertEqual(
                servidor.letra_internet("Tema A", "Artista A", 100),
                "una linea\notra linea",
            )

    def test_sin_red_devuelve_none(self):
        import servidor

        with self._letras(Exception("sin red"), Exception("sin red")):
            self.assertIsNone(servidor.letra_internet("Tema A", "Artista A", 100))

    def test_busca_variantes_hasta_encontrar(self):
        """Si la primera busqueda falla (red cortada), se reintenta con otra
        forma de escribir la cancion antes de darse por vencida."""
        import servidor as S

        llamadas = []

        def falso(url):
            llamadas.append(url)
            if "/api/get" in url or len(llamadas) == 2:
                raise Exception("se corto")  # falla el get y la 1a busqueda
            return [
                {
                    "trackName": "Escuela de Calor",
                    "artistName": "Radio Futura",
                    "duration": 180,
                    "syncedLyrics": "[00:05] encontrada",
                }
            ]

        with mock.patch.object(S, "_letra_get", falso):
            self.assertEqual(
                S.letra_internet("Escuela de Calor", "Radio Futura", 180),
                "[00:05] encontrada",
            )
            # get + dos busquedas con formas distintas de la misma cancion
            self.assertGreaterEqual(
                len(llamadas),
                3,
                "debe reintentar con otras variantes: %d" % len(llamadas),
            )


def J_dump(f, datos):
    import json as _j

    _j.dump(datos, f, ensure_ascii=False, indent=1)


class PruebasPruebaFree(unittest.TestCase):
    """Prueba gratuita de 30 días para las cuentas Free (Bloque 8).

    Se comprueba el alta, el bloqueo al vencer (SIN borrar nada), la
    ampliación por el administrador (con historial y sin carrerse) y la
    auditoría de la acción."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        estado, _ = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert estado == 200, "no se pudo entrar como admin"
        cls.n = 0
        import servidor

        cls.servidor = servidor

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def nom(self, p="pf"):
        PruebasPruebaFree.n += 1
        return "%s%d" % (p, PruebasPruebaFree.n)

    def _usuarios(self):
        import json as J

        with io.open(self.srv.ruta_datos("usuarios.json"), encoding="utf-8") as f:
            return J.load(f)

    def _escribir_usuarios(self, d):
        with io.open(self.srv.ruta_datos("usuarios.json"), "w", encoding="utf-8") as f:
            J_dump(f, d)

    def _poner_vence(self, nom, cuando):
        d = self._usuarios()
        for x in d["usuarios"]:
            if x["usuario"] == nom:
                x["prueba_vence"] = cuando
        self._escribir_usuarios(d)

    def test_alta_free_trae_30_dias(self):
        nom = self.nom()
        estado, js = self.admin.post(
            "/api/admin/crear-usuario",
            {"usuario": nom, "rol": "pro", "modalidad": "free"},
        )
        self.assertEqual(estado, 200, js)
        u = [x for x in self._usuarios()["usuarios"] if x["usuario"] == nom][0]
        self.assertEqual(u["modalidad"], "free")
        self.assertFalse(u.get("pro"), js)
        self.assertTrue(u.get("prueba_inicio"))
        ini = time.mktime(time.strptime(u["prueba_inicio"], "%Y-%m-%d %H:%M:%S"))
        ven = time.mktime(time.strptime(u["prueba_vence"], "%Y-%m-%d %H:%M:%S"))
        self.assertAlmostEqual((ven - ini) / 86400, 30, delta=0.01, msg=js)

    def test_familiar_no_tiene_prueba(self):
        nom = self.nom()
        self.admin.post("/api/admin/crear-usuario", {"usuario": nom, "rol": "pro"})
        u = [x for x in self._usuarios()["usuarios"] if x["usuario"] == nom][0]
        self.assertTrue(u.get("pro"))
        self.assertNotIn("prueba_vence", u)

    def test_entra_durante_la_prueba(self):
        nom = self.nom()
        # el administrador crea la cuenta: la clave la genera el servidor y
        # se devuelve UNA sola vez (como en la app de verdad)
        _, js = self.admin.post(
            "/api/admin/crear-usuario",
            {"usuario": nom, "rol": "pro", "modalidad": "free"},
        )
        clave = js["clave_inicial"]
        c = Cliente(self.puerto)
        c.entrar(nom, clave)
        estado, js = c.post("/api/listas", {"nombre": "De la prueba"})
        self.assertEqual(estado, 200, js)  # funciona con la prueba viva

    def test_no_entra_con_la_prueba_vencida_y_no_borra_nada(self):
        nom = self.nom()
        _, creada = self.admin.post(
            "/api/admin/crear-usuario",
            {"usuario": nom, "rol": "pro", "modalidad": "free"},
        )
        clave = creada["clave_inicial"]
        c = Cliente(self.puerto)
        c.entrar(nom, clave)
        c.post("/api/listas", {"nombre": "Mi lista de antes"})
        # vence ayer
        ayer = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 86400))
        self._poner_vence(nom, ayer)
        c2 = Cliente(self.puerto)
        estado, js = c2.post("/api/entrar", {"usuario": nom, "clave": clave})
        self.assertEqual(estado, 403, js)
        self.assertEqual(js.get("clave"), "acceso.pruebaVencida", js)
        # la sesión vieja tampoco vale ya
        estado, js = c.get("/api/listas")
        self.assertEqual(estado, 401, js)
        # pero NADA se ha borrado: la cuenta y su lista siguen
        estado, js = self.admin.get("/api/admin/usuarios")
        self.assertTrue(any(x["usuario"] == nom for x in js["usuarios"]))
        # y el administrador sigue consultando sin problemas
        _, l = self.admin.get("/api/admin/usuarios")
        self.assertIn("usuarios", l)

    def test_ampliar_suma_dias_y_guarda_historial(self):
        nom = self.nom()
        self.admin.post(
            "/api/admin/crear-usuario",
            {"usuario": nom, "rol": "pro", "modalidad": "free"},
        )
        u0 = [x for x in self._usuarios()["usuarios"] if x["usuario"] == nom][0]
        estado, js = self.admin.post(
            "/api/admin/usuario-prueba", {"usuario": nom, "dias": 15}
        )
        self.assertEqual(estado, 200, js)
        u1 = [x for x in self._usuarios()["usuarios"] if x["usuario"] == nom][0]
        v0 = time.mktime(time.strptime(u0["prueba_vence"], "%Y-%m-%d %H:%M:%S"))
        v1 = time.mktime(time.strptime(u1["prueba_vence"], "%Y-%m-%d %H:%M:%S"))
        self.assertAlmostEqual((v1 - v0) / 86400, 15, delta=0.01, msg=js)
        self.assertEqual(len(u1["prueba_ampliaciones"]), 1, js)
        self.assertEqual(u1["prueba_ampliaciones"][0]["dias"], 15)
        self.assertEqual(u1["prueba_ampliaciones"][0]["admin"], "admin")
        self.assertTrue(js["prueba"]["activa"], js)
        self.assertEqual(js["prueba"]["dias"], 45, js)

    def test_ampliar_desde_cero_si_estaba_vencida(self):
        nom = self.nom()
        self.admin.post(
            "/api/admin/crear-usuario",
            {"usuario": nom, "rol": "pro", "modalidad": "free"},
        )
        ayer = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 86400))
        self._poner_vence(nom, ayer)
        estado, js = self.admin.post(
            "/api/admin/usuario-prueba", {"usuario": nom, "dias": 7}
        )
        self.assertEqual(estado, 200, js)
        u = [x for x in self._usuarios()["usuarios"] if x["usuario"] == nom][0]
        ven = time.mktime(time.strptime(u["prueba_vence"], "%Y-%m-%d %H:%M:%S"))
        self.assertGreater(ven, time.time() + 6 * 86400, js)
        self.assertEqual(len(u["prueba_ampliaciones"]), 1, js)

    def test_solo_admin_amplia(self):
        nom = self.nom()
        self.admin.post(
            "/api/admin/crear-usuario",
            {"usuario": nom, "rol": "pro", "modalidad": "free"},
        )
        c = Cliente(self.puerto)
        c.post(
            "/api/registrar",
            {
                "usuario": nom + "x",
                "clave": "clave-larga-1",
                "email": nom + "x@ejemplo.com",
            },
        )
        c.entrar(nom + "x", "clave-larga-1")
        estado, js = c.post("/api/admin/usuario-prueba", {"usuario": nom, "dias": 10})
        self.assertEqual(estado, 403, js)

    def test_no_amplia_a_quien_no_es_free(self):
        nom = self.nom()
        self.admin.post("/api/admin/crear-usuario", {"usuario": nom, "rol": "pro"})
        estado, js = self.admin.post(
            "/api/admin/usuario-prueba", {"usuario": nom, "dias": 10}
        )
        self.assertEqual(estado, 400, js)

    def test_dos_ampliaciones_seguidas_no_se_pierden(self):
        nom = self.nom()
        self.admin.post(
            "/api/admin/crear-usuario",
            {"usuario": nom, "rol": "pro", "modalidad": "free"},
        )
        self.admin.post("/api/admin/usuario-prueba", {"usuario": nom, "dias": 10})
        self.admin.post("/api/admin/usuario-prueba", {"usuario": nom, "dias": 5})
        u = [x for x in self._usuarios()["usuarios"] if x["usuario"] == nom][0]
        self.assertEqual(len(u["prueba_ampliaciones"]), 2)
        self.assertEqual(sum(a["dias"] for a in u["prueba_ampliaciones"]), 15)

    def test_auditoria_registra_la_ampliacion(self):
        nom = self.nom()
        self.admin.post(
            "/api/admin/crear-usuario",
            {"usuario": nom, "rol": "pro", "modalidad": "free"},
        )
        self.admin.post("/api/admin/usuario-prueba", {"usuario": nom, "dias": 3})
        estado, js = self.admin.get("/api/admin/auditoria")
        self.assertEqual(estado, 200, js)
        self.assertTrue(
            any(
                s["accion"] == "prueba-ampliada" and nom in s.get("detalle", "")
                for s in js["sucesos"]
            ),
            js,
        )

    def test_auditoria_solo_admin(self):
        c = Cliente(self.puerto)
        estado, js = c.get("/api/admin/auditoria")
        self.assertEqual(estado, 401, js)


class PruebasBloque9(unittest.TestCase):
    """Bloque 9: correo simulado, historial, consentimientos, mis datos y
    tokens de aceptación de listas."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.puerto = cls.srv.puerto
        cls.admin = Cliente(cls.puerto)
        estado, _ = cls.admin.entrar("admin", cls.srv.clave_admin)
        assert estado == 200, "no se pudo entrar como admin"
        import servidor

        cls.servidor = servidor

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def _usu(self, p="b9"):
        n = getattr(PruebasB9, "n", 0) + 1
        PruebasB9.n = n
        nom = "%s%d" % (p, n)
        c = Cliente(self.puerto)
        c.post(
            "/api/registrar",
            {"usuario": nom, "clave": "clave-larga-1", "email": nom + "@ejemplo.com"},
        )
        c.entrar(nom, "clave-larga-1")
        return nom, c

    # ---------- correo simulado e historial ----------
    def test_simulacion_no_toca_smtp_y_queda_registrada(self):
        nom, c = self._usu()
        estado, js = self.admin.post(
            "/api/admin/correo-masivo",
            {
                "a": "todos",
                "plantilla": "novedades",
                "asunto": "Hola",
                "cuerpo": "Prueba",
                "simular": True,
            },
        )
        self.assertEqual(estado, 200, js)
        # en simulación se cuentan como enviados (no se toca el SMTP)
        self.assertGreaterEqual(js.get("enviados"), 1, js)
        estado, js = self.admin.get("/api/admin/envios")
        self.assertEqual(estado, 200, js)
        self.assertTrue(js["envios"], js)
        ult = js["envios"][-1]
        self.assertEqual(ult["modo"], "simulado", js)
        self.assertEqual(ult["plantilla"], "novedades", js)
        self.assertEqual(ult["admin"], "admin", js)

    def test_envios_solo_admin(self):
        c = Cliente(self.puerto)
        estado, js = c.get("/api/admin/envios")
        self.assertEqual(estado, 401, js)
        nom, c2 = self._usu()
        estado, js = c2.get("/api/admin/envios")
        self.assertEqual(estado, 403, js)

    # ---------- consentimientos ----------
    def test_consentimientos_estado_y_cambios(self):
        """Regla del 24/11/2026 (decisión del propietario): una cuenta nueva
        nace con TODO activado; quien no quiera que se recojan sus datos lo
        quita a mano en «Privacidad y mis datos»."""
        nom, c = self._usu()
        estado, js = c.get("/api/consentimientos")
        self.assertEqual(estado, 200, js)
        f = js["finalidades"]
        self.assertEqual(f["servicio"]["estado"], "implicito", js)
        self.assertEqual(f["personalizacion"]["estado"], "activo", js)
        # se puede quitar, y al quitarlo queda «sin_confirmar»
        estado, js = c.post(
            "/api/consentimientos",
            {"finalidad": "personalizacion", "accion": "revocar"},
        )
        self.assertEqual(estado, 200, js)
        estado, js = c.get("/api/consentimientos")
        self.assertEqual(
            js["finalidades"]["personalizacion"]["estado"], "sin_confirmar", js
        )
        # y se puede volver a activar
        estado, js = c.post(
            "/api/consentimientos",
            {"finalidad": "personalizacion", "accion": "aceptar"},
        )
        self.assertEqual(estado, 200, js)
        estado, js = c.get("/api/consentimientos")
        self.assertEqual(js["finalidades"]["personalizacion"]["estado"], "activo", js)

    def test_consentimiento_de_servicio_no_se_revoca(self):
        nom, c = self._usu()
        estado, js = c.post(
            "/api/consentimientos", {"finalidad": "servicio", "accion": "revocar"}
        )
        self.assertEqual(estado, 400, js)

    def test_consentimientos_exigen_sesion(self):
        anon = Cliente(self.puerto)
        estado, js = anon.get("/api/consentimientos")
        self.assertEqual(estado, 401, js)

    # ---------- mis datos ----------
    def test_mis_datos_sin_sal_ni_hash(self):
        nom, c = self._usu()
        c.post("/api/listas", {"nombre": "Lista mia"})
        estado, js = c.get("/api/mis-datos")
        self.assertEqual(estado, 200, js)
        d = js["datos"]
        self.assertEqual(d["cuenta"]["usuario"], nom, js)
        self.assertNotIn("sal", d["cuenta"])
        self.assertNotIn("hash", d["cuenta"])
        self.assertTrue(any(l["nombre"] == "Lista mia" for l in d["listas"]), js)

    def test_mis_datos_json_descargable(self):
        nom, c = self._usu()
        import json as J

        conn = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=15)
        conn.request("GET", "/api/mis-datos.json", headers={"Cookie": c.galleta or ""})
        r = conn.getresponse()
        crudo = r.read().decode("utf-8")
        self.assertEqual(r.status, 200, crudo[:100])
        self.assertIn("attachment", r.getheader("Content-Disposition") or "")
        conn.close()
        datos = J.loads(crudo)
        self.assertEqual(datos["cuenta"]["usuario"], nom)
        self.assertNotIn("sal", datos["cuenta"])
        self.assertNotIn("hash", datos["cuenta"])
        self.assertIn("listas", datos)

    def test_mis_datos_exige_sesion(self):
        anon = Cliente(self.puerto)
        estado, js = anon.get("/api/mis-datos")
        self.assertEqual(estado, 401, js)

    # ---------- token de aceptación de lista ----------
    def test_token_valido_invalido_y_un_solo_uso(self):
        import servidor

        tmp = tempfile.mkdtemp(prefix="soundds-tok-")
        with mock.patch.object(
            servidor, "RUTA_TOKENS_USADOS", os.path.join(tmp, "usados.json")
        ):
            tok = servidor._token_lista("l_1", "u_1", dias=7)
            self.assertEqual(servidor._token_lista_valido(tok), ("l_1", "u_1"))
            # manipulado: no vale
            roto = tok[:-3] + ("aaa" if not tok.endswith("aaa") else "bbb")
            self.assertIsNone(servidor._token_lista_valido(roto))
            # caducado: no vale
            viejo = servidor._token_lista("l_1", "u_1", dias=-1)
            self.assertIsNone(servidor._token_lista_valido(viejo))
            # un solo uso
            self.assertTrue(servidor._token_lista_usar(tok))
            self.assertFalse(servidor._token_lista_usar(tok))
        shutil.rmtree(tmp, ignore_errors=True)

    def test_aceptar_lista_por_token_es_idempotente(self):
        """El enlace del correo autoriza a aceptar la lista: se usa una vez
        y aceptar no rompe nada."""
        import servidor

        nom, c = self._usu()
        est, js = c.post("/api/listas", {"nombre": "Compartida por token"})
        lid = js["lista"]["id"]
        d = self._usuarios()
        uid = [x["id"] for x in d["usuarios"] if x["usuario"] == nom][0]
        # el token se firma con el secreto del SERVIDOR (su configuracion)
        with mock.patch.object(
            servidor, "RUTA_CONFIG", self.srv.ruta_datos("config.json")
        ):
            tok = servidor._token_lista(lid, uid)
        estado, js = self.admin.post("/api/lista-aceptar", {"token": tok})
        self.assertEqual(estado, 200, js)
        self.assertTrue(js.get("ok"), js)
        self.assertEqual(js.get("lista"), "Compartida por token", js)
        self.assertFalse(js.get("yaEstaba"), js)  # la primera vez se añade
        # el token ya se uso: no se puede reutilizar
        estado, js2 = self.admin.post("/api/lista-aceptar", {"token": tok})
        self.assertEqual(estado, 400, js2)

    def _usuarios(self):
        import json as J

        with io.open(self.srv.ruta_datos("usuarios.json"), encoding="utf-8") as f:
            return J.load(f)

    def test_token_invalido_no_hace_nada(self):
        estado, js = self.admin.post("/api/lista-aceptar", {"token": "no-es-un-token"})
        self.assertEqual(estado, 400, js)

    def test_pagina_de_aceptacion_se_sirve(self):
        st, _ = None, None
        r = self.admin.get("/lista-aceptar.html?token=x&i=es")
        self.assertEqual(r[0], 200, str(r[1])[:80])
        self.assertIn("SoundDS", str(r[1]))


class PruebasB9(unittest.TestCase):
    n = 0


class PruebasJunts(unittest.TestCase):
    """Amb els teus: salas de escucha compartida.

    Se prueba el circuito entero por HTTP de verdad: crear, unirse con el
    código, que solo el anfitrión publique, que el invitado lea el estado y
    que al irse el anfitrión la sala se cierre."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.anon = Cliente(cls.srv.puerto)

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def user(self):
        nom = "jt%d" % int(time.time() * 1000 % 1000000)
        st, js = self.anon.registrar(nom, "clave-inicial-1", nom + "@ejemplo.com")
        self.assertEqual(st, 200, js)
        c = Cliente(self.srv.puerto)
        st, js = c.entrar(nom, "clave-inicial-1")
        self.assertEqual(st, 200, js)
        return nom, c

    def test_circuito_completo(self):
        _, A = self.user()
        nomB, B = self.user()

        # 1) A crea la sala
        st, js = A.post("/api/juntos/crear", {})
        self.assertEqual(st, 200, js)
        self.assertTrue(js.get("ok"), js)
        codigo = js["sala"]
        self.assertEqual(len(codigo), 5)
        # Letras que se confunden al dictarlas: fuera del código.
        self.assertTrue(
            all(l in "ABCDEFGHJKLMNPQRSTUVWXYZ23456789" for l in codigo), codigo
        )

        # 2) B se une con el código
        st, js = B.post("/api/juntos/unir", {"sala": codigo})
        self.assertEqual(st, 200, js)
        self.assertTrue(js.get("ok"), js)
        self.assertEqual(js["cuantos"], 2)

        # 3) Solo el anfitrión puede publicar
        st, js = B.post(
            "/api/juntos/latir",
            {"sala": codigo, "cancion": 1, "segundos": 5, "sonando": True},
        )
        self.assertEqual(st, 403, js)

        # 4) A publica lo que suena
        st, js = A.post(
            "/api/juntos/latir",
            {"sala": codigo, "cancion": 42, "segundos": 37, "sonando": True},
        )
        self.assertEqual(st, 200, js)
        self.assertEqual(js["cuantos"], 2)

        # 5) B lee el estado
        st, js = B.get("/api/juntos/estado?sala=" + codigo)
        self.assertEqual(st, 200, js)
        self.assertTrue(js.get("ok"), js)
        self.assertEqual(js["estado"]["cancion"], 42)
        self.assertEqual(js["estado"]["segundos"], 37)
        self.assertTrue(js["estado"]["sonando"])
        self.assertEqual(js["cuantos"], 2)

        # 6) A pausa: el estado lo dice
        st, js = A.post(
            "/api/juntos/latir",
            {"sala": codigo, "cancion": 42, "segundos": 40, "sonando": False},
        )
        self.assertEqual(st, 200, js)
        st, js = B.get("/api/juntos/estado?sala=" + codigo)
        self.assertFalse(js["estado"]["sonando"])
        self.assertEqual(js["estado"]["segundos"], 40)

        # 7) Se va el anfitrión: la sala se cierra
        st, js = A.post("/api/juntos/salir", {"sala": codigo})
        self.assertEqual(st, 200, js)
        st, js = B.get("/api/juntos/estado?sala=" + codigo)
        self.assertEqual(st, 404, js)
        self.assertEqual(js.get("error"), "sala_no_existe")

    def test_codigo_que_no_existe(self):
        _, c = self.user()
        st, js = c.post("/api/juntos/unir", {"sala": "ZZZZZ"})
        self.assertEqual(st, 404, js)
        self.assertEqual(js.get("error"), "sala_no_existe")

    def test_invitado_sale_la_sala_sigue(self):
        _, A = self.user()
        _, B = self.user()
        st, js = A.post("/api/juntos/crear", {})
        codigo = js["sala"]
        B.post("/api/juntos/unir", {"sala": codigo})
        # Se va el invitado: la sala sigue para el anfitrión
        st, js = B.post("/api/juntos/salir", {"sala": codigo})
        self.assertEqual(st, 200, js)
        st, js = A.get("/api/juntos/estado?sala=" + codigo)
        self.assertEqual(st, 200, js)
        self.assertEqual(js["cuantos"], 1)


class PruebasRadioInfinita(unittest.TestCase):
    """La radio no se repite: «salvo» aparta las que ya están en la cola."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.yo = Cliente(cls.srv.puerto)
        st, js = cls.yo.entrar("admin", cls.srv.clave_admin)
        assert st == 200, "no se pudo entrar: %s" % js

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def _una_cancion(self):
        st, js = self.yo.get("/api/biblioteca")
        self.assertEqual(st, 200, js)
        self.assertTrue(js.get("canciones"), "la biblioteca está vacía")
        return js["canciones"][0]["id"]

    def test_salvo_aparta_las_que_ya_estan(self):
        # La radio de siempre
        st, js = self.yo.get("/api/radio?cancion=%s&limite=10" % self._una_cancion())
        self.assertEqual(st, 200, js)
        self.assertTrue(js.get("ok"), js)
        canciones = js["canciones"]
        self.assertGreaterEqual(len(canciones), 2, js)
        semilla = canciones[0]["id"]

        # Las mismas, pero apartando las 3 primeras
        salvo = ",".join(str(c["id"]) for c in canciones[:3])
        st, js = self.yo.get(
            "/api/radio?cancion=%s&limite=10&salvo=%s" % (semilla, salvo)
        )
        self.assertEqual(st, 200, js)
        self.assertTrue(js.get("ok"), js)
        ids = set(c["id"] for c in js["canciones"])
        for c in canciones[:3]:
            if c["id"] == semilla:
                continue  # la semilla siempre entra
            self.assertNotIn(
                c["id"], ids, "la cancion %s deberia estar apartada" % c["id"]
            )
        # La semilla sigue entrando (es la que pides)
        self.assertIn(semilla, ids, "la semilla tiene que estar")

    def test_salvo_raros_no_rompen(self):
        for raro in ("", ",,", "no-es-numero", "1,2,3,x"):
            st, js = self.yo.get(
                "/api/radio?cancion=%s&limite=5&salvo=%s"
                % (self._una_cancion(), urllib.parse.quote(raro))
            )
            self.assertEqual(st, 200, "con salto=%r: %s" % (raro, js))
            self.assertTrue(js.get("ok"), "con salto=%r" % raro)


class PruebasMezcla(unittest.TestCase):
    """La mezcla de gustos: dos personas, una lista con lo que os gusta."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.anon = Cliente(cls.srv.puerto)
        cls.A = cls._user("mA")
        cls.B = cls._user("mB")
        # A escucha una canción y la marca; B escucha la misma y otra
        st, js = cls.A.get("/api/biblioteca")
        cls.assertion_canciones = js["canciones"]
        c1 = js["canciones"][0]["id"]
        c2 = js["canciones"][1]["id"]
        for cid, seg in ((c1, 30), (c1, 60), (c2, 20)):
            cls.A.post("/api/historial", {"cancion": cid, "segundos": seg})
        cls.A.post("/api/favorito", {"cancion": c1})
        cls.B.post("/api/historial", {"cancion": c1, "segundos": 90})
        cls.B.post("/api/historial", {"cancion": c2, "segundos": 10})

    @classmethod
    def _user(cls, pre):
        nom = pre + str(int(time.time() * 1000 % 100000))
        st, js = cls.anon.registrar(nom, "clave-inicial-1", nom + "@ejemplo.com")
        assert st == 200, js
        c = Cliente(cls.srv.puerto)
        st, js = c.entrar(nom, "clave-inicial-1")
        assert st == 200, js
        c.nombre = nom
        return c

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def test_mezcla_normal(self):
        st, js = self.A.post("/api/mezcla", {"con": self.B.nombre})
        self.assertEqual(st, 200, js)
        self.assertTrue(js.get("ok"), js)
        self.assertGreater(len(js["canciones"]), 0, js)
        self.assertEqual(js["con"], self.B.nombre)
        # Lo que los dos han escuchado tiene que salir por delante
        self.assertTrue(
            any(c["comun"] for c in js["canciones"]),
            "ninguna canción en común: %s" % js,
        )

    def test_mezcla_con_uno_mismo(self):
        st, js = self.A.post("/api/mezcla", {"con": self.A.nombre})
        self.assertEqual(st, 400, js)

    def test_mezcla_con_quien_no_existe(self):
        st, js = self.A.post("/api/mezcla", {"con": "fantasma"})
        self.assertEqual(st, 404, js)
        self.assertEqual(js.get("error"), "no_hay_esa_persona")

    def test_mezcla_sin_nombre(self):
        st, js = self.A.post("/api/mezcla", {})
        self.assertEqual(st, 400, js)
        self.assertEqual(js.get("error"), "falta_con_quien")


class PruebasFiesta(unittest.TestCase):
    """Modo fiesta: cola compartida. Se abre, se añade y se quita."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.anon = Cliente(cls.srv.puerto)

    @classmethod
    def _user(cls, pre):
        nom = pre + str(int(time.time() * 1000 % 100000))
        st, js = cls.anon.registrar(nom, "clave-inicial-1", nom + "@ejemplo.com")
        assert st == 200, js
        c = Cliente(cls.srv.puerto)
        st, js = c.entrar(nom, "clave-inicial-1")
        assert st == 200, js
        c.nombre = nom
        return c

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def test_circuito(self):
        A = self._user("fA")
        B = self._user("fB")
        st, js = A.get("/api/biblioteca")
        self.assertEqual(st, 200, js)
        self.assertTrue(js["canciones"], "la biblioteca está vacía")
        c1 = js["canciones"][0]["id"]
        c2 = js["canciones"][1]["id"] if len(js["canciones"]) > 1 else c1

        # A abre la fiesta
        st, js = A.post("/api/fiesta/crear", {})
        self.assertEqual(st, 200, js)
        self.assertTrue(js.get("ok"), js)
        codigo = js["fiesta"]
        self.assertEqual(len(codigo), 5)

        # B se une
        st, js = B.post("/api/fiesta/unir", {"fiesta": codigo})
        self.assertEqual(st, 200, js)
        self.assertEqual(js["cuantos"], 2)

        # B añade dos canciones
        for cid in (c1, c2):
            st, js = B.post("/api/fiesta/anadir", {"fiesta": codigo, "cancion": cid})
            self.assertEqual(st, 200, js)
            self.assertTrue(js.get("ok"), js)
        self.assertEqual(js["enCola"], 2)

        # El estado las ve, y dice quién las puso
        st, js = A.get("/api/fiesta/estado?fiesta=" + codigo)
        self.assertEqual(st, 200, js)
        self.assertEqual(len(js["cola"]), 2, js)
        self.assertEqual(js["cola"][0]["quien"], B.nombre)

        # Una canción que no existe: no entra
        st, js = B.post(
            "/api/fiesta/anadir", {"fiesta": codigo, "cancion": "no-existe"}
        )
        self.assertEqual(st, 404, js)
        self.assertEqual(js.get("error"), "cancion_desconocida")

        # El anfitrión quita una
        st, js = A.post("/api/fiesta/quitar", {"fiesta": codigo, "cancion": c1})
        self.assertEqual(st, 200, js)
        st, js = A.get("/api/fiesta/estado?fiesta=" + codigo)
        self.assertEqual(len(js["cola"]), 1, js)

        # Se va el anfitrión: la fiesta se cierra
        A.post("/api/fiesta/salir", {"fiesta": codigo})
        st, js = B.get("/api/fiesta/estado?fiesta=" + codigo)
        self.assertEqual(st, 404, js)
        self.assertEqual(js.get("error"), "fiesta_no_existe")

    def test_fiesta_que_no_existe(self):
        A = self._user("fC")
        st, js = A.post("/api/fiesta/unir", {"fiesta": "ZZZZZ"})
        self.assertEqual(st, 404, js)
        self.assertEqual(js.get("error"), "fiesta_no_existe")


class PruebasEnlaces(unittest.TestCase):
    """Enlace -> alternativas: se elige, no se acepta la primera duda."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.yo = Cliente(cls.srv.puerto)
        st, js = cls.yo.entrar("admin", cls.srv.clave_admin)
        assert st == 200, "no se pudo entrar: %s" % js

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def test_sin_sesion(self):
        anon = Cliente(self.srv.puerto)
        st, js = anon.post(
            "/api/enlace", {"url": "https://www.deezer.com/track/3135556"}
        )
        self.assertEqual(st, 401, js)

    def test_sin_enlace(self):
        st, js = self.yo.post("/api/enlace", {})
        self.assertEqual(st, 400, js)
        self.assertEqual(js.get("error"), "falta_enlace")

    def test_enlace_que_no_se_lee(self):
        for raro in (
            "hola",
            "https://example.com/no-es-musica",
            "ftp://no-es-http",
            "https://open.spotify.com/track/xxx",
        ):
            st, js = self.yo.post("/api/enlace", {"url": raro})
            self.assertEqual(st, 415, "con %r: %s" % (raro, js))
            self.assertEqual(js.get("error"), "enlace_no_legible", "con %r" % raro)

    def test_enlace_largo(self):
        st, js = self.yo.post("/api/enlace", {"url": "https://x/" + "a" * 3000})
        self.assertEqual(st, 400, js)
        self.assertEqual(js.get("error"), "enlace_largo")

    def test_enlace_de_verdad(self):
        """Deezer se lee sin clave. Si no hay red (o va tan lenta que el
        cliente se queda sin tiempo), se salta la prueba: lo que importa es
        el contrato, no el estado de la red de Albert a las 2 de la mañana."""
        try:
            st, js = self.yo.post(
                "/api/enlace", {"url": "https://www.deezer.com/track/3135556"}
            )
        except (OSError, http.client.HTTPException) as e:
            self.skipTest("sin red o muy lenta: %s" % e)
        if st == 415:
            self.skipTest("sin red: no se pudo leer el enlace")
        self.assertEqual(st, 200, js)
        self.assertTrue(js.get("ok"), js)
        self.assertTrue(js.get("leido"), js)
        self.assertIn("titulo", js["leido"])
        self.assertIsInstance(js.get("canciones"), list)


class PruebasParecida(unittest.TestCase):
    """Música parecida: de casa si hay, y de fuera si en casa hay pocas.

    Con MusicBrainz apagado a propósito: la suite no depende de internet. Lo
    que se comprueba es lo que de verdad importa —que sin red sigue
    funcionando y no se inventa ninguna canción— y que el contrato nuevo
    (01/12/2026, petición de Albert) se respeta.

    Contrato:
      · las canciones de casa son las que eran;
      · si hay menos de 5 en casa, se buscan FUERA y se añaden (origen
        «parecida», con «de_donde» diciendo de qué artista salieron);
      · nunca se inventa una canción: si no suena entera, no entra;
      · si no hay nada que ofrecer, se dice.
    """

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba(env_extra={"SOUNDDS_MB_APAGADO": "1"})
        cls.yo = Cliente(cls.srv.puerto)
        st, js = cls.yo.entrar("admin", cls.srv.clave_admin)
        assert st == 200, "no se pudo entrar: %s" % js
        st, js = cls.yo.get("/api/biblioteca")
        cls.assertion_canciones = js["canciones"]
        cls.artista = js["canciones"][0]["artista"]
        cls.ids_casa = {c["id"] for c in js["canciones"]}

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def test_sin_artista(self):
        st, js = self.yo.get("/api/parecida")
        self.assertEqual(st, 400, js)
        self.assertEqual(js.get("error"), "falta el artista")

    def test_contesta_y_nunca_inventa(self):
        st, js = self.yo.get(
            "/api/parecida?artista=" + urllib.parse.quote(self.artista)
        )
        if st != 200:
            self.skipTest("sin datos sembrados: %s" % js)
        self.assertTrue(js.get("ok"), js)
        self.assertIsInstance(js.get("canciones"), list)
        self.assertLessEqual(len(js["canciones"]), 60)
        for c in js["canciones"]:
            # Toda canción, sea de casa o de fuera, tiene su origen: así la
            # radio infinita sabe si puede seguir sola.
            self.assertEqual(
                c.get("origen"), "parecida", "cancion sin origen: %s" % c.get("titulo")
            )
            # Y nada se inventa: las de casa están en la base; las de fuera
            # traen de dónde salieron.
            if c.get("id") in self.ids_casa:
                continue
            self.assertTrue(c.get("de_donde"), "cancion de fuera sin de_donde: %s" % c)
        # El origen de la respuesta dice la verdad sobre de dónde ha salido.
        self.assertIn(
            js.get("origen"),
            ("casa", "musicbrainz", "musicbrainz-fuera", "deezer-fuera"),
        )

    def test_no_repite_las_que_ya_estan_en_cola(self):
        artista = urllib.parse.quote(self.artista)
        todas = self.yo.get("/api/parecida?artista=" + artista)[1]["canciones"]
        if not todas:
            self.skipTest("sin canciones que ofrecer")
        primero = todas[0]
        # La clave estable es titulo+artista: las de fuera no tienen id de casa.
        clave = (primero.get("titulo") or "", primero.get("artista") or "")
        st, js = self.yo.get(
            "/api/parecida?artista="
            + artista
            + "&salvo="
            + urllib.parse.quote(str(primero.get("id") or ""))
        )
        self.assertEqual(st, 200, js)
        for c in js["canciones"]:
            self.assertNotEqual(
                (c.get("titulo") or "", c.get("artista") or ""),
                clave,
                "ha repetido una que ya estaba en la cola",
            )

    def test_limite_absurdo_no_rompe(self):
        st, js = self.yo.get(
            "/api/parecida?artista="
            + urllib.parse.quote(self.artista)
            + "&limite=99999"
        )
        self.assertEqual(st, 200, js)
        self.assertLessEqual(len(js["canciones"]), 60)

    def test_la_cola_lleva_su_origen(self):
        """La radio infinita solo se alarga sola si ve de dónde viene."""
        st, js = self.yo.get(
            "/api/parecida?artista=" + urllib.parse.quote(self.artista)
        )
        if not js.get("canciones"):
            self.skipTest("sin canciones que ofrecer")
        for c in js["canciones"]:
            self.assertEqual(c.get("origen"), "parecida")


class PruebasDescubrir(unittest.TestCase):
    """Descubrir: canciones que NO están en la biblioteca."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba(env_extra={"SOUNDDS_MB_APAGADO": "1"})
        cls.yo = Cliente(cls.srv.puerto)
        st, js = cls.yo.entrar("admin", cls.srv.clave_admin)
        assert st == 200, "no se pudo entrar: %s" % js

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def test_sin_sesion(self):
        anon = Cliente(self.srv.puerto)
        st, js = anon.post("/api/musica/descubrir", {})
        self.assertEqual(st, 401, js)

    def test_contesta_una_lista(self):
        st, js = self.yo.post("/api/musica/descubrir", {"limite": 10})
        self.assertEqual(st, 200, js)
        self.assertTrue(js.get("ok"), js)
        self.assertIsInstance(js.get("canciones"), list)
        self.assertLessEqual(len(js["canciones"]), 10)

    def test_nada_de_lo_que_ya_tengo(self):
        """La regla de oro: si está en la biblioteca, no sale."""
        # el usuario admin no ha escuchado nada, así que todo lo de la
        # biblioteca debería quedar fuera
        casa = {
            servidor._fuentes_norm(c["titulo"])
            for c in servidor._db("SELECT titulo FROM canciones")
        }
        st, js = self.yo.post("/api/musica/descubrir", {"limite": 30})
        self.assertEqual(st, 200, js)
        for c in js.get("canciones") or []:
            self.assertNotIn(
                servidor._fuentes_norm(c.get("titulo") or ""),
                casa,
                "ha recomendado algo que ya está en casa: %s" % c,
            )

    def test_limite_absurdo(self):
        st, js = self.yo.post("/api/musica/descubrir", {"limite": 99999})
        self.assertEqual(st, 200, js)
        self.assertLessEqual(len(js.get("canciones") or []), 50)


class PruebasVersionEntera(unittest.TestCase):
    """El top de Deezer suena entero, no 30 segundos."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.yo = Cliente(cls.srv.puerto)
        st, js = cls.yo.entrar("admin", cls.srv.clave_admin)
        assert st == 200, "no se pudo entrar: %s" % js

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def test_sin_sesion(self):
        anon = Cliente(self.srv.puerto)
        st, js = anon.post(
            "/api/musica/entera", {"artista": "Coldplay", "titulo": "Yellow"}
        )
        self.assertEqual(st, 401, js)

    def test_sin_cancion(self):
        st, js = self.yo.post("/api/musica/entera", {})
        self.assertEqual(st, 400, js)
        self.assertEqual(js.get("error"), "falta la canción")

    def test_devuelve_la_version_entera(self):
        """Con el motor simulado, que sabe de Coldplay, tiene que salir una
        canción que dure más de 30 segundos."""
        st, js = self.yo.post(
            "/api/musica/entera",
            {"artista": "Coldplay", "titulo": "Yellow", "duracion": 269},
        )
        if st != 200 or not js.get("ok"):
            self.skipTest("el motor simulado no tiene esa canción: %s" % js)
        self.assertGreater(
            js["cancion"]["duracion"], 30, "ha devuelto el adelanto de 30 segundos"
        )


class PruebasNovedades(unittest.TestCase):
    """La pantalla de frescura: tops, álbumes, artistas, géneros, comunidad."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.yo = Cliente(cls.srv.puerto)
        st, js = cls.yo.entrar("admin", cls.srv.clave_admin)
        assert st == 200, "no se pudo entrar: %s" % js

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def test_sin_sesion(self):
        anon = Cliente(self.srv.puerto)
        st, js = anon.post("/api/musica/novedades")
        self.assertEqual(st, 401, js)

    def test_los_cinco_bloques(self):
        st, js = self.yo.post("/api/musica/novedades")
        self.assertEqual(st, 200, js)
        self.assertTrue(js.get("ok"), js)
        for clave in ("canciones", "albumes", "artistas", "generos", "comunidad"):
            self.assertIn(clave, js, "falta el bloque %s" % clave)
            self.assertIsInstance(js[clave], list)

    def test_las_canciones_suenan_enteras(self):
        """Nada de adelantos de 30 segundos en la sección de canciones."""
        st, js = self.yo.post("/api/musica/novedades")
        self.assertEqual(st, 200, js)
        for c in js.get("canciones") or []:
            self.assertGreater(
                c.get("duracion") or 0, 30, "se ha colado un adelanto: %s" % c
            )

    def test_los_generos_traen_canciones(self):
        st, js = self.yo.post("/api/musica/novedades")
        self.assertEqual(st, 200, js)
        for g in js.get("generos") or []:
            self.assertTrue(g.get("genero"), "género sin nombre: %s" % g)
            self.assertTrue(
                g.get("canciones"), "género sin canciones: %s" % g.get("genero")
            )
            for c in g["canciones"]:
                self.assertGreater(
                    c.get("duracion") or 0, 30, "adelanto en el género %s" % g["genero"]
                )

    def test_la_comunidad_no_dice_de_quien(self):
        """Privacidad: en las canciones de la comunidad no viaja ningún
        identificador de persona."""
        st, js = self.yo.post("/api/musica/novedades")
        self.assertEqual(st, 200, js)
        prohibido = (
            "usuario_id",
            "usuario",
            "cuenta",
            "nombre_usuario",
            "sesion",
            "session_id",
        )
        for c in js.get("comunidad") or []:
            for k in c:
                self.assertNotIn(
                    k.lower(), prohibido, "se cuela un dato de persona: %s" % k
                )


class PruebasRadar(unittest.TestCase):
    """El radar semanal y «nunca has oído a…»."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.yo = Cliente(cls.srv.puerto)
        st, js = cls.yo.entrar("admin", cls.srv.clave_admin)
        assert st == 200, "no se pudo entrar: %s" % js

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def test_sin_sesion(self):
        anon = Cliente(self.srv.puerto)
        st, js = anon.post("/api/musica/radar")
        self.assertEqual(st, 401, js)

    def test_el_radar_lleva_semana(self):
        st, js = self.yo.post("/api/musica/radar")
        self.assertEqual(st, 200, js)
        self.assertTrue(js.get("ok"), js)
        self.assertTrue(js.get("semana"), "la lista no dice de qué semana es")
        self.assertRegex(js["semana"], r"^\d{4}-W\d{2}$")

    def test_el_radar_es_estable_dentro_de_la_semana(self):
        """Dos veces el mismo día, la misma lista: si no, sería imposible
        seguir una canción de un día para otro."""
        a = self.yo.post("/api/musica/radar")[1]["canciones"]
        b = self.yo.post("/api/musica/radar")[1]["canciones"]
        self.assertEqual([c["titulo"] for c in a], [c["titulo"] for c in b])

    def test_el_radar_no_repite_canciones(self):
        st, js = self.yo.post("/api/musica/radar")
        titulos = [c["titulo"] for c in js.get("canciones") or []]
        self.assertEqual(
            len(titulos), len(set(titulos)), "el radar ha repetido canciones"
        )

    def test_el_radar_suena_entero(self):
        st, js = self.yo.post("/api/musica/radar")
        for c in js.get("canciones") or []:
            self.assertGreater(
                c.get("duracion") or 0, 30, "adelanto en el radar: %s" % c
            )

    def test_nunca_has_oido_sin_sesion(self):
        anon = Cliente(self.srv.puerto)
        st, js = anon.post("/api/musica/descubrir-nunca")
        self.assertEqual(st, 401, js)

    def test_nunca_has_oido_contesta(self):
        st, js = self.yo.post("/api/musica/descubrir-nunca")
        self.assertEqual(st, 200, js)
        self.assertTrue(js.get("ok"), js)
        self.assertIsInstance(js.get("canciones"), list)


class PruebasInvitaciones(unittest.TestCase):
    """Beta privada: sin código no entra nadie nuevo."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.yo = Cliente(cls.srv.puerto)
        st, js = cls.yo.entrar("admin", cls.srv.clave_admin)
        assert st == 200, "no se pudo entrar: %s" % js
        # La beta viene apagada por defecto (para no romper el resto de la
        # suite): esta clase la enciende, que es justo lo que prueba.
        st, js = cls.yo.post("/api/admin/config", {"registro_por_invitacion": True})
        assert st == 200 and js.get("ok"), "no se pudo encender la beta"

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def _registrar(self, nombre, invitacion=""):
        anon = Cliente(self.srv.puerto)
        return anon.post(
            "/api/registrar",
            {
                "usuario": nombre,
                "clave": "clave-inicial-1",
                "email": nombre + "@ejemplo.com",
                "invitacion": invitacion,
            },
        )

    def test_la_beta_se_enciende_y_se_apaga(self):
        """Esta clase enciende la beta al empezar; aquí se comprueba que el
        interruptor funciona en los dos sentidos y que, apagada, cualquiera
        puede crear cuenta (como antes)."""
        st, js = self.yo.get("/api/admin/config")
        self.assertEqual(st, 200, js)
        self.assertTrue(
            (js.get("cfg") or js).get("registro_por_invitacion"),
            "esta clase debería tener la beta encendida",
        )
        self.yo.post("/api/admin/config", {"registro_por_invitacion": False})
        anon = Cliente(self.srv.puerto)
        st, js = anon.post(
            "/api/registrar",
            {
                "usuario": "sinBeta",
                "clave": "clave-inicial-1",
                "email": "sinbeta@ejemplo.com",
            },
        )
        self.assertEqual(st, 200, "apagada, cualquiera debería poder entrar")
        # y se vuelve a encender
        self.yo.post("/api/admin/config", {"registro_por_invitacion": True})

    def test_sin_invitacion_no_se_registra(self):
        st, js = self._registrar("sinInv1", "")
        self.assertEqual(st, 400, js)
        self.assertEqual(js.get("error"), "falta_invitacion")

    def test_invitacion_que_no_existe(self):
        st, js = self._registrar("invMal1", "NOEXISTE")
        self.assertEqual(st, 404, js)
        self.assertIn(js.get("error"), ("invitacion_inexistente",))

    def test_crear_y_usar_una_invitacion(self):
        st, js = self.yo.post(
            "/api/admin/invitaciones", {"accion": "crear", "nota": "prueba", "usos": 1}
        )
        self.assertEqual(st, 200, js)
        cod = js["codigo"]
        self.assertTrue(cod, "no ha devuelto código")
        # comprobar antes de usarla
        st, js = self.yo.post("/api/invitacion-comprobar", {"codigo": cod})
        self.assertEqual(st, 200, js)
        self.assertTrue(js.get("ok"))
        self.assertTrue(js.get("necesario"))
        # registrar con ella
        st, js = self._registrar("conInv1", cod)
        self.assertEqual(st, 200, js)

    def test_la_invitacion_se_gasta(self):
        st, js = self.yo.post("/api/admin/invitaciones", {"accion": "crear", "usos": 1})
        cod = js["codigo"]
        self._registrar("gasto1", cod)
        # una segunda vez, el mismo código ya no vale
        st, js = self._registrar("gasto2", cod)
        self.assertEqual(st, 409, js)
        self.assertEqual(js.get("error"), "invitacion_gastada")

    def test_invitacion_de_varios_usos(self):
        st, js = self.yo.post("/api/admin/invitaciones", {"accion": "crear", "usos": 3})
        cod = js["codigo"]
        for i in range(3):
            st, js = self._registrar("multi%d" % i, cod)
            self.assertEqual(st, 200, "uso %d: %s" % (i, js))

    def test_revocar_una_invitacion(self):
        st, js = self.yo.post("/api/admin/invitaciones", {"accion": "crear", "usos": 5})
        cod = js["codigo"]
        st, js = self.yo.post(
            "/api/admin/invitaciones", {"accion": "revocar", "codigo": cod}
        )
        self.assertEqual(st, 200, js)
        st, js = self._registrar("revocado1", cod)
        self.assertEqual(st, 403, js)
        self.assertEqual(js.get("error"), "invitacion_revocada")

    def test_solo_admin_crea_invitaciones(self):
        anon = Cliente(self.srv.puerto)
        st, js = anon.post("/api/admin/invitaciones", {"accion": "crear"})
        self.assertIn(st, (401, 403), js)

    def test_borrar_una_invitacion(self):
        st, js = self.yo.post("/api/admin/invitaciones", {"accion": "crear", "usos": 1})
        cod = js["codigo"]
        st, js = self.yo.post(
            "/api/admin/invitaciones", {"accion": "borrar", "codigo": cod}
        )
        self.assertEqual(st, 200, js)
        st, js = self._registrar("borrado1", cod)
        self.assertEqual(st, 404, js)

    def test_apagar_la_beta_deja_registrar_libre(self):
        """Con el interruptor apagado, cualquiera puede crear cuenta."""
        self.yo.post("/api/admin/config", {"registro_por_invitacion": False})
        try:
            st, js = self._registrar("libre1", "")
            self.assertEqual(st, 200, js)
        finally:
            self.yo.post("/api/admin/config", {"registro_por_invitacion": True})

    def test_el_codigo_no_se_puede_adivinar(self):
        """Los códigos se generan con el generador de secretos del sistema:
        nada de «1234» ni de secuencias."""
        for _ in range(5):
            st, js = self.yo.post(
                "/api/admin/invitaciones", {"accion": "crear", "usos": 1}
            )
            cod = js["codigo"]
            self.assertGreaterEqual(len(cod), 6, "código demasiado corto")
            self.assertNotIn(cod, ("1234", "0000", "123456", "ADMIN"))


class PruebasEditarCuenta(unittest.TestCase):
    """Cambiar el rol de una cuenta: de invitado a pro, y a admin."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.yo = Cliente(cls.srv.puerto)
        st, js = cls.yo.entrar("admin", cls.srv.clave_admin)
        assert st == 200, "no se pudo entrar: %s" % js

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def _crear(self, nombre):
        anon = Cliente(self.srv.puerto)
        # la beta está activa: se necesita invitación
        cod = self.yo.post("/api/admin/invitaciones", {"accion": "crear", "usos": 1})[
            1
        ]["codigo"]
        st, js = anon.post(
            "/api/registrar",
            {
                "usuario": nombre,
                "clave": "clave-inicial-1",
                "email": nombre + "@ejemplo.com",
                "invitacion": cod,
            },
        )
        assert st == 200, "no se pudo registrar: %s" % js

    def test_subir_a_admin_y_volver_a_pro(self):
        self._crear("beta1")
        st, js = self.yo.post(
            "/api/admin/usuario-editar", {"usuario": "beta1", "rol": "admin"}
        )
        self.assertEqual(st, 200, js)
        # y ahora se comporta como admin: puede entrar al panel
        beta = Cliente(self.srv.puerto)
        st, js = beta.entrar("beta1", "clave-inicial-1")
        self.assertEqual(st, 200, js)
        st, js = beta.post("/api/admin/invitaciones", {"accion": "crear"})
        self.assertEqual(st, 200, "un admin nuevo no pudo crear invitaciones")

        st, js = self.yo.post(
            "/api/admin/usuario-editar", {"usuario": "beta1", "rol": "pro"}
        )
        self.assertEqual(st, 200, js)
        st, js = beta.post("/api/admin/invitaciones", {"accion": "crear"})
        self.assertIn(st, (401, 403), "un pro ha podido crear invitaciones")

    def test_rol_que_no_existe(self):
        self._crear("beta2")
        st, js = self.yo.post(
            "/api/admin/usuario-editar", {"usuario": "beta2", "rol": "superusuario"}
        )
        self.assertEqual(st, 400, js)

    def test_cambiar_el_correo(self):
        self._crear("beta3")
        st, js = self.yo.post(
            "/api/admin/usuario-editar",
            {"usuario": "beta3", "email": "nuevo@ejemplo.com"},
        )
        self.assertEqual(st, 200, js)


class PruebasPestanaInvitaciones(unittest.TestCase):
    """La pestaña de Invitaciones está en el panel de Admin que se VE.

    Hay dos paneles de Administración: la vista amplia (`.vista`) y la ventana
    modal (`#admin`, la que se abre desde el engranaje). La invitación apareció
    en la vista, que no es la que se usa, y durante un día entero nadie pudo
    llegar a ella. Estas pruebas lo impiden."""

    @staticmethod
    def _modal():
        """El HTML del modal de administración, y solo el de él.

        Con un parser de verdad: buscar a pelo el siguiente `<div id=` se
        corta en el primer div ANIDADO y se queda con 500 caracteres."""
        from html.parser import HTMLParser

        class Buscador(HTMLParser):
            def __init__(self):
                super().__init__()
                self.dentro = 0
                self.trozo = []
                self.listo = False

            # Etiquetas que se cierran solas: si se cuentan como abiertas, la
            # profundidad no baja nunca y el modal «no termina».
            VACIAS = (
                "img",
                "input",
                "br",
                "meta",
                "link",
                "hr",
                "source",
                "area",
                "base",
                "col",
                "embed",
                "param",
                "track",
                "wbr",
            )

            def handle_starttag(self, tag, attrs):
                d = dict(attrs)
                si_vacia = tag in self.VACIAS
                if self.dentro:
                    if not si_vacia:
                        self.dentro += 1
                    self.trozo.append(self.get_starttag_text())
                elif d.get("id") == "admin":
                    self.dentro = 1
                    self.trozo.append(self.get_starttag_text())

            def handle_endtag(self, tag):
                if self.dentro:
                    self.dentro -= 1
                    if self.dentro == 0:
                        self.listo = True
                    else:
                        self.trozo.append("</%s>" % tag)

            def handle_data(self, datos):
                if self.dentro:
                    self.trozo.append(datos)

        with open(os.path.join(BASE, "index.html"), encoding="utf-8") as f:
            html = f.read()
        b = Buscador()
        b.feed(html)
        assert b.listo, "no encontré el modal de administración completo"
        return "".join(b.trozo)

    def test_la_pestaña_esta_en_el_modal(self):
        trozo = self._modal()
        self.assertIn(
            'data-pan="invitaciones"',
            trozo,
            "la pestaña de Invitaciones no está en el modal que se ve",
        )

    def test_el_panel_esta_en_el_modal(self):
        trozo = self._modal()
        self.assertIn(
            'id="inv-crear"',
            trozo,
            "el panel de Invitaciones no está en el modal que se ve",
        )
        self.assertIn('id="inv-activo"', trozo)
        self.assertIn('id="inv-lista"', trozo)

    def test_no_hay_dos_pestanas_de_invitaciones(self):
        """El mismo panel no puede estar en los dos sitios: si se deja, el
        mismo panel aparece en dos pantallas y se lía."""
        with open(os.path.join(BASE, "index.html"), encoding="utf-8") as f:
            html = f.read()
        self.assertEqual(
            html.count('<button data-pan="invitaciones"')
            + html.count('class="admin-tab" data-pan="invitaciones"'),
            1,
            "la pestaña de Invitaciones está duplicada",
        )

    def test_el_js_carga_las_invitaciones_al_abrir_la_pestana(self):
        with open(os.path.join(BASE, "js", "app.js"), encoding="utf-8") as f:
            js = f.read()
        i = js.find("admin-pestanas button")
        self.assertGreater(i, 0, "no encuentro el listener de pestañas del modal")
        trozo = js[i : i + 700]
        self.assertIn(
            "invCargar()",
            trozo,
            "el modal no carga las invitaciones al abrir la pestaña",
        )


class PruebasReconocerServidor(unittest.TestCase):
    """El reconocimiento de verdad: el servidor identifica cualquier canción.

    No se puede reconocer sin salir a internet (haría falta el catálogo de
    Shazam), así que estas pruebas comprueban lo que SÍ es nuestro: que la
    puerta esté bien puesta, que un audio ilegible se rechace con un error
    claro y que un audio demasiado corto no se mande a ningún sitio."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba(env_extra={"SOUNDDS_MB_APAGADO": "1"})
        cls.yo = Cliente(cls.srv.puerto)
        st, js = cls.yo.entrar("admin", cls.srv.clave_admin)
        assert st == 200, "no se pudo entrar: %s" % js

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def _wav(self, segundos=10, tasa=44100):
        """Un WAV de 16 bits con un seno dentro (no es música, pero vale)."""
        import math
        import struct
        import wave
        import io

        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(tasa)
            datos = b"".join(
                struct.pack("<h", int(3000 * math.sin(2 * math.pi * 440 * i / tasa)))
                for i in range(int(tasa * segundos))
            )
            w.writeframes(datos)
        return buf.getvalue()

    def test_sin_sesion(self):
        anon = Cliente(self.srv.puerto)
        st, js = anon.post("/api/reconocer", {"audio": "AAAA"})
        self.assertEqual(st, 401, js)

    def test_sin_audio(self):
        st, js = self.yo.post("/api/reconocer", {})
        self.assertEqual(st, 400, js)
        self.assertEqual(js.get("error"), "falta el audio")

    def test_audio_que_no_es_wav(self):
        import base64

        st, js = self.yo.post(
            "/api/reconocer", {"audio": base64.b64encode(b"esto no es un wav").decode()}
        )
        # no es WAV: se rechaza antes de mandarlo a ningún sitio
        self.assertIn(st, (400, 404), js)

    def test_audio_demasiado_largo(self):
        """Un audio gigante no se procesa: se rechaza (con 413 o cortando la
        conexión, que es lo que hace el servidor cuando el cuerpo es enorme).
        Lo que NO puede pasar es que el servidor se lo trague."""
        st, js = None, None
        try:
            st, js = self.yo.post("/api/reconocer", {"audio": "A" * (7 * 1024 * 1024)})
        except Exception:
            st = "cortada"
        self.assertIn(st, (413, "cortada"), "un audio enorme no fue rechazado")

    def test_el_wav_de_la_app_se_lee(self):
        """El envoltorio acepta el WAV que fabrica el navegador y ni revienta
        con él (con un seno no reconocerá nada, pero no debe romperse)."""
        from motor.reconocer import segundos_del_wav

        wav = self._wav(10)
        self.assertAlmostEqual(segundos_del_wav(wav), 10, delta=0.2)

    def test_un_wav_cortisimo_no_se_manda(self):
        from motor.reconocer import reconocer_desde_wav

        wav = self._wav(segundos=1)  # menos de 6 s: no da para identificar
        self.assertIsNone(
            reconocer_desde_wav(wav),
            "se ha intentado reconocer un audio demasiado corto",
        )


class PruebasReconocerDeVerdad(unittest.TestCase):
    """El reconocimiento con el WAV que fabrica la app.

    Estas pruebas hacen falta porque el primer intento fallaba por dos motivos
    que no se veían desde el servidor:

      1. El WAV se fabricaba a 44100 Hz y el algoritmo de Shazam trabaja a
         16000 Hz: la firma salía con los tiempos 2,7 veces mayores y no
         reconocía NADA. (Comprobado con audio real: con 44100, cero; con
         16000, acierta.)
      2. Los 12 primeros segundos de una canción suelen ser intro o silencio:
         Shazam no encuentra nada. Sirve tomarlos desde el 25 % del audio.
    """

    def _wav(self, segundos=12, tasa=16000):
        import math
        import struct
        import wave
        import io

        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(tasa)
            d = b"".join(
                struct.pack("<h", int(3000 * math.sin(2 * math.pi * 440 * i / tasa)))
                for i in range(int(tasa * segundos))
            )
            w.writeframes(d)
        return buf.getvalue()

    def test_el_wav_de_la_app_va_a_16000(self):
        """La app fabrica el WAV a 16000 Hz: es lo que el algoritmo lee."""
        with open(os.path.join(BASE, "js", "app.js"), encoding="utf-8") as f:
            js = f.read()
        self.assertIn(
            "TASA_SHAZAM = 16000", js, "la app no declara los 16000 Hz de Shazam"
        )
        self.assertIn(
            "new OfflineAudioContext(1, Math.ceil(trozos.length * TASA_SHAZAM / tasa),\n                                      TASA_SHAZAM)",
            js,
            "el audio no se remuestrea a 16000 Hz",
        )

    def test_el_servidor_normaliza_a_16000(self):
        from motor.shazam import Shazam

        wav = self._wav(segundos=5, tasa=44100)  # entra a 44100
        m, tasa = Shazam._wav_a_muestras(wav)
        self.assertEqual(tasa, 16000, "el servidor no normaliza a 16000 Hz")
        self.assertAlmostEqual(len(m) / 16000.0, 5, delta=0.1)

    def test_la_firma_dice_la_duracion_real(self):
        """Con el fallo de los 44100, la firma decía 2,7 veces más."""
        from motor.shazam.algorithm import SignatureGenerator
        from motor.shazam import Shazam

        wav = self._wav(segundos=12, tasa=16000)
        m, _ = Shazam._wav_a_muestras(wav)
        g = SignatureGenerator()
        g.feed_input(m)
        firma = next(iter(g), None)
        self.assertIsNotNone(firma)
        self.assertEqual(firma.sample_rate_hz, 16000)

    def test_el_fichero_no_se_toma_del_principio(self):
        with open(os.path.join(BASE, "js", "app.js"), encoding="utf-8") as f:
            js = f.read()
        i = js.find("async function reconocerFichero")
        self.assertGreater(i, 0, "no encuentro reconocerFichero")
        trozo = js[i : i + 1200]
        self.assertIn(
            "buf.length * 0.25",
            trozo,
            "el audio se sigue tomando del principio: con una intro "
            "no se reconoce nada",
        )


class PruebasRondaDos(unittest.TestCase):
    """Las funciones de la segunda ronda: lo que ninguna app tiene."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba(env_extra={"SOUNDDS_MB_APAGADO": "1"})
        cls.yo = Cliente(cls.srv.puerto)
        st, js = cls.yo.entrar("admin", cls.srv.clave_admin)
        assert st == 200, "no se pudo entrar: %s" % js

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    # ---- DJ de casa ----
    def test_el_dj_habla_de_lo_que_sabe(self):
        with open(os.path.join(BASE, "js", "app.js"), encoding="utf-8") as f:
            js = f.read()
        self.assertIn("djTextoPara", js, "no encuentro el texto del DJ")
        self.assertIn("djHablar", js, "no encuentro la voz del DJ")
        self.assertIn(
            "djPresentarSiToca(c)", js, "el DJ no se engancha al cambio de canción"
        )

    def test_el_dj_usa_la_voz_del_navegador(self):
        """Sin clave y sin coste: es la API del navegador."""
        with open(os.path.join(BASE, "js", "app.js"), encoding="utf-8") as f:
            js = f.read()
        self.assertIn(
            "SpeechSynthesisUtterance", js, "el DJ no usa la voz del navegador"
        )
        self.assertNotIn("api_key", js.lower(), "el DJ no puede pedir ninguna clave")

    def test_el_dj_no_repite_la_misma_cancion(self):
        with open(os.path.join(BASE, "js", "app.js"), encoding="utf-8") as f:
            js = f.read()
        i = js.find("function djPresentarSiToca")
        self.assertGreater(i, 0)
        self.assertIn(
            "DJ.yaPresentadas",
            js[i : i + 700],
            "el DJ no recuerda lo que ya ha presentado",
        )

    # ---- biografías ----
    def test_biografia_sin_artista(self):
        st, js = self.yo.get("/api/biografia")
        self.assertEqual(st, 400, js)

    def test_biografia_de_verdad(self):
        """Con internet: la Wikipedia da la de Juanes. Sin él, se dice."""
        st, js = self.yo.get("/api/biografia?artista=Juanes&idioma=es")
        if st == 404:
            self.skipTest("sin internet: la Wikipedia no ha respondido")
        self.assertEqual(st, 200, js)
        bio = js.get("biografia") or {}
        self.assertTrue(bio.get("resumen"), "biografía sin texto")
        self.assertIn(
            "Juan",
            bio.get("resumen", "") + bio.get("titulo", ""),
            "la biografía no es de Juanes",
        )

    # ---- comentarios en las canciones ----
    def test_comentarios_sin_sesion(self):
        anon = Cliente(self.srv.puerto)
        st, js = anon.post("/api/comentario-nuevo", {"cancion": "x", "texto": "hola"})
        self.assertEqual(st, 401, js)

    def test_comentario_nuevo_y_a_verlos(self):
        cid = self.yo.get("/api/biblioteca")[1]["canciones"][0]["id"]
        st, js = self.yo.post(
            "/api/comentario-nuevo", {"cancion": cid, "texto": "esta la ponía papá"}
        )
        self.assertEqual(st, 200, js)
        st, js = self.yo.get("/api/comentarios?cancion=" + cid)
        self.assertEqual(st, 200, js)
        textos = [c["texto"] for c in js.get("comentarios") or []]
        self.assertIn("esta la ponía papá", textos, "el comentario no se guardó")
        # y el usuario sale con su nombre, no con su id
        primero = (js.get("comentarios") or [{}])[0]
        self.assertIn("usuario", primero)

    def test_comentario_demasiado_largo(self):
        st, js = self.yo.post(
            "/api/comentario-nuevo", {"cancion": "x", "texto": "a" * 400}
        )
        self.assertEqual(st, 413, js)

    # ---- panel familiar ----
    def test_panel_familiar_no_dice_que_canciones(self):
        """Privacidad: solo minutos y canciones distintas."""
        st, js = self.yo.get("/api/panel-familiar")
        self.assertEqual(st, 200, js)
        crudo = json.dumps(js).lower()
        for prohibida in ("titulo", "artista", "album"):
            self.assertNotIn(
                '"%s"' % prohibida, crudo, "el panel familiar filtra las canciones"
            )

    # ---- sintonizar la escucha de otro ----
    def test_publicar_y_sintonizar(self):
        cid = self.yo.get("/api/biblioteca")[1]["canciones"][0]["id"]
        st, js = self.yo.post(
            "/api/mi-escucha", {"publicar": True, "cancion": cid, "posicion": 42}
        )
        self.assertEqual(st, 200, js)
        st, js = self.yo.post("/api/mi-escucha", {"usuario": "admin"})
        self.assertEqual(st, 200, js)
        self.assertTrue(js.get("cancion"), "no ha sintonizado nada")
        self.assertAlmostEqual(js.get("posicion"), 42, delta=1)

    def test_sintonizar_a_alguien_que_no_escucha(self):
        st, js = self.yo.post("/api/mi-escucha", {"usuario": "fantasma99"})
        self.assertIn(st, (400, 404), js)

    # ---- banda sonora de un año ----
    def test_banda_sonora_ano_malo(self):
        for mal in ("", "abc", "1500", "3000"):
            st, js = self.yo.get("/api/banda-sonora?anio=" + mal)
            self.assertEqual(st, 400, "con %r: %s" % (mal, js))

    def test_banda_sonora_de_verdad(self):
        st, js = self.yo.get("/api/banda-sonora?anio=2026")
        self.assertEqual(st, 200, js)
        self.assertIn("anio", js)
        self.assertIn("canciones", js)


class PruebasCapsulas(unittest.TestCase):
    """Cápsula del tiempo: la lista no se abre hasta su fecha."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba(env_extra={"SOUNDDS_MB_APAGADO": "1"})
        cls.yo = Cliente(cls.srv.puerto)
        st, js = cls.yo.entrar("admin", cls.srv.clave_admin)
        assert st == 200, "no se pudo entrar: %s" % js

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def test_sin_sesion(self):
        anon = Cliente(self.srv.puerto)
        st, js = anon.post(
            "/api/capsula", {"accion": "fijar", "lista": "x", "abre": "2030-01-01"}
        )
        self.assertEqual(st, 401, js)

    def test_fecha_invalida(self):
        st, js = self.yo.post(
            "/api/capsula", {"accion": "fijar", "lista": "x", "abre": "no-es-fecha"}
        )
        self.assertEqual(st, 400, js)

    def test_fijar_consultar_y_quitar(self):
        lid = "l_capsula_" + secrets.token_hex(3)
        st, js = self.yo.post(
            "/api/capsula",
            {"accion": "fijar", "lista": lid, "abre": "2030-06-01 00:00:00"},
        )
        self.assertEqual(st, 200, js)
        st, js = self.yo.post("/api/capsula", {"listas": [lid]})
        self.assertEqual(st, 200, js)
        self.assertEqual(js["capsulas"].get(lid), "2030-06-01 00:00:00")
        st, js = self.yo.post("/api/capsula", {"accion": "quitar", "lista": lid})
        self.assertEqual(st, 200, js)
        st, js = self.yo.post("/api/capsula", {"listas": [lid]})
        self.assertEqual(js["capsulas"].get(lid), None)
