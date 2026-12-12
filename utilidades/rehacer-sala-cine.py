#!/usr/bin/env python3
"""Regenera el SVG de la sala de cine del tema Cinema.

Vive aquí para poder rehacerlo sin pelearse con comillas dentro de un script
de shell. Lo ejecuta quien toque el tema: cambia lo que quieras y vuelve a
ponerlo en css/temas.css.

    python3 utilidades/rehacer-sala-cine.py
"""

import io
import random
import re

RUTA = "css/temas.css"
ANCLA_INICIO = ':root[data-tema="cinema"] body::after {'
ANCLA_FIN = "background-position: center 74%;"

W, H = 900, 560
random.seed(7)
p = []

# --- degradados que usa la sala ---
p.append("<defs>")
p.append(
    '<linearGradient id="haz" x1="1" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#fff6d8" stop-opacity=".22"/>'
    '<stop offset=".55" stop-color="#fff6d8" stop-opacity=".07"/>'
    '<stop offset="1" stop-color="#fff6d8" stop-opacity="0"/>'
    "</linearGradient>"
)
p.append(
    '<radialGradient id="pant" cx=".5" cy=".42" r=".75">'
    '<stop offset="0" stop-color="#ffffff" stop-opacity=".30"/>'
    '<stop offset=".7" stop-color="#f3ead6" stop-opacity=".18"/>'
    '<stop offset="1" stop-color="#e6dcc4" stop-opacity=".08"/>'
    "</radialGradient>"
)
p.append(
    '<linearGradient id="caja" x1="0" y1="0" x2="1" y2="0">'
    '<stop offset="0" stop-color="#241410"/>'
    '<stop offset=".5" stop-color="#3a2318"/>'
    '<stop offset="1" stop-color="#1c100c"/>'
    "</linearGradient>"
)
p.append(
    '<radialGradient id="grave" cx=".5" cy=".42" r=".62">'
    '<stop offset="0" stop-color="#6b4a34"/>'
    '<stop offset=".45" stop-color="#332015"/>'
    '<stop offset=".85" stop-color="#150c08"/>'
    '<stop offset="1" stop-color="#0d0705"/>'
    "</radialGradient>"
)
p.append(
    '<radialGradient id="medios" cx=".5" cy=".42" r=".62">'
    '<stop offset="0" stop-color="#7a5640"/>'
    '<stop offset=".5" stop-color="#3a2418"/>'
    '<stop offset="1" stop-color="#120a07"/>'
    "</radialGradient>"
)
p.append("</defs>")

# --- el haz del proyector ---
p.append('<path d="M900 0 L330 250 L250 340 L900 420 Z" fill="url(#haz)"/>')

# --- la pantalla, con su bordillo ---
p.append(
    '<rect x="205" y="150" width="490" height="270" rx="10" '
    'fill="url(#pant)" stroke="#f2c55c" stroke-opacity=".22" '
    'stroke-width="2"/>'
)
p.append(
    '<rect x="185" y="130" width="530" height="310" rx="14" fill="none" '
    'stroke="#0a0407" stroke-width="14" stroke-opacity=".85"/>'
)

# --- las cajas, una a cada lado ---
for x in (108, 706):
    p.append(
        '<rect x="%d" y="112" width="92" height="348" rx="10" fill="url(#caja)"/>' % x
    )
    p.append(
        '<rect x="%d" y="112" width="92" height="348" rx="10" fill="none" '
        'stroke="#f2c55c" stroke-opacity=".14"/>' % x
    )
    p.append(
        '<rect x="%d" y="128" width="68" height="316" rx="6" '
        'fill="#0d0705" opacity=".45"/>' % (x + 12)
    )
    cy = 250
    # el grave, con su aro, su brillo y su cúpula
    p.append('<circle cx="%d" cy="%d" r="42" fill="#0b0504"/>' % (x + 46, cy))
    p.append('<circle cx="%d" cy="%d" r="37" fill="url(#grave)"/>' % (x + 46, cy))
    p.append(
        '<circle cx="%d" cy="%d" r="37" fill="none" stroke="#4a3020" '
        'stroke-opacity=".5"/>' % (x + 46, cy)
    )
    p.append(
        '<ellipse cx="%d" cy="%d" rx="20" ry="9" fill="#fff" '
        'opacity=".07" transform="rotate(-28 %d %d)"/>'
        % (x + 38, cy - 16, x + 38, cy - 16)
    )
    p.append('<circle cx="%d" cy="%d" r="12" fill="url(#medios)"/>' % (x + 46, cy))
    p.append(
        '<circle cx="%d" cy="%d" r="12" fill="none" stroke="#120a07" '
        'stroke-opacity=".8"/>' % (x + 46, cy)
    )
    # los medios y el tweeter
    p.append('<circle cx="%d" cy="%d" r="19" fill="#0b0504"/>' % (x + 46, 370))
    p.append('<circle cx="%d" cy="%d" r="16" fill="url(#medios)"/>' % (x + 46, 370))
    p.append('<circle cx="%d" cy="%d" r="5" fill="#1a0f0a"/>' % (x + 46, 370))
    p.append('<circle cx="%d" cy="%d" r="10" fill="#0b0504"/>' % (x + 46, 168))
    p.append('<circle cx="%d" cy="%d" r="7" fill="url(#medios)"/>' % (x + 46, 168))
    p.append('<circle cx="%d" cy="%d" r="3" fill="#241610"/>' % (x + 46, 168))
    # tacos y tornillos
    p.append(
        '<rect x="%d" y="440" width="18" height="12" rx="3" '
        'fill="#0a0605" opacity=".8"/>' % (x + 6)
    )
    p.append(
        '<rect x="%d" y="440" width="18" height="12" rx="3" '
        'fill="#0a0605" opacity=".8"/>' % (x + 68)
    )
    for sx, sy in ((x + 12, 122), (x + 68, 122), (x + 12, 450), (x + 68, 450)):
        p.append(
            '<circle cx="%d" cy="%d" r="2.4" fill="#f2c55c" opacity=".30"/>' % (sx, sy)
        )

# --- el polvo dentro del haz ---
for _ in range(46):
    t = random.random() ** 0.7
    x = 900 - t * 600 + random.uniform(-26, 26)
    y = t * 300 + random.uniform(-30, 30)
    if not (215 <= x <= 895 and 40 <= y <= 430):
        continue
    p.append(
        '<circle cx="%.1f" cy="%.1f" r="%.2f" fill="#fff8e2" '
        'fill-opacity="%.2f"/>'
        % (x, y, random.uniform(0.7, 2.2), random.uniform(0.10, 0.40))
    )

svg = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
    'viewBox="0 0 %d %d" preserveAspectRatio="xMidYMid slice">%s</svg>'
    % (W, H, W, H, "".join(p))
)
# Para meterla en un url() de CSS hay que codificarla: sin saltos de línea
# (invalidan la cadena), y escapando % < > # y las comillas dobles.
uri = (
    svg.replace("%", "%25")
    .replace("#", "%23")
    .replace("<", "%3C")
    .replace(">", "%3E")
    .replace('"', "'")
    .replace(" ", "%20")
    .replace("\n", "")
    .replace("\t", "")
    .replace("\r", "")
)

t = io.open(RUTA, encoding="utf-8").read()
i = t.index(ANCLA_INICIO)
j = t.index(ANCLA_FIN, i) + len(ANCLA_FIN)
bloque = t[i:j]
nuevo = bloque.replace(
    re.search(r'url\("[^"]*"\)', bloque).group(0),
    'url("data:image/svg+xml,' + uri + '")',
)
assert nuevo != bloque
t = t[:i] + nuevo + t[j:]
io.open(RUTA, "w", encoding="utf-8").write(t)
print("sala de cine puesta (%d bytes de SVG)" % len(uri))
