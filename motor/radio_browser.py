"""SoundDS — emisoras de radio españolas (Radio Browser).

Datos de la comunidad, gratis y sin clave. No se inventa ninguna emisora:
todo lo que se devuelve viene de `radio-browser.info`.

Dos piezas:

  · `emisoras_espanolas()` — trae las emisoras de España y las agrupa por
    categoría (generalistas, de comunidades, musicales, deportivas, otras).
  · el mapa `uuid → url` — el audio NO se manda al cliente. El cliente pide
    `/api/radio/audio?u=<uuid>` y el servidor es quien conoce la dirección.
    Así nadie puede usar el paso para alcanzar una dirección cualquiera.

Coste: 0 €, 0 disco (nada se guarda), 0 CPU en el Mac de casa.
"""

import io
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

# Nodos del directorio, por si uno no contesta. Los dos primeros son los que
# resuelven desde la red de casa (08/12/2026: nl1/fr1/at1 no resuelven aquí);
# los demás se quedan al final por si algún día sí.
NODOS = (
    "https://de1.api.radio-browser.info/json",
    "https://de2.api.radio-browser.info/json",
    "https://nl1.api.radio-browser.info/json",
    "https://fr1.api.radio-browser.info/json",
    "https://at1.api.radio-browser.info/json",
)

# Cuánto se recuerda la lista sin volver a pedirla (segundos).
CACHE_SEGUNDOS = 600
# Cuántas emisoras como mucho se guardan en el mapa uuid → url.
MAX_UUIDS = 3000
# Copia de la última lista buena, por si el directorio no contesta. UN solo
# fichero que se sustituye cada vez (nunca se acumulan copias) y pesa poco:
# son unos 150 KB con 200 emisoras.
RUTA_CACHE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "datos",
    "radios-cache.json",
)
# Una copia de más de 7 días ya no es de fiar: se descarta.
CACHE_CADUCIDAD = 7 * 24 * 3600
# Semilla: un volcado de la lista buena que VIAJA EN EL PAQUETE. Así un
# contenedor recién arrancado enseña emisoras desde el primer segundo, aunque
# el directorio esté caído o la red vaya lenta. En cuanto llega la lista de
# verdad, se olvida de ella.
RUTA_SEMILLA = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "semilla-radios.json"
)
# El hilo que refresca la lista por detrás, sin molestar a nadie.
_hilo_refresco = None

PAIS = "ES"

# Las categorías, en el orden en que se ven.
CATEGORIAS = (
    ("generalistas", "Generalistas"),
    ("comunidades", "De comunidades"),
    ("musicales", "Musicales"),
    ("deportivas", "Deportivas"),
    ("otras", "Otras"),
)

# Las generalistas de siempre. Son nombres REALES, no enlaces: el stream se
# saca del directorio como el de las demás. Solo se usa para ordenar, nunca
# para inventar una emisora que el directorio no da.
GENERALISTAS = (
    "rne",
    "radio nacional",
    "radio 1",
    "radio 3",
    "radio 5",
    "radio clásica",
    "radio clasica",
    "esradio",
    "onda cero",
    "cope",
    "cadena ser",
)

# Las de comunidad: las autonomicas y las de cada ciudad.
COMUNIDADES = (
    "catalunya",
    "catradio",
    "rac1",
    "rac105",
    "icat",
    "catinfo",
    "canal sur",
    "rtva",
    "eitb",
    "onda vasca",
    "galicia",
    "tv3",
    "ib3",
    "rtvl",
    "aragón",
    "aragon radio",
    "cantabria",
    "asturias",
    "navarra",
    "castilla",
    "extremadura",
    "murcia",
    "baleares",
    "canarias",
    "andaluc",
    "valencia",
    # Las públicas autonómicas y sus segundas cadenas: sin esto se quedaban
    # fuera de «De comunidades» (Albert, 09/12/2026: «falta Catalunya Ràdio y
    # otras»). Catalunya Ràdio como tal no está en el directorio, pero sus
    # segundas cadenas y el resto de autonómicas sí.
    "catradio",
    "catràdio",
    "catalunya",
    "ccma",
    "rtvc",
    "rtvv",
    "radio nacional catalunya",
    "rab ràdio",
    "rab radio",
    "illes balears",
    "pais vasco",
    "país vasco",
    "euskadi",
    "euskal",
    "galicia",
    "galega",
    "crtvg",
    "tv de galicia",
    "aragones",
    "arago",
    "castilla",
    "extremadura",
    "asturias",
    "cantabria",
    "navarra",
    "rioja",
    "region de murcia",
    "rtv cyl",
    "cyl tv",
    "junta de andalucia",
    # OJO: "ràdio" a solas NUNCA va en esta lista: se lleva por delante
    # a "Radio Nacional", "esRadio" y media guía de generalistas (08/12/2026).
    "radio olot",
    "ona mediterrània",
)

# Palabras que delatan una emisora de música.
MUSICA = (
    "music",
    "música",
    "musica",
    "pop",
    "rock",
    "dance",
    "jazz",
    "latina",
    "latino",
    "reggaeton",
    "house",
    "electro",
    "oldies",
    "80s",
    "90s",
    "hits",
    "indie",
    "clásic",
    "classic",
    "flamenco",
    "rumba",
    "urbano",
    "trance",
    "chill",
    "ambient",
    "baladas",
    "romantic",
    "salsa",
    "bachata",
    "techno",
    "remember",
    "smooth",
    "gospel",
    "religios",
    "top 40",
    "top40",
)

# Palabras que delatan deporte.
DEPORTE = ("sport", "deporte", "deportes", "marca", "fútbol", "futbol", "racing")

# uuid → url resuelta. Solo memoria: se pierde al reiniciar y ya está.
_urls_por_uuid = {}
# Una memoria por lista: España y Mundo. Se guardan separadas para que cambiar
# de ámbito no tenga que volver a pedir la misma lista al directorio.
_cache = {"cuando": 0.0, "datos": None}
_cache_mundo = {"cuando": 0.0, "datos": None}


def _normalizar(texto):
    """Minúsculas y sin acentos, para comparar nombres sin discutir."""
    if not texto:
        return ""
    t = str(texto).strip().lower()
    for a, b in (
        ("á", "a"),
        ("à", "a"),
        ("é", "e"),
        ("è", "e"),
        ("í", "i"),
        ("ì", "i"),
        ("ó", "o"),
        ("ò", "o"),
        ("ú", "u"),
        ("ü", "u"),
        ("ñ", "n"),
        ("ç", "c"),
    ):
        t = t.replace(a, b)
    return " ".join(t.split())


def _contiene(texto, palabras):
    """¿Está alguna de estas palabras en el texto? Los dos sin acentos.

    Si no se normalizan TAMBIÉN las palabras de la lista, un patrón con
    acento («ràdio») nunca encaja con el texto ya normalizado («radio») y las
    emisoras se van a «otras» sin motivo (08/12/2026)."""
    t = _normalizar(texto)
    if not t:
        return False
    return any(p in t for p in (_normalizar(p) for p in palabras if p))


def _get(ruta, tiempo=12):
    """Pide un JSON al directorio, probando los nodos hasta que uno conteste.

    Un 503 del directorio suele ser de pasada (va por turnos): se reintenta
    el mismo nodo una vez antes de rendirse (08/12/2026: dio 503 varias veces
    seguidas y al minuto volvía a responder)."""
    ultimo = None
    for nodo in NODOS:
        for intento in range(2):
            try:
                req = urllib.request.Request(
                    nodo + ruta,
                    headers={"User-Agent": "SoundDS/2.2 (radio familiar privada)"},
                )
                with urllib.request.urlopen(req, timeout=tiempo) as f:
                    return json.loads(f.read().decode("utf-8", "replace"))
            except urllib.error.HTTPError as e:
                ultimo = e
                # 503 y 429 son «vuelve en un rato», no «no existe»
                if e.code in (503, 429) and intento == 0:
                    time.sleep(1.5)
                    continue
                break
            except Exception as e:  # un nodo caído: se prueba el siguiente
                ultimo = e
                break
    if ultimo:
        raise ultimo


def _logo(e):
    """El logo de la emisora, o cadena vacía si no trae uno de verdad.

    Algunas emisoras del directorio traen literalmente «null» o «none» en el
    favicon: si se guarda tal cual, el navegador pide /null y la consola se
    llena de errores (09/12/2026)."""
    logo = (e.get("favicon") or "").strip()
    if logo.lower() in ("null", "none", "undefined", ""):
        return ""
    if not logo.lower().startswith(("http://", "https://")):
        return ""
    return logo


def _ficha(e):
    """La emisora del directorio, tal como la ve la app (nada inventado)."""
    url = e.get("url_resolved") or e.get("url") or ""
    return {
        "uuid": e.get("stationuuid") or "",
        "nombre": (e.get("name") or "").strip(),
        "logo": _logo(e),
        "pais": e.get("countrycode") or "",
        "pais_nombre": (e.get("country") or "").strip(),
        "idioma": (e.get("language") or "").strip(),
        "etiquetas": (e.get("tags") or "").strip(),
        "codec": (e.get("codec") or "").strip(),
        "bitrate": e.get("bitrate") or 0,
        "votos": e.get("votes") or 0,
        # si no va en https, suena POR EL SERVIDOR: se dice con honradez
        "por_servidor": not str(url).startswith("https://"),
        # Las que van en https se pueden oír DIRECTAS, sin pasar por el
        # servidor: es más fiable (si nuestro paso falla, la emisora suena
        # igual) y no gasta ancho de banda del contenedor. Son direcciones
        # públicas de emisoras: no hay nada que ocultar.
        "url_directa": url if str(url).startswith("https://") else "",
        "url": url,
    }


def categoria_de(ficha):
    """En qué cajón va esta emisora.

    Manda lo que la emisora DICE de sí misma (sus etiquetas) antes que su
    nombre: «Cadena 100» se llama Cadena pero es música, y «CatMúsica» lleva
    Catalunya en el nombre y también es música (08/12/2026: lo pillaron dos
    pruebas). Los nombres solo se usan para las generalistas y las de
    comunidad, que las etiquetas no distinguen bien.
    """
    etiquetas = ficha.get("etiquetas") or ""
    nombre = ficha.get("nombre") or ""
    if _contiene(etiquetas, DEPORTE) or _contiene(nombre, DEPORTE):
        return "deportivas"
    if _contiene(etiquetas, MUSICA):
        return "musicales"
    # «local» en las etiquetas es la señal más clara de emisora de comunidad
    if "local" in _normalizar(etiquetas) or _contiene(nombre, COMUNIDADES):
        return "comunidades"
    if _contiene(nombre, GENERALISTAS):
        return "generalistas"
    if _contiene(nombre, MUSICA):
        return "musicales"
    return "otras"


def _clave_orden(nombre):
    """Clave para ordenar por orden ALFABÉTICO, sin distingir acentos.

    Albert, 09/12/2026: «estaria bé ordenar-les per ordre alfabètic». Se
    compara siempre por el nombre sin acentos y en minúsculas, para que
    «Ona Mediterrània» caiga donde toca y no al final del todo."""
    return _normalizar(nombre)


def agrupar(emisoras):
    """Las emisoras ordenadas por categoría, con su nombre para enseñar."""
    cubos = {clave: [] for clave, _ in CATEGORIAS}
    for e in emisoras:
        if not e.get("nombre"):
            continue
        cubos[categoria_de(e)].append(e)
    salida = []
    for clave, nombre in CATEGORIAS:
        lista = cubos[clave]
        if not lista:
            continue
        salida.append(
            {
                "clave": clave,
                "nombre": nombre,
                "emisoras": sorted(lista, key=lambda x: _clave_orden(x.get("nombre"))),
            }
        )
    return salida


def _leer_cache_en(ruta):
    """La última lista buena guardada, o None si no hay o es muy vieja."""
    try:
        if not os.path.exists(ruta):
            return None
        if time.time() - os.path.getmtime(ruta) > CACHE_CADUCIDAD:
            return None
        with io.open(ruta, encoding="utf-8") as f:
            datos = json.load(f)
        return datos if isinstance(datos, list) and datos else None
    except Exception:
        return None


def _leer_cache():
    return _leer_cache_en(RUTA_CACHE)


def _leer_semilla():
    """La semilla que viaja en el paquete, o None si no está."""
    try:
        if not os.path.exists(RUTA_SEMILLA):
            return None
        with io.open(RUTA_SEMILLA, encoding="utf-8") as f:
            datos = json.load(f)
        return datos if isinstance(datos, list) and datos else None
    except Exception:
        return None


def _guardar_cache_en(datos, ruta):
    """Guarda la lista buena. Un solo fichero, que se sustituye cada vez."""
    try:
        carpeta = os.path.dirname(ruta)
        if not os.path.isdir(carpeta):
            return
        tmp = ruta + ".tmp"
        with io.open(tmp, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False)
        os.replace(tmp, ruta)  # sustituir de golpe, sin medias
    except Exception:
        pass  # sin disco no hay radio: no es un fallo


def _guardar_cache(datos):
    _guardar_cache_en(datos, RUTA_CACHE)


# ------------------------------------------------------------------ refresco


def _refrescar_en_segundo_plano():
    """Pide la lista al directorio sin bloquear a quien pregunta.

    La lección del 09/12/2026: el contenedor se reinició, la copia de
    emergencia no viaja en el paquete (`datos/` está en .gitignore) y la
    petición se quedaba colgada hasta un minuto intentando hablar con el
    directorio. La pantalla decía «no me he podido conectar».

    Con esto, `/api/radios/emisoras` **nunca** espera a la red: devuelve lo
    que tenga (memoria, disco o la semilla) y pide la lista nueva por
    detrás, en un hilo aparte."""
    try:
        emisoras_espanolas(refrescar=True)
    except Exception:
        pass  # en segundo plano un fallo no le estropea la noche a nadie
    try:
        emisoras_del_mundo(refrescar=True)
    except Exception:
        pass


def _arrancar_refresco():
    global _hilo_refresco
    if _hilo_refresco is not None and _hilo_refresco.is_alive():
        return
    _hilo_refresco = threading.Thread(
        target=_refrescar_en_segundo_plano, name="radios-refresco", daemon=True
    )
    _hilo_refresco.start()


# Dónde se guarda la lista del mundo (otra distinta de la de España: así
# cambiar de ámbito no vuelve a buscar lo mismo).
RUTA_CACHE_MUNDO = os.path.join(os.path.dirname(RUTA_CACHE), "emisoras-mundo.json")


def emisoras_del_mundo(limite=1000, refrescar=False):
    """Las emisoras del MUNDO, agrupadas por categoría.

    Albert (08/12/2026): «radis nacionals/internacionals». La lista
    internacional se pide sin filtro de país, ordenada por votos: salen las
    mejores del directorio entero (Radio Browser es comunitario y gratuito).

    Mismas reglas que las de España: nunca espera a la red, nunca inventa
    ninguna, y si el directorio no contesta devuelve lo último bueno que
    tenga."""
    global _cache_mundo
    ahora = time.time()
    if (
        not refrescar
        and _cache_mundo["datos"] is not None
        and ahora - _cache_mundo["cuando"] < CACHE_SEGUNDOS
    ):
        return _cache_mundo["datos"]

    try:
        crudas = _get(
            "/stations/search?hidebroken=true&order=votes&reverse=true"
            "&limit=%d" % max(1, min(int(limite), 1000))
        )
    except Exception:
        if _cache_mundo["datos"] is not None:
            return _cache_mundo["datos"]
        disco = _leer_cache_en(RUTA_CACHE_MUNDO)
        if disco is not None:
            return disco
        return []

    fichas = []
    vistos = set()
    for e in crudas:
        uuid = e.get("stationuuid") or ""
        if not uuid or uuid in vistos:
            continue
        if not (e.get("url_resolved") or e.get("url")):
            continue
        vistos.add(uuid)
        fichas.append(_ficha(e))
    # Igual que las de España: una respuesta vacía NO es una lista buena.
    if not fichas:
        if _cache_mundo["datos"]:
            return _cache_mundo["datos"]
        disco = _leer_cache_en(RUTA_CACHE_MUNDO)
        if disco:
            return disco
        return _leer_semilla() or []
    recordar_urls(fichas)
    datos = agrupar(fichas)
    _cache_mundo = {"cuando": ahora, "datos": datos}
    _guardar_cache_en(datos, RUTA_CACHE_MUNDO)
    return datos


def emisoras_espanolas(limite=1000, refrescar=False):
    """Las emisoras de España, agrupadas por categoría.

    NO espera a la red nunca: devuelve lo que haya y, si toca, pide la lista
    nueva por detrás. Se piden ordenadas por votos: así salen las que la
    comunidad considera buenas de verdad, no las que ya están dadas de alta y
    no suena nadie."""
    global _cache
    ahora = time.time()
    if (
        not refrescar
        and _cache["datos"] is not None
        and ahora - _cache["cuando"] < CACHE_SEGUNDOS
    ):
        return _cache["datos"]

    try:
        crudas = _get(
            "/stations/bycountrycodeexact/%s?hidebroken=true&order=votes"
            "&reverse=true&limit=%d" % (PAIS, max(1, min(int(limite), 1000)))
        )
    except Exception:
        # El directorio no contesta. Se devuelve lo último bueno: memoria,
        # disco y, si no hay nada, la SEMILLA que viaja en el paquete (así un
        # contenedor recién arrancado tiene emisoras que enseñar desde el
        # primer segundo, sin depender de que el directorio esté de buenas).
        if _cache["datos"] is not None:
            return _cache["datos"]
        disco = _leer_cache()
        if disco is not None:
            return disco
        return _leer_semilla() or []

    fichas = [_ficha(e) for e in crudas if e.get("url_resolved") or e.get("url")]
    # Una respuesta VACÍA no es una lista buena: a veces el directorio
    # contesta 200 con un array vacío (límite de peticiones, consulta rara).
    # Si se guardara como buena, la app se quedaría sin emisoras teniendo mil
    # en memoria (09/12/2026: le pasó a Albert en producción).
    if not fichas:
        if _cache["datos"]:
            return _cache["datos"]
        disco = _leer_cache()
        if disco:
            return disco
        return _leer_semilla() or []
    recordar_urls(fichas)
    datos = agrupar(fichas)
    _cache = {"cuando": ahora, "datos": datos}
    _guardar_cache(datos)
    return datos


def emisoras_de_artista(artista, limite=30):
    """Emisoras de un artista, sacadas del directorio comunitario.

    Albert (08/12/2026): «emissores per artista». Hay emisoras de verdad
    dedicadas a un artista —«Beatles Radio», «Queen Collection»— y otras que
    lo llevan en las etiquetas («the beatles, 60s, rock»): se buscan por los
    dos lados y se quedan solo las que de verdad mencionan al artista.

    Nunca se inventa ninguna: si el directorio no da ninguna para ese artista,
    se devuelve la lista vacía y la app lo dice (como con las categorías).
    """
    nombre = (artista or "").strip()
    if not nombre:
        return []
    try:
        crudas = (
            _get(
                "/stations/search?name=%s&hidebroken=true&order=votes"
                "&reverse=true&limit=%d"
                % (urllib.parse.quote(nombre), max(5, min(int(limite) * 3, 100)))
            )
            or []
        )
        crudas += (
            _get(
                "/stations/search?tag=%s&hidebroken=true&order=votes"
                "&reverse=true&limit=%d"
                % (
                    urllib.parse.quote(_normalizar(nombre)),
                    max(5, min(int(limite) * 2, 60)),
                )
            )
            or []
        )
    except Exception:
        # El directorio no contesta: se devuelve vacío, no se inventa nada.
        return []

    # Se comprueba que el artista esté de verdad en el nombre o en las
    # etiquetas: la búsqueda del directorio es permisiva y si no, poniendo
    # «Queen» salen emisoras que no tienen nada que ver con Queen.
    clave = _normalizar(nombre)
    if not clave:
        return []
    # El artista tiene que salir como PALABRA ENTERA, no como un trozo de
    # otra: si no, buscando «zzzz» aparecían «Fyrozzzz» y «Radio Mandra
    # Zzzzzz», que no son emisoras de nadie (09/12/2026).
    patron = re.compile(r"(?<!\w)" + re.escape(clave) + r"(?!\w)")
    salida = []
    vistos = set()
    for e in crudas:
        if not isinstance(e, dict):
            continue
        uuid = e.get("stationuuid") or ""
        if not uuid or uuid in vistos:
            continue
        if not (e.get("url_resolved") or e.get("url")):
            continue
        nombre_e = _normalizar(e.get("name") or "")
        etiquetas_e = _normalizar(e.get("tags") or "")
        en_nombre = patron.search(nombre_e)
        # Etiquetas SÍ, pero pocas: las emisoras de época (DrGnu y familia)
        # llevan decenas de etiquetas con cada artista que suena alguna vez.
        # Una emisora de un artista de verdad tiene dos o tres.
        etiquetas = [x for x in etiquetas_e.split(",") if x.strip()]
        en_etiquetas = len(etiquetas) <= 6 and patron.search(etiquetas_e) is not None
        if not (en_nombre or en_etiquetas):
            continue
        vistos.add(uuid)
        ficha = _ficha(e)
        ficha["de_artista"] = True
        # El nombre de la emisora tal cual viene, sin limpiar: aquí no se
        # está buscando una canción, se está buscando una emisora.
        ficha["etiquetas"] = (e.get("tags") or "").strip()
        salida.append(ficha)
    # Las que más votos tiene primero: las que la comunidad considera buenas.
    salida.sort(
        key=lambda f: (-(f.get("votos") or 0), _clave_orden(f.get("nombre") or ""))
    )
    recordar_urls(salida)
    return salida[: max(1, int(limite))]


def recordar_urls(fichas):
    """Guarda uuid → url para que el paso de audio no reciba direcciones."""
    for f in fichas:
        if f.get("uuid") and f.get("url"):
            _urls_por_uuid[f["uuid"]] = f["url"]
    # sin crecer sin techo: si pasa, se tiran las más antiguas
    while len(_urls_por_uuid) > MAX_UUIDS:
        for k in list(_urls_por_uuid.keys())[: len(_urls_por_uuid) - MAX_UUIDS]:
            _urls_por_uuid.pop(k, None)


def url_de(uuid):
    """La dirección de una emisora por su uuid, o None si no la conocemos."""
    if not uuid:
        return None
    uuid = str(uuid).strip()
    if uuid in _urls_por_uuid:
        return _urls_por_uuid[uuid]
    # El servidor se reinició y la memoria se perdió: se pregunta al directorio.
    try:
        filas = _get("/stations/byuuid?uuids=%s" % urllib.parse.quote(uuid))
    except Exception:
        return None
    if not filas:
        return None
    f = _ficha(filas[0])
    if f.get("url"):
        recordar_urls([f])
        return f["url"]
    return None


# ---------------------------------------------------------------- «suena ahora»

# Cuánto se recuerda lo que suena en una emisora (segundos). Las canciones en
# la radio duran 3-4 minutos: con 25 s no se martillea la emisora y se pilla el
# cambio de canción.
AHORA_CACHE = 25
_ahora_cache = {}


def metadatos_ahora(uuid):
    """Qué está sonando AHORA en la emisora, leído de su propio stream.

    Las emisoras Shoutcast/Icecast mandan dentro del audio un bloque de texto
    cada pocos segundos con el nombre de lo que suena («StreamTitle»). El
    navegador NO puede leerlo entre dominios, así que se lee aquí y se le da
    al cliente ya limpio. No se guarda nada y no se descarga audio: se leen
    unos pocos miles de bytes y se cierra.

    Devuelve {"texto": …} o None si la emisora no da metadatos."""
    url = url_de(uuid)
    if not url:
        return None
    cab = {
        "User-Agent": "Mozilla/5.0 (SoundDS; radio familiar privada)",
        "Icy-MetaData": "1",
    }
    f = None
    try:
        req = urllib.request.Request(url, headers=cab)
        f = urllib.request.urlopen(req, timeout=12)
    except Exception:
        return None
    try:
        try:
            metaint = int(f.headers.get("icy-metaint") or 0)
        except (TypeError, ValueError):
            metaint = 0
        if not metaint:
            return None
        # Se salta el primer bloque de audio y se lee el de metadatos.
        restante = metaint
        while restante > 0:
            trozo = f.read(min(65536, restante))
            if not trozo:
                return None
            restante -= len(trozo)
        uno = f.read(1)
        if not uno:
            return None
        largo = uno[0] * 16
        if not largo:
            return None
        bloque = f.read(largo)
        texto = bloque.decode("utf-8", "replace")
        m = re.search(r"StreamTitle='([^']*)'", texto)
        if not m:
            return None
        titulo = " ".join(m.group(1).split())
        if not titulo:
            return None
        # El texto TAL CUAL lo dice la emisora. No se parte a ojo: muchas
        # emisoras ponen su cuña («La Mejor Variedad Musical - CADENA 100») y
        # partir eso daría un artista que no existe. Quien pone el artista y
        # el título de verdad es el catálogo, más abajo.
        return {"texto": titulo}
    except Exception:
        return None
    finally:
        try:
            f.close()
        except Exception:
            pass


def portada_para(texto):
    """La portada de lo que suena, buscando el texto en el catálogo de Deezer.

    Es la misma fuente que usa la app para las carátulas: si Deezer no
    conoce la canción, no se inventa ninguna: se devuelve None y la radio
    enseña el logo de la emisora, que es de verdad."""
    if not texto:
        return None
    try:
        q = urllib.parse.urlencode({"q": texto, "limit": 3})
        d = _get_json_deezer("https://api.deezer.com/search?" + q)
    except Exception:
        return None
    for item in (d or {}).get("data", []):
        album = item.get("album") or {}
        portada = (
            album.get("cover_xl")
            or album.get("cover_big")
            or album.get("cover_medium")
            or ""
        )
        if portada:
            artista = (item.get("artist") or {}).get("name") or ""
            return {
                "portada": portada,
                "titulo": item.get("title") or "",
                "artista": artista,
            }
    return None


def _get_json_deezer(url):
    req = urllib.request.Request(
        url, headers={"User-Agent": "SoundDS/2.2 (radio familiar privada)"}
    )
    with urllib.request.urlopen(req, timeout=10) as f:
        return json.loads(f.read().decode("utf-8", "replace"))


def ahora(uuid):
    """Lo que suena ahora en una emisora, con su portada si se conoce.

    Se guarda 25 segundos: si el cliente pregunta cada 30 s, no se martillea
    la emisora ni Deezer."""
    if not uuid:
        return None
    clave = str(uuid)
    antes = _ahora_cache.get(clave)
    if antes and time.time() - antes[0] < AHORA_CACHE:
        return antes[1]

    meta = metadatos_ahora(uuid)
    if not meta:
        _ahora_cache[clave] = (time.time(), None)
        return None
    portada = portada_para(meta.get("texto"))
    if portada:
        meta.update(portada)
    _ahora_cache[clave] = (time.time(), meta)
    return meta
