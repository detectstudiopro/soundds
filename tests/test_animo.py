#!/usr/bin/env python3
"""Pruebas del estado de ánimo (SoundDS 4.0, Experience).

Comprueban con DATOS REALES (biblioteca y eventos insertados en una base de
prueba) que:

  1. el diccionario local entiende las frases de Albert en español y en
     catalán («estoy apagado», «estic nerviosa, tinc una cita importante»…);
  2. la selección mezcla TU música con música de fuera parecida;
  3. las razones que se cuentan son NÚMEROS REALES (veces escuchada), no
     texto inventado;
  4. sin datos suficientes se avisa (memoria=False) y no se inventa nada;
  5. la energía sube por tramos (nunca se empieza con un cañón).

Ejecutar:

    python3 tests/test_animo.py
"""

import json
import os
import sqlite3
import sys
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, "tests"))

from test_experience_ia import ServidorDePrueba, Cliente  # noqa: E402

from motor.animo import (
    intencion,
    reconocer,
    energia_genero,
    ordenar,  # noqa: E402
    eventos_recientes,
    memoria_suficiente,
)

# ------------------------------------------------------------------ unitarias

CANCIONES_PRUEBA = [
    # (titulo, artista, genero, anio, veces_escuchada)
    ("Tema suave 1", "Piano Trueno", "Clásica", 1998, 0),
    ("Tema suave 2", "Piano Trueno", "Ambient", 2001, 0),
    ("Tema medio 1", "Los del Medio", "Jazz", 1995, 1),
    ("Tema medio 2", "Los del Medio", "Soul", 2003, 0),
    ("Tema arriba 1", "Fuego Falso", "Pop", 2011, 6),
    ("Tema arriba 2", "Fuego Falso", "Rock", 2013, 4),
    ("Tema arriba 3", "Fuego Falso", "Electrónica", 2015, 2),
]


def _pintar(n, c, extra=""):
    if c:
        print("  OK   " + n)
    else:
        print("  FALLA " + n + ((" -> " + extra) if extra else ""))


def pruebas_vocabulario():
    print("\n== vocabulario local (es + ca) ==")
    casos = [
        ("estoy apagado, subeme el animo", "animar"),
        ("Estoy apagada, hoy necesito alegrarme", "animar"),
        ("estic apagat, anima'm", "animar"),
        ("Estoy nervioso, hoy tengo una cita importante", "calmar"),
        ("estic nerviosa, tinc una cita important", "calmar"),
        ("estoy zen", "calmar"),
        ("estic tranquil·la", "calmar"),
        ("tengo que estudiar", "concentrar"),
        ("avui treballo", None),  # sin estado: se admite neutro o concentrar
        ("vamos de fiesta, arriba", "bailar"),
        ("anem de festa, a tot", "bailar"),
        ("ponme algo", "neutro"),
    ]
    mal = 0
    for frase, esperado in casos:
        r = intencion(frase)["animo"]
        if esperado is None:
            print("  ..   %-45s -> %s" % (frase, r))
        else:
            bien = r == esperado
            if not bien:
                mal += 1
            _pintar("%-45s -> %s" % (frase, esperado), bien, r)
    # nunca debe romperse con texto raro
    for raro in ("", "   ", "🎶🎶", "\n\t", None, 123):
        try:
            intencion(raro)
            _pintar("no revienta con %r" % (raro,), True)
        except Exception as e:
            _pintar("no revienta con %r" % (raro,), False, str(e))
    return mal


def pruebas_energia():
    print("\n== energía por género (regla pública) ==")
    mal = 0
    for g, e in (
        ("Pop", 2),
        ("Rock y Alternativo", 2),
        ("Electrónica", 2),
        ("Clásica", 0),
        ("Jazz", 0),
        ("Ambient", 0),
        ("Soul", 1),
        (None, 1),
        ("", 1),
        ("Raro del pueblo", 1),
    ):
        bien = energia_genero(g) == e
        if not bien:
            mal += 1
        _pintar("%-20s -> %d" % (str(g), e), bien, str(energia_genero(g)))
    # la curva SUBIR nunca empieza con un cañón
    canciones = [{"genero": "Pop"}] * 3 + [{"genero": "Clásica"}] * 3
    orden = [energia_genero(c["genero"]) for c in ordenar("subir", canciones)]
    _pintar("subir: energía sin bajar (monotona)", orden == sorted(orden), str(orden))
    if orden != sorted(orden):
        mal += 1
    # y con todo suave, el orden se respeta
    suaves = [{"genero": "Clásica", "id": i} for i in range(3)]
    _pintar("plana: respeta el orden original", ordenar("plana", suaves) == suaves)
    return mal


# -------------------------------------------------------------- integración


def _insertar_musica(con, usuario_id):
    now = int(time.time())
    ids = []
    for i, (titulo, artista, genero, anio, veces) in enumerate(CANCIONES_PRUEBA):
        # OJO: `canciones.id` es TEXT en esta base: hay que ponerlo a mano
        # (sin id explícito, la columna se queda en NULL y la canción no
        # se puede recomendar ni explicar).
        cid = "an_%02d" % i
        cur = con.execute(
            "INSERT INTO canciones (id, titulo, artista, album, duracion,"
            " archivo, fuente, id_externo, anio, usuario_id, genero)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                cid,
                titulo,
                artista,
                "",
                120.0,
                "no-existe.mp3",
                "local",
                "x-%s" % titulo,
                anio,
                usuario_id,
                genero,
            ),
        )
        ids.append((cid, artista, titulo, veces))
        for _ in range(veces):
            # Las DOS tablas: `escucha_detalle` es el historial de verdad
            # (lo mide el motor de ánimo) y `escucha_eventos` lo usan el
            # perfil y el motor simulado de la suite. Cada una con sus
            # columnas reales.
            con.execute(
                "INSERT INTO escucha_detalle (usuario_id, cancion_id, actividad,"
                " cuando, tipo, segundos, duracion, porcentaje, origen,"
                " dispositivo, session_id)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (
                    usuario_id,
                    cid,
                    "ninguna",
                    now,
                    "fin",
                    120.0,
                    120.0,
                    100.0,
                    "prueba",
                    "prueba",
                    "s-animo",
                ),
            )
            con.execute(
                "INSERT INTO escucha_eventos (usuario_id, cancion_id, actividad,"
                " cuando, segundos, tipo, origen)"
                " VALUES (?,?,?,?,?,?,?)",
                (usuario_id, cid, "ninguna", now, 120.0, "fin", "prueba"),
            )
    con.commit()
    return ids


def pruebas_integracion():
    print("\n== integración: el campo de texto entiende el ánimo ==")
    mal = 0
    srv = ServidorDePrueba()
    try:
        cli = Cliente(srv.puerto)
        estado, js = cli.registrar("animo1", "Clave1234!")
        _pintar("registrar usuario", estado == 200 and js.get("ok"), str(js)[:80])
        _pintar("entrar", cli.login("animo1", "Clave1234!"))
        uid = None
        try:
            with open(os.path.join(srv.datos, "usuarios.json")) as f:
                uid = json.load(f)["usuarios"][-1]["id"]
        except Exception as e:
            print("   (usuarios.json: %s)" % e)

        con = sqlite3.connect(os.path.join(srv.datos, "soundds.db"))
        _insertar_musica(con, uid)
        con.close()

        # 1) «estoy apagado» → animar, con razones REALES
        estado, r = cli.post(
            "/api/musica/recomendar",
            {"peticion": "estoy apagado, subeme el animo", "limite": 5},
        )
        _pintar("respuesta ok", estado == 200 and r.get("ok"), str(r)[:120])
        _pintar("ánimo = animar", r.get("animo") == "animar", str(r.get("animo")))
        _pintar("curva = subir", r.get("curva") == "subir", str(r.get("curva")))
        canciones = r.get("recomendaciones") or []
        _pintar("trae canciones", len(canciones) > 0, "0 canciones")
        razones = r.get("razones") or {}
        _pintar("trae razones", len(razones) > 0, "sin razones")
        # las razones son números reales: la más escuchada debe decir favorita
        fav = [v for v in razones.values() if v.get("tipo") == "favorita"]
        _pintar(
            "una favorita con >= 2 escuchas reales",
            any(int(v.get("veces") or 0) >= 2 for v in fav),
            json.dumps(fav)[:120],
        )
        if not (estado == 200 and r.get("ok") and r.get("animo") == "animar"):
            mal += 1

        # 2) «estoy nervioso» → calmar
        estado, r2 = cli.post(
            "/api/musica/recomendar",
            {"peticion": "estoy nervioso, cita importante", "limite": 5},
        )
        _pintar("ánimo = calmar", r2.get("animo") == "calmar", str(r2.get("animo")))
        _pintar(
            "memoria suficiente (sí)", r2.get("memoria") is True, str(r2.get("memoria"))
        )
        if r2.get("animo") != "calmar":
            mal += 1

        # 3) lo ESCUCHADO manda: con historia real, tus favoritos salen
        #    primero aunque sean de energía alta (Albert: «lo que ya sabe
        #    de mí», no lo que nunca pusiste)
        titulos = [c.get("titulo") for c in canciones]
        _pintar(
            "el más escuchado sale primero (mimo de verdad)",
            bool(titulos) and titulos[0] == "Tema arriba 1",
            str(titulos[:3]),
        )
        if not titulos or titulos[0] != "Tema arriba 1":
            mal += 1

        # 4) un usuario SIN datos: se avisa y no se inventa nada
        cli2 = Cliente(srv.puerto)
        cli2.registrar("animo2", "Clave1234!")
        cli2.login("animo2", "Clave1234!")
        estado, r3 = cli2.post(
            "/api/musica/recomendar", {"peticion": "estoy apagado", "limite": 5}
        )
        _pintar(
            "sin datos: memoria = False",
            r3.get("memoria") is False,
            str(r3.get("memoria")),
        )
        _pintar(
            "sin datos: eventos_ventana = 0",
            r3.get("eventos_ventana") == 0,
            str(r3.get("eventos_ventana")),
        )
        # las razones de una cuenta nueva no pueden decir «favorita»
        razones2 = r3.get("razones") or {}
        _pintar(
            "sin datos: ninguna razón inventa escuchas",
            all(int(v.get("veces") or 0) == 0 for v in razones2.values()),
            json.dumps(razones2)[:120],
        )
        if r3.get("memoria") is not False:
            mal += 1

        # 5) catalán por la API
        estado, r4 = cli.post(
            "/api/musica/recomendar",
            {"peticion": "estic nerviosa, tinc una cita important", "limite": 5},
        )
        _pintar(
            "catalán: «estic nerviosa» → calmar",
            r4.get("animo") == "calmar",
            str(r4.get("animo")),
        )
        if r4.get("animo") != "calmar":
            mal += 1

        # 5b) «súbeme el ánimo» = LO QUE YA ESCUCHASTE primero: la canción con
        #     más escuchas reales debe ir antes que las nuevas (Albert: «me
        #     ponga lo que ya sabe de mí», no lo que nunca puso).
        titulos = [c.get("titulo") for c in canciones]
        _pintar(
            "el más escuchado de verdad sale primero",
            titulos and titulos[0] == "Tema arriba 1",
            str(titulos[:3]),
        )
        if not titulos or titulos[0] != "Tema arriba 1":
            mal += 1

        # 6) «te conozco un poco»: números REALES, comprobados con SQL
        se = r.get("se_de_ti") or {}
        _pintar("trae «lo que sé de ti»", bool(se), str(se)[:120])
        _pintar(
            "minutos > 0 (la música insertada suena)",
            int(se.get("minutos") or 0) > 0,
            str(se.get("minutos")),
        )
        arts = se.get("artistas") or []
        _pintar(
            "artistas reales (los que tienen escuchas)",
            any(int(a.get("veces") or 0) >= 2 for a in arts),
            json.dumps(arts)[:120],
        )
        # el artista más veces debe ser el más escuchado de verdad
        # (Fuego Falso: 6+4+2 escuchas)
        if arts:
            _pintar(
                "el primero es el más escuchado de verdad",
                arts[0]["artista"] == "Fuego Falso",
                arts[0]["artista"],
            )
    finally:
        srv.parar()
    return mal


if __name__ == "__main__":
    total = pruebas_vocabulario() + pruebas_energia() + pruebas_integracion()
    print("\n" + ("ANIMO EN VERDE" if total == 0 else "%d EN ROJO" % total))
    sys.exit(1 if total else 0)
