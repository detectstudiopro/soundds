#!/usr/bin/env python3
"""Pruebas de las mejoras del 10/12/2026 por la tarde (2.2.23).

1. Los TEMAS: el fichero css/temas.css existe, define los cinco temas con las
   variables de color que la app usa, y va cargado el ÚLTIMO en index.html
   (si no, no pisa a v3.css).
2. El FILTRO POR PAÍS de las radios del mundo existe en el cliente y se
   alimenta de los datos que ya manda el servidor.
3. «Sorpréndeme con una década» existe y elige entre las décadas de verdad.

Uso: python3 -m pytest tests/test_temas_y_radios.py -v
"""

import os
import re
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TEMAS = ("noche", "vinilo", "neon", "papel", "contraste", "nadal", "llati",
         "classic", "rock", "cinema", "modernista")


class PruebasTemas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(BASE, "css", "temas.css"), encoding="utf-8") as f:
            cls.css = f.read()
        with open(os.path.join(BASE, "index.html"), encoding="utf-8") as f:
            cls.html = f.read()
        with open(os.path.join(BASE, "js", "app.js"), encoding="utf-8") as f:
            cls.app = f.read()

    def test_estan_los_cinco_temas(self):
        for tema in TEMAS:
            self.assertIn(':root[data-tema="%s"]' % tema, self.css, tema)

    def test_cada_tema_pone_los_colores_de_la_app(self):
        """Si un tema no cambia --fondo/--texto/--acento, no se nota."""
        for tema in TEMAS:
            bloque = self.css[self.css.index(':root[data-tema="%s"]' % tema) :]
            bloque = bloque[: bloque.index("}")]
            for variable in ("--fondo", "--texto", "--acento", "--tarjeta"):
                self.assertIn(
                    variable, bloque, "el tema %s no cambia %s" % (tema, variable)
                )

    def test_el_tema_claro_aclara_el_fondo(self):
        """El claro tiene que ser claro: si no, es el oscuro con otro nombre."""
        i = self.css.index(':root[data-tema="papel"]')
        bloque = self.css[i : self.css.index("}", i)]
        fondo = re.search(r"--fondo:\s*#([0-9a-fA-F]{6})", bloque)
        self.assertTrue(fondo, "el tema papel no tiene --fondo")
        claro = all(int(fondo.group(1)[k : k + 2], 16) > 200 for k in (0, 2, 4))
        self.assertTrue(
            claro, "el fondo del tema papel no es claro: #%s" % fondo.group(1)
        )

    def test_el_tema_de_contraste_tiene_bordes_fuertes(self):
        i = self.css.index(':root[data-tema="contraste"]')
        bloque = self.css[i : self.css.index("}", i)]
        self.assertIn("--borde:", bloque)
        borde = re.search(r"--borde:\s*rgba\([^)]*\)", bloque)
        # un borde marcado: la última cifra alta (0,45 o más)
        cifras = re.findall(r"[\d.]+", borde.group(0))
        self.assertGreaterEqual(float(cifras[-1]), 0.4, borde.group(0))

    def test_el_fichero_va_el_ultimo(self):
        """Si no, v3.css manda más que el tema y no se cambia nada."""
        csss = re.findall(r'href="(css/[^"]+\.css[^"]*)"', self.html)
        self.assertTrue(csss, "no hay hojas de estilo en index.html")
        self.assertEqual(csss[-1].split("?")[0], "css/temas.css", csss)

    def test_el_cliente_elige_y_guarda_el_tema(self):
        for pieza in (
            "TEMAS = [",
            "function temaAplicar",
            "function temaGuardar",
            "function temaVolver",
            "temaAlEntrar()",
            "api('/api/preferencias'",
        ):
            self.assertIn(pieza, self.app, pieza)

    def test_el_cielo_se_enciende_y_apaga_con_el_tema(self):
        """El cielo (estrellas, luna o nieve) es un módulo suelto."""
        with open(os.path.join(BASE, "js", "cielo.js"), encoding="utf-8") as f:
            cielo = f.read()
        self.assertIn("tema === 'nadal'", cielo)
        self.assertIn("prefers-reduced-motion", cielo)
        # se apaga con los demás temas: si no, gasta batería de gratis
        self.assertIn("export function cieloParar", cielo)
        # y la app la engancha al cambiar de tema
        self.assertIn("cieloAlCambiarTema()", self.app)

    def test_la_segunda_familia_de_colores_sigue_al_tema(self):
        """Las pantallas del centro usan --x-*, no --fondo.

        Incidencia del 10/12/2026: los temas solo cambiaban la barra de arriba
        y la de abajo, y el centro se quedaba oscuro."""
        css = self.css
        i = css.index(":root[data-tema] {")
        bloque = css[i: css.index("}", i)]
        for variable in ("--x-fondo", "--x-texto", "--x-texto-suave",
                         "--x-superficie", "--x-borde", "--x-neon"):
            self.assertIn(variable, bloque, variable)
        # y se derivan de la primera familia, no de valores nuevos a pincho
        self.assertIn("--x-fondo: var(--fondo)", bloque)
        self.assertIn("--x-texto: var(--texto)", bloque)

    def test_el_texto_blanco_sobre_el_fondo_se_cambia_en_claro(self):
        """En un tema claro, el texto blanco a pincho queda invisible."""
        css = self.css
        for selector in (".v3-s-nombre", ".v3-sep", ".v3-rect", ".v3-cuadro",
                         ".v3-artista"):
            self.assertIn(':root[data-tema="papel"] %s' % selector, css,
                         selector)

    def test_la_lista_de_texto_blanco_no_arrastra_basura(self):
        """El bloque se genera con un script: si vuelve a meter comentarios
        dentro de los selectores, la regla entera se invalida y no pinta."""
        inicio = self.css.index(":root[data-tema=\"papel\"] .v3-s-nombre")
        # recoger la lista completa de selectores hasta la llave
        lista = self.css[inicio: self.css.index("}", inicio)]
        for linea in lista.split(","):
            sel = linea.strip()
            if not sel or sel.startswith("/*"):
                continue
            self.assertNotIn("/*", sel, "selector con comentario: " + sel[:60])
            self.assertNotIn("/", sel.split(" ")[0].replace(":root", "", 1)
                             if False else sel.replace(":root", ""),
                             "selector raro: " + sel[:60])

    def test_el_reproductor_sigue_al_tema(self):
        """El minirreproductor tenía un fondo oscuro a pincho que pisaba al
        del tema: con el claro se quedaba oscuro y no se veían los botones
        (Albert, 10/12/2026)."""
        css = self.css
        self.assertIn(":root[data-tema] .player {", css)
        i = css.index(":root[data-tema] .player {")
        bloque = css[i: css.index("}", i)]
        self.assertIn("background: var(--panel-solido)", bloque)
        # el botón de jugar lleva degradado: su tinta es la del acento
        self.assertIn(".player-btn.player-play", css)

    def test_el_texto_sobre_foto_se_queda_blanco(self):
        """En claro, lo que va sobre una foto con velo oscuro no se invierte."""
        css = self.css
        i = css.index("Los textos que van sobre una FOTO")
        bloque = css[i:]
        self.assertIn(':root[data-tema="papel"] .v3-hero .v3-h-tit', bloque)
        self.assertIn("color: #ffffff", bloque)

    def test_el_tema_se_aplica_antes_de_pintar(self):
        """Si no, la app parpadea en el tema de siempre al entrar."""
        i = self.app.index("function entrar() {")
        bloque = self.app[i : i + 2000]
        self.assertIn("temaAlEntrar()", bloque)

    def test_cerrar_sin_guardar_descarta_la_vista_previa(self):
        i = self.app.index("$('config-cerrar').onclick")
        bloque = self.app[i : i + 700]
        self.assertIn("temaVolver()", bloque)


class PruebasRadiosPorPais(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(BASE, "js", "app.js"), encoding="utf-8") as f:
            cls.app = f.read()
        with open(os.path.join(BASE, "index.html"), encoding="utf-8") as f:
            cls.html = f.read()

    def test_existe_la_caja_y_el_filtro(self):
        self.assertIn('id="rad-paises"', self.html)
        self.assertIn("function radPintarPaises", self.app)
        self.assertIn("function radPaisNombre", self.app)
        # el filtro se aplica a las categorías y a la caja de filtrar
        self.assertIn("radPaisNombre(e) === radPais", self.app)

    def test_los_nombres_largos_se_acortan(self):
        """«The United States Of America» no cabe en un móvil."""
        i = self.app.index("const cortos = {")
        bloque = self.app[i : self.app.index("}", i)]
        self.assertIn("'The United States Of America':", bloque)
        self.assertIn("Estados Unidos", bloque)

    def test_al_salir_del_mundo_se_quita_el_pais(self):
        i = self.app.index("radAmbito = nuevo;")
        bloque = self.app[i : i + 400]
        self.assertIn("radPais = ''", bloque)


class PruebasSorprendemeDecada(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(BASE, "js", "app.js"), encoding="utf-8") as f:
            cls.app = f.read()
        with open(os.path.join(BASE, "index.html"), encoding="utf-8") as f:
            cls.html = f.read()
        with open(os.path.join(BASE, "js", "i18n.js"), encoding="utf-8") as f:
            cls.i18n = f.read()

    def test_existe_el_boton_y_la_funcion(self):
        self.assertIn('id="salto-sorpresa"', self.html)
        self.assertIn("function saltoSorprendeme", self.app)
        self.assertIn("$('salto-sorpresa')", self.app)

    def test_elige_una_decada_de_verdad(self):
        i = self.app.index("function saltoSorprendeme")
        bloque = self.app[i : self.app.index("}", i) + 1]
        self.assertIn("DECADAS[", bloque)

    def test_los_textos_estan_en_los_dos_idiomas(self):
        for clave in ("salto.sorpresaBtn", "salto.sorpresa"):
            self.assertGreaterEqual(self.i18n.count("'%s'" % clave), 2, clave)


class PruebasNieveRedonda(unittest.TestCase):
    """La incidencia del 10/12/2026: «son cosas alargadas que no se parecen a
    nieve». El lienzo se estiraba porque no tenía sus píxeles puestos."""

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(BASE, "js", "cielo.js"), encoding="utf-8") as f:
            cls.cielo = f.read()

    def test_la_luna_tiene_relieve(self):
        """No es un foco: maria y crateres con sombra y luz (Albert,
        10/12/2026)."""
        self.assertIn("maria", self.cielo)
        self.assertIn("crateres", self.cielo)
        # cada crater se pinta dos veces: sombra y pared iluminada
        self.assertGreaterEqual(self.cielo.count("pincelCielo.fillStyle"), 6)

    def test_las_estrellas_parpadean(self):
        self.assertIn("Math.sin", self.cielo)
        self.assertIn("fase", self.cielo)

    def test_el_lienzo_coge_sus_pixeles(self):
        self.assertIn("lonaCielo.width", self.cielo)
        self.assertIn("lonaCielo.height", self.cielo)

    def test_usa_la_densidad_de_la_pantalla(self):
        """Si no, en un móvil el borde del copo se ve dentado."""
        self.assertIn("devicePixelRatio", self.cielo)
        self.assertIn("setTransform", self.cielo)

    def test_se_vuelve_a_medir_al_girar(self):
        self.assertIn("addEventListener('resize'", self.cielo)


if __name__ == "__main__":
    unittest.main()
