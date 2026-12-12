#!/usr/bin/env python3
"""Servidor de simulación: un SoundDS de verdad, pero aparte.

Arranca `servidor.py` con SU PROPIO directorio de datos (SOUNDDS_DATOS), así
que nada de lo que pase aquí toca los datos reales. El simulador habla con él
por HTTP exactamente igual que lo hace la app: entrando con galleta de sesión
y llamando a los mismos endpoints.
"""

import http.client
import json
import os
import secrets
import socket
import subprocess
import sys
import threading
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVIDOR = os.path.join(BASE, "servidor.py")
sys.path.insert(0, BASE)


def puerto_libre():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class ServidorSim:
    """Un servidor SoundDS real con su directorio de datos aislado."""

    def __init__(self, datos):
        self.datos = datos
        os.makedirs(datos, exist_ok=True)
        self.puerto = puerto_libre()
        self.clave_admin = "admin-" + secrets.token_hex(6)
        # Tres cosas separan este servidor del de casa y lo hacen seguro para
        # simular:
        #   SOUNDDS_DATOS      → su propia base de datos y sus propios usuarios.
        #   SOUNDDS_MODO_SIMULADO → todo lo que se guarde queda marcado como
        #                          «simulado», distinguible y borrable aparte.
        #   SOUNDDS_ADMIN_*    → el administrador se crea con una clave conocida
        #                          por el simulador, sin que viaje por la red.
        env = dict(os.environ, SOUNDDS_DATOS=self.datos,
                   SOUNDDS_MODO_SIMULADO="1",
                   SOUNDDS_ADMIN_USUARIO="admin",
                   SOUNDDS_ADMIN_CLAVE=self.clave_admin,
                   PYTHONUNBUFFERED="1")
        self.proc = subprocess.Popen(
            [sys.executable, SERVIDOR, str(self.puerto)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, env=env, cwd=BASE)
        self._hilo = threading.Thread(target=self._vaciar_salida, daemon=True)
        self._hilo.start()
        self._esperar_listo()
        # El administrador lo crea el servidor en su primer arranque con la
        # clave que le hemos dicho. No se registra por la vía pública: esa
        # solo crea cuentas «familiar», y la administración necesita el rol.
        self.galleta_admin = self.entrar("admin", self.clave_admin)

    def _vaciar_salida(self):
        try:
            for _ in self.proc.stdout:
                pass
        except Exception:
            pass

    def _hay_puerto(self):
        try:
            c = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=3)
            c.request("GET", "/api/salud")
            r = c.getresponse()
            r.read()
            c.close()
            return r.status == 200
        except Exception:
            return False

    def _esperar_listo(self, segundos=30):
        fin = time.time() + segundos
        while time.time() < fin:
            if self._hay_puerto():
                return
            if self.proc.poll() is not None:
                raise RuntimeError("el servidor de simulación murió al arrancar")
            time.sleep(0.15)
        raise RuntimeError("el servidor de simulación no arrancó")

    def pedir(self, metodo, ruta, cuerpo=None, galleta=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=60)
        cab = {}
        if galleta:
            cab["Cookie"] = galleta
        datos = None
        if cuerpo is not None:
            datos = json.dumps(cuerpo)
            cab["Content-Type"] = "application/json"
        try:
            conn.request(metodo, ruta, body=datos, headers=cab)
            r = conn.getresponse()
            crudo = r.read().decode("utf-8")
            cookie = r.getheader("Set-Cookie")
            try:
                js = json.loads(crudo)
            except Exception:
                js = {"_crudo": crudo[:300]}
            return r.status, js, (cookie.split(";")[0] if cookie else None)
        finally:
            conn.close()

    def get(self, ruta, galleta=None):
        return self.pedir("GET", ruta, galleta=galleta)

    def post(self, ruta, cuerpo=None, galleta=None):
        return self.pedir("POST", ruta, cuerpo=cuerpo, galleta=galleta)

    def entrar(self, usuario, clave):
        st, js, cookie = self.post("/api/entrar",
                                    {"usuario": usuario, "clave": clave})
        assert st == 200, "no se pudo entrar: %s" % js
        assert cookie, "no llegó la galleta de sesión"
        return cookie

    def registrar(self, usuario, clave):
        """Crea una cuenta por el endpoint público (rol familiar siempre)."""
        return self.post("/api/registrar",
                         {"usuario": usuario, "clave": clave, "email": ""})

    def parar(self):
        try:
            self.proc.terminate()
            self.proc.wait(timeout=8)
        except Exception:
            try:
                self.proc.kill()
            except Exception:
                pass