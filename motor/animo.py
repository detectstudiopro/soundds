"""SoundDS — el estado de ánimo (Experience, 4.0).

Entiende cómo estás («estoy apagado», «estoy nervioso», «vengo de la calle con
prisa»…) y arma una cola con lo que ya sabe de ti, ORDENADA para llevarte de
donde estás a donde quieres estar.

Dos reglas que no se negocian:

  1. **Primero el diccionario local, después la IA.** Entender «estoy apagado»
     es cosa de un milisegundo: no se espera a ningún modelo para saberlo. La
     IA (FreeLLMAPI) solo refina si la palabra no está en el diccionario.
  2. **Nada se inventa.** Cada canción sale de la biblioteca REAL y cada
     razón que se cuenta es un número REAL (veces escuchada, género medido).
     Si no hay datos suficientes, se dice con todas las letras (Albert:
     «aún no has escuchado mucha música… pero creo que puedo ayudarte»).

El orden por energía NO es adivinanza: se usa el género que ya tiene la
canción en la biblioteca (una regla pública y probada en tests), no un análisis
que aquí no existe.
"""

import re

# ------------------------------------------------------------------ intención

# Cinco estados, cada uno con lo que busca y por dónde empieza la cola.
ANIMOS = {
    # «estoy apagado, súbeme el ánimo» → empezar por lo que ya te gusta e ir
    # subiendo la energía. Nada de empezar con un cañón.
    "animar": {
        "energia": "subir",
        "actividad": "viaje",
        "generos": ("pop", "rock", "indie", "latina", "electronica"),
        "curva": "subir",
    },
    # «estoy nervioso, tengo una cita importante» → zen, directo y sin picos.
    "calmar": {
        "energia": "baja",
        "actividad": "relax",
        "generos": ("ambient", "clasica", "jazz", "folk", "instrumental"),
        "curva": "bajar",
    },
    # «tengo que estudiar / trabajar» → lo que ya usas para concentrarte.
    "concentrar": {
        "energia": "baja",
        "actividad": "estudio",
        "generos": ("instrumental", "ambient", "clasica", "jazz"),
        "curva": "plana",
    },
    # «vamos arriba, que hoy toca fiesta» → energía alta desde el principio.
    "bailar": {
        "energia": "alta",
        "actividad": "fiesta",
        "generos": ("pop", "dance", "electronica", "latina", "rock"),
        "curva": "plana",
    },
    # Sin estado reconocido: el motor de siempre.
    "neutro": {
        "energia": "cualquiera",
        "actividad": "ninguna",
        "generos": (),
        "curva": "plana",
    },
}

# Vocabulario EN LAS DOS LENGUAS de la app (Albert: català i español).
# Se comprueba por palabra/frase contenida, sin acentos raros.
PALABRAS = {
    # Vocabulario EN LAS DOS LENGUAS (español y català). Se compara sin
    # acentos, se ordenan por longitud y las formas masculinas/femeninas o
    # con interpunto catalán (tranquil·la) van incluidas a mano.
    "animar": (
        # español
        "apagado",
        "apagada",
        "desanimado",
        "desanimada",
        "triste",
        "sin energia",
        "sin ganas",
        "subeme el animo",
        "levantarme el animimo",
        "levantar el animimo",
        "alegrarme",
        "animado",
        "animada",
        "deprimido",
        "deprimida",
        "flojo",
        "floja",
        "hundido",
        "hundida",
        # català
        "apagat",
        "desanimat",
        "trist",
        "sense energia",
        "sense ganes",
        "anima'm",
        "animat",
        "animada",
        "puja'm",
        "alegra'm",
    ),
    "calmar": (
        # español
        "nervioso",
        "nerviosa",
        "nervios",
        "ansioso",
        "ansiosa",
        "ansiedad",
        # cansancio: quien está cansado pide calma (Albert: «estoy cansado,
        # q me ponga algo tranquilo»)
        "cansado",
        "cansada",
        "cansat",
        "agotado",
        "agotada",
        "exhausto",
        "exhausta",
        "calmame",
        "tranquilo",
        "tranquila",
        "relajado",
        "relajada",
        "estresado",
        "estresada",
        "estres",
        "agobiado",
        "agobiada",
        "cita importante",
        "miedo",
        "inquieto",
        "inquieta",
        # català
        "nervios",
        "calma'm",
        "tranquil·la",
        "tranquil·lo",
        "tranquil",
        "relaxat",
        "relaxada",
        "estressat",
        "estressada",
        "agobiat",
        "agobiada",
        "zen",
    ),
    "concentrar": (
        "estudiar",
        "estudi",
        "estudio",
        "trabajar",
        "treballar",
        "concentrar",
        "concentrarme",
        "concentracio",
        "examen",
        "oficina",
        "leer",
        "llegir",
        "escribir",
        "escriure",
        "productivo",
        "productiva",
        "profundo",
        "profunda",
    ),
    "bailar": (
        "fiesta",
        "bailar",
        "ballar",
        "vamos arriba",
        "a tope",
        "a tot",
        "marcha",
        # català: «posa'm algo amb marxa» (Albert, 12/12/2026) — sin esto
        # caía en la IA y el mensaje salía con un diagnóstico («animarte»)
        # en vez de lo pedido.
        "amb marxa",
        "marxa",
        "festa",
        "desfase",
        "euforia",
        "juerga",
        "celebrar",
        "celebrar-ho",
        "energia",
    ),
}


def intencion(texto):
    """Lee la frase y devuelve el ánimo reconocido.

    Devuelve:
      {'animo': 'animar'|'calmar'|'concentrar'|'bailar'|'neutro',
       'palabra': 'nervioso' (lo que coincidió, pruebas y depuración),
       'por_ia': False}

    Palabras compuestas van ANTES en las tuplas: así «cita importante» gana a
    «importante» si algún día existiera.
    """
    if not texto:
        return {"animo": "neutro", "palabra": "", "por_ia": False}
    limpio = _normalizar(texto)
    # Las frases largas primero (más específicas).
    for animo in ("bailar", "calmar", "concentrar", "animar"):
        claves = sorted(PALABRAS[animo], key=len, reverse=True)
        for k in claves:
            if k in limpio:
                return {"animo": animo, "palabra": k, "por_ia": False}
    return {"animo": "neutro", "palabra": "", "por_ia": False}


def intencion_ia(texto):
    """Refina con la IA (FreeLLMAPI) SOLO si el diccionario no entendió nada.

    Si la IA tarda o falla, se queda en «neutro»: nunca bloquea la app. Se
    respeta el mismo contrato de claves que el orquestador ({'animo': ...}).
    """
    if not texto:
        return None
    try:
        from motor.orquestador_ia import interpretar

        r = interpretar(texto, {"actividad": "ninguna"})
    except Exception:
        return None
    if not r or not getattr(r, "valida", False):
        return None
    it = dict(getattr(r, "intencion", {}) or {})
    # La IA solo puede AFINAR el ánimo, no decidir de más: de su respuesta se
    # leen pistas de estado y se traducen al vocabulario propio.
    energia = (it.get("energia") or "").lower()
    actividad = (it.get("actividad") or "").lower()
    if actividad in ("fiesta", "deporte"):
        cand = "bailar"
    elif actividad in ("relax",) or energia == "menos":
        cand = "calmar"
    elif actividad in ("estudio", "concentracion"):
        cand = "concentrar"
    elif energia == "mas":
        cand = "animar"
    else:
        return None
    return {"animo": cand, "palabra": "ia", "por_ia": True}


def reconocer(texto, usar_ia=False):
    """Local primero; IA solo como segunda pasada (opcional, sin bloquear)."""
    loc = intencion(texto)
    if loc["animo"] != "neutro" or not usar_ia:
        return loc
    ia = intencion_ia(texto)
    return ia or loc


# -------------------------------------------------- pedidos expreso directos
# «Ponme música de The Beatles», «quiero música de navidad», «no sé qué
# escuchar, pon música de X»…: el usuario pide algo CONCRETO y eso MANDA
# sobre cualquier ánimo. Se detecta de dos maneras:
#   1. frases hechas («música de X», «canciones de X», «ponme X»…);
#   2. palabras de tema (navidad, verano, gimnasio…) que definen el contexto.
# El artista/tema se busca en la biblioteca real y, si no hay nada, FUERA.

FRASES_PEDIDO = (
    "música de",
    "musica de",
    "música para",
    "musica para",  # es
    "cançons de",
    "cançons per",
    "música de",
    "musica de",  # ca
    "canciones de",
    "cançons de",
    "temas de",
    "temes de",
    "de the",
    "de el grupo",
    "del grupo",  # «de The Beatles»
    "ponme música de",
    "posa'm música de",
    "quiero escuchar",
    "vull escoltar",
    "quiero música",
    "vull música",
    "posa música",
)

# Temas que piden un CONTEXTO (no un artista ni un género): se convierten en
# palabras clave para buscar fuera y en la biblioteca.
TEMAS = {
    "navidad": ("navidad", "nadal", "christmas", "villancicos", "nadales"),
    "verano": ("verano", "estiu", "summer", "playa", "platja"),
    "dormir": ("dormir", "dormir", "lullaby", "cuna", "bressol"),
    "gimnasio": ("gimnasio", "gimnas", "entrenar", "correr", "córrer"),
    "boda": ("boda", "casament", "wedding"),
    "trabajo": ("trabajar", "treballar", "oficina"),
}


def pedido_directo(texto):
    """Saca de la frase el pedido EXPLICITO del usuario, si lo hay.

    Devuelve {} si no hay pedido expreso, o:
      {'artista': 'The Beatles'}  («ponme música de The Beatles»)
      {'tema': 'navidad'}         («quiero música de navidad»)
    El artista NO se inventa: solo se extrae si la frase lo trae entero.
    """
    if not texto:
        return {}
    limpio = _normalizar(texto)
    # primero los TEMAS (más específicos, van antes)
    for tema, claves in TEMAS.items():
        if any(k in limpio for k in claves):
            return {"tema": tema}
    # luego las frases de artista («música de X», «canciones de X»)
    for frase in FRASES_PEDIDO:
        i = limpio.find(frase)
        if i < 0:
            continue
        resto = texto.strip()[i + len(frase) :].strip(" :.,¡!?¿\"'")
        # partículas que quedan colgando al cortar la frase (ca: posa'm…
        # es: la/el/los/la «a» delante del artista…)
        for particula in (
            "a ",
            "e ",
            "la ",
            "el ",
            "los ",
            "les ",
            "un ",
            "una ",
            "de ",
            "del ",
        ):
            if resto.lower().startswith(particula) and len(resto) > len(particula) + 2:
                resto = resto[len(particula) :]
        # mínimo 2 letras y no puede ser una palabra de ánimo
        if len(resto) >= 2 and intencion(resto)["animo"] == "neutro":
            return {"artista": resto[:60]}
    return {}


def _normalizar(texto):
    """Minúsculas y sin adornos: ni acentos ni signos rompen la búsqueda."""
    t = str(texto).lower()
    for a, b in (
        ("á", "a"),
        ("à", "a"),
        ("é", "e"),
        ("è", "e"),
        ("í", "i"),
        ("ï", "i"),
        ("ó", "o"),
        ("ò", "o"),
        ("ú", "u"),
        ("ü", "u"),
        ("ç", "c"),
        ("ñ", "n"),
        ("'", ""),
        ("’", ""),
        ("´", ""),
    ):
        t = t.replace(a, b)
    return t


# ------------------------------------------------------------------- energía

# Regla PÚBLICA y comprobable (tests): qué género pone la energía arriba,
# en medio o abajo. Es una convención del motor, no un dato del usuario.
ENERGIA = {
    "alta": (
        "pop",
        "rock",
        "dance",
        "electronica",
        "latina",
        "hip-hop",
        "reggaeton",
        "indie",
        "metal",
        "punk",
        "disco",
        "funk",
        "electrònica",
        "electrónica",
    ),
    "baja": (
        "clasica",
        "classical",
        "ambient",
        "instrumental",
        "new age",
        "chill",
        "lo-fi",
        "banda sonora",
        "soundtrack",
        "jazz",
        "clàssica",
    ),
}
ENERGIA_MEDIA = (
    "soul",
    "blues",
    "folk",
    "country",
    "r&b",
    "flamenco",
    "ranchera",
    "acustico",
    "acústico",
    "alternativo",
    "balada",
)


def energia_genero(genero):
    """0 = baja, 1 = media, 2 = alta. Sin género → media (1)."""
    g = _normalizar(genero)
    for k in ENERGIA["baja"]:
        if k in g:
            return 0
    for k in ENERGIA["alta"]:
        if k in g:
            return 2
    for k in ENERGIA_MEDIA:
        if k in g:
            return 1
    return 1


# ------------------------------------------------------------ datos reales

# Por debajo de esto no se habla de «tu memoria»: se dice que aún hay pocos
# datos (frase de Albert) y se ayuda con lo que hay en la biblioteca.
MIN_EVENTOS_MEMORIA = 3


def eventos_recientes(db, usuario_id, dias=30):
    """Eventos REALES de escucha de este usuario en la ventana."""
    try:
        fila = db(
            "SELECT COUNT(*) AS n FROM escucha_detalle"
            " WHERE usuario_id=? AND tipo IN ('inicio','fin','repeticion')"
            " AND cuando >= strftime('%s','now', ?)",
            (usuario_id, "-%d day" % int(dias)),
        )
        return int(fila[0]["n"]) if fila else 0
    except Exception:
        return 0


def memoria_suficiente(db, usuario_id, dias=30):
    return eventos_recientes(db, usuario_id, dias) >= MIN_EVENTOS_MEMORIA


def lo_que_se(db, usuario_id, dias=30, limite_artistas=3):
    """LO QUE SÉ DE TI: solo números reales de los últimos `dias` días.

    Sirve para que la app pueda decir *«te conozco: X minutos, N canciones,
    y estos artistas son los tuyos»* — con datos de verdad. Si no hay datos,
    devuelve ceros y el frontal no dice nada (no se inventa ningún artista).
    """
    desde = "-%d day" % int(dias)
    respuesta = {"artistas": [], "minutos": 0, "canciones": 0, "eventos": 0}
    try:
        filas = db(
            "SELECT c.artista AS artista, COUNT(*) AS veces"
            " FROM escucha_detalle e JOIN canciones c ON c.id = e.cancion_id"
            " WHERE e.usuario_id=? AND e.cuando >= strftime('%s','now', ?)"
            "   AND e.tipo IN ('fin','repeticion') AND c.artista <> ''"
            " GROUP BY c.artista ORDER BY veces DESC LIMIT ?",
            (usuario_id, desde, int(limite_artistas)),
        )
        respuesta["artistas"] = [
            {"artista": f["artista"], "veces": int(f["veces"])} for f in filas
        ]
    except Exception:
        pass
    try:
        f = db(
            "SELECT ROUND(SUM(segundos)/60.0) AS minutos,"
            " COUNT(DISTINCT cancion_id) AS canciones"
            " FROM escucha_detalle WHERE usuario_id=?"
            "   AND cuando >= strftime('%s','now', ?)",
            (usuario_id, desde),
        )
        if f:
            respuesta["minutos"] = int(f[0]["minutos"] or 0)
            respuesta["canciones"] = int(f[0]["canciones"] or 0)
    except Exception:
        pass
    respuesta["eventos"] = eventos_recientes(db, usuario_id, dias)
    return respuesta


# ----------------------------------------------------------------- selección


def ordenar(curva, canciones):
    """Ordena la cola poniendo la energía BAJA primero.

    Las dos curvas útiles empiezan por lo suave:
      · «subir» (animar): baja → media → alta, y así se sube poco a poco.
      · «bajar» (calmar): baja → media → alta, pero lo que se busca es que
        NO haya subidones: con mucho género suave la cola queda zen de
        principio a fin.
    «plana» respeta el orden del recomendador (su puntuación real).

    Nunca se empieza con un cañón: es la regla que hace que la cola se pueda
    escuchar con el ánimo como está.
    """
    if curva not in ("subir", "bajar"):
        return list(canciones)
    buckets = {0: [], 1: [], 2: []}
    for c in canciones:
        buckets[energia_genero(c.get("genero"))].append(c)
    return buckets[0] + buckets[1] + buckets[2]


# ----------------------------------------------------------------- selección

# Qué energía acepto de las canciones de FUERA según el ánimo: para calmarse
# no valen cañones, para animarse no valen siestas.
ENERGIAS_PERMITIDAS = {
    "calmar": (0, 1),
    "concentrar": (0, 1),
    "animar": (1, 2),
    "bailar": (1, 2),
    "neutro": (0, 1, 2),
}


def _veces_reales(db, usuario_id, cancion):
    """Veces REALES escuchadas: esta canción y su artista.

    OJO: la mayoría de la música de casa viene SIN género (lo normal en las
    canciones de YouTube), así que el género solo no ordena nada: pesan las
    escuchas reales de ESA canción primero, y las de su artista después con
    tope (desempatan, no mandan sobre la canción favorita)."""
    total = 0
    try:
        f = db(
            "SELECT COUNT(*) AS n FROM escucha_detalle WHERE usuario_id=?"
            " AND cancion_id=? AND tipo IN ('fin','repeticion')",
            (usuario_id, cancion.get("id")),
        )
        total += int(f[0]["n"]) if f else 0
    except Exception:
        pass
    artista = cancion.get("artista") or ""
    if artista:
        try:
            f = db(
                "SELECT COUNT(*) AS n FROM escucha_detalle e"
                " JOIN canciones c ON c.id = e.cancion_id"
                " WHERE e.usuario_id=? AND c.artista=?"
                " AND e.tipo IN ('fin','repeticion')",
                (usuario_id, artista),
            )
            n = int(f[0]["n"]) if f else 0
            total += n if n < 10 else 10
        except Exception:
            pass
    return total


def _razon_de_dentro(db, usuario_id, cancion):
    """Números REALES de por qué está esta canción. Nunca texto inventado."""
    razon = {"tipo": "biblioteca", "veces": 0, "artista": cancion.get("artista") or ""}
    try:
        f = db(
            "SELECT COUNT(*) AS n FROM escucha_detalle WHERE usuario_id=?"
            " AND cancion_id=? AND tipo IN ('fin','repeticion')",
            (usuario_id, cancion.get("id")),
        )
        razon["veces"] = int(f[0]["n"]) if f else 0
    except Exception:
        pass
    if razon["veces"] >= 2:
        razon["tipo"] = "favorita"
    else:
        artista = cancion.get("artista") or ""
        if artista:
            try:
                f = db(
                    "SELECT COUNT(*) AS n FROM escucha_detalle e"
                    " JOIN canciones c ON c.id = e.cancion_id"
                    " WHERE e.usuario_id=? AND c.artista=?"
                    " AND e.tipo IN ('fin','repeticion')",
                    (usuario_id, artista),
                )
                n = int(f[0]["n"]) if f else 0
                if n >= 2:
                    razon["tipo"] = "artista"
                    razon["veces"] = n
            except Exception:
                pass
    genero = cancion.get("genero") or ""
    if razon["tipo"] == "biblioteca" and genero:
        razon["tipo"] = "genero"
        razon["genero"] = genero
    return razon


def _razon_de_fuera(cancion):
    """De fuera no hay datos de escucha: la razón es de dónde viene y qué es."""
    origen = cancion.get("origen") or ""
    artista = cancion.get("de_donde") or cancion.get("artista") or ""
    genero = cancion.get("genero") or ""
    if origen == "pedido":
        # La coló porque el usuario lo pidió expreso: esa es la razón.
        return {"tipo": "pedido", "veces": 0, "artista": artista, "genero": genero}
    if origen:
        tipo = "descubrimiento_" + origen  # comunidad | deezer | artistas
    else:
        tipo = "descubrimiento"
    return {"tipo": tipo, "veces": 0, "artista": artista, "genero": genero}


def memoria_suficiente_local(db, usuario_id, dias=30):
    """Alias claro para el servidor: ¿hay memoria suficiente? (datos reales)"""
    return memoria_suficiente(db, usuario_id, dias)


def razon_de_pedido(db, usuario_id, cancion, pedido):
    """La razón de una canción DENTRO de un pedido expreso.

    Si es del artista pedido, la razón es ese pedido; si es otra cosa (una
    canción que solo coincide por el título), se cuentan sus escuchas reales
    como siempre. Nada inventado."""
    artista = cancion.get("artista") or ""
    pedido_sobre = pedido.get("artista") or pedido.get("tema") or ""
    pedido_n = _normalizar(pedido_sobre)
    if pedido_n and (
        pedido_n in _normalizar(artista)
        or pedido_n in _normalizar(cancion.get("genero") or "")
    ):
        return {
            "tipo": "pedido",
            "veces": 0,
            "artista": pedido_sobre,
            "genero": cancion.get("genero") or "",
        }
    return _razon_de_dentro(db, usuario_id, cancion)


def _de_pedido(db, fuentes, usuario_id, pedido, limite, objetivo=20):
    """La cola de un PEDIDO EXPLICITO del usuario («música de The Beatles»).

    La regla (Albert): la cola debe llegar a 15-20 canciones SIEMPRE que se
    pueda, mezclando lo que ya escuchaste con lo que aún no — y ser SINCERO
    con los números: si solo hay 5 del artista, se dice «solo he encontrado
    5, te he añadido X del mismo estilo».

    1. TU biblioteca: lo del artista/tema que ya tienes (con veces reales).
    2. FUERA: del mismo artista (o del tema), resuelto entero.
    3. Si aún no llega al objetivo: DEL MISMO ESTILO (otras canciones del
       género del artista que ya escuchas, y de fuera).
    """
    artista = (pedido.get("artista") or "").strip()
    tema = pedido.get("tema") or ""
    clave = artista or tema
    if not clave:
        return {}
    clave_n = _normalizar(clave)
    salida = []
    try:
        filas = db(
            "SELECT c.id, c.titulo, c.artista, c.album, c.genero, c.fuente,"
            " c.duracion, c.portada, COUNT(e.id) AS veces"
            " FROM canciones c LEFT JOIN escucha_detalle e"
            "   ON e.cancion_id = c.id AND e.usuario_id = ?"
            "  AND e.tipo IN ('fin','repeticion')"
            " WHERE ? <> '' AND (c.artista LIKE ? OR c.titulo LIKE ?"
            "   OR c.genero LIKE ?)"
            " GROUP BY c.id ORDER BY veces DESC, c.titulo LIMIT ?",
            (
                usuario_id,
                clave_n,
                "%" + clave_n + "%",
                "%" + clave_n + "%",
                "%" + clave_n + "%",
                int(limite),
            ),
        )
        for f in filas or []:
            salida.append(
                {
                    "id": f.get("id"),
                    "titulo": f.get("titulo"),
                    "artista": f.get("artista"),
                    "album": f.get("album"),
                    "genero": f.get("genero"),
                    "fuente": f.get("fuente"),
                    "duracion": f.get("duracion"),
                    "portada": f.get("portada"),
                    "puntuacion": 1.0,
                    "nueva": False,
                    "escuchas_reales": int(f.get("veces") or 0),
                }
            )
    except Exception:
        salida = []
    # (sin return aquí: la búsqueda de fuera y el mismo estilo van después,
    # para llegar al objetivo de 15-20 con su cuenta aparte)
    # fuera: el artista (o el TEMA) se busca en las fuentes, resolviendo
    # entero. Con un tema («navidad») la consulta es el tema mismo: «villan
    # cios de navidad christmas», y la biblioteca de casa rara vez lo tiene.
    # Se busca SIEMPRE que falte para el objetivo (aunque haya de casa):
    # «entre lo que has escuchado ya y lo que aún no» (Albert).
    consulta_fuera = artista or tema
    if fuentes is not None and consulta_fuera:
        try:
            hueco = max(0, objetivo - len(salida))
            candidatos = (
                fuentes.buscar(
                    consulta_fuera,
                    limite=max(hueco * 2, limite),
                    incluir=("youtube", "deezer"),
                )
                or []
            )
            salidas_ids = {str(c.get("id")) for c in salida}
            for ficha in candidatos:
                if len(salida) >= objetivo:
                    break
                # Con artista: solo results de ESE artista. Con tema: se
                # acepta lo que la búsqueda trajo (los títulos ya llevarán
                # el tema — villancicos, christmas…).
                if artista and not (
                    artista.lower() in (ficha.get("artista") or "").lower()
                ):
                    continue
                entera = None
                try:
                    from motor.descubrir import resolver_entera

                    entera = resolver_entera(ficha, fuentes)
                except Exception:
                    entera = None
                if not entera:
                    continue
                entera = dict(entera)
                entera["origen"] = "pedido"
                entera["de_donde"] = artista or tema
                # Las resueltas de FUERA pueden venir SIN id (id: None): si
                # las agrupara por id, TODAS caerían en el mismo saco «None»
                # y solo la primera sobrevivía (fallo real: 38 resueltas →
                # 2 canciones). Sin id, la clave es el título+fuente.
                eid = str(entera.get("id") or "")
                if not eid or eid == "None":
                    # id estable para la cola: el id de YouTube (id_externo)
                    # o, sin él, título normalizado. La ficha ya lleva
                    # id_externo/referencia: el reproductor la resuelve igual
                    # que las de Sorpréndeme.
                    if entera.get("id_externo"):
                        eid = str(entera.get("id_externo"))
                    else:
                        eid = "sin-id:" + _normalizar(entera.get("titulo") or "")[:40]
                    entera["id"] = eid
                if eid in salidas_ids:
                    continue
                salidas_ids.add(eid)
                salida.append(entera)
        except Exception:
            pass
    # 3) DEL MISMO ESTILO: si aún no llega al objetivo, se completa con
    # canciones del MISMO GÉNERO que ya escuchas (de tu biblioteca, con sus
    # veces reales) — y se cuenta aparte para poder ser sincero.
    mismo_estilo = []
    if len(salida) < objetivo:
        try:
            faltan = objetivo - len(salida)
            # el género del pedido: el más común entre lo ya encontrado
            generos = {}
            for c in salida:
                g = c.get("genero")
                if g:
                    generos[g] = generos.get(g, 0) + 1
            genero_top = max(generos, key=generos.get) if generos else ""
            if not genero_top and tema:
                genero_top = tema
            if genero_top:
                g_n = _normalizar(genero_top)
                ya = {str(c.get("id")) for c in salida}
                filas_g = db(
                    "SELECT c.id, c.titulo, c.artista, c.album, c.genero,"
                    " c.fuente, c.duracion, c.portada,"
                    " COUNT(e.id) AS veces"
                    " FROM canciones c LEFT JOIN escucha_detalle e"
                    "   ON e.cancion_id = c.id AND e.usuario_id = ?"
                    "  AND e.tipo IN ('fin','repeticion')"
                    " WHERE c.genero LIKE ? AND c.id NOT IN"
                    "       (SELECT cancion_id FROM escucha_detalle"
                    "         WHERE usuario_id = ?)"
                    " GROUP BY c.id ORDER BY RANDOM() LIMIT ?",
                    (usuario_id, "%" + g_n + "%", usuario_id, faltan),
                )
                for f in filas_g or []:
                    if str(f.get("id")) in ya:
                        continue
                    ya.add(str(f.get("id")))
                    mismo_estilo.append(
                        {
                            "id": f.get("id"),
                            "titulo": f.get("titulo"),
                            "artista": f.get("artista"),
                            "album": f.get("album"),
                            "genero": f.get("genero"),
                            "fuente": f.get("fuente"),
                            "duracion": f.get("duracion"),
                            "portada": f.get("portada"),
                            "puntuacion": 0.8,
                            "nueva": True,
                            "origen": "estilo",
                            "de_donde": genero_top,
                        }
                    )
                # y de FUERA del mismo estilo si aún falta
                if len(mismo_estilo) < faltan and fuentes is not None:
                    faltan = faltan - len(mismo_estilo)
                    try:
                        extra = (
                            fuentes.buscar(
                                genero_top,
                                limite=max(faltan * 2, 10),
                                incluir=("youtube", "deezer"),
                            )
                            or []
                        )
                        for ficha in extra:
                            if len(mismo_estilo) >= faltan:
                                break
                            entera = None
                            try:
                                from motor.descubrir import resolver_entera

                                entera = resolver_entera(ficha, fuentes)
                            except Exception:
                                entera = None
                            if not entera:
                                continue
                            entera = dict(entera)
                            entera["origen"] = "estilo"
                            entera["de_donde"] = genero_top
                            if str(entera.get("id")) in ya:
                                continue
                            ya.add(str(entera.get("id")))
                            mismo_estilo.append(entera)
                    except Exception:
                        pass
        except Exception:
            mismo_estilo = []
    # DEDUP honesto: la MISMA canción puede llegar dos veces (de tu
    # biblioteca y de fuera: «Coldplay - Viva la Vida» de Dan Music es la
    # de casa con otro título). Se queda la PRIMERA (la de casa, que lleva
    # sus veces reales) y la otra fuera. Se compara por título normalizado;
    # si el título ya apareció, es un eco de la misma canción.
    vistos = set()
    vistos_titulo = set()
    todas = []
    for c in salida + mismo_estilo:
        t_n = _normalizar(c.get("titulo") or "")
        a_n = _normalizar(c.get("artista") or "")
        # el título SIN la palabra del artista delante («Coldplay - Viva la
        # Vida» de fuera lleva el artista delante: se corta) para que la
        # versión de casa y la de fuera cuenten como LA MISMA canción
        t_limpio = t_n
        if a_n and t_n.startswith(a_n):
            t_limpio = t_n[len(a_n) :].lstrip(" -—:·")
        k = (t_limpio[:60], a_n[:40])
        if k in vistos or t_limpio[:60] in vistos_titulo:
            continue
        vistos.add(k)
        vistos_titulo.add(t_limpio[:60])
        todas.append(c)
    # La sincera: cuántas del pedido y cuántas del mismo estilo.
    del_pedido = sum(1 for c in todas if c.get("origen") != "estilo")
    return {
        "canciones": todas[:objetivo],
        "del_pedido": del_pedido,
        "del_estilo": len(todas) - del_pedido,
        "objetivo": objetivo,
    }


def _de_fuera(db, fuentes, usuario_id, animo, limite):
    """Canciones que NO tiene, de fuera, enteras y del ánimo que toca.

    Viene de motor/descubrir (comunidad, deezer, artistas): si no suenan
    enteras, no salen. Si `fuentes` no está (pruebas, o el módulo apagado),
    se devuelve vacío sin romper nada.
    """
    if fuentes is None:
        return []
    try:
        from motor.descubrir import descubrir

        salida = descubrir(db, fuentes, usuario_id, limite=limite) or []
    except Exception:
        return []
    permitidas = ENERGIAS_PERMITIDAS.get(animo, (0, 1, 2))
    return [c for c in salida if energia_genero(c.get("genero")) in permitidas]


def seleccion(
    db,
    usuario_id,
    animo,
    limite=10,
    dias_ventana=30,
    fuentes=None,
    con_fuera=True,
    generos_pedidos=None,
    exclusiones=None,
):
    """La cola del ánimo, con sus razones reales.

    Mezcla, en este orden:
      1. TU música (biblioteca real), ordenada de la energía baja a la alta
         para que la subida no pegue un susto;
      2. música de FUERA parecida (comunidad, deezer, tus artistas) cuando
         aún queda hueco, o un par de sorpresas al final si dentro ya hay
         bastante.
    Si no hay memoria suficiente, no se inventa: se devuelve con el aviso
    (`memoria: False`) para que la app lo diga con todas las letras.
    """
    from motor.recomendador import Recomendador

    a = ANIMOS.get(animo, ANIMOS["neutro"])
    rec = Recomendador(db)
    # «Música de la que me gusta» NO es «música que no conozco»: el
    # recomendador prioriza la novedad por su cuenta, y aquí la intención es
    # la CONTRARIA (Albert: «me ponga lo que ya sabe de mí»). Se le dice
    # claro: menos novedad, más de lo escuchado.
    intencion = {"novedad": "menos"} if animo != "neutro" else None
    dentro = rec.recomendar(
        usuario_id,
        actividad=a["actividad"],
        limite=max(limite * 3, 30),
        intencion_ia=intencion,
    )
    if hasattr(rec, "validar_disponible"):
        dentro = rec.validar_disponible(dentro)
    dentro = [c for c in (dentro or []) if c.get("id")]

    # Las candidatas del recomendador NO bastan: su perfil (PerfilMusical)
    # lee `escucha_eventos`, que en producción está VACÍA — todos los eventos
    # reales van a `escucha_detalle`. Con el perfil vacío, todas las canciones
    # empataban y el corte quedaba alfabético (solo salían las de la «A»).
    # Aquí se añaden, PRIMERO, tus canciones más escuchadas de verdad.
    dentro_ids = {str(c.get("id")) for c in dentro}
    escuchadas = []
    try:
        filas = db(
            "SELECT c.id, c.titulo, c.artista, c.album, c.genero, c.fuente,"
            " c.duracion, c.portada, COUNT(*) AS veces"
            " FROM escucha_detalle e JOIN canciones c ON c.id = e.cancion_id"
            " WHERE e.usuario_id=? AND e.tipo IN ('fin','repeticion')"
            " GROUP BY c.id ORDER BY veces DESC LIMIT ?",
            (usuario_id, max(limite * 2, 20)),
        )
        for f in filas or []:
            if str(f.get("id")) in dentro_ids:
                continue
            escuchadas.append(
                {
                    "id": f.get("id"),
                    "titulo": f.get("titulo"),
                    "artista": f.get("artista"),
                    "album": f.get("album"),
                    "genero": f.get("genero"),
                    "fuente": f.get("fuente"),
                    "duracion": f.get("duracion"),
                    "portada": f.get("portada"),
                    "puntuacion": 1.0,
                    "nueva": False,
                    "escuchas_reales": int(f.get("veces") or 0),
                }
            )
    except Exception:
        escuchadas = []
    # Bonus por género del ánimo (dato REAL de la biblioteca, no invención):
    # una canción de jazz cuando pides calmar vale más que otra de pop con la
    # misma puntuación. Si la biblioteca no tiene ningún género del ánimo,
    # esto no cambia nada: se ordena igual.
    # «Lo que ya sabe de mí», ordenado con DATOS REALES: primero lo más
    # escuchado (veces reales del artista/canción), y el género del ánimo
    # desempata a su favor. El orden del recomendador se respeta como
    # desempate final (sort estable). Así «música de la que me gusta» es
    # literalmente la música que ya escuchaste, no la que nunca pusiste.
    generos = tuple(_normalizar(g) for g in a.get("generos") or ())
    # El usuario puede pedir SU género («música latina para una fiesta»):
    # lo que pide expreso MANDA sobre el género del ánimo.
    pedidos = tuple(_normalizar(g) for g in (generos_pedidos or []))
    generos_orden = pedidos or generos
    dentro.sort(
        key=lambda c: (
            -_veces_reales(db, usuario_id, c),  # PRIMERO lo más escuchado
            1
            if any(g in _normalizar(c.get("genero") or "") for g in generos_orden)
            else 0,  # el género del ánimo solo desempata
        ),
    )
    # Mezcla en SERPENTINA (AL FINAL, cuando ya está todo ordenado): tu
    # favorito, uno que encaja con el ánimo, tu siguiente favorito, otro del
    # ánimo… Así la cola SIEMPRE lleva lo tuyo (Albert: «me ponga lo que ya
    # sabe de mí») PERO el ánimo se NOTA: para «nerviosa» se cuelan las
    # tranquilas entre tus favoritas, para «fiesta» las alegres. Sin esto,
    # los tres ánimos daban la misma lista.
    # Cuando el usuario PIDE un género expreso («música latina para una
    # fiesta»), ese pedido MANDA sobre el «ponme mis favoritas»: primero las
    # que encajan con lo que pidió, y las favoritas intercaladas después.
    # Sin pedido expreso, se queda como estaba: favorito, del ánimo, favorito…
    if pedidos:
        encajan = [
            c
            for c in dentro
            if any(g in _normalizar(c.get("genero") or "") for g in generos_orden)
        ]
        resto = [c for c in dentro if c not in encajan]
        mezcla = []
        a_e, a_r = list(encajan), list(resto)
        while a_e or a_r:
            if a_e:
                mezcla.append(a_e.pop(0))
            if a_r:
                mezcla.append(a_r.pop(0))
        dentro = mezcla
    else:
        mezcla = []
        a_fav = list(escuchadas)
        # OJO: comparar por ID, no por dict. Las canciones de `dentro` que
        # ya están en `escuchadas` son dicts DISTINTOS (el recomendador y el
        # SELECT): con `not in escuchadas` no se las encontraba y las tres
        # favoritas salían DOBLE.
        ids_fav = {str(c.get("id")) for c in a_fav}
        a_ani = [c for c in dentro if str(c.get("id")) not in ids_fav]
        while a_fav or a_ani:
            if a_fav:
                mezcla.append(a_fav.pop(0))
            if a_ani:
                mezcla.append(a_ani.pop(0))
        dentro = mezcla

    # NOTA: el «empieza suave» queda como DESempate. Lo que manda es lo que
    # ya escuchaste (Albert: «me ponga lo que ya sabe de mí»): si tus
    # favoritos son de energía alta, salen ellos; la curva solo ordena entre
    # canciones con escuchas parecidas. Ordenar por energía por encima de los
    # datos reales ponía primero jazz que nunca pusiste — justo lo contrario
    # de lo que pide la frase.

    huecos = max(0, limite - len(dentro))
    if not huecos and len(dentro) >= limite:
        huecos = 2  # sitio para dos sorpresas al final, si las hay
    fuera = (
        _de_fuera(db, fuentes if con_fuera else None, usuario_id, animo, huecos)
        if huecos
        else []
    )
    fuera = ordenar(a["curva"], fuera)[:huecos]

    canciones = dentro[:limite] + fuera
    # «Sin X» se respeta AL FINAL, con todo el contenido ya decidido: ni las
    # favoritas ni las del ánimo se libran de una exclusión pedida expreso.
    if exclusiones:
        ex = [_normalizar(e) for e in exclusiones if e]
        if ex:
            canciones = [
                c
                for c in canciones
                if not any(
                    e
                    in _normalizar(
                        (c.get("artista") or "") + " " + (c.get("genero") or "")
                    )
                    for e in ex
                )
            ]
    razones = {}
    for c in canciones:
        clave = str(c.get("id"))
        if clave in razones:
            continue
        if c.get("origen") or not c.get("id"):
            razones[clave] = _razon_de_fuera(c)
        else:
            razones[clave] = _razon_de_dentro(db, usuario_id, c)
    return {
        "animo": animo,
        "curva": a["curva"],
        "canciones": canciones,
        "razones": razones,
        "fuera": len(fuera),
        "eventos_ventana": eventos_recientes(db, usuario_id, dias_ventana),
        "memoria": memoria_suficiente(db, usuario_id, dias_ventana),
        "se_de_ti": lo_que_se(db, usuario_id, dias_ventana),
    }
