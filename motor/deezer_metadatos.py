"""Cadena de metadatos de búsqueda: Deezer -> iTunes -> MusicBrainz.

Nunca audio. Spotify quedó fuera el 28/12/2026 porque su Web API exige
Premium al propietario de la app y la casa es 0 €. Deezer, iTunes Search y
MusicBrainz no piden claves. Adaptador aislado y fail-fast: una sola
intentada por proveedor, timeout corto, plazo total acotado, sin reintentos
ni bucles. Cada proveedor tiene su circuito (5 min tras un fallo) y la
consulta se cachea (24 h si hay reconocimiento, 5 min si no). Apagado o ante
cualquier fallo total devuelve None y SoundDS sigue exactamente por el
camino de siempre. Solo metadatos; jamás audio de estos catálogos.
"""
import json
import os
import re
import threading
import time
import unicodedata
import urllib.parse
import urllib.request

TIMEOUT = 0.8            # Deezer
TIMEOUT_ITUNES = 0.6
TIMEOUT_MUSICBRAINZ = 1.2
PLAZO_TOTAL = 2.4        # la cadena entera, en paralelo a los proveedores
CACHE_SEGUNDOS = 24 * 3600
CACHE_NEGATIVA_SEGUNDOS = 300
CIRCUITO_SEGUNDOS = 300
MAX_CACHE = 500
UMBRAL = 0.72
_lock = threading.Lock()
_cache = {}
_circuito_hasta = 0.0    # Deezer (compatibilidad con pruebas/estrés)
_circuitos = {"itunes": 0.0, "musicbrainz": 0.0}


def _normalizar(t):
    t = unicodedata.normalize("NFD", str(t or ""))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9 ]+", " ", t.lower()).strip()


def _tokens(t):
    return set(p for p in _normalizar(t).split() if len(p) > 1)


def activado():
    if os.environ.get("SOUNDDS_METADATOS_CADENA", "1").strip() == "0":
        return False
    return os.environ.get("SOUNDDS_DEEZER_METADATOS", "1").strip() != "0"


def _proveedor_activo(nombre):
    return os.environ.get(
        "SOUNDDS_%s_METADATOS" % nombre.upper(), "1").strip() != "0"


def _circuito_abierto(nombre, ahora):
    with _lock:
        if nombre == "deezer":
            return ahora < _circuito_hasta
        return ahora < _circuitos.get(nombre, 0.0)


def _abrir_circuito(nombre):
    global _circuito_hasta
    with _lock:
        if nombre == "deezer":
            _circuito_hasta = time.time() + CIRCUITO_SEGUNDOS
        else:
            _circuitos[nombre] = time.time() + CIRCUITO_SEGUNDOS


def _http_json(url, timeout=TIMEOUT):
    """Una intentada. Sin reintentos: si falla, se pasa al siguiente paso."""
    req = urllib.request.Request(
        url, headers={"User-Agent": "SoundDS/5.0.8 (https://soundds.duckdns.org)",
                 "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _confianza(consulta, titulo, artista):
    q, t, a = _tokens(consulta), _tokens(titulo), _tokens(artista)
    if not q or not t:
        return 0.0
    titulo_ok = len(q & t) / max(1, len(t))
    consulta_ok = len(q & (t | a)) / len(q)
    artista_ok = 1.0 if a and a <= q else (0.5 if a & q else 0.0)
    return round(0.45 * consulta_ok + 0.35 * titulo_ok + 0.20 * artista_ok, 3)


def _mejor(consulta, candidatos):
    mejor = None
    for c in candidatos:
        if not c.get("titulo"):
            continue
        c["confianza"] = _confianza(consulta, c["titulo"], c.get("artista"))
        if mejor is None or c["confianza"] > mejor["confianza"]:
            mejor = c
    if not mejor or mejor["confianza"] < UMBRAL:
        return None
    return mejor


def _deezer(texto, timeout):
    q = urllib.parse.urlencode({"q": texto, "limit": 5})
    d = _http_json("https://api.deezer.com/search?" + q, timeout=timeout)
    if not isinstance(d, dict) or d.get("error") or not isinstance(d.get("data"), list):
        raise ValueError("respuesta Deezer no válida")
    salida = []
    for it in d["data"]:
        if not isinstance(it, dict):
            continue
        album = it.get("album") or {}
        salida.append({
            "titulo": str(it.get("title") or ""),
            "artista": str((it.get("artist") or {}).get("name") or ""),
            "album": str(album.get("title") or ""),
            "duracion": float(it.get("duration") or 0),
            "portada": str(album.get("cover_xl") or album.get("cover_big") or ""),
            "anio": str(it.get("release_date") or "")[:4],
            "explicita": bool(it.get("explicit_lyrics")),
            "isrc": str(it.get("isrc") or ""),
            "deezer_id": str(it.get("id") or ""),
            "id_externo": str(it.get("id") or ""),
            "fuente_metadatos": "deezer",
        })
    return _mejor(texto, salida)


def _itunes(texto, timeout):
    q = urllib.parse.urlencode(
        {"term": texto, "entity": "song", "limit": 5})
    d = _http_json("https://itunes.apple.com/search?" + q, timeout=timeout)
    if not isinstance(d, dict) or not isinstance(d.get("results"), list):
        raise ValueError("respuesta iTunes no válida")
    salida = []
    for it in d["results"]:
        if not isinstance(it, dict):
            continue
        salida.append({
            "titulo": str(it.get("trackName") or ""),
            "artista": str(it.get("artistName") or ""),
            "album": str(it.get("collectionName") or ""),
            "duracion": float(it.get("trackTimeMillis") or 0) / 1000.0,
            "portada": str(it.get("artworkUrl100") or "").replace(
                "100x100", "600x600"),
            "anio": str(it.get("releaseDate") or "")[:4],
            "explicita": it.get("trackExplicitness") == "explicit",
            "isrc": "",
            "deezer_id": "",
            "id_externo": str(it.get("trackId") or ""),
            "fuente_metadatos": "itunes",
        })
    return _mejor(texto, salida)


def _musicbrainz(texto, timeout):
    q = urllib.parse.urlencode(
        {"query": texto, "fmt": "json", "limit": 5})
    d = _http_json(
        "https://musicbrainz.org/ws/2/recording?" + q, timeout=timeout)
    if not isinstance(d, dict) or not isinstance(d.get("recordings"), list):
        raise ValueError("respuesta MusicBrainz no válida")
    salida = []
    for it in d["recordings"]:
        if not isinstance(it, dict):
            continue
        artista = str(it.get("artist-credit-phrase") or "")
        if not artista:
            artista = "".join(
                str((c.get("artist") or {}).get("name") or "")
                + str(c.get("joinphrase") or "")
                for c in it.get("artist-credit") or []
                if isinstance(c, dict))
        releases = [r for r in it.get("releases") or [] if isinstance(r, dict)]
        album = releases[0] if releases else {}
        isrcs = it.get("isrcs") or []
        salida.append({
            "titulo": str(it.get("title") or ""),
            "artista": artista,
            "album": str(album.get("title") or ""),
            "duracion": float(it.get("length") or 0) / 1000.0,
            "portada": "",
            "anio": str(it.get("first-release-date")
                        or album.get("date") or "")[:4],
            "explicita": False,
            "isrc": str(isrcs[0] if isrcs else ""),
            "deezer_id": "",
            "id_externo": str(it.get("id") or ""),
            "fuente_metadatos": "musicbrainz",
        })
    return _mejor(texto, salida)


_CADENA = (
    ("deezer", _deezer, TIMEOUT),
    ("itunes", _itunes, TIMEOUT_ITUNES),
    ("musicbrainz", _musicbrainz, TIMEOUT_MUSICBRAINZ),
)


def reconocer(consulta):
    """Track oficial o None. Deezer -> iTunes -> MusicBrainz, a la primera."""
    texto = str(consulta or "").strip()
    if len(texto) < 2 or not activado():
        return None
    clave = _normalizar(texto)
    ahora = time.time()
    with _lock:
        guardado = _cache.get(clave)
        if guardado and ahora < guardado[0]:
            return dict(guardado[1]) if guardado[1] else None
    plazo = time.monotonic() + PLAZO_TOTAL
    mejor = None
    for nombre, funcion, tope in _CADENA:
        restante = plazo - time.monotonic()
        if restante <= 0.05:
            break
        if not _proveedor_activo(nombre):
            continue
        if _circuito_abierto(nombre, time.time()):
            continue
        try:
            mejor = funcion(texto, timeout=min(tope, restante))
        except Exception:
            _abrir_circuito(nombre)
            mejor = None
            continue
        if mejor:
            break
    ahora = time.time()
    with _lock:
        if len(_cache) >= MAX_CACHE:
            _cache.clear()
        _cache[clave] = (
            ahora + (CACHE_SEGUNDOS if mejor else CACHE_NEGATIVA_SEGUNDOS),
            dict(mejor) if mejor else None)
    return dict(mejor) if mejor else None


_MARCAS = (
    ("karaoke", ("karaoke", "instrumental karaoke")),
    ("directo", ("live", "en directo", "en vivo", "directo")),
    ("remix", ("remix", "rework", "edit")),
    ("acustica", ("acoustic", "acustica", "unplugged")),
    ("cover", ("cover", "version de", "tributo", "tribute")),
)


def tipo_version(titulo, artista="", oficial=None):
    t = " " + _normalizar(titulo) + " "
    for tipo, marcas in _MARCAS:
        if any(" " + _normalizar(m) + " " in t for m in marcas):
            return tipo
    if oficial and artista:
        a, oa = _tokens(artista), _tokens(oficial.get("artista"))
        if a and oa and not (a & oa) and "topic" not in _normalizar(artista):
            return "cover"
    return "original"


def enriquecer(resultados, oficial):
    """Limpia/deduplica solo coincidencias claras; versiones marcadas, no ocultas."""
    if not oficial:
        return resultados
    fuente = oficial.get("fuente_metadatos") or "deezer"
    salida, vistos = [], {}
    for r in resultados:
        r = dict(r)
        tipo = tipo_version(r.get("titulo"), r.get("artista"), oficial)
        r["version_tipo"] = tipo
        titulo_ok = bool(_tokens(r.get("titulo")) & _tokens(oficial["titulo"]))
        artista_ok = bool(_tokens(r.get("artista")) & _tokens(oficial["artista"]))
        dur_ok = (not r.get("duracion") or not oficial.get("duracion") or
                  abs(float(r["duracion"]) - oficial["duracion"]) <= 4)
        coincide = titulo_ok and dur_ok and (artista_ok or tipo == "original")
        if coincide and tipo == "original":
            r.update(titulo=oficial["titulo"], artista=oficial["artista"],
                     album=oficial["album"] or r.get("album", ""),
                     portada=oficial["portada"] or r.get("portada", ""),
                     anio=oficial["anio"] or r.get("anio", ""),
                     explicita=oficial["explicita"],
                     isrc=oficial["isrc"], deezer_id=oficial.get("deezer_id", ""),
                     metadatos_id=oficial.get("id_externo", ""),
                     metadatos_fuente=fuente,
                     metadatos_confianza=oficial["confianza"])
            clave = oficial["isrc"] or (
                "%s:%s" % (fuente, oficial.get("id_externo"))
                if oficial.get("id_externo") else "")
            if clave and clave in vistos:
                salida[vistos[clave]]["duplicados"] = \
                    salida[vistos[clave]].get("duplicados", 0) + 1
                continue
            if clave:
                vistos[clave] = len(salida)
        salida.append(r)
    return salida
