"""Comprobación rápima de sintaxis de los ficheros tocados esta noche.

No hace pruebas funcionales: solo demuestra que nada está roto de forma que
ni siquiera se pueda importar. Lo ejecuta Albert con:

    python3 tests/verificar_noche.py
"""

import ast
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PUNTUALES = [
    "servidor.py",
    "motor/fuentes.py",
    "motor/hitos.py",
    "motor/radar.py",
    "motor/memoria.py",
    "tests/test_fichas_artista_album.py",
    "tests/test_importar_archivo.py",
    "tests/test_hitos.py",
]

fallos = 0
for f in PUNTUALES:
    ruta = os.path.join(BASE, f)
    try:
        with open(ruta, encoding="utf-8") as fh:
            ast.parse(fh.read())
        print("  OK   %s" % f)
    except SyntaxError as e:
        print("  FALLA %s → línea %s: %s" % (f, e.lineno, e.msg))
        fallos += 1
    except Exception as e:
        print("  FALLA %s → %s" % (f, e))
        fallos += 1

print()
if fallos:
    print("%d ficheros con problemas de sintaxis." % fallos)
    sys.exit(1)
print("Sintaxis correcta en los %d ficheros." % len(PUNTUALES))