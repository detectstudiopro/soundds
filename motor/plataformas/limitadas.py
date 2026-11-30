"""Plataformas que HOY no se pueden importar, con el motivo exacto.

El encargo es tajante: «No simular una importación que no se ha podido
realizar». Estos adaptadores existen para que la plataforma aparezca en el
desplegable (así el usuario sabe que la conocemos) y para que, al pegar el
enlace, reciba una explicación clara y traducida en vez de un silencio o un
error técnico.

El motivo de cada una está comprobado en docs/IMPORTADOR-UNIVERSAL.md
(pruebas reales del 24/11/2026).
"""

from . import base


class NoViable:
    """Adaptador que reconoce su enlace pero no puede leer la lista."""

    def __init__(self, plataforma, clave, motivo, patrones):
        self.plataforma = plataforma
        self.clave = clave
        self.motivo = motivo
        self.patrones = patrones

    def reconoce(self, url):
        u = (url or "").lower()
        return any(p in u for p in self.patrones)

    def obtener(self, url):
        raise base.Limitacion(self.motivo, self.clave)


APPLE = NoViable(
    "apple",
    "importar.limiteApple",
    ("Apple Music necesita un token de desarrollador de Apple, que exige "
     "cuenta de desarrollador de pago: sin eso su API no deja leer listas. "
     "No se puede importar de ahí mientras no haya una clave autorizada."),
    ("music.apple.com", "itunes.apple.com/apple.com/music"))

AMAZON = NoViable(
    "amazon",
    "importar.limiteAmazon",
    ("Amazon Music no ofrece una API pública para leer listas y su página no "
     "muestra las canciones fuera del navegador: no se puede importar de ahí "
     "con las herramientas gratuitas de hoy."),
    ("music.amazon.com", "amazon.com/music", "amazon.es/music"))

TIDAL = NoViable(
    "tidal",
    "importar.limiteTidal",
    ("Tidal necesita credenciales de su API (cuenta de desarrollador) para "
     "leer listas: sin ellas no se puede importar de ahí."),
    ("tidal.com", "listen.tidal.com"))

SOUNDCLOUD = NoViable(
    "soundcloud",
    "importar.limiteSoundcloud",
    ("SoundCloud exige una clave de API para resolver enlaces de listas: sin "
     "ella no se pueden leer las canciones. No se pide ni se guarda ninguna "
     "clave sin autorización."),
    ("soundcloud.com", "on.soundcloud.com"))

QOBUZ = NoViable(
    "qobuz",
    "importar.limiteQobuz",
    ("Qobuz no tiene API pública para listas: no se puede importar de ahí."),
    ("qobuz.com",))

TODOS = (APPLE, AMAZON, TIDAL, SOUNDCLOUD, QOBUZ)
