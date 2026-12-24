"""Segmentos a saltar de un vídeo de YouTube (SponsorBlock, gratis).

Idea de Tamplay (Albert, 24/12/2026): muchas canciones en YouTube llevan
intro hablada, sponsor o autopromoción antes/durante la música. La base
comunitaria SponsorBlock (sponsor.ajay.app, sin clave) dice dónde están
esos trozos; SoundDS empieza después y los salta al reproducir.

  · Solo se pide el id del vídeo (nada del usuario) y se cachea 6 h.
  · Categorías: intro, sponsor, selfpromo y outro (silencio/créditos finales).
  · 404 = ese vídeo no tiene segmentos: lista vacía, sin error.
  · Si SponsorBlock no responde, lista vacía: la música nunca espera.
"""

import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

CATEGORIAS = ("intro", "sponsor", "selfpromo", "outro")
CACHE_SEGUNDOS = 6 * 3600
_cache = {}
_lock = threading.Lock()
_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


def id_de_video(referencia):
    """El id de 11 caracteres de una referencia/enlace de YouTube, o ''."""
    texto = str(referencia or "").strip()
    if _ID.match(texto):
        return texto
    m = re.search(r"(?:v=|youtu\.be/|/shorts/|/embed/)([A-Za-z0-9_-]{11})",
                  texto)
    return m.group(1) if m else ""


def _limpiar(datos):
    """Segmentos válidos, ordenados y fusionados si se solapan."""
    salida = []
    for s in datos or []:
        if not isinstance(s, dict):
            continue
        if s.get("category") not in CATEGORIAS:
            continue
        if (s.get("actionType") or "skip") != "skip":
            continue
        try:
            inicio, fin = (float(x) for x in (s.get("segment") or [0, 0]))
        except Exception:
            continue
        if fin - inicio < 0.5 or inicio < 0:
            continue
        salida.append({"inicio": round(inicio, 2), "fin": round(fin, 2),
                       "categoria": s["category"]})
    salida.sort(key=lambda x: x["inicio"])
    fusionados = []
    for s in salida:
        if fusionados and s["inicio"] <= fusionados[-1]["fin"] + 0.3:
            fusionados[-1]["fin"] = max(fusionados[-1]["fin"], s["fin"])
        else:
            fusionados.append(dict(s))
    return fusionados


def segmentos(video_id, _abrir=None):
    """[{inicio, fin, categoria}] de ese vídeo, o [] si no hay/falla."""
    vid = id_de_video(video_id)
    if not vid:
        return []
    ahora = time.time()
    with _lock:
        guardado = _cache.get(vid)
        if guardado and ahora - guardado[0] < CACHE_SEGUNDOS:
            return [dict(s) for s in guardado[1]]
    consulta = urllib.parse.urlencode(
        {"videoID": vid, "categories": json.dumps(list(CATEGORIAS))})
    url = "https://sponsor.ajay.app/api/skipSegments?" + consulta
    abrir = _abrir or urllib.request.urlopen
    try:
        peticion = urllib.request.Request(
            url, headers={"User-Agent": "SoundDS (musica familiar)"})
        with abrir(peticion, timeout=4) as respuesta:
            datos = json.loads(respuesta.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        datos = [] if e.code == 404 else None
    except Exception:
        datos = None
    if datos is None:
        return []  # sin cachear el fallo: se reintenta en la próxima
    limpios = _limpiar(datos)
    with _lock:
        _cache[vid] = (ahora, limpios)
    return [dict(s) for s in limpios]
