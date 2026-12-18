#!/usr/bin/env python3
"""Exporta las cookies de YouTube de Chrome (cuenta de reparto) para yt-dlp.

Las escribe en datos/youtube-cookies.txt (carpeta ignorada por git), que es
la que lee motor/fuentes.py. Solo se exportan cookies de youtube.com: ni el
resto de perfiles ni otros dominios.

Uso:
    python3 utilidades/exportar-cookies-youtube.py --listar
    python3 utilidades/exportar-cookies-youtube.py --perfil "Profile 1"

Al extraer, macOS puede pedir autorización para la clave del llavero
(«Chrome Safe Storage»): pulsa Permitir.
"""

import argparse
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "motor"))

DESTINO = os.path.join(RAIZ, "datos", "youtube-cookies.txt")
DOMINIO = "youtube.com"


def _perfiles_chrome():
    """Perfiles de Chrome que existen en este Mac."""
    base = os.path.expanduser("~/Library/Application Support/Google/Chrome")
    if not os.path.isdir(base):
        return []
    salida = []
    for nombre in sorted(os.listdir(base)):
        if nombre in ("Default",) or nombre.startswith("Profile "):
            if os.path.isfile(os.path.join(base, nombre, "Cookies")):
                salida.append(nombre)
    return salida


def listar():
    """Solo nombres y recencia (sin valores): para elegir el perfil."""
    from yt_dlp.cookies import extract_cookies_from_browser

    for perfil in _perfiles_chrome():
        try:
            jar = extract_cookies_from_browser("chrome", profile=perfil)
        except Exception as e:  # noqa: BLE001 - se informa y se sigue
            print("%-12s error: %s" % (perfil, e))
            continue
        yts = [c for c in jar if DOMINIO in (c.domain or "")]
        con_sesion = [
            c.name
            for c in yts
            if c.name in ("SID", "__Secure-1PSID", "LOGIN_INFO") and c.value
        ]
        print(
            "%-12s cookies de youtube.com: %-3d  sesión: %s"
            % (
                perfil,
                len(yts),
                "sí (" + ", ".join(con_sesion) + ")" if con_sesion else "no",
            )
        )


def exportar(perfil):
    """Copia SOLO las cookies de youtube.com al fichero de destino."""
    from yt_dlp.cookies import YoutubeDLCookieJar, extract_cookies_from_browser

    jar = extract_cookies_from_browser("chrome", profile=perfil)
    elegidas = [c for c in jar if DOMINIO in (c.domain or "")]
    if not elegidas:
        print("Ese perfil no tiene cookies de %s: no se guarda nada." % DOMINIO)
        return 1
    if not any(c.name in ("SID", "__Secure-1PSID") and c.value for c in elegidas):
        print("Ese perfil no tiene sesión iniciada en YouTube: no se guarda nada.")
        return 1

    os.makedirs(os.path.dirname(DESTINO), exist_ok=True)
    salida = YoutubeDLCookieJar(DESTINO)
    for c in elegidas:
        salida.set_cookie(c)
    salida.save()
    os.chmod(DESTINO, 0o600)
    print(
        "Guardadas %d cookies de %s en %s (permisos 600)."
        % (len(elegidas), perfil, DESTINO)
    )
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--listar", action="store_true", help="ver perfiles y sesión")
    p.add_argument("--perfil", default="Profile 1", help="perfil de Chrome")
    a = p.parse_args()
    if a.listar:
        listar()
        return 0
    return exportar(a.perfil)


if __name__ == "__main__":
    sys.exit(main())
