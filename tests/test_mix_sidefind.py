"""Mix One + Sidefind (24/12/2026): etapas, secreto, reglas combinables."""
import os, sys, time
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
os.environ.setdefault("SOUNDDS_DATOS", os.path.join(BASE, "tests", "tmp-mix-datos"))
import servidor  # noqa: E402

def test_etapa_vigente_y_siguiente():
    etapas = [{"hora": "18:00", "nombre": "Tarde"},
              {"hora": "22:00", "nombre": "Noche"},
              {"hora": "23:30", "nombre": "Cierre"}]
    ahora = time.struct_time((2026, 12, 24, 22, 15, 0, 3, 358, 0))
    actual, siguiente = servidor._casa_etapa_actual(etapas, ahora)
    assert actual["nombre"] == "Noche"
    assert siguiente["nombre"] == "Cierre"
    madrugada = time.struct_time((2026, 12, 24, 1, 0, 0, 3, 358, 0))
    actual, siguiente = servidor._casa_etapa_actual(etapas, madrugada)
    assert actual["nombre"] == "Cierre"  # la última manda de madrugada
    assert siguiente["nombre"] == "Tarde"

def test_etapa_no_corta_la_que_suena():
    servidor._db("DELETE FROM casa_radio_etapas", ())
    servidor._db("INSERT INTO casa_radio_etapas (hora,nombre,filtro) VALUES ('00:00','Rock','rock')", ())
    for cid, genero in [("a", "pop"), ("b", "pop"), ("c", "rock")]:
        servidor._db("INSERT OR REPLACE INTO canciones (id,titulo,artista,genero,usuario_id) VALUES (?,?,?,?,NULL)",
                     (cid, cid, "X", genero))
    cola, cambio = servidor._casa_ordenar_siguiente(["a", "b", "c"], 0)
    assert cola == ["a", "c", "b"] and cambio  # actual intacta, siguiente de la etapa

def test_reglas_combinables():
    uid = "u-mix"
    servidor._db("DELETE FROM escucha_detalle WHERE usuario_id=?", (uid,))
    servidor._db("DELETE FROM favoritos WHERE usuario_id=?", (uid,))
    for cid, genero, anio in [("r1", "rock", "1995"), ("r2", "rock", "2005"), ("p1", "pop", "1995")]:
        servidor._db("INSERT OR REPLACE INTO canciones (id,titulo,artista,genero,anio,usuario_id) VALUES (?,?,?,?,?,NULL)",
                     (cid, cid, "Art", genero, anio))
    servidor._db("INSERT INTO favoritos (usuario_id,cancion_id,cuando) VALUES (?,?,datetime('now'))", (uid, "r1"))
    ids = servidor._reglas_inteligentes(uid, {"genero": "rock", "anio_hasta": 1999,
                                              "solo_favoritas": True}, 50)
    assert ids == ["r1"]

def test_secreto_rota():
    servidor._db("DELETE FROM casa_radio_secreto", ())
    t1 = servidor._casa_secreto(True)
    assert t1 and servidor._casa_secreto() == t1
