"""Ningún import local puede ensombrecer a uno del módulo.

Fallo real del 02/12/2026: al añadir una ruta nueva se puso
`from motor import fuentes` DENTRO de `_api`. Eso convierte `fuentes` en
variable local de toda la función, y el buscador —que usa el `fuentes` del
módulo, importado arriba del todo— reventaba con:

    UnboundLocalError: cannot access local variable 'fuentes'

El síntoma era terrible y poco explicable: el servidor cerraba la conexión en
cualquier búsqueda, y las pruebas de privacidad y de búsqueda se ponían en
rojo sin que hubiera nada roto en el buscador.

Aquí queda fijado con el árbol de sintaxis: si un nombre ya se importa en el
módulo, ninguna función puede volver a importarlo.

Uso: python3 -m unittest tests.test_imports_locales -v
"""

import ast
import os
import re
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTA = os.path.join(BASE, "servidor.py")


def _nombres_import(nodo):
    """Los nombres que deja un `import` / `from … import …`."""
    fuera = []
    for a in nodo.names:
        if nodo is not None and isinstance(nodo, ast.ImportFrom):
            fuera.append(a.asname or a.name)
        else:
            fuera.append((a.asname or a.name).split(".")[0])
    return fuera


class PruebasImportsLocales(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(RUTA, encoding="utf-8") as f:
            cls.arbol = ast.parse(f.read(), RUTA)
        cls.del_modulo = set()
        for nodo in cls.arbol.body:
            if isinstance(nodo, ast.Import):
                cls.del_modulo.update(_nombres_import(nodo))
            elif isinstance(nodo, ast.ImportFrom):
                cls.del_modulo.update(_nombres_import(nodo))

    def test_ningun_import_local_ensombrece_al_del_modulo(self):
        fallos = []
        for nodo in ast.walk(self.arbol):
            if not isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for sub in ast.walk(nodo):
                # Solo los «from X import Y» son peligrosos: hacen que Y sea
                # LOCAL de la función entera y ensombrecen al del módulo. Un
                # «import smtplib» a secas dentro de una función es normal y
                # no rompe nada (el nombre se busca igual).
                if not isinstance(sub, ast.ImportFrom):
                    continue
                repetidos = [n for n in _nombres_import(sub)
                             if n in self.del_modulo]
                for n in repetidos:
                    fallos.append("%s (línea %d) hace «from … import %s» y "
                                  "%s ya está en el módulo: se vuelve local y "
                                  "el resto de la función pierde el del "
                                  "módulo" % (nodo.name, sub.lineno, n, n))
        self.assertEqual(fallos, [], "\n".join(fallos[:6]))

    def test_el_buscador_usa_el_fuentes_del_modulo(self):
        """La comprobación que importa, dicha con palabras: dentro de `_api`
        no hay ni un `from motor import fuentes`."""
        with open(RUTA, encoding="utf-8") as f:
            texto = f.read()
        i = texto.index("def _api(")
        j = texto.index("\nclass ", i)
        # sin comentarios: si no, explicar el fallo en un comentario cuenta
        # como tenerlo otra vez
        bloque = re.sub(r"#[^\n]*", "", texto[i:j])
        self.assertNotIn("from motor import fuentes", bloque)
        # y el módulo sí lo tiene, que para algo está
        self.assertIn("from motor import fuentes", texto[:texto.index("def ")])


if __name__ == "__main__":
    unittest.main()