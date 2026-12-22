"""Regresión 22/12/2026: googlevideo rechaza la dirección con 403.

YouTube entregaba la dirección, pero al pedirla desde el VPS googlevideo
respondía 403. _medir_velocidad devolvía None («no se puede medir, no se
juzga»), el resolvedor daba la dirección por buena, nunca entraba la
cadena de respaldo ni el resolvedor de casa (Pi), y Albert acababa con
«Error d'àudio: The operation is not supported» en 0:00.

Ahora un 401/403/410 al medir es velocidad 0 (dirección inservible), dos
clientes rechazados cortan el bucle y entra la cadena de respaldo, casa
primero.

Uso: python3 -m pytest tests/test_rechazo_403.py -q
"""

import os
import sys
import urllib.error
from unittest import mock

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from motor import fuentes  # noqa: E402


def _http_error(codigo):
    return urllib.error.HTTPError(
        "https://rr1---sn.googlevideo.com/videoplayback",
        codigo, "Forbidden", {}, None,
    )


def test_medir_velocidad_403_es_cero():
    with mock.patch.object(
        fuentes.urllib.request, "urlopen", side_effect=_http_error(403)
    ):
        assert fuentes._medir_velocidad("https://x.googlevideo.com/a") == 0.0


def test_medir_velocidad_otro_error_no_juzga():
    with mock.patch.object(
        fuentes.urllib.request, "urlopen", side_effect=_http_error(500)
    ):
        assert fuentes._medir_velocidad("https://x.googlevideo.com/a") is None
    with mock.patch.object(
        fuentes.urllib.request, "urlopen", side_effect=OSError("sin red")
    ):
        assert fuentes._medir_velocidad("https://x.googlevideo.com/a") is None


def test_403_entra_cadena_de_respaldo_con_casa():
    ficha = {
        "id": "m_prueba", "fuente": "youtube", "referencia": "abc123",
        "titulo": "Prueba", "artista": "Alguien",
    }
    info = {
        "formats": [{
            "acodec": "mp4a.40.2", "ext": "m4a", "abr": 128,
            "url": "https://rr1---sn.googlevideo.com/videoplayback?expire=9999999999",
        }],
        "http_headers": {},
    }
    casa = {"ok": True, "tipo": "remoto",
            "url": "http://100.0.0.1:8787/audio?url=x", "mime": "audio/mp4"}
    fuentes._CACHE_RESOLUCION.clear()
    fuentes._fallos_youtube.clear()
    fuentes._estrangulado_hasta = 0.0
    with mock.patch.object(fuentes, "_cargar_ytdlp", return_value=object()), \
         mock.patch.object(fuentes, "_extraer_youtube", return_value=info), \
         mock.patch.object(fuentes, "_medir_velocidad", return_value=0.0), \
         mock.patch.object(fuentes, "CASA_DISPONIBLE",
                           return_value=casa) as preguntar:
        r = fuentes.resolver(ficha)
    assert r == casa
    preguntar.assert_called_once()


def test_proxy_403_re_resuelve_por_casa_primero():
    """22/12/2026 BODYPAINTING: dirección guardada caducada, proxy 403.

    La re-resolución debe llamar a la casa (Pi) PRIMERO y servir su /audio,
    nunca re-resolver solo en local (daba otra dirección muerta en bucle).
    """
    import servidor

    ficha = {"id": "m_bodypainting", "fuente": "youtube",
             "referencia": "xyz", "titulo": "BODYPAINTING"}
    vieja = "https://rr3---sn.googlevideo.com/videoplayback?expire=1"
    casa = {"ok": True, "tipo": "remoto", "via_casa": True,
            "url": "http://100.108.175.104:8787/audio?url=https%3A%2F%2Fgv",
            "mime": "audio/mp4"}
    with mock.patch.object(fuentes, "CASA_DISPONIBLE",
                           return_value=casa) as preguntar, \
         mock.patch.object(fuentes, "resolver") as resolver_local:
        r = servidor._re_resolver_tras_403(ficha, vieja)
    assert r == casa
    preguntar.assert_called_once_with(ficha)
    resolver_local.assert_not_called()


def test_proxy_403_sin_casa_cadena_completa_nunca_sin_casa():
    import servidor

    ficha = {"id": "m_x", "fuente": "youtube", "referencia": "xyz"}
    vieja = "https://rr3---sn.googlevideo.com/videoplayback?expire=1"
    respaldo = {"ok": True, "url": "https://sc.example/audio.mp3"}
    with mock.patch.object(fuentes, "CASA_DISPONIBLE", return_value=None), \
         mock.patch.object(fuentes, "resolver",
                           return_value=respaldo) as resolver:
        r = servidor._re_resolver_tras_403(ficha, vieja)
    assert r == respaldo
    resolver.assert_called_once_with(ficha)  # sin sin_casa=True
