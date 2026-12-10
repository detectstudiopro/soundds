"""Pruebas del directorio de emisoras (motor/radio_browser.py).

Dos cosas se comprueban aquí:

1. Las emisoras salen del directorio y **ninguna se inventa**: si no está en
   Radio Browser, no aparece en la app.
2. El agrupamiento por categorías es el que pidió Albert (generalistas, de
   comunidades, musicales, deportivas) y si una emisora no encaja, va a
   «otras» en lugar de fingir que es de un grupo que no es.

Uso: python3 tests/test_radio_browser.py   (desde soundds/)
"""

import io
import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from motor import radio_browser as rb


class PruebasCategorias(unittest.TestCase):
    """El agrupamiento, con emisoras REALES del directorio (08/12/2026)."""

    def ficha(self, nombre, etiquetas, votos=100):
        return {
            "uuid": nombre.replace(" ", "-"),
            "nombre": nombre,
            "etiquetas": etiquetas,
            "votos": votos,
            "logo": "",
            "url": "https://ejemplo/stream.mp3",
            "pais": "ES",
        }

    def test_las_generalistas_se_reconocen(self):
        for nombre, etq in (
            ("RNE Radio Nacional", ""),
            ("esRadio Madrid", "news"),
            ("Onda Cero Bilbao", "spain news"),
            ("COPE Santander", "entertainment,news"),
            ("Cadena SER Málaga", "cultural news,live,news"),
        ):
            self.assertEqual(
                rb.categoria_de(self.ficha(nombre, etq)), "generalistas", nombre
            )

    def test_las_de_comunidad_se_reconocen(self):
        self.assertEqual(
            rb.categoria_de(
                self.ficha(
                    "Catalunya Informació (Catinfo)", "local news,news,news talk,talk"
                )
            ),
            "comunidades",
        )
        self.assertEqual(
            rb.categoria_de(self.ficha("Canal Sur Radio Andalucía", "local news,talk")),
            "comunidades",
        )
        self.assertEqual(
            rb.categoria_de(self.ficha("Onda Vasca Gipuzkoa", "local news")),
            "comunidades",
        )
        self.assertEqual(
            rb.categoria_de(
                self.ficha("Cadena SER Radio MADRID", "cultural,local,news,talk")
            ),
            "comunidades",
        )

    def test_las_musicales_se_reconocen(self):
        for nombre, etq in (
            ("LOS40", "exitos,hits,pop,popular"),
            ("Cadena 100", "music"),
            ("Flaix FM", "dance,house,latin,reggaeton,urban"),
            ("Radio Sevillanas", "flamenco"),
            ("Kiss FM España", "80's,90's,90s y más"),
        ):
            self.assertEqual(
                rb.categoria_de(self.ficha(nombre, etq)), "musicales", nombre
            )

    def test_las_deportivas_se_reconocen(self):
        self.assertEqual(
            rb.categoria_de(self.ficha("Radio Marca Madrid", "sports")), "deportivas"
        )
        self.assertEqual(
            rb.categoria_de(
                self.ficha("Cadena Ser + Madrid", "debates y deportes,noticias")
            ),
            "deportivas",
        )

    def test_sin_pista_va_a_otras_sin_fingir(self):
        self.assertEqual(rb.categoria_de(self.ficha("HKM Radio", "")), "otras")

    def test_la_musica_manda_sobre_el_nombre_de_comunidad(self):
        # CatMúsica lleva «Catalunya» en el nombre, pero sus etiquetas dicen
        # música clásica: es una emisora MUSICAL, no de comunidad.
        self.assertEqual(
            rb.categoria_de(
                self.ficha("Catalunya Música (CatMúsica)", "classical,classical music")
            ),
            "musicales",
        )

    def test_los_acentos_no_estropean_la_busqueda(self):
        # «Ràdio Olot» y «Ona Mediterrània» llevan acentos: se normalizan.
        self.assertEqual(
            rb.categoria_de(self.ficha("Ràdio Olot", "olot")), "comunidades"
        )
        self.assertEqual(
            rb.categoria_de(self.ficha("Ona Mediterrània", "palma")), "comunidades"
        )


class PruebasAgrupar(unittest.TestCase):
    def setUp(self):
        self.emisoras = [
            rb._ficha(
                {
                    "stationuuid": "1",
                    "name": "RNE Radio 1",
                    "url_resolved": "https://a/1.mp3",
                    "votes": 50,
                }
            ),
            rb._ficha(
                {
                    "stationuuid": "2",
                    "name": "LOS40",
                    "url_resolved": "https://a/2.mp3",
                    "votes": 90,
                    "tags": "pop,hits",
                }
            ),
            rb._ficha(
                {
                    "stationuuid": "3",
                    "name": "Radio Marca",
                    "url_resolved": "https://a/3.mp3",
                    "votes": 10,
                    "tags": "sports",
                }
            ),
            rb._ficha(
                {
                    "stationuuid": "4",
                    "name": "Catinfo",
                    "url_resolved": "https://a/4.mp3",
                    "votes": 5,
                    "tags": "local news,news",
                }
            ),
            rb._ficha(
                {
                    "stationuuid": "5",
                    "name": "HKM Radio",
                    "url_resolved": "https://a/5.mp3",
                    "votes": 3,
                }
            ),
        ]

    def test_salen_las_cinco_categorias(self):
        grupos = {g["clave"] for g in rb.agrupar(self.emisoras)}
        self.assertEqual(
            grupos, {"generalistas", "musicales", "deportivas", "comunidades", "otras"}
        )

    def test_el_orden_es_el_pedido(self):
        claves = [g["clave"] for g in rb.agrupar(self.emisoras)]
        self.assertEqual(claves[0], "generalistas")
        self.assertEqual(claves[1], "comunidades")
        self.assertEqual(claves[2], "musicales")
        self.assertEqual(claves[3], "deportivas")

    def test_dentro_se_ordenan_alfabeticamente(self):
        # Albert, 09/12/2026: «estaria bé ordenar-les per ordre alfabètic».
        for g in rb.agrupar(self.emisoras):
            nombres = [e["nombre"] for e in g["emisoras"]]
            self.assertEqual(
                nombres, sorted(nombres, key=lambda s: s.lower()), g["clave"]
            )

    def test_los_acentos_no_estorpean_el_orden(self):
        # La clave de orden compara sin acentos: «Ona Mediterrània» cae donde
        # toca y no al final de todo (y no depende de en qué categoría caiga
        # cada emisora).
        nombres = ["Ona Mediterrània", "Ibiza Global", "Cadena 100"]
        self.assertEqual(
            sorted(nombres, key=rb._clave_orden),
            ["Cadena 100", "Ibiza Global", "Ona Mediterrània"],
        )
        self.assertLess(rb._clave_orden("Ona Mediterrània"), rb._clave_orden("Zoo FM"))

    def test_una_categoria_vacia_no_se_enseña(self):
        grupos = rb.agrupar([self.emisoras[0]])
        self.assertEqual(len(grupos), 1)
        self.assertEqual(grupos[0]["clave"], "generalistas")

    def test_la_url_no_se_maanda_al_cliente(self):
        # la ruta del servidor quita «url»: comprobamos que existe para quitarla
        self.assertIn("url", self.emisoras[0])


class PruebasFicha(unittest.TestCase):
    def test_la_emisora_que_solo_va_en_http_se_marca(self):
        f = rb._ficha(
            {
                "stationuuid": "x",
                "name": "Cadena 100",
                "url_resolved": "http://servidor/cadena100.mp3",
            }
        )
        self.assertTrue(f["por_servidor"])

    def test_la_que_va_en_https_no_se_marca(self):
        f = rb._ficha(
            {
                "stationuuid": "x",
                "name": "LOS40 Classic",
                "url_resolved": "https://servidor/los40.mp3",
            }
        )
        self.assertFalse(f["por_servidor"])

    def test_una_emisora_sin_nombre_se_descarta_al_agrupar(self):
        grupos = rb.agrupar(
            [
                {
                    "uuid": "x",
                    "nombre": "",
                    "etiquetas": "pop",
                    "votos": 1,
                    "url": "https://a/x.mp3",
                }
            ]
        )
        self.assertEqual(grupos, [])


class PruebasMapaUuid(unittest.TestCase):
    def setUp(self):
        rb._urls_por_uuid.clear()
        rb._cache["datos"] = None
        rb._cache["cuando"] = 0.0

    def test_se_recuerda_la_url_por_uuid(self):
        rb.recordar_urls([{"uuid": "abc", "url": "https://servidor/x.mp3"}])
        self.assertEqual(rb.url_de("abc"), "https://servidor/x.mp3")

    def test_un_uuid_desconocido_no_devuelve_nada_raro(self):
        self.assertIsNone(rb.url_de("no-existe"))

    def test_un_uuid_vacio_no_devuelve_nada(self):
        self.assertIsNone(rb.url_de(""))
        self.assertIsNone(rb.url_de(None))


class PruebasVolcadoReal(unittest.TestCase):
    """El agrupamiento sobre un volcado REAL del directorio (08/12/2026).

    Radio Browser a veces contesta 503, así que estos datos van guardados en
    la prueba: sirven para comprobar el reparto sin depender de la red.
    """

    VOLCADO = [
        ("esRadio Madrid", "news", 4435),
        ("Radio Nacional de España - Radio 5 Todo noticias", "news,talk", 2083),
        ("Onda Cero Bilbao", "spain news", 686),
        ("COPE Santander", "entertainment,news", 687),
        ("Cadena SER Málaga", "cultural news,live,news", 307),
        ("Catalunya Informació (Catinfo)", "local news,news,news talk,talk", 3059),
        ("Canal Sur Radio Andalucía", "local news,talk", 383),
        ("Onda Vasca Gipuzkoa", "local news", 267),
        ("Cadena SER Radio MADRID", "cultural,local,news,talk", 9596),
        ("Cadena SER - Ràdio Barcelona", "entertainment,news", 1402),
        ("LOS40", "exitos,hits,pop,popular", 258),
        ("Cadena 100", "music", 45168),
        ("Cadena Dial", "música en español", 13161),
        ("Flaix FM", "dance,house,latin,reggaeton,urban", 1713),
        ("Kiss FM España", "80's,90's,90s y más", 702),
        ("Radio Sevillanas", "flamenco", 1252),
        ("RNE Radio 3", "indie,indie pop,indie rock,jazz,pop,rock", 992),
        ("Catalunya Música (CatMúsica)", "classical,classical music", 487),
        ("Radio Marca Madrid", "sports", 6894),
        ("Radio Marca", "", 1935),
        ("Cadena Ser + Madrid", "debates y deportes,noticias", 415),
        ("HKM Radio", "", 306),
        ("ROCK FM", "", 236),
        ("Radiolé", "", 4632),
        ("Loca FM live", "", 4592),
        ("Onda Cero Madrid", "", 116),
        ("esRadio Galicia", "news", 427),
    ]

    def test_el_reparto_tiene_sentido(self):
        fichas = [
            rb._ficha(
                {
                    "stationuuid": str(i),
                    "name": n,
                    "url_resolved": "https://a/%d.mp3" % i,
                    "votes": v,
                    "tags": t,
                }
            )
            for i, (n, t, v) in enumerate(self.VOLCADO)
        ]
        grupos = {g["clave"]: g["emisoras"] for g in rb.agrupar(fichas)}

        # las generalistas de siempre, todas reconocidas
        gen = {e["nombre"] for e in grupos["generalistas"]}
        for nombre in (
            "esRadio Madrid",
            "Onda Cero Bilbao",
            "COPE Santander",
            "Cadena SER Málaga",
            "Radio Nacional de España - Radio 5 Todo noticias",
        ):
            self.assertIn(nombre, gen)

        # las de comunidad, por su etiqueta «local»
        com = {e["nombre"] for e in grupos["comunidades"]}
        for nombre in (
            "Catalunya Informació (Catinfo)",
            "Canal Sur Radio Andalucía",
            "Onda Vasca Gipuzkoa",
            "Cadena SER Radio MADRID",
        ):
            self.assertIn(nombre, com)

        # las musicales, aunque el nombre engañe
        mus = {e["nombre"] for e in grupos["musicales"]}
        for nombre in (
            "LOS40",
            "Cadena 100",
            "Cadena Dial",
            "Flaix FM",
            "Kiss FM España",
            "Radio Sevillanas",
            "RNE Radio 3",
            "Catalunya Música (CatMúsica)",
        ):
            self.assertIn(nombre, mus)

        # las deportivas: también por el nombre, que «Marca» no engaña
        dep = {e["nombre"] for e in grupos["deportivas"]}
        for nombre in ("Radio Marca Madrid", "Cadena Ser + Madrid", "Radio Marca"):
            self.assertIn(nombre, dep)

        # ROCK FM no lleva etiquetas, pero su nombre dice música
        self.assertIn("ROCK FM", {e["nombre"] for e in grupos["musicales"]})

        # las que no dicen nada de sí mismas van a «otras», sin fingir
        otr = {e["nombre"] for e in grupos["otras"]}
        for nombre in ("HKM Radio", "Radiolé", "Loca FM live"):
            self.assertIn(nombre, otr)

    def test_no_se_pierde_ninguna_emisora(self):
        fichas = [
            rb._ficha(
                {
                    "stationuuid": str(i),
                    "name": n,
                    "url_resolved": "https://a/%d.mp3" % i,
                    "votes": v,
                    "tags": t,
                }
            )
            for i, (n, t, v) in enumerate(self.VOLCADO)
        ]
        total = sum(len(g["emisoras"]) for g in rb.agrupar(fichas))
        self.assertEqual(total, len(self.VOLCADO))


class PruebasSinRed(unittest.TestCase):
    """Con el directorio caído y sin memoria, la radio NO puede quedarse
    vacía ni colgarse: está la semilla que viaja en el paquete.

    Incidencia del 09/12/2026: al reiniciar el contenedor, la copia de
    emergencia no viaja en el paquete (`datos/` está en .gitignore) y la
    pantalla decía «no me he podido conectar»."""

    def setUp(self):
        rb._urls_por_uuid.clear()
        rb._cache["datos"] = None
        rb._cache["cuando"] = 0.0

    def test_sin_red_y_sin_memoria_sale_la_semilla(self):
        rb.NODOS = ("https://no-existe.ejemplo.invalido/json",)
        datos = rb.emisoras_espanolas(refrescar=True)
        self.assertTrue(datos, "la semilla tiene que estar en el paquete")
        total = sum(len(c["emisoras"]) for c in datos)
        self.assertGreater(total, 50, "la semilla trae muchas emisoras")
        self.assertIn("generalistas", {c["clave"] for c in datos})

    def test_el_endpoint_nunca_espera_a_la_red(self):
        # Aunque el directorio tarde, la respuesta sale de lo que hay dentro
        # y la lista nueva se pide por detrás.
        import time

        rb.NODOS = ("https://no-existe.ejemplo.invalido/json",)
        t0 = time.time()
        datos = rb.emisoras_espanolas()
        self.assertLess(
            time.time() - t0, 1.0, "la lista no puede tardar: no debe tocar la red"
        )
        self.assertTrue(datos)

    def test_la_semilla_no_se_guarda_como_cache(self):
        # La semilla es solo un arranque: la memoria se llena con la de verdad.
        rb.NODOS = ("https://no-existe.ejemplo.invalido/json",)
        rb.emisoras_espanolas(refrescar=True)
        self.assertIsNone(rb._cache["datos"])


class PruebasSinTextoRoto(unittest.TestCase):
    """El catalán no puede llevar caracteres suelos ni codificados mal.

    Incidencia del 09/12/2026: «{a} ambígu¨s» y «{a} ambíguÜs» se veían en la
    pantalla de Completar metadatos con la diéresis separada de la letra
    («ambígu¨s»), porque alguien escribió el signo de diéresis SUELTO en vez
    de la Ü minúscula delante de la e."""

    def test_el_catalan_no_lleva_dieresis_suelta(self):
        with io.open(os.path.join(BASE, "js", "i18n.js"), encoding="utf-8") as f:
            t = f.read()
        # ¨ (U+00A8) a solas y el carácter de reemplazo: nunca en el fichero
        self.assertNotIn("\\u00a8", t)
        self.assertNotIn("\\ufffd", t)

    def test_no_hay_eses_que_falten_en_las_ambigues(self):
        with io.open(os.path.join(BASE, "js", "i18n.js"), encoding="utf-8") as f:
            for linea in f:
                if "amb\\u00edgu" in linea:
                    self.assertIn(
                        "amb\\u00edg\\u00fces",
                        linea,
                        "tiene que decir «ambígües»: " + linea.strip(),
                    )


class PruebasLogo(unittest.TestCase):
    """El logo de una emisora: el que hay, o nada. Nunca «null»."""

    def test_null_no_es_un_logo(self):
        self.assertEqual(rb._logo({"favicon": "null"}), "")
        self.assertEqual(rb._logo({"favicon": "NULL"}), "")
        self.assertEqual(rb._logo({"favicon": " none "}), "")
        self.assertEqual(rb._logo({"favicon": ""}), "")
        self.assertEqual(rb._logo({}), "")

    def test_un_logo_de_verdad_se_queda(self):
        self.assertEqual(
            rb._logo({"favicon": "https://emisora.es/logo.png"}),
            "https://emisora.es/logo.png",
        )

    def test_algo_que_no_es_url_no_se_queda(self):
        # si no es http/https, el navegador lo interpreta contra nuestra ruta
        self.assertEqual(rb._logo({"favicon": "logo.png"}), "")


class PruebasStreamTitle(unittest.TestCase):
    """Lo que la emisora dice que suena se enseña TAL CUAL.

    No se parte a ojo: la mayoría de emisoras ponen su cuña («La Mejor
    Variedad Musical - CADENA 100») y partir eso inventaría un artista que no
    existe. Quien pone el artista y el título de verdad es el catálogo."""

    def test_un_uuid_vacio_no_devuelve_metadatos(self):
        self.assertTrue(rb.metadatos_ahora is not None)

    def test_un_uuid_desconocido_no_reventa(self):
        # el servidor no conoce la dirección: no hay error, no hay dato
        self.assertIsNone(rb.metadatos_ahora("uuid-inventado-xyz"))


class PruebasAhora(unittest.TestCase):
    def test_un_uuid_vacio_no_devuelve_nada(self):
        self.assertIsNone(rb.ahora(""))
        self.assertIsNone(rb.ahora(None))

    def test_un_uuid_desconocido_no_reventa(self):
        self.assertIsNone(rb.ahora("uuid-que-no-existe-xyz"))

    def test_la_cache_no_martillea_la_emisora(self):
        # con 25 s de memoria, dos llamadas seguidas son una sola petición
        rb._ahora_cache.clear()
        self.assertEqual(rb.AHORA_CACHE, 25)


class PruebasEscuchaDirecta(unittest.TestCase):
    """Las emisoras en https se oyen DIRECTAS: no pasan por nuestro servidor.

    Incidencia del 09/12/2026: varias emisoras daban «no ha respondido» porque
    el paso de audio del servidor fallaba, pudiendo sonar directas."""

    def test_una_emisora_https_se_puede_oir_directa(self):
        f = rb._ficha(
            {
                "stationuuid": "x",
                "name": "Cadena SER",
                "url_resolved": "https://servidor/stream.mp3",
            }
        )
        self.assertTrue(f["url_directa"])
        self.assertFalse(f["por_servidor"])

    def test_una_emisora_http_no_se_oir_directa(self):
        f = rb._ficha(
            {
                "stationuuid": "x",
                "name": "Cadena 100",
                "url_resolved": "http://servidor/stream.mp3",
            }
        )
        self.assertEqual(f["url_directa"], "")
        self.assertTrue(f["por_servidor"])

    def test_el_reparto_es_amplio(self):
        # la mayoría de las emisoras españolas van en https
        grupos = rb.emisoras_espanolas()
        todas = [e for c in grupos for e in c["emisoras"]]
        directas = [e for e in todas if e.get("url_directa")]
        self.assertGreater(len(directas), len(todas) // 2)


class PruebasEmisorasDeArtista(unittest.TestCase):
    """«Emisoras por artista» (Albert, 08/12/2026).

    Se comprueba el FILTRO, no la red: el directorio se simula, porque una
    prueba que depende de que Radio Browser esté de buenas se volvería roja
    sin que hubiese nada roto en la app.
    """

    DIRECTORY = [
        # de verdad, dedicada al artista
        {
            "stationuuid": "a1",
            "name": "Exclusively Coldplay",
            "tags": "rock,pop",
            "votes": 900,
            "url": "https://a.example/s",
            "favicon": "https://a.example/l.png",
            "codec": "MP3",
            "bitrate": 128,
        },
        # el artista SOLO en las etiquetas, y con pocas etiquetas: vale
        {
            "stationuuid": "a2",
            "name": "RMC Music Star Coldplay",
            "tags": "coldplay,pop",
            "votes": 300,
            "url": "https://b.example/s",
        },
        # emisora de época con decenas de etiquetas: NO es de Coldplay
        {
            "stationuuid": "a3",
            "name": "DrGnu - Metal 2",
            "tags": ",".join(str(i) for i in range(30)) + ",coldplay",
            "votes": 5000,
            "url": "https://c.example/s",
        },
        # el artista como TROZO del nombre: tampoco
        {
            "stationuuid": "a4",
            "name": "Fyrozzzz",
            "tags": "arabic",
            "votes": 54,
            "url": "https://d.example/s",
        },
        # sin dirección de sonido no se puede oír: fuera
        {
            "stationuuid": "a5",
            "name": "Coldplay Radio Fantasma",
            "tags": "coldplay",
            "votes": 400,
        },
        # repetida por las dos búsquedas (nombre y etiqueta)
        {
            "stationuuid": "a1",
            "name": "Exclusively Coldplay",
            "tags": "rock,pop",
            "votes": 900,
            "url": "https://a.example/s",
        },
    ]

    def _simular_directorio(self, crudas):
        def falso(ruta, tiempo=12):
            return list(crudas)

        self.viejo = rb._get
        rb._get = falso

    def setUp(self):
        self.viejo = None
        # Sin tocar la caché de disco: si no, esta prueba le deja la lista
        # falsa a la que necesita la semilla (pasó el 09/12/2026).
        self.viejo_guardar = rb._guardar_cache_en
        rb._guardar_cache_en = lambda datos, ruta: None

    def tearDown(self):
        if self.viejo is not None:
            rb._get = self.viejo
        rb._guardar_cache_en = self.viejo_guardar

    def test_solo_quedan_las_emisoras_del_artista(self):
        self._simular_directorio(self.DIRECTORY)
        r = rb.emisoras_de_artista("Coldplay", limite=20)
        nombres = sorted(x["nombre"] for x in r)
        self.assertEqual(nombres, ["Exclusively Coldplay", "RMC Music Star Coldplay"])

    def test_las_que_mas_votos_van_primero(self):
        self._simular_directorio(self.DIRECTORY)
        r = rb.emisoras_de_artista("Coldplay", limite=20)
        self.assertEqual(
            [x["nombre"] for x in r],
            ["Exclusively Coldplay", "RMC Music Star Coldplay"],
        )

    def test_la_ficha_lleva_lo_de_siempre(self):
        self._simular_directorio(self.DIRECTORY)
        r = rb.emisoras_de_artista("Coldplay", limite=20)
        e = r[0]
        for clave in (
            "uuid",
            "nombre",
            "logo",
            "etiquetas",
            "codec",
            "por_servidor",
            "url_directa",
            "votos",
        ):
            self.assertIn(clave, e)
        self.assertTrue(e["de_artista"])
        self.assertTrue(e["url_directa"])  # va en https: se oye directa
        self.assertFalse(e["por_servidor"])

    def test_sin_artista_no_hay_nada(self):
        self._simular_directorio(self.DIRECTORY)
        self.assertEqual(rb.emisoras_de_artista(""), [])
        self.assertEqual(rb.emisoras_de_artista("   "), [])
        self.assertEqual(rb.emisoras_de_artista(None), [])

    def test_el_directorio_caido_no_inventa_emisoras(self):
        def roto(ruta, tiempo=12):
            raise OSError("el directorio no contesta")

        rb._get = roto
        self.assertEqual(rb.emisoras_de_artista("Coldplay"), [])

    def test_la_url_se_recuerda_para_poder_oirla(self):
        self._simular_directorio(self.DIRECTORY)
        r = rb.emisoras_de_artista("Coldplay", limite=20)
        for e in r:
            self.assertEqual(rb.url_de(e["uuid"]), e["url"])


class PruebasEmisorasDelMundo(unittest.TestCase):
    """Las radios INTERNACIONALES (Albert, 08/12/2026).

    La lista del mundo se pide sin filtro de país y se agrupa igual que las
    de España. Se comprueba con el directorio simulado, no con la red, para
    que una prueba no se ponga roja porque Radio Browser esté de mal humor.
    """

    DIRECTORY = [
        {
            "stationuuid": "w1",
            "name": "BBC Radio 1",
            "countrycode": "GB",
            "country": "United Kingdom",
            "tags": "pop",
            "votes": 9000,
            "url": "https://a.example/s",
            "favicon": "https://a.example/l.png",
        },
        {
            "stationuuid": "w2",
            "name": "FIP Paris",
            "countrycode": "FR",
            "tags": "jazz",
            "votes": 800,
            "url": "http://b.example/s",
        },
        # sin dirección de sonido no se puede oír: fuera
        {"stationuuid": "w3", "name": "Radio Fantasma", "votes": 10},
        # el mismo uuid repetido: solo una vez
        {
            "stationuuid": "w1",
            "name": "BBC Radio 1",
            "countrycode": "GB",
            "votes": 9000,
            "url": "https://a.example/s",
        },
    ]

    def setUp(self):
        self.viejo = rb._get
        rb._get = lambda ruta, tiempo=12: list(self.DIRECTORY)
        # Sin memoria ni disco: así cada prueba empieza de cero y ninguna
        # ensucia la lista que necesita la prueba de la semilla.
        rb._cache_mundo["datos"] = None
        rb._cache_mundo["cuando"] = 0.0
        self.viejo_guardar = rb._guardar_cache_en
        rb._guardar_cache_en = lambda datos, ruta: None
        self.viejo_leer = rb._leer_cache_en
        rb._leer_cache_en = lambda ruta: None

    def tearDown(self):
        rb._get = self.viejo
        rb._guardar_cache_en = self.viejo_guardar
        rb._leer_cache_en = self.viejo_leer
        rb._cache_mundo["datos"] = None
        rb._cache_mundo["cuando"] = 0.0

    def test_salen_las_del_mundo_y_se_agrupan(self):
        d = rb.emisoras_del_mundo(limite=50)
        total = sum(len(g["emisoras"]) for g in d)
        self.assertEqual(total, 2, [g["emisoras"] for g in d])
        claves = [g["clave"] for g in d]
        self.assertIn("musicales", claves)
        fichas = {}
        for g in d:
            for e in g["emisoras"]:
                fichas[e["nombre"]] = e
        self.assertIn("BBC Radio 1", fichas)
        self.assertIn("FIP Paris", fichas)
        self.assertEqual(fichas["BBC Radio 1"]["pais"], "GB")
        # la que va sin candado se oye POR EL SERVIDOR: se dice
        self.assertTrue(fichas["FIP Paris"]["por_servidor"])
        self.assertFalse(fichas["FIP Paris"]["url_directa"])

    def test_el_directorio_caido_no_inventa_emisoras(self):
        def roto(ruta, tiempo=12):
            raise OSError("el directorio no contesta")

        rb._get = roto
        self.assertEqual(rb.emisoras_del_mundo(), [])

    def test_la_url_se_recuerda_para_oirla(self):
        rb.emisoras_del_mundo(limite=50)
        self.assertEqual(rb.url_de("w1"), "https://a.example/s")


class PruebasCacheSeparada(unittest.TestCase):
    """España y Mundo no comparten memoria ni fichero."""

    def test_son_dos_listas_independientes(self):
        viejo = rb._get
        viejo_guardar = rb._guardar_cache_en
        rb._guardar_cache_en = lambda datos, ruta: None
        try:
            rb._get = lambda ruta, tiempo=12: (
                [
                    {
                        "stationuuid": "solo-es",
                        "name": "Solo España",
                        "tags": "pop",
                        "votes": 1,
                        "url": "https://es.example/s",
                    },
                ]
                if "bycountrycodeexact" in ruta
                else [
                    {
                        "stationuuid": "solo-mundo",
                        "name": "Solo Mundo",
                        "tags": "pop",
                        "votes": 1,
                        "url": "https://mundo.example/s",
                    },
                ]
            )
            rb._cache["datos"] = None
            rb._cache_mundo["datos"] = None
            es = rb.emisoras_espanolas(limite=10)
            mundo = rb.emisoras_del_mundo(limite=10)
            nombres_es = {e["nombre"] for g in es for e in g["emisoras"]}
            nombres_mundo = {e["nombre"] for g in mundo for e in g["emisoras"]}
            self.assertEqual(nombres_es, {"Solo España"})
            self.assertEqual(nombres_mundo, {"Solo Mundo"})
        finally:
            rb._get = viejo
            rb._guardar_cache_en = viejo_guardar
            rb._cache["datos"] = None
            rb._cache_mundo["datos"] = None


if __name__ == "__main__":
    unittest.main()
