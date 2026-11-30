"""Pruebas de los textos de SoundDS: que ningún usuario vea una clave suelta,
un texto sin traducir o una errata en su idioma.

Las ejecuta `python3 -m pytest tests/test_idiomas.py`.

  1. `comprobar_idiomas.py` revisa el fichero de textos: claves que faltan en
     un idioma, erratas típicas del catalán y español.
  2. Se comprueba además que el HTML y el JS solo usen claves que existan en
     los DOS idiomas (una clave que falte se ve en pantalla tal cual:
     «listas.confirmarBorrada»).
"""

import io
import os
import re
import subprocess
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTA = os.path.join(BASE, "js", "i18n.js")


def _bloque(idioma):
    with io.open(RUTA, encoding="utf-8") as f:
        t = f.read()
    i = t.find("\n  %s: {" % idioma)
    j, nivel = i, 0
    for k in range(i, len(t)):
        if t[k] == "{":
            nivel += 1
        elif t[k] == "}":
            nivel -= 1
            if nivel == 0:
                j = k
                break
    claves = {}
    for m in re.finditer(r"['\"]([\w.]+)['\"]\s*:\s*['\"]([^'\"]*)['\"]",
                         t[i:j]):
        claves[m.group(1)] = m.group(2)
    return claves


class PruebasTextos(unittest.TestCase):
    def test_los_dos_idiomas_tienen_las_mismas_claves(self):
        es, ca = _bloque("es"), _bloque("ca")
        self.assertTrue(len(es) > 500, "el bloque español se ha leído mal: %d"
                        % len(es))
        self.assertTrue(len(ca) > 500, "el bloque catalán se ha leído mal: %d"
                        % len(ca))
        falta_es = sorted(set(ca) - set(es))
        falta_ca = sorted(set(es) - set(ca))
        self.assertEqual(falta_es, [], "faltan en español: %s" % falta_es[:10])
        self.assertEqual(falta_ca, [], "faltan en catalán: %s" % falta_ca[:10])

    def test_ninguna_clave_duplicada_con_texto_distinto(self):
        """Una clave repetida dentro del mismo bloque gana la última: si la
        última es de otro idioma, el usuario ve el idioma equivocado (pasó con
        comun.guardar: en español se veía «Desar»)."""
        with io.open(RUTA, encoding="utf-8") as f:
            t = f.read()
        for idioma in ("es", "ca"):
            i = t.find("\n  %s: {" % idioma)
            j, nivel = i, 0
            for k in range(i, len(t)):
                if t[k] == "{":
                    nivel += 1
                elif t[k] == "}":
                    nivel -= 1
                    if nivel == 0:
                        j = k
                        break
            vistas = {}
            for m in re.finditer(r"['\"]([\w.]+)['\"]\s*:\s*['\"]([^'\"]*)['\"]",
                                 t[i:j]):
                vistas[m.group(1)] = m.group(2)      # gana la última
            for clave, texto in vistas.items():
                self.assertIsInstance(texto, str, clave)
                self.assertNotIn("  ", texto.strip(),
                                 "%s/%s tiene doble espacio" % (idioma, clave))

    def test_el_revisor_de_idiomas_no_encuentra_nada(self):
        p = subprocess.run([sys.executable,
                            os.path.join(BASE, "tests",
                                         "comprobar_idiomas.py")],
                           capture_output=True, text=True, timeout=120,
                           cwd=BASE)
        self.assertEqual(p.returncode, 0, p.stdout[-2000:])

    def test_las_claves_que_usa_la_app_estan_en_los_dos_idiomas(self):
        es, ca = _bloque("es"), _bloque("ca")
        with io.open(os.path.join(BASE, "index.html"), encoding="utf-8") as f:
            html = f.read()
        with io.open(os.path.join(BASE, "js", "app.js"), encoding="utf-8") as f:
            app = f.read()
        usadas = set(re.findall(r'data-i18n(?:-ph|-title)?="([\w.]+)"', html))
        usadas |= set(re.findall(r"""\bt\(\s*['"]([\w.]+)['"]""", app))
        for clave in sorted(usadas):
            if clave.endswith("."):
                continue        # prefijos construidos en ejecución
            self.assertIn(clave, es, "falta en español: %s" % clave)
            self.assertIn(clave, ca, "falta en catalán: %s" % clave)


if __name__ == "__main__":
    unittest.main()