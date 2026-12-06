"""SoundDS — PÓDCASTS: leer feeds RSS y buscar en el catálogo de Apple.

Los pódcasts NO se guardan en el servidor: son feeds RSS con la dirección del
audio de cada episodio, y ese audio se STREMEA igual que las canciones de
YouTube. Lo único que se guarda es la lista (unos KB por pódcast), igual que
las referencias de las canciones.

Sin dependencias: urllib + xml.etree, que vienen con Python.
"""

import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET


TIMEOUT = 20

# espacios de nombres que usan los feeds de verdad
_NS = {
    "itunes": "http://www.itunes.com/dtds/podcast-1.0.dtd",
    "content": "http://purl.org/rss/1.0/modules/content/",
    "atom": "http://www.w3.org/2005/Atom",
    "dc": "http://purl.org/dc/elements/1.1/",
    "psc": "http://podlove.org/simple-chapters",
}


def _get(url, timeout=TIMEOUT):
    """Baja una URL y devuelve los bytes (o None si no se puede).

    También lee ficheros locales (file://): sirve para probar el lector con
    un feed de mentira sin depender de la red."""
    try:
        if str(url).lower().startswith("file://"):
            from urllib.request import url2pathname
            ruta = url2pathname(str(url)[7:])
            with open(ruta, "rb") as f:
                return f.read()
    except Exception:
        return None
    try:
        r = urllib.request.Request(url, headers={
            "User-Agent": "SoundDS (uso propio)",
            "Accept": "*/*",
        })
        with urllib.request.urlopen(r, timeout=timeout) as f:
            return f.read()
    except Exception:
        return None


def _txt(nodo, ruta, ns=None):
    """El texto de un nodo hijo, sin espacios alrededor."""
    if nodo is None:
        return ""
    encontrado = nodo.find(ruta, ns) if ns else nodo.find(ruta)
    if encontrado is None or encontrado.text is None:
        return ""
    return encontrado.text.strip()


def _segundos(texto):
    """Duración en segundos a partir de lo que diga el feed.

    Los feeds la dan de tres maneras: «3610» (segundos), «01:00:10» o
    «1 h 10 s». Se aceptan las tres; si no se entiende, 0 (que es «no se
    sabe», y el reproductor ya lo maneja)."""
    if not texto:
        return 0
    t = texto.strip()
    if re.fullmatch(r"\d+(\.\d+)?", t):
        return int(float(t))
    if ":" in t:
        partes = [p for p in t.split(":") if p != ""]
        try:
            total = 0
            for p in partes:
                total = total * 60 + int(float(p))
            return total
        except Exception:
            return 0
    m = re.match(r"(?:(\d+)\s*h)?\s*(?:(\d+)\s*m)?\s*(?:(\d+)\s*s)?", t)
    if m and any(m.groups()):
        h, mi, s = (int(x) if x else 0 for x in m.groups())
        return h * 3600 + mi * 60 + s
    return 0


def _limpiar_html(texto):
    """Quita las etiquetas HTML de la descripción (los feeds vienen sucias)."""
    if not texto:
        return ""
    sin = re.sub(r"<[^>]+>", " ", texto)
    sin = re.sub(r"\s+", " ", sin).strip()
    return sin[:400]


def _texto_completo(nodo, ruta, ns=None):
    """TODO el texto de un hijo, aunque traiga HTML dentro.

    `nodo.text` solo da lo que hay ANTES de la primera etiqueta hija: con
    «<p>Hola</p> a todos» devolvía cadena vacía (cazado por
    tests/test_podcasts.py)."""
    if nodo is None:
        return ""
    encontrado = nodo.find(ruta, ns) if ns else nodo.find(ruta)
    if encontrado is None:
        return ""
    return "".join(encontrado.itertext()).strip()


def _portada_de(nodo, base=None):
    """La carátula: itunes:image, o la del primer enclosure de imagen.

    itunes:image suele venir VACÍO y con la dirección en el atributo href;
    leerle el texto no daba nada (cazado por tests/test_podcasts.py)."""
    imagen = nodo.find("itunes:image", _NS)
    if imagen is not None:
        href = (imagen.get("href") or "").strip()
        if href:
            return href
        texto = (imagen.text or "").strip()
        if texto:
            return texto
    # RSS 2.0 con <image><url>…</url></image>
    imagen = nodo.find("image")
    if imagen is not None:
        url = _txt(imagen, "url")
        if url:
            return url
    return ""


# ------------------------------------------------------------------ búsqueda
def buscar(texto, limite=25):
    """Busca pódcasts por nombre en el catálogo de Apple (gratis, sin cuenta).

    Devuelve fichas con lo que se ve en la lista: nombre, autor y carátula.
    Ninguno se guarda hasta que el usuario elige uno."""
    q = (texto or "").strip()
    if len(q) < 2:
        return []
    url = "https://itunes.apple.com/search?" + urllib.parse.urlencode({
        "term": q, "entity": "podcast",
        "limit": max(5, min(int(limite or 25), 50))})
    datos = _get(url)
    if not datos:
        return []
    try:
        d = json.loads(datos.decode("utf-8", "replace"))
    except Exception:
        return []
    salida = []
    for r in (d or {}).get("results") or []:
        nombre = (r.get("collectionName") or r.get("trackName") or "").strip()
        feed = (r.get("feedUrl") or "").strip()
        if not nombre or not feed:
            continue
        salida.append({
            "titulo": nombre,
            "autor": (r.get("artistName") or "").strip(),
            "portada": (r.get("artworkUrl600") or r.get("artworkUrl100") or "")
                      .replace("100x100", "600x600"),
            "feed": feed,
            "fuente": "itunes",
            "generos": [g for g in (r.get("genres") or []) if g][:3],
        })
    return salida


# ------------------------------------------------------------------- el feed
def feed(url):
    """Lee un feed RSS y devuelve el pódcast con sus episodios.

    Respeta lo que diga el feed: si no trae episodios con audio, se avisa.
    Devuelve ok=False con un error legible cuando no se puede leer."""
    url = (url or "").strip()
    if not url.lower().startswith(("http://", "https://", "file://")):
        return {"ok": False, "error": "la dirección no es un enlace válido"}
    datos = _get(url, timeout=25)
    if not datos:
        return {"ok": False, "error": "no se ha podido leer el feed"}
    try:
        raiz = ET.fromstring(datos)
    except Exception:
        return {"ok": False, "error": "el feed no es XML válido"}

    # RSS 2.0 (<rss><channel>) o Atom (<feed>)
    canal = raiz.find("channel")
    atom = raiz if raiz.tag.endswith("feed") else None

    if canal is not None:
        titulo = _txt(canal, "title")
        autor = _txt(canal, "itunes:author", _NS) or _txt(canal, "managingEditor")
        descripcion = _limpiar_html(_texto_completo(canal, "description") or
                                    _texto_completo(canal, "itunes:summary", _NS))
        portada = _portada_de(canal)
        episodios = _episodios_rss(canal)
    elif atom is not None:
        # Atom lleva TODO con espacio de nombres: sin él no se encuentra nada.
        a = "{http://www.w3.org/2005/Atom}"
        titulo = _txt(atom, a + "title")
        autor = _txt(atom, a + "author/" + a + "name")
        descripcion = _limpiar_html(_txt(atom, a + "subtitle")
                                    or _txt(atom, a + "summary"))
        portada = _txt(atom, "itunes:image", _NS) or _portada_de(atom)
        episodios = _episodios_atom(atom)
    else:
        return {"ok": False, "error": "el feed no tiene canal ni atom"}

    if not titulo:
        return {"ok": False, "error": "el feed no dice cómo se llama"}

    return {"ok": True,
            "podcast": {"titulo": titulo, "autor": autor, "descripcion": descripcion,
                        "portada": portada, "feed": url},
            "episodios": episodios}


def _episodios_rss(canal):
    salida = []
    for item in canal.findall("item"):
        titulo = _txt(item, "title")
        if not titulo:
            continue
        audio = ""
        enc = item.find("enclosure")
        if enc is not None and (enc.get("type") or "").startswith("audio"):
            audio = (enc.get("url") or "").strip()
        if not audio:
            # algunos feeds lo ponen en media:content
            for m in item.findall("{http://search.yahoo.com/mrss/}content"):
                if (m.get("type") or "").startswith("audio"):
                    audio = (m.get("url") or "").strip()
                    break
        if not audio:
            continue
        guid = _txt(item, "guid") or audio
        salida.append({
            "guid": guid[:300],
            "titulo": titulo[:300],
            "descripcion": _limpiar_html(_texto_completo(item, "description") or
                                          _texto_completo(item, "itunes:summary", _NS)),
            "duracion": _segundos(_txt(item, "itunes:duration", _NS)),
            "publicado": _txt(item, "pubDate")[:40],
            "audio": audio[:900],
            "portada": _portada_de(item) or "",
        })
    return salida[:200]


def _episodios_atom(raiz):
    salida = []
    for entry in raiz.findall("{http://www.w3.org/2005/Atom}entry"):
        titulo = _txt(entry, "{http://www.w3.org/2005/Atom}title")
        audio = ""
        for link in entry.findall("{http://www.w3.org/2005/Atom}link"):
            if (link.get("type") or "").startswith("audio") and link.get("href"):
                audio = link.get("href").strip()
                break
        if not titulo or not audio:
            continue
        guid = _txt(entry, "{http://www.w3.org/2005/Atom}id") or audio
        salida.append({
            "guid": guid[:300],
            "titulo": titulo[:300],
            "descripcion": _limpiar_html(_txt(entry, "{http://www.w3.org/2005/Atom}summary")),
            "duracion": _segundos(_txt(entry, "itunes:duration", _NS)),
            "publicado": _txt(entry, "{http://www.w3.org/2005/Atom}published")[:40],
            "audio": audio[:900],
            "portada": "",
        })
    return salida[:200]