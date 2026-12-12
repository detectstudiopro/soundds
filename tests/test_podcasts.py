"""El lector de pódcasts: que lea feeds de verdad sin inventarse nada.

Se usa un feed RSS escrito a mano (en un fichero temporal), para no depender
de internet: lo que se mide es el parseo de lo que el feed DICE.

Uso: python3 tests/test_podcasts.py
"""

import os
import sys
import tempfile
import atexit
import shutil
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

os.environ.setdefault("SOUNDDS_DATOS", os.path.join(BASE, "tests", "tmp-pod-datos"))

from motor import podcasts  # noqa: E402

RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">
  <channel>
    <title>Un pódcast de prueba</title>
    <itunes:author>Alguien</itunes:author>
    <description>Descripcion con y etiquetas y espacios</description>
    <itunes:image href="https://ejemplo.test/caratula.jpg"/>
    <item>
      <title>Episodio 1: el principio</title>
      <description><p>Hola</p> a todos</description>
      <enclosure url="https://ejemplo.test/ep1.mp3" type="audio/mpeg"/>
      <itunes:duration>01:02:30</itunes:duration>
      <pubDate>Mon, 01 Dec 2026 10:00:00 +0000</pubDate>
    </item>
    <item>
      <title>Episodio 2: sin duracion</title>
      <enclosure url="https://ejemplo.test/ep2.m4a" type="audio/mp4"/>
    </item>
    <item>
      <title>Episodio sin audio</title>
    </item>
  </channel>
</rss>
"""

ATOM = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"
      xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">
  <title>Pódcast Atom</title>
  <author><name>Otra alguien</name></author>
  <link rel="alternate" href="https://ejemplo.test/"/>
  <entry>
    <title>Capítulo 1</title>
    <link rel="enclosure" type="audio/mpeg" href="https://ejemplo.test/a1.mp3"/>
    <itunes:duration>600</itunes:duration>
  </entry>
</feed>
"""


class PruebasFeed(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="soundds-pod-")
        atexit.register(shutil.rmtree, self.dir, ignore_errors=True)

    def _fichero(self, contenido, nombre="feed.xml"):
        ruta = os.path.join(self.dir, nombre)
        if isinstance(contenido, str):
            contenido = contenido.encode("utf-8")
        with open(ruta, "wb") as f:
            f.write(contenido)
        return 'file://' + ruta

    def test_lee_rss_con_sus_campos(self):
        r = podcasts.feed(self._fichero(RSS))
        self.assertTrue(r.get("ok"), r)
        p = r["podcast"]
        self.assertEqual(p["titulo"], "Un pódcast de prueba")
        self.assertEqual(p["autor"], "Alguien")
        self.assertEqual(p["portada"], "https://ejemplo.test/caratula.jpg")
        eps = r["episodios"]
        self.assertEqual(len(eps), 2, "el episodio sin audio no debería colar")
        e = eps[0]
        self.assertEqual(e["titulo"], "Episodio 1: el principio")
        self.assertEqual(e["audio"], "https://ejemplo.test/ep1.mp3")
        self.assertEqual(e["duracion"], 3750, "01:02:30 son 3750 s")
        self.assertEqual(e["descripcion"], "Hola a todos")   # etiquetas fuera
        self.assertEqual(eps[1]["duracion"], 0, "sin duración: 0, no se inventa")

    def test_lee_atom(self):
        r = podcasts.feed(self._fichero(ATOM, "atom.xml"))
        self.assertTrue(r.get("ok"), r)
        self.assertEqual(r["podcast"]["titulo"], "Pódcast Atom")
        self.assertEqual(len(r["episodios"]), 1)
        self.assertEqual(r["episodios"][0]["duracion"], 600)

    def test_direccion_no_valida_dice_por_que(self):
        r = podcasts.feed("no-es-un-enlace")
        self.assertFalse(r.get("ok"))
        self.assertTrue(r.get("error"))

    def test_feed_roto_no_revienta(self):
        r = podcasts.feed(self._fichero(b"<no xml<", "roto.xml"))
        self.assertFalse(r.get("ok"))
        self.assertIn("XML", r.get("error", ""))

    def test_duraciones_en_los_tres_formatos(self):
        self.assertEqual(podcasts._segundos("3610"), 3610)
        self.assertEqual(podcasts._segundos("01:00:10"), 3610)
        self.assertEqual(podcasts._segundos("12:05"), 725)
        self.assertEqual(podcasts._segundos("1 h 30 s"), 3630)
        self.assertEqual(podcasts._segundos(""), 0)
        self.assertEqual(podcasts._segundos("lo que sea"), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)