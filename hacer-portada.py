#!/usr/bin/env python3
"""Dibuja la portada para GitHub de SoundDS (1280x640).

A coste 0: PIL que ya viene con el sistema y Arial, que también. Nada que
instalar, nada que pagar.

Uso:  python3 hacer-portada.py
"""
from PIL import Image, ImageDraw, ImageFont
import math
import os
import random

ANCHO, ALTO = 1280, 640
FONDO = (11, 11, 18)                 # #0b0b12, el color de la app
ROSA = (255, 45, 120)                # el rosa del logo
VIOLETA = (168, 85, 247)             # el violeta final del degradado
BLANCO = (245, 245, 250)
GRIS = (168, 162, 190)

# Fuentes: Arial Bold para el título, Arial normal para el resto.
R_TTF = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
R_TTF_N = "/System/Library/Fonts/Supplemental/Arial.ttf"
if not os.path.exists(R_TTF):
    R_TTF = "/Library/Fonts/Arial Bold.ttf"
if not os.path.exists(R_TTF_N):
    R_TTF_N = "/System/Library/Fonts/Supplemental/Arial.ttf"

f_titulo = ImageFont.truetype(R_TTF, 120)
f_sub = ImageFont.truetype(R_TTF_N, 40)
f_pie = ImageFont.truetype(R_TTF_N, 24)

img = Image.new("RGB", (ANCHO, ALTO), FONDO)
d = ImageDraw.Draw(img)

# ---- fondo: un degradado suave de negro a morado, de arriba a abajo ----
for y in range(ALTO):
    t = y / ALTO
    r = int(FONDO[0] + (26 - FONDO[0]) * t)
    g = int(FONDO[1] + (15 - FONDO[1]) * t)
    b = int(FONDO[2] + (46 - FONDO[2]) * t)
    d.line([(0, y), (ANCHO, y)], fill=(r, g, b))

# Y un resplandor morado detrás de la onda, muy tenue, para que no quede plana.
brillo = Image.new("RGB", (ANCHO, ALTO), (0, 0, 0))
bd = ImageDraw.Draw(brillo)
cx, cy = ANCHO // 2, 250
for i in range(160, 0, -1):
    t = i / 160.0
    radio = int(60 + 420 * t)
    fuerza = int(26 * (1 - t))
    bd.ellipse([cx - radio, cy - radio // 2, cx + radio, cy + radio // 2],
               fill=(fuerza, fuerza // 3, fuerza))
img = Image.blend(img, Image.composite(
    Image.new("RGB", (ANCHO, ALTO), (58, 30, 96)), img,
    brillo.convert("L").point(lambda v: 255 - v)), 1.0)
d = ImageDraw.Draw(img)

# ---- la onda: barras verticales con las puntas redondas ----
random.seed(7)
N = 64
ancho_barra = 12
hueco = 20
total = N * ancho_barra + (N - 1) * hueco
x0 = (ANCHO - total) // 2
base_y = 228

def color_de(t):
    """El color de cada barra: del rosa al violeta según su posición."""
    return (int(ROSA[0] + (VIOLETA[0] - ROSA[0]) * t),
            int(ROSA[1] + (VIOLETA[1] - ROSA[1]) * t),
            int(ROSA[2] + (VIOLETA[2] - ROSA[2]) * t))

for i in range(N):
    t = i / (N - 1.0)
    # Dos jorobas: la onda respira, como un compás de música.
    env = 0.55 + 0.45 * math.sin(t * math.pi * 2 + 0.6) ** 2
    env *= 0.72 + 0.28 * math.sin(t * math.pi * 6)
    h = int(24 + 120 * abs(env) + random.uniform(-5, 5))
    h = max(16, min(h, 128))
    x = x0 + i * (ancho_barra + hueco)
    c = color_de(t)
    # punta redondeada: rectángulo más un círculo arriba y otro abajo
    d.rounded_rectangle([x, base_y - h, x + ancho_barra, base_y + h],
                        radius=ancho_barra // 2, fill=c)

# ---- el título, centrado ----
def centrado(texto, fuente, y, color):
    w = d.textlength(texto, font=fuente)
    d.text(((ANCHO - w) / 2, y), texto, font=fuente, fill=color)

centrado("SoundDS", f_titulo, 372, BLANCO)
ancho_sub = d.textlength("La música de la familia · karaoke · escuchar juntos", font=f_sub)
if ancho_sub > ANCHO - 160:   # si no cabe, se usa una frase más corta
    centrado("La música de la familia", f_sub, 520, GRIS)
    centrado("karaoke · escuchar juntos", f_sub, 566, GRIS)
else:
    centrado("La música de la familia · karaoke · escuchar juntos", f_sub, 520, GRIS)
centrado("MIT · gratis · sin anuncios", f_pie, 596, (110, 105, 130))

salida = os.path.join(os.path.dirname(os.path.abspath(__file__)), "img",
                      "portada-github.png")
img.save(salida, "PNG", optimize=True)
print("portada hecha:", salida, img.size, os.path.getsize(salida), "bytes")