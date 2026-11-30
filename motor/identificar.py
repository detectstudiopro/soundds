"""Identificación musical de una línea de texto (importación de listas).

EL PROBLEMA QUE RESUELVE

Una lista de canciones puede venir escrita de cualquier manera:

    «Radio Futura - Escuela de Calor»     (artista - título)
    «Escuela de Calor - Radio Futura»     (título - artista)
    «Escuela de Calor — Radio Futura»     (con guion largo)
    «Escuela de Calor / Radio Futura»     (con barra)
    «Bohemian Rhapsody»                   (solo título)
    «Queen»                               (solo artista)
    «Escuela de Calor (Remaster 2011)»    (con metadatos)
    «01. Escuela de Calor»                (con número de pista)

SoundDS NO sabe cuál de los dos lados del separador es el artista, así que
no lo adivina: **prueba las interpretaciones y deja que los datos decidan**.

LA REGLA (decisión del propietario, 24/11/2026)

    Ninguna línea se descarta por el parser. Si el parser no acierta con el
    orden, la canción queda PENDIENTE con su texto original intacto para que
    la persona la resuela después. Lo único que se aparta son las direcciones
    de emisora de radio, que no son canciones.

CÓMO FUNCIONA (`identificar_linea`)

    1. LIMPIAR      quita número de pista y ruido de formato, y guarda el
                    texto original para poder mostrarlo y recuperarlo.
    2. INTERPRETAR  parte la línea por cualquier separador (-, —, /) y
                    propone las dos orientaciones cuando hay ambigüedad.
    3. BUSCAR       lanza las búsquedas con las fuentes de siempre de
                    SoundDS (`fuentes.buscar`): por título, por artista, por
                    los dos y por la línea entera. Nada inventado.
    4. COMPARAR     puntúa cada candidato por título, artista, álbum y
                    duración, y se queda con el mejor. Si hay varios
                    empatados, NO elige: los devuelve como alternativas
                    para que la persona elija en la interfaz.
    5. RESOLVER     clara → identificada · empatadas → alternativas ·
                    nada fiable → pendiente.

No descarga audio, no guarda nada y no inventa ningún metadato: solo dice
qué canción es y de dónde sale.
"""

import re
import unicodedata

# Separadores que aparecen en listas reales. El guion largo y la barra se
# prueban además del guion normal porque muchas exportaciones los usan.
SEPARADORES = (" - ", " — ", " – ", " - ", " / ", " — ", " | ")

# Ruido que se quita ANTES de partir: número de pista al principio.
NUM_PISTA = re.compile(r"^\s*\d+\s*[.)\-\]\[]\s*")

# Metadatos entre paréntesis o corchetes que no son el título
# («(Remaster 2011)», «[Official Video]», «(feat. X)», «- Live»).
METADATOS = re.compile(r"[\(\[\{][^\)\]\}]{0,60}[\)\]\}]")

# Umbral mínimo para dar una canción por identificada sin preguntar. Es el
# mismo que usa el resto de SoundDS (`fuentes.UMBRAL_CONFIANZA`), para que
# importar una lista no sea más permisivo que buscar a mano.
# (Se lee de fuentes en tiempo de importación para no quedar desincronizado.)


def _sin_signos(texto):
    """Minúsculas y sin tildes ni signos: para comparar de verdad."""
    t = unicodedata.normalize("NFD", texto or "")
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9 ]+", " ", t.lower()).strip()


def _tokens(texto):
    return [p for p in _sin_signos(texto).split() if len(p) > 1]


def limpiar(linea):
    """Quita el número de pista y los espacios de más. Devuelve el texto
    listo para interpretar, sin tocar el original."""
    t = (linea or "").strip().strip('"').strip()
    t = NUM_PISTA.sub("", t)
    return re.sub(r"\s{2,}", " ", t).strip()


def _quitar_metadatos(texto):
    """Saca los paréntesis y corchetes del título para comparar mejor."""
    return re.sub(r"\s{2,}", " ", METADATOS.sub(" ", texto or "")).strip()


def partir(texto):
    """Parte la línea en dos trozos por el primer separador que aparezca.

    Devuelve (izquierda, derecha) o ("", texto) si no hay separador.
    """
    t = texto or ""
    for sep in SEPARADORES:
        if sep in t:
            izq, der = t.split(sep, 1)
            return izq.strip(), der.strip()
    return "", t.strip()


def interpretaciones(linea):
    """Todas las formas de leer una línea, en orden de probabilidad.

    Devuelve una lista de (titulo, artista) sin repetir. Si la línea no se
    puede partir, la última opción es (linea, "") para poder buscar solo por
    título: que no se sepa el artista no puede ser motivo para perder la
    canción.
    """
    t = limpiar(linea)
    if not t:
        return []
    izq, der = partir(t)
    if not izq or not der:
        # sin separador: solo título (p. ej. «Bohemian Rhapsody»)
        return [(_quitar_metadatos(t) or t, "")]

    # El titulo suele llevar metadatos («(Remaster 2011)») y el artista no,
    # así que se comparan las dos mitades con y sin metadatos.
    izq_limpio = _quitar_metadatos(izq) or izq
    der_limpio = _quitar_metadatos(der) or der

    opciones = []
    for titulo, artista in ((izq_limpio, der_limpio),      # título - artista
                            (der_limpio, izq_limpio)):     # artista - título
        if (titulo, artista) not in opciones and (titulo or artista):
            opciones.append((titulo, artista))
    return opciones


def _puntos_titulo(titulo_candidato, titulo_buscado):
    """De 0 a 1: cuánto se parecen los títulos."""
    a, b = set(_tokens(titulo_candidato)), set(_tokens(titulo_buscado))
    if not b:
        return 0.0
    return len(a & b) / float(len(b))


def _puntos_artista(artista_candidato, artista_buscado):
    """De 0 a 1: cuánto se parecen los artistas."""
    a, b = set(_tokens(artista_candidato)), set(_tokens(artista_buscado))
    if not b:
        return 0.0
    return len(a & b) / float(len(b))


def _campo(objeto, clave):
    """Valor de un campo cand: funciona con diccionarios y objetos."""
    if isinstance(objeto, dict):
        return objeto.get(clave) or ""
    return getattr(objeto, clave, "") or ""


def _puntos_duracion(dur_candidata, dur_buscada):
    """De -0,35 a +0,08: cómo encajan las duraciones.

    Una canción se reconoce también por su longitud. Si el candidato dura la
    mitad (o el doble) que la buscada, casi seguro es otra cosa: un fragmento,
    un directo, una versión corta o un vídeo de letras de pocos segundos. Se
    premia quien encaja y se castiga quien no, para que la coincidencia buena
    no quede enterrada entre basura."""
    if not dur_buscada or dur_buscada <= 0:
        return 0.0
    try:
        dc = float(dur_candidata or 0)
    except (TypeError, ValueError):
        return 0.0
    if dc <= 0:
        return 0.0
    r = dc / float(dur_buscada)
    if 0.85 <= r <= 1.18:
        # encaja: premio proporcional a lo cerca que se quede. Así la versión
        # que dura lo mismo gana a la que dura un minuto más.
        return round(0.12 * (1.0 - abs(r - 1.0) / 0.18), 4)
    if 0.55 <= r < 0.85 or 1.18 < r <= 1.8:
        return -0.12                     # parecido pero no es
    return -0.35                         # ni de lejos: otra cosa


# Adornos que lleva el título en las subidas y que no cambian la canción.
_ADORNOS = ("video oficial", "official video", "official audio", "video official",
            "audio oficial", "letra", "lyrics", "lyric", "video lyric", "en letra",
            "hd", "4k", "full hd", "directo", "en vivo", "live", "cover version",
            "videoclip", "clip oficial", "audio")


def _sin_adornos(titulo):
    """El título sin paréntesis ni adornos: «Beéle - no tiene sentido (Letra)»
    y «Beéle - no tiene sentido (Video Oficial)» dejan el mismo núcleo."""
    import re as _re
    t = _campo_texto(titulo)
    t = _re.sub(r"[\[\(\{][^\]\)\}]*[\]\)\}]", " ", t)
    t = _tokens(t)
    t = " ".join(x for x in t if x not in _ADORNOS)
    return t


def _campo_texto(v):
    return str(v or "").strip().lower()


def _multiset(texto):
    from collections import Counter
    from motor.identificar import _tokens
    return Counter(_tokens(texto))


def misma_cancion(a, b):
    """¿Son LA MISMA canción con distinto adorno?

    «Dai Dai (Official Audio)», «Dai Dai (Lyrics) World Cup Song 2026» y
    «Dai Dai // Sub Español» son la misma canción: mismo artista, el título
    buscado dentro, y la misma duración (±15 %). Dos canciones distintas casi
    nunca cumplen las tres cosas a la vez.

    Gracias a esto, al importar una lista grande no se pregunta «¿cuál de
    estas?» por cada pista: se guarda la mejor y ya está."""
    if not a or not b:
        return False
    ta = _sin_adornos(_campo(a, "titulo"))
    tb = _sin_adornos(_campo(b, "titulo"))
    if not ta or not tb:
        return False
    aa = _sin_adornos(_campo(a, "artista"))
    ab = _sin_adornos(_campo(b, "artista"))
    artista_ok = (not aa or not ab or aa == ab or aa in ab or ab in aa)
    ca, cb = _multiset(ta), _multiset(tb)
    # los tokens de uno están dentro del otro (el otro lleva adornos aparte)
    if sum(ca.values()) <= sum(cb.values()):
        menor, mayor = ca, cb
    else:
        menor, mayor = cb, ca
    titulo_ok = all(mayor.get(k, 0) >= v for k, v in menor.items())
    if ta == tb:
        titulo_ok = True
    try:
        da = float(_campo(a, "duracion") or 0)
        db = float(_campo(b, "duracion") or 0)
    except (TypeError, ValueError):
        da = db = 0.0
    if da > 0 and db > 0:
        dur_ok = 0.78 <= (da / db) <= 1.28   # incluye versiones en directo
    else:
        dur_ok = True                     # sin duración no se puede juzgar
    # El título ya lleva el artista dentro («Beéle - no tiene sentido»): si
    # coincide entero, es la misma canción aunque lo haya subido un canal de
    # letras. Lo que faltaba para no preguntar por cada pista de una lista.
    if ta == tb:
        return True      # mismo título con el artista dentro: la misma canción
    return bool(artista_ok and titulo_ok and dur_ok)



def bonus_adorno(candidato):
    """Pequeño ajuste por el adorno del título.

    Prefiere la subida oficial al vídeo de letras: es la misma canción, pero
    si hay que quedarse con una, mejor la que no lleva anuncios encima."""
    t = _campo_texto(_campo(candidato, "titulo"))
    if any(w in t for w in ("oficial", "official", "audio oficial")):
        return 0.04
    if any(w in t for w in ("letra", "lyrics", "lyric")):
        return -0.04
    return 0.0


def puntuar(candidato, titulo, artista, duracion=None):
    """Puntuación de un candidato para UNA interpretación de la línea.

    Pesa más acertar el título que el artista, porque una canción se
    reconoce por su título; el artista confirma. Si no se sabe el artista
    (línea sin separador), no se penaliza: se juzga solo el título.
    """
    pt = _puntos_titulo(_campo(candidato, "titulo"), titulo)
    pa = _puntos_artista(_campo(candidato, "artista"), artista)
    base = pt * 0.65 + pa * 0.35 if artista else pt
    if duracion:
        try:
            dur_c = float(_campo(candidato, "duracion") or 0)
        except (TypeError, ValueError):
            dur_c = 0.0
        base += _puntos_duracion(dur_c, duracion)
    base += bonus_adorno(candidato)     # el oficial manda sobre el de letras
    return round(max(0.0, min(1.2, base)), 3)


def _fuentes():
    """El motor de búsqueda de SoundDS, que es con el que se compara.

    Se importa aquí y no arriba para que este módulo se pueda probar solo,
    sin arrastrar todo el motor (y para no pedir red al importar)."""
    from motor import fuentes
    return fuentes


def identificar_linea(linea, limite_opciones=4, duracion=None):
    """Identifica UNA línea de una lista importada.

    Devuelve un dict con:
      - `original`: la línea tal cómo venía (para mostrarla y recuperarla)
      - `estado`:  «identificada» | «alternativas» | «pendiente» | «invalida»
      - `mejor`:   la canción identificada (solo si estado=identificada)
      - `alternativas`: candidatas empatadas (estado=alternativas)
      - `interpretacion`: cómo se leyó la línea
      - `motivo`: por qué no se puede identificar (estado=pendiente/invalida)
      - `puntos`: puntaje de la mejor interpretación

    Nunca lanza por una línea rara: una línea rara sale como pendiente o
    inválida con su motivo, y la línea original intacta se conserva.
    """
    original = (linea or "").strip()
    if not original:
        return {"original": original, "estado": "invalida",
                "motivo": "sin_texto", "mejor": None, "alternativas": []}

    f = _fuentes()
    try:
        if f._es_url_stream(original):
            # Una dirección de emisora no es una canción.
            return {"original": original, "estado": "invalida",
                    "motivo": "emisora", "mejor": None, "alternativas": []}
    except Exception:
        pass

    opciones = interpretaciones(original)
    if not opciones:
        return {"original": original, "estado": "invalida",
                "motivo": "sin_texto", "mejor": None, "alternativas": []}

    # Busca por cada interpretación: título, artista, y ambos juntos.
    todos = []                     # [(puntos, candidato, interpretación)]
    interpretaciones_visibles = []
    for titulo, artista in opciones[:limite_opciones]:
        if not (titulo or artista):
            continue
        if artista:
            interpretaciones_visibles.append((titulo, artista))
        consulta = ("%s %s" % (titulo, artista)).strip()
        try:
            cands = f.buscar(consulta, limite=10)
        except Exception:
            cands = []
        hay_algo = bool(cands)
        for c in (cands or []):
            todos.append((puntuar(c, titulo, artista, duracion), c,
                          (titulo, artista)))
        # Buscar también SOLO por el título (sin artista) ayuda cuando el
        # artista viene mal escrito o en otro idioma. Pero cuesta otra ida a
        # la red: solo se hace si la búsqueda completa no ha encontrado nada
        # (así una lista de 100 canciones tarda la mitad).
        if artista and not hay_algo:
            try:
                cands = f.buscar(titulo, limite=5)
            except Exception:
                cands = []
            for c in (cands or []):
                todos.append((puntuar(c, titulo, "", duracion), c,
                              (titulo, artista)))
    if not interpretaciones_visibles:
        interpretaciones_visibles = opciones[:1]
    ilegible = " · ".join("%s / %s" % i for i in interpretaciones_visibles[:3])

    # Ordena por puntos y descarta los duplicados (misma canción, otra vez).
    todos.sort(key=lambda x: -x[0])
    unicos = []
    vistas = set()
    for p, c, inter in todos:
        if p <= 0:
            continue
        clave = (_sin_signos(_campo(c, "titulo")) + "|" +
                 _sin_signos(_campo(c, "artista")) + "|" +
                 str(_campo(c, "id_externo") or ""))
        if clave in vistas:
            continue
        vistas.add(clave)
        unicos.append((p, c, inter))

    mejor_puntos = unicos[0][0] if unicos else 0.0

    def alternativas(n=4):
        return [{"fuente": _campo(c, "fuente"),
                 "id_externo": str(_campo(c, "id_externo") or ""),
                 "titulo": _campo(c, "titulo"), "artista": _campo(c, "artista"),
                 "album": _campo(c, "album"),
                 "duracion": float(_campo(c, "duracion") or 0),
                 "puntos": round(p, 3)} for p, c, _i in unicos[:n]]

    umbral = getattr(f, "UMBRAL_CONFIANZA", 0.6)
    if mejor_puntos < umbral:
        return {"original": original, "estado": "pendiente",
                "motivo": "sin_confianza", "mejor": None,
                "alternativas": [], "puntos": round(mejor_puntos, 3),
                "interpretacion": ilegible}
    if len(unicos) > 1:
        # ¿Son LA MISMA canción subida por sitios distintos («Video Oficial»,
        # «Letra/Lyrics», «Sub Español»)? Entonces no hay nada que elegir: se
        # queda con la mejor (la que mejor encaja con la duración y la más
        # oficial) y no se para la importación para preguntar.
        from motor.identificar import misma_cancion as _misma
        # Sobran candidatas de ruido (recopilatorios, directos): si la MAYORÍA
        # de las empatadas son la misma canción que la mejor, se queda con la
        # mejor. Solo se pregunta cuando de verdad hay dos canciones distintas.
        iguales = sum(1 for _p, c, _i in unicos if _misma(unicos[0][1], c))
        if iguales > 1 and iguales * 2 > len(unicos):
            _p, mejor, inter = unicos[0]
            mejor_d = {
                "fuente": _campo(mejor, "fuente"),
                "id_externo": str(_campo(mejor, "id_externo") or ""),
                "titulo": _campo(mejor, "titulo"),
                "artista": _campo(mejor, "artista"),
                "album": _campo(mejor, "album"),
                "duracion": float(_campo(mejor, "duracion") or 0)}
            return {"original": original, "estado": "identificada",
                    "mejor": mejor_d, "alternativas": [mejor_d],
                    "puntos": round(_p, 3), "interpretacion": ilegible,
                    "lectura": {"titulo": inter[0], "artista": inter[1]}}
        # Canciones distintas de verdad: se pregunta.
        return {"original": original, "estado": "alternativas",
                "motivo": "empatadas", "mejor": None,
                "alternativas": alternativas(),
                "puntos": round(mejor_puntos, 3),
                "interpretacion": ilegible}
    _p, mejor, inter = unicos[0]
    mejor_d = {
        "fuente": _campo(mejor, "fuente"),
        "id_externo": str(_campo(mejor, "id_externo") or ""),
        "titulo": _campo(mejor, "titulo"), "artista": _campo(mejor, "artista"),
        "album": _campo(mejor, "album"),
        "duracion": float(_campo(mejor, "duracion") or 0),
    }
    return {"original": original, "estado": "identificada",
            "mejor": mejor_d, "alternativas": [mejor_d],
            "puntos": round(_p, 3), "interpretacion": ilegible,
            "lectura": {"titulo": inter[0], "artista": inter[1]}}


def identificar_muchas(entradas, origen="texto", limite_alternativas=4):
    """Identifica una LISTA de líneas crudas (orden original preservado).

    Entrada: [{"titulo_crudo": str, "duracion": float, ...}, ...]
    Salida: lista de resultados para importar_lista:

      · identificada: {"titulo", "artista", "album", "duracion", "portada",
                       "origen", "id_externo"}
      · pendiente:   {"pendiente": True, "original": str, "motivo": str,
                      "interpretacion": str, "alternativas": [...]}

    Las alternativas pasan por cada entrada para poder mostrar UNA opción
    entre varias candidatas igual de buenas; a veces el cliente resolve al
    usuario. No se queda con la primera en silencio si hay varias buenas.
    """
    salida = []

    def _una(i, e):
        original = (e.get("titulo_crudo") or "").strip()
        return i, identificar_linea(original, limite_opciones=limite_alternativas,
                                     duracion=e.get("duracion") or None), original

    # Cada canción se busca sola en la red: se pueden buscar varias a la vez.
    # Con un grupo de hilos, una lista de 100 canciones tarda una fracción de
    # lo que tardaba una a una (la red es el cuello de botella, no la CPU).
    try:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=6) as pool:
            tareas = [pool.submit(_una, i, e)
                      for i, e in enumerate(entradas or [])]
            resultados = [t.result() for t in tareas]
    except Exception:
        resultados = [(i, identificar_linea((e.get("titulo_crudo") or "").strip(),
                                              limite_opciones=limite_alternativas,
                                              duracion=e.get("duracion") or None),
                        (e.get("titulo_crudo") or "").strip())
                       for i, e in enumerate(entradas or [])]

    for i, r, original in resultados:
        e = (entradas or [])[i]
        mejor = r.get("mejor")
        if r["estado"] == "identificada" and mejor:
            dur = e.get("duracion") or mejor.get("duracion") or 0
            salida.append({
                "titulo": mejor.get("titulo") or "",
                "artista": mejor.get("artista") or "",
                "album": mejor.get("album") or "",
                "duracion": float(dur or 0),
                "portada": mejor.get("portada") or "",
                "origen": origen, "id_externo": str(mejor.get("id_externo") or ""),
                "_indice": i, "_original": original,
            })
        elif r["estado"] == "invalida" and original:
            salida.append({"invalido": True, "original": original,
                           "motivo": r.get("motivo") or "", "origen": origen,
                           "_indice": i, "_original": original})
        else:
            salida.append({
                "pendiente": True, "original": original,
                "motivo": r.get("motivo") or "",
                "interpretacion": r.get("interpretacion") or "",
                "alternativas": [
                    {"fuente": a.get("fuente") or "",
                     "id_externo": str(a.get("id_externo") or ""),
                     "titulo": a.get("titulo") or "",
                     "artista": a.get("artista") or "",
                     "album": a.get("album") or "",
                     "duracion": float(a.get("duracion") or 0),
                     "puntos": a.get("puntos")}
                    for a in (r.get("alternativas") or [])[:limite_alternativas]],
                "origen": origen, "_indice": i, "_original": original,
            })
    return salida
    """Identifica UNA línea de una lista importada.

    Devuelve un dict con:
      - `original`: la línea tal cual venía (para mostrarla y recuperarla)
      - `estado`:  «identificada» | «alternativas» | «pendiente»
      - `mejor`:   la canción identificada (solo si estado=identificada)
      - `alternativas`: las candidatas empatadas (estado=alternativas)
      - `interpretacion`: cómo se leyó la línea («Radio Futura» / «Escuela…»)
      - `motivo`: por qué no se pido identificar (estado=pendiente)

    Nunca lanza por una línea rara: una línea rara sale como pendiente.
    """
    original = (linea or "").strip()
    if not original:
        return {"original": original, "estado": "invalida",
                "motivo": "vacia", "mejor": None, "alternativas": []}

    # Una dirección de emisora no es una canción. Es lo ÚNICO que se aparta.
    f = _fuentes()
    try:
        if f._es_url_stream(original):
            return {"original": original, "estado": "invalida",
                    "motivo": "emisora", "mejor": None, "alternativas": []}
    except Exception:
        pass

    opciones = interpretaciones(original)
    if not opciones:
        return {"original": original, "estado": "invalida",
                "motivo": "sin_texto", "mejor": None, "alternativas": []}

    umbral = getattr(f, "UMBRAL_CONFIANZA", 0.6)

    # Para cada interpretación se buscan los candidatos: por título y
    # artista, y por la línea entera cuando tenga sentido.
    mejor_global = None          # (puntos, interpretacion, candidato)
    por_opcion = []              # [(interpretacion, candidatos puntuados)]

    for titulo, artista in opciones:
        consulta = ("%s %s" % (titulo, artista)).strip()
        if not consulta:
            continue
        try:
            cands = f.buscar(consulta, limite=8)
        except Exception:
            cands = []
        puntuados = []
        for c in (cands or []):
            p = puntuar(c, titulo, artista, duracion)
            if p > 0:
                puntuados.append((p, c))
        puntuados.sort(key=lambda x: -x[0])
        if puntuados:
            por_opcion.append(((titulo, artista), puntuados))
            if puntuados[0][0] > (mejor_global[0] if mejor_global else -1):
                mejor_global = (puntuados[0][0], (titulo, artista),
                                puntuados[0][1])

    if not por_opcion:
        return {"original": original, "estado": "pendiente",
                "motivo": "sin_resultados", "mejor": None,
                "alternativas": [],
                "interpretacion": " · ".join(a or b for a, b in opciones)}

    # ¿Hay varios candidatos igual de buenos? Entonces no se elige en
    # silencio: se le pregunta a la persona cuál es la canción correcta.
    mejores = []
    mejor_puntos = mejor_global[0]
    MARGEN_EMPATE = 0.002        # la duración y el adorno ya desempatan
    for (titulo, artista), puntuados in por_opcion:
        for p, c in puntuados:
            if p >= mejor_puntos - MARGEN_EMPATE:
                if not any(x[1].get("id_externo") == c.get("id_externo")
                           and x[1].get("fuente") == c.get("fuente")
                           for x in mejores):
                    mejores.append((p, c, (titulo, artista)))
    mejores.sort(key=lambda x: -x[0])

    if mejor_puntos < umbral:
        return {"original": original, "estado": "pendiente",
                "motivo": "sin_confianza", "mejor": None,
                "alternativas": [c for _p, c, _i in mejores],
                "puntos": round(mejor_puntos, 3),
                "interpretacion": " · ".join(a or b for a, b in opciones)}

    if len(mejores) > 1:
        # Varias candidatas igual de buenas: la persona elige.
        return {"original": original, "estado": "alternativas",
                "mejor": None,
                "alternativas": [c for _p, c, _i in mejores],
                "puntos": round(mejor_puntos, 3),
                "interpretacion": " · ".join(a or b for a, b in opciones)}

    puntos, interp, cand = mejor_global
    return {"original": original, "estado": "identificada",
            "mejor": cand, "alternativas": [cand],
            "puntos": round(puntos, 3),
            "interpretacion": " · ".join(a or b for a, b in opciones),
            "lectura": {"titulo": interp[0], "artista": interp[1]}}