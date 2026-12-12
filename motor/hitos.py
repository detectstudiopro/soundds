"""Hitos musicales y calendario musical de SoundDS (fase 2).

Todo se calcula con eventos REALES de la cuenta. Si no hay datos suficientes,
se devuelven listas vacías y se dice por qué: nunca se inventa un hito ni se
le atribuye a nadie una escucha que no ha hecho.

Dos funciones puras, que se pueden probar con datos de mentira:

 * `calendario(db, usuario_id, año)`  → los días con música y cuánto.
 * `hitos(db, usuario_id, año)`       → los hitos que se pueden AFIRMAR.

CONTRATO DE `db`: es la función `_db` del servidor, que acepta entre 1 y 2
argumentos: `db(sql)` o `db(sql, params)`. El artista se saca con un JOIN a
`canciones`, porque `escucha_detalle` no lo guarda.

TIEMPO EFECTIVO: el reproductor manda dos eventos por reproducción, un
`inicio` con la posición de la que parte y un cierre (fin, repetición, salto
o abandono) con la posición final. Contar los segundos de todos los eventos
tal cual duplicaría el tiempo: «seguir escuchando» reanuda a mitad de
canción, manda `inicio` con ese punto y el cierre con la posición total, de
modo que el tramo ya escuchado se contaría dos veces. Por eso `_escuchas()`
apareya cada `inicio` con su cierre y se queda con la diferencia.
"""

_ANIO_VALIDO = ("1900", "2100")

# Cierres de reproducción: el instante en el que el reproductor deja de sonar
# esa canción. Son los únicos eventos que aportan tiempo escuchado.
CIERRES = ("fin", "repeticion", "salto", "abandono")

# De esos, solo estos dos demuestran que la canción volvió a sonar: un salto
# no es una repetición, aunque sí cuente como tiempo oído.
REPETICIONES = ("fin", "repeticion")


def _anio_ok(anio):
    """El año sale de la URL: se valida antes de meterlo en la consulta."""
    if anio is None:
        return None
    t = str(anio).strip()
    if len(t) != 4 or not t.isdigit():
        return None
    return t


def _seg(f):
    """Los segundos de un evento, a cero si vienen rotos."""
    try:
        return float(f.get("segundos") or 0)
    except (TypeError, ValueError):
        return 0.0


def _eventos(db, usuario_id, anio):
    """Los eventos de escucha de UNA cuenta, con su artista.

    `usuario_id` va como parámetro (nunca concatenado en el texto): es lo que
    mantiene el aislamiento entre cuentas."""
    sql = ("SELECT e.cuando AS cuando, e.cancion_id AS cancion_id, "
           "e.segundos AS segundos, e.tipo AS tipo, "
           "COALESCE(c.artista, '') AS artista "
           "FROM escucha_detalle e "
           "LEFT JOIN canciones c ON c.id = e.cancion_id "
           "WHERE e.usuario_id=? ")
    params = [usuario_id]
    if anio:
        sql += "AND substr(e.cuando, 1, 4)=? "
        params.append(anio)
    sql += "ORDER BY e.id"
    return db(sql, tuple(params))


def _escuchas(filas):
    """Lo que se oyó de verdad, un registro por reproducción terminada.

    Apareya cada `inicio` con el cierre que viene después y se queda con la
    diferencia de posiciones: eso es el tiempo efectivo de esa reproducción.

    Un cierre sin `inicio` (la captura se activó a mitad de la canción) se
    cuenta desde cero. Un `inicio` sin cierre (la pestaña se cerró a media
    canción) no se cuenta: mejor faltar que inventar.
    """
    salidas = []
    desde = 0.0
    for f in filas:
        tipo = f.get("tipo")
        if tipo == "inicio":
            desde = _seg(f)
            continue
        if tipo not in CIERRES:
            continue
        seg = _seg(f) - desde
        desde = 0.0
        salidas.append({
            "cuando": f.get("cuando") or "",
            "cancion_id": f.get("cancion_id"),
            "artista": (f.get("artista") or "").strip(),
            "segundos": seg if seg > 0 else 0.0,
            "tipo": tipo,
        })
    return salidas


def calendario(db, usuario_id, anio=None):
    """El calendario musical de una cuenta.

    La intensidad de un día son los minutos REALMENTE oídos ese día (ver
    `_escuchas`), no el tiempo que la aplicación estuvo abierta. Devuelve los
    días con música, el reparto por meses, por hora del día y los tres días
    de más escucha. Sin reproducciones terminadas: `sin_datos` a True y las
    listas vacías."""
    anio = _anio_ok(anio)
    escuchas = _escuchas(_eventos(db, usuario_id, anio))
    por_dia, por_mes, por_hora = {}, {}, {}
    for e in escuchas:
        cuando = e["cuando"]
        if len(cuando) < 10:
            continue
        seg = e["segundos"] / 60.0
        dia = cuando[:10]
        mes = cuando[:7]
        try:
            hora = int(cuando[11:13])
        except Exception:
            hora = None
        d = por_dia.setdefault(dia, {"minutos": 0.0, "eventos": 0})
        d["minutos"] += seg
        d["eventos"] += 1
        m = por_mes.setdefault(mes, {"minutos": 0.0, "eventos": 0})
        m["minutos"] += seg
        m["eventos"] += 1
        if hora is not None:
            h = por_hora.setdefault(hora, {"minutos": 0.0, "eventos": 0})
            h["minutos"] += seg
            h["eventos"] += 1

    dias = sorted(
        [{"fecha": k, "minutos": round(v["minutos"], 1),
          "eventos": v["eventos"]} for k, v in por_dia.items()],
        key=lambda x: x["fecha"])
    meses = sorted(
        [{"mes": k, "minutos": round(v["minutos"], 1),
          "eventos": v["eventos"]} for k, v in por_mes.items()],
        key=lambda x: x["mes"])
    horas = sorted(
        [{"hora": k, "minutos": round(v["minutos"], 1),
          "eventos": v["eventos"]} for k, v in por_hora.items()],
        key=lambda x: x["hora"])
    dias_top = sorted(dias, key=lambda x: -x["minutos"])[:3]

    return {
        "anio": anio or (dias[0]["fecha"][:4] if dias else None),
        "dias": dias,
        "meses": meses,
        "dias_top": dias_top,
        "horas": horas,
        "total_dias": len(dias),
        "total_minutos": round(sum(x["minutos"] for x in dias), 1),
        "sin_datos": not dias,
    }


def hitos(db, usuario_id, anio=None):
    """Los hitos que se pueden AFIRMAR con los datos de esa cuenta.

    Cada hito lleva: qué es, cuándo se consiguió (si se sabe) y con qué
    números. Si falta un requisito, el hito no se inventa: se queda fuera.

    Ningún hito se afirma con una sola escucha: «repetida» exige haber oído
    la canción dos veces y «artista fiel» dos escuchas, porque con un solo
    dato no hay nada que demostrar."""
    anio = _anio_ok(anio)
    filas = _eventos(db, usuario_id, anio)
    escuchas = _escuchas(filas)
    por_cancion, por_artista, por_dia = {}, {}, {}
    total_segundos = 0.0
    for e in escuchas:
        cid = e["cancion_id"]
        if not cid:
            continue
        seg = e["segundos"]
        total_segundos += seg
        c = por_cancion.setdefault(cid, {"oidas": 0, "artista": e["artista"]})
        if e["tipo"] in REPETICIONES:
            c["oidas"] += 1
        artista = e["artista"]
        if artista:
            a = por_artista.setdefault(artista,
                                       {"oidas": 0, "canciones": set()})
            a["oidas"] += 1
            a["canciones"].add(cid)
        cuando = e["cuando"][:10]
        if cuando:
            d = por_dia.setdefault(cuando, {"minutos": 0.0, "eventos": 0})
            d["minutos"] += seg / 60.0
            d["eventos"] += 1

    canciones = {}
    for c in db("SELECT id, titulo, artista, album FROM canciones"):
        canciones[c["id"]] = dict(c)

    salida = []

    # 1. La primera canción escuchada: la que terminó antes. Solo cuenta si
    #    hubo cierre, que es la prueba de que sonó.
    if escuchas:
        primero = min(escuchas, key=lambda e: e["cuando"])
        cid = primero["cancion_id"]
        c = canciones.get(cid, {})
        salida.append({
            "tipo": "primera_cancion",
            "cuando": (primero["cuando"] or "")[:10],
            "titulo": c.get("titulo") or "—",
            "artista": c.get("artista") or primero["artista"],
            "huella": {"veces": 1}})

    # 2. La canción más repetida: la que más veces terminó de sonar. Con
    #    empate no se elige a dedo: se toma la de id más alto, que es un
    #    orden estable y visible.
    repetidas = {k: v for k, v in por_cancion.items() if v["oidas"] >= 2}
    if repetidas:
        cid = max(repetidas, key=lambda k: (repetidas[k]["oidas"], k))
        c = canciones.get(cid, {})
        salida.append({
            "tipo": "cancion_repetida",
            "cuando": None,
            "titulo": c.get("titulo") or "—",
            "artista": c.get("artista") or repetidas[cid].get("artista", ""),
            "huella": {"veces": repetidas[cid]["oidas"]}})

    # 3. El artista fiel: el que más ha sonado. Si empatan en escuchas, gana
    #    el que tiene más canciones distintas escuchadas (oír una sola canción
    #    veinte veces no es ser fiel a un artista) y, si aún así empatan, el
    #    nombre, para que el resultado sea siempre el mismo.
    fieles = {k: v for k, v in por_artista.items() if v["oidas"] >= 2}
    if fieles:
        artista = max(fieles, key=lambda k: (fieles[k]["oidas"],
                                             len(fieles[k]["canciones"]), k))
        salida.append({
            "tipo": "artista_fiel",
            "cuando": None,
            "titulo": artista,
            "artista": artista,
            "huella": {"veces": fieles[artista]["oidas"],
                       "canciones_distintas":
                           len(fieles[artista]["canciones"])}})

    # 4. Día de más escucha: solo si pasa de 5 minutos, que si no es un día
    #    cualquiera y no hay nada que celebrar.
    if por_dia:
        dia = max(por_dia, key=lambda k: por_dia[k]["minutos"])
        minutos = por_dia[dia]["minutos"]
        if minutos >= 5:
            salida.append({
                "tipo": "dia_entero",
                "cuando": dia,
                "titulo": "",
                "artista": "",
                "huella": {"minutos": round(minutos, 1),
                           "eventos": por_dia[dia]["eventos"]}})

    # 5. Horas de escucha: por cada 10 horas cumplidas, un hito.
    horas = total_segundos / 3600.0
    if horas >= 10:
        salida.append({
            "tipo": "horas_de_musica",
            "cuando": None,
            "titulo": "",
            "artista": "",
            "huella": {"horas": round(horas, 1)}})

    return {"hitos": salida, "sin_datos": not salida,
            "eventos_mirados": len(escuchas)}
