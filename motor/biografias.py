# SoundDS — BIOGRAFÍAS: quién es el artista, en su idioma.
#
# De la Wikipedia en castellano o catalán. Es gratis, sin clave y sin registro:
# solo hay que decirle quién eres (un User-Agent con contacto), que es lo que
# pide su política de uso.
#
# Regla de honestidad: si no se encuentra el artículo, se devuelve None y la
# ficha se queda como estaba. NUNCA se rellena con texto inventado.

import logging
import urllib.parse

log = logging.getLogger("soundds.biografias")

UA = {"User-Agent": "SoundDS/1.5 (uso familiar privado; albert@ejemplo.com)",
      "Accept": "application/json"}


def _get(url):
    import json
    import urllib.request
    try:
        pet = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(pet, timeout=12) as f:
            return json.loads(f.read().decode("utf-8"))
    except Exception as e:
        log.info("wikipedia no ha respondido: %s", e)
        return None


def _norm(texto):
    """Para buscar en Wikipedia: tal cual, pero recortado."""
    return (texto or "").strip()[:90]


def biografia(artista, idioma="es"):
    """El resumen de la Wikipedia de ese artista, o None.

    Devuelve: {artista, titulo, resumen, foto, wikipedia}
      · resumen: dos o tres frases, en lenguaje de persona
      · foto: la imagen del artículo (puede faltar)
    """
    if not artista or not _norm(artista):
        return None
    nombre = _norm(artista)
    # La Wikipedia en catalán para los que la tengan, y castellano para el
    # resto. Si no existe el artículo en catalán, se busca en castellano: es
    # mejor una biografía en otro idioma que ninguna.
    for lang in ((idioma if idioma in ("es", "ca") else "es"), "es", "en"):
        if not lang:
            continue
        ruta = urllib.parse.quote(nombre.replace(" ", "_"), safe="")
        d = _get("https://%s.wikipedia.org/api/rest_v1/page/summary/%s"
                 % (lang, ruta))
        if not d or not isinstance(d, dict):
            continue
        resumen = (d.get("extract") or "").strip()
        if not resumen:
            continue
        # Los artículos de desambiguación no son biografías: se descartan.
        if (d.get("type") or "") == "disambiguation":
            continue
        foto = ""
        imagenes = d.get("originalimage") or d.get("thumbnail") or {}
        if isinstance(imagenes, dict):
            foto = imagenes.get("source") or ""
        return {"artista": nombre,
                "titulo": (d.get("title") or nombre),
                "resumen": resumen[:900],
                "foto": foto,
                "idioma_wiki": lang,
                "wikipedia": (d.get("content_urls") or {}).get("desktop", {})
                             .get("page", "")}
    return None