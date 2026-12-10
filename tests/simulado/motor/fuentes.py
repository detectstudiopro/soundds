"""Motor simulado: respuestas fijas para las pruebas automáticas.

Implementa lo mismo que el motor de verdad (buscar / resolver /
identificar_enlace / importar_lista) pero con datos de mentira y sin salir a
la red. Sirve para que la suite no dependa de internet.

Regla de oro (igual que el motor real): solo METADATOS. Y una lista de
emisas de radio en directo NO son canciones: esas entradas se apartan en vez
de inventarse 1.400 "canciones" falsas.
"""

import json

UMBRAL_CONFIANZA = 0.6

BUSCADOS = []

_CANCIONES = [
    {"titulo": "Viva La Vida", "artista": "Coldplay", "album": "Viva La Vida",
     "duracion": 242.0, "portada": "", "fuente": "deezer", "id_externo": "1"},
    {"titulo": "Yellow", "artista": "Coldplay", "album": "Parachutes",
     "duracion": 269.0, "portada": "", "fuente": "deezer", "id_externo": "2"},
    {"titulo": "Camión de la sierra", "artista": "Ñu", "album": "Cuentos",
     "duracion": 210.0, "portada": "", "fuente": "deezer", "id_externo": "3"},
]


def _es_url_stream(texto):
    """¿Es una dirección de emisora de radio en directo?

    No es una cancion: si se dejara pasar, SoundDS intentaria identificar
    «Cadena 100» como un tema y el usuario acabaria con una lista llena de
    canciones que no son.

    Copia la regla del motor real: marca de transmision en vivo o servidor
    que huele a emisora -> emisora; y solo es cancion si el camino acaba en
    una extension de audio de verdad."""
    t = (texto or "").strip()
    if not (t.startswith("http://") or t.startswith("https://")):
        return False
    baja = t.lower()
    if any(p in baja for p in ("/stream", "/live", "/listen", "/radio",
                               "streaming", "/mp3", "/play", ";stream",
                               ".m3u", ".pls", ".aac", "/pls/",
                               "/get_link", "/emitir", "flumotion",
                               "streamtheworld", "live365", "laut.fm",
                               "securenetsystems", "digitalproserver",
                               "kissfmradio", "cires21", "elitecomunicacion")):
        return True
    resto = baja.split("://", 1)[1]
    host = resto.split("/", 1)[0].split("?", 1)[0]
    if ":" in host:
        return True
    if any(p in host for p in ("stream", "radio", "emisora", "cope",
                               "fm", "live", "ice", "laut", "kissfm")):
        return True
    camino = baja.split("?", 1)[0].split("#", 1)[0]
    return not any(camino.endswith(ext) for ext in
                   (".mp3", ".flac", ".m4a", ".ogg", ".wav", ".wma", ".opus",
                    ".aac", ".aiff", ".mp4"))


def _la_siguiente_es_stream(lineas, desde):
    """¿La proxima linea con contenido es una direccion de emisora?"""
    for l in lineas[desde:]:
        t = (l or "").strip()
        if not t:
            continue
        if t.startswith("#"):
            return False
        return _es_url_stream(t)
    return False


def _la_siguiente_es_url(lineas, desde):
    """¿La proxima linea con contenido es una direccion http(s)?"""
    for l in lineas[desde:]:
        t = (l or "").strip()
        if not t:
            continue
        if t.startswith("#"):
            return False
        return t.startswith("http://") or t.startswith("https://")
    return False


def _texto_es_emisora(texto):
    """¿Este nombre es en realidad una emisora de radio?"""
    t = (texto or "").strip()
    if not t:
        return False
    if _es_url_stream(t):
        return True
    bajo = t.lower()
    pistas = (" radio", "radio ", " fm", "fm ", " stream", "streaming",
              "en directo", "en vivo", "live", "mhz", "khz", " tv ",
              "televisión", "podcast", "cadena", "emisora", ".m3u", ".pls")
    return any(p in bajo for p in pistas)


def _parece_cancion(nombre):
    """¿Este nombre tiene pinta de cancion y no de emisora?

    Se usa solo cuando el M3U apunta a una direccion remota: con rutas
    locales no, que alli el nombre es el de la cancion."""
    t = (nombre or "").strip()
    if " - " not in t:
        return False
    if _texto_es_emisora(t):
        return False
    partes = [p.strip() for p in t.split(" - ")]
    if not all(partes):
        return False
    if any("(" in p and len(p) > 28 for p in partes):
        return False
    return True


def _tiene_extension_audio(linea):
    """¿La linea acaba en una extension de audio de verdad?"""
    import re as _re
    return bool(_re.search(r"\.(mp3|m4a|flac|ogg|oga|wav|aac|opus|wma)$",
                           (linea or "").strip(), flags=_re.I))


def _nombre_desde_ruta_m3u(linea):
    nombre = (linea or "").strip().strip('"').replace("\\", "/")
    nombre = nombre.rsplit("/", 1)[-1]
    import re as _re
    nombre = _re.sub(r"\.(mp3|m4a|flac|ogg|oga|wav|aac|opus|wma)$", "",
                     nombre, flags=_re.I)
    nombre = _re.sub(r"^\s*\d+\s*[-.)]\s*", "", nombre)
    return nombre.strip()


def _parece_cancion(nombre):
    """¿Este nombre tiene pinta de canción?

    Hacen falta TRES señales:
      1. que lleve « - » separando artista y título;
      2. que NO huela a emisora (radio, fm, stream, tv, mhz…);
      3. que ninguna de las dos partes sea un enlace, un paréntesis largo o
         un texto de «www…» (las emisoras se anuncian así).
    Con las tres, «Alfa - Uno» se queda y «Café Romántico Radio (Monterrey)
    - Online - www…» se aparta."""
    t = (nombre or "").strip()
    if " - " not in t:
        return False
    bajo = t.lower()
    if any(p in bajo for p in (
            " radio", "radio ", " fm", "fm ", " stream", "streaming",
            "en directo", "en vivo", " live", "mhz", "khz", "tv ",
            "televisión", "podcast", "cadena", "emisora", "online",
            "www.", "http", ".mp3", ".pls", ".aac")):
        return False
    partes = [p.strip() for p in t.split(" - ")]
    # Una parte con un paréntesis largo es una descripción, no un título.
    if any("(" in p and len(p) > 28 for p in partes):
        return False
    # Las dos partes tienen que tener texto útil.
    return all(len(p) >= 1 for p in partes)


def _siguiente_es_stream(lineas, desde):
    """¿La proxima linea con contenido es una direccion de emisora?

    En un M3U de radio, el nombre del #EXTINF solo se sabe qué es mirando la
    linea de debajo: si es un stream, el nombre era el de la emisora."""
    for l in lineas[desde:]:
        t = (l or "").strip()
        if not t:
            continue
        if t.startswith("#"):
            return False        # otro metadato, no el stream
        return _es_url_stream(t)
    return False


def _normalizar(texto):
    return (texto or "").strip().lower()


def buscar(busqueda, limite=20, incluir=None, con_genero=False):
    """Igual que la real: acepta `con_genero` (las candidatas simuladas
    llevan género cuando lo tienen) para que el ayudante de completar
    metadatos no reviente con TypeError."""
    BUSCADOS.append(busqueda)
    salida = []
    for n, c in enumerate(_CANCIONES[:limite]):
        ficha = dict(c, confianza=round(0.6 + 0.1 * n, 2),
                     referencia=c["id_externo"], previa="", completa=True)
        if con_genero and not ficha.get("genero"):
            ficha["genero"] = "Pop"
        salida.append(ficha)
    return salida


def genero_de_artista(artista):
    """En las pruebas, el género del artista es fijo (no hay red).

    Devuelve "Pop" para que el ayudante de completar metadatos pueda probar
    el camino del artista sin consultar Apple."""
    return "Pop" if (artista or "").strip() else ""


def resolver(ficha):
    """Copia mínima del resolver real, con SU MISMO contrato.

    El real devuelve siempre `ok` (a True con `url`, a False con `error`); sin
    esa clave, el frontal y las pruebas no pueden distinguir «suena» de «no
    suena». Para la música de casa la URL la sirve el propio servidor."""
    fuente = ficha.get("fuente") or ""
    if not fuente and (ficha.get("archivo") or ""):
        fuente = "local"
    if fuente == "local":
        archivo = ficha.get("archivo") or ""
        if not archivo:
            return {"ok": False, "error": "falta el fichero"}
        url = (("/musica/" + archivo[len("musica/"):])
               if archivo.startswith("musica/") else ("/audio/" + archivo))
        return {"ok": True, "tipo": "local", "url": url, "parcial": False}
    # Deezer e iTunes solo dejan escuchar el fragmento de 30 s que ya viene
    # en la ficha: se devuelve tal cual, como hace el motor real.
    previa = ficha.get("previa") or ""
    if previa:
        return {"ok": True, "tipo": "remoto", "url": previa,
                "mime": "audio/mpeg", "parcial": True,
                "nota": "Fragmento de 30 segundos de audición"}
    return {"ok": False, "error": "esta canción no tiene audición legal"}


def identificar_enlace(enlace):
    return None


def top10(limite=10):
    """Top 10 de mentira para las pruebas (sin red).

    El título es a propósito inconfundible («Canción del día»): si alguna vez
    aparece un título real significa que el motor de verdad se ha colado en la
    suite y que las pruebas han salido a internet. Eso es lo que comprueba
    `test_top10_externo_sin_clave`."""
    return [{"fuente": "deezer", "id_externo": "9", "titulo": "Canción del día",
             "artista": "Artista de prueba", "album": "Álbum", "duracion": 200.0,
             "portada": "", "referencia": "9", "previa": ""}][:limite]


def importar_lista_deezer(datos):
    """Doble de pruebas: la lista de Deezer de siempre, con datos fijos."""
    return [dict(c, origen="deezer", id_externo=c["id_externo"])
            for c in _CANCIONES[:5]]


def importar_lista_completa(origen, datos):
    """Igual que en el motor real: {nombre, canciones, plataforma, aviso}.

    En las pruebas el nombre de la lista original solo lo traen las
    plataformas de verdad (Spotify, YouTube, Deezer); con texto pegado o un
    M3U no hay nombre que traer."""
    origen = (origen or "").strip()
    if origen in ("texto", "m3u", "m3u8"):
        return {"nombre": "", "canciones": importar_lista(origen, datos),
                "plataforma": origen, "aviso": None}
    nombres = {"spotify": "Lista de Spotify de prueba",
               "youtube": "Lista de YouTube de prueba",
               "youtubemusic": "Lista de YouTube Music de prueba",
               "deezer": "Lista de Deezer de prueba"}
    if origen not in nombres:
        # Plataformas sin salida (Apple, Amazon…): aquí se usa el adaptador
        # REAL de limitadas, que no toca la red y lanza su motivo con clave
        # traducible. Así el endpoint se prueba igual que en producción.
        from motor import plataformas
        return plataformas.obtener(origen, datos)
    return {"nombre": nombres[origen],
            "canciones": importar_lista(origen, datos),
            "plataforma": origen, "aviso": None}


def importar_lista(origen, datos):
    """Convierte un origen externo en una lista de canciones CRUDAS.

    Formatos: "deezer", "spotify", "youtube", "youtubemusic", "texto", "m3u",
    "m3u8". Las direcciones de emisora de radio se apartan: no son canciones."""
    datos = (datos or "")
    # Un M3U8 (UTF-8) puede traer BOM: si no se quita, la primera línea no
    # empieza por «#» y se cuela como si fuera una canción.
    datos = datos.lstrip("﻿")
    if origen not in ("deezer", "spotify", "youtube", "youtubemusic",
                      "texto", "m3u", "m3u8"):
        raise ValueError("formato no admitido")
    if origen == "m3u8":
        origen = "m3u"
    salida = []
    if origen == "deezer":
        return importar_lista_deezer(datos)
    if origen in ("spotify", "youtube", "youtubemusic"):
        # Doble de pruebas del importador universal: igual que Deezer, datos
        # fijos y sin salir a la red. El adaptador real se prueba aparte en
        # tests/test_plataformas.py con la red mockeada.
        return [dict(c, origen=origen, id_externo=c["id_externo"])
                for c in _CANCIONES[:4]]

    lineas = datos.replace("\r", "").split("\n")

    if origen == "m3u":
        # Un M3U de verdad alterna #EXTINF (el nombre) y la ruta del fichero.
        saltar_ruta = False
        for indice, l in enumerate(lineas):
            l = l.strip()
            if not l:
                continue
            if l.startswith("#"):
                if l.upper().startswith("#EXTINF:"):
                    nombre = l.split(",", 1)[1] if "," in l else ""
                    # Igual que el motor real: el nombre solo se sabe que es de
                    # una emisora mirando la linea de debajo; y si apunta a un
                    # fichero remoto, ademas tiene que tener forma de cancion.
                    if _la_siguiente_es_stream(lineas, indice + 1) \
                            or (_la_siguiente_es_url(lineas, indice + 1)
                                and not _parece_cancion(nombre)):
                        saltar_ruta = True
                        continue
                    # Con rutas locales el nombre es el de la cancion, pero
                    # si no tiene ni « - » tampoco es una cancion.
                    if not _parece_cancion(nombre) \
                            and not _la_siguiente_es_url(lineas, indice + 1):
                        saltar_ruta = True
                        continue
                    artista, titulo = nombre.split(" - ", 1)
                    if titulo.strip() or artista.strip():
                        salida.append({"titulo": titulo.strip(),
                                       "artista": artista.strip(),
                                       "album": "", "duracion": 0,
                                       "portada": "", "origen": "m3u",
                                       "id_externo": ""})
                        saltar_ruta = True
                continue
            if saltar_ruta:
                saltar_ruta = False      # la ruta ya la representa su EXTINF
                continue
            if _es_url_stream(l):
                continue                 # emisora, no canción
            # Una linea que no es ni ruta ni fichero y que huele a emisora es
            # un nombre suelto de la lista de radio: no es una cancion.
            if "/" not in l and "\\" not in l \
                    and not _tiene_extension_audio(l) \
                    and _texto_es_emisora(l):
                continue
            nombre = l.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
            nombre = nombre.rsplit(".", 1)[0] if "." in nombre else nombre
            if not nombre:
                continue
            if " - " in nombre:
                artista, titulo = nombre.split(" - ", 1)
            else:
                artista, titulo = "", nombre
            salida.append({"titulo": titulo.strip(),
                           "artista": artista.strip(),
                           "album": "", "duracion": 0, "portada": "",
                           "origen": "m3u", "id_externo": ""})
        return salida

    # texto: una canción por línea (aquí SÍ se filtran las URLs de emisora)
    for l in lineas:
        t = (l or "").strip()
        if not t or t.startswith("#"):
            continue
        if _es_url_stream(t):
            continue                 # emisora, no canción
        if " - " in t:
            artista, titulo = t.split(" - ", 1)
            salida.append({"titulo": titulo.strip(), "artista": artista.strip(),
                           "album": "", "duracion": 0, "portada": "",
                           "origen": "texto", "id_externo": ""})
        else:
            salida.append({"titulo": t, "artista": "", "album": "",
                           "duracion": 0, "portada": "", "origen": "texto",
                           "id_externo": ""})
    return salida

# ---- tops del día (de mentira, para que la suite no dependa de internet) ----

_ALBUMES = [
    {"titulo": "Album de hoy 1", "artista": "Coldplay", "portada": "",
     "enlace": "", "fuente": "deezer"},
    {"titulo": "Album de hoy 2", "artista": "Ñu", "portada": "",
     "enlace": "", "fuente": "deezer"},
]

_ARTISTAS = [
    {"artista": "Coldplay", "portada": "", "enlace": "", "fuente": "deezer"},
    {"artista": "Ñu", "portada": "", "enlace": "", "fuente": "deezer"},
]

_RADIOS = [
    {"titulo": "Pop", "portada": "", "enlace": "", "fuente": "deezer"},
    {"titulo": "Rock", "portada": "", "enlace": "", "fuente": "deezer"},
]

_GENEROS = ["Pop", "Rock", "Rap/Hip Hop"]


def top_albumes(limite=20):
    return list(_ALBUMES[:max(0, limite)])


def top_artistas(limite=20):
    return list(_ARTISTAS[:max(0, limite)])


def radios(limite=30):
    return list(_RADIOS[:max(0, limite)])


def generos():
    return list(_GENEROS)
