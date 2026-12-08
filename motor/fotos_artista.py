# SoundDS — FOTOS DE ARTISTA: el retrato, no la portada del disco.
#
# Para qué: en la Biblioteca (y en el carrusel de Inicio) los artistas se
# veían con la carátula de una de sus canciones. Queda bien, pero una foto
# del artista o del grupo se lee mucho mejor, sobre todo en círculo.
#
# De dónde sale la foto (en este orden, y sin ninguna clave ni registro):
#
#   1. Deezer       retrato limpio y cuadrado (500×500). La API pública de
#                   búsqueda de artistas no hace falta identificarse.
#   2. Wikipedia    la imagen del artículo del artista, en castellano.
#                   Es la misma fuente que ya usan las biografías.
#   3. Nada         se devuelve cadena vacía y quien pinta usa la portada
#                   de la canción, que es lo que había antes.
#
# Reglas de convivencia con el servidor (OuiHeberg) y con el usuario:
#   · UNA consulta por artista, y se guarda en la base de datos (tabla
#     `artista_fotos`). La segunda vez ya es local: no se vuelve a molestar
#     a nadie ni se hace esperar a la pantalla.
#   · También se guarda el «no hay foto» (cadena vacía), con la misma fecha,
#     para no preguntar otra vez por un artista que no tiene.
#   · Todo va con tiempo de espera corto: si la red está lenta, se responde
#     con lo que haya (o con nada) en vez de dejar colgada la pantalla.
#
# Este módulo NO pide sesión ni datos del usuario: solo nombres de artista.

import logging
import time
import urllib.parse
import urllib.request

log = logging.getLogger("soundds.fotos_artista")

UA = {
    "User-Agent": "SoundDS/1.5 (uso familiar privado; albert@ejemplo.com)",
    "Accept": "application/json",
}

# Cada foto se refresca como mucho una vez cada 90 días: un artista puede
# estrenar retrato, pero no cambia cada semana.
CADUCIDAD_DIAS = 90


def _get_json(url):
    try:
        pet = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(pet, timeout=6) as f:
            import json

            return json.loads(f.read().decode("utf-8", "replace"))
    except Exception as e:
        log.info("foto de artista: %s no ha respondido (%s)", url, e)
        return None


def _foto_deezer(artista):
    """Retrato del artista en Deezer, o cadena vacía."""
    q = urllib.parse.quote_plus((artista or "")[:80])
    if not q:
        return ""
    d = _get_json("https://api.deezer.com/search/artist?q=%s&limit=3" % q)
    if not isinstance(d, dict):
        return ""
    for r in d.get("data") or []:
        # El nombre tiene que CASAR de verdad: Deezer devuelve propuestas
        # parecidas y no queremos la foto de otro artista con nombre
        # parecido (Albert, 08/12/2026).
        if (r.get("name") or "").strip().lower() != (artista or "").strip().lower():
            continue
        # 500×500: de sobra para un círculo de 88 px, y pesa poco.
        url = (r.get("picture_big") or r.get("picture_xl") or "").strip()
        if url:
            return url
    return ""


def _foto_wikipedia(artista):
    """La imagen del artículo de la Wikipedia en castellano, o vacía.

    Reutiliza el módulo de biografías: es la MISMA consulta que ya hace la
    ficha del artista, así que no se duplica el trabajo ni el código."""
    try:
        from motor.biografias import biografia

        bio = biografia(artista, "es") or {}
        return (bio.get("foto") or "").strip()
    except Exception as e:
        log.info("wikipedia no ha dado foto de %s: %s", artista, e)
        return ""


def foto_de_artista(artista, db=None, permitir_red=True):
    """La foto del artista (URL), la cadena vacía si no hay.

    Con `db` (una conexión sqlite3) se usa la tabla `artista_fotos` como
    caché: se lee primero y se escribe después. Sin `db` funciona igual,
    pero sin memoria.

    `permitir_red=False` es el modo «solo lo que ya sabes»: lo usa la
    biblioteca al pintar, para no hacer esperar a nadie."""
    nombre = (artista or "").strip()
    if not nombre:
        return ""

    guardada = None
    if db is not None:
        try:
            filas = db.execute(
                "SELECT url, cuando FROM artista_fotos WHERE artista=?", (nombre,)
            ).fetchall()
            if filas:
                guardada = filas[0]
        except Exception as e:
            log.info("caché de fotos ilegible: %s", e)

    if guardada is not None:
        url, cuando = guardada[0] or "", guardada[1] or ""
        try:
            from datetime import datetime

            fecha = datetime.strptime(cuando, "%Y-%m-%d %H:%M:%S")
            vieja = (time.time() - fecha.timestamp()) > CADUCIDAD_DIAS * 86400
        except Exception:
            vieja = True  # fecha ilegible: se vuelve a mirar
        if not vieja:
            return url.strip()
        # vieja: se pasa a la red de nuevo (y se actualiza la caché)

    if not permitir_red:
        return (guardada[0] or "").strip() if guardada else ""

    url = _foto_deezer(nombre) or _foto_wikipedia(nombre)
    url = (url or "").strip()
    if db is not None:
        try:
            db.execute(
                "INSERT OR REPLACE INTO artista_fotos"
                " (artista, url, fuente, cuando) VALUES (?,?,?,?)",
                (
                    nombre,
                    url,
                    "deezer"
                    if url and url.startswith("https://cdn-images")
                    else ("wikipedia" if url else ""),
                    time.strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )
            db.commit()
        except Exception as e:
            log.info("no pude guardar la foto de %s: %s", nombre, e)
    return url
