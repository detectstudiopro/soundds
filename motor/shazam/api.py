"""Shazam sin pydub: se le pasa el audio en WAV de 16 bits.

El api.py original de ShazamAPI usa pydub para leer mp3, y pydub arrastra
ffmpeg. SoundDS no lo necesita: el audio llega del navegador ya como WAV.

Se mantiene EL MISMO protocolo (misma URL, mismas cabeceras, mismo cálculo de
samplems): lo único que cambia es de dónde sale el audio.
"""
import struct
import time
import uuid
from io import BytesIO
from wave import open as wave_open

import requests

from .algorithm import SignatureGenerator

URL_TEMPLATE = (
    "https://amp.shazam.com/discovery/v5/{lang}/{region}/{lang}/-/web/-/20/-/-/-/"
    "-/-/2/-/-/ip"
)

CABECERAS = {
    "content-type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/126.0 Safari/537.36",
    "x-shazam-appversion": "20.0.0",
    "x-shazam-platform": "WEB",
    "x-shazam-locale": "es-MX",
    "x-shazam-timezone": "America/Mexico_City",
}


class Shazam:
    """Reconoce una canción entre las del catálogo de Shazam."""

    def __init__(self, lang="es", region="MX", timezone="America/Mexico_City"):
        self.lang = lang
        self.region = region
        self.timezone = timezone

    def reconocer(self, wav_bytes, timeout=25):
        """Devuelve el JSON de Shazam tal cual, o None si no se puede."""
        muestras, tasa = self._wav_a_muestras(wav_bytes)
        gen = SignatureGenerator()
        gen.feed_input(muestras)
        firma = None
        for f in gen:
            firma = f
            break                       # con la primera firma basta
        if firma is None:
            return None
        datos = {
            "timezone": self.timezone,
            "signature": {
                "uri": firma.encode_to_uri(),
                "samplems": int(firma.number_samples / firma.sample_rate_hz * 1000),
            },
            "timestamp": int(time.time() * 1000),
            "context": {},
            "geolocation": {},
        }
        url = URL_TEMPLATE.format(lang=self.lang, region=self.region)
        r = requests.post(url, json=datos, headers=dict(CABECERAS), timeout=timeout)
        try:
            return r.json()
        except Exception:
            return None

    @staticmethod
    def _wav_a_muestras(wav_bytes):
        """WAV -> (muestras normalizadas a 44100 Hz, tasa).

        El algoritmo espera 44100 Hz y un canal. El remuestreo es lineal:
        para identificar sobra, no es para escuchar."""
        with wave_open(BytesIO(wav_bytes), "rb") as w:
            canales = w.getnchannels()
            tasa = w.getframerate()
            ancho = w.getsampwidth()
            crudo = w.readframes(w.getnframes())
        if ancho != 2:
            raise ValueError("se espera PCM de 16 bits")
        valores = list(struct.unpack("<%dh" % (len(crudo) // 2), crudo))
        if canales > 1:
            valores = valores[::canales]           # se queda con un canal
        if tasa != 44100:
            paso = tasa / 44100.0
            valores = [valores[int(i * paso)]
                       for i in range(int(len(valores) / paso))]
        return valores, 44100