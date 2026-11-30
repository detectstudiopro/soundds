"""Guardia del paquete: el JavaScript tiene que PARSEAR antes de desplegarse.

Incidencia del 25/11/2026 (0.26.1): el paquete desplegado traía `js/app.js` con

    function pintarResumenImportacion(T) { ... }   (versión vieja)
    ...
    function pintarResumenImportacion(T) { ... }   (versión nueva)

Eso, en un script normal, es legal. Pero `index.html` carga el fichero como
módulo (`<script type="module">`), y en un módulo las declaraciones de nivel
superior son léxicas: repetir el nombre es un `SyntaxError` que **impide que se
ejecute el fichero entero**. Sin JavaScript, el formulario de acceso hacía su
envío nativo, la página se recargaba y volvía a salir el acceso, sin mensaje.

Estas pruebas existen para que ese paquete no pueda volver a construirse:

1. cada `.js` parsea como módulo (es el modo real con el que se sirve);
2. no hay declaraciones de nivel superior repetidas;
3. el HTML sigue cargando el JS como módulo y el formulario de acceso sigue
   atado a su manejador, con el mensaje de error visible;
4. el cliente de la API sabe distinguir «clave incorrecta» de «sesión
   caducada» (la otra mitad del retorno mudo al acceso).

Uso: python3 -m unittest tests.test_arranque_js -v
"""

import os
import re
import shutil
import subprocess
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JS = os.path.join(BASE, "js")
INDEX = os.path.join(BASE, "index.html")
APP = os.path.join(JS, "app.js")

# Declaraciones que en un módulo comparten espacio léxico y no pueden repetirse.
DECL = re.compile(
    r"^(?:export\s+)?(?:async\s+)?(?:function|class|const|let|var)\s+"
    r"([A-Za-z_$][\w$]*)", re.MULTILINE)


def node_disponible():
    return shutil.which("node") is not None


class PruebasArranqueJS(unittest.TestCase):
    def ficheros_js(self):
        return sorted(os.path.join(JS, f) for f in os.listdir(JS)
                      if f.endswith(".js"))

    def test_01_todos_los_js_parsean_como_modulo(self):
        fallos = []
        if node_disponible():
            for ruta in self.ficheros_js():
                with open(ruta, "rb") as f:
                    fuente = f.read()
                # el mismo modo en que el navegador lo carga (type="module")
                p = subprocess.run([shutil.which("node"), "--input-type=module",
                                    "--check"], input=fuente,
                                   stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT)
                if p.returncode != 0:
                    salida = p.stdout.decode("utf-8", "replace").strip()
                    fallos.append("%s\n%s" % (os.path.basename(ruta), salida))
        else:                                   # sin node: al menos los duplicados
            for ruta in self.ficheros_js():
                with open(ruta, encoding="utf-8") as f:
                    nombres = DECL.findall(f.read())
                repetidos = {n for n in nombres if nombres.count(n) > 1}
                if repetidos:
                    fallos.append("%s: declaraciones repetidas %s"
                                  % (os.path.basename(ruta), sorted(repetidos)))
        self.assertEqual(fallos, [], "\n".join(fallos))

    def test_02_sin_declaraciones_de_nivel_superior_repetidas(self):
        for ruta in self.ficheros_js():
            with open(ruta, encoding="utf-8") as f:
                nombres = DECL.findall(f.read())
            repetidos = sorted({n for n in nombres if nombres.count(n) > 1})
            self.assertEqual(repetidos, [],
                             "%s declara dos veces: %s"
                             % (os.path.basename(ruta), repetidos))

    def test_03_el_html_carga_el_js_como_modulo(self):
        with open(INDEX, encoding="utf-8") as f:
            html = f.read()
        self.assertRegex(html, r'<script\s+type="module"\s+src="js/app\.js',
                         "app.js debe cargarse como módulo (así se sirve)")

    def test_04_el_formulario_de_acceso_sigue_atado(self):
        with open(INDEX, encoding="utf-8") as f:
            html = f.read()
        for ident in ("form-entrar", "campo-usuario", "campo-clave",
                      "error-entrar"):
            self.assertEqual(html.count('id="%s"' % ident), 1,
                             "el HTML debe tener un único #%s" % ident)
        with open(APP, encoding="utf-8") as f:
            js = f.read()
        self.assertIn("$('form-entrar').onsubmit", js,
                      "sin este manejador el formulario recarga la página")
        self.assertIn("err.hidden = false", js,
                      "el error del acceso tiene que poder verse")

    def test_05_clave_incorrecta_no_se_confunde_con_sesion_caducada(self):
        with open(APP, encoding="utf-8") as f:
            js = f.read()
        self.assertIn("sinAcceso", js,
                      "api() debe poder no expulsar al acceso en /api/entrar")
        bloque = js[js.index("$('form-entrar').onsubmit"):
                    js.index("$('ver-clave')")]
        self.assertIn("{ sinAcceso: true }", bloque,
                      "el login debe pedir el cuerpo del 401 para explicarlo")

    def test_06_mostrar_acceso_puede_explicar_el_motivo(self):
        with open(APP, encoding="utf-8") as f:
            js = f.read()
        self.assertIn("function mostrarAcceso(motivo)", js)
        self.assertIn("if (motivo) aviso(motivo, true)", js,
                      "la vuelta al acceso no puede ser muda")

    def test_07_claves_de_idioma_del_acceso_en_es_y_ca(self):
        with open(os.path.join(JS, "i18n.js"), encoding="utf-8") as f:
            i18n = f.read()
        for clave in ("err.sesion", "err.usuarioClave", "err.red"):
            apariciones = i18n.count("'%s'" % clave)
            self.assertEqual(apariciones, 2,
                             "%s debe existir en es y en ca (hay %d)"
                             % (clave, apariciones))


    IMPORTA = re.compile(r"""import\s+\{([^}]+)\}\s+from\s+'([^']+)'""")
    NOMBRE_EXPORT = re.compile(
        r"export\s+(?:async\s+)?(?:function|class|const|let|var)\s+"
        r"([A-Za-z_$][\w$]*)")
    EXPORTS_LISTA = re.compile(r"export\s*\{([^}]*)\}")

    @staticmethod
    def _nombres_exportados(fuente):
        nombres = set(PruebasArranqueJS.NOMBRE_EXPORT.findall(fuente))
        for bloque in PruebasArranqueJS.EXPORTS_LISTA.findall(fuente):
            for trozo in bloque.split(","):
                trozo = trozo.strip()
                if not trozo:
                    continue
                # `X as Y` se importa como Y
                nombres.add(trozo.split(" as ")[-1].strip())
        return nombres

    def test_08_cada_import_apunta_a_un_export_real(self):
        """Incidente del 29/11/2026 (0.26.40): nadie podía entrar en producción.

        `app.js` hacía `import { KaraokePuntos } from './karaoke-puntos.js'`,
        pero ese fichero se carga como script normal y deja el objeto en
        `window`: no tiene `export`. Un import así NO falla al parsear (por eso
        las pruebas de parseo seguían en verde): falla al enlazar, y el
        SyntaxError deja app.js ENTERO sin ejecutarse. Sin manejador, el
        formulario de acceso hacía su envío nativo, la página se recargaba y
        volvía a salir el acceso sin ningún mensaje: ni el de Albert ni el de
        ningún cliente entraban.

        Esta prueba obliga a que cada nombre importado exista de verdad en el
        fichero del que se importa."""
        with open(APP, encoding="utf-8") as f:
            js = f.read()
        faltan = []
        for nombres, origen in self.IMPORTA.findall(js):
            rel = origen.split("?")[0]
            ruta = os.path.normpath(os.path.join(JS, rel))
            self.assertTrue(os.path.exists(ruta),
                            "app.js importa de un fichero que no existe: %s"
                            % origen)
            with open(ruta, encoding="utf-8") as g:
                disponibles = self._nombres_exportados(g.read())
            for trozo in nombres.split(","):
                trozo = trozo.strip()
                if trozo:
                    importado = trozo.split(" as ")[-1].strip()
                    if importado not in disponibles:
                        faltan.append("%s no exporta %s" % (rel, importado))
        self.assertEqual(faltan, [],
                         "import roto(s) — mata app.js entero:\n  "
                         + "\n  ".join(faltan))


if __name__ == "__main__":
    unittest.main(verbosity=2)
