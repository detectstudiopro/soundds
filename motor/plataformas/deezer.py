"""Adaptador de Deezer: envuelve el lector que SoundDS ya tenía.

La importación de Deezer funciona desde el 15/11/2026 con la API pública sin
clave (`api.deezer.com`) y devuelve ISRC, duración y portada. Aquí no se
reescribe: el adaptador llama al lector que ya está en `motor/fuentes.py`,
para que no haya dos versiones de la misma regla.

  · Sin cuenta, sin clave, sin coste.
  · Listas públicas. El enlace corto de compartir se resuelve solo.
"""

from . import base


def reconoce(url):
    u = (url or "").lower()
    return ("deezer.com" in u or "link.deezer.com" in u
            or "deezer.page.link" in u)


def obtener(url):
    # import perezoso: `fuentes` importa este paquete al vuelo y no queremos
    # un bucle de importación en el arranque del servidor
    from motor import fuentes
    canciones = fuentes.importar_lista_deezer(url)
    if not canciones:
        raise base.Limitacion(
            "No se ha podido leer esa lista de Deezer: o es privada o el "
            "enlace no es de una lista.",
            "importar.deezerVacia")
    # El nombre de la lista no lo da el lector antiguo (solo las canciones):
    # se pide aparte, sin bloquear la importación si falla.
    nombre = _nombre_deezer(url) or ""
    return {"nombre": nombre, "canciones": canciones,
            "plataforma": "deezer", "aviso": None}


def _nombre_deezer(url):
    import json
    import re
    texto = (url or "").strip()
    if "link.deezer.com" in texto or "/s/" in texto.split("?")[0]:
        texto = base.resolver_enlace(texto)
    m = re.search(r"playlist/(\d+)", texto)
    if not m:
        return None
    d = base.http_json("https://api.deezer.com/playlist/" + m.group(1))
    if isinstance(d, dict):
        return d.get("title")
    return None
