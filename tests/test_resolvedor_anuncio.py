"""Regresión: el anuncio del resolvedor de casa.

El 08/12/2026 el servidor se desplegó con la ruta `/api/resolver-casa-auto`
escribiendo `fuentes._CASA_NO_RESPONDE` y `fuentes._CASA_FALLOS`, que no son
de `fuentes` sino del propio servidor. El AttributeError mataba la petición,
el proxy contestaba 502 y el resolvedor de casa NUNCA conseguía anunciar su
dirección: sin ella, YouTube estrangulaba la IP del servidor y la música se
paraba (el panel lo vio y avisó por correo).

Este prueba, sin servidor y sin red:

  1. los dos nombres existen en el servidor, donde tiene que estar el estado
     del gancho;
  2. en el texto de la ruta NO quedan escritos con el prefijo `fuentes.`;
  3. cada módulo que el servidor importa tiene los atributos que usa (la
     misma auditoría que encontró el fallo, pero automatizada).
"""

import io
import os
import re
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)


class PruebasAnuncioResolvedor(unittest.TestCase):
    def setUp(self):
        with io.open(os.path.join(BASE, "servidor.py"), encoding="utf-8") as f:
            self.texto = f.read()

    def test_el_estado_del_gancho_esta_en_el_servidor(self):
        for nombre in ("_CASA_NO_RESPONDE", "_CASA_FALLOS"):
            self.assertIn(
                nombre + " = ",
                self.texto,
                "falta declarar %s en el servidor" % nombre,
            )

    def test_la_ruta_no_los_escribe_prefijados(self):
        # el trozo de la ruta, para no marcar otras partes del fichero
        i = self.texto.find('if ruta == "/api/resolver-casa-auto"')
        self.assertGreater(i, 0, "no encuentro la ruta del anuncio")
        trozo = self.texto[i : i + 2000]
        for nombre in ("_CASA_NO_RESPONDE", "_CASA_FALLOS"):
            self.assertNotIn(
                "fuentes." + nombre,
                trozo,
                "la ruta sigue escribiendo fuentes.%s: revienta con 502" % nombre,
            )

    def test_los_modulos_importados_tienen_lo_que_se_usa(self):
        """La auditoría que encontró el fallo, hecha prueba: cada
        `modulo.atributo` que usa el servidor tiene que existir de verdad."""
        import importlib

        pares = {}
        for m in re.finditer(
            r"^from\s+(motor[\w.]*)\s+import\s+([\w, ]+)",
            self.texto,
            re.M,
        ):
            ruta = m.group(1).rstrip(".")
            for nombre in m.group(2).split(","):
                nombre = nombre.strip()
                if nombre:
                    pares[nombre] = ruta

        faltan = []
        for nombre, ruta in pares.items():
            obj = None
            for intento in ("%s.%s" % (ruta, nombre), ruta):
                try:
                    mod = importlib.import_module(intento)
                    if hasattr(mod, nombre):
                        obj = getattr(mod, nombre)
                        break
                except Exception:
                    continue
            if obj is None or isinstance(obj, type):
                continue
            for m in re.finditer(
                r"\b%s\.([A-Za-z_]\w*)" % re.escape(nombre), self.texto
            ):
                if not hasattr(obj, m.group(1)):
                    faltan.append("%s.%s" % (nombre, m.group(1)))
        # se ignoran los que salen en comentarios (motor/enlaces.py)
        faltan = [f for f in faltan if not f.endswith(".py")]
        self.assertEqual(faltan, [], "atributos que no existen: %s" % faltan)


if __name__ == "__main__":
    unittest.main()
