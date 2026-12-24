"""Adaptador de Apple Music (listas públicas).

Vía (idea vista en Melomaniac, código propio): la página pública de la
lista (`music.apple.com/<país>/playlist/<nombre>/pl.<id>`) se renderiza en
el servidor y trae un JSON (`serialized-server-data`) con el nombre de la
lista y sus canciones: título, artista, álbum, duración, carátula e id.

  · Sin cuenta, sin contraseña, sin token de desarrollador, sin coste.
    (Antes se decía que Apple exigía token de pago: es cierto de su API
    oficial, no de la página pública que cualquiera puede abrir.)
  · Solo listas PÚBLICAS: si la lista es privada, la página no trae
    canciones y se avisa. No se intenta saltar nada.
  · Solo metadatos: aquí no se descarga ni se guarda audio de Apple.

Comprobado el 24/12/2026 con «Today's Hits» (50 canciones leídas).
"""

import json
import re

from . import base

PATRON = re.compile(
    r"https?://music\.apple\.com/(?:[a-z]{2}/)?playlist/[^?\s]*?"
    r"(pl\.[A-Za-z0-9]+)",
    re.IGNORECASE)


def reconoce(url):
    return bool(PATRON.search(url or ""))


def _texto(valor):
    return str(valor or "").strip()


def _caratula(item):
    url = ((item.get("artwork") or {}).get("dictionary") or {}).get("url") or ""
    # La plantilla trae {w}x{h}bb.{f}: se pide un tamaño concreto.
    return url.replace("{w}x{h}", "500x500").replace("{f}", "jpg")


def _album(item):
    for enlace in item.get("tertiaryLinks") or []:
        if isinstance(enlace, dict) and enlace.get("title"):
            return _texto(enlace["title"])
    return ""


def _recoger(nodo, canciones, vistos):
    """Recorre el JSON y recoge las fichas de canción (trackLockup)."""
    if isinstance(nodo, dict):
        descriptor = nodo.get("contentDescriptor") or {}
        if (descriptor.get("kind") == "song" and nodo.get("title")
                and nodo.get("artistName")):
            tid = _texto((descriptor.get("identifiers") or {}).get(
                "storeAdamID"))
            if tid and tid not in vistos:
                vistos.add(tid)
                canciones.append(base.cancion(
                    _texto(nodo.get("title")),
                    _texto(nodo.get("artistName")),
                    album=_album(nodo),
                    # duración en milisegundos → segundos
                    duracion=float(nodo.get("duration") or 0) / 1000.0,
                    portada=_caratula(nodo),
                    origen="apple",
                    id_externo=tid))
        for valor in nodo.values():
            _recoger(valor, canciones, vistos)
    elif isinstance(nodo, list):
        for valor in nodo:
            _recoger(valor, canciones, vistos)


def _nombre(datos):
    """El título de la cabecera de la lista, si viene."""
    try:
        secciones = datos["data"][0]["data"]["sections"]
    except Exception:
        return ""
    for seccion in secciones or []:
        if "header" in str(seccion.get("id") or ""):
            for item in seccion.get("items") or []:
                if isinstance(item, dict) and item.get("title"):
                    return _texto(item["title"])
    return ""


def obtener(url):
    """Devuelve {nombre, canciones, plataforma, aviso} de una lista pública."""
    if not reconoce(url):
        raise base.Limitacion("no es un enlace de lista de Apple Music",
                              "importar.enlaceApple")
    html = base.http_texto(url.strip())
    if not html:
        raise base.Limitacion(
            "Apple Music no ha respondido. Inténtalo de nuevo en unos "
            "minutos.", "importar.sinRespuesta")
    m = re.search(r'<script[^>]+id="serialized-server-data"[^>]*>'
                  r"([\s\S]*?)</script>", html)
    if not m:
        raise base.Limitacion(
            "Apple Music no muestra el contenido de esa lista: o es "
            "privada o el enlace no lleva a una lista.",
            "importar.appleNoPublica")
    try:
        datos = json.loads(m.group(1))
    except Exception:
        raise base.Limitacion(
            "Apple Music no muestra el contenido de esa lista: o es "
            "privada o el enlace no lleva a una lista.",
            "importar.appleNoPublica")
    canciones, vistos = [], set()
    _recoger(datos, canciones, vistos)
    if not canciones:
        raise base.Limitacion(
            "Esa lista de Apple Music no tiene canciones legibles: o es "
            "privada o el enlace no lleva a una lista.",
            "importar.appleNoPublica")
    return {"nombre": _nombre(datos), "canciones": canciones,
            "plataforma": "apple", "aviso": None}
