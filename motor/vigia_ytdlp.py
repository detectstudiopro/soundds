"""SoundDS — VIGIA del motor de resolución (yt-dlp).

Lo que pidió Albert (02/12/2026): «guarda en algún sitio que cada X tiempo
comprobemos el tema del estrangulamiento, y si hay versiones nuevas que nos
suene una alarma (ficticia), así lo vamos cambiando cuando haya versiones
nuevas».

Dos cosas, y las dos automáticas:

  1. **Versión.** Se compara la versión de yt-dlp que llevamos vendida con la
     última publicada. Si hay una más nueva, es señal de que los extractores
     se nos están quedando atrás (YouTube los rompe cada pocas semanas).

  2. **Estrangulamiento.** Se cuentan los fallos de resolución de YouTube de
     la última hora. Varios fallos seguidos con una IP de centro de datos son
     casi siempre estrangulamiento, no un fallo de la app.

Con cualquiera de las dos cosas salta la ALARMA, que no es un sonido: es un
aviso rojo en el panel de administración, para que quien administra lo vea y
actualice cuando toca.

Todo con caché de 12 horas: no se llama a la red en cada petición.
"""

import json
import threading
import time
import urllib.request

# Cada cuánto se vuelve a mirar la última versión publicada (12 h).
CACHE_VERSION_SEG = 12 * 3600
# Fallos de YouTube en una hora para considerar que está estrangulando.
FALLOS_ALARMA = 3
# Ventana que se mira (1 h).
VENTANA_FALLOS = 3600

_CANDADO = threading.Lock()
_FALLOS = []                       # marcas de tiempo de los fallos recientes
_ULTIMA = {"cuando": 0.0, "version": ""}


# --------------------------------------------------------------- la versión
def version_vendida():
    """La versión de yt-dlp que viaja en NUESTRO paquete (motor/yt_dlp).

    Se lee del fichero, no se importa: si el servidor tiene otro yt-dlp
    instalado en el sistema, un `import yt_dlp` daría la versión de ESE y la
    alarma mentiría (fue justo lo que pasó el 02/12/2026: decía «portem la
    2026.10.26» cuando nuestro paquete llevaba la 2026.11.23)."""
    import os
    # motor/vigia_ytdlp.py → motor/yt_dlp/version.py
    ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "yt_dlp", "version.py")
    try:
        with open(ruta, encoding="utf-8") as f:
            t = f.read()
        import re
        m = re.search(r"__version__\s*=\s*['\"]([^'\"]+)['\"]", t)
        if m:
            return m.group(1)
    except Exception:
        pass
    try:
        from yt_dlp.version import __version__ as v      # noqa: PLC0415
        return str(v)
    except Exception:
        return "?"


def version_en_uso():
    """La versión que se usa DE VERDAD al resolver (puede ser la del sistema)."""
    try:
        from motor import fuentes                          # noqa: PLC0415
        motor = fuentes._cargar_ytdlp()
        if motor is None:
            return "?"
        return str(getattr(motor, "version", None) and
                   getattr(motor.version, "__version__", "") or "?")
    except Exception:
        return "?"


def _version_remota():
    """La última versión publicada en PyPI, o '' si no se puede saber.

    No es clave de API ni cuenta: es la ficha pública del paquete."""
    try:
        r = urllib.request.Request(
            "https://pypi.org/pypi/yt-dlp/json",
            headers={"User-Agent": "SoundDS (uso propio)"})
        with urllib.request.urlopen(r, timeout=10) as f:
            d = json.loads(f.read().decode("utf-8", "replace"))
        return str((d or {}).get("info", {}).get("version") or "")
    except Exception:
        return ""


def version_nueva(forzar=False):
    """La última versión publicada, con caché de 12 h."""
    global _ULTIMA
    with _CANDADO:
        if forzar or time.time() - _ULTIMA["cuando"] > CACHE_VERSION_SEG:
            v = _version_remota()
            if v:
                _ULTIMA = {"cuando": time.time(), "version": v}
        return _ULTIMA["version"]


def hay_version_nueva():
    """¿Hay publicada una versión más nueva que la nuestra?"""
    nueva = version_nueva()
    if not nueva:
        return False
    return _mas_nuevo(nueva, version_vendida())


def _mas_nuevo(a, b):
    """Compara dos versiones «2026.11.23» sin depender de nadie.

    Si falta cualquiera de las dos, no se puede comparar: se dice que NO hay
    una más nueva (nunca se inventa una alarma con datos a medias)."""
    if not a or not b:
        return False

    def trozos(v):
        return [int(x) for x in str(v).split(".") if x.isdigit()]
    return trozos(a) > trozos(b)


# --------------------------------------------------------- los fallos
def anotar_fallo():
    """Apunta un fallo de resolución de YouTube (para detectar el estrés)."""
    ahora = time.time()
    with _CANDADO:
        _FALLOS.append(ahora)
        while _FALLOS and _FALLOS[0] < ahora - VENTANA_FALLOS:
            _FALLOS.pop(0)


# --------------------------------------------------- la alarma por correo
_ULTIMO_AVISO = [0.0]             # cuándo se mandó el último (rate-limit)


def _aviso_por_correo(fallos):
    """Aviso al administrador por correo, como mucho uno por hora.

    La alarma del panel solo se ve si alguien entra a mirarla; con esto, el
    aviso llega solo. Sin coste (usa el correo que ya tiene la app) y sin
    spam: un correo por hora como mucho (Albert, 04/12/2026)."""
    global _ULTIMO_AVISO
    ahora = time.time()
    with _CANDADO:
        if ahora - _ULTIMO_AVISO[0] < 3600:
            return
        _ULTIMO_AVISO[0] = ahora
    try:
        # El correo vive en el servidor: se importa aquí, no arriba, para no
        # atar este módulo al servidor (y poder probarlo sin uno).
        import servidor as _servidor
    except Exception:
        return
    destino = ""
    try:
        cfg = _servidor.smtp_cfg()
        destino = (cfg.get("aviso_fallos_a") or cfg.get("from")
                   or cfg.get("usuario") or "")
    except Exception:
        return
    if not destino:
        # Sin correo configurado no se finge un aviso que no sale.
        print("[SoundDS] motor de resolución en alarma y nadie a quien avisar")
        return
    asunto = "SoundDS: el motor de resolución está fallando"
    cuerpo = (
        "Hola.\n\n"
        "El motor que resuelve el audio de YouTube ha fallado "
        "%d veces en la última hora.\n\n"
        "Mientras dure, las canciones suenan IGUAL por los motores de "
        "respaldo (SoundCloud, archive.org o audición de 30 segundos), "
        "así que nadie se queda sin música: es un aviso, no una urgencia.\n\n"
        "Para ver el detalle: entra en SoundDS, panel de administración, "
        "«Revisar».\n\n"
        "— SoundDS\n" % fallos)
    try:
        _servidor.enviar_correo_detallado(destino, asunto, cuerpo)
    except Exception as e:
        print("[SoundDS] no se pudo mandar el aviso del motor: %s" % e)


def alarma_si_toca():
    """Mira los fallos de la última hora y, si toca, avisa por correo.

    La llama el servidor cuando anota un fallo; va con candado para no
    mandar dos correos a la vez."""
    if fallos_ultima_hora() < FALLOS_ALARMA:
        return
    _aviso_por_correo(fallos_ultima_hora())


def fallos_ultima_hora():
    """Cuántos fallos de YouTube llevamos en la última hora."""
    ahora = time.time()
    with _CANDADO:
        while _FALLOS and _FALLOS[0] < ahora - VENTANA_FALLOS:
            _FALLOS.pop(0)
        return len(_FALLOS)


# ------------------------------------------------------------- el estado
def estado():
    """Todo lo que el panel necesita para decidir si salta la alarma."""
    vendida = version_vendida()
    en_uso = version_en_uso()
    nueva = version_nueva()
    # La alarma mira la que se USA de verdad, no solo la del paquete: si el
    # servidor tiene otra instalada y manda ella, es esa la que hay que
    # cambiar (02/12/2026).
    hay_nueva = bool(_mas_nuevo(nueva, vendida) or _mas_nuevo(nueva, en_uso)) \
        if nueva else False
    fallos = fallos_ultima_hora()
    estrangulando = fallos >= FALLOS_ALARMA
    return {
        "vendida": vendida,
        "en_uso": en_uso,
        "nueva": nueva,
        "hay_nueva": bool(hay_nueva),
        "fallos_hora": fallos,
        "estrangulando": estrangulando,
        "alarma": bool(hay_nueva or estrangulando),
        "motivo": ("version" if hay_nueva and not estrangulando else
                   "estrangulamiento" if estrangulando and not hay_nueva else
                   "ambas cosas" if estrangulando and hay_nueva else ""),
        "mirar_cada_horas": int(CACHE_VERSION_SEG // 3600),
    }