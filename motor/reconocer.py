# SoundDS — RECONOCER: qué canción es esta, de verdad.
#
# A 0 € y sin clave se puede reconocer una canción entre las del catálogo de
# Shazam. No es una base de datos nuestra: es la suya, con todas las canciones
# del mundo. Este envoltorio coge el WAV que manda el navegador y devuelve una
# ficha limpia, del mismo formato que usan las demás fuentes.
#
# Honestidad sobre lo legal: hablar con el catálogo de Shazam sin clave es
# jurídicamente gris, igual que bajar audio de YouTube. Es uso familiar y
# privado, no un servicio público.
#
# Si algo falla, se devuelve None y la app lo dice: nunca se inventa una
# canción.

import logging

log = logging.getLogger("soundds.reconocer")

UMBRAL_SEGUNDOS = 6        # menos que esto no da para identificar nada


def _wav_valido(wav_bytes):
    """¿Es un WAV de 16 bits que nuestro lector entiende?"""
    return bool(wav_bytes) and wav_bytes[:4] == b"RIFF" and wav_bytes[8:12] == b"WAVE"


def segundos_del_wav(wav_bytes):
    """Cuánto dura el audio, para poder decir «eso es muy corto».

    Se leen del bloque «fmt »: canales, muestras por segundo y bits por
    muestra. Con eso, la duración es tamaño de los datos / bytes por muestra.
    (La primera versión leía el byte rate donde está la frecuencia de muestreo
    y devolvía el doble: lo cazó la prueba, no el uso.)"""
    import struct
    try:
        j = wav_bytes.find(b"fmt ")
        if j < 0:
            return 0
        canales = struct.unpack("<H", wav_bytes[j + 10:j + 12])[0]
        tasa = struct.unpack("<I", wav_bytes[j + 12:j + 16])[0]
        bits = struct.unpack("<H", wav_bytes[j + 22:j + 24])[0]
        i = wav_bytes.find(b"data")
        if i < 0:
            return 0
        (n,) = struct.unpack("<I", wav_bytes[i + 4:i + 8])
        bytes_por_muestra = canales * bits // 8
        if not tasa or not bytes_por_muestra:
            return 0
        return n / bytes_por_muestra / tasa
    except Exception:
        return 0


def reconocer_desde_wav(wav_bytes, idioma="es", region="MX"):
    """Reconoce la canción de un WAV. Devuelve una ficha o None.

    La ficha lleva lo que sirve para reproducirla después:
      titulo, artista, album, duracion, portada, fuente='shazam'."""
    if not _wav_valido(wav_bytes):
        return None
    dur = segundos_del_wav(wav_bytes)
    if dur and dur < UMBRAL_SEGUNDOS:
        log.info("audio demasiado corto para reconocer: %.1fs", dur)
        return None
    try:
        from motor.shazam import Shazam
        shazam = Shazam(lang=idioma, region=region)
        datos = shazam.reconocer(wav_bytes)
    except Exception as e:
        log.warning("Shazam no ha respondido: %s", e)
        return None
    if not datos:
        return None
    return _ficha_de_shazam(datos)


def _ficha_de_shazam(datos):
    """El JSON de Shazam -> nuestra ficha. Si no hay match, None."""
    try:
        pista = ((datos.get("track") or {}) or {})
        if not pista:
            return None
        titulo = (pista.get("title") or "").strip()
        if not titulo:
            return None
        artista = ""
        artista_obj = pista.get("subtitle") or ""
        if isinstance(artista_obj, str):
            artista = artista_obj.strip()
        # La portada: Shazam manda varias imágenes en un bloque «images».
        portada = ""
        imagenes = pista.get("images") or {}
        if isinstance(imagenes, dict):
            for clave in ("coverarthq", "coverart", "background"):
                u = (imagenes.get(clave) or "").strip()
                if u:
                    portada = u
                    break
        elif isinstance(imagenes, str) and imagenes.strip():
            portada = imagenes.strip()
        # La duración, si la dice.
        duracion = 0
        try:
            duracion = int(float(pista.get("duration") or 0))
        except Exception:
            duracion = 0
        # Los metadatos extra (álbum, año, género) si están.
        album = ""
        for seccion in ("sections",):
            for s in pista.get(seccion) or []:
                for m in s.get("metadata") or []:
                    if m.get("title") in ("Album", "Álbum") and m.get("text"):
                        album = m["text"]
        return {
            "titulo": titulo,
            "artista": artista,
            "album": album,
            "duracion": duracion,
            "portada": portada,
            "fuente": "shazam",
            "referencia": str(pista.get("key") or ""),
            "confianza": 1.0,
        }
    except Exception as e:
        log.warning("no he podido leer la respuesta de Shazam: %s", e)
        return None