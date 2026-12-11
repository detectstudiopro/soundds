"""Pruebas del SELLO «Hi-Res» (2.2.31).

La etiqueta solo puede salir de un DATO real: los bits y la frecuencia que
dice la cabecera del fichero. Estas pruebas comprueban las tres cosas que
tienen que cumplirse:

  1. el lector de cabeceras acierta con WAV/AIFF reales (y con la frecuencia
     en 80 bits de AIFF, que es la trampa);
  2. NUNCA se le pone el sello a lo que no lo es: mp3, m4a, opus… y tampoco a
     un 16 bits/44 100 Hz, que es CD y no es Hi-Res;
  3. el servidor sabe de dónde sale el fichero de una canción de casa.

Los wav/aiff de prueba se construyen AQUÍ (cabeceras válidas, datos al final):
el lector solo mira la cabecera, así que la prueba es honesta y no depende de
ffmpeg. La comprobación contra ficheros reales hechos con afconvert está en
docs/PROBLEMAS-Y-SOLUCIONES.md (incidencia 63).
"""

import os
import struct
import sys
import wave

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from motor import audio_specs  # noqa: E402


def _wav(ruta, hertz, bits, canales=1):
    w = wave.open(ruta, "wb")
    w.setnchannels(canales)
    w.setsampwidth(bits // 8)
    w.setframerate(hertz)
    w.writeframes(b"\x00" * 64)
    w.close()
    return ruta


def _ext80(v):
    m, e = int(v), 16383 + 63
    while m and not (m >> 63):
        m <<= 1
        e -= 1
    return struct.pack(">HQ", e, m)


def _aiff(ruta, hertz, bits):
    datos = b"\x00" * 64
    comm = (
        struct.pack(">H", 1)
        + struct.pack(">I", 64)
        + struct.pack(">H", bits)
        + _ext80(float(hertz))
    )
    ssnd = struct.pack(">I", 0) + struct.pack(">I", 0) + datos
    cuerpo = (
        b"COMM"
        + struct.pack(">I", len(comm))
        + comm
        + b"SSND"
        + struct.pack(">I", len(ssnd))
        + ssnd
    )
    with open(ruta, "wb") as f:
        f.write(b"FORM" + struct.pack(">I", len(cuerpo) + 4) + b"AIFF" + cuerpo)
    return ruta


def test_lee_wav_24_96(tmp_path):
    s = audio_specs.specs(_wav(str(tmp_path / "a.wav"), 96000, 24))
    assert s == {"bits": 24, "hertz": 96000, "perdida": False}
    assert audio_specs.es_hires(s) is True


def test_lee_wav_16_441_no_es_hires(tmp_path):
    """16 bits y 44 100 Hz es un CD: no lleva el sello."""
    s = audio_specs.specs(_wav(str(tmp_path / "cd.wav"), 44100, 16))
    assert s["bits"] == 16 and s["hertz"] == 44100
    assert audio_specs.es_hires(s) is False


def test_lee_aiff_con_frecuencia_de_80_bits(tmp_path):
    """La frecuencia de AIFF es un float de 80 bits: ahí es donde se falla."""
    s = audio_specs.specs(_aiff(str(tmp_path / "a.aiff"), 88200, 24))
    assert s == {"bits": 24, "hertz": 88200, "perdida": False}
    assert audio_specs.es_hires(s) is True


def test_frecuencia_sola_tambien_cuenta(tmp_path):
    """48 kHz con 16 bits: más de 44 100 Hz, así que sí (regla JEITA/JAS)."""
    s = audio_specs.specs(_wav(str(tmp_path / "48.wav"), 48000, 16))
    assert s["hertz"] == 48000
    assert audio_specs.es_hires(s) is True


def test_mp3_no_da_numeros(tmp_path):
    """Con pérdida no se leen bits: no se inventa ninguno para etiquetar."""
    p = tmp_path / "cancion.mp3"
    p.write_bytes(b"ID3\x03\x00\x00\x00\x00\x00\x00" + b"\xff\xfb" + b"\x00" * 64)
    assert audio_specs.specs(str(p)) is None
    assert audio_specs.es_hires(None) is False


def test_fichero_que_no_existe(tmp_path):
    assert audio_specs.specs(str(tmp_path / "nada.wav")) is None
    assert audio_specs.es_hires({}) is False


def test_cabecera_rota_no_revienta(tmp_path):
    p = tmp_path / "roto.wav"
    p.write_bytes(b"RIFF\x00\x00\x00\x00WAVEjunk")
    assert audio_specs.specs(str(p)) is None


def test_servidor_sabe_donde_esta_el_fichero(tmp_path):
    """La ruta de casa se monta IGUAL que en el cliente (urlAudio)."""
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
    import servidor as S

    assert S.ruta_audio_local("") == ""
    assert S.ruta_audio_local("musica/prueba-analisis.wav") == os.path.join(
        S.DATOS, "musica", "prueba-analisis.wav"
    )
    assert S.ruta_audio_local("tema1.mp3") == os.path.join(S.BASE, "tema1.mp3")
    # un mp3 no da bits: la canción se queda sin etiqueta, que es lo honesto
    assert S.calidad_de_archivo("tema1.mp3") == (None, None)


def test_biblioteca_lleva_los_datos():
    """El sello se pinta donde se ve: calidadSello() con datos de verdad."""
    app = os.path.join(os.path.dirname(__file__), "..", "js", "app.js")
    t = open(app, encoding="utf-8").read()
    assert "function calidadSello(c) {" in t
    assert "if (bits > 16 || hertz > 44100) {" in t
    # y se pinta en la cabecera de la escucha, no se calcula para nada
    assert "calidadPintar(c);" in t
    # el HTML tiene dónde ponerlo
    html = open(
        os.path.join(os.path.dirname(__file__), "..", "index.html"), encoding="utf-8"
    ).read()
    assert 'id="esc-hires"' in html
