# SoundDS — MOTOR DE ENLACES.
#
# Pega un enlace de Spotify, YouTube, Deezer o Apple Music y se saca
# «artista - título» para poder BUSCAR la canción en nuestras fuentes y
# ofrecerte alternativas. No reproduce nada y no guarda nada.
#
# Todo con servicios GRATUITOS y sin clave:
#   · Spotify    -> su oEmbed público (open.spotify.com/oembed), que da el título;
#   · Deezer     -> su API pública (api.deezer.com/track/ID), que da artista y
#                   título por separado;
#   · YouTube    -> el motor yt-dlp que ya viene con SoundDS;
#   · Apple Music-> se intenta por la query que lleva el enlace.
#
# Si no se sabe leer el enlace, se devuelve None y la app lo dice: nunca se
# INVENTA una canción.
import json
import re
import urllib.parse
import urllib.request

TIMEOUT = 20
UA = {"User-Agent": "Mozilla/5.0 (SoundDS; uso familiar privado)"}


def _texto(url):
    try:
        r = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(r, timeout=TIMEOUT) as f:
            return f.read().decode("utf-8", "replace")
    except Exception:
        return None


def _json(url):
    try:
        return json.loads(_texto(url) or "")
    except Exception:
        return None


def _yt_informe(url):
    """yt-dlp: artista y título sin descargar nada."""
    try:
        import yt_dlp
    except Exception:
        return None
    try:
        import os, sys
        ruta = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if os.path.isdir(os.path.join(ruta, "yt_dlp")) and ruta not in sys.path:
            sys.path.insert(0, ruta)
            import yt_dlp
    except Exception:
        pass
    try:
        with yt_dlp.YoutubeDL({"quiet": True, "skip_download": True,
                               "noplaylist": True}) as y:
            info = y.extract_info(url, download=False)
        if not info:
            return None
        artista = info.get("artist") or info.get("uploader") or ""
        titulo = info.get("track") or info.get("title") or ""
        return {"artista": artista, "titulo": titulo,
                "duracion": info.get("duration")}
    except Exception:
        return None


# Spotify NO se puede leer sin clave: su oEmbed público devuelve 404 desde
# 2025 y su página de embed sirve una genérica. Se deja anotado para no
# volver a perder el tiempo: si algún día hay clave, es ponerla aquí.
SPOTIFY_PIDE_CLAVE = True


def _spotify(url):
    return None


def _deezer(url):
    m = re.search(r"deezer\.com.*?/track/(\d+)", url)
    if not m:
        return None
    d = _json("https://api.deezer.com/track/" + m.group(1))
    if not d or not d.get("title"):
        return None
    return {"artista": (d.get("artist") or {}).get("name") or "",
            "titulo": d.get("title") or "",
            "duracion": d.get("duration")}


def _apple(url):
    """Apple Music, por el lookup público de iTunes: gratis y sin clave.

    Con el id de la canción (?i=…) se va a por ella; si el enlace es de
    álbum, se busca por su nombre."""
    m = re.search(r"[?&]i=(\d+)", url)
    if m:
        d = _json("https://itunes.apple.com/lookup?id=" + m.group(1) +
                  "&entity=song")
        if d and d.get("results"):
            r = d["results"][0]
            return {"artista": r.get("artistName") or "",
                    "titulo": r.get("trackName") or ""}
    trozos = [t for t in urllib.parse.urlparse(url).path.split("/") if t]
    if len(trozos) >= 3 and trozos[-3] == "album":
        term = trozos[-2].replace("-", " ")
        d = _json("https://itunes.apple.com/search?term=" +
                  urllib.parse.quote(term) + "&entity=song&limit=1")
        if d and d.get("results"):
            r = d["results"][0]
            return {"artista": r.get("artistName") or "",
                    "titulo": r.get("trackName") or ""}
    return None


def leer(url):
    """«artista - título» de un enlace, o None si no se sabe leer."""
    if not url or len(url) > 2048:
        return None
    url = url.strip()
    if not re.match(r"^https?://", url):
        return None
    if "open.spotify.com" in url:
        return _spotify(url)
    if "deezer.com" in url or "deezer.page.link" in url:
        return _deezer(url)
    if "music.apple.com" in url or "itunes.apple.com" in url:
        return _apple(url)
    if "youtube.com" in url or "youtu.be" in url or "music.youtube.com" in url:
        return _yt_informe(url)
    return None


def buscar_alternativas(url, limite=12):
    """Las canciones que encajan con ese enlace, ordenadas por confianza.

    Devuelve siempre una lista (vacía si no se encontró nada): la app enseña
    las alternativas y quien busca elige, en vez de quedarse con la primera
    coincidencia dudosa."""
    ficha = leer(url)
    if not ficha:
        return []
    from . import fuentes
    consulta = ("%s %s" % (ficha.get("artista") or "",
                           ficha.get("titulo") or "")).strip()
    if not consulta:
        return []
    try:
        return fuentes.buscar(consulta, limite=limite) or []
    except Exception:
        return []