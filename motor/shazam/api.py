"""Shazam sin pydub: se le pasa el audio en WAV de 16 bits.

Adaptación de ShazamAPI (MIT, https://github.com/Numenorean/ShazamAPI). El
original usa pydub para leer mp3, y pydub arrastra ffmpeg: aquí el audio llega
del navegador ya como WAV.

Se mantiene EL MISMO protocolo que el original (misma dirección, mismas
cabeceras, mismos parámetros) porque es lo que responde el catálogo de Shazam.
"""
import struct
import time
import uuid
from io import BytesIO
from wave import open as wave_open

try:
    import requests
except ImportError:                       # sin requests no se puede preguntar
    requests = None                       # a Shazam, pero nada más se rompe

URL_TEMPLATE = (
    "https://amp.shazam.com/discovery/v5"
    + "/{lang}/{region}/iphone/-/tag/{uuid_a}/{uuid_b}"
)

CABECERAS = {
    "X-Shazam-Platform": "IPHONE",
    "X-Shazam-AppVersion": "14.1.0",
    "Accept": "*/*",
    "Accept-Encoding": "gzip, deflate",
    "User-Agent": "Shazam/3685 CFNetwork/1197 Darwin/20.0.0",
}

PARAMS = {
    "sync": "true",
    "webv3": "true",
    "sampling": "true",
    "connected": "",
    "shazamapiversion": "v3",
    "sharehub": "true",
    "hubv5minorversion": "v5.1",
    "hidelb": "true",
    "video": "v3",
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
        if not muestras:
            return None
        from .algorithm import SignatureGenerator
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
        url = URL_TEMPLATE.format(lang=self.lang, region=self.region,
                                  uuid_a=str(uuid.uuid4()).upper(),
                                  uuid_b=str(uuid.uuid4()).upper())
        if requests is None:
            # Sin la librería no se puede preguntar a Shazam. Quien llama ya
            # está dentro de un try/except: esto se convierte en «no lo
            # conozco», nunca en el servidor caído.
            raise ImportError("falta 'requests': no se puede reconocer por Shazam")
        r = requests.post(url, params=PARAMS, json=datos,
                          headers=dict(CABECERAS), timeout=timeout)
        try:
            return r.json()
        except Exception:
            return None

    # A lo que trabaja el algoritmo de Shazam: 16000 Hz, un canal, 16 bits.
    TASA_ALGORITMO = 16000

    @staticmethod
    def _wav_a_muestras(wav_bytes):
        """WAV -> (muestras normalizadas a 16000 Hz, tasa).

        El algoritmo espera 16000 Hz y un canal. (Con 44100 la firma salía con
        los tiempos 2,7 veces mayores y Shazam no reconocía NADA.)"""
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
        if tasa != Shazam.TASA_ALGORITMO:
            paso = tasa / Shazam.TASA_ALGORITMO
            valores = [valores[int(i * paso)]
                       for i in range(int(len(valores) / paso))]
        return valores, Shazam.TASA_ALGORITMO