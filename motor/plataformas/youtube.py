"""Adaptador de YouTube y YouTube Music (listas públicas).

Vía: **yt-dlp**, que ya viene incluido en SoundDS (`motor/yt_dlp`, versión
2026.08.19) y que aquí se usa SOLO para leer metadatos (`extract_flat` +
`skip_download`): título, canal y duración de cada vídeo de la lista. No se
descarga ningún vídeo ni ningún audio: la reproducción sigue siendo la de
SoundDS con sus fuentes de siempre.

  · Sin cuenta, sin clave de API, sin coste.
  · Sirve igual para `youtube.com/playlist?list=…` y para
    `music.youtube.com/playlist?list=…` (mismo adaptador, dos destinos en el
    desplegable).
  · Si la lista no existe o YouTube la oculta, se avisa. No se inventa nada.

Comprobado el 24/11/2026 con una lista de 182 entradas.
"""

import re

from . import base

PATRON = re.compile(
    r"https?://(?:www\.|m\.|music\.)?youtube\.com/playlist\?[^#]*\blist="
    r"([A-Za-z0-9_\-]+)", re.IGNORECASE)

MAX_ENTRADAS = 1000        # por encima de esto, se avisa de que se corta


def reconoce(url):
    return bool(PATRON.search(url or ""))


def _cargar_ytdlp():
    """El mismo cargador que usa el reproductor de SoundDS: primero la copia
    incluida en `motor/yt_dlp`, luego una instalación del sistema."""
    try:
        from motor import fuentes
        cargador = getattr(fuentes, "_cargar_ytdlp", None)
        if cargador:
            m = cargador()
            if m:
                return m
    except Exception:
        pass
    try:
        import yt_dlp
        return yt_dlp
    except Exception:
        return None


def _partir_titulo_y_canal(titulo, canal):
    """Reparte «BELLAKEO (Video Oficial) - Peso Pluma, Anitta» con ayuda del
    canal: si el canal aparece en una de las dos mitades, la otra es el
    título. Si no, se queda el título entero y el canal como artista (mejor
    una búsqueda con ruido que una canción troceada al revés)."""
    titulo = base.limpiar_titulo(titulo)
    if not canal or " - " not in titulo:
        return titulo, (canal or "")
    a, b = titulo.split(" - ", 1)
    can = set(re.sub(r"[^a-z0-9]+", " ", (canal or "").lower()).split())
    ta = set(re.sub(r"[^a-z0-9]+", " ", a.lower()).split())
    tb = set(re.sub(r"[^a-z0-9]+", " ", b.lower()).split())
    if can and can & ta and not (can & tb):
        return b.strip(), canal
    if can and can & tb and not (can & ta):
        return a.strip(), canal
    # sin señal: si la primera mitad parece un nombre de artista (corta y sin
    # paréntesis de vídeo), se respeta el orden artista - título
    if "(" not in a and len(a.split()) <= 6:
        return b.strip(), a.strip()
    return titulo, canal


def obtener(url):
    """Devuelve {nombre, canciones, plataforma, aviso} de una lista."""
    if not reconoce(url):
        raise base.Limitacion("no es un enlace de lista de YouTube",
                              "importar.enlaceYouTube")
    ytdlp = _cargar_ytdlp()
    if not ytdlp:
        raise base.Limitacion(
            "El lector de YouTube no está disponible en este servidor.",
            "importar.sinLector")
    opciones = {"quiet": True, "skip_download": True,
                "extract_flat": "in_playlist", "playlistend": MAX_ENTRADAS,
                "socket_timeout": 25, "noplaylist": False}
    try:
        with ytdlp.YoutubeDL(opciones) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as e:
        raise base.Limitacion(
            "YouTube no ha podido leer esa lista (%s)." % str(e)[:80],
            "importar.youtubeError")
    if not isinstance(info, dict):
        raise base.Limitacion("YouTube no ha devuelto esa lista.",
                              "importar.youtubeError")
    entradas = info.get("entries") or []
    nombre = str(info.get("title") or "").strip()
    canciones = []
    for e in entradas:
        if not isinstance(e, dict):
            continue
        bruto = str(e.get("title") or "").strip()
        if not bruto:
            continue
        canal = str(e.get("channel") or e.get("uploader") or "").strip()
        titulo, artista = _partir_titulo_y_canal(bruto, canal)
        canciones.append(base.cancion(
            titulo, artista, duracion=float(e.get("duration") or 0),
            origen="youtube", id_externo=str(e.get("id") or "")))
    if not canciones:
        raise base.Limitacion(
            "Esa lista de YouTube no tiene vídeos legibles.",
            "importar.youtubeError")
    aviso = ("youtube.avisoCorte" if len(canciones) >= MAX_ENTRADAS
             else None)
    return {"nombre": nombre, "canciones": canciones,
            "plataforma": "youtube", "aviso": aviso}
