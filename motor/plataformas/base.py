"""Base común de los adaptadores de plataforma del importador universal.

Un adaptador convierte el enlace de una plataforma en canciones CRUDAS (solo
metadatos: nunca audio) con el mismo formato que ya usa el resto de la
importación de SoundDS:

    {titulo, artista, album, duracion, portada, origen, id_externo}

Reglas de casa (encargo del 24/11/2026):

  · Solo lectura de metadatos. Ningún adaptador descarga, guarda ni reenvía
    audio de Spotify, YouTube ni de nadie.
  · Sin credenciales: los adaptadores que aquí funcionan no necesitan
    ninguna. Si alguno las llegara a necesitar, se documenta su coste en
    docs/IMPORTADOR-UNIVERSAL.md y la clave se guarda FUERA del repositorio.
  · Fallo honesto: si la plataforma no se puede leer, se lanza `Limitacion`
    con un motivo que la interfaz traduce. Nunca se finge una importación
    que no se ha podido hacer.
"""

import json
import re
import urllib.request

# El navegador de siempre: estas páginas responden distinto a un robot.
UA = {"User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                     "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 "
                     "Safari/537.36"),
      "Accept-Language": "en-US,en;q=0.9"}
TIMEOUT = 25


class Limitacion(Exception):
    """La plataforma no se puede importar ahora mismo (o no toda).

    Lleva una `clave` de traducción para que la interfaz lo diga en español y
    en catalán sin que el texto venga cableado en inglés.
    """

    def __init__(self, motivo, clave=None):
        super().__init__(motivo)
        self.clave = clave or "importar.limitacion"


def http_texto(url, cabeceras=None, timeout=TIMEOUT):
    """GET en texto. Devuelve None si no se puede leer (nunca lanza)."""
    h = dict(UA)
    if cabeceras:
        h.update(cabeceras)
    try:
        r = urllib.request.Request(url, headers=h)
        with urllib.request.urlopen(r, timeout=timeout) as f:
            return f.read().decode("utf-8", "replace")
    except Exception:
        return None


def http_json(url, cabeceras=None, timeout=TIMEOUT):
    t = http_texto(url, cabeceras, timeout)
    if t is None:
        return None
    try:
        return json.loads(t)
    except Exception:
        return None


def resolver_enlace(url):
    """Sigue una redirección (por ejemplo el enlace corto de Deezer) y
    devuelve la dirección final. Si no se puede, la misma que entró."""
    try:
        r = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(r, timeout=TIMEOUT) as f:
            return f.geturl()
    except Exception:
        return url


def cancion(titulo, artista, album="", duracion=0, portada="",
            origen="", id_externo=""):
    """Canción en el formato crudo que espera el resto del importador.

    Sin «archivo» ni bytes de audio: el importador solo trabaja con
    información musical, que es el requisito del encargo.
    """
    return {"titulo": (titulo or "").strip()[:200],
            "artista": (artista or "").strip()[:200],
            "album": (album or "").strip()[:200],
            "duracion": float(duracion or 0),
            "portada": (portada or "")[:400],
            "origen": origen,
            "id_externo": str(id_externo or "")}


def partir_artista_titulo(texto):
    """«Queen - Bohemian Rhapsody» → («Queen», «Bohemian Rhapsody»).

    Convención **artista primero**, que es como se escriben los títulos de
    vídeo de YouTube. Si no hay separador, el artista queda vacío y el texto
    entero es el título (quien identifique después ya decide con lo que haya).
    """
    texto = (texto or "").strip()
    for sep in (" - ", " — ", " – "):
        if sep in texto:
            a, b = texto.split(sep, 1)
            if a.strip() and b.strip():
                return a.strip(), b.strip()
    return "", texto


RUIDO_TITULO = re.compile(
    r"\s*[\(\[](?:[^)\]]*\b(?:official|oficial|video|vídeo|lyric|lyrics|"
    r"letra|audio|visualizer|visualisers?|hd|4k|explicit)\b[^)\]]*)[\)\]]",
    re.IGNORECASE)

# «Canción - Official Video» (sin paréntesis) también estorba al identificar.
RUIDO_COLA = re.compile(
    r"\s*[-–—]\s*(?:(?:official|oficial|music|musica|lyric|lyrics|letra|"
    r"video|vídeo|audio)\s+)*(?:official|oficial|music|musica|lyric|lyrics|"
    r"letra|video|vídeo|audio)\s*$",
    re.IGNORECASE)


def limpiar_titulo(titulo):
    """Quita el ruido típico de los títulos de vídeo («(Video Oficial)»,
    «[Official Audio]», « - Lyric Video»…), que solo estorba al identificar.
    El resto se conserva tal cual: un «(Remastered 2011)» o un «(Live)» SÍ
    importan y no se tocan, porque distinguen versiones distintas."""
    t = RUIDO_TITULO.sub("", titulo or "")
    t = RUIDO_COLA.sub("", t)
    return re.sub(r"\s{2,}", " ", t).strip() or (titulo or "").strip()
