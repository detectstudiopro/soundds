# SoundDS — DESCUBRIR: recomendar lo que NO está en tu biblioteca.
#
# El recomendador de siempre miraba dentro de `canciones`: por eso salía lo que
# ya tenías. Esto abre la puerta a lo de fuera, que es lo que Albert pidió:
#
#   · COMUNIDAD  — lo que más escuchan los DEMÁS usuarios de esta SoundDS.
#                  Anónimo: solo salen artista y título, nunca de quién es.
#   · DEEZER     — el top del día. Se muestra como «lista de Deezer», pero se
#                  resuelve a YouTube para que suene ENTERA (Deezer solo deja
#                  30 segundos).
#   · ARTISTAS   — tus artistas más escuchados: se buscan canciones suyas que
#                  no están en tu biblioteca.
#
# Regla de honestidad: si la canción no se puede resolver a algo que suene
# entero, no se inventa: no sale en la lista.
#
# Sobre los errores: buscar en YouTube puede colar una versión que no es (un
# directo, un remix). Es un riesgo que se ASUME, como pidió Albert: no se
# pregunta cada vez. La ficha siempre dice de dónde viene.

import re
import unicodedata
from collections import Counter


def _norm(texto):
    """Minúsculas y sin signos, para comparar sin que 'Viva la Vida' y
    'viva la vida!!' parezcan canciones distintas."""
    t = unicodedata.normalize("NFD", texto or "")
    t = t.encode("ascii", "ignore").decode()
    t = t.lower()                      # sin esto, «Coldplay» se quedaba en «oldplay»
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    return " ".join(t.split())


def _clave(ficha):
    return _norm("%s %s" % (ficha.get("artista") or "", ficha.get("titulo") or ""))


def resolver_entera(ficha, fuentes):
    """La MISMA canción, pero sonando entera (YouTube), no el adelanto de 30 s.

    Devuelve la ficha resuelta o None si no se encuentra. Se asume el riesgo
    de colar una versión parecida: es lo que se acordó."""
    consulta = "%s %s" % (ficha.get("artista") or "", ficha.get("titulo") or "")
    if not consulta.strip():
        return None
    try:
        cands = fuentes.buscar(consulta, limite=5, incluir=("youtube",)) or []
    except Exception:
        return None
    if not cands:
        return None
    # Si se sabe cuánto dura la original, se prefiere la que más se le acerque.
    quiero = float(ficha.get("duracion") or 0)
    if quiero > 30:
        mejor, mejor_dif = None, 1e9
        for c in cands:
            d = float(c.get("duracion") or 0)
            if d <= 30:
                continue
            dif = abs(d - quiero)
            if dif < mejor_dif:
                mejor, mejor_dif = c, dif
        if mejor:
            return mejor
    # Sin duración de referencia: la primera que dure más de 30 s.
    for c in cands:
        if float(c.get("duracion") or 0) > 30:
            return c
    # Ninguna suena entera: no se inventa. Antes se devolvía el adelanto de
    # 30 segundos, que es justo lo que Albert dijo que no quería.
    return None


def _perfil_artistas(db, usuario_id, limite=8):
    """Los artistas que más escucha esta persona."""
    from collections import Counter
    por_cancion = Counter()
    for tabla in ("escucha_eventos", "historial"):
        try:
            filas = db("SELECT cancion_id, segundos FROM %s WHERE usuario_id=?"
                       % tabla, (usuario_id,))
        except Exception:
            continue
        for f in filas:
            if f["cancion_id"]:
                por_cancion[f["cancion_id"]] += float(f["segundos"] or 0)
    if not por_cancion:
        return []
    ids = list(por_cancion)
    canciones = {}
    for i in range(0, len(ids), 40):            # SQLite tiene límite de variables
        trozo = ids[i:i + 40]
        marcas = ",".join("?" * len(trozo))
        for c in db("SELECT id, artista FROM canciones WHERE id IN (%s)" % marcas,
                    tuple(trozo)):
            canciones[c["id"]] = c
    artistas = Counter()
    for cid, seg in por_cancion.items():
        c = canciones.get(cid)
        if c and (c.get("artista") or "").strip():
            artistas[c["artista"].strip()] += seg
    return [a for a, _ in artistas.most_common(limite)]


def _artistas_comunidad(db, usuario_id, limite=8):
    """Los artistas que más escuchan los DEMÁS usuarios. Sin decir de quién:
    se agrupan y sanseacabó."""
    por_cancion = Counter()
    for tabla in ("escucha_eventos", "escucha_detalle"):
        try:
            filas = db("SELECT cancion_id FROM %s WHERE usuario_id<>?" % tabla,
                       (usuario_id,))
        except Exception:
            continue
        for f in filas:
            if f["cancion_id"]:
                por_cancion[f["cancion_id"]] += 1
    if not por_cancion:
        return []
    ids = list(por_cancion)
    artistas = Counter()
    for i in range(0, len(ids), 40):
        trozo = ids[i:i + 40]
        marcas = ",".join("?" * len(trozo))
        for c in db("SELECT artista FROM canciones WHERE id IN (%s)" % marcas,
                    tuple(trozo)):
            a = (c.get("artista") or "").strip()
            if a:
                artistas[a] += 1
    return [a for a, _ in artistas.most_common(limite)]


def _lo_que_ya_tiene(db, usuario_id):
    """Dos conjuntos: lo que está en la biblioteca y lo que ya ha escuchado."""
    casa = set()
    for c in db("SELECT artista, titulo FROM canciones"):
        casa.add(_clave(c))
    oidas = set()
    for tabla in ("escucha_eventos", "historial", "escucha_detalle"):
        try:
            filas = db("SELECT cancion_id FROM %s WHERE usuario_id=?" % tabla,
                       (usuario_id,))
        except Exception:
            continue
        ids = {f["cancion_id"] for f in filas if f["cancion_id"]}
        if not ids:
            continue
        ids = list(ids)
        for i in range(0, len(ids), 40):
            trozo = ids[i:i + 40]
            marcas = ",".join("?" * len(trozo))
            for c in db("SELECT artista, titulo FROM canciones WHERE id IN (%s)"
                        % marcas, tuple(trozo)):
                oidas.add(_clave(c))
    return casa, oidas


def _semana():
    """La semana ISO actual: '2026-W48'. Cambia cada lunes, que es lo que
    hace que el Radar sea nuevo sin que nadie tenga que acordarse."""
    import datetime
    hoy = datetime.date.today()
    anio, semana, _ = hoy.isocalendar()
    return "%d-W%02d" % (anio, semana)


def radar(db, fuentes, usuario_id, limite=25):
    """RADAR SEMANAL: una lista que se RENUEVA cada lunes.

    No es un top fijo: la semana entra DENTRO de la semilla con la que se
    ordenan los candidatos, así que cada lunes toca un orden distinto y la
    lista cambia sola. Las mismas piezas de siempre (comunidad, tops, géneros
    que no has tocado), servidas de otra forma cada semana.

    Si no hay comunidad ni resultados suficientes, se rellena con los tops del
    día: nunca sale una lista vacía sin explicar por qué."""
    semana = _semana()

    # Lo que ya tiene y lo que ya ha oído: fuera.
    casa, oidas = _lo_que_ya_tiene(db, usuario_id)

    # Los géneros que NUNCA ha tocado: es lo que da variedad de verdad.
    tocados = set()
    for t in ("escucha_eventos", "historial", "escucha_detalle"):
        try:
            filas = db("SELECT cancion_id FROM %s WHERE usuario_id=?" % t,
                       (usuario_id,))
        except Exception:
            continue
        ids = {f["cancion_id"] for f in filas if f["cancion_id"]}
        if ids:
            ids = list(ids)
            for i in range(0, len(ids), 40):
                trozo = ids[i:i + 40]
                marcas = ",".join("?" * len(trozo))
                for c in db("SELECT genero, album FROM canciones WHERE id IN (%s)"
                            % marcas, tuple(trozo)):
                    g = (c.get("genero") or "").strip()
                    if g:
                        tocados.add(g.lower())

    piezas = []
    # 1) comunidad (la señal, no la biblioteca)
    for i, artista in enumerate(_artistas_comunidad(db, usuario_id, 6)):
        try:
            sus = fuentes.buscar(artista, limite=8,
                                 incluir=("youtube", "deezer")) or []
        except Exception:
            sus = []
        for c in sus:
            if (c.get("artista") or "").strip() != artista.strip():
                continue
            piezas.append((40 - i, "comunidad", c))
    # 2) tops del día
    try:
        chart = fuentes.top10(limite=40) or []
    except Exception:
        chart = []
    for i, c in enumerate(chart):
        piezas.append((30 - i, "tops", c))
    # 3) géneros que no ha tocado NUNCA
    try:
        gens = fuentes.radios(limite=20) or []
    except Exception:
        gens = []
    for i, g in enumerate(gens):
        if g["titulo"].lower() in tocados:
            continue          # ese género ya lo conoce: no es radar
        try:
            sus = fuentes.buscar(g["titulo"], limite=6,
                                 incluir=("youtube", "deezer")) or []
        except Exception:
            sus = []
        for c in sus:
            piezas.append((24 - i, "genero:" + g["titulo"], c))

    # El orden: por peso, y a igualdad por el hash de la semana. Así cada
    # lunes la lista se baraja distinta sin dejar de ser estable dentro de
    # la misma semana.
    def orden(t):
        peso, origen, ficha = t
        clave = "%s|%s|%s" % (semana, origen, _clave(ficha))
        return (-peso, _hash_estable(clave))
    piezas.sort(key=orden)

    vistos, salida = set(), set()
    canciones = []
    for _peso, origen, ficha in piezas:
        if len(canciones) >= limite:
            break
        k = _clave(ficha)
        if k in vistos or k in casa or k in oidas:
            continue
        vistos.add(k)
        entera = resolver_entera(ficha, fuentes)
        if not entera:
            continue
        # Dos caminos distintos (el top de hoy y un género) pueden resolver al
        # MISMO vídeo de YouTube: para el usuario es la misma canción dos
        # veces, así que también se deduplica por el resultado.
        ref = str(entera.get("referencia") or entera.get("id") or
                  entera.get("id_externo") or "")
        if ref and ref in salida:
            continue
        if ref:
            salida.add(ref)
        entera = dict(entera)
        entera["origen"] = origen
        entera["de_donde"] = ficha.get("artista") or ""
        canciones.append(entera)
    return {"semana": semana, "canciones": canciones}


def _hash_estable(texto):
    """Un número siempre igual para el mismo texto (para barajar estable)."""
    import hashlib
    return hashlib.sha1((texto or "").encode("utf-8")).hexdigest()[:12]


def nunca_has_oido(db, fuentes, usuario_id, limite=20):
    """NUNCA HAS OÍDO A…: de cada artista que escuchas, la canción suya que
    menos has oído (o ninguna).

    Es la forma de destapar joyas escondidas: no busca lo parecido, busca lo
    que está JUSTO AL LADO de lo que te gusta y no has puesto nunca."""
    casa, oidas = _lo_que_ya_tiene(db, usuario_id)
    artistas = _perfil_artistas(db, usuario_id, 8)
    if not artistas:
        return []

    # Cuántas veces ha oído cada canción, para quedarse con las menos oídas.
    veces = Counter()
    for t in ("escucha_eventos", "historial", "escucha_detalle"):
        try:
            filas = db("SELECT cancion_id FROM %s WHERE usuario_id=?" % t,
                       (usuario_id,))
        except Exception:
            continue
        for f in filas:
            if f["cancion_id"]:
                veces[f["cancion_id"]] += 1

    candidatas = []
    for i, artista in enumerate(artistas):
        # las del artista que ya tiene, ordenadas de menos oída a más
        ids = list(veces) or []
        suyas = []
        for j in range(0, len(ids), 40):
            trozo = ids[j:j + 40]
            marcas = ",".join("?" * len(trozo))
            for c in db("SELECT id, titulo, artista, album, duracion, portada "
                        "FROM canciones WHERE LOWER(TRIM(artista))=? AND id IN (%s)"
                        % marcas, tuple([artista] + trozo)):
                suyas.append((veces.get(c["id"], 0), c))
        suyas.sort(key=lambda x: x[0])
        for n, c in suyas[:3]:
            if _clave(c) in casa and veces.get(c["id"], 0) > 0:
                continue          # ya la tiene oída: no es "nunca has oído"
            candidatas.append((12 - i + n, artista, c))
        # y también canciones suyas de fuera que no tenga
        try:
            fuera = fuentes.buscar(artista, limite=8,
                                   incluir=("youtube", "deezer")) or []
        except Exception:
            fuera = []
        for c in fuera:
            if (c.get("artista") or "").strip() != artista.strip():
                continue
            if _clave(c) in casa or _clave(c) in oidas:
                continue
            candidatas.append((8 - i, artista, c))

    candidatas.sort(key=lambda x: -x[0])
    vistos, salida = set(), []
    for _peso, _artista, ficha in candidatas:
        if len(salida) >= limite:
            break
        k = _clave(ficha)
        if k in vistos:
            continue
        vistos.add(k)
        entera = resolver_entera(ficha, fuentes)
        if not entera:
            continue
        entera = dict(entera)
        entera["origen"] = "nunca_oido"
        entera["de_donde"] = ficha.get("artista") or ""
        salida.append(entera)
    return salida


def novedades(db, fuentes, usuario_id, limite_por_bloque=10):
    """LO NUEVO, sin hace falta haber escuchado nada.

    Es la pantalla de frescura: tops del día, álbumes, artistas, géneros para
    explorar y lo que escucha la comunidad (sin decir de quién). Nada de esto
    depende de tu historial: entra cualquiera y ve cosas nuevas.

    Devuelve un dict con cinco listas. Las canciones van resueltas a versión
    entera; los álbumes, artistas y géneros son para ELEGIR, no para sonar."""
    casa, oidas = _lo_que_ya_tiene(db, usuario_id)
    fuera = set()

    def ya_visto(ficha):
        k = _clave(ficha)
        if k in casa or k in oidas or k in fuera:
            return True
        fuera.add(k)
        return False

    # 1) Las canciones del día: el top de Deezer, sonando enteras.
    canciones = []
    try:
        chart = fuentes.top10(limite=limite_por_bloque * 2) or []
    except Exception:
        chart = []
    for c in chart:
        if len(canciones) >= limite_por_bloque:
            break
        if ya_visto(c):
            continue
        entera = resolver_entera(c, fuentes)
        if not entera:
            continue
        entera = dict(entera)
        entera["origen"] = "deezer"
        entera["de_donde"] = c.get("artista") or ""
        canciones.append(entera)

    # 2) Los álbumes del día: para mirar y guardar.
    albumes = []
    try:
        for a in fuentes.top_albumes(limite=limite_por_bloque) or []:
            albumes.append({"titulo": a.get("titulo") or "",
                            "artista": a.get("artista") or "",
                            "portada": a.get("portada") or "",
                            "origen": "deezer"})
    except Exception:
        pass

    # 3) Los artistas del día.
    artistas = []
    try:
        for a in fuentes.top_artistas(limite=limite_por_bloque) or []:
            artistas.append({"artista": a.get("artista") or "",
                             "portada": a.get("portada") or "",
                             "origen": "deezer"})
    except Exception:
        pass

    # 4) Géneros para explorar: se buscan canciones del género que no tengas.
    generos_bloque = []
    try:
        for g in fuentes.radios(limite=limite_por_bloque) or []:
            try:
                sus = fuentes.buscar(g["titulo"], limite=6,
                                     incluir=("youtube", "deezer")) or []
            except Exception:
                sus = []
            tres = []
            for c in sus:
                if len(tres) >= 3:
                    break
                if ya_visto(c):
                    continue
                entera = resolver_entera(c, fuentes)
                if not entera:
                    continue
                entera = dict(entera)
                entera["origen"] = "genero"
                entera["genero"] = g["titulo"]
                tres.append(entera)
            if tres:
                generos_bloque.append({"genero": g["titulo"],
                                       "portada": g.get("portada") or "",
                                       "canciones": tres})
    except Exception:
        pass

    # 5) La comunidad: lo que escuchan los demás, sin decir de quién.
    comunidad = descubrir(db, fuentes, usuario_id,
                         limite=limite_por_bloque,
                         incluir=("comunidad",))
    return {"canciones": canciones, "albumes": albumes,
            "artistas": artistas, "generos": generos_bloque,
            "comunidad": comunidad}


def descubrir(db, fuentes, usuario_id, limite=20,
              incluir=("comunidad", "deezer", "artistas")):
    """Canciones que NO tiene, de fuera, sonando enteras.

    Devuelve una lista de fichas listas para reproducir, cada una con:
      · origen: de dónde salió ('comunidad', 'deezer', 'artistas')
      · de_donde: el artista de la ficha original (para el mensaje)
    """
    casa, oidas = _lo_que_ya_tiene(db, usuario_id)
    candidatos = []

    # 1) COMUNIDAD: lo que más escuchan los DEMÁS. No se puede recomendar
    #    canciones de la biblioteca (esas ya las tiene), así que la comunidad
    #    sirve de SEÑAL: sus artistas favoritos se buscan fuera y de ahí sale
    #    lo que él no tiene. Nunca sale de quién: solo el artista.
    if "comunidad" in incluir:
        for i, artista in enumerate(_artistas_comunidad(db, usuario_id)):
            try:
                sus = fuentes.buscar(artista, limite=8,
                                     incluir=("youtube", "deezer")) or []
            except Exception:
                sus = []
            for c in sus:
                if (c.get("artista") or "").strip() != artista.strip():
                    continue
                if _clave(c) in casa or _clave(c) in oidas:
                    continue
                candidatos.append((18 - i, "comunidad", c))

    # 2) DEEZER: el top del día. Se dice que es de Deezer y se busca entera.
    if "deezer" in incluir:
        try:
            chart = fuentes.top10(limite=25) or []
        except Exception:
            chart = []
        for i, c in enumerate(chart):
            if _clave(c) in casa or _clave(c) in oidas:
                continue
            candidatos.append((25 - i, "deezer", c))

    # 3) ARTISTAS: tus favoritos, canciones suyas que no tienes.
    if "artistas" in incluir:
        for i, artista in enumerate(_perfil_artistas(db, usuario_id)):
            try:
                sus = fuentes.buscar(artista, limite=8,
                                     incluir=("youtube", "deezer")) or []
            except Exception:
                sus = []
            for c in sus:
                if (c.get("artista") or "").strip() != artista.strip():
                    continue
                if _clave(c) in casa or _clave(c) in oidas:
                    continue
                candidatos.append((12 - i, "artistas", c))

    # ---- quitar repetidas, ordenar y resolver a versión entera ----
    candidatos.sort(key=lambda x: -x[0])
    vistos, salida = set(), []
    for _peso, origen, ficha in candidatos:
        if len(salida) >= limite:
            break
        k = _clave(ficha)
        if k in vistos:
            continue
        vistos.add(k)
        entera = resolver_entera(ficha, fuentes)
        if not entera:
            continue          # no se inventa: si no suena entera, no sale
        entera = dict(entera)
        entera["origen"] = origen
        entera["de_donde"] = ficha.get("artista") or ""
        salida.append(entera)
    return salida