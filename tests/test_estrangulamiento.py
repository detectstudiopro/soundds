"""Estrangulamiento de la IP de la VPS (Albert, 23/12/2026).

Diagnóstico medido: con la IP estrangulada, cada canción probaba los 6
clientes de YouTube en secuencia (13-29 s) antes de caer a la Pi, y la
memoria exigía 3 fallos y duraba 5 min, así que se repagaba enseguida.

Ahora: al primer señal CLARO (403, 429, formato no disponible del
cliente bueno, velocidad estrangulada) se prueban solo las reservas
ios_producer → visionos → web_embedded (26/12/2026, estudio OpenTubeX)
y, si ninguna suena, se corta a la Pi y la IP queda marcada 30 minutos.
Dentro de la ventana no se vuelve a yt-dlp; pasados los 30 min una
canción reintenta. En sano no se paga ninguna reserva.

Uso: python3 tests/test_estrangulamiento.py
"""
import os, sys, time, unittest
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
os.environ.setdefault("SOUNDDS_DATOS", os.path.join(BASE, "tests", "tmp-estrang-datos"))
from motor import fuentes  # noqa: E402

INFO_OK = {"formats": [{"acodec": "mp4a.40.2", "ext": "m4a", "abr": 128,
    "url": "https://rr1---sn.googlevideo.com/videoplayback?expire=9999999999"}],
    "http_headers": {}}

class Pruebas(unittest.TestCase):
    def setUp(self):
        fuentes._fallos_youtube.clear(); fuentes._estrangulado_hasta = 0.0
        fuentes._CACHE_RESOLUCION.clear()
        fuentes._ultimo_cliente_bueno = 'sin-probar'
        self.intentos = {"yt": 0, "respaldo": 0}
        self.viejos = (fuentes._extraer_youtube, fuentes._cargar_ytdlp,
                       fuentes._cadena_de_respaldo, fuentes._medir_velocidad)
        fuentes._cargar_ytdlp = lambda: object()
        fuentes._medir_velocidad = lambda url, cab=None: 5000.0
        def respaldo(ficha):
            self.intentos["respaldo"] += 1
            return {"ok": True, "tipo": "remoto", "url": "https://ejemplo.test/a.mp3"}
        fuentes._cadena_de_respaldo = respaldo
    def tearDown(self):
        (fuentes._extraer_youtube, fuentes._cargar_ytdlp,
         fuentes._cadena_de_respaldo, fuentes._medir_velocidad) = self.viejos
        fuentes._fallos_youtube.clear(); fuentes._estrangulado_hasta = 0.0
        fuentes._CACHE_RESOLUCION.clear()
    def _resolver(self, ref="abc123"):
        return fuentes._resolver_sin_cache({"fuente": "youtube", "referencia": ref,
            "id_externo": ref, "titulo": "Prueba", "artista": "Alfa"})

    def test_formato_no_disponible_corta_al_primer_cliente_y_marca_30min(self):
        def extraer(yt, ref, cliente):
            self.intentos["yt"] += 1
            return {"_error": "ERROR: [youtube] abc: Requested format is not available"}
        fuentes._extraer_youtube = extraer
        r = self._resolver()
        self.assertTrue(r.get("ok"))
        self.assertEqual(self.intentos["yt"], 4, "cliente bueno + 3 reservas")
        self.assertTrue(fuentes.youtube_estrangulado())
        self.assertGreater(fuentes._estrangulado_hasta - time.time(), 1700)
        # dentro de la ventana: ni yt-dlp, directo al respaldo
        r = self._resolver("otra")
        self.assertTrue(r.get("ok"))
        self.assertEqual(self.intentos["yt"], 4)

    def test_403_al_medir_corta_y_marca(self):
        fuentes._extraer_youtube = lambda yt, ref, c: (self.intentos.__setitem__("yt", self.intentos["yt"]+1), INFO_OK)[1]
        fuentes._medir_velocidad = lambda url, cab=None: 0.0
        r = self._resolver()
        self.assertTrue(r.get("ok"))
        self.assertEqual(self.intentos["yt"], 4)
        self.assertTrue(fuentes.youtube_estrangulado())

    def test_ios_producer_rescata_antes_de_la_pi(self):
        # Medido 24/12/2026: android_vr 403 al medir, ios_producer suena.
        def extraer(yt, ref, cliente):
            self.intentos["yt"] += 1
            return INFO_OK
        fuentes._extraer_youtube = extraer
        velocidades = iter([0.0, 500.0])
        fuentes._medir_velocidad = lambda url, cab=None: next(velocidades)
        r = self._resolver()
        self.assertTrue(r.get("ok"))
        self.assertEqual(self.intentos["yt"], 2)
        self.assertEqual(self.intentos["respaldo"], 0, "sin tocar la Pi")
        self.assertFalse(fuentes.youtube_estrangulado())

    def test_velocidad_estrangulada_del_cliente_bueno_corta(self):
        fuentes._extraer_youtube = lambda yt, ref, c: (self.intentos.__setitem__("yt", self.intentos["yt"]+1), INFO_OK)[1]
        fuentes._medir_velocidad = lambda url, cab=None: 32.0
        r = self._resolver()
        self.assertTrue(r.get("ok"))
        self.assertEqual(self.intentos["yt"], 4)
        self.assertTrue(fuentes.youtube_estrangulado())

    def test_visionos_rescata_tras_ios_producer(self):
        # 26/12/2026: android_vr e ios_producer 403 al medir, visionos
        # suena (206 medido) y no se toca ni web_embedded ni la Pi.
        orden = []
        def extraer(yt, ref, cliente):
            orden.append(cliente); self.intentos["yt"] += 1
            return INFO_OK
        fuentes._extraer_youtube = extraer
        velocidades = iter([0.0, 0.0, 500.0])
        fuentes._medir_velocidad = lambda url, cab=None: next(velocidades)
        r = self._resolver()
        self.assertTrue(r.get("ok"))
        self.assertEqual(orden, ["android_vr", "ios_producer", "visionos"])
        self.assertEqual(self.intentos["respaldo"], 0, "sin tocar la Pi")
        self.assertFalse(fuentes.youtube_estrangulado())

    def test_web_embedded_ultima_reserva_antes_de_la_pi(self):
        # 429 en los tres primeros: web_embedded es el último cliente
        # antes de la Pi y rescata sin tocarla.
        orden = []
        def extraer(yt, ref, cliente):
            orden.append(cliente); self.intentos["yt"] += 1
            if cliente == "web_embedded":
                return INFO_OK
            return {"_error": "ERROR: [youtube] abc: HTTP Error 429: Too Many Requests"}
        fuentes._extraer_youtube = extraer
        r = self._resolver()
        self.assertTrue(r.get("ok"))
        self.assertEqual(orden, ["android_vr", "ios_producer", "visionos",
                                 "web_embedded"])
        self.assertEqual(self.intentos["respaldo"], 0, "sin tocar la Pi")
        self.assertFalse(fuentes.youtube_estrangulado())

    def test_en_sano_no_se_paga_ninguna_reserva(self):
        orden = []
        def extraer(yt, ref, cliente):
            orden.append(cliente); self.intentos["yt"] += 1
            return INFO_OK
        fuentes._extraer_youtube = extraer
        r = self._resolver()
        self.assertTrue(r.get("ok"))
        self.assertEqual(orden, ["android_vr"], "play->sonido sin reservas")

    def test_video_privado_no_marca_estrangulamiento(self):
        def extraer(yt, ref, cliente):
            self.intentos["yt"] += 1
            return {"_error": "ERROR: [youtube] abc: Private video"}
        fuentes._extraer_youtube = extraer
        self._resolver()
        self.assertFalse(fuentes.youtube_estrangulado())

    def test_exito_limpia_la_marca(self):
        fuentes._estrangulado_hasta = time.time() - 1  # ventana caducada
        fuentes._extraer_youtube = lambda yt, ref, c: INFO_OK
        r = self._resolver()
        self.assertTrue(r.get("ok"))
        self.assertFalse(fuentes.youtube_estrangulado())

    def test_cache_larga_mientras_la_direccion_viva(self):
        ficha = {"id": "m1", "fuente": "youtube", "referencia": "abc123",
                 "titulo": "Prueba", "artista": "Alfa"}
        fuentes._extraer_youtube = lambda yt, ref, c: (self.intentos.__setitem__("yt", self.intentos["yt"]+1), INFO_OK)[1]
        r1 = fuentes.resolver(ficha)
        # envejecer la caché 2 horas: antes (20 min) se resolvía otra vez
        clave = list(fuentes._CACHE_RESOLUCION)[0]
        t0, res, f = fuentes._CACHE_RESOLUCION[clave]
        fuentes._CACHE_RESOLUCION[clave] = (t0 - 2*3600, res, f)
        r2 = fuentes.resolver(ficha)
        self.assertEqual(r1, r2)
        self.assertEqual(self.intentos["yt"], 1, "caché de 2 h sin tocar la Pi")

    def test_dedupe_en_vuelo(self):
        import threading
        llamadas = {"n": 0}
        def lento(ficha, sin_casa=False):
            llamadas["n"] += 1
            time.sleep(0.3)
            return {"ok": True, "url": "https://ejemplo.test/a.mp3"}
        viejo = fuentes._resolver_sin_cache
        fuentes._resolver_sin_cache = lento
        try:
            ficha = {"id": "m9", "fuente": "youtube", "referencia": "xyz"}
            hilos = [threading.Thread(target=fuentes.resolver, args=(ficha,))
                     for _ in range(10)]
            [h.start() for h in hilos]; [h.join() for h in hilos]
        finally:
            fuentes._resolver_sin_cache = viejo
        self.assertEqual(llamadas["n"], 1, "10 a la vez = 1 resolución")

if __name__ == "__main__":
    unittest.main(verbosity=2)
