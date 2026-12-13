"""Pruebas del GÉNERO con consenso (4.2.2).

El completado automático rindió 1 de 400 en producción: las reglas de
identidad (confianza + duración + no-ambigüedad) son correctas para
álbum/portada, pero para el GÉNERO —un dato blando— bastan las candidatas
fuertes si todas coinciden. Si no coinciden, no se toca nada.

Uso: python3 -m pytest tests/test_genero_consenso.py -q
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import servidor  # noqa: E402

IDS = [
    "test_genre_a",
    "test_genre_b",
    "test_genre_c",
    "test_genre_d",
    "test_genre_r1",
    "test_genre_r2",
    "test_genre_r3",
]


def _fila(cid, titulo, artista, genero="None"):
    servidor._db(
        "INSERT OR REPLACE INTO canciones "
        "(id,titulo,artista,album,duracion,portada,anadido,genero) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (cid, titulo, artista, "", 175.0, "", "2026-01-04 00:00:00", genero),
    )


def _limpiar():
    for cid in IDS:
        servidor._db("DELETE FROM canciones WHERE id=?", (cid,))


def _genero(cid):
    filas = servidor._db("SELECT genero, album FROM canciones WHERE id=?", (cid,))
    return (filas[0].get("genero"), filas[0].get("album")) if filas else (None, None)


def _cand(genero, duracion=176.0, confianza=0.95):
    return {
        "titulo": "Cinco",
        "artista": "Gamma",
        "album": "Disco X",
        "duracion": duracion,
        "portada": "http://x/p.jpg",
        "genero": genero,
        "confianza": confianza,
        "fuente": "deezer",
    }


def test_consenso_en_ambiguas_rellena_solo_el_genero():
    _limpiar()
    try:
        _fila("test_genre_a", "Cinco", "Gamma")
        res = servidor._enriquecer_biblioteca(
            limite=10,
            seco=False,
            solo_estas=["test_genre_a"],
            buscador=lambda *a, **k: [_cand("Rock"), _cand("Rock")],
        )
        assert res["completadas"] == 1
        genero, album = _genero("test_genre_a")
        assert genero == "Rock"
        assert not (album or "").strip()  # la identidad ambigua no se toca
    finally:
        _limpiar()


def test_sin_consenso_no_rellena():
    _limpiar()
    try:
        _fila("test_genre_b", "Cinco", "Gamma")
        res = servidor._enriquecer_biblioteca(
            limite=10,
            seco=False,
            solo_estas=["test_genre_b"],
            buscador=lambda *a, **k: [_cand("Rock"), _cand("Pop")],
        )
        assert res["ambiguas"] >= 1
        assert _genero("test_genre_b")[0] == "None"
    finally:
        _limpiar()


def test_genero_solo_aunque_no_cuadre_la_duracion():
    _limpiar()
    try:
        _fila("test_genre_c", "Cinco", "ZZZinexistente12345")
        res = servidor._enriquecer_biblioteca(
            limite=10,
            seco=False,
            solo_estas=["test_genre_c"],
            buscador=lambda *a, **k: [
                _cand("Jazz", duracion=999.0),
                _cand("Jazz", duracion=888.0),
            ],
        )
        assert res["completadas"] == 1
        genero, album = _genero("test_genre_c")
        assert genero == "Jazz y Blues"  # nombre canónico normalizado
        assert not (album or "").strip()
    finally:
        _limpiar()


def test_canonico_normaliza_variantes():
    f = servidor._genero_canonico
    assert f("Rock y Alternativo") == "Rock"
    assert f("Alternative") == "Rock"
    assert f("Rock") == "Rock"
    assert f("Pop Latino") == "Pop Latino"
    assert f("Hip-Hop/Rap") == "Hip Hop"
    assert f("None") == ""
    assert f("R&B/Soul") == "R&B y Soul"


def test_consenso_con_variantes_del_mismo_genero():
    _limpiar()
    try:
        _fila("test_genre_d", "Cinco", "Gamma")
        res = servidor._enriquecer_biblioteca(
            limite=10,
            seco=False,
            solo_estas=["test_genre_d"],
            buscador=lambda *a, **k: [
                _cand("Rock y Alternativo"),
                _cand("Alternative"),
                _cand("Rock"),
            ],
        )
        assert res["completadas"] == 1
        assert _genero("test_genre_d")[0] == "Rock"
    finally:
        _limpiar()


def test_rotacion_por_tandas_cubre_toda_la_lista():
    """Sin rotación, las tandas siempre pillaban las mismas 100 más
    recientes y el resto nunca se probaba (quedan clavado en 352)."""
    _limpiar()
    try:
        for cid, cuando in (
            ("test_genre_r1", "2026-01-04 00:00:00"),
            ("test_genre_r2", "2026-01-03 00:00:00"),
            ("test_genre_r3", "2026-01-02 00:00:00"),
        ):
            servidor._db(
                "INSERT OR REPLACE INTO canciones "
                "(id,titulo,artista,album,duracion,portada,anadido,genero) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (cid, "Cinco", "Gamma", "", 175.0, "", cuando, "None"),
            )
        fake = lambda *a, **k: [_cand("Rock")]  # noqa: E731
        # Como hace el bucle de fondo: trozos fijos de la lista de pendientes.
        r1 = servidor._enriquecer_biblioteca(
            limite=2,
            seco=False,
            solo_estas=["test_genre_r1", "test_genre_r2"],
            buscador=fake,
        )
        assert r1["completadas"] == 2
        assert _genero("test_genre_r3")[0] == "None"  # aún no le toca
        r2 = servidor._enriquecer_biblioteca(
            limite=2,
            seco=False,
            solo_estas=["test_genre_r3"],
            buscador=fake,
        )
        assert r2["completadas"] == 1
        assert _genero("test_genre_r3")[0] == "Rock"
    finally:
        _limpiar()


def test_sin_candidatas_no_toca_nada():
    _limpiar()
    try:
        _fila("test_genre_d", "Cinco", "")
        res = servidor._enriquecer_biblioteca(
            limite=10,
            seco=False,
            solo_estas=["test_genre_d"],
            buscador=lambda *a, **k: [],
        )
        assert res["completadas"] == 0
        assert _genero("test_genre_d")[0] == "None"
    finally:
        _limpiar()
