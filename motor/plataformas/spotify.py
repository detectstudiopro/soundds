"""Adaptador de Spotify (listas públicas).

Vía: la página **embed** de Spotify (`open.spotify.com/embed/playlist/<id>`),
que es el reproductor incrustable que Spotify ofrece para colgar listas
públicas en otras páginas. Esa página se renderiza en el servidor y trae un
JSON (`__NEXT_DATA__`) con el nombre de la lista y sus canciones: título,
artistas, duración e id de cada tema.

  · Sin cuenta, sin contraseña, sin clave de desarrollador, sin coste.
  · Solo listas PUBLISHED (públicas): si la lista es privada, la página no
    trae datos y se avisa. No se intenta saltar nada.
  · Solo metadatos: aquí no se descarga ni se guarda audio de Spotify.

Comprobado el 24/11/2026 con listas de 50 (Today's Top Hits) y 100 (New
Music Friday) canciones. Si el embed devuelve 100 temas se avisa de que la
lista podría ser más larga (Spotify no dice el total en esta página).
"""

import json
import re

from . import base

PATRON = re.compile(
    r"(?:https?://(?:open|www)\.spotify\.com/(?:intl-[a-z]{2}/)?"
    r"(playlist|track|album)/([A-Za-z0-9]{10,})|"
    r"spotify:(playlist|track|album):([A-Za-z0-9]{10,}))",
    re.IGNORECASE)

AVISO_100 = "spotify.aviso100"
LIMITE_AVISO = 100


def reconoce(url):
    return bool(PATRON.search(url or ""))


def _id_desde(url):
    m = PATRON.search(url or "")
    if not m:
        return None, None
    return (m.group(1) or m.group(3)), (m.group(2) or m.group(4))


def obtener(url):
    """Devuelve {nombre, canciones, plataforma, aviso} de una lista pública."""
    tipo, pid = _id_desde(url)
    if not pid:
        raise base.Limitacion("no es un enlace de Spotify",
                              "importar.enlaceSpotify")
    html = base.http_texto(
        "https://open.spotify.com/embed/%s/%s" % (tipo, pid))
    if not html:
        raise base.Limitacion(
            "Spotify no ha respondido. Inténtalo de nuevo en unos minutos.",
            "importar.sinRespuesta")
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">'
                  r"([\s\S]*?)</script>", html)
    if not m:
        raise base.Limitacion(
            "Spotify no muestra el contenido de esa lista: o es privada o "
            "enlace a otra cosa.",
            "importar.spotifyNoPublica")
    try:
        ent = json.loads(m.group(1))["props"]["pageProps"]["state"]["data"][
            "entity"]
    except Exception:
        raise base.Limitacion(
            "Spotify no muestra el contenido de esa lista: o es privada o "
            "enlace a otra cosa.",
            "importar.spotifyNoPublica")
    if not isinstance(ent, dict):
        raise base.Limitacion(
            "Ese enlace no lleva a una lista de Spotify.",
            "importar.enlaceSpotify")

    nombre = str(ent.get("name") or ent.get("title") or "").strip()
    canciones = []
    if tipo == "track":
        artistas = ", ".join(
            str(a.get("name") or "") for a in ent.get("artists") or []
            if isinstance(a, dict) and a.get("name"))
        canciones.append(base.cancion(
            nombre, artistas,
            duracion=float(ent.get("duration") or 0) / 1000.0,
            origen="spotify", id_externo=pid))
        return {"nombre": nombre, "canciones": canciones,
                "plataforma": "spotify", "aviso": None}
    for t in (ent.get("trackList") or []):
        if not isinstance(t, dict):
            continue
        # El embed también puede traer episodios de pódcast: no son canciones
        if (t.get("entityType") or "track") != "track":
            continue
        titulo = str(t.get("title") or "").strip()
        if not titulo:
            continue
        artista = str(t.get("subtitle") or "").strip()
        # duración en milisegundos → segundos (el resto de SoundDS usa s)
        dur = float(t.get("duration") or 0) / 1000.0
        uri = str(t.get("uri") or "")
        tid = uri.rsplit(":", 1)[-1] if "track:" in uri else ""
        canciones.append(base.cancion(
            titulo, artista, album=nombre if tipo == "album" else "",
            duracion=dur, origen="spotify", id_externo=tid))
    if not canciones:
        raise base.Limitacion(
            "Esa lista de Spotify no tiene canciones legibles.",
            "importar.spotifyNoPublica")
    aviso = AVISO_100 if len(canciones) >= LIMITE_AVISO else None
    return {"nombre": nombre, "canciones": canciones,
            "plataforma": "spotify", "aviso": aviso}
