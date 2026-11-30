"""Guardia del servidor: cada ruta de la API tiene que TERMINAR con `return`.

Incidencia del 29/11/2026 (0.26.35): las rutas `/api/medir` y `/api/dj`
respondían bien y seguían ejecutando. Como no había `return`, el código
seguía hasta el final de `_api`, que contesta «ruta desconocida» con un 404…
EN LA MISMA CONEXIÓN. El servidor es HTTP/1.1 con keep-alive, así que esos
bytes de más se quedaban en el socket y la SIGUIENTE petición del navegador se
encontraba con esa respuesta vieja en lugar de la suya: fallos raros y
silenciosos en el cliente.

El log lo delataba: cada `POST /api/medir` salía por duplicado, un 200 y un 404.

Esta prueba revisa el fichero entero: si una ruta no acaba en `return` (o
`continue`/`break`), el paquete no se construye.

Uso: python3 -m unittest tests.test_rutas_return -v
"""

import os
import re
import unittest

RUTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "servidor.py")

BLOQUE = re.compile(r"^        if ruta == \"([^\"]+)\":")


class PruebasReturnRutas(unittest.TestCase):
    """Cada bloque `if ruta == ...` debe terminar devolviendo el control."""

    def _bloques(self):
        with open(RUTA, encoding="utf-8") as f:
            lineas = f.read().splitlines()
        inicios = [i for i, l in enumerate(lineas) if BLOQUE.match(l)]
        out = []
        for a in inicios:
            # El bloque acaba en la primera línea que vuelve al indentado de
            # las rutas (8 espacios): lo de después ya es otra cosa.
            b = a + 1
            while b < len(lineas):
                l = lineas[b]
                if l.strip() and not l.startswith("            "):
                    break
                b += 1
            trozo = lineas[a:b]
            ruta = BLOQUE.match(trozo[0]).group(1)
            utiles = [l.strip() for l in trozo[1:]
                      if l.strip() and not l.strip().startswith("#")]
            if utiles:
                out.append((ruta, utiles[-1]))
        return out

    def test_cada_ruta_devuelve_el_control(self):
        malas = []
        for ruta, ultima in self._bloques():
            if not (ultima == "return" or ultima.startswith("return ")
                    or ultima.startswith("continue")
                    or ultima.startswith("break")):
                malas.append("%s -> %s" % (ruta, ultima[:60]))
        self.assertEqual(malas, [],
                         "rutas que siguen ejecutando tras responder "
                         "(respuesta duplicada en la misma conexión):\n  "
                         + "\n  ".join(malas))

    def test_las_rutas_del_incidente_devuelven(self):
        """Las dos que ya rompieron, comprobadas una a una."""
        for ruta in ("/api/medir", "/api/dj"):
            encontrada = [u for r, u in self._bloques() if r == ruta]
            self.assertTrue(encontrada, "no encuentro la ruta %s" % ruta)
            self.assertTrue(encontrada[0].startswith("return"),
                            "%s sigue sin return" % ruta)


if __name__ == "__main__":
    unittest.main(verbosity=2)