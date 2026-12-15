"""Códigos numéricos de 6 cifras para instalar la APK de SoundDS en la tele.

Los genera el administrador en el panel (o por API) y caducan solos. La
página /tv (sin sesión, la usa la tele) pregunta el código y si es válido
arranca la descarga de la APK.

Los códigos viven SOLO en memoria: reiniciar el servidor los invalida, que
es justo lo que se quiere (nada de enlaces permanentes sin dueño). El
administrador ve siempre el código vigente para dictárselo a quien lo pida.
"""

import secrets
import time

# {codigo: {"creado": epoch, "nota": de quién es}}
_CODIGOS = {}

# Duración del código: 2 horas da margen para bajarla con calma sin dejar
# una puerta abierta para siempre. Se pueden tener varios a la vez.
VIGENCIA_SEGUNDOS = 2 * 3600


def _limpiar():
    ahora = time.time()
    for codigo in [
        c for c, d in _CODIGOS.items() if ahora - d["creado"] > VIGENCIA_SEGUNDOS
    ]:
        del _CODIGOS[codigo]


def crear(nota=""):
    """Genera un código nuevo de 6 cifras y lo devuelve como texto."""
    _limpiar()
    codigo = str(secrets.randbelow(900000) + 100000)  # 100000-999999
    _CODIGOS[codigo] = {"creado": time.time(), "nota": (nota or "").strip()[:80]}
    return codigo


def canjear(codigo):
    """El código sigue vivo? Devuelve la nota o None."""
    _limpiar()
    dato = _CODIGOS.get(str(codigo or "").strip())
    if not dato:
        return None
    return dato["nota"]


def listar():
    """Para el panel: [{codigo, minutos, nota}], los más nuevos primero."""
    _limpiar()
    ahora = time.time()
    filas = [
        {
            "codigo": c,
            "minutos": int((VIGENCIA_SEGUNDOS - (ahora - d["creado"])) / 60),
            "nota": d["nota"],
        }
        for c, d in sorted(_CODIGOS.items(), key=lambda kv: -kv[1]["creado"])
    ]
    return filas


def borrar(codigo):
    return _CODIGOS.pop(str(codigo or "").strip(), None) is not None
