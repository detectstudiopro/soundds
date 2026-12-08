# SoundDS — PUENTE CON EL ANALIZADOR DE AUDIO EN RUST.
#
# El analizador (motor/soundds-audio) es un binario pequeño y rapidísimo que
# lee PCM por la entrada estándar y escribe un JSON con el BPM y la
# tonalidad. Aquí está la parte aburrida: encontrarlo, darle el audio en el
# formato que espera y traducir su respuesta.
#
# Para qué sirve: el AutoMix (fundir una canción con la siguiente y encadenar
# las que encajan de tempo). El cálculo es bestia —espectros, envolvente de
# onsets, autocorrelación, cromas— y en Rust vuela; hacerlo en Python con
# numpy sería posible, pero esto se hace una vez por canción y se guarda.
#
# Formatos que sabe leer de entrada: WAV (con el módulo `wave` de la bib-
# liotra estándar). El audio de YouTube llega como URL y hay que descargarlo
# para analizarlo: eso ya es terreno de otro módulo, no de este.

import io
import json
import os
import struct
import subprocess

# Dónde puede estar el binario, en orden de preferencia.
RUTAS_BINARIO = [
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "soundds-audio",
        "target",
        "release",
        "soundds-audio",
    ),
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "..",
        "utilidades",
        "bin",
        "soundds-audio",
    ),
]

MUESTREO = 22050


def binario():
    """La ruta del analizador, o None si no está compilado."""
    for ruta in RUTAS_BINARIO:
        if os.path.isfile(ruta) and os.access(ruta, os.X_OK):
            return ruta
    return None


def _leer_wav(ruta):
    """WAV → PCM f32 mono little-endian, tal como lo quiere el analizador.

    Devuelve (bytes, muestreo) o (None, 0) si no se puede leer."""
    try:
        import wave
    except Exception:
        return None, 0
    try:
        with wave.open(ruta, "rb") as w:
            canales = w.getnchannels()
            ancho = w.getsampwidth()
            sr = w.getframerate()
            crudo = w.readframes(w.getnframes())
    except Exception:
        return None, 0

    if ancho == 2:
        fmt, rango = "<h", 32768.0
    elif ancho == 1:
        fmt, rango = "<B", 128.0
    elif ancho == 4:
        fmt, rango = "<i", 2147483648.0
    else:
        return None, 0

    valores = struct.unpack(
        "%s%d%s"
        % (
            "<",
            len(crudo) // ancho,
            "h" if ancho == 2 else ("B" if ancho == 1 else "i"),
        ),
        crudo,
    )
    paso = canales
    if paso > 1:  # a mono: media de los canales
        valores = [
            sum(valores[i : i + paso]) / float(paso)
            for i in range(0, len(valores), paso)
        ]
    pcm = struct.pack("<%df" % len(valores), *[v / rango for v in valores])
    return pcm, sr


def analizar_wav(ruta):
    """Analiza un fichero WAV y devuelve el dict del analizador, o None."""
    bin_ = binario()
    if not bin_:
        return None
    pcm, sr = _leer_wav(ruta)
    if not pcm:
        return None
    try:
        r = subprocess.run(
            [bin_, "--sr", str(sr or MUESTREO)],
            input=pcm,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=180,
        )
        return json.loads(r.stdout.decode("utf-8"))
    except Exception:
        return None


def analizar_pcm(pcm, sr=MUESTREO):
    """Analiza PCM f32 mono little-endian que ya se tiene en memoria."""
    bin_ = binario()
    if not bin_:
        return None
    try:
        r = subprocess.run(
            [bin_, "--sr", str(sr)],
            input=pcm,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=180,
        )
        return json.loads(r.stdout.decode("utf-8"))
    except Exception:
        return None


def tono_para_mezclar(t):
    """El tono en un número estable para comparar (0..11), o None.

    Sirve para ordenar una mezcla: las canciones que están a un semitono o a
    cinco quintas suenan bien juntas (la rueda de quintas de toda la vida)."""
    if not t:
        return None
    NOTAS = {
        "C": 0,
        "C#": 1,
        "D": 2,
        "D#": 3,
        "E": 4,
        "F": 5,
        "F#": 6,
        "G": 7,
        "G#": 8,
        "A": 9,
        "A#": 10,
        "B": 11,
    }
    return NOTAS.get(str(t).strip().upper())
