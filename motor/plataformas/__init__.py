"""Importador universal de listas: adaptadores de plataforma.

Cada plataforma tiene SU adaptador independiente (`spotify.py`, `youtube.py`,
`deezer.py`, `limitadas.py`). Este módulo es solo el registro y el despachador:
quien llama no necesita saber de dónde viene el enlace.

    adaptador = registro["spotify"]
    if adaptador.reconoce(url): ...

Contrato de un adaptador (lo que hay que cumplir para añadir uno nuevo):

    PLATAFORMA : str                # clave en el desplegable
    reconoce(url) -> bool           # ¿es un enlace de esta plataforma?
    obtener(url) -> {"nombre", "canciones", "plataforma", "aviso"}

  · `canciones` en el formato crudo de `base.cancion()` (sin audio).
  · `nombre` = nombre original de la lista (para crearla igual en SoundDS).
  · `aviso`  = texto traducible si hay algo que avisar (lista cortada…).
  · Si no se puede leer → `base.Limitacion(motivo, clave_i18n)`. Nunca un
    error genérico y nunca una lista inventada.

Para sumar una plataforma basta con crear su fichero y añadirlo aquí: el
motor de identificación, la creación de listas y la interfaz no se tocan.
"""

from . import apple
from . import base
from . import deezer
from . import limitadas
from . import spotify
from . import youtube

Limitacion = base.Limitacion

# Valor del desplegable → adaptador. El desplegable de la app usa estas
# mismas claves, así que añadir una opción allí es añadirla aquí.
ADAPTADORES = {
    "spotify": spotify,
    "youtube": youtube,
    "youtube_music": youtube,      # mismo adaptador, otra etiqueta
    "deezer": deezer,
    "apple": apple,
    "amazon": limitadas.AMAZON,
    "tidal": limitadas.TIDAL,
    "soundcloud": limitadas.SOUNDCLOUD,
    "qobuz": limitadas.QOBUZ,
}

# Plataformas que se pueden leer de verdad hoy (sin credenciales ni coste).
VIABLES = ("spotify", "youtube", "youtube_music", "deezer", "apple")


def reconoce(plataforma, url):
    a = ADAPTADORES.get(plataforma)
    return bool(a and a.reconoce(url))


def obtener(plataforma, url):
    """Lee una lista y devuelve {nombre, canciones, plataforma, aviso}.

    Si la plataforma no se conoce o el enlace no es suyo, se lanza
    `Limitacion` con un motivo claro (se comprueba también por el enlace,
    porque a veces el usuario elige mal el desplegable y el enlace sí es de
    otra plataforma conocida).
    """
    plataforma = (plataforma or "").strip()
    a = ADAPTADORES.get(plataforma)
    if a is None:
        raise Limitacion("formato no admitido", "importar.formato")
    # El enlace manda: si es de otra plataforma del registro, se usa esa
    # (así un enlace de Spotify pegado en «Deezer» sigue funcionando y un
    # enlace de Apple se lee como Apple aunque el desplegable diga otra cosa).
    for clave, otro in ADAPTADORES.items():
        if otro is not a and otro.reconoce(url):
            a = otro
            break
    return a.obtener(url)
