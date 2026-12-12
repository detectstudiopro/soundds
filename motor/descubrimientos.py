"""SoundDS — DESCUBRIMIENTOS: lo que no sabías que tenías en casa.

Dos cosas que la comunidad hace (Spotify con Discover Weekly, Last.fm con sus
recomendaciones, los «deep cuts» de cualquier foro de música) y que aquí salen
de lo que hay DENTRO de casa: nada se inventa y nada se promete que no esté.

  1. JOYAS («Nunca has oído a…»): de los artistas que más escuchas, la canción
     tuya que MENOS has escuchado — incluida la que no has oído nunca. Destapa
     lo que ya tenías guardado y se había quedado atrás.

  2. LA SEMANA («Descubre esta semana»): una lista que se RENUEVA CADA LUNES.
     El número de semana ISO es la semilla: toda la semana es la misma lista
     (no cambia cada vez que entras, que es lo que la haría inútil) y el lunes
     cambia sola, sin que nadie tenga que acordarse de arreglarla.

Todo con la base de datos de casa y con los relojes del servidor: 0 €, sin
clave y sin red. Si esta cuenta no tiene suficiente historia, se dice y se
ofrece lo que sí se puede ofrecer.
"""

import math
import time
from datetime import datetime

# Cuántas canciones seguidas del mismo artista se dejan en una lista: un
# «deep cuts» que son ocho del mismo artista aburre.
MAX_SEGUIDAS_MISMO_ARTISTA = 2


def _semana_iso(cuando=None):
    """El número de semana ISO (1..53) y su año: la semilla de la lista."""
    t = time.localtime(cuando if cuando is not None else time.time())
    iso = datetime.fromtimestamp(
        cuando if cuando is not None else time.time()).isocalendar()
    return int(iso[1]), int(iso[0])


def _veces_escuchada(db, cancion_id, usuario_id):
    """Cuántas veces ha escuchado esta cuenta esta canción (historial)."""
    filas = db("SELECT COUNT(*) AS n FROM historial WHERE usuario_id=? AND "
               "cancion_id=?", (usuario_id, cancion_id))
    if not filas:
        return 0
    return int(filas[0]["n"] or 0)


def _minutos_por_artista(db, usuario_id, desde=""):
    """Minutos escuchados por artista, de más a menos (tu banda sonora)."""
    # El historial guarda la canción, no el artista: hay que cruzar con las
    # canciones. (La primera versión se leía «h.artista», que no existe.)
    sql = ("SELECT TRIM(LOWER(c.artista)) AS a, SUM(h.segundos) AS seg "
           "FROM historial h JOIN canciones c ON c.id = h.cancion_id "
           "WHERE h.usuario_id=? AND c.artista IS NOT NULL AND TRIM(c.artista)<>''")
    args = [usuario_id]
    if desde:
        sql += " AND h.cuando>=?"
        args.append(desde)
    sql += " GROUP BY a ORDER BY seg DESC"
    filas = db(sql, tuple(args))
    return [(f["a"], (f["seg"] or 0) / 60.0) for f in filas if f["a"]]


def _artistas_de(canciones):
    """Artistas de una lista de canciones, normalizados."""
    fuera = []
    for c in canciones:
        a = (c.get("artista") or "").strip().lower()
        if a and a not in fuera:
            fuera.append(a)
    return fuera


def joyas(db, canciones, usuario_id, limite=12):
    """Las canciones de tus artistas de siempre que MENOS has escuchado.

    `canciones` es la biblioteca tal y como la da el servidor (diccionarios con
    id, titulo, artista…). Devuelve una lista de diccionarios con `motivo`, para
    que la pantalla pueda explicar por qué está ahí.
    """
    if not canciones:
        return []
    # Tu banda sonora: artistas por minutos escuchados. Sin historia no hay
    # «tus artistas», así que se dice y fuera.
    top = _minutos_por_artista(db, usuario_id)
    if not top:
        return []
    orden = {a: i for i, (a, _) in enumerate(top)}

    puntuadas = []
    for c in canciones:
        a = (c.get("artista") or "").strip().lower()
        if a not in orden:
            continue                      # de un artista que no escuchas: no
        n = _veces_escuchada(db, c.get("id") or "", usuario_id)
        puntuadas.append((orden[a], n, c))
    # Las que menos has escuchado primero; a igualdad, el artista manda.
    puntuadas.sort(key=lambda t: (t[1], t[0]))

    elegidas = []
    por_artista = {}
    for _, n, c in puntuadas:
        a = (c.get("artista") or "").strip().lower()
        if por_artista.get(a, 0) >= 2:
            continue                      # dos por artista, como mucho
        por_artista[a] = por_artista.get(a, 0) + 1
        ficha = dict(c)
        if n == 0:
            ficha["motivo"] = "nunca"
        elif n <= 2:
            ficha["motivo"] = "casi"
        else:
            ficha["motivo"] = "olvidada"
        elegidas.append(ficha)
        if len(elegidas) >= limite:
            break
    return elegidas


def _barajar(lista, semilla):
    """Un orden estable para una semilla (mismo número, mismo orden)."""
    if not lista:
        return []
    estado = semilla & 0xFFFFFFFF
    copia = list(lista)
    # Fisher-Yates con un generador congruencial simple: suficiente para
    # repartir una lista y no depender de random (que daría ordenes distintos
    # en cada petición, y la lista de la semana cambiaría sin parar).
    for i in range(len(copia) - 1, 0, -1):
        estado = (1103515245 * estado + 12345) & 0x7FFFFFFF
        j = estado % (i + 1)
        copia[i], copia[j] = copia[j], copia[i]
    return copia


def semana(db, canciones, usuario_id, limite=24):
    """La lista de ESTA semana: se renueva cada lunes y no cambia entre medias.

    Mezcla tres cosas, en este orden y con la misma semilla:
      · las canciones que NUNCA has escuchado (el descubrimiento de verdad);
      · las de tus artistas de siempre que menos escuchas;
      · un puñado del resto de casa, para que no sea todo desconocido.
    """
    if not canciones:
        return []
    n_semana, anio = _semana_iso()
    semilla = anio * 100 + n_semana

    def veces(c):
        return _veces_escuchada(db, c.get("id") or "", usuario_id)

    nunca = [c for c in canciones if veces(c) == 0]
    tocadas = [c for c in canciones if veces(c) > 0]
    tocadas.sort(key=veces)                     # las menos escuchadas primero

    juntas = []
    juntas.extend(_barajar(nunca, semilla)[: max(6, limite // 2)])
    juntas.extend(_barajar(tocadas, semilla + 7)[: limite // 3])
    resto = [c for c in canciones if c not in juntas and c not in nunca]
    juntas.extend(_barajar(resto, semilla + 13)[:limite])

    # Sin más de dos seguidas del mismo artista: una lista que se atasca en un
    # artista parece un error, no una elección.
    fuera = []
    seguidas = 0
    ultimo = ""
    for c in juntas:
        a = (c.get("artista") or "").strip().lower()
        if a == ultimo:
            seguidas += 1
        else:
            seguidas = 1
            ultimo = a
        if seguidas > MAX_SEGUIDAS_MISMO_ARTISTA:
            continue
        fuera.append(c)
        if len(fuera) >= limite:
            break
    return [dict(c) for c in fuera]


def cuando_cambia():
    """Texto para la pantalla: cuándo toca lista nueva (el próximo lunes)."""
    ahora = time.localtime()
    # días que faltan para el lunes (0 = lunes)
    falta = (7 - (ahora.tm_wday if ahora.tm_wday else 7)) % 7
    if falta == 0:
        falta = 7
    nuevo = time.localtime(time.time() + falta * 86400)
    return time.strftime("%d/%m", nuevo)


def cumpleanios(db, canciones, usuario_id, creado, limite=6):
    """La banda sonora del día en que se abrió esta cuenta.

    No es un adorno: es lo que esta persona tenía sonando cuando llegó, y
    muchas ni lo recuerda. Si ese día no hay nada, se dice y fuera.
    """
    if not canciones or not creado:
        return []
    dia = str(creado)[:10]
    filas = db("SELECT cancion_id AS cid, COUNT(*) AS n FROM historial "
               "WHERE usuario_id=? AND substr(cuando,1,10)=? "
               "GROUP BY cancion_id ORDER BY n DESC LIMIT 30",
               (usuario_id, dia))
    por_id = {c.get("id"): c for c in canciones}
    fuera = []
    for f in filas:
        c = por_id.get(f["cid"])
        if c:
            ficha = dict(c)
            ficha["veces"] = int(f["n"] or 0)
            fuera.append(ficha)
    return fuera[:limite]

# ------------------------------------------------------------------ décadas
def por_decada(canciones, minimo=3):
    """Tu música repartida por décadas, y en qué década andas flojo.

    No se puede saber qué música «no tienes» sin salir a buscarla: aquí se
    enseña lo que SÍ hay en casa, década a década, y se señalan las décadas
    donde casi no hay nada, que es la señal honesta de «te falta esto»."""
    decadas = {}
    for c in canciones:
        anio = c.get("anio") or c.get("anyo") or 0
        try:
            anio = int(anio)
        except (TypeError, ValueError):
            continue
        if anio < 1900 or anio > 2100:
            continue
        dec = (anio // 10) * 10
        decadas.setdefault(dec, []).append(c)
    fuera = []
    for dec in sorted(decadas):
        lista = sorted(decadas[dec], key=lambda c: (c.get("titulo") or ""))
        fuera.append({"decada": dec, "cuantas": len(lista),
                      "floja": len(lista) < minimo,
                      "canciones": lista[:10]})
    return fuera


# ------------------------------------------------------- banda del mes
def banda_del_mes(db, canciones, usuario_id, limite=18, mes=""):
    """Lo que más ha sonado en casa este mes (de esta cuenta)."""
    mes = mes or time.strftime("%Y-%m")
    if not canciones:
        return []
    filas = db("SELECT cancion_id AS cid, COUNT(*) AS n, SUM(segundos) AS seg "
               "FROM historial WHERE usuario_id=? AND substr(cuando,1,7)=? "
               "GROUP BY cancion_id ORDER BY seg DESC LIMIT 60",
               (usuario_id, mes))
    por_id = {c.get("id"): c for c in canciones}
    fuera = []
    for f in filas:
        c = por_id.get(f["cid"])
        if not c:
            continue
        ficha = dict(c)
        ficha["veces"] = int(f["n"] or 0)
        ficha["minutos"] = round((f["seg"] or 0) / 60.0)
        fuera.append(ficha)
        if len(fuera) >= limite:
            break
    return fuera


# --------------------------------------------------- lo que escucháis juntos
def juntos(db, canciones, usuario_id, limite=12):
    """Las canciones que han escuchado DOS o más cuentas de la casa.

    Del resto solo se sabe el NÚMERO de personas que la han escuchado, nunca
    quién: es la banda sonora de la familia, no un informe de vigilancia."""
    if not canciones:
        return []
    filas = db("SELECT cancion_id AS cid, COUNT(DISTINCT usuario_id) AS n "
               "FROM historial GROUP BY cancion_id HAVING n>=2 "
               "ORDER BY n DESC LIMIT 60")
    por_id = {c.get("id"): c for c in canciones}
    fuera = []
    for f in filas:
        c = por_id.get(f["cid"])
        if not c:
            continue
        ficha = dict(c)
        ficha["cuantos"] = int(f["n"] or 0)
        fuera.append(ficha)
        if len(fuera) >= limite:
            break
    return fuera
