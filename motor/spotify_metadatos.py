"""Spotify como cerebro de metadatos de búsqueda (nunca audio).

Adaptador aislado: Client Credentials, una sola intentada por operación,
timeout corto, sin reintentos ni bucles. Sin claves, apagado o ante cualquier
fallo devuelve None y SoundDS sigue exactamente por el camino de siempre.
Las claves viven solo en variables de entorno del servidor.
"""
import base64
import json
import os
import re
import threading
import time
import unicodedata
import urllib.parse
import urllib.request

TIMEOUT = 1.2
CACHE_SEGUNDOS = 24 * 3600
CACHE_NEGATIVA_SEGUNDOS = 300
CIRCUITO_SEGUNDOS = 300
MAX_CACHE = 500
UMBRAL = 0.72
_lock = threading.Lock()
_token = {"valor": "", "hasta": 0.0}
_cache = {}
_circuito_hasta = 0.0


def _normalizar(t):
    t = unicodedata.normalize("NFD", str(t or ""))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9 ]+", " ", t.lower()).strip()


def _tokens(t):
    return set(p for p in _normalizar(t).split() if len(p) > 1)


def activado():
    if os.environ.get("SOUNDDS_SPOTIFY_METADATOS", "1").strip() == "0":
        return False
    return bool(os.environ.get("SPOTIFY_CLIENT_ID") and
                os.environ.get("SPOTIFY_CLIENT_SECRET"))


def _fallo():
    global _circuito_hasta
    with _lock:
        _circuito_hasta = time.time() + CIRCUITO_SEGUNDOS
    return None


def _http_json(url, datos=None, cabeceras=None):
    """Una intentada. Sin reintentos: si falla, se pasa al siguiente paso."""
    req = urllib.request.Request(url, data=datos, headers=cabeceras or {})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read().decode("utf-8"))


def _token_actual():
    ahora = time.time()
    with _lock:
        if _token["valor"] and ahora < _token["hasta"]:
            return _token["valor"]
    cid = os.environ.get("SPOTIFY_CLIENT_ID", "")
    sec = os.environ.get("SPOTIFY_CLIENT_SECRET", "")
    basico = base64.b64encode(("%s:%s" % (cid, sec)).encode()).decode()
    d = _http_json(
        "https://accounts.spotify.com/api/token",
        datos=urllib.parse.urlencode(
            {"grant_type": "client_credentials"}).encode(),
        cabeceras={"Authorization": "Basic " + basico,
                   "Content-Type": "application/x-www-form-urlencoded"})
    valor = str((d or {}).get("access_token") or "")
    if not valor:
        raise ValueError("sin token")
    with _lock:
        _token["valor"] = valor
        _token["hasta"] = ahora + max(60, int(d.get("expires_in") or 3600) - 60)
    return valor


def _confianza(consulta, titulo, artista):
    q, t, a = _tokens(consulta), _tokens(titulo), _tokens(artista)
    if not q or not t:
        return 0.0
    titulo_ok = len(q & t) / max(1, len(t))
    consulta_ok = len(q & (t | a)) / len(q)
    artista_ok = 1.0 if a and a <= q else (0.5 if a & q else 0.0)
    return round(0.45 * consulta_ok + 0.35 * titulo_ok + 0.20 * artista_ok, 3)


def reconocer(consulta):
    """Track oficial o None. Nunca bloquea con reintentos."""
    texto = str(consulta or "").strip()
    if len(texto) < 2 or not activado():
        return None
    clave = _normalizar(texto)
    ahora = time.time()
    with _lock:
        if ahora < _circuito_hasta:
            return None
        guardado = _cache.get(clave)
        if guardado and ahora < guardado[0]:
            return dict(guardado[1]) if guardado[1] else None
    try:
        token = _token_actual()
        q = urllib.parse.urlencode(
            {"q": texto, "type": "track", "limit": 5, "market": "ES"})
        d = _http_json("https://api.spotify.com/v1/search?" + q,
                       cabeceras={"Authorization": "Bearer " + token})
        items = ((d or {}).get("tracks") or {}).get("items") or []
        mejor = None
        for it in items:
            if not isinstance(it, dict) or not it.get("name"):
                continue
            artistas = ", ".join(
                str(a.get("name") or "") for a in it.get("artists") or []
                if isinstance(a, dict) and a.get("name"))
            conf = _confianza(texto, it.get("name"), artistas)
            if mejor is None or conf > mejor["confianza"]:
                album = it.get("album") or {}
                imgs = album.get("images") or []
                mejor = {
                    "titulo": str(it.get("name") or ""),
                    "artista": artistas,
                    "album": str(album.get("name") or ""),
                    "duracion": float(it.get("duration_ms") or 0) / 1000.0,
                    "portada": str((imgs[0] or {}).get("url") or "") if imgs else "",
                    "anio": str(album.get("release_date") or "")[:4],
                    "explicita": bool(it.get("explicit")),
                    "isrc": str((it.get("external_ids") or {}).get("isrc") or ""),
                    "spotify_id": str(it.get("id") or ""),
                    "confianza": conf,
                }
        if not mejor or mejor["confianza"] < UMBRAL:
            mejor = None
    except Exception:
        return _fallo()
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
                     isrc=oficial["isrc"], spotify_id=oficial["spotify_id"],
                     metadatos_fuente="spotify",
                     metadatos_confianza=oficial["confianza"])
            clave = oficial["isrc"] or oficial["spotify_id"]
            if clave in vistos:
                salida[vistos[clave]]["duplicados"] = \
                    salida[vistos[clave]].get("duplicados", 0) + 1
                continue
            vistos[clave] = len(salida)
        salida.append(r)
    return salida
