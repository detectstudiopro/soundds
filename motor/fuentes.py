"""SoundDS — motor musical: buscar, identificar y resolver fuentes.

REGLA DE ORO DE ESTE MÓDULO (y de toda SoundDS):

    BUSCAR  ·  REPRODUCIR  ·  GUARDAR EN BIBLIOTECA  ·  DESCARGAR

son cuatro operaciones INDEPENDIENTES. Este motor solo hace las dos primeras
(devolver candidatos y resolver de dónde sale el audio). Guardar en la
biblioteca guarda METADATOS Y REFERENCIAS, nunca el audio, y la descarga
offline es otra cosa aparte que vive en el cliente.

Fuentes que se usan (decisión del propietario: SoundDS es PRIVADA, no
comercial y funciona como laboratorio de investigación propio):

  · youtube     — audio COMPLETO vía el motor yt-dlp (el mismo que ya usa
                  SkateDS en producción). También cubre SoundCloud y otros
                  sitios compatibles. La dirección del audio se resuelve en
                  el momento de reproducir y caduca: por eso se guarda la
                  referencia y se vuelve a resolver cuando toca.
  · deezer      — catálogo real: metadatos + audición de 30 segundos.
  · itunes      — catálogo real de Apple: metadatos, carátulas y audición
                  de 30 segundos.
  · musicbrainz — base abierta de metadatos, sin clave.
  · archive.org — audio completo y legal (libre, CC, dominio público).
  · local       — la música que la familia ha subido o copiado en
                  datos/musica. No caduca nunca y no depende de nadie.

CADENA DE RESPALDO (decisión del propietario, 02/12/2026): cuando YouTube
no deja sacar el audio — o lo deja pero va lento, que estrangula las IP de
centro de datos— la canción suena IGUAL sin que el usuario se entere:
yt-dlp con sus cinco clientes → SoundCloud (audio completo, `scsearch`) →
archive.org (audio completo y legal) → audición de 30 segundos → decir la
verdad. Ver `_cadena_de_respaldo` y `_medir_velocidad`.

Cada proveedor es una función registrada en PROVEEDORES: añadir o quitar una
fuente es tocar esa lista, nada más. Se pueden desactivar por nombre.
"""

import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

# Caché de resoluciones: la dirección del audio de YouTube caduca, pero no en
# seguida (su propio parámetro `expire` suele dar horas). Guardarla mientras
# la dirección siga viva evita resolver la misma canción una y otra vez y
# hace que repetir sea inmediato sin tocar la Pi (23/12/2026: antes 20 min y
# se repagaba el bucle entero de clientes). Tope de 4 h y, para direcciones
# sin caducidad conocida (SoundCloud, archive.org…), 1 h por prudencia.
# Solo se guardan direcciones (texto), no audio: 500 entradas no pesan.
CACHE_RESOLUCION_SEGUNDOS = 4 * 3600
CACHE_SIN_CADUCIDAD_SEGUNDOS = 3600
_CACHE_RESOLUCION = {}
# Resoluciones en vuelo: si 50 personas piden la misma canción a la vez, se
# resuelve UNA vez y las demás esperan ese resultado (23/12/2026).
_EN_VUELO = {}
_EN_VUELO_LOCK = threading.Lock()

UA = {"User-Agent": "SoundDS/0.6 (musica familiar, contacto: familia)"}
TIMEOUT = 15

# ------------------------------------------- cadena de respaldo de audio
# Orden decidido por el propietario (02/12/2026), para que cuando YouTube
# estrangule el usuario NI SE ENTERE:
#
#   yt-dlp con 5 clientes → SoundCloud (audio COMPLETO) → archive.org
#   (audio COMPLETO y legal) → audición de 30 s → decir la verdad.
#
# Y si YouTube CONTESTA pero va lento, se salta al siguiente eslabón.
# El resolvedor de casa (opcional). Lo pone el servidor al arrancar si hay
# dirección y token en su configuración privada: es una función que, con la
# ficha, devuelve {"ok": true, "url": ...} o None. Sin ella, no se usa y la
# cadena de respaldo acaba donde acaba.
CASA_DISPONIBLE = None

# Orden medido en producción (21/12/2026): «android» y «web» ya no entregan
# audio (formato no disponible, ~1,5 s perdidos cada uno) y «tv»/«mweb»
# tardan ~12 s por el reto JS. «android_vr» entrega en ~1,3 s a 5 MB/s.
# El último cliente que funcionó se prueba primero: si YouTube cambia,
# el orden se adapta solo sin gastar los intentos lentos.
# 24/12/2026 (idea de Melomaniac, medida aquí): «ios_producer» de reserva
# justo tras el cliente bueno. Medido desde esta IP: android_vr entregaba
# la dirección pero con 403 al medir en 2 de 3 canciones; ios_producer
# sonó en 3 de 3 (456-603 KB/s, extracción 2,8-3,2 s). Antes del corte a
# la Pi se prueba UNA vez: si también da señal clara, se corta igual.
# 26/12/2026 (estudio OpenTubeX, Albert: «Posa-ho»): dos reservas más
# antes de la Pi, en este orden: «visionos» (medido aquí con la IP
# estrangulada: extracción 2,6-3,0 s y rangos 206 donde android_vr daba
# 403; _formato_de_audio sigue prefiriendo m4a si lo hay) y, como último
# cliente antes de la Pi, «web_embedded» (el reintento contra 429 de
# OpenTubeX). Solo se pagan cuando el cliente bueno da señal clara,
# 403 al medir o velocidad estrangulada: en sano, android_vr suena a la
# primera y no se toca ninguna reserva. Si las tres reservas dan señal
# clara, se corta a la Pi igual que antes y la IP queda marcada 30 min.
CLIENTES_YOUTUBE = ("android_vr", "ios_producer", "visionos",
                    "web_embedded", "tv", "mweb", "android", "web", None)
CLIENTES_RESERVA = ("ios_producer", "visionos", "web_embedded")
CLIENTE_RESERVA = CLIENTES_RESERVA[0]  # compatibilidad
_ultimo_cliente_bueno = 'sin-probar'


def _clientes_en_orden():
    if _ultimo_cliente_bueno != 'sin-probar' and _ultimo_cliente_bueno in CLIENTES_YOUTUBE:
        return (_ultimo_cliente_bueno,) + tuple(
            c for c in CLIENTES_YOUTUBE if c != _ultimo_cliente_bueno
        )
    return CLIENTES_YOUTUBE
VELOCIDAD_MINIMA_KBS = 150  # por debajo suena a trompicones: se salta
PROBA_TAMANO = 96 * 1024  # bytes que se tiran para medir la velocidad
PROBA_SEGUNDOS = 3.0  # tope de la medición (no se puede colgar)

# ------------------------------------- estrangulamiento de la IP (YouTube)
# Cuando la IP del servidor está estrangulada, CADA intento de yt-dlp se pasa
# decenas de segundos para acabar fallando: el usuario espera 5-6 s (o más) y
# encima se gasta la paciencia. Con esta memoria, en cuanto hay varios fallos
# seguidos se va DIRECTO a la cadena de respaldo durante unos minutos, y se
# vuelve a probar YouTube cuando toca (Albert, 06/12/2026: el aviso rojo del
# panel y el correo de alarma ya existen; esto es para que no se note).
FALLOS_PARA_ESTRANGULAR = 3  # fallos «suaves» de YouTube seguidos
VENTANA_ESTRANGULACION = 600  # segundos que se miran hacia atrás (10 min)
# 23/12/2026 (Albert): una señal CLARA (403, formato no disponible del
# cliente bueno o velocidad estrangulada) marca la IP 30 minutos de golpe.
# Antes hacían falta 3 canciones pagando el bucle entero (13-29 s medidos)
# y la memoria duraba 5 min, así que se repagaba enseguida. Dentro de la
# ventana: caché primero y, si no, directo a la Pi/respaldo. Pasados los
# 30 min, una canción vuelve a probar la VPS y, si sigue estrangulada,
# renueva la ventana pagando solo el primer cliente (~5 s).
ESTRANGULADO_DURANTE = 1800  # segundos que se evita YouTube (30 min)
_fallos_youtube = []  # marcas de tiempo de los fallos recientes
_estrangulado_hasta = 0.0  # hasta cuándo se considera estrangulada la IP


def _anotar_fallo_youtube(clara=False):
    """Apunta un fallo de YouTube y decide si la IP está estrangulada.

    clara=True: señal inequívoca de estrangulamiento (403 al medir, formato
    no disponible del cliente bueno, velocidad por debajo del mínimo).
    Marca 30 minutos al instante, sin esperar a tres canciones."""
    global _estrangulado_hasta
    ahora = time.time()
    if clara:
        _estrangulado_hasta = ahora + ESTRANGULADO_DURANTE
        _fallos_youtube.clear()
        return
    _fallos_youtube.append(ahora)
    while _fallos_youtube and _fallos_youtube[0] < ahora - VENTANA_ESTRANGULACION:
        _fallos_youtube.pop(0)
    if len(_fallos_youtube) >= FALLOS_PARA_ESTRANGULAR:
        _estrangulado_hasta = ahora + ESTRANGULADO_DURANTE


def _youtube_responde_bien():
    """Una resolución local ha salido bien: la IP ya no está estrangulada."""
    global _estrangulado_hasta
    _estrangulado_hasta = 0.0
    _fallos_youtube.clear()


def _senal_clara_estrangulamiento(info):
    """¿La info (o el error) de yt-dlp dice «IP estrangulada» sin ambigüedad?

    403/Forbidden y «format is not available» / «Requested format is not
    available» son la firma medida el 23/12/2026. Un vídeo privado o
    borrado NO es estrangulamiento: no marca nada."""
    if not isinstance(info, dict):
        return False
    error = str(info.get("_error") or "").lower()
    if not error:
        # Sin error pero sin ningún formato de audio: formato no disponible.
        return not _formato_de_audio(info)
    return any(
        marca in error
        for marca in (
            "403",
            "forbidden",
            "http error 429",
            "too many requests",
            "format is not available",
            "requested format is not available",
            "no video formats found",
            "sign in to confirm",
            "not a bot",
        )
    )


def youtube_estrangulado():
    """¿Está la IP estrangulada AHORA mismo?"""
    return time.time() < _estrangulado_hasta


class Candidato:
    """Una canción que ha encontrado el buscador.

    No es audio: es una ficha en borrador. `referencia` es lo que hace falta
    para volver a resolverla (identificador en la fuente), y `previa` es un
    audio corto legal cuando la fuente lo ofrece."""

    def __init__(
        self,
        fuente,
        id_externo,
        titulo,
        artista="",
        album="",
        duracion=0,
        portada="",
        referencia="",
        previa="",
        anio="",
        genero="",
        explicita=False,
        version_album=False,
    ):
        self.fuente = fuente
        self.id_externo = str(id_externo)
        self.titulo = titulo or ""
        self.artista = artista or ""
        self.album = album or ""
        self.duracion = float(duracion or 0)
        self.portada = portada or ""
        self.referencia = referencia or self.id_externo
        self.previa = previa or ""
        self.anio = anio or ""
        # El género (Pop, Rock…) cuando la fuente lo da. No se inventa: si no
        # lo dice nadie, se queda vacío y las «Vibraciones» no lo enseñan.
        self.genero = (genero or "").strip()
        # Explícita solo si la fuente lo dice (Deezer/Apple) o el título
        # lleva la marca; nunca se adivina por la letra.
        self.explicita = bool(explicita)
        # Versión de álbum: audio oficial / canal Topic, sin escena de vídeo.
        self.version_album = bool(version_album)

    def a_diccionario(self):
        return {
            "fuente": self.fuente,
            "id_externo": self.id_externo,
            "titulo": self.titulo,
            "artista": self.artista,
            "album": self.album,
            "duracion": self.duracion,
            "portada": self.portada,
            "referencia": self.referencia,
            "previa": self.previa,
            "anio": self.anio,
            "genero": self.genero,
            "explicita": self.explicita,
            "version_album": self.version_album,
        }


# ------------------------------------------------------------------ utilidades
def _get_json(url):
    try:
        r = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(r, timeout=TIMEOUT) as f:
            return json.loads(f.read().decode("utf-8"))
    except Exception:
        return None


def _normalizar(texto):
    """Minúsculas y sin signos: para comparar sin que 'Viva la Vida' y
    'viva la vida!!' parezcan canciones distintas."""
    import re
    import unicodedata

    t = unicodedata.normalize("NFD", texto or "")
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9 ]+", " ", t.lower()).strip()


def _tokens(texto):
    return [p for p in _normalizar(texto).split() if len(p) > 1]


def es_version_album(titulo="", artista="", album=""):
    """¿Es la grabación del álbum y no el vídeo?

    Canal «… - Topic» (la subida automática del álbum), «official audio /
    audio oficial» o título con álbum y sin marca de vídeo. Un «official
    video» nunca cuenta, aunque también diga audio."""
    t = _normalizar(titulo)
    a = _normalizar(artista)
    if "official video" in t or "video oficial" in t or "music video" in t:
        return False
    if a.endswith(" topic") or " topic" in a:
        return True
    if "official audio" in t or "audio oficial" in t:
        return True
    return bool(album) and "video" not in t and "videoclip" not in t


def es_explicita_titulo(titulo=""):
    t = " " + _normalizar(titulo) + " "
    return " explicit " in t or " explicita " in t or " explicito " in t


def confianza(candidato, busqueda):
    """De 0 a 1: cuánto se parece el candidato a lo que se pidió.

    SoundDS elige solo la mejor coincidencia y, si ninguna pasa el umbral,
    dice que no la ha encontrado en lugar de reproducir otra cosa."""
    if not candidato or not busqueda:
        return 0.0
    q = _tokens(busqueda)
    if not q:
        return 0.0
    titulo = set(_tokens(candidato.titulo))
    artista = set(_tokens(candidato.artista))
    todo = titulo | artista
    if not todo:
        return 0.0
    aciertos = sum(1 for p in q if p in todo)
    return aciertos / len(q)


# ---------------------------------------------------------------- proveedores
def _itunes(busqueda, limite):
    """Catálogo de Apple: metadatos reales y fragmento de 30 s."""
    q = urllib.parse.urlencode(
        {"term": busqueda, "entity": "song", "limit": max(5, min(limite, 25))}
    )
    d = _get_json("https://itunes.apple.com/search?" + q)
    if not isinstance(d, dict):
        return []
    salida = []
    for r in d.get("results", []):
        if not r.get("trackName"):
            continue
        salida.append(
            Candidato(
                fuente="itunes",
                id_externo=r.get("trackId") or r.get("trackName"),
                titulo=r.get("trackName") or "",
                artista=r.get("artistName") or "",
                album=r.get("collectionName") or "",
                duracion=(r.get("trackTimeMillis") or 0) / 1000.0,
                portada=(r.get("artworkUrl100") or "").replace("100x100", "300x300"),
                referencia=str(r.get("trackId") or ""),
                previa=r.get("previewUrl") or "",
                anio=(r.get("releaseDate") or "")[:4],
                genero=r.get("primaryGenreName") or "",
                explicita=(r.get("trackExplicitness") == "explicit"),
                version_album=True,
            )
        )
    return salida


def _deezer_genero(album_id):
    """El género del álbum, según Deezer (una consulta por álbum).

    La búsqueda de Deezer no trae el género, pero la ficha del álbum sí. Solo
    se pregunta cuando de verdad hace falta (rellenar metadatos): así las
    búsquedas normales no se vuelven más lentas."""
    if not album_id:
        return ""
    d = _get_json("https://api.deezer.com/album/%s" % album_id)
    if not isinstance(d, dict):
        return ""
    for g in d.get("genres", {}).get("data", []) or []:
        if (g or {}).get("name"):
            return str(g["name"]).strip()
    return ""


def _deezer(busqueda, limite, con_genero=False):
    """Catálogo de Deezer: metadatos reales y audición de 30 segundos."""
    q = urllib.parse.urlencode({"q": busqueda, "limit": max(5, min(limite, 25))})
    d = _get_json("https://api.deezer.com/search?" + q)
    if not isinstance(d, dict):
        return []
    salida = []
    for r in d.get("data", []):
        if not r.get("title"):
            continue
        album = r.get("album") or {}
        salida.append(
            Candidato(
                fuente="deezer",
                id_externo=r.get("id") or r.get("title"),
                titulo=r.get("title") or "",
                artista=(r.get("artist") or {}).get("name") or "",
                album=album.get("title") or "",
                duracion=float(r.get("duration") or 0),
                portada=album.get("cover_big") or "",
                referencia=str(r.get("id") or ""),
                previa=r.get("preview") or "",
                genero=(_deezer_genero(album.get("id")) if con_genero else ""),
                explicita=bool(r.get("explicit_lyrics")),
                version_album=True,
            )
        )
    return salida


def _ruta_vendida():
    """La carpeta del yt-dlp que viaja en el paquete (motor/yt_dlp)."""
    import os

    return os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "motor", "yt_dlp"
    )


def _cookies_youtube():
    """Cookies de YouTube de la cuenta de reparto, si el fichero existe.

    Ruta: datos/youtube-cookies.txt (dentro de datos/, que no se sube al
    repositorio). Sin el fichero NO cambia nada: yt-dlp trabaja exactamente
    como hasta hoy. Con él, YouTube deja de pedir «confirma que no eres un
    bot» a la IP del servidor."""
    import os

    ruta = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "datos",
        "youtube-cookies.txt",
    )
    try:
        if os.path.isfile(ruta) and os.path.getsize(ruta) > 0:
            return ruta
    except OSError:
        pass
    return None


def _cargar_ytdlp():
    """El motor yt-dlp: PRIMERO el vendido en el paquete, luego el del sistema.

    Antes se miraba primero el del sistema, y pasaba lo de Albert el
    02/12/2026: el servidor tenía uno instalado de octubre de 2026 y se usaba
    ESE, así que actualizar el del paquete no cambiaba nada (la alarma lo vio:
    decía «portem la 2026.10.26»). Ahora manda el que nosotros controlamos, que
    es el que viaja en cada paquete; el del sistema queda como respaldo si el
    vendido no estuviera."""
    import os
    import sys

    vendida = _ruta_vendida()
    # en sys.path va la CARPETA que la contiene (motor/), no motor/yt_dlp
    ruta = os.path.dirname(vendida)
    if os.path.isdir(vendida):
        if ruta not in sys.path:
            sys.path.insert(0, ruta)
        try:
            import yt_dlp

            return yt_dlp
        except Exception:
            pass
    try:
        import yt_dlp

        return yt_dlp
    except Exception:
        return None


def _youtube(busqueda, limite):
    """YouTube y sitios compatibles (también SoundCloud): audio COMPLETO.

    Uso privado y no comercial (laboratorio), por decisión del propietario.
    La resolución se hace bajo demanda y la referencia se guarda para poder
    volver a resolverla: las URLs de estas fuentes caducan."""
    yt_dlp = _cargar_ytdlp()
    if not yt_dlp:
        return []
    try:
        opciones = {
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "extract_flat": True,
            "socket_timeout": 20,
        }
        cookies = _cookies_youtube()
        if cookies:
            opciones["cookiefile"] = cookies
        with yt_dlp.YoutubeDL(opciones) as ydl:
            # Se piden 40 a YouTube (tarda ~3 s) y el frontal pagina: así se
            # ven TODOS los resultados y no solo los diez primeros.
            cuantos = max(1, min(limite, 40))
            info = ydl.extract_info(
                "ytsearch%d:%s" % (cuantos, busqueda), download=False
            )
    except Exception:
        return []
    entradas = ((info or {}).get("entries") or []) if isinstance(info, dict) else []
    salida = []
    for e in entradas:
        if not isinstance(e, dict) or not e.get("title"):
            continue
        salida.append(
            Candidato(
                fuente="youtube",
                id_externo=e.get("id") or e.get("url") or "",
                titulo=e.get("title") or "",
                artista=e.get("uploader") or e.get("channel") or "",
                album="",
                duracion=float(e.get("duration") or 0),
                portada=(e.get("thumbnails") or [{}])[-1].get("url") or "",
                referencia=e.get("url")
                or ("https://www.youtube.com/watch?v=%s" % e.get("id")),
                previa="",
                explicita=es_explicita_titulo(e.get("title") or ""),
                version_album=es_version_album(
                    e.get("title") or "",
                    e.get("uploader") or e.get("channel") or ""),
            )
        )
    return salida


def _musicbrainz(busqueda, limite):
    """Base abierta: metadatos y carátulas de MusicBrainz."""
    artista, titulo = _partir_artista_titulo(busqueda)
    if titulo and artista:
        consulta = 'recording:"%s" AND artist:"%s"' % (titulo, artista)
    elif titulo:
        consulta = 'recording:"%s"' % titulo
    else:
        consulta = 'recording:"%s"' % busqueda
    q = urllib.parse.urlencode(
        {"query": consulta, "fmt": "json", "limit": max(5, min(limite, 25))}
    )
    d = _get_json("https://musicbrainz.org/ws/2/recording?" + q)
    if not isinstance(d, dict):
        return []
    salida = []
    for rec in d.get("recordings", []):
        artista = rec.get("artist-credit-phrase") or ""
        salida.append(
            Candidato(
                fuente="musicbrainz",
                id_externo=rec.get("id") or rec.get("title"),
                titulo=rec.get("title") or "",
                artista=artista,
                album=(rec.get("releases") or [{}])[0].get("title", "")
                if rec.get("releases")
                else "",
                duracion=(rec.get("length") or 0) / 1000.0,
                portada="",
                referencia=str(rec.get("id") or ""),
                anio=(rec.get("first-release-date") or "")[:4],
            )
        )
    return salida


def _archive(busqueda, limite):
    """Internet Archive: audio completo y legal (libre, CC o dominio público)."""
    q = urllib.parse.urlencode(
        {
            "q": "title:(%s) AND mediatype:(audio)" % busqueda,
            "fl[]": ["identifier", "title", "creator"],
            "rows": max(5, min(limite, 20)),
            "output": "json",
        }
    )
    d = _get_json("https://archive.org/advancedsearch.php?" + q)
    docs = ((d or {}).get("response") or {}).get("docs") or []
    salida = []
    for doc in docs:
        identificador = doc.get("identifier") or ""
        if not identificador:
            continue
        salida.append(
            Candidato(
                fuente="archive.org",
                id_externo=identificador,
                titulo=doc.get("title") or identificador,
                artista=doc.get("creator") or "",
                album="",
                duracion=0,
                referencia=identificador,
                previa="",
            )
        )
    return salida


# ------------------------------------------------------- identificación de enlaces
ENLACES = {
    "youtube": r"(?:youtube\.com|youtu\.be)",
    "spotify": r"open\.spotify\.com",
    "deezer": r"deezer\.com",
    "amazon": r"(?:music\.amazon|amazon\.com/.+/music)",
    "apple": r"music\.apple\.com",
    "soundcloud": r"soundcloud\.com",
    "tidal": r"tidal\.com",
    "archive.org": r"archive\.org",
}


def identificar_enlace(enlace):
    """Convierte un enlace de plataforma en algo que el buscador entiende.

    Devuelve {"fuente": ..., "texto": "artista - título"} usando la
    información pública de la página (oEmbed), sin credenciales. Si no se
    reconoce, devuelve None y se busca como texto normal."""
    import re

    texto = (enlace or "").strip()
    if not texto:
        return None
    baja = texto.lower()
    for fuente, patron in ENLACES.items():
        if re.search(patron, baja):
            # oEmbed público: devuelve el título tal como se ve en la página
            for url_oembed in (
                "https://www.youtube.com/oembed?url=%s&format=json",
                "https://open.spotify.com/oembed?url=%s",
                "https://soundcloud.com/oembed?url=%s&format=json",
            ):
                if (
                    fuente.split(".")[0] in url_oembed
                    or fuente == "youtube"
                    and "youtube" in url_oembed
                ):
                    d = _get_json(url_oembed % urllib.parse.quote(texto, safe=""))
                    if isinstance(d, dict) and (d.get("title") or d.get("author_name")):
                        titulo = d.get("title") or ""
                        autor = d.get("author_name") or ""
                        return {
                            "fuente": fuente,
                            "texto": ("%s - %s" % (titulo, autor)).strip(" -"),
                            "enlace": texto,
                        }
            # sin oEmbed: se busca la dirección tal cual, que yt-dlp sabe leer
            return {"fuente": fuente, "texto": texto, "enlace": texto}
    return None


def _partir_artista_titulo(busqueda):
    """«Viva la Vida - Coldplay» → («Coldplay», «Viva la Vida»). También sirve
    para elrevés: «Coldplay - Viva la Vida» → («Coldplay», «Viva la Vida»)."""
    import re

    texto = (busqueda or "").strip()
    for sep in (" - ", " — ", " – ", " – ", " – "):
        if sep in texto:
            partes = texto.split(sep, 1)
            return partes[1].strip(), partes[0].strip()
    return "", texto


def _partir_titulo_artista(texto):
    """«Título - Artista» → (título, artista). ORDEN OBLIGATORIO.

    Decisión del propietario (24/11/2026), igual que en Spotify: el título va
    PRIMERO y el artista debajo. Al importar una lista se dice explícitamente
    en la interfaz, y una línea que no cumpla ese orden se DESCARTA: así no
    se cuela una canción con el artista y el título cambiados.

    Quita antes el número de pista («1. », «03 - ») y el ruido de extensión,
    porque si no, la primera canción de la lista se leería como
    «1. Título - Artista» y el artista saldría con el número delante.
    """
    import re

    t = (texto or "").strip()
    t = re.sub(r"^\s*\d+\s*[.)\-]\s*", "", t)
    for sep in (" - ", " — ", " – "):
        if sep in t:
            partes = t.split(sep, 1)
            titulo, artista = partes[0].strip(), partes[1].strip()
            if titulo and artista:
                return titulo, artista
            return "", ""
    return "", ""


PROVEEDORES = (
    ("youtube", _youtube),  # audio completo (uso privado, no comercial)
    ("deezer", _deezer),
    ("itunes", _itunes),
    ("musicbrainz", _musicbrainz),
    ("archive.org", _archive),
)

# Fuentes que dan la canción ENTERA. Las demás (Deezer, iTunes) solo dejan
# oír 30 segundos, que es todo lo que su catálogo público ofrece.
COMPLETAS = {"youtube", "archive.org"}

# Fuentes que suenan ENTERAS. Las demás (Deezer, iTunes) solo dejan oír 30 s,
# así que sus resultados se apartan de la búsqueda normal: quien busca una
# canción quiere oírla, no un trozo.
PREVIA_SOLO = {"deezer", "itunes"}

# Una canción de menos de un minuto, en la prática, no es una canción: es un
# tropezón, una sintonía o un fragmento de vídeo. Se descarta salvo que la
# duración no se sepa (0), que entonces no se puede juzgar.
MIN_DURACION = 60

# Y por arriba: por encima de 12 minutos casi nunca es una canción, sino un
# álbum entero, una recopilación, un directo largo o un pódcast.
MAX_DURACION = 12 * 60

# Palabras que delatan que NO es música: manuales, pódcast, programas, cursos,
# recopilaciones. Se buscan en el título, que es lo único que se tiene al
# buscar (YouTube no da la categoría en una búsqueda plana).
NO_MUSICA_TITULO = (
    "podcast",
    "guía",
    "guia",
    "tutorial",
    "manual",
    "entrevista",
    "documental",
    "audiolibro",
    "audiobook",
    "capítulo",
    "capitulo",
    "curso",
    "clase",
    "review",
    "análisis",
    "analisis",
    "noticias",
    "highlights",
    "resumen",
    "charla",
    "conferencia",
    "webinar",
    "explicación",
    "explicacion",
    "making of",
    "detrás",
    "detras",
    "unboxing",
    "gameplay",
    "full album",
    "álbum completo",
    "album completo",
    "greatest hits",
    "compilación",
    "compilacion",
    "top 10",
    "top 20",
    "top 50",
    "paso a paso",
    "cómo tocar",
    "como tocar",
    "aprende a",
    "aprender a",
)


def parece_cancion(c):
    """¿Es una canción y no un pódcast, un manual o un álbum entero?

    Con lo único que se tiene al buscar: el título y la duración. Si la
    duración no se sabe (0), no se juzga por ella: se acepta salvo que el
    título cante. Lo de la biblioteca de casa es del usuario y se respeta.
    """
    titulo = (c.titulo or "").lower()
    if c.fuente == "local":
        return True
    for palabra in NO_MUSICA_TITULO:
        if palabra in titulo:
            return False
    dur = c.duracion or 0
    if dur and (dur < MIN_DURACION or dur > MAX_DURACION):
        return False
    return True


# Por debajo de esta confianza, SoundDS NO reproduce: avisa de que no ha
# encontrado ninguna coincidencia suficientemente fiable.
UMBRAL_CONFIANZA = 0.6


def buscar(
    busqueda,
    limite=20,
    incluir=("youtube", "deezer", "itunes", "musicbrainz", "archive.org"),
    con_genero=False,
):
    """Busca en todas las fuentes y devuelve los candidatos ordenados por
    confianza. No reproduce nada y no guarda nada.

    Se queda con lo que de verdad parece una canción: sin durar menos de un
    minuto, sin pasarse de 12 (eso ya es un álbum o un pódcast) y sin títulos
    que canten a manual, pódcast o recopilación. Las fuentes que solo dejan
    oír 30 segundos (Deezer, iTunes) se guardan aparte y SOLO se añaden si de
    las que suenan enteras no sale nada: así una búsqueda que YouTube no
    contesta (su API filtra algunas consultas) sigue encontrando la canción en
    el catálogo de Deezer o Apple en vez de no dar ningún resultado.

    Y si además el catálogo ha encontrado la canción, se REPITE la búsqueda en
    YouTube con el «artista - título» de esa ficha: es una consulta más limpia
    y esa sí la acepta la búsqueda de YouTube. Gracias a eso una canción que
    YouTube no devuelve por su nombre suena ENTERA en vez de quedarse en el
    fragmento de 30 s de Deezer."""
    texto = (busqueda or "").strip()
    if len(texto) < 2:
        return []
    encontrados = []
    solo_fragmento = []  # candidatos de 30 s, por si no hay otra cosa
    # Las fuentes se consultan A LA VEZ: son cinco búsquedas independientes
    # por canción, y una detrás de otra dejaban la importación a rastras (con
    # 100 canciones, 500 búsquedas seguidas). Con hilos, el tiempo es el de la
    # más lenta, no la suma de las cinco. El resultado y el orden NO cambian.
    from concurrent.futures import ThreadPoolExecutor

    activos = [n for n, _f in PROVEEDORES if n in incluir]
    por_fuente = {}
    oficial_deezer = None
    futuro_deezer = None
    patio_deezer = None
    try:
        from motor import deezer_metadatos as _dzmeta
        if _dzmeta.activado():
            patio_deezer = ThreadPoolExecutor(max_workers=1)
            futuro_deezer = patio_deezer.submit(_dzmeta.reconocer, texto)
    except Exception:
        futuro_deezer = None
    if activos:
        with ThreadPoolExecutor(max_workers=len(activos)) as patio:
            proveedores = dict(PROVEEDORES)
            # El género solo lo sabe dar Deezer (con una consulta por álbum),
            # así que solo a ella se le pide: al resto se le pasa lo de siempre.
            futuros = {
                patio.submit(
                    proveedores[n],
                    texto,
                    limite,
                    **({"con_genero": True} if (con_genero and n == "deezer") else {}),
                ): n
                for n in activos
            }
            for fut in futuros:
                nombre = futuros[fut]
                try:
                    por_fuente[nombre] = fut.result() or []
                except Exception:
                    por_fuente[nombre] = []

    def _encajar(lista):
        for c in lista:
            if not parece_cancion(c):
                continue
            if c.fuente in PREVIA_SOLO:
                solo_fragmento.append(c)
                continue
            encontrados.append(c)

    for nombre, _funcion in PROVEEDORES:
        _encajar(por_fuente.get(nombre) or [])

    # ¿De las fuentes que suenan ENTERAS no ha salido nada? Ojo: una ficha de
    # MusicBrainz no suena, así que no cuenta como «hay algo».
    habia_completas = any(c.fuente in COMPLETAS for c in encontrados)
    if not habia_completas:
        # La mejor ficha del catálogo sirve para construir una consulta limpia
        # («Artista - Título») con la que volver a preguntar a YouTube y a
        # archive.org. Sin esto, estas búsqueded se quedaban en 30 s.
        catalogo = [
            c
            for c in (
                por_fuente.get("deezer", [])
                + por_fuente.get("itunes", [])
                + por_fuente.get("musicbrainz", [])
            )
            if parece_cancion(c)
        ]
        if catalogo:
            mejor = max(catalogo, key=lambda c: confianza(c, texto))
            artista = (mejor.artista or "").strip()
            titulo = (mejor.titulo or "").strip()
            # Se prueba el TÍTULO primero y luego «artista - título»: el orden
            # cambia lo que contesta la búsqueda de YouTube (con el artista
            # delante algunas consultas se quedan a cero), así que se prueban
            # las dos formas y se para en la primera que dé algo.
            variantes = []
            if titulo and artista and titulo.lower() != artista.lower():
                variantes.append("%s %s" % (titulo, artista))
                variantes.append(titulo)
                variantes.append("%s - %s" % (artista, titulo))
            elif titulo:
                variantes.append(titulo)
            elif artista:
                variantes.append(artista)
            funcion = dict(PROVEEDORES)
            for consulta2 in variantes:
                if not consulta2 or consulta2.lower() == texto.lower():
                    continue
                if any(c.fuente in COMPLETAS for c in encontrados):
                    break  # ya tenemos canción entera
                for nombre in ("youtube", "archive.org"):
                    if nombre not in incluir:
                        continue
                    try:
                        nuevos = funcion[nombre](consulta2, limite) or []
                        if nuevos:
                            por_fuente[nombre] = nuevos
                            _encajar(nuevos)
                    except Exception:
                        pass
    # ordenar por confianza y quitar repetidos (misma canción en dos fuentes)
    if futuro_deezer is not None:
        try:
            # Cadena Deezer->iTunes->MusicBrainz, plazo 2,4 s, espera máx. 2,6 s: si tarda, se sigue sin ella.
            oficial_deezer = futuro_deezer.result(timeout=2.6)
        except Exception:
            oficial_deezer = None
        finally:
            patio_deezer.shutdown(wait=False, cancel_futures=True)
    vistos = {}
    orden = []

    # Primero las fuentes que dan la canción ENTERA, luego las de fragmento de
    # 30 s. Dentro de cada grupo, por confianza. Así la primera opción siempre
    # suena completa en vez de un trozo, que era la confusión habitual.
    def _anadir(c):
        # La misma canción en vídeo y en álbum es UNA: como la ordenación
        # pone el álbum delante, la que se queda es la grabación limpia.
        from motor.deezer_metadatos import tipo_version as _tipo_version
        tipo = _tipo_version(c.titulo, c.artista, oficial_deezer)
        clave = (_normalizar(titulo_limpio(c.titulo, c.artista)),
                 _normalizar(c.artista).replace(" topic", "").strip(), tipo)
        if not c.titulo:
            return
        if clave in vistos:
            orden[vistos[clave]]["duplicados"] = \
                orden[vistos[clave]].get("duplicados", 0) + 1
            return
        vistos[clave] = len(orden)
        # El título se ENSEÑA sin los adornos de publicación («(Official
        # Video)», «| Lyrics», «[HD]»…): la canción es la misma, se busca,
        # se reproduce y se guarda igual (Albert, 03/12/2026). Lo que de
        # verdad es parte del título —«ft. Aitana», «(2011 Remaster)»— se
        # queda, porque no es un adorno.
        c.titulo = titulo_limpio(c.titulo, c.artista)
        c_dic = c.a_diccionario()
        c_dic["confianza"] = round(confianza(c, texto), 2)
        c_dic["completa"] = c.fuente in COMPLETAS
        c_dic["soloPrevia"] = c.fuente in PREVIA_SOLO
        c_dic["version_tipo"] = tipo
        c_dic["duplicados"] = 0
        orden.append(c_dic)

    # Qué se puede hacer con cada resultado: sonar entero, sonar 30 s o solo
    # servir de ficha. Manda esto por delante de la confianza.
    def _orden_fuente(c):
        if c.fuente in COMPLETAS:
            return 0
        if c.fuente in PREVIA_SOLO:
            return 1
        return 2

    completas = [c for c in encontrados if c.fuente in COMPLETAS]
    if completas:
        # Hay canciones que suenen enteras: se quedan ellas y las de solo
        # metadatos detrás. Los fragmentos de 30 s no se mezclan, para no
        # liarla con la primera opción.
        grupo = completas + [c for c in encontrados if c.fuente not in COMPLETAS]
    else:
        # No hay nada que suene entero (la API de YouTube filtra algunas
        # consultas y contesta con cero resultados): primero lo que SÍ se
        # puede oír, aunque sean 30 s, y al final lo que es solo información.
        grupo = solo_fragmento + encontrados

    for c in sorted(grupo, key=lambda x: (
            _orden_fuente(x), -confianza(x, texto),
            0 if getattr(x, "version_album", False) else 1)):
        if len(orden) >= limite:
            break
        _anadir(c)
    if oficial_deezer:
        try:
            from motor.deezer_metadatos import enriquecer as _enriquecer
            orden = _enriquecer(orden, oficial_deezer)
        except Exception:
            pass
    return orden[:limite]


def _medir_velocidad(url, cabeceras=None):
    """Velocidad real (KB/s) de una dirección de audio al primer tirón.

    YouTube puede ENTREGAR la dirección y luego estrangularla: medido el
    16/11/2026 con la misma canción, 32 KB/s con el cliente de siempre
    frente a 14,5 MB/s con el cliente «android». Aquí se tiran unos bytes
    y se mide; si va lento, la cadena de respaldo sigue con la siguiente
    fuente en lugar de dejar la música a trompicones.

    Devuelve None cuando no se puede medir (sin red, fuente que no acepta
    rangos, caché del sistema…): en ese caso NO se juzga, para no descartar
    algo que de verdad va bien."""
    if not url:
        return None
    cab = dict(UA)
    for k, v in (cabeceras or {}).items():
        if isinstance(v, str) and k.lower() != "range":
            cab[k] = v
    peticion = urllib.request.Request(
        url, headers=dict(cab, Range="bytes=0-%d" % (PROBA_TAMANO - 1))
    )
    leidos = 0
    t0 = None
    try:
        with urllib.request.urlopen(peticion, timeout=PROBA_SEGUNDOS + 3) as f:
            while leidos < PROBA_TAMANO:
                trozo = f.read(min(16384, PROBA_TAMANO - leidos))
                if not trozo:
                    break
                if t0 is None:
                    t0 = time.time()  # el primer trozo calienta la
                leidos += len(trozo)  # conexión: no se cuenta
                if time.time() - t0 >= PROBA_SEGUNDOS:
                    break
    except urllib.error.HTTPError as e:
        # 22/12/2026: YouTube entregaba la dirección pero googlevideo la
        # rechazaba con 403 al pedirla desde el VPS. Esto devolvía None
        # («no se puede medir, no se juzga»), el resolvedor daba la
        # dirección por buena, nunca entraba la cadena de respaldo ni el
        # resolvedor de casa, y el usuario acababa con «The operation is
        # not supported» en 0:00. Un rechazo explícito NO es «no se sabe»:
        # es velocidad cero, dirección inservible desde este servidor.
        if e.code in (401, 403, 410):
            return 0.0
        return None
    except Exception:
        return None
    if t0 is None or leidos <= 0:
        return None
    return (leidos / 1024.0) / max(time.time() - t0, 0.001)


def _formato_de_audio(info):
    """El mejor formato de solo audio de una info de yt-dlp, o None.

    m4a/mp4 PRIMERO: es la lección ya aprendida en SkateDS, Safari (los
    iPhone de casa) no reproduce WebM/Opus de forma fiable, así que el
    WebM solo se acepta si no hay otra cosa."""
    if not isinstance(info, dict):
        return None
    formatos = [
        f
        for f in (info.get("formats") or [])
        if f.get("acodec") not in (None, "none") and f.get("url")
    ]
    if not formatos:
        return None
    # El HLS (.m3u8) NO lo reproduce el <audio> de Chrome ni el de Firefox,
    # solo el de SoundCloud en Safari. SoundCloud lo ofrece el PRIMERO, así
    # que si no se aparta sale una dirección que no suena en el Android de
    # casa. Si no hay otra cosa, se toma el m3u8: algo es algo.
    jugables = [
        f for f in formatos if not str(f.get("protocol") or "").startswith("m3u8")
    ]
    formatos = jugables or formatos
    mejor = None
    for ext_bueno in ("m4a", "mp4", "mp3"):
        for f in sorted(formatos, key=lambda x: -(x.get("abr") or 0)):
            if (f.get("ext") or "").lower() == ext_bueno:
                mejor = f
                break
        if mejor:
            break
    mejor = mejor or formatos[0]
    ext_final = (mejor.get("ext") or "").lower()
    mimes = {
        "m4a": "audio/mp4",
        "mp4": "audio/mp4",
        "mp3": "audio/mpeg",
        "webm": "audio/webm",
        "ogg": "audio/ogg",
        "opus": "audio/ogg",
    }
    # Capítulos del vídeo (si los trae): el cliente salta el «Intro»
    # inicial igual que un segmento de SponsorBlock (24/12/2026).
    capitulos = []
    for c in info.get("chapters") or []:
        if isinstance(c, dict) and c.get("title"):
            capitulos.append({
                "titulo": str(c["title"])[:120],
                "inicio": float(c.get("start_time") or 0),
                "fin": float(c.get("end_time") or 0)})
    return {
        "ok": True,
        "tipo": "remoto",
        "capitulos": capitulos,
        "url": mejor["url"],
        "cabeceras": info.get("http_headers") or {},
        "mime": mimes.get(ext_final, "audio/mp4"),
        "formato": ext_final,
        "parcial": False,
    }


def url_vencida(url):
    """¿Esta dirección de Google Video ya caducó (o está a punto)?

    YouTube entrega las URLs con un parámetro `expire` (epoch). Una URL
    vencida responde 403 Forbidden al navegador y el proxy de audio acaba en
    502: la canción se queda muda en 0:00/0:00 (cazado en producción el
    12/12/2026: «no arranca ni reproduce nada»). El resolvedor de casa, sobre
    todo, devuelve direcciones guardadas hace horas.

    Solo se juzga Google Video: SoundCloud y archive.org no llevan `expire`
    y no se tocan."""
    try:
        u = urllib.parse.urlparse(str(url or ""))
        # La dirección de la casa (/audio?url=<googlevideo>) lleva la de
        # Google dentro: su caducidad es la que manda también en caché.
        if "googlevideo.com" not in (u.netloc or ""):
            dentro = (urllib.parse.parse_qs(u.query).get("url") or [""])[0]
            if dentro and "googlevideo.com" in dentro:
                return url_vencida(dentro)
            return False
        exp = int((urllib.parse.parse_qs(u.query).get("expire") or ["0"])[0])
        # 120 s de margen: una URL que caduca en un minuto tampoco sirve,
        # la canción dura minutos.
        return bool(exp) and exp < time.time() + 120
    except Exception:
        return False


def _cache_vigente(guardado):
    """¿La resolución guardada sigue sirviendo? (23/12/2026)

    Con caducidad conocida (googlevideo, también dentro de /audio de la
    casa): sirve hasta que la dirección caduca, con tope de 4 h. Sin
    caducidad conocida: 1 h. Así una canción ya pedida suena al instante
    sin tocar la Pi, y nunca se sirve una dirección muerta."""
    if not guardado:
        return False
    guardado_en, resultado = guardado[0], guardado[1]
    url = str((resultado or {}).get("url") or "")
    if url_vencida(url):
        return False
    edad = time.time() - guardado_en
    if "googlevideo.com" in url or "googlevideo.com" in urllib.parse.unquote(url):
        return edad < CACHE_RESOLUCION_SEGUNDOS
    return edad < CACHE_SIN_CADUCIDAD_SEGUNDOS


def invalidar_por_url(url):
    """Quita de la caché toda resolución que apunte a ESTA dirección.

    Lo usa el proxy de audio cuando la fuente responde 403: así el
    reintento vuelve a resolver de verdad y trae una dirección fresca, en
    vez de dar vueltas con la misma caché muerta. Devuelve la ficha que
    apuntaba aquí (para poder resolverla otra vez), o None."""
    try:
        mala = str(url or "")
        fuera = None
        for k in list(_CACHE_RESOLUCION):
            try:
                if _CACHE_RESOLUCION[k][1].get("url") == mala:
                    fuera = fuera or _CACHE_RESOLUCION[k][2]
                    del _CACHE_RESOLUCION[k]
            except Exception:
                pass
        return fuera
    except Exception:
        return None


def rechazo_de_audio(url):
    """El proxy de audio ha recibido 403 de la fuente.

    Se tira de la caché la ficha para poder resolver otra vez
    (12/12/2026: «no arranca ni reproduce nada»).

    OJO (14/12/2026): estos 403 ya NO se apuntan como estrangulamiento de
    la IP del servidor. Medido en producción: casi siempre son direcciones
    firmadas para la IP de la Pi (resolvedor de casa) que el proxy pide
    desde la IP del servidor, y contarlos estrangulaba al servidor en
    minutos entrando en un círculo vicioso (todo iba directo a la Pi y
    todo volvía 403: «solo reproduce la del karaoke»). El estrangulamiento
    de verdad ya se anota cuando la extracción local falla."""
    return invalidar_por_url(url)


def resolver(ficha, sin_casa=False, forzar=False):
    """Envoltorio con caché de _resolver_sin_cache().

    sin_casa=True (lo usa el proxy de audio tras un 403): NO se lee la
    caché — puede guardar una dirección de la casa, firmada para su IP e
    impidible desde el servidor — y la cadena de respaldo salta el paso
    de casa. El resultado SÍ se guarda: cura la caché para todos.

    23/12/2026: caché larga mientras la dirección viva (ver
    _cache_vigente) y dedupe en vuelo — la misma canción pedida por
    varias personas a la vez se resuelve una sola vez."""
    clave = "|".join(
        [
            str((ficha or {}).get(k) or "")
            for k in ("id", "referencia", "audio", "fuente", "preferir_album")
        ]
    )
    con_clave = bool("".join(clave.split("|")))
    # forzar: reintento tras fallo de audio; la caché guarda justo la
    # dirección muerta, así que no se lee (sí se cura con la nueva).
    if con_clave and not sin_casa and not forzar:
        guardado = _CACHE_RESOLUCION.get(clave)
        if _cache_vigente(guardado):
            return guardado[1]
        if guardado:
            del _CACHE_RESOLUCION[clave]
    # Dedupe: quien llega segundo espera el resultado del primero en vez
    # de lanzar otra resolución (y otra visita a la Pi) en paralelo.
    vuelo = None
    if con_clave:
        clave_vuelo = clave + ("|sin_casa" if sin_casa else "")
        with _EN_VUELO_LOCK:
            vuelo = _EN_VUELO.get(clave_vuelo)
            if vuelo is None:
                vuelo = {"evento": threading.Event(), "resultado": None}
                _EN_VUELO[clave_vuelo] = vuelo
                dueno = True
            else:
                dueno = False
        if not dueno:
            vuelo["evento"].wait(timeout=60)
            if vuelo["resultado"] is not None:
                return vuelo["resultado"]
            # Si el dueño tardó demasiado o murió, se resuelve por cuenta
            # propia: mejor eso que quedarse colgado.
            vuelo = None
    try:
        resultado = _resolver_sin_cache(ficha, sin_casa=sin_casa)
    except Exception:
        resultado = {"ok": False, "error": "no se ha podido resolver"}
    if (
        resultado.get("ok")
        and con_clave
        and not url_vencida(resultado.get("url"))
    ):
        if len(_CACHE_RESOLUCION) > 500:  # no crece sin límite
            # Fuera las 100 más viejas, no toda la caché de golpe.
            for vieja in sorted(_CACHE_RESOLUCION,
                                key=lambda k: _CACHE_RESOLUCION[k][0])[:100]:
                del _CACHE_RESOLUCION[vieja]
        # La ficha se guarda con la resolución: si la dirección sale 403,
        # el proxy necesita la ficha para volver a resolver (12/12/2026).
        _CACHE_RESOLUCION[clave] = (time.time(), resultado, dict(ficha or {}))
    if vuelo is not None:
        vuelo["resultado"] = resultado
        vuelo["evento"].set()
        with _EN_VUELO_LOCK:
            _EN_VUELO.pop(clave + ("|sin_casa" if sin_casa else ""), None)
    return resultado


_GENEROS_DE_ARTISTA = {}


def genero_de_artista(artista):
    """El género de un artista, según el catálogo de Apple.

    Es UNA consulta por artista (no por canción), así que rellenar la
    biblioteca entera cuesta unas pocas decenas de consultas. Si Apple no
    sabe, se devuelve cadena vacía: no se inventa nunca un género."""
    nombre = (artista or "").strip()
    if not nombre:
        return ""
    clave = nombre.lower()
    if clave in _GENEROS_DE_ARTISTA:
        return _GENEROS_DE_ARTISTA[clave]
    import unicodedata
    import urllib.parse
    import json as _json

    def limpio(s):
        s = unicodedata.normalize("NFD", str(s or ""))
        s = "".join(c for c in s if unicodedata.category(c) != "Mn")
        return "".join(c for c in s.lower() if c.isalnum())

    q = urllib.parse.urlencode({"term": nombre, "entity": "musicArtist", "limit": 5})
    genero = ""
    try:
        with urllib.request.urlopen(
            "https://itunes.apple.com/search?" + q, timeout=12
        ) as f:
            d = _json.loads(f.read().decode("utf-8", "replace"))
        # Solo si el nombre COINCIDE DE VERDAD (sin acentos ni mayúsculas):
        # si no, sería colarle a Rosalía el género de otro Rosalia.
        for r in (d or {}).get("results") or []:
            if limpio(r.get("artistName")) == limpio(nombre):
                genero = (r.get("primaryGenreName") or "").strip()
                break
    except Exception:
        genero = ""
    if len(_GENEROS_DE_ARTISTA) > 2000:
        _GENEROS_DE_ARTISTA.clear()
    _GENEROS_DE_ARTISTA[clave] = genero
    return genero


def _nota_audicion():
    """Por qué suena solo un fragmento, dicho sin rodeos.

    Si la IP está estrangulada se dice: es la causa habitual y el usuario
    debe saber que no es un fallo suyo ni de la canción (Albert, 06/12/2026:
    «¿no dijimos que pasaba a SoundCloud y no a los 30 segundos?»)."""
    if youtube_estrangulado():
        return (
            "Audición de 30 segundos: YouTube está estrangulando la IP del "
            "servidor y las fuentes de audio completo no tienen esta canción"
        )
    return (
        "Audición de 30 segundos: YouTube no ha dejado sacar el audio "
        "completo y las fuentes de respaldo no tienen esta canción"
    )


def _audicion_de_respaldo(ficha):
    """La audición de 30 segundos de la MISMA canción, de Deezer o iTunes.

    No inventa nada: busca por título y artista en catálogos abiertos y
    devuelve el fragmento de audición, que es lo que legalmente se puede oír
    sin cuenta. Devuelve None si no se encuentra (y entonces el resolutor
    dice la verdad: no se ha podido resolver)."""
    titulo = (ficha.get("titulo") or "").strip()
    if not titulo:
        return None
    artista = (ficha.get("artista") or "").strip()
    busqueda = (artista + " " + titulo).strip()
    for catalogo in (_deezer, _itunes):
        try:
            cands = catalogo(busqueda, 6)
        except Exception:
            cands = []
        for c in cands:
            if not getattr(c, "previa", ""):
                continue
            if not _misma_cancion(
                ficha, getattr(c, "titulo", ""), getattr(c, "artista", "")
            ):
                continue
            return {
                "ok": True,
                "tipo": "remoto",
                "url": c.previa,
                "mime": "audio/mpeg",
                "parcial": True,
                "nota": "Audición de 30 segundos: YouTube no ha dejado "
                "sacar el audio completo",
            }
    return None


_INOCENTES = (
    "official",
    "audio",
    "video",
    "lyric",
    "lyrics",
    "visualizer",
    "visualiser",
    "hd",
    "4k",
    "full",
    "album",
    "single",
    "track",
    "song",
    "music",
    "prod",
    "oficial",
)
_PELIGROSOS = (
    "remix",
    "mix",
    "live",
    "acoustic",
    "cover",
    "karaoke",
    "instrumental",
    "sped",
    "slowed",
    "nightcore",
    "demo",
    "extended",
    "radio",
    "edit",
    "version",
    "remaster",
    "remastered",
    "tribute",
    "session",
    "unplugged",
    "intro",
    "outro",
    "bootleg",
    "flip",
    "mashup",
    "rework",
    "vip",
    "bpm",
    "trim",
    "loop",
)

# Palabras que solo describen la PUBLICACIÓN de una canción, no la canción:
# son las que se quitan del título cuando se ENSEÑA (Albert, 03/12/2026: «en
# muchas canciones aparece (lyrics) o (video oficial) o (official video) o
# (explicit)… que ese trozo de texto no se muestre»).
#
# OJO: esto es SOLO para enseñar. Quitar un «live» o un «remix» diría que
# suena otra canción, así que esos (_PELIGROSOS) NO están aquí.
_ADORNOS = frozenset(
    """official oficial video videos videoclip clip audio
    lyric lyrics letra visualizer visualiser hd hq 4k 1080p 720p full album
    single track song music musica prod explicit clean subtitulado subtitulada
    subtitles out now""".split()
)


def _solo_adornos(trozo):
    """¿El trozo entre paréntesis (o tras una barra o un guión) son SOLO
    adornos de publicación?

    «Official Video», «Lyrics», «Explicit», «Full Album», «HD»: sí, se
    quitan. «ft. Aitana & others», «2011 Remaster», «La letra», «Rosalía»:
    no, se quedan: son parte del título de verdad.

    La regla es palabra por palabra: si TODAS las palabras del trozo están
    en _ADORNOS (y hay alguna), el trozo entero es un adorno. Así un título
    con un paréntesis necesario NUNCA se pierde."""
    if not trozo:
        return False
    palabras = _normalizar(trozo).split()
    if not palabras:
        return False
    return all(p in _ADORNOS for p in palabras)


def titulo_limpio(titulo, artista=""):
    """El título tal y como se ENSEÑA: sin los adornos de la publicación.

    Vale donde el adorno aparezca: al principio, en medio o al final, y
    envuelto en paréntesis, corchetes, llaves o tras una barra o un guión.
    NO se toca nada más:

      · «Coldplay - Viva La Vida (Official Video)» → «Coldplay - Viva La Vida»
        (y con artista conocido: «Viva La Vida»)
      · «La perla - Rosalia (ft. Aitana & others)» → IGUAL (el «ft.» se
        queda: es información de la canción, no un adorno)
      · «Malamente (Rosalía) [Official Audio]» → «Malamente (Rosalía)»

    Si quitando adornos no quedaría nada, se devuelve el título original:
    mejor un adorno que ninguna canción."""
    import re

    if not titulo:
        return titulo
    original = titulo
    t = str(titulo).strip()

    # 1) los grupos (…) […] {…} que sean SOLO adornos desaparecen enteros.
    def _grupo(m):
        dentro = m.group(0)[1:-1]
        return "" if _solo_adornos(dentro) else m.group(0)

    t = re.sub(r"\([^()]*\)", _grupo, t)
    t = re.sub(r"\[[^\[\]]*\]", _grupo, t)
    t = re.sub(r"\{[^{}]*\}", _grupo, t)

    # 2) los adornos que van tras una barra, dos puntos o un guión largo:
    #    «Título | Official Video», «Título · Lyrics», «Official Video: Título».
    def _cola(m):
        return "" if _solo_adornos(m.group(1) or "") else m.group(0)

    t = re.sub(r"\s*(?:\||·|—|–|:)\s*([^|·—–:]*)$", _cola, t)
    t = re.sub(r"^([^|·—–:]*?)\s*(?:\||·|—|–|:)\s*", _cola, t)

    # 3) y tras un guión con espacios: «Título - Official Video». OJO: solo
    #    se cae la COLA si toda ella es adornos; «Artista - Título» se queda.
    cambio = True
    while cambio:
        cambio = False
        m = re.search(r"\s+-\s+([^-]+)$", t)
        if m and _solo_adornos(m.group(1)):
            t = t[: m.start()]
            cambio = True

    # 3b) las etiquetas sueltas del final: «Tema HD», «Tema 4K», «Tema Explicit»,
    #     «Título Song HD». Se quitan hacia atrás, pero CON CUIDADO: una
    #     palabra suelta que además podría ser título («La letra») se queda.
    #     Se quita si es una etiqueta de calidad (hd, 4k, explicit…) o si la
    #     que viene detrás también era un adorno («Song HD»).
    _CALIDAD = frozenset(
        "hd hq 4k 1080p 720p explicit clean subtitulado subtitulada subtitles".split()
    )
    palabras = t.split()
    while len(palabras) > 1:
        ultima = _normalizar(palabras[-1])
        if ultima in _CALIDAD or _normalizar(palabras[-2]) in _ADORNOS:
            if ultima in _ADORNOS:
                palabras.pop()
                continue
        break
    t = " ".join(palabras)

    # 4) el artista repetido delante: «ROSALÍA - LA PERLA» cuando el artista
    #    es Rosalía se queda en «LA PERLA».
    if artista:
        a = str(artista).strip()
        if a and t.lower().startswith(a.lower() + " - "):
            t = t[len(a) + 1 :].lstrip(" -")
        elif a and _normalizar(t).startswith(_normalizar(a) + " "):
            m = re.match(
                r"\s*" + re.escape(a) + r"\s*[-–—]?\s*", t, flags=re.IGNORECASE
            )
            if m:
                t = t[m.end() :]

    # 5) limpieza final: separadores colgando y espacios dobles.
    t = re.sub(r"\s{2,}", " ", t).strip(" -—–|·,·")
    # Guarda: si no queda nada, o si lo que queda TAMBIÉN son solo adornos
    # («Official Video», «La letra»), se devuelve el título original: mejor un
    # adorno que ninguna canción.
    palabras = _normalizar(t).split()
    if not t or not palabras or all(p in _ADORNOS for p in palabras):
        return original
    return t


def _titulo_parecido(pedido, encontrado):
    """¿Es el MISMO título, aunque la fuente lo escriba con adornos?

    SoundCloud pone «Malamente (Rosalía) [Official Audio]» o «malamente -
    rosa». Los adornos que solo describen la PUBLICACIÓN (official, audio,
    video…) se ignoran; pero si la fuente añade un REMIX, una VERSIÓN o un
    DIRECTO que no se pidió, NO se acepta: mejor no reproducir otra cosa."""
    a = [p for p in _normalizar(pedido).split() if p not in _INOCENTES]
    b = [p for p in _normalizar(encontrado).split() if p not in _INOCENTES]
    if not a or not b:
        return False
    if a == b:
        return True
    if (set(b) - set(a)) & set(_PELIGROSOS):
        return False
    sa, sb = " ".join(a), " ".join(b)
    return sa in sb or sb in sa


def _misma_cancion(ficha, titulo_encontrado, artista_encontrado=""):
    """¿Este candidato es la MISMA canción que se pidió, ni más ni menos?

    El título tiene que pasar por `_titulo_parecido` y, si se pidió artista,
    el candidato tiene que llevarlo: así «Malamente Pienso (De Aquí No
    Sales)» no se cuela por llamarse casi igual que «Malamente». Si la
    fuente no dice el artista, no se castiga (hay catálogos que no lo
    traen); lo que NO se perdona es una versión que no se pidió."""
    titulo = (ficha.get("titulo") or "").strip()
    if not titulo or not (titulo_encontrado or "").strip():
        return False
    # Se comparan los dos SIN adornos de publicación: «Viva la Vida» y
    # «Coldplay - Viva La Vida (Official Video)» son la misma canción, y las
    # dos se ven igual en la aplicación (Albert, 03/12/2026). Los adornos que
    # SÍ cambian la canción (live, remix…) no se quitan aquí: los sigue
    # rechazando `_titulo_parecido` si no se pidieron.
    limpio_pedido = titulo_limpio(titulo, ficha.get("artista") or "")
    limpio_fuente = titulo_limpio(titulo_encontrado, artista_encontrado or "")
    if not _titulo_parecido(limpio_pedido, limpio_fuente):
        return False
    artista = (ficha.get("artista") or "").strip()
    if not artista:
        return True
    if not _normalizar(artista_encontrado or ""):
        return True
    return _normalizar(artista) in _normalizar(
        limpio_fuente + " " + (artista_encontrado or "")
    )


_qjs_utilizable_cache = None


def _qjs_utilizable():
    """¿El QuickJS del paquete se puede ejecutar AQUÍ? Se comprueba una vez.

    Así, si el binario no vale para este sistema (en el Mac de desarrollo es
    de Linux y no corre), yt-dlp sigue trabajando como siempre en lugar de
    probar un runtime muerto.

    Se usa --help y NO --version: quickjs no tiene --version y devuelve
    código de salida 1 también en --help (el mismo detalle que mira yt-dlp
    en su propio sondeo), así que lo que se comprueba es que la SALIDA
    diga «QuickJS»."""
    global _qjs_utilizable_cache
    if _qjs_utilizable_cache is not None:
        return _qjs_utilizable_cache
    if not os.path.isfile(_RUTA_QJS):
        _qjs_utilizable_cache = False
        return False
    import subprocess as _sp

    try:
        p = _sp.run([_RUTA_QJS, "--help"], capture_output=True, timeout=8, text=True)
        salida = (p.stdout or "") + (p.stderr or "")
        _qjs_utilizable_cache = "QuickJS" in salida
    except Exception:
        _qjs_utilizable_cache = False
    return _qjs_utilizable_cache


_ipv4_local = None


def _ipv4_del_sitio():
    """La IPv4 por la que este aparato sale a internet (o None si no hay).

    YouTube trata PEOR a las IPv6 de centro de datos que a las IPv4: yt-dlp
    tiene `--force-ipv4`, que se traduce en atar las peticiones a esta
    dirección (`source_address`). Se descubre sin enviar nada: se abre un
    socket UDP hacia fuera y se mira la dirección local elegida."""
    global _ipv4_local
    if _ipv4_local is not None:
        return _ipv4_local or None
    import socket

    ip = ""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
    except Exception:
        ip = ""
    _ipv4_local = ip if (":" not in ip and ip) else ""
    return _ipv4_local or None


def _extraer_youtube(yt_dlp, referencia, cliente):
    """Una info de yt-dlp para ESTE cliente, o None si no consigue nada."""
    opciones = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": 25,
        # Sin tormenta de reintentos: si el cliente bueno falla, se corta
        # a la Pi; reintentar 10 veces solo suma segundos (24/12/2026).
        "retries": 1,
        "extractor_retries": 1,
    }
    cookies = _cookies_youtube()
    if cookies:
        opciones["cookiefile"] = cookies
    # El runtime de JavaScript que pide yt-dlp para YouTube completo
    # (yt-dlp-ejs): llevamos QuickJS en el paquete, pero SOLO se le pasa si
    # este aparato lo puede ejecutar (comprobado arriba). Si no, yt-dlp
    # funciona igual que siempre.
    if _qjs_utilizable():
        opciones["js_runtimes"] = {"quickjs": {"path": _RUTA_QJS}}
    if cliente:
        opciones["extractor_args"] = {"youtube": {"player_client": [cliente]}}
    # IPv4 sí o sí: las IPv6 de centro de datos salen peor tratadas.
    ipv4 = _ipv4_del_sitio()
    if ipv4:
        opciones["source_address"] = ipv4
    try:
        with yt_dlp.YoutubeDL(opciones) as ydl:
            return ydl.extract_info(referencia, download=False)
    except Exception as e:
        # El error viaja: «403» o «format is not available» del cliente
        # bueno es la señal clara de estrangulamiento y corta el bucle
        # (23/12/2026). Antes se tragaba y se probaban los 6 clientes.
        return {"_error": str(e)[:300]}


def _audio_de_ytdlp(yt_dlp, enlace):
    """Audio de un enlace (SoundCloud…) y comprueba además que vaya fino.

    Si la fuente entrega la dirección pero va lenta, no sirve: se devuelve
    None para que la cadena siga con el siguiente eslabón."""
    try:
        opciones = {
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "socket_timeout": 25,
        }
        cookies = _cookies_youtube()
        if cookies:
            opciones["cookiefile"] = cookies
        with yt_dlp.YoutubeDL(opciones) as ydl:
            info = ydl.extract_info(enlace, download=False)
    except Exception:
        return None
    r = _formato_de_audio(info)
    if not r:
        return None
    velocidad = _medir_velocidad(r["url"], r.get("cabeceras"))
    if velocidad is not None and velocidad < VELOCIDAD_MINIMA_KBS:
        print("[respaldo] %s va lenta: %.0f KB/s" % (enlace[:60], velocidad))
        return None
    return r


def _soundcloud_de_respaldo(ficha):
    """SoundCloud: audio COMPLETO, sin clave ni registro.

    yt-dlp trae el prefijo `scsearch` (búsqueda de SoundCloud), así que no
    hace falta ninguna API: se busca «artista título», se exige el MISMO
    título (sin adornos que no se pidieron) y se resuelve su audio igual
    que con YouTube."""
    titulo = (ficha.get("titulo") or "").strip()
    yt_dlp = _cargar_ytdlp()
    if not titulo or not yt_dlp:
        return None
    busqueda = ((ficha.get("artista") or "").strip() + " " + titulo).strip()
    try:
        opciones = {
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "extract_flat": True,
            "socket_timeout": 20,
        }
        cookies = _cookies_youtube()
        if cookies:
            opciones["cookiefile"] = cookies
        with yt_dlp.YoutubeDL(opciones) as ydl:
            info = ydl.extract_info("scsearch6:%s" % busqueda, download=False)
    except Exception:
        return None
    entradas = ((info or {}).get("entries") or []) if isinstance(info, dict) else []
    for e in entradas:
        if not isinstance(e, dict):
            continue
        if not _misma_cancion(
            ficha, e.get("title") or "", e.get("uploader") or e.get("channel") or ""
        ):
            continue
        # Si lo que hay es una PREVISIÓN de 30 s y la canción dura dos
        # minutos, eso no es el audio completo: se sigue buscando (y si no
        # queda otra cosa, la cadena seguirá con archive.org y con los 30 s).
        dur = float(e.get("duration") or 0)
        pedida = float(ficha.get("duracion") or 0)
        if dur and pedida and dur < 0.6 * pedida and dur < 60:
            continue
        enlace = e.get("url") or e.get("webpage_url") or ""
        if not enlace:
            continue
        r = _audio_de_ytdlp(yt_dlp, enlace)
        if r:
            print("[respaldo] SoundCloud: %s" % enlace[:70])
            return r
    return None


def _archivo_de_audio(d, identificador):
    """Del listado de ficheros de archive.org a la dirección de su audio."""
    for f in (d or {}).get("files", []):
        nombre = f.get("name") or ""
        if nombre.lower().endswith((".mp3", ".ogg", ".flac", ".m4a")):
            if f.get("private") in (True, "true"):
                continue
            return {
                "ok": True,
                "tipo": "remoto",
                "url": "https://archive.org/download/%s/%s"
                % (identificador, urllib.parse.quote(nombre)),
                "mime": "audio/mpeg"
                if nombre.endswith(".mp3")
                else "application/octet-stream",
                "parcial": False,
            }
    return None


def _resolver_archive(identificador):
    """Audio COMPLETO y legal de un identificador de archive.org, o None."""
    if not identificador:
        return None
    d = _get_json("https://archive.org/metadata/" + identificador)
    if not isinstance(d, dict):
        return None
    return _archivo_de_audio(d, identificador)


def _archive_de_respaldo(ficha):
    """archive.org: audio COMPLETO y legal (libre, CC o dominio público).

    Se busca la MISMA canción y solo se acepta si pasa el mismo umbral de
    confianza del buscador: no vaya a ser que acabe sonando un disco entero
    que se le parezca un poco."""
    titulo = (ficha.get("titulo") or "").strip()
    if not titulo:
        return None
    busqueda = ((ficha.get("artista") or "").strip() + " " + titulo).strip()
    try:
        cands = _archive(busqueda, 10)
    except Exception:
        return None
    # Primero los que llevan el título tal cual; después, por confianza.
    cands.sort(
        key=lambda c: (
            0 if _titulo_parecido(titulo, c.titulo) else 1,
            -confianza(c, busqueda),
        )
    )
    for c in cands:
        if not (
            _misma_cancion(ficha, c.titulo, c.artista)
            or confianza(c, busqueda) >= UMBRAL_CONFIANZA
        ):
            continue
        r = _resolver_archive(getattr(c, "referencia", "") or c.id_externo)
        if r:
            print("[respaldo] archive.org: %s" % (c.id_externo or "")[:70])
            return r
    return None


def _cadena_de_respaldo(ficha, sin_casa=False):
    """Cuando YouTube no deja (o va lento), la canción suena IGUAL.

    SoundCloud y archive.org dan audio COMPLETO; la audición de 30 segundos
    es lo mínimo que legalmente se puede oír sin cuenta. Si ninguna coincide
    con lo pedido, devuelve None y se dice la verdad.

    El orden es a propósito (Albert, 03/12/2026: «que el usuario ni se
    entere»): primero lo que suena COMPLETO y sin cuenta, y solo al final la
    audición. Cada motor es independiente de los demás: si uno falla, se
    prueba el siguiente sin decir nada."""
    # Si hay resolvedor de casa configurado, se prueba ANTES de la audición
    # de 30 segundos: es audio completo, desde una IP residencial.
    # El resolvedor de CASA va PRIMERO: es una IP residencial, que YouTube
    # no estrangula, así que es el que más probabilidades tiene de dar el
    # audio completo. Antes iba después de SoundCloud y de las alternativas
    # de YouTube, que suelen fallar para canciones normales: se perdían
    # segundos y se acababa en la audición de 30 s sin necesidad
    # (Albert, 08/12/2026: «el resolvedor debería saltar sin llegar al
    # estrangulamiento»).
    pasos = []
    # sin_casa (proxy tras un 403): las direcciones de la casa vienen
    # firmadas para la IP de casa y el servidor no las puede pedir
    # (403 garantizado; medido el 14/12/2026).
    if CASA_DISPONIBLE and not sin_casa:
        pasos.append(lambda ficha: CASA_DISPONIBLE(ficha))
    pasos += [
        _soundcloud_api_de_respaldo,
        _soundcloud_de_respaldo,
        _youtubei_de_respaldo,
        _newpipe_de_respaldo,
        _archive_de_respaldo,
        _audicion_de_respaldo,
    ]
    for paso in pasos:
        try:
            r = paso(ficha)
        except Exception:
            r = None
        # OJO: `if r:` NO vale. Un motor que responde {"ok": false} devuelve
        # un dicciono no vacío, que es «verdadero» en Python: la cadena se
        # paraba ahí y la canción se quedaba sin sonar (cazado por
        # tests/test_motores_respaldo.py, 03/12/2026). Lo que cuenta es que
        # traiga audio de verdad.
        if r and r.get("ok"):
            return r
    return None


def _con_respaldo(ficha, sin_casa=False):
    """Llama a la cadena de respaldo. Con sin_casa se le pasa el flag; sin
    él, la llamada de siempre (los dobles de prueba definen la firma
    antigua de _cadena_de_respaldo y no deben romperse)."""
    if sin_casa:
        return _cadena_de_respaldo(ficha, sin_casa=True)
    return _cadena_de_respaldo(ficha)


# ================= MOTORES DE RESPALDO (03/12/2026) =================
# Cada uno resuelve audio por su cuenta, sin yt-dlp, y devuelve el MISMO
# contrato que el resolvedor principal ({"ok", "tipo", "url", "mime", …}).
# Si uno no está disponible o falla, devuelve None y la cadena sigue: el
# usuario no se entera de nada (Albert).

_CARPETA_MOTOR = os.path.dirname(os.path.abspath(__file__))
_RUTA_PUENTE_YOUTUBEI = os.path.join(_CARPETA_MOTOR, "puente-youtubei.mjs")
_RUTA_PUENTE_NEWPIPE = os.path.join(_CARPETA_MOTOR, "puente-newpipe.py")
_RUTA_SC_V2 = os.path.join(_CARPETA_MOTOR, "sc_v2")
_RUTA_QJS = os.path.join(_CARPETA_MOTOR, "qjs", "bin", "qjs")


def _entorno_con_js():
    """Entorno con el runtime JS que lleva el paquete en el PATH: yt-dlp lo
    busca solo (deno/node/qjs). Es la mitad del soporte completo de YouTube
    que yt-dlp pide desde 2026 (yt-dlp-ejs)."""
    import os as _os

    env = dict(_os.environ)
    if _os.path.isfile(_RUTA_QJS):
        carpeta = _os.path.dirname(_RUTA_QJS)
        env["PATH"] = carpeta + _os.pathsep + env.get("PATH", "")
    return env


def _salida_json_de(proceso):
    """La última línea JSON de la salida de un proceso (las librerías a veces
    ensucian stdout). None si no hay nada que se pueda leer."""
    for linea in reversed((proceso.stdout or "").splitlines()):
        linea = linea.strip()
        if linea.startswith("{"):
            try:
                return json.loads(linea)
            except Exception:
                continue
    return None


def _youtubei_de_respaldo(ficha):
    """YouTube por su API interna (InnerTube) con youtubei.js, SIN yt-dlp.

    Puente: motor/puente-youtubei.mjs (Node). Si no hay Node en el servidor
    (hoy no lo empaquetamos: pesa demasiado para lo que resuelve), el motor no
    está disponible y devuelve None: la cadena sigue con los demás.

    Comprobado el 03/12/2026: desde las IP de casa y de OuiHeberg, YouTube ya
    no devuelve direcciones a esta vía (protección po_token): el motor queda
    montado y medido, pero puede devolver «no se pudo leer el vídeo» sin
    romper nada. Si YouTube relaja la protección, empieza a sonar solo."""
    import shutil as _shutil
    import subprocess as _sp

    referencia = (ficha.get("referencia") or ficha.get("id_externo") or "").strip()
    if not referencia or not _shutil.which("node"):
        return None
    if not os.path.isfile(_RUTA_PUENTE_YOUTUBEI):
        return None
    try:
        p = _sp.run(
            ["node", _RUTA_PUENTE_YOUTUBEI, referencia, "22000"],
            capture_output=True,
            text=True,
            timeout=30,
            env=_entorno_con_js(),
        )
    except Exception:
        return None
    d = _salida_json_de(p)
    if not d or not d.get("ok") or not d.get("url"):
        return None
    return {
        "ok": True,
        "tipo": "remoto",
        "url": d["url"],
        "cabeceras": {},
        "mime": d.get("mime") or "audio/mp4",
        "formato": d.get("formato") or "m4a",
        "parcial": False,
    }


_sc_cliente = None  # el cliente de SoundCloud se crea UNA vez


def _cliente_soundcloud():
    """El cliente de la API interna de SoundCloud, creado una sola vez (crearlo
    cuesta: tiene que averiguar él el client_id)."""
    global _sc_cliente
    if _sc_cliente is not None:
        return _sc_cliente
    import sys as _sys

    if os.path.isdir(_RUTA_SC_V2) and _RUTA_SC_V2 not in _sys.path:
        _sys.path.insert(0, _RUTA_SC_V2)
    try:
        from soundcloud import SoundCloud  # type: ignore
    except Exception:
        return None
    try:
        _sc_cliente = SoundCloud()
    except Exception:
        return None
    return _sc_cliente


def _url_real_soundcloud(url_transcodificacion, client_id):
    """La dirección que suena: la de la transcodificación hay que resolverla
    con el client_id (devuelve un JSON con la URL de verdad)."""
    if not url_transcodificacion:
        return None
    u = (
        url_transcodificacion
        + ("&" if "?" in url_transcodificacion else "?")
        + "client_id="
        + str(client_id or "")
    )
    try:
        p = urllib.request.Request(u, headers=dict(UA))
        with urllib.request.urlopen(p, timeout=20) as f:
            d = json.loads(f.read().decode("utf-8", "replace"))
    except Exception:
        return None
    url = d.get("url") or ""
    return url or None


def _soundcloud_api_de_respaldo(ficha):
    """SoundCloud por su propia API interna (soundcloud-v2), SIN yt-dlp.

    Veredad comprobada el 03/12/2026: de 469 pistas probadas, 459 dan el
    audio COMPLETO por esta vía (no el fragmento de 30 s). Es el respaldo
    independiente de verdad: si yt-dlp se rompe, SoundCloud sigue sonando.

    La librería va VENDIDA en motor/sc_v2 (soundcloud-v2 + curl_cffi + cffi +
    dacite + dateutil + certifi + six): sin internet al arrancar y sin
    instalar nada en el servidor."""
    artista = (ficha.get("artista") or "").strip()
    titulo = (ficha.get("titulo") or "").strip()
    if not (titulo and artista):
        return None
    sc = _cliente_soundcloud()
    if not sc:
        return None
    try:
        client_id = getattr(sc, "client_id", None)
        encontrados = sc.search(" ".join([titulo, artista]), limit=10)
        for pista in encontrados:
            if not hasattr(pista, "media") or not pista.media:
                continue  # usuarios y listas no suenan
            usuario = getattr(pista, "user", None)
            nombre = getattr(usuario, "username", "") if usuario else ""
            if not _misma_cancion(ficha, pista.title or "", nombre):
                continue
            completas = [
                x
                for x in pista.media.transcodings
                if getattr(x.format, "protocol", "") == "progressive"
                and not getattr(x, "snipped", False)
            ]
            for x in completas:
                url = _url_real_soundcloud(x.url, client_id)
                if not url:
                    continue
                velocidad = _medir_velocidad(url)
                if velocidad is not None and velocidad < VELOCIDAD_MINIMA_KBS:
                    continue
                mime = getattr(x.format, "mime_type", "") or "audio/mpeg"
                return {
                    "ok": True,
                    "tipo": "remoto",
                    "url": url,
                    "cabeceras": {},
                    "mime": mime,
                    "formato": "mp3" if "mpeg" in mime else "audio",
                    "parcial": False,
                }
    except Exception:
        return None
    return None


def _newpipe_de_respaldo(ficha):
    """YouTube y SoundCloud con NewPipe Extractor (JVM), sin yt-dlp.

    Puente: motor/puente-newpipe.py, que habla por HTTP con el servicio Java
    (motor/newpipe/puente.jar) y se arranca solo cuando hace falta. Si no hay
    Java o el servicio no responde, devuelve None y la cadena sigue."""
    referencia = str(ficha.get("referencia") or ficha.get("id_externo") or "").strip()
    if not referencia or not os.path.isfile(_RUTA_PUENTE_NEWPIPE):
        return None
    import subprocess as _sp

    try:
        p = _sp.run(
            [_sys_executable(), _RUTA_PUENTE_NEWPIPE, referencia, "25000"],
            capture_output=True,
            text=True,
            timeout=35,
            env=_entorno_con_js(),
        )
    except Exception:
        return None
    d = _salida_json_de(p)
    if not d or not d.get("ok") or not d.get("url"):
        return None
    return {
        "ok": True,
        "tipo": "remoto",
        "url": d["url"],
        "cabeceras": {},
        "mime": d.get("mime") or "audio/mp4",
        "formato": d.get("formato") or "m4a",
        "parcial": False,
    }


def _sys_executable():
    import sys as _s

    return _s.executable


_ALBUM_CACHE = {}


def _version_album_de(ficha):
    """La misma canción en versión de álbum, si existe en YouTube.

    Busca «artista título official audio» y solo acepta canal Topic u
    «official audio» de la MISMA canción (título casado, sin remix/live y
    duración a ±15 s si se sabe). Si no hay, None y suena el vídeo de
    siempre. Se cachea por referencia: la búsqueda se paga una vez."""
    titulo = titulo_limpio((ficha or {}).get("titulo") or "",
                           (ficha or {}).get("artista") or "")
    artista = ((ficha or {}).get("artista") or "").replace(" - Topic", "").strip()
    if not titulo or not artista:
        return None
    clave = str((ficha or {}).get("referencia")
                or (ficha or {}).get("id_externo") or (artista + "|" + titulo))
    if clave in _ALBUM_CACHE:
        return _ALBUM_CACHE[clave]
    encontrada = None
    try:
        cands = _youtube("%s %s official audio" % (artista, titulo), 8)
    except Exception:
        cands = []
    dur = float((ficha or {}).get("duracion") or 0)
    for c in cands:
        if not getattr(c, "version_album", False):
            continue
        if str(c.id_externo) == str((ficha or {}).get("id_externo") or ""):
            continue
        if not _misma_cancion(ficha, c.titulo, c.artista):
            continue
        if dur and c.duracion and abs(c.duracion - dur) > 15:
            continue
        encontrada = c
        break
    if len(_ALBUM_CACHE) > 500:
        _ALBUM_CACHE.clear()
    _ALBUM_CACHE[clave] = encontrada
    return encontrada


def _resolver_sin_cache(ficha, sin_casa=False):
    """Devuelve de dónde sacar el audio para reproducir ESTA ficha.

    Devuelve ok=False si la fuente no permite obtener audio por sí sola: la
    interfaz lo dice en lugar de fingir que suena. Para YouTube y compañía
    se resuelve la dirección DIRECTA del audio en el momento de reproducir,
    que es reproducción progresiva de verdad (el servidor de la fuente
    acepta rangos); las referencias se guardan precisamente porque esas
    direcciones caducan.

    El resultado se guarda un rato en memoria (CACHE_RESOLUCION): resolver
    cuesta segundos y memoria, y la misma canción se vuelve a poner muchas
    veces. Con caché, repetir una canción es inmediato y el servidor no se
    satura cuando varias personas escuchan a la vez."""
    fuente = (ficha or {}).get("fuente") or ""
    # Las canciones de casa (subidas o copiadas en datos/musica) se guardaron
    # en la base SIN «fuente»: su audio vive en el servidor. Si la ficha trae
    # fichero, es de casa aunque no diga la fuente; sin esto, el aleatorio y
    # las listas respondían «fuente desconocida» y no sonaba nada.
    if not fuente and (ficha.get("archivo") or ""):
        fuente = "local"
    if fuente == "youtube":
        yt_dlp = _cargar_ytdlp()
        if not yt_dlp:
            return {"ok": False, "error": "motor de resolución no disponible"}
        referencia = (ficha.get("referencia") or ficha.get("id_externo") or "").strip()
        if not referencia:
            return {"ok": False, "error": "falta la referencia"}
        # Versión de álbum en vez del vídeo (idea de Aeri, Albert
        # 24/12/2026): solo si la cuenta lo pide y esta ficha no lo es ya.
        # Si la de álbum no resuelve, se sigue con el vídeo original.
        if ficha.get("preferir_album") and not ficha.get("version_album"):
            album = _version_album_de(ficha)
            if album is not None:
                ficha_album = dict(ficha)
                ficha_album.update({
                    "referencia": album.referencia,
                    "id_externo": album.id_externo,
                    "version_album": True,
                    "preferir_album": False,
                })
                r_album = _resolver_sin_cache(ficha_album, sin_casa=sin_casa)
                if r_album.get("ok"):
                    r_album["version_album"] = True
                    return r_album
        # IP estrangulada (mediado): se va DIRECTO al respaldo. Intentarlo otra
        # vez sería perder decenas de segundos para nada. Va DESPUÉS de saber
        # que hay referencia: sin ella no hay nada que resolver.
        # Con sin_casa (proxy tras un 403) NO se salta a la cadena: el proxy
        # necesita una dirección pedible desde ESTE servidor y, aunque la
        # IP figure estrangulada, se intenta en local (14/12/2026).
        if youtube_estrangulado() and not sin_casa:
            respaldo = _con_respaldo(ficha)
            if respaldo:
                return respaldo
            return {
                "ok": False,
                "error": "YouTube está estrangulando la IP del servidor",
            }
        # Se prueban varios clientes: el que funciona hoy en YouTube puede no
        # funcionar mañana, y las IP de centro de datos las estrangula más
        # (medido el 16/11/2026: 32 KB/s con el cliente de siempre frente a
        # 14,5 MB/s con el «android»). Además se MIDE la velocidad: si
        # YouTube entrega la dirección pero va lento, se salta al siguiente
        # cliente y, si todos van mal, a la siguiente fuente (02/12/2026).
        estrangulado = False
        sin_audio = False
        vencida = False
        senal_clara = False
        reservas_probadas = set()
        # 23/12/2026 (Albert): al primer señal CLARO de estrangulamiento
        # se corta el bucle y se va directo a la Pi/respaldo. Antes se
        # probaban los 6 clientes en secuencia (13-29 s medidos) y solo
        # se cortaba con dos 403 seguidos al medir velocidad.
        # 26/12/2026: antes de la Pi hay TRES reservas en orden
        # (ios_producer → visionos → web_embedded). Con señal clara solo
        # se prueban ellas: los clientes lentos (tv/mweb/...) ni se
        # extraen. Si una reserva suena, no se toca la Pi; si las tres
        # dan señal clara, corte y marca de 30 min como antes.
        for indice, cliente in enumerate(_clientes_en_orden()):
            es_reserva = cliente in CLIENTES_RESERVA
            if estrangulado and not es_reserva:
                continue  # con señal clara, solo reservas; luego la Pi
            if es_reserva:
                reservas_probadas.add(cliente)
            reservas_pendientes = bool(
                set(CLIENTES_RESERVA) - reservas_probadas)
            info = _extraer_youtube(yt_dlp, referencia, cliente)
            r = _formato_de_audio(info)
            if not r:
                if isinstance(info, dict):
                    sin_audio = True
                if _senal_clara_estrangulamiento(info):
                    # Formato no disponible / 403 / 429: es la IP, no la
                    # canción. Reservas en orden y, si no queda ninguna,
                    # directo al respaldo (Pi primero).
                    estrangulado = True
                    senal_clara = True
                    if reservas_pendientes:
                        continue
                    print("[respaldo] señal clara de estrangulamiento con "
                          "el cliente %s: directo al respaldo"
                          % (cliente or "normal"))
                    break
                continue
            if url_vencida(r.get("url")):
                # Dirección caducada: el navegador recibiría 403 y el audio
                # saldría mudo. No se devuelve — se sigue probando y, si
                # ninguna vale, manda la cadena de respaldo (12/12/2026).
                vencida = True
                continue
            velocidad = _medir_velocidad(r["url"], r.get("cabeceras"))
            if velocidad == 0.0:
                # La fuente rechaza la dirección desde esta IP (403):
                # inservible y señal clara. Reservas en orden; si no
                # queda ninguna, directo a la cadena de respaldo.
                print(
                    "[respaldo] YouTube rechaza la dirección con el "
                    "cliente %s (403)" % (cliente or "normal")
                )
                estrangulado = True
                senal_clara = True
                if reservas_pendientes:
                    continue
                break
            if velocidad is not None and velocidad < VELOCIDAD_MINIMA_KBS:
                print(
                    "[respaldo] YouTube va lento con el cliente %s: "
                    "%.0f KB/s" % (cliente or "normal", velocidad)
                )
                estrangulado = True
                if reservas_pendientes:
                    continue  # una oportunidad a cada reserva
                if indice == 0 or es_reserva:
                    # Cliente bueno/reserva estrangulado en velocidad:
                    # señal clara, no se prueban los lentos.
                    senal_clara = True
                    break
                continue
            global _ultimo_cliente_bueno
            _ultimo_cliente_bueno = cliente
            _youtube_responde_bien()
            return r
        # YouTube no ha dejado sacar el audio (con las IP de centro de datos
        # pasa a menudo) o va lento. Antes de rendirse sube la cadena de
        # respaldo: SoundCloud → archive.org → audición de 30 s. Suena algo
        # en lugar de nada (Albert, 02/12/2026: «necesito que funcione»).
        # Señal clara: la IP queda marcada 30 min y las próximas van
        # directas al respaldo (caché primero, luego Pi).
        _anotar_fallo_youtube(clara=senal_clara)
        respaldo = _con_respaldo(ficha, sin_casa=sin_casa)
        if respaldo:
            return respaldo
        if estrangulado:
            return {"ok": False, "error": "la fuente va demasiado lenta"}
        if vencida:
            return {"ok": False, "error": "la dirección caducó al salir"}
        if sin_audio:
            return {"ok": False, "error": "esa página no ofrece audio"}
        return {"ok": False, "error": "no se ha podido resolver"}
    if fuente == "deezer":
        previa = ficha.get("previa") or ""
        if previa:
            return {
                "ok": True,
                "tipo": "remoto",
                "url": previa,
                "mime": "audio/mpeg",
                "parcial": True,
                "nota": "Fragmento de 30 segundos de audición",
            }
        return {"ok": False, "error": "esta canción no tiene audición legal"}
    if fuente == "itunes":
        previa = ficha.get("previa") or ""
        if previa:
            return {
                "ok": True,
                "tipo": "remoto",
                "url": previa,
                "mime": "audio/mp4",
                "parcial": True,
                "nota": _nota_audicion(),
            }
        return {"ok": False, "error": "esta canción no tiene audición legal"}
    if fuente == "podcast":
        # Episodio de pódcast: la dirección del audio viene en la ficha (se
        # guardó al leer el feed). No se resuelve nada por la red: el audio
        # es del propio pódcast y se streMEA igual que el resto.
        url = (ficha.get("referencia") or ficha.get("audio") or "").strip()
        if not url:
            return {"ok": False, "error": "este episodio no tiene audio"}
        nombre = url.split("?")[0].lower()
        if nombre.endswith(".m4a") or nombre.endswith(".mp4"):
            mime = "audio/mp4"
        elif nombre.endswith(".ogg") or nombre.endswith(".oga"):
            mime = "audio/ogg"
        else:
            mime = "audio/mpeg"
        return {
            "ok": True,
            "tipo": "remoto",
            "url": url,
            "mime": mime,
            "parcial": False,
        }

    if fuente == "archive.org":
        identificador = ficha.get("referencia") or ficha.get("id_externo") or ""
        if not identificador:
            return {"ok": False, "error": "falta la referencia"}
        d = _get_json("https://archive.org/metadata/" + identificador)
        if not isinstance(d, dict):
            return {"ok": False, "error": "no se ha podido resolver"}
        r = _archivo_de_audio(d, identificador)
        if r:
            return r
        return {"ok": False, "error": "esa grabación no tiene audio accesible"}
    if fuente == "local":
        # La música de casa: la sirve el propio servidor en /musica o /audio
        archivo = ficha.get("archivo") or ""
        if not archivo:
            return {"ok": False, "error": "falta el fichero"}
        url = (
            ("/musica/" + archivo[len("musica/") :])
            if archivo.startswith("musica/")
            else ("/audio/" + archivo)
        )
        return {"ok": True, "tipo": "local", "url": url, "parcial": False}
    return {"ok": False, "error": "fuente desconocida"}


def top10(limite=10):
    """Las 10 canciones más populares de Deezer.

    Verificado el 15/11/2026: `https://api.deezer.com/chart` devuelve el top
    del día con título, artista, álbum, duración y portada, sin clave y sin
    cuenta. Es la única plataforma que da un ranking real por una vía pública
    y gratuita; YouTube y Spotify no lo permiten sin credenciales propias."""
    d = _get_json("https://api.deezer.com/chart")
    if not isinstance(d, dict):
        return []
    filas = d.get("tracks", {}).get("data") or []
    salida = []
    for r in filas[:limite]:
        album = r.get("album") or {}
        salida.append(
            {
                "fuente": "deezer",
                "id_externo": str(r.get("id") or ""),
                "titulo": r.get("title") or "",
                "artista": (r.get("artist") or {}).get("name") or "",
                "album": album.get("title") or "",
                "duracion": float(r.get("duration") or 0),
                "portada": album.get("cover_big") or "",
                "referencia": str(r.get("id") or ""),
                "previa": r.get("preview") or "",
            }
        )
    return salida


def top_albumes(limite=20):
    """Los álbumes del día en Deezer (su top público, sin clave)."""
    d = _get_json(
        "https://api.deezer.com/chart/0/albums?limit=%d" % max(1, min(limite, 50))
    )
    if not isinstance(d, dict):
        return []
    salida = []
    for a in d.get("data") or []:
        salida.append(
            {
                "titulo": a.get("title") or "",
                "artista": (a.get("artist") or {}).get("name") or "",
                "portada": a.get("cover_big") or "",
                "enlace": a.get("link") or "",
                "fuente": "deezer",
            }
        )
    return salida


def top_artistas(limite=20):
    """Los artistas del día en Deezer."""
    d = _get_json(
        "https://api.deezer.com/chart/0/artists?limit=%d" % max(1, min(limite, 50))
    )
    if not isinstance(d, dict):
        return []
    salida = []
    for a in d.get("data") or []:
        salida.append(
            {
                "artista": a.get("name") or "",
                "portada": a.get("picture_big") or "",
                "enlace": a.get("link") or "",
                "fuente": "deezer",
            }
        )
    return salida


def generos():
    """Los géneros de verdad, según Deezer (25)."""
    d = _get_json("https://api.deezer.com/genre")
    if not isinstance(d, dict):
        return []
    return [g.get("name") or "" for g in d.get("data") or [] if g.get("name")]


def radios(limite=30):
    """Las radios por GÉNERO de Deezer.

    La lista de radios trae de todo: festivales, marcas, listas de revistas.
    Para no enseñar eso, se cruza con los géneros de verdad y se queda solo
    lo que es música de un género (y sin repetir)."""
    d = _get_json("https://api.deezer.com/radio?limit=200")
    if not isinstance(d, dict):
        return []
    quiero = {g.lower() for g in generos()}
    if not quiero:
        return []
    salida, vistas = [], set()
    for r in d.get("data") or []:
        t = (r.get("title") or "").strip()
        clave = t.lower()
        if not t or clave in vistas or clave not in quiero:
            continue
        vistas.add(clave)
        salida.append(
            {
                "titulo": t,
                "portada": r.get("picture_big") or "",
                "enlace": r.get("link") or "",
                "fuente": "deezer",
            }
        )
        if len(salida) >= limite:
            break
    return salida


def _resolver_enlace(url):
    """Sigue las redirecciones de un enlace y devuelve la dirección final.

    Los enlaces cortos de Deezer (`link.deezer.com/s/XXXX`) no llevan el
    identificador de la lista: hay que seguirlos hasta la página real, que sí
    lo trae. Devuelve None si no se puede resolver.
    """
    try:
        r = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(r, timeout=TIMEOUT) as f:
            return f.geturl()
    except Exception:
        return None


def _la_siguiente_es_stream(lineas, desde):
    """¿La próxima línea con contenido es una dirección de emisora?

    En un M3U de radio, el nombre del #EXTINF solo se sabe qué es mirando la
    línea de debajo: si es un stream, el nombre era el de la emisora. Es la
    comprobación fiable; la de palabras clave es solo el plan B."""
    for l in lineas[desde:]:
        t = (l or "").strip()
        if not t:
            continue
        if t.startswith("#"):
            return False  # otro metadato, no el stream
        return _es_url_stream(t)
    return False


def _la_siguiente_es_url(lineas, desde):
    """¿La próxima línea con contenido es una dirección http(s)?

    Es la otra mitad de `_la_siguiente_es_stream`: cuando el M3U apunta a un
    fichero remoto, el nombre del #EXTINF se mira con más cuidado (ver
    `_parece_cancion`)."""
    for l in lineas[desde:]:
        t = (l or "").strip()
        if not t:
            continue
        if t.startswith("#"):
            return False
        return t.startswith("http://") or t.startswith("https://")
    return False


def _parece_cancion(nombre):
    """¿Este nombre tiene pinta de canción y no de emisora?

    Se usa SOLO cuando el M3U apunta a una dirección remota: un fichero
    exportado por una app de música escribe siempre «Artista - Título», y una
    emisora se escribe con su nombre y ya («Cadena 100», «iCat FM»). Con las
    rutas locales no se aplica: allí el nombre es el de la canción.

    Regla fiable (la de las palabras clave es solo el plan B):

      1. que lleve « - » separando artista y título;
      2. que no huela a emisora (radio, fm, mhz, en directo, cadena…);
      3. que ninguna parte sea un paréntesis largo tipo descripción.

    Es mejor quedarse corto que inventarse una lista de canciones que no son:
    es lo que pasaba con el M3U de 1.400 emisoras."""
    t = (nombre or "").strip()
    if " - " not in t:
        return False
    if _texto_es_emisora(t):
        return False
    partes = [p.strip() for p in t.split(" - ")]
    if not all(partes):
        return False
    if any("(" in p and len(p) > 28 for p in partes):
        return False  # una descripción de emisora, no un título
    return True


def _texto_es_emisora(texto):
    """¿Este nombre es en realidad una emisora de radio?

    En un M3U de radio, el nombre que acompaña al #EXTINF no es una cancion
    sino la emisora (y la línea siguiente es su dirección de stream). Se
    detecta por dos señales: que el texto sea una dirección http(s), o que
    el nombre huela a emisora (lleva «radio», «fm», «stream», «tv», un MHz,
    un «en directo»…).

    Es una HEURÍSTICA a propósito: es mejor quedarse corto (no importar algo
    que quizá era una canción) que inventarse 1.400 canciones falsas, que es
    lo que pasaba."""
    t = (texto or "").strip()
    if not t:
        return False
    if _es_url_stream(t):
        return True
    bajo = t.lower()
    pistas = (
        " radio",
        "radio ",
        "fm ",
        " fm",
        " stream",
        "streaming",
        "en directo",
        "en vivo",
        "live",
        "mhz",
        "khz",
        "tv ",
        "televisión",
        "podcast",
        "cadena",
        "emisora",
        ".m3u",
        ".pls",
    )
    return any(p in bajo for p in pistas)


def _es_url_stream(texto):
    """¿Es una dirección de emisora de radio en directo?

    Una lista M3U de radio alterna #EXTINF (el nombre de la emisora) y la
    dirección del stream. Esas direcciones NO son canciones: si se dejaran
    pasar, SoundDS intentaría identificar «Cadena 100» como un tema y el
    usuario acabaría con una lista llena de canciones que no son.

    Regla (probada con una lista real de 1.400 emisoras y con listas de
    canciones de verdad, para no quedarse corta):

      1. si la dirección no es http(s), no se decide aquí (es una ruta local);
      2. si trae una marca de transmisión en vivo (/stream, /listen, un
         puerto en el host, .pls, .m3u, /get_link…) es emisora;
      3. si el SERVIDOR huele a emisora (lleva «stream», «radio», «fm»,
         «live», «ice», «cope», «laut»…) es emisora, aunque el camino acabe
         en .mp3: los servidores de radio sirven «.mp3» que son streams;
      4. solo si además el camino acaba en una extensión de audio de verdad
         (.mp3, .flac, .m4a, .ogg, .wav… .aac) se acepta como canción.

    Así «http://ejemplo/cancion.mp3» sigue siendo una canción y
    «https://80exitos.stream.laut.fm/80exitos» (sin extensión) o
    «http://cadena100…flumotion.com/cope/cadena100.mp3» son emisoras."""
    t = (texto or "").strip()
    if not (t.startswith("http://") or t.startswith("https://")):
        return False
    baja = t.lower()
    if any(
        p in baja
        for p in (
            "/stream",
            "/live",
            "/listen",
            "/radio",
            "streaming",
            "/mp3",
            "/play",
            ";stream",
            ".m3u",
            ".pls",
            ".aac",
            "/pls/",
            "/get_link",
            "/emitir",
            "flumotion",
            "streamtheworld",
            "live365",
            "laut.fm",
            "securenetsystems",
            "digitalproserver",
            "kissfmradio",
            "cires21",
            "elitecomunicacion",
        )
    ):
        return True
    # Un puerto en el host (:8080, :8048…) es la marca de un servidor de
    # radio en directo, no de un fichero.
    resto = baja.split("://", 1)[1]
    host = resto.split("/", 1)[0].split("?", 1)[0]
    if ":" in host:
        return True
    # El servidor que sirve el fichero también delata la emisora.
    if any(
        p in host
        for p in (
            "stream",
            "radio",
            "emisora",
            "cope",
            "fm",
            "live",
            "ice",
            "laut",
            "kissfm",
        )
    ):
        return True
    # Sin ninguna marca: solo es canción si el camino acaba en audio.
    camino = baja.split("?", 1)[0].split("#", 1)[0]
    return not any(
        camino.endswith(ext)
        for ext in (
            ".mp3",
            ".flac",
            ".m4a",
            ".ogg",
            ".wav",
            ".wma",
            ".opus",
            ".aac",
            ".aiff",
            ".mp4",
        )
    )


def _numero_desde_mensaje(mensaje, clave):
    """Extrae un número de un mensaje M3U (EXTINF: 180, song length 225).

    El EXTINF de verdad: «#EXTINF:180,Nombre» o «#EXTINF:225,Nombre».
    Devuelve float o 0; no inventa ni interprete nada.
    """
    import re

    m = re.search(
        r"[:=]\s*([\d.]+)\s*" + re.escape(clave) + r"\b", mensaje or "", re.IGNORECASE
    )
    if m:
        try:
            return float(m.group(1))
        except ValueError:
            return 0.0
    return 0.0


def _tiene_extension_audio(linea):
    """¿La línea acaba en una extensión de audio de verdad?

    Distingue una ruta o un fichero («/musica/01.mp3») de un nombre suelto
    («La Mega FM Asturias»), que en una lista de radio no es ninguna canción."""
    import re as _re

    return bool(
        _re.search(
            r"\.(mp3|m4a|flac|ogg|oga|wav|aac|opus|wma)$",
            (linea or "").strip(),
            flags=_re.I,
        )
    )


def _nombre_desde_ruta_m3u(linea):
    """De una línea de un M3U sin EXTINF (una ruta o un nombre de fichero) saca
    el nombre de la canción: solo el fichero, sin extensión de audio y sin el
    número de pista del principio."""
    import os
    import re as _re

    nombre = (linea or "").strip().strip('"').replace("\\", "/")
    nombre = nombre.rsplit("/", 1)[-1]
    nombre = _re.sub(
        r"\.(mp3|m4a|flac|ogg|oga|wav|aac|opus|wma)$", "", nombre, flags=_re.I
    )
    nombre = _re.sub(r"^\s*\d+\s*[-.)]\s*", "", nombre)
    return nombre.strip()


def importar_lista_deezer(datos):
    """Una lista pública de Deezer → canciones crudas (metadatos, sin audio).

    API pública sin clave (verificado el 15/11/2026). Valen el enlace largo
    (`deezer.com/es/playlist/123`) y el corto de compartir
    (`link.deezer.com/s/XXXX`), que se resuelve solo.
    """
    import re as _re

    texto = (datos or "").strip()
    # Enlace corto de compartir: no tiene el id, hay que resolverlo.
    if "link.deezer.com" in texto or "/s/" in texto.split("?")[0]:
        if not _re.search(r"playlist/\d+", texto):
            final = _resolver_enlace(texto)
            if final:
                texto = final
    m = _re.search(r"playlist/(\d+)", texto)
    if not m:
        return []
    d = _get_json("https://api.deezer.com/playlist/" + m.group(1))
    if not isinstance(d, dict):
        return []
    salida = []
    for t in (d.get("tracks") or {}).get("data") or []:
        salida.append(
            {
                "titulo": t.get("title") or "",
                "artista": (t.get("artist") or {}).get("name") or "",
                "album": (t.get("album") or {}).get("title") or "",
                "duracion": float(t.get("duration") or 0),
                "portada": (t.get("album") or {}).get("cover_big") or "",
                "origen": "deezer",
                "id_externo": str(t.get("id") or ""),
            }
        )
    return salida


def importar_lista_completa(origen, datos):
    """Importador universal: devuelve {nombre, canciones, plataforma, aviso}.

    Es la entrada de todo lo que no sea texto pegado o un M3U: Spotify,
    YouTube/YouTube Music, Deezer y Apple Music se leen con sus adaptadores (solo
    metadatos, sin descargar audio) y el resto de plataformas explica por qué
    hoy no se puede, lanzando `plataformas.base.Limitacion`.

    El `nombre` es el de la lista ORIGINAL, para poder crear en SoundDS una
    lista con el mismo nombre que en la plataforma de origen.
    """
    origen = (origen or "").strip()
    if origen in ("texto", "m3u", "m3u8"):
        canciones = importar_lista(origen, datos)
        return {
            "nombre": "",
            "canciones": canciones,
            "plataforma": origen,
            "aviso": None,
        }
    from motor import plataformas

    return plataformas.obtener(origen, datos)


def importar_lista(origen, datos):
    """Convierte un origen externo en una lista de canciones CRUDAS.

    No descarga ni copia audio de nadie: solo metadatos. Formatos:
      · "deezer"  → un enlace de lista pública de Deezer (API sin clave,
                    verificado el 15/11/2026). Valen el enlace largo
                    (`deezer.com/es/playlist/123`) y el corto de compartir
                    (`link.deezer.com/s/XXXX`), que se resuelve solo.
      · "spotify", "youtube", "youtubemusic", "apple" → adaptadores del
                    importador universal (motor/plataformas/): metadatos,
                    sin audio. Apple se lee de su página pública (24/12/2026).
      · "texto"   → una canción por línea ("Artista - Título").
      · "m3u"     → un fichero M3U (las líneas #EXTINF traen el nombre).

    Las plataformas sin salida (Amazon, Tidal, SoundCloud,
    Qobuz) y los enlaces rotos lanzan `plataformas.base.Limitacion` con un
    motivo traducible: aquí no se finge ninguna importación.
    """
    # Un M3U8 (UTF-8) puede traer BOM al principio: si no se quita, la
    # primera línea no empieza por «#» y se cuela como si fuera una canción.
    datos = (datos or "").lstrip("\ufeff")
    if origen not in (
        "deezer",
        "spotify",
        "youtube",
        "youtubemusic",
        "youtube_music",
        "apple",
        "texto",
        "m3u",
        "m3u8",
    ):
        raise ValueError("formato no admitido")
    if origen == "m3u8":
        origen = "m3u"
    salida = []
    if origen == "deezer":
        return importar_lista_deezer(datos)
    if origen in ("spotify", "youtube", "youtubemusic", "youtube_music", "apple"):
        return importar_lista_completa(origen, datos)["canciones"]
    lineas = datos.replace("\r", "").split("\n")
    entradas = []  # líneas crudas sin interpretar ni tirar
    from motor import identificar

    if origen == "m3u":
        # Un M3U de verdad alterna #EXTINF (el nombre) y la ruta del fichero.
        # Se lee el nombre del EXTINF y se SALTA su ruta, para no contar la
        # misma canción dos veces. Las listas que no llevan EXTINF (muchas
        # apps móviles exportan solo rutas) se leen por el nombre del fichero.
        saltar_ruta = False
        for indice, l in enumerate(lineas):
            l = l.strip()
            if not l:
                continue
            if l.startswith("#"):
                if l.upper().startswith("#EXTINF:"):
                    nombre = l.split(",", 1)[1] if "," in l else ""
                    # El nombre de un #EXTINF solo se sabe qué es mirando la
                    # línea de debajo. Si es una dirección de emisora, el
                    # nombre era el de la emisora y se aparta con ella; y si
                    # apunta a un fichero remoto, además tiene que tener forma
                    # de canción («Artista - Título»). Sin esto, una lista de
                    # radio de 1.400 emisoras se colaba entera como canciones.
                    if _la_siguiente_es_stream(lineas, indice + 1) or (
                        _la_siguiente_es_url(lineas, indice + 1)
                        and not _parece_cancion(nombre)
                    ):
                        saltar_ruta = True  # su dirección también se aparta
                        continue
                    # Aprovechamos los metadatos que trae la línea (duración
                    # del EXTINF y otros datos que tengan).
                    dur = (
                        _numero_desde_mensaje(l, "duration")
                        or _numero_desde_mensaje(l, "length")
                        or 0
                    )
                    # Sin identificar aquí: la regla de CANCIONES no descarta
                    # nada —buscarán más adelante con identificar_linea().
                    entradas.append(
                        {"titulo_crudo": nombre, "duracion": dur, "cambiar": False}
                    )
                    saltar_ruta = True  # su ruta su representa a su lado
                continue
            if saltar_ruta:
                saltar_ruta = False  # la ruta ya la representa su EXTINF
                continue
            # Una lista de RADIO en directo (streams) no son canciones: si la
            # línea es una dirección http(s), es una emisora, no un tema. Se
            # aparta para que nadie acabe con 1.400 "canciones" inventadas.
            if _es_url_stream(l):
                continue
            # Una línea que no es ni ruta ni fichero (no lleva «/» ni extensión
            # de audio) y que huele a emisora es un nombre suelto de la lista
            # de radio: no es una canción.
            if (
                "/" not in l
                and not _tiene_extension_audio(l)
                and _texto_es_emisora(_nombre_desde_ruta_m3u(l))
            ):
                continue
            nombre = _nombre_desde_ruta_m3u(l)
            if not nombre:
                continue
            entradas.append({"titulo_crudo": nombre, "duracion": 0, "cambiar": False})
        # Identificar: búsqueda + comparación de candidatos, probando todas
        # las interpretaciones. Véase motor/identificar.py.
        from motor import identificar

        return identificar.identificar_muchas(entradas, origen="m3u")
    import re as _re_num

    for l in lineas:
        # Las líneas con metadatos (emails, arrobas, URLs…) no son canciones
        # solas; se les descarta sin más. Lo que sí importa: no se interpreta
        # ninguna línea con el motor de identificación (debe probar los dos
        # órdenes), así que se guardan crudas en entradas.
        l = l.strip()
        if not l or l.startswith("#"):
            continue
        entradas.append({"titulo_crudo": l, "duracion": 0, "cambiar": False})
    return identificar.identificar_muchas(entradas, origen="texto")
