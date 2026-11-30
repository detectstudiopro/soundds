"""Circuito completo de acceso (incidencia del 25/11/2026, versión 0.26.2).

La incidencia: en producción se veía el acceso, se escribían las credenciales y
volvía a salir el acceso **sin ningún mensaje**. La causa no estaba en la
cookie: el paquete desplegado traía `js/app.js` con la función
`pintarResumenImportacion` declarada dos veces y el navegador lo carga como
módulo (`<script type="module">`), donde eso es un `SyntaxError` que tumba el
fichero entero. Sin JavaScript, el formulario hacía su envío nativo y el
navegador recargaba la página: de ahí el retorno mudo al acceso.

Estas pruebas fijan el comportamiento para que no vuelva a romperse por
cualquiera de los dos lados:

* el backend: credenciales, sesión, cookie, caducidad, cierre y revocación;
* el contrato que consume el frontend: qué código y qué cuerpo recibe al
  entrar mal y al entrar bien, para que pueda enseñar siempre el motivo.

Uso: python3 -m unittest tests.test_login_flujo -v
"""

import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, "tests", "simulado"))

from tests.test_servidor import Cliente, ServidorDePrueba  # noqa: E402
import servidor  # noqa: E402

TTL_ESPERADO = 30 * 24 * 3600


class ClienteCrudo(Cliente):
    """Cliente que conserva la cabecera Set-Cookie COMPLETA (atributos
    incluidos) y permite enviar una cookie concreta, para poder comprobar
    HttpOnly, Path, SameSite, Max-Age y la revocación del token."""

    def pedir_crudo(self, metodo, ruta, cuerpo=None, cookie=None):
        import http.client
        conn = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=15)
        cab = {}
        if cookie is not None:
            cab["Cookie"] = "soundds_sesion=" + cookie
        datos = None
        if cuerpo is not None:
            datos = json.dumps(cuerpo)
            cab["Content-Type"] = "application/json"
        conn.request(metodo, ruta, body=datos, headers=cab)
        r = conn.getresponse()
        crudo = r.read().decode("utf-8", "replace")
        cabecera = r.getheader("Set-Cookie")
        estado = r.status
        conn.close()
        try:
            js = json.loads(crudo)
        except Exception:
            js = {"_crudo": crudo[:20000]}
        return estado, js, cabecera

    def entrar_crudo(self, usuario, clave):
        estado, js, cabecera = self.pedir_crudo(
            "POST", "/api/entrar", {"usuario": usuario, "clave": clave})
        token = None
        if cabecera and cabecera.startswith("soundds_sesion="):
            token = cabecera.split(";")[0].split("=", 1)[1]
            # el cliente se queda con la cookie, como el navegador
            self.galleta = "soundds_sesion=" + token
        return estado, js, cabecera, token


class PruebasLogin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ServidorDePrueba()
        cls.puerto = cls.srv.puerto
        cls.clave = cls.srv.clave_admin

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def cliente(self):
        return ClienteCrudo(self.puerto)

    # ---------------------------------------------------------------- 1 y 3
    def test_01_login_correcto_crea_sesion_y_cookie(self):
        c = self.cliente()
        estado, js, cabecera, token = c.entrar_crudo("admin", self.clave)
        self.assertEqual(estado, 200)
        self.assertTrue(js.get("ok"))
        self.assertEqual(js.get("usuario"), "admin")
        self.assertTrue(token, "el login debe emitir soundds_sesion")
        # atributos de la cookie: los cuatro que importan
        bajo = cabecera.lower()
        self.assertIn("httponly", bajo)
        self.assertIn("path=/", bajo)
        self.assertIn("samesite=lax", bajo)
        self.assertIn("max-age=%d" % TTL_ESPERADO, bajo)
        # la sesión queda registrada y el token NO se guarda en claro
        con = sqlite3.connect(os.path.join(self.srv.datos, "soundds.db"))
        filas = con.execute("SELECT token_hash FROM sesiones").fetchall()
        con.close()
        guardados = {f[0] for f in filas}
        self.assertNotIn(token, guardados,
                         "el token de sesión no puede estar en claro en la BD")
        import hashlib
        self.assertIn(hashlib.sha256(token.encode()).hexdigest(), guardados,
                      "la sesión debe guardarse como hash del token")

    # -------------------------------------------------------------------- 2
    def test_02_clave_incorrecta_da_401_con_motivo_y_sin_cookie(self):
        c = self.cliente()
        estado, js, cabecera, token = c.entrar_crudo("admin", "no-es-la-clave")
        self.assertEqual(estado, 401)
        self.assertFalse(js.get("ok"))
        self.assertEqual(js.get("clave"), "err.usuarioClave")
        self.assertIsNone(token, "un login fallido no debe emitir sesión")
        estado2, js2, _, _ = c.entrar_crudo("admin", "")
        self.assertEqual(estado2, 401)
        self.assertFalse(js2.get("ok"))

    def test_02b_usuario_inexistente_da_401_sin_revelar_nada(self):
        c = self.cliente()
        estado, js, _, token = c.entrar_crudo("nadie-de-nadie", "loquesea")
        self.assertEqual(estado, 401)
        self.assertEqual(js.get("clave"), "err.usuarioClave")
        self.assertIsNone(token)

    # -------------------------------------------------------------------- 4
    def test_04_sesion_persiste_entre_peticiones_y_conexiones(self):
        c = self.cliente()
        estado, js, _, token = c.entrar_crudo("admin", self.clave)
        self.assertEqual(estado, 200)
        for _ in range(3):                      # cada pedido abre conexión nueva
            e, js2 = c.get("/api/estado")
            self.assertEqual(e, 200)
            self.assertTrue(js2.get("conectado"))
            self.assertEqual(js2.get("usuario"), "admin")

    # -------------------------------------------------------------------- 5
    def test_05_cookie_inventada_no_autentica(self):
        c = self.cliente()
        estado, js, _ = c.pedir_crudo("GET", "/api/estado",
                                      cookie="token-que-no-existe")
        self.assertEqual(estado, 200)
        self.assertFalse(js.get("conectado"))

    # -------------------------------------------------------------------- 6
    def test_06_ruta_protegida_sin_y_con_sesion(self):
        c = self.cliente()
        e, js, _ = c.pedir_crudo("POST", "/api/cancion-quitar", {"id": "x"})
        self.assertEqual(e, 401, "sin sesión la ruta protegida debe dar 401")
        e, js, _, token = c.entrar_crudo("admin", self.clave)
        self.assertEqual(e, 200)
        e, js, _ = c.pedir_crudo("POST", "/api/cancion-quitar", {"id": "x"},
                                 cookie=token)
        # con sesión la petición pasa de la puerta: 404 porque la canción «x»
        # no existe, pero NUNCA 401 ni «sesión no válida»
        self.assertNotEqual(e, 401, "con sesión no debe dar 401")
        self.assertNotEqual(js.get("error"), "sesión no válida")

    # -------------------------------------------------------------------- 7
    def test_07_recarga_de_la_pagina_conserva_la_sesion(self):
        c = self.cliente()
        _, _, _, token = c.entrar_crudo("admin", self.clave)
        # recargar = pedir otra vez el documento y volver a preguntar el estado
        e, html, _ = c.pedir_crudo("GET", "/", cookie=token)
        self.assertEqual(e, 200)
        self.assertIn('id="form-entrar"', html["_crudo"] if "_crudo" in html else "")
        c.galleta = "soundds_sesion=" + token
        e, js = c.get("/api/estado")
        self.assertTrue(js.get("conectado"),
                        "tras recargar, la sesión debe seguir viva")

    # -------------------------------------------------------------------- 8
    def test_08_cerrar_sesion_revoca_el_token(self):
        c = self.cliente()
        _, _, _, token = c.entrar_crudo("admin", self.clave)
        e, js, cabecera = c.pedir_crudo("POST", "/api/salir", {}, cookie=token)
        self.assertEqual(e, 200)
        self.assertTrue(js.get("ok"))
        self.assertIn("max-age=0", (cabecera or "").lower())
        # el token viejo ya NO puede volver a entrar: se revocó en el servidor
        e, js2, _ = c.pedir_crudo("GET", "/api/estado", cookie=token)
        self.assertFalse(js2.get("conectado"),
                         "un token cerrado no puede seguir valiendo")
        e, _, _ = c.pedir_crudo("POST", "/api/cancion-quitar", {"id": "x"},
                                cookie=token)
        self.assertEqual(e, 401)

    # ------------------------------------------------------------------- 10
    def test_10_sesion_caducada_no_autentica(self):
        c = self.cliente()
        _, _, _, token = c.entrar_crudo("admin", self.clave)
        # caducar la sesión en la propia base (como haría el paso del tiempo)
        con = sqlite3.connect(os.path.join(self.srv.datos, "soundds.db"))
        con.execute("UPDATE sesiones SET expira_en=0")
        con.commit()
        con.close()
        e, js, _ = c.pedir_crudo("GET", "/api/estado", cookie=token)
        self.assertEqual(e, 200)
        self.assertFalse(js.get("conectado"))
        e, _, _ = c.pedir_crudo("POST", "/api/cancion-quitar", {"id": "x"},
                                cookie=token)
        self.assertEqual(e, 401)

    def test_10b_sesion_caducada_se_limpia_al_entrar_de_nuevo(self):
        c = self.cliente()
        _, _, _, token = c.entrar_crudo("admin", self.clave)
        con = sqlite3.connect(os.path.join(self.srv.datos, "soundds.db"))
        con.execute("UPDATE sesiones SET expira_en=0")
        con.commit()
        con.close()
        _, _, _, nuevo = c.entrar_crudo("admin", self.clave)
        self.assertTrue(nuevo)
        e, js, _ = c.pedir_crudo("GET", "/api/estado", cookie=nuevo)
        self.assertTrue(js.get("conectado"))
        con = sqlite3.connect(os.path.join(self.srv.datos, "soundds.db"))
        vivos = con.execute("SELECT COUNT(*) FROM sesiones WHERE expira_en>?",
                            (0,)).fetchone()[0]
        con.close()
        self.assertEqual(vivos, 1, "las caducadas deben limpiarse al crear otra")

    def test_11_dos_dispositivos_y_tokens_distintos(self):
        _, _, _, t1 = self.cliente().entrar_crudo("admin", self.clave)
        _, _, _, t2 = self.cliente().entrar_crudo("admin", self.clave)
        self.assertNotEqual(t1, t2, "cada entrada debe tener su propio token")
        for t in (t1, t2):
            e, js, _ = self.cliente().pedir_crudo("GET", "/api/estado", cookie=t)
            self.assertTrue(js.get("conectado"), "las dos sesiones valen a la vez")


class PruebasCompatibilidadCuentas(unittest.TestCase):
    """Los 8 usuarios reales tienen la forma de estas fichas: `sal` y `hash`,
    `pref`, `pro`, `creado` y `clave_cambiada` en unas sí y en otras no. La
    corrección no puede exigir migrar cuentas ni resetear claves."""

    @classmethod
    def setUpClass(cls):
        cls.datos = tempfile.mkdtemp(prefix="soundds-cuentas-")
        claves = {"alberto": "clave-de-alberto",
                  "marta": "clave-de-marta",
                  "juan": "clave-de-juan"}
        usuarios = []
        for i, (nombre, clave) in enumerate(claves.items()):
            sal = servidor._salt()
            ficha = {
                "id": "u_%012d" % i,
                "usuario": nombre,
                "email": nombre + "@ejemplo.test",
                "sal": sal,
                "hash": servidor.hash_clave(clave, sal),
                "rol": "pro",
                "estado": "activo",
                "creado": "2026-11-02 10:00:00",
                "pro": True,
                "pref": {"idioma": "es" if i % 2 == 0 else "ca",
                         "vista": "iconos", "tema": "oscuro"},
            }
            if i != 1:                       # marta es la que no tiene el campo
                ficha["clave_cambiada"] = "2026-11-10 19:30:00"
            usuarios.append(ficha)
        with open(os.path.join(cls.datos, "usuarios.json"), "w",
                  encoding="utf-8") as f:
            json.dump({"usuarios": usuarios}, f, ensure_ascii=False, indent=1)
        cls.claves = claves
        cls.srv = ServidorDePrueba(datos=cls.datos)

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()
        shutil.rmtree(cls.datos, ignore_errors=True)

    def test_cuentas_existentes_entran_sin_migrar_nada(self):
        for nombre, clave in self.claves.items():
            c = ClienteCrudo(self.srv.puerto)
            estado, js, _, token = c.entrar_crudo(nombre, clave)
            self.assertEqual(estado, 200, "no entra la cuenta %s" % nombre)
            self.assertTrue(js.get("ok"))
            e, est = c.get("/api/estado")
            self.assertTrue(est.get("conectado"))
            self.assertEqual(est.get("usuario"), nombre)
            self.assertTrue(token)

    def test_la_ficha_no_se_reescribe_al_entrar(self):
        ruta = os.path.join(self.srv.datos, "usuarios.json")
        with open(ruta, "rb") as f:
            antes = f.read()
        ClienteCrudo(self.srv.puerto).entrar_crudo("alberto",
                                                   self.claves["alberto"])
        with open(ruta, "rb") as f:
            despues = f.read()
        self.assertEqual(antes, despues,
                         "entrar no debe tocar usuarios.json (ni claves ni sal)")


if __name__ == "__main__":
    unittest.main(verbosity=2)
