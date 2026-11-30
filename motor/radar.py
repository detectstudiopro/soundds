"""Radar musical: el perfil de escucha de UNA cuenta, en seis ejes.

Cada eje es un número de 0 a 1 que sale SOLO de los eventos de escucha
guardados. Ninguno es una medida objetiva de la música: SoundDS no analiza
el audio, así que no sabe si una canción tiene más o menos energía ni a qué
ritmo va. Lo que se mide es el COMPORTAMIENTO de escucha de la cuenta, y lo
que significa cada eje está explicado en los textos de la interfaz
(`radar.eje.<clave>` y `radar.eje.<clave>.explica`).

Reglas, que son las que hacen que esto no invente nada:

  * si un eje no se puede calcular con los datos que hay, se devuelve con
    `disponible: False` y su `motivo`: mejor un radar con un hueco DICHO que
    un radar completo de números inventados;
  * los ejes con denominador cero no dan 0 por defecto: dan «no disponible»,
    porque 0 sería una afirmación («nunca repites») que los datos no hacen;
  * el radar solo se dibuja si hay al menos `MIN_EJES` ejes disponibles:
    con dos puntos un polígono no significa nada.
"""

# Orden estable de los ejes: el radar se dibuja siempre igual para que dos
# cuentas se puedan comparar de un vistazo.
ORDEN = ("variedad", "fidelidad", "repeticion", "descubrimiento",
         "decadas", "generos")

# Referencias de escala para los ejes que cuentan «cuántas cosas distintas».
# NO son límites reales de nada: son la vara con la que se compara.
REF_DECADAS = 6
REF_GENEROS = 8

# Mínimo para que el radar signifique algo.
MIN_CANCIONES = 3
MIN_EJES = 3


def _01(valor):
    """Ajusta a [0, 1] y redondea: lo que se pinta no necesita más."""
    try:
        v = float(valor)
    except (TypeError, ValueError):
        return 0.0
    if v < 0:
        return 0.0
    if v > 1:
        return 1.0
    return round(v, 3)


def radar_desde_memoria(memoria):
    """El radar de una cuenta a partir de su memoria musical.

    `memoria` es lo que devuelve `MemoriaMusical.calcular()`. Devuelve:
      - `ejes`: lista con `clave`, `valor` (0..1), `disponible` y `motivo`;
      - `dibujable`: si hay ejes suficientes para pintar un polígono;
      - `faltan`: los ejes que no se pudieron calcular, con su motivo.

    Sin memoria o sin canciones: `suficiente` a False, para que la interfaz
    enseñe el estado vacío en vez de una estrella de dos puntas."""
    if not memoria:
        return {"suficiente": False, "motivo": "sin_memoria", "ejes": [],
                "faltan": [], "dibujable": False}

    res = memoria.get("resumen") or {}
    comp = memoria.get("comportamiento") or {}
    afin = memoria.get("afinidades") or {}

    canciones = int(res.get("canciones_distintas") or 0)
    eventos = int(res.get("total_eventos") or 0)
    artistas = len(afin.get("artista") or {})
    decadas = len(afin.get("decada") or {})
    generos = len(afin.get("genero") or {})

    ejes = []

    def eje(clave, valor, disponible=True, motivo=""):
        ejes.append({"clave": clave, "valor": _01(valor),
                     "disponible": disponible, "motivo": motivo})

    # 1. Variedad: artistas distintos entre canciones distintas. No puede
    #    pasarse de 1 (una canción, un artista) ni bajar de 0.
    if canciones > 0:
        eje("variedad", artistas / float(canciones))
    else:
        eje("variedad", 0, False, "sin_canciones")

    # 2. Fidelidad: lo que terminó de sonar entre lo que se cerró de una
    #    forma u otra. `parciales` NO entra a propósito: el motor de memoria
    #    lo suma ENCIMA de las completas (una escucha larga cuenta en los
    #    dos), así que meterlo aquí contaría lo mismo dos veces y el eje
    #    saldría siempre por debajo de lo que de verdad pasa. Los abandonos
    #    tampoco: el motor solo los cuenta cuando la fuente informa del
    #    porcentaje, y un eje que depende de eso no sería comparable.
    cierres = (int(comp.get("completas") or 0)
               + int(comp.get("saltos") or 0)
               + int(comp.get("repeticiones") or 0))
    if cierres > 0:
        eje("fidelidad", int(comp.get("completas") or 0) / float(cierres))
    else:
        eje("fidelidad", 0, False, "sin_cierres")

    # 3. Repetición: las veces que se volvió a poner entre todas las escuchas.
    if eventos > 0:
        eje("repeticion", int(comp.get("repeticiones") or 0) / float(eventos))
    else:
        eje("repeticion", 0, False, "sin_eventos")

    # 4. Descubrimiento: canciones nuevas entre todas las distintas.
    pct_nuevas = res.get("pct_nuevas")
    if pct_nuevas is None:
        eje("descubrimiento", 0, False, "sin_datos")
    else:
        eje("descubrimiento", float(pct_nuevas) / 100.0)

    # 5. Décadas: sobre la referencia, no sobre un máximo real.
    if decadas > 0:
        eje("decadas", decadas / float(REF_DECADAS))
    else:
        eje("decadas", 0, False, "sin_decadas")

    # 6. Géneros: sobre la referencia. SoundDS solo sabe el género cuando la
    #    fuente lo da, así que es normal que falte.
    if generos > 0:
        eje("generos", generos / float(REF_GENEROS))
    else:
        eje("generos", 0, False, "sin_generos")

    disponibles = [e for e in ejes if e["disponible"]]
    faltan = [{"clave": e["clave"], "motivo": e["motivo"]}
              for e in ejes if not e["disponible"]]

    return {
        "suficiente": canciones >= MIN_CANCIONES,
        "minimo_canciones": MIN_CANCIONES,
        "minimo_ejes": MIN_EJES,
        "canciones_distintas": canciones,
        "eventos": eventos,
        "dibujable": len(disponibles) >= MIN_EJES,
        "ejes": ejes,
        "faltan": faltan,
    }


# --------------------------------------------------------- radar de descubrimientos
# Mismo contrato que el radar de perfil, pero mide OTRA cosa: cómo de lejos
# llega esta cuenta más allá de lo que ya conocía. No es «mejor» ni «peor»:
# es otra foto. Los ejes no disponibles se declaran con su motivo, igual.
ORDEN_DESCUBRIMIENTO = ("novedad", "exploracion", "amplitud", "profundidad",
                        "retorno", "permanencia")


def radar_descubrimientos(memoria):
    """El radar de descubrimientos a partir de la memoria musical.

    Necesita el bloque `graficas` del resultado (lo calcula
    `MemoriaMusical.calcular()`): sin él, los ejes que dependen del tiempo se
    declaran no disponibles en lugar de inventarse un número.
    """
    if not memoria:
        return {"suficiente": False, "motivo": "sin_memoria", "ejes": [],
                "faltan": [], "dibujable": False}

    res = memoria.get("resumen") or {}
    comp = memoria.get("comportamiento") or {}
    afin = memoria.get("afinidades") or {}
    graficas = memoria.get("graficas") or {}
    descubrimiento = graficas.get("descubrimiento") or {}

    canciones = int(res.get("canciones_distintas") or 0)
    eventos = int(res.get("total_eventos") or 0)
    artistas = len(afin.get("artista") or {})
    decadas = len(afin.get("decada") or {})
    artistas_nuevos = int(descubrimiento.get("artistas_nuevos") or 0)
    permanencia = descubrimiento.get("permanencia")

    ejes = []

    def eje(clave, valor, disponible=True, motivo=""):
        ejes.append({"clave": clave, "valor": _01(valor),
                     "disponible": disponible, "motivo": motivo})

    # 1. Novedad: canciones nuevas entre todas las distintas.
    pct_nuevas = res.get("pct_nuevas")
    if pct_nuevas is None:
        eje("novedad", 0, False, "sin_datos")
    else:
        eje("novedad", float(pct_nuevas) / 100.0)

    # 2. Exploración: artistas que aparecieron por primera vez en el último
    #    periodo, entre todos los artistas que se han escuchado.
    if artistas > 0 and artistas_nuevos >= 0:
        eje("exploracion", artistas_nuevos / float(artistas))
    else:
        eje("exploracion", 0, False, "sin_artistas")

    # 3. Amplitud: décadas distintas sobre la misma referencia del radar de
    #    perfil, para que los dos se lean con la misma vara.
    if decadas > 0:
        eje("amplitud", decadas / float(REF_DECADAS))
    else:
        eje("amplitud", 0, False, "sin_decadas")

    # 4. Profundidad: de las canciones distintas, cuántas se quedaron (se
    #    escucharon más de una vez). Es lo contrario de quemar y pasar.
    if canciones > 0:
        repetidas = int(descubrimiento.get("canciones_repetidas") or 0)
        eje("profundidad", repetidas / float(canciones))
    else:
        eje("profundidad", 0, False, "sin_canciones")

    # 5. Retorno: las veces que se volvió a poner entre todas las escuchas
    #    (el mismo cálculo que el eje «repetición» del radar de perfil, aquí
    #    porque es la otra cara de descubrir mucho).
    if eventos > 0:
        eje("retorno", int(comp.get("repeticiones") or 0) / float(eventos))
    else:
        eje("retorno", 0, False, "sin_eventos")

    # 6. Permanencia: sesiones que llegaron al final entre las que se
    #    cerraron. Solo si la fuente informa del porcentaje de abandono.
    if permanencia is None:
        eje("permanencia", 0, False, "sin_porcentaje")
    else:
        eje("permanencia", float(permanencia) / 100.0)

    disponibles = [e for e in ejes if e["disponible"]]
    faltan = [{"clave": e["clave"], "motivo": e["motivo"]}
              for e in ejes if not e["disponible"]]

    return {
        "suficiente": canciones >= MIN_CANCIONES,
        "minimo_canciones": MIN_CANCIONES,
        "minimo_ejes": MIN_EJES,
        "canciones_distintas": canciones,
        "eventos": eventos,
        "dibujable": len(disponibles) >= MIN_EJES,
        "ejes": ejes,
        "faltan": faltan,
    }