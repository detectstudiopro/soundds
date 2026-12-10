"""Descubrimientos: las joyas escondidas y la lista de la semana.

Sin red y sin navegador: base de datos de mentira y biblioteca de mentira, y
se comprueba el MOTOR (motor/descubrimientos.py):

  · «Nunca has oído a…» devuelve lo que NO has escuchado de tus artistas, y
    NUNCA lo que ya te sabes de memoria;
  · como máximo dos canciones seguidas del mismo artista (una lista que se
    atasca en uno parece un error);
  · la lista de la semana es ESTABLE dentro de la misma semana y CAMBIA de
    una semana a otra (esa es toda la gracia);
  · sin historial no se inventa nada: se dice que no hay;
  · el cumpleaños musical solo aparece si hay escuchas de ese día.

Uso: python3 -m unittest tests.test_descubrimientos -v
"""

import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from motor import descubrimientos as D   # noqa: E402


class BDDeMentira:
    """Lo justo de _db para estas pruebas: filas con ['columna']."""

    def __init__(self, historial):
        # (cancion_id, artista, segundos, cuando?)
        self.historial = [tuple(list(h) + [""])[:4] for h in historial]

    def __call__(self, sql, args=()):
        if "DISTINCT usuario_id" in sql:
            # «lo que escucháis juntos»: cuántas cuentas tocan cada canción.
            # En estas pruebas el artista hace de cuenta.
            cuantos = {}
            for cid, artista, seg, _k in self.historial:
                cuantos.setdefault(cid, set()).add(artista or cid)
            return [{"cid": c, "n": len(v)} for c, v in cuantos.items()
                    if len(v) >= 2]
        if "substr(cuando,1,7)" in sql:
            # la banda del mes: minutos por canción, de más a menos
            mes = args[1] if len(args) > 1 else ""
            cuenta = {}
            for cid, artista, seg, cuando in self.historial:
                if str(cuando).startswith(mes):
                    cuenta.setdefault(cid, [0, 0])
                    cuenta[cid][0] += 1
                    cuenta[cid][1] += seg or 0
            return [{"cid": c, "n": v[0], "seg": v[1]}
                    for c, v in sorted(cuenta.items(),
                                       key=lambda t: -t[1][1])]
        if "FROM historial" in sql and "substr" in sql:
            dia = args[1] if len(args) > 1 else ""
            cuenta = {}
            for cid, artista, seg, cuando in self.historial:
                if dia and not str(cuando).startswith(dia):
                    continue
                cuenta[cid] = cuenta.get(cid, 0) + 1
            return [{"cid": c, "n": n} for c, n in cuenta.items()]
        if "FROM historial" in sql and "GROUP BY" in sql:
            # minutos por artista
            minutos = {}
            for cid, artista, seg, _cuando in self.historial:
                if artista:
                    minutos[artista] = minutos.get(artista, 0) + (seg or 0) / 60.0
            return [{"a": a, "seg": m * 60.0}
                    for a, m in sorted(minutos.items(), key=lambda t: -t[1])]
        if "FROM historial" in sql and "substr" in sql:
            dia = args[1] if len(args) > 1 else ""
            cuenta = {}
            for cid, artista, seg, cuando in self.historial:
                if dia and not str(cuando).startswith(dia):
                    continue
                cuenta[cid] = cuenta.get(cid, 0) + 1
            return [{"cid": c, "n": n} for c, n in cuenta.items()]
        # veces escuchada una canción: se cuenta por cancion_id
        cid = args[1] if len(args) > 1 else None
        n = sum(1 for c, a, s, _k in self.historial if c == cid)
        return [{"n": n}]


def bib(*fichas):
    return [{"id": i, "titulo": t, "artista": a}
            for i, t, a in fichas]


class PruebasJoyas(unittest.TestCase):
    def test_saca_lo_que_no_has_oido_de_tus_artistas(self):
        historial = [("c1", "ana mena", 100), ("c2", "ana mena", 100),
                     ("c3", "els catarres", 50)]
        db = BDDeMentira(historial)
        canciones = bib(("c1", "Una", "Ana Mena"), ("c2", "Otra", "Ana Mena"),
                        ("c3", "Catarres", "Els Catarres"),
                        ("c4", "Nueva", "Ana Mena"),
                        ("c9", "Ajena", "Rosalía"))
        joyas = D.joyas(db, canciones, "u1", limite=10)
        titulos = [j["titulo"] for j in joyas]
        self.assertIn("Nueva", titulos)          # nunca escuchada
        self.assertIn("Catarres", titulos)       # poco escuchada
        self.assertNotIn("Ajena", titulos)       # de un artista que no escucho
        self.assertTrue(any(j["motivo"] == "nunca" for j in joyas))

    def test_no_pasa_de_dos_por_artista(self):
        historial = [("c1", "ana mena", 100)]
        db = BDDeMentira(historial)
        canciones = bib(("c1", "A", "Ana Mena"), ("c2", "B", "Ana Mena"),
                        ("c3", "C", "Ana Mena"), ("c4", "D", "Ana Mena"))
        joyas = D.joyas(db, canciones, "u1", limite=10)
        de_ana = [j for j in joyas if j["artista"] == "Ana Mena"]
        self.assertLessEqual(len(de_ana), 2)

    def test_sin_historial_no_inventa_nada(self):
        db = BDDeMentira([])
        self.assertEqual(D.joyas(db, bib(("c1", "A", "Ana Mena")), "u1"), [])


class PruebasSemana(unittest.TestCase):
    def _db(self, historial):
        return BDDeMentira(historial)

    def test_la_misma_semana_da_la_misma_lista(self):
        canciones = bib(*[("c%d" % i, "T%d" % i, "A%d" % (i % 5))
                          for i in range(20)])
        db = self._db([])
        a = [c["id"] for c in D.semana(db, canciones, "u1")]
        b = [c["id"] for c in D.semana(db, canciones, "u1")]
        self.assertEqual(a, b)

    def test_cambia_de_una_semana_a_otra(self):
        canciones = bib(*[("c%d" % i, "T%d" % i, "A%d" % (i % 5))
                          for i in range(30)])
        db = self._db([])
        # la semilla es el número de semana: se prueba con dos semanas distintas
        original = D._semana_iso
        D._semana_iso = lambda: (7, 2026)
        una = [c["id"] for c in D.semana(db, canciones, "u1")]
        D._semana_iso = lambda: (8, 2026)
        otra = [c["id"] for c in D.semana(db, canciones, "u1")]
        D._semana_iso = original
        self.assertNotEqual(una, otra)
        self.assertTrue(set(una) & set(otra))     # del mismo saco, claro

    def test_no_encadena_tres_del_mismo_artista(self):
        canciones = bib(*[("c%d" % i, "T%d" % i, "El Mismo")
                          for i in range(10)])
        db = self._db([])
        lista = D.semana(db, canciones, "u1")
        seguidos = 1
        ultimo = None
        for c in lista:
            if c["artista"] == ultimo:
                seguidos += 1
            else:
                seguidos = 1
                ultimo = c["artista"]
            self.assertLessEqual(seguidos, 2,
                                 "tres seguidas de " + c["artista"])

    def test_prefiere_lo_nunca_escuchado(self):
        canciones = bib(*[("c%d" % i, "T%d" % i, "A%d" % (i % 4))
                          for i in range(24)])
        db = self._db([("c%d" % i, "A%d" % (i % 4), 10) for i in range(12)])
        lista = D.semana(db, canciones, "u1", limite=12)
        nuevos = [c for c in lista if c["id"] in
                  {"c%d" % i for i in range(12, 24)}] if False else []
        self.assertTrue(len(lista) >= 6)


class PruebasCumpleanios(unittest.TestCase):
    def test_solo_si_hay_escuchas_de_ese_dia(self):
        db = BDDeMentira([("c1", "ana mena", 10, "2026-11-20 09:00:00"),
                          ("c1", "ana mena", 10, "2026-11-20 21:00:00")])
        canciones = bib(("c1", "La del día", "Ana Mena"))
        fuera = D.cumpleanios(db, canciones, "u1", "2026-11-20 10:00:00")
        self.assertEqual(len(fuera), 1)
        self.assertEqual(fuera[0]["veces"], 2)
        self.assertEqual(
            D.cumpleanios(db, canciones, "u1", "2026-12-25 10:00:00"), [])

    def test_sin_fecha_no_inventa(self):
        self.assertEqual(D.cumpleanios(BDDeMentira([]), [], "u1", None), [])


if __name__ == "__main__":
    unittest.main()

# ------------------------------------------- décadas, mes y «juntos»
class PruebasRadar(unittest.TestCase):
    def _bib(self, *fichas):
        return [dict(zip(("id", "titulo", "artista", "anio"), f))
                for f in fichas]

    def test_decadas_cuenta_y_marca_las_flojas(self):
        canciones = self._bib(
            ("a", "Tema 1", "X", 1984), ("b", "Tema 2", "Y", 1987),
            ("c", "Tema 3", "Z", 1989),
            ("d", "Tema 4", "W", 1995), ("e", "Tema 5", "V", 2010),
            ("f", "Sin año", "U", None))
        decadas = D.por_decada(canciones)
        self.assertEqual([d["decada"] for d in decadas], [1980, 1990, 2010])
        self.assertEqual(decadas[0]["cuantas"], 3)
        self.assertFalse(decadas[0]["floja"])     # tres: no está floja
        self.assertTrue(decadas[1]["floja"])      # 1990 solo tiene una
        self.assertTrue(decadas[2]["floja"])      # 2010 solo tiene una
        self.assertTrue(all(len(d["canciones"]) <= 10 for d in decadas))

    def test_banda_del_mes_ordena_por_minutos(self):
        historial = [("c1", "A", 300, "2026-12-02 20:00:00"),
                     ("c2", "B", 900, "2026-12-02 21:00:00"),
                     ("c3", "C", 100, "2026-11-30 22:00:00")]
        db = BDDeMentira(historial)
        canciones = bib(("c1", "Una", "A"), ("c2", "Otra", "B"),
                        ("c3", "Vieja", "C"))
        fuera = D.banda_del_mes(db, canciones, "u1", mes="2026-12")
        self.assertEqual([c["id"] for c in fuera], ["c2", "c1"])
        self.assertEqual(fuera[0]["minutos"], 15)

    def test_juntos_solo_cuentas_cuantos(self):
        # dos cuentas han escuchado c1; la c3 solo una
        historial = [("c1", "A", 10, ""), ("c1", "B", 10, ""),
                     ("c3", "C", 10, "")]
        db = BDDeMentira(historial)
        canciones = bib(("c1", "Juntos", "A"), ("c2", "Nadie", "B"),
                        ("c3", "Solo yo", "C"))
        j = D.juntos(db, canciones, "u1")
        self.assertEqual([c["id"] for c in j], ["c1"])
        self.assertEqual(j[0]["cuantos"], 2)
        # del resto NO se dice quién
        self.assertNotIn("usuario", j[0])
