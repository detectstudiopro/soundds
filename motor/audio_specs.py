"""Especificaciones reales de un fichero de audio (bits y frecuencia).

Para poder decir «Hi-Res» hay que SABERLO, no suponerlo: la única fuente
honesta es la cabecera del fichero. Este módulo la lee tal cual, sin
descargar ni decodificar nada (solo los primeros bytes), y sin depender de
ffmpeg.

Devuelve None en dos casos, que son la mayoría y están bien así:

  · el fichero no existe o no se puede leer;
  · el formato no guarda bits/frecuencia que podamos leer (mp3, ogg, opus,
    webm, m4a…): todo eso es audio CON PÉRDIDA, así que NUNCA es Hi-Res y no
    se inventa ningún número.

Formatos leídos: WAV (RIFF/WAVE), AIFF y FLAC.

Uso:

    >>> specs("/ruta/cancion.wav")
    {'bits': 24, 'hertz': 96000, 'perdida': False}

    >>> specs("/ruta/cancion.mp3") is None
    True
"""

import os
import struct


def _leer(ruta, n):
    """Los primeros n bytes del fichero, o None si no se puede."""
    try:
        with open(ruta, "rb") as f:
            return f.read(n)
    except Exception:
        return None


def _wav(datos):
    """RIFF/WAVE: los bloques 'fmt ' y 'data' mandan sobre todo lo demás."""
    if len(datos) < 12 or datos[0:4] != b"RIFF" or datos[8:12] != b"WAVE":
        return None
    pos = 12
    while pos + 8 <= len(datos):
        bloque = datos[pos : pos + 4]
        tam = struct.unpack("<I", datos[pos + 4 : pos + 8])[0]
        cuerpo = datos[pos + 8 : pos + 8 + tam]
        if bloque == b"fmt " and len(cuerpo) >= 16:
            # 1 = PCM (entero, lo que guarda WAV/AIFF); 3 = float, también sin
            # pérdida. Los demás (7 = A-law, 6 = a-law… ) son raros y no se
            # tocan: mejor no decir nada que decir algo dudoso.
            etiqueta = struct.unpack("<H", cuerpo[0:2])[0]
            hertz = struct.unpack("<I", cuerpo[4:8])[0]
            bits = struct.unpack("<H", cuerpo[14:16])[0]
            if etiqueta in (0xFFFE,) and len(cuerpo) >= 26:
                # WAVE_FORMAT_EXTENSIBLE: el formato real va en la extensión
                etiqueta = struct.unpack("<H", cuerpo[24:26])[0]
            if etiqueta not in (1, 3):
                return None
            if bits <= 0 or hertz <= 0:
                return None
            return {"bits": bits, "hertz": hertz, "perdida": False}
        if bloque == b"fmt " or tam <= 0:
            pos += 8 + tam + (tam & 1)  # los bloques se alinean a par
        else:
            pos += 8 + tam + (tam & 1)
    return None


def _aiff(datos):
    """AIFF: 'COMM' trae canales, bits y la frecuencia en 80 bits (extendido)."""
    if len(datos) < 12 or datos[0:4] != b"FORM" or datos[8:12] != b"AIFF":
        return None
    pos = 12
    while pos + 8 <= len(datos):
        bloque = datos[pos : pos + 4]
        tam = struct.unpack(">I", datos[pos + 4 : pos + 8])[0]
        cuerpo = datos[pos + 8 : pos + 8 + tam]
        if bloque == b"COMM" and len(cuerpo) >= 18:
            bits = struct.unpack(">H", cuerpo[6:8])[0]
            # La frecuencia es un float de 80 bits: se lee su mantisa y su
            # exponente, que es todo lo que hace falta para un número entero.
            exponente = struct.unpack(">H", cuerpo[8:10])[0] & 0x7FFF
            mantisa = struct.unpack(">Q", cuerpo[10:18])[0]
            if exponente == 0 or exponente >= 0x7FFF or not mantisa:
                return None
            hertz = int(round(mantisa * (2.0 ** (exponente - 16383 - 63))))
            if bits <= 0 or hertz <= 0:
                return None
            return {"bits": bits, "hertz": hertz, "perdida": False}
        pos += 8 + tam + (tam & 1)
    return None


def _flac(datos):
    """FLAC: el bloque STREAMINFO (el primero tras 'fLaC')."""
    if len(datos) < 8 or datos[0:4] != b"fLaC":
        return None
    tam = ((datos[4] & 0x0F) << 16) | (datos[5] << 8) | datos[6]
    if datos[7] != 0 or len(datos) < 18:  # tipo 0 = STREAMINFO
        return None
    cuerpo = datos[8 : 8 + tam]
    # 16 bits de frecuencia + 8 de canales + 24 de muestras (en total 48),
    # y al final 5 bits de bits por muestra.
    bits_total = (
        (cuerpo[10] << 32)
        | (cuerpo[11] << 24)
        | (cuerpo[12] << 16)
        | (cuerpo[13] << 8)
        | cuerpo[14]
    )
    hertz = (bits_total >> 20) & 0xFFFFF
    bits_final = bits_total & 0x1F
    bits = bits_final + 1  # FLAC guarda «bits por muestra» - 1
    if bits <= 0 or hertz <= 0:
        return None
    return {"bits": bits, "hertz": hertz, "perdida": False}


def specs(ruta):
    """Las especificaciones reales del fichero, o None si no se saben.

    Nunca decora ni completa: si la cabecera no lo dice, aquí no se dice.
    """
    if not ruta or not os.path.isfile(ruta):
        return None
    # 4 KB bastan para todas estas cabeceras (la mayor, la de AIFF, ocenta
    # menos de 100 bytes).
    datos = _leer(ruta, 4096)
    if not datos:
        return None
    if datos[0:4] == b"RIFF":
        return _wav(datos)
    if datos[0:4] == b"FORM":
        return _aiff(datos)
    if datos[0:4] == b"fLaC":
        return _flac(datos)
    return None


def es_hires(specs_o_nada):
    """¿Se puede poner el sello «Hi-Res»? Solo con datos que lo sostengan.

    La regla, la de siempre (la de la JEITA/JAS): por encima de CD, o sea más
    de 16 bits o más de 44 100 Hz. Un mp3 de 320 kbps suena muy bien pero NO
    es Hi-Res: es con pérdida, y aquí nunca se le pone el sello.
    """
    s = specs_o_nada or {}
    bits = s.get("bits") or 0
    hertz = s.get("hertz") or 0
    if s.get("perdida"):
        return False
    return bits > 16 or hertz > 44100
