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


# Spotify SÍ se puede leer sin clave: su oEmbed público devolvió 404, pero la
# página EMBED (open.spotify.com/embed/…) es el reproductor incrustable que
# Spotify ofrece para colgar listas en otras webs: se renderiza en el servidor
# y trae un JSON con artista, título y duración. Es la MISMA vía que usa el
# importador de listas (motor/plataformas/spotify.py), comprobada allí el
# 24/11/2026 con listas de 50 y 100 canciones, y aquí el 01/12/2026 con
# enlaces de canción y de lista. Sin cuenta, sin clave y sin coste.
# (Estuvo años anotado aquí «Spotify pide clave»: era cierto del oEmbed, no de
# la página embed. Albert, 01/12/2026: «desde listas se importa cualquier
# formato, pero desde buscar dice que Spotify no se puede».)


def _next_data(html):
    """El JSON que la página de Spotify incrusta en su HTML, o None."""
    if not html:
        return None
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">'
                  r"([\s\S]*?)</script>", html)
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except Exception:
        return None


def _spotify(url):
    """Artista y título de un enlace de Spotify: canción, lista o álbum.

    De una canción se saca directamente; de una lista o un álbum se devuelve
    su PRIMERA canción (el contenido entero lo importa el importador de
    listas, desde la pantalla de listas)."""
    m = re.search(r"spotify\.com/(?:intl-[a-z]{2}/)?(track|playlist|album)/"
                  r"([A-Za-z0-9]{10,})", url)
    if not m:
        return None
    html = _texto("https://open.spotify.com/embed/%s/%s"
                  % (m.group(1), m.group(2)))
    d = _next_data(html)
    try:
        ent = d["props"]["pageProps"]["state"]["data"]["entity"]
    except Exception:
        return None
    if not isinstance(ent, dict):
        return None

    def ficha(artista, titulo, duracion_ms):
        titulo = (titulo or "").strip()
        if not titulo:
            return None
        dur = float(duracion_ms or 0) / 1000.0
        return {"artista": (artista or "").strip(), "titulo": titulo,
                "duracion": dur or None}

    if m.group(1) == "track" or ent.get("type") == "track":
        artistas = ent.get("artists") or []
        artista = str((artistas[0] or {}).get("name") or "") if artistas else ""
        return ficha(artista, ent.get("name") or ent.get("title"),
                     ent.get("duration"))

    # lista o álbum: la primera canción de verdad (los pódcast no son canciones)
    for t in (ent.get("trackList") or []):
        if not isinstance(t, dict):
            continue
        if (t.get("entityType") or "track") != "track":
            continue
        if not (t.get("title") or "").strip():
            continue
        return ficha(t.get("subtitle"), t.get("title"), t.get("duration"))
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


def _tiktok(url):
    """TikTok: primero yt-dlp (a veces trae track/artist de verdad); si no,
    su oEmbed público. El título del oEmbed suele ser el texto del vídeo,
    no la canción: solo se acepta si trae la marca «♬ canción - artista».
    Sin marca no se inventa nada."""
    info = _yt_informe(url)
    if info and info.get("titulo") and info.get("artista"):
        # uploader no es el artista: solo vale si yt-dlp dio track/artist
        if info.get("duracion"):
            return info
    d = _json("https://www.tiktok.com/oembed?url=" +
              urllib.parse.quote(url, safe=""))
    titulo = (d or {}).get("title") or ""
    m = re.search(r"[♬♪]\s*(.+?)\s+-\s+(.+)$", titulo)
    if m:
        return {"artista": m.group(2).strip(), "titulo": m.group(1).strip()}
    if info and info.get("titulo"):
        return info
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
    if "tiktok.com" in url:
        return _tiktok(url)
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