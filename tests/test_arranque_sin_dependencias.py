"""El servidor debe ARRANCAR aunque falten dependencias opcionales.

Lo que pasó en producción el 23/11/2026: `motor/auth_microsoft.py` importaba
`cryptography` a nivel de módulo. Ese módulo lo importa `servidor.py` al
arrancar, así que en un sistema sin la biblioteca el servidor no levantaba:
**502 Bad Gateway y los usuarios fuera**. No es un fallo de Microsoft: es un
fallo de arranque, y por eso se prueba aquí y no en las pruebas de OAuth.

`cryptography` solo hace falta para verificar la firma de los tokens de
Microsoft, que es una función concreta. SoundDS no la necesita para arrancar.

Uso: python3 -m unittest tests.test_arranque_sin_dependencias
"""

import os
import subprocess
import sys
import tempfile
import atexit
import shutil
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Código que se ejecuta EN UN SUBPROCESO: así se prueba el arranque real, con
# el import bloqueado de verdad, sin contaminar el proceso de la suite.
PROBADOR = r'''
import atexit
import importlib.abc
import os
import shutil
import sys
import tempfile


class SinCrypto(importlib.abc.MetaPathFinder):
    """Bloquea `cryptography` como si el sistema no la tuviera."""

    def find_spec(self, name, path=None, target=None):
        if name == "cryptography" or name.startswith("cryptography."):
            raise ImportError("cryptography no está (simulado)")
        return None


sys.meta_path.insert(0, SinCrypto())
os.environ["SOUNDDS_DATOS"] = tempfile.mkdtemp(prefix="soundds-sin-dep-")
atexit.register(shutil.rmtree, os.environ["SOUNDDS_DATOS"], ignore_errors=True)
sys.path.insert(0, %(base)r)
sys.argv = ["servidor.py", "0"]

import servidor
print("SERVIDOR_IMPORTA", servidor.version())

import motor.auth_microsoft as am
print("CRYPTO_DISPONIBLE", am.CRYPTO_DISPONIBLE)

if am.CRYPTO_DISPONIBLE:
    print("FALLA: la dependencia no se bloqueó, la prueba no vale")
    sys.exit(2)

# El módulo carga y su función dice POR QUÉ no puede, en vez de reventar.
class NucleoFalso:
    def usuario_por_email(self, correo):
        return None


a = am.AdaptadorMicrosoft(NucleoFalso(), "https://ejemplo.invalido/callback")
try:
    a._validar_id_token("aaa.bbb.ccc")
    print("FALLA: dio por bueno un token sin poder verificar la firma")
    sys.exit(3)
except ValueError as e:
    print("RECHAZA_CON_MOTIVO", str(e)[:80])
    print("TODO_OK")
'''


class PruebasArranqueSinDependencias(unittest.TestCase):
    def test_el_servidor_arranca_sin_cryptography(self):
        """Sin `cryptography` el servidor IMPORTA y arranca igual.

        Es la regresión exacta que dejó producción en 502: si esto falla, la
        aplicación no levanta en un sistema sin esa biblioteca."""
        codigo = PROBADOR % {"base": BASE}
        p = subprocess.run([sys.executable, "-c", codigo],
                           capture_output=True, text=True, timeout=120,
                           cwd=BASE)
        self.assertIn("SERVIDOR_IMPORTA", p.stdout,
                      "el servidor no importa sin cryptography:\n%s\n%s"
                      % (p.stdout[-1500:], p.stderr[-1500:]))
        self.assertIn("CRYPTO_DISPONIBLE False", p.stdout,
                      "la dependencia opcional no quedó marcada como ausente")
        self.assertIn("RECHAZA_CON_MOTIVO", p.stdout,
                      "no se explica por qué no se puede verificar el token")
        self.assertIn("TODO_OK", p.stdout)
        self.assertNotIn("FALLA", p.stdout)

    def test_servidor_no_importa_nada_raro_al_arrancar(self):
        """Ninguna dependencia externa OBLIGATORIA al arrancar.

        `yt_dlp` viaje dentro del paquete y `cryptography` se importa de forma
        opcional (dentro de un `try`), así que ninguna de las dos tumba el
        arranque. Lo que esta prueba persigue es lo otro: que aparezca un
        import obligatorio de una biblioteca que no está en el servidor, que
        es exactamente lo que dejó producción en 502."""
        import ast
        stdlib = set(sys.stdlib_module_names)
        permitidas = {"motor", "yt_dlp"}       # propias o empaquetadas

        def modulos_de(nodo):
            if isinstance(nodo, ast.Import):
                return [a.name.split(".")[0] for a in nodo.names]
            if isinstance(nodo, ast.ImportFrom) and nodo.module and nodo.level == 0:
                return [nodo.module.split(".")[0]]
            return []

        obligatorios = set()
        for raiz, _dirs, ficheros in os.walk(os.path.join(BASE, "motor")):
            # Lo VENDIDO no es código nuestro: yt-dlp, las librerías de
            # SoundCloud (motor/sc_v2), youtubei.js y NewPipe viajan en el
            # paquete y traen sus propios imports (03/12/2026).
            if any(v in raiz for v in ("yt_dlp", "sc_v2", "youtubei", "newpipe")):
                continue
            for f in ficheros:
                if not f.endswith(".py"):
                    continue
                ruta = os.path.join(raiz, f)
                arbol = ast.parse(open(ruta, encoding="utf-8").read())
                # Los imports que están DENTRO de un try son opcionales: si la
                # biblioteca no está, el código sigue.
                opcionales = set()
                for intento in ast.walk(arbol):
                    if isinstance(intento, ast.Try):
                        for dentro in intento.body:
                            for n in ast.walk(dentro):
                                opcionales.update(modulos_de(n))
                for n in ast.walk(arbol):
                    for m in modulos_de(n):
                        if m in stdlib or m in permitidas or m in opcionales:
                            continue
                        obligatorios.add("%s ← %s" % (ruta.replace(BASE, ""), m))

        self.assertEqual(obligatorios, set(),
                         "imports externos OBLIGATORIOS (tumbarían el "
                         "arranque): %s" % ", ".join(sorted(obligatorios)))


if __name__ == "__main__":
    unittest.main(verbosity=2)