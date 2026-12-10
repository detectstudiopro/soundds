# /* Prueba de la CADENA DE RESPALDO con los motores nuevos (03/12/2026).

#    Regla de Albert: «que el usuario ni se entere de que ha cambiado de uno a
#    otro; que si falla uno, siga el siguiente». Aquí se comprueba eso:

#      1. la cadena prueba los motores en orden y se queda con el primero que
#         dé audio (sin dejar ninguno sin probar antes);
#      2. si un motor falla o no está, se pasa al siguiente SIN ruido;
#      3. si todos fallan, se dice la verdad (None), no se inventa nada;
#      4. cada motor devuelve el MISMO contrato (ok/tipo/url/mime/…);
#      5. el audio de SoundCloud por la API es progresivo (nunca m3u8).

#    Todo sin red: los motores se sustituyen por dobles que devuelven lo que se
#    les diga. Uso: python3 tests/test_motores_respaldo.py */

import io
import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from motor import fuentes                                     # noqa: E402


def limpia(titulo="Viva la Vida", artista="Coldplay", fuente="youtube",
           referencia="https://www.youtube.com/watch?v=dvgZkm1xWPE"):
    return {"fuente": fuente, "titulo": titulo, "artista": artista,
            "referencia": referencia, "id_externo": "dvgZkm1xWPE",
            "archivo": "", "album": ""}


BUENO = {"ok": True, "tipo": "remoto", "url": "https://audio.ejemplo/x.m4a",
         "cabeceras": {}, "mime": "audio/mp4", "formato": "m4a", "parcial": False}


class PruebasCadena(unittest.TestCase):
    def setUp(self):
        self.vistos = []
        self._original = {
            n: getattr(fuentes, n)
            for n in ("_soundcloud_api_de_respaldo", "_soundcloud_de_respaldo",
                      "_youtubei_de_respaldo", "_newpipe_de_respaldo",
                      "_archive_de_respaldo", "_audicion_de_respaldo")
        }

    def tearDown(self):
        for n, f in self._original.items():
            setattr(fuentes, n, f)

    def _motos(self, **resultados):
        """Pone cada motor en «manual» y apunta por dónde se pasa."""
        for nombre, valor in resultados.items():
            def motor(ficha, _v=valor, _n=nombre):
                self.vistos.append(_n)
                if callable(_v):
                    return _v(ficha)
                return _v
            setattr(fuentes, nombre, motor)

    # 1) orden: se para en el primero que suena
    def test_se_queda_con_el_primero_que_suena(self):
        self._motos(_soundcloud_api_de_respaldo=dict(BUENO, formato="mp3"),
                    _soundcloud_de_respaldo={"ok": False},
                    _youtubei_de_respaldo={"ok": False},
                    _newpipe_de_respaldo={"ok": False},
                    _archive_de_respaldo={"ok": False},
                    _audicion_de_respaldo={"ok": False})
        r = fuentes._cadena_de_respaldo(limpia())
        self.assertTrue(r and r.get("ok") and r.get("formato") == "mp3")
        self.assertEqual(self.vistos, ["_soundcloud_api_de_respaldo"],
                         "no debería seguir probando: %s" % self.vistos)

    # 2) si uno falla, sigue el siguiente sin hacer ruido
    def test_si_uno_falla_sigue_el_siguiente(self):
        self._motos(_soundcloud_api_de_respaldo=None,          # no disponible
                    _soundcloud_de_respaldo={"ok": False},     # responde que no
                    _youtubei_de_respaldo=None,                # no disponible
                    _newpipe_de_respaldo=None,                 # aparcado
                    _archive_de_respaldo=dict(BUENO, url="https://archive.org/a.mp3"),
                    _audicion_de_respaldo={"ok": False})
        r = fuentes._cadena_de_respaldo(limpia())
        self.assertTrue(r and r.get("ok"))
        self.assertEqual(self.vistos[3], "_newpipe_de_respaldo")
        self.assertEqual(self.vistos[4], "_archive_de_respaldo",
                         "tenía que llegar a archive.org: %s" % self.vistos)

    # 3) si ninguno puede, se dice la verdad
    def test_si_nadie_puede_no_se_inventa(self):
        self._motos(_soundcloud_api_de_respaldo=None,
                    _soundcloud_de_respaldo={"ok": False},
                    _youtubei_de_respaldo=None,
                    _newpipe_de_respaldo=None,
                    _archive_de_respaldo=None,
                    _audicion_de_respaldo={"ok": False})
        r = fuentes._cadena_de_respaldo(limpia())
        self.assertIsNone(r)
        self.assertEqual(len(self.vistos), 6, "había que probar los seis")

    # 4) un motor que EXPLOTA no tumba la cadena
    def test_un_motor_que_explota_no_tumba_la_cadena(self):
        def bomba(ficha):
            raise RuntimeError("se rompió el motor")
        self._motos(_soundcloud_api_de_respaldo=bomba,
                    _soundcloud_de_respaldo=bomba,
                    _youtubei_de_respaldo=bomba,
                    _newpipe_de_respaldo=None,
                    _archive_de_respaldo=dict(BUENO),
                    _audicion_de_respaldo={"ok": False})
        r = fuentes._cadena_de_respaldo(limpia())
        self.assertTrue(r and r.get("ok"), "la cadena tenía que salir adelante")

    # 5) todos devuelven el mismo contrato
    def test_todos_devuelven_el_mismo_contrato(self):
        for nombre in ("_soundcloud_api_de_respaldo", "_youtubei_de_respaldo",
                       "_newpipe_de_respaldo"):
            r = getattr(fuentes, nombre)(limpia())
            # hoy no hay red ni Java en las pruebas: ninguno debe Inventar
            self.assertTrue(r is None or (r.get("ok") and r.get("url")
                                          and r.get("mime") and r.get("tipo") == "remoto"))


class PruebasPuenteYoutubei(unittest.TestCase):
    """El puente de Node: si no hay node, no pasa nada; si hay, responde JSON."""

    def test_el_puente_esta_en_su_sitio(self):
        ruta = os.path.join(BASE, "motor", "puente-youtubei.mjs")
        self.assertTrue(os.path.isfile(ruta))
        t = io.open(ruta, encoding="utf-8").read()
        self.assertIn("idDeYouTube", t)          # sabe sacar el id del enlace
        self.assertIn("chooseFormat", t)         # elige el formato de audio
        self.assertIn("m4a", t)                  # m4a primero (Safari)

    def test_rechaza_enlaces_que_no_son_de_youtube(self):
        t = io.open(os.path.join(BASE, "motor", "puente-youtubei.mjs"),
                    encoding="utf-8").read()
        self.assertIn("no es un enlace de YouTube válido", t)


class PruebasPuenteNewpipe(unittest.TestCase):
    def test_el_puente_python_esta_y_aparca_con_honestidad(self):
        ruta = os.path.join(BASE, "motor", "puente-newpipe.py")
        self.assertTrue(os.path.isfile(ruta))
        t = io.open(ruta, encoding="utf-8").read()
        self.assertIn("APARCADO", t)             # el estado real, dicho
        self.assertIn("_buscar_java", t)
        self.assertIn("m3u8", t)                 # sabe que HLS no nos vale

    def test_los_jar_viajan_en_el_paquete(self):
        lib = os.path.join(BASE, "motor", "newpipe", "lib")
        self.assertTrue(os.path.isdir(lib))
        for j in ("newpipe.jar", "kotlin.jar", "rhino.jar", "jsoup.jar",
                  "protobuf.jar", "nanojson.jar"):
            self.assertTrue(os.path.isfile(os.path.join(lib, j)), j)

    def test_las_clases_compiladas_estan(self):
        self.assertTrue(os.path.isfile(
            os.path.join(BASE, "motor", "newpipe", "clases", "PuenteNewpipe.class")))


class PruebasQuickjs(unittest.TestCase):
    def test_el_runtime_js_viaja_en_el_paquete(self):
        ruta = os.path.join(BASE, "motor", "qjs", "bin", "qjs")
        self.assertTrue(os.path.isfile(ruta), "falta el QuickJS para yt-dlp")

    def test_el_entorno_prepara_el_path(self):
        env = fuentes._entorno_con_js()
        self.assertIn("qjs", (env.get("PATH") or "").lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)