#!/usr/bin/env python3
"""Regenera las texturas de los temes Clàssic y Modernista de css/temas.css.

Dos texturas hechas a mano (SVG generado, data-URI dentro del CSS):

  1. CLÀSSIC — «el camino de baldosas del Mago de Oz, pero de partitura»:
     una carretera de pentagramas que serpentea hasta el horizonte y la
     recorren NOTAS DE VERDAD (cabezas elípticas inclinadas, plicas, corcheas
     con banderines y semicorcheas con plicas dobles). Papel sepia.

  2. MODERNISTA — Gaudí de verdad, estilo Park Güell / Pedrera: mosaico
     trencadís de teselas irregulares con junta oscura, bandas onduladas
     (como la piedra de la Pedrera), rosetas radiales y fragmentos
     semicirculares encajados. Paleta: turquesa, azul cobalto, verde cardo,
     ocre, amarillo miel, verde oliva.

Uso:  python3 utilidades/rehacer-texturas.py [--vista]
      (--vista escribe ficheros SVG sueltos para mirarlos antes de inyectar)
"""

import io
import os
import random
import re
import sys

RUTA = "css/temas.css"

# ---------------------------------------------------------------- paleta Gaudí
TURRQUESA = "#3fb8a8"
AZUL = "#2e6fb7"
COBALTO = "#4a6fd4"
VERDE_CARDO = "#7a9a4f"
OLIVA = "#8a8f3c"
OCRE = "#c69a3c"
AMARILLO = "#e0bb44"
CREMA = "#e8dfc8"


def codificar(svg):
    """Data-URI mínimo y segura para CSS (comillas simples dentro)."""
    return (
        svg.replace("\n", "")
        .replace("#", "%23")
        .replace("'", "\\'")
        .replace(" ", "%20")
    )


def cabecera(w, h):
    return (
        "<svg xmlns='http://www.w3.org/2000/svg' width='%d' height='%d' "
        "viewBox='0 0 %d %d' preserveAspectRatio='xMidYMid slice'>" % (w, h, w, h)
    )


# ==================================================================== CLÀSSIC
def partitura():
    """Camino de baldosas de pentagrama (Mago de Oz) con notas de verdad.

    Cinco líneas por tramo que convergen hacia el horizonte, soldadas en
    diagonal para que se lean como baldosas de un camino; sobre ellas, notas
    de verdad: cabeza elíptica inclinada, plica, corchea con banderín.
    """
    import math

    random.seed(1911)
    W, H = 1200, 800
    tinta = "#7a5a28"
    oro = "#c9a35a"
    p = [cabecera(W, H)]

    # papel envejecido: manchas muy suaves
    p.append(
        "<radialGradient id='pap' cx='.5' cy='.55' r='.85'>"
        "<stop offset='0' stop-color='#f5ead0' stop-opacity='.55'/>"
        "<stop offset='1' stop-color='#e0cba0' stop-opacity='.08'/></radialGradient>"
    )
    p.append("<rect width='%d' height='%d' fill='url(#pap)'/>" % (W, H))

    def camino_x(t, k):
        """Centro del camino: serpentea y se cierra hacia el horizonte."""
        return W * 0.5 + (70 + 110 * (1 - t)) * math.sin(k * 0.8) * (1 - t * 0.55)

    # ---- el camino: seis tramos de pentagrama, de abajo (ancho) al
    # horizonte (estrecho), cada uno girado y soldado al siguiente ----
    tramos = 7
    for i in range(tramos):
        t = i / float(tramos - 1)
        y = H + 60 - i * 150
        ancho = 640 * (1 - 0.78 * t)
        sep = 82 * (1 - 0.62 * t)
        xc = camino_x(t, i)
        g = []
        for li in range(5):
            yy = y + li * sep - 2 * sep
            # curvatura: las baldosas no son rectas
            c1 = random.uniform(-26, 26)
            c2 = random.uniform(-26, 26)
            d = "M %g %g C %g %g %g %g %g %g" % (
                xc - ancho / 2,
                yy,
                xc - ancho / 2 + c1,
                yy - sep * 0.5,
                xc + ancho / 2 - c2,
                yy + sep * 0.5,
                xc + ancho / 2,
                yy,
            )
            g.append(
                "<path d='%s' fill='none' stroke='%s' stroke-width='%.2f' "
                "stroke-opacity='%.2f' stroke-linecap='round'/>"
                % (d, tinta, max(1.2, 4.0 * (1 - 0.55 * t)), 0.42 * (1 - 0.45 * t))
            )
            # vetas del pentagrama: una segunda línea fina junto a la gruesa
            g.append(
                "<path d='%s' fill='none' stroke='%s' stroke-width='1' "
                "stroke-opacity='%.2f' transform='translate(0 8)'/>"
                % (d, oro, 0.18 * (1 - 0.5 * t))
            )
        # juntas entre baldosas, perpendiculares al camino
        for jj in (0.5,):
            xj = xc - ancho * 0.02
            g.append(
                "<path d='M %g %g L %g %g' stroke='%s' stroke-width='2.6' "
                "stroke-opacity='.2' stroke-linecap='round'/>"
                % (xj, y - 2 * sep, xj + 10, y + 2.6 * sep, tinta)
            )
        p.append("<g>" + "".join(g) + "</g>")

    # claves: una clave de sol ESTILIZADA al principio del camino
    p.append(
        "<g transform='translate(%g %g) scale(1.6)' fill='none' stroke='%s' "
        "stroke-width='3.4' stroke-linecap='round' opacity='.75'>"
        "<path d='M0 0 C -14 -6 -14 -26 4 -30 C 16 -32 14 -14 2 -10 "
        "C -12 -6 -8 14 6 16 C 18 18 20 6 12 0 C 6 -4 0 0 4 6'/>"
        "<path d='M2 -8 L 2 -58'/></g>" % (W * 0.28, H + 46, tinta)
    )

    # ---- NOTAS DE VERDAD recorriendo el camino ----
    def nota(x, y, alto, plica_abajo, corchea=False, doble=False):
        rx = 11.0 * alto
        ry = 8.0 * alto
        dirp = -1 if plica_abajo else 1
        largo = 46 * alto
        xp = x + dirp * rx * 0.92
        g = ["<g fill='%s'>" % tinta]
        g.append(
            "<ellipse cx='%g' cy='%g' rx='%g' ry='%g' "
            "transform='rotate(-22 %g %g)'/>" % (x, y, rx, ry, x, y)
        )
        g.append(
            "<path d='M %g %g L %g %g' stroke='%s' stroke-width='%.2f' "
            "stroke-linecap='round'/>"
            % (xp, y, xp, y + dirp * largo, tinta, 2.6 * alto)
        )
        if corchea:
            yb = y - largo
            g.append(
                "<path d='M %g %g q %g %g %g %g q %g %g %g %g' fill='none' "
                "stroke='%s' stroke-width='%.2f' stroke-linecap='round'/>"
                % (
                    xp,
                    yb,
                    22 * alto,
                    5 * alto,
                    -3 * alto,
                    -24 * alto,
                    -6 * alto,
                    8 * alto,
                    -22 * alto,
                    -3 * alto,
                    tinta,
                    3.0 * alto,
                )
            )
        if doble and not plica_abajo:
            g.append(
                "<path d='M %g %g q %g %g %g %g' fill='none' stroke='%s' "
                "stroke-width='%.2f'/>"
                % (
                    xp,
                    y - largo + 22 * alto,
                    20 * alto,
                    9 * alto,
                    -20 * alto,
                    -4 * alto,
                    tinta,
                    2.6 * alto,
                )
            )
        g.append("</g>")
        return "".join(g)

    notas = []
    for k in range(34):
        t = k / 33.0
        y = H + 30 - t * (H + 30)
        x = camino_x(t, k * 1.1) + random.uniform(-70, 70) * (1 - t * 0.85)
        alto = max(0.7, 3.4 * (1 - t * 0.78))
        notas.append(
            nota(
                x,
                y,
                alto,
                random.random() < 0.35,
                corchea=random.random() > 0.4,
                doble=random.random() > 0.78,
            )
        )
    p.append("<g fill-opacity='.72'>" + "".join(notas) + "</g>")

    p.append("</svg>")
    return "".join(p)


# ================================================================== MODERNISTA
def gaudi():
    """Trencadís de verdad, estilo Park Güell / Pedrera.

    Rosetas grandes de fragmentos radiales (como las del banco del Parque
    Güell), bandas onduladas anchas (la piedra ondulada de la Pedrera),
    teselas de tamaños VARIOS con junta oscura y fragmentos semicirculares
    encajados. Paleta de Gaudí: turquesa, azul cobalto, verde cardo, ocre,
    amarillo miel y crema.
    """
    import math

    random.seed(1910)
    W, H = 620, 620
    p = [cabecera(W, H)]
    # junta oscura de fondo: los huecos entre teselas se leen
    p.append("<rect width='%d' height='%d' fill='%s' opacity='.55'/>" % (W, H, CREMA))
    paleta = [TURRQUESA, AZUL, COBALTO, VERDE_CARDO, OLIVA, OCRE, AMARILLO, CREMA]

    def tesela(cx, cy, r, color, ang=0):
        v = []
        for k in range(4):
            a = ang + k * 1.5708 + random.uniform(-0.28, 0.28)
            rr = r * random.uniform(0.6, 1.25)
            v.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        d = "M %g %g L %g %g L %g %g L %g %g Z" % (
            v[0][0],
            v[0][1],
            v[1][0],
            v[1][1],
            v[2][0],
            v[2][1],
            v[3][0],
            v[3][1],
        )
        return (
            "<path d='%s' fill='%s' fill-opacity='.95' stroke='#2b241c' "
            "stroke-opacity='.55' stroke-width='2.2'/>" % (d, color)
        )

    def roseta(cx, cy, r):
        """Roseta de ESCAMAS: pétalos semicirculares alrededor de un ojo, tal
        como los encajados del banco del Parque Güell."""
        g = []
        # dos coronas de escamas: la grande hacia fuera, la pequeña dentro
        for anillo, pet, rad, ring in ((0, 13, 0.98, 0.46), (1, 9, 0.62, 0.86)):
            for k in range(pet):
                a = k * (2 * math.pi / pet) + (0.12 if anillo else 0)
                col = paleta[(k * 3 + anillo) % len(paleta)]
                px = cx + (r * ring) * math.cos(a)
                py = cy + (r * ring) * math.sin(a)
                g.append(
                    "<path d='M %g %g a %g %g 0 1 %g 0 Z' fill='%s' "
                    "fill-opacity='.97' stroke='#2b241c' stroke-opacity='.5' "
                    "stroke-width='2.4' transform='rotate(%g %g %g)'/>"
                    % (
                        px - r * rad / 2,
                        py,
                        r * rad / 2,
                        r * rad / 2,
                        2 * r * rad / 2,
                        col,
                        math.degrees(a) + 90,
                        px,
                        py,
                    )
                )
        # el ojo de la roseta
        g.append(
            "<circle cx='%g' cy='%g' r='%g' fill='%s' fill-opacity='1'/>"
            % (cx, cy, r * 0.28, paleta[0])
        )
        g.append(
            "<circle cx='%g' cy='%g' r='%g' fill='#2b241c' fill-opacity='.5'/>"
            % (cx, cy, r * 0.12)
        )
        return "".join(g)

    # bandas onduladas ANCHAS (la piedra de la Pedrera)
    for y in range(-100, H + 100, 110):
        d = "M -60 %g Q %g %g %g %g T %g %g T %g %g" % (
            y,
            W * 0.28,
            y - 55,
            W * 0.52,
            y + 18,
            W * 0.78,
            y - 40,
            W + 60,
            y,
        )
        p.append(
            "<path d='%s' fill='none' stroke='%s' stroke-width='34' "
            "stroke-opacity='.5' stroke-linecap='round'/>"
            % (d, paleta[random.randrange(len(paleta))])
        )

    # teselas: malla con tamaños variables (más grandes que antes)
    lado = 54
    for x in range(-30, W + 30, lado):
        for y in range(-30, H + 30, lado):
            r = lado * 0.55 * random.uniform(0.8, 1.3)
            p.append(
                tesela(
                    x + random.uniform(-7, 7),
                    y + random.uniform(-7, 7),
                    r,
                    paleta[random.randrange(len(paleta))],
                    random.uniform(0, 1.57),
                )
            )

    # rosetas REPARTIDAS en una malla 3x2 con giro, no amontonadas
    for fx in (1, 3, 5):
        for fy in (1, 3):
            cx = (fx + random.uniform(-0.28, 0.28)) * W / 6.0
            cy = (fy + random.uniform(-0.28, 0.28)) * H / 4.0
            p.append(roseta(cx, cy, random.uniform(58, 82)))
    for i in range(10):
        cx = random.uniform(40, W - 40)
        cy = random.uniform(40, H - 40)
        r = random.uniform(16, 30)
        col = paleta[random.randrange(len(paleta))]
        ang = random.uniform(0, 6.28)
        p.append(
            "<path d='M %g %g a %g %g 0 1 %g 0 a %g %g 0 1 %g 0 Z' "
            "fill='%s' fill-opacity='.95' transform='rotate(%g %g %g)'/>"
            % (cx - r, cy, r, r, 2 * r, r, r, -2 * r, col, math.degrees(ang), cx, cy)
        )
    p.append("</svg>")
    return "".join(p)


def inyectar_hasta(texto, i, j, svg):
    """Deja el bloque entre i y j con UNA sola capa: el SVG del mosaico.

    Sirve tanto para sustituir un data-URI anterior como para cambiar unas
    capas de gradiente (que era la textura de modernista antes) por la
    textura dibujada."""
    capa = 'url("data:image/svg+xml,' + codificar(svg) + '")'
    bloque = texto[i:j]
    nuevo = re.sub(
        r'url\("data:image/svg\+xml,.*?"\)',
        capa,
        bloque,
        flags=re.S,
    )
    if nuevo == bloque:
        # no había data-uri: se substituye todo el valor de background-image
        nuevo = re.sub(
            r"background-image:(.|\n)*?;",
            "background-image: " + capa + ";",
            bloque,
            count=1,
            flags=re.S,
        )
    return texto[:i] + nuevo + texto[j:], (nuevo != bloque)


def main():
    solo_vista = "--vista" in sys.argv
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ruta = os.path.join(base, RUTA)
    t = io.open(ruta, encoding="utf-8").read()

    part = partitura()
    gaud = gaudi()

    if solo_vista:
        io.open(
            os.path.join(base, "docs", "capturas", "textura-classic.svg"),
            "w",
            encoding="utf-8",
        ).write(part)
        io.open(
            os.path.join(base, "docs", "capturas", "textura-gaudi.svg"),
            "w",
            encoding="utf-8",
        ).write(gaud)
        print("vista previa escrita en docs/capturas/")
        return

    i1 = t.index(':root[data-tema="classic"] body::after {')
    j1 = t.index("background-size: 300px 104px;", i1)
    t, ok1 = inyectar_hasta(t, i1, j1, part)
    # El bloque de modernista es MULTICAPA (gradientes + textura): acaba en
    # la llave que cierra la regla. Se substituye el url() del data-URI.
    i2 = t.index(':root[data-tema="modernista"] body::after {')
    j2 = t.index("\n}\n", i2) + 3
    t, ok2 = inyectar_hasta(t, i2, j2, gaud)
    io.open(ruta, "w", encoding="utf-8").write(t)
    print("classic:", "puesta" if ok1 else "NO CAMBIÓ")
    print("modernista:", "puesta" if ok2 else "NO CAMBIÓ")


if __name__ == "__main__":
    main()
