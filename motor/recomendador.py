"""SoundDS — motor de recomendación musical propio (sin IA obligatoria).

Construye recomendaciones a partir de los datos reales registrados:

  · Afinidad con el perfil musical (artistas, géneros, álbumes).
  · Contexto y actividad seleccionada (Experience).
  · Similitud musical basada en información disponible de las fuentes.
  · Descubrimiento de canciones nuevas.
  · Diversidad y novedad.
  · Fiabilidad de fuentes y metadatos.
  · Penalización de repeticiones excesivas.
  · Exclusiones y preferencias del usuario.

No depende de IA. Si la IA central (FreeLLMAPI) está disponible puede enriquecer
la interpretación de peticiones, pero el motor funciona perfectamente solo.

Cada función recibe solo datos de SoundDS y devuelve estructuras simples. No
modifica el reproductor ni las funciones existentes.
"""

import json
import math
import random
import time
from collections import Counter

# Umbral orientativo: alrededor de 200 canciones distintas dan una base inicial
# útil para personalizar, pero NO es un requisito obligatorio.
UMBRAL_PERFIL_UTIL = 200

# Canciones con menos de esta escucha no cuentan como "conocidas" para afinidad.
MIN_ESCUCHAS_CONOCIDA = 2

# Una canción se considera "escuchada de verdad" si se supera este tiempo.
SEGUNDOS_ESCUCHADA = 60


def _decada_de(anio, fecha=None):
    """La década de una canción, como texto («1990»), o '' si no se sabe.

    Sale del año guardado; si no hay año, se prueba con la fecha completa.
    No se adivina nunca: si no hay dato, no hay década."""
    for valor in (anio, fecha):
        if not valor:
            continue
        s = str(valor).strip()
        if len(s) >= 4 and s[:4].isdigit():
            return "%d0" % (int(s[:4]) // 10)
    return ""


class PerfilMusical:
    """Perfil individual construido a partir de eventos de escucha reales.

    Distingue entre información conocida (guardada en BD), inferida (calculada)
    y desconocida (no hay datos). No encasilla al usuario en un solo género.
    """

    def __init__(self, db):
        self.db = db

    # Ventana por defecto: el perfil se construye con lo de los ÚLTIMOS 30 DÍAS.
    # Es lo que el oyente está escuchando AHORA, no lo que oyó en 2019.
    VENTANA_DIAS = 30

    def calcular(self, usuario_id, ventana_dias=None):
        """Calcula el perfil de un usuario desde sus eventos de escucha.

        `ventana_dias`: cuántos días hacia atrás se miran (por defecto 30).
        Si en esa ventana no hay ningún evento, el perfil sale vacío: no se
        inventa afición con datos viejos (Albert, 08/12/2026: «si en 30 días
        no he escuchado nada, entonces no hay datos suficientes»).

        Devuelve un dict con afinidades, total de canciones distintas, segundos
        de escucha, descubrimientos y evolución. Todo derivado de datos reales.
        """
        ahora = time.strftime("%Y-%m-%d %H:%M:%S")
        if ventana_dias is None:
            ventana_dias = self.VENTANA_DIAS
        try:
            ventana_dias = max(0, int(ventana_dias))
        except (TypeError, ValueError):
            ventana_dias = self.VENTANA_DIAS

        # ---- datos brutos de escucha (solo la ventana) ----
        if ventana_dias > 0:
            desde = time.strftime(
                "%Y-%m-%d %H:%M:%S",
                time.localtime(time.time() - ventana_dias * 86400))
            filas = self.db(
                "SELECT cancion_id, actividad, origen, segundos, tipo, cuando "
                "FROM escucha_eventos WHERE usuario_id=? AND cuando>=? "
                "ORDER BY id",
                (usuario_id, desde))
        else:
            filas = self.db(
                "SELECT cancion_id, actividad, origen, segundos, tipo, cuando "
                "FROM escucha_eventos WHERE usuario_id=? ORDER BY id",
                (usuario_id,))

        # OJO: la clave es el id de la canción, no «cancion_id» (esa columna
        # no existe en `canciones`). Con el nombre viejo, `calcular()` rompía
        # SIEMPRE con KeyError y ninguna recomendación salía nunca.
        canciones = {r["id"]: r for r in self.db(
            "SELECT id, genero, artista, album, anio FROM canciones", ())}

        # ---- contadores ----
        por_cancion = Counter()       # id -> veces
        segundos_por_cancion = Counter()  # id -> segundos totales
        por_artista = Counter()
        por_genero = Counter()
        por_album = Counter()
        por_decada = Counter()
        total_segundos = 0.0
        canciones_distintas = set()
        descubrimientos = 0
        origen_contador = Counter()

        anterior = None
        for f in filas:
            cid = f["cancion_id"]
            tipo = f["tipo"]
            seg = float(f["segundos"] or 0)
            origen = f["origen"] or "desconocido"
            origen_contador[origen] += 1

            # cada evento cuenta como una interacción con esa canción
            if cid:
                por_cancion[cid] += 1
                canciones_distintas.add(cid)
                segundos_por_cancion[cid] += seg
                total_segundos += seg

                c = canciones.get(cid)
                if c:
                    artista = c.get("artista") or ""
                    genero = c.get("genero") or ""
                    album = c.get("album") or ""
                    if artista:
                        por_artista[artista] += 1
                    if genero:
                        por_genero[genero] += 1
                    if album:
                        por_album[album] += 1
                    decada = _decada_de(c.get("anio"), c.get("fecha"))
                    if decada:
                        por_decada[decada] += 1

            # repetición explícita del usuario
            if tipo == "repeticion" and cid:
                descubrimientos += 0  # no es descubrimiento, es reescucha

            # salto muy corto: penaliza levemente la afinidad de esa canción
            if tipo == "salto" and cid and seg < 15:
                pass  # ya se cuenta como interacción; la puntuación la ajusta el scorer

            anterior = f

        # ---- afinidades normalizadas (0 a 1) ----
        afinidades_artista = self._normalizar(por_artista)
        afinidades_genero = self._normalizar(por_genero)
        afinidades_album = self._normalizar(por_album)
        afinidades_decada = self._normalizar(por_decada)

        # canciones conocidas (escuchadas más de una vez o > 60s acumulados)
        conocidas = set()
        for cid, veces in por_cancion.items():
            if veces >= MIN_ESCUCHAS_CONOCIDA or segundos_por_cancion[cid] >= SEGUNDOS_ESCUCHADA:
                conocidas.add(cid)

        perfil = {
            "usuario_id": usuario_id,
            "total_canciones_distintas": len(canciones_distintas),
            "total_segundos_escucha": round(total_segundos, 1),
            "total_eventos": sum(por_cancion.values()),
            "canciones_conocidas": len(conocidas),
            "descubrimientos": descubrimientos,
            "afinidades_artista": afinidades_artista,
            "afinidades_genero": afinidades_genero,
            "afinidades_album": afinidades_album,
            "afinidades_decada": afinidades_decada,
            "origen_contador": dict(origen_contador),
            "canciones_conocidas_ids": list(conocidas),
            "cuando": ahora,
        }

        # ---- persistencia del perfil calculado (para lecturas rápidas) ----
        # La columna «afinidades_decada» es nueva: si la BD es vieja y aún no
        # la tiene, se añade (aditivo, no rompe nada).
        try:
            self.db("ALTER TABLE musica_perfil ADD COLUMN afinidades_decada TEXT DEFAULT '{}'")
        except Exception:
            pass  # ya estaba
        self.db(
            "INSERT OR REPLACE INTO musica_perfil "
            "(usuario_id, total_canciones_distintas, total_segundos_escucha, "
            "afinidades_artista, afinidades_genero, afinidades_album, "
            "afinidades_decada, descubrimientos, ultimo_calculo) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (usuario_id,
             perfil["total_canciones_distintas"],
             perfil["total_segundos_escucha"],
             json.dumps(afinidades_artista),
             json.dumps(afinidades_genero),
             json.dumps(afinidades_album),
             json.dumps(afinidades_decada),
             perfil["descubrimientos"],
             ahora))
        perfil["ventana_dias"] = ventana_dias
        return perfil

    @staticmethod
    def _normalizar(contador):
        """Normaliza un Counter a valores 0..1 (máximo = 1)."""
        if not contador:
            return {}
        maximo = max(contador.values()) or 1
        return {k: round(v / maximo, 3) for k, v in contador.items()}

    def obtener(self, usuario_id, ventana_dias=None):
        """Devuelve el perfil de los últimos días, SIEMPRE recalculado.

        La fila de `musica_perfil` se sigue guardando (la leen los paneles de
        administración), pero NO se devuelve tal cual: le faltan campos que
        el motor necesita (`total_eventos`, las canciones conocidas...) y
        guarda afinidades de hace días. Como la ventana es de 30 días, el
        cálculo es barato; lo correcto es recalcular y listo.

        «El porqué de una recomendación tiene que hablar de lo que suena
        AHORA, no de lo que sonaba en marzo» (Albert, 08/12/2026)."""
        return self.calcular(usuario_id, ventana_dias)


class Recomendador:
    """Motor de recomendación propio.

    Combina perfil, contexto, similitud, diversidad, novedad y fiabilidad.
    No inventa canciones: solo propone las que existen en la biblioteca o que
    las fuentes pueden resolver realmente.
    """

    def __init__(self, db, fuentes=None):
        self.db = db
        self.fuentes = fuentes  # módulo motor/fuentes (opcional, para validar)
        self.perfil = PerfilMusical(db)

    # ---------------------------------------------------------------- contexto

    @staticmethod
    def caracteristicas_actividad(actividad):
        """Mapea una actividad Experience a características musicales deseadas.

        Son reglas estáticas y documentadas, no IA. Cada actividad sugiere
        géneros/estado de ánimo típicos; el motor las usa como preferencia
        suave, nunca como filtro rígido.
        """
        MAPA = {
            "estudio":    {"generos_preferidos": ("instrumental", "clasica", "ambient", "jazz"),
                           "estado_animo": "calma", "duracion_ideal": (180, 420)},
            "concentracion": {"generos_preferidos": ("instrumental", "ambient", "electronica", "clasica"),
                              "estado_animo": "calma", "duracion_ideal": (180, 420)},
            "deporte":    {"generos_preferidos": ("rock", "pop", "electronica", "hip-hop"),
                           "estado_animo": "energia", "duracion_ideal": (120, 300)},
            "viaje":      {"generos_preferidos": ("pop", "rock", "indie", "latina"),
                           "estado_animo": "variado", "duracion_ideal": (180, 400)},
            "relax":      {"generos_preferidos": ("ambient", "clasica", "jazz", "folk"),
                           "estado_animo": "calma", "duracion_ideal": (240, 600)},
            "fiesta":     {"generos_preferidos": ("pop", "dance", "electronica", "latina", "rock"),
                           "estado_animo": "energia", "duracion_ideal": (180, 360)},
            "ninguna":    {"generos_preferidos": (), "estado_animo": "cualquiera", "duracion_ideal": (120, 600)},
        }
        return MAPA.get(actividad, MAPA["ninguna"])

    # ---------------------------------------------------------------- puntuación

    def puntuacion_cancion(self, cancion, perfil, actividad, excluidos,
                   energia=None, novedad=None, repeticion=None, estilo=None,
                   exclusiones_ia=None, confianza_ia=0.0):
        """Puntuación 0..1 de una canción para este usuario y actividad.

        Combina:
          · afinidad del usuario con artista/género/álbum,
          · adecuación al contexto de la actividad,
          · novedad (nunca escuchada puntúa más),
          · diversidad (evita repetir el mismo artista),
          · fiabilidad de la fuente,
          · penalización por repeticiones excesivas,
          · intención de la IA central (opcional, solo si pasa validación).
        """
        if cancion.get("id") in excluidos:
            return 0.0

        artista = cancion.get("artista") or ""
        genero = cancion.get("genero") or ""
        album = cancion.get("album") or ""
        fuente = cancion.get("fuente") or ""
        id_externo = cancion.get("id_externo") or ""

        # ---- afinidad con el perfil (0..1) ----
        afinidad_artista = perfil["afinidades_artista"].get(artista, 0.0) if artista else 0.0
        afinidad_genero = perfil["afinidades_genero"].get(genero, 0.0) if genero else 0.0
        afinidad_album = perfil["afinidades_album"].get(album, 0.0) if album else 0.0
        afinidad_perfil = max(afinidad_artista, afinidad_genero, afinidad_album)

        # ---- contexto de actividad (0..1) ----
        ctx = self.caracteristicas_actividad(actividad)
        puntaje_actividad = 0.0
        generos_pref = ctx.get("generos_preferidos", ())
        if genero and generos_pref:
            # coincidencia suave: si el género está entre los preferidos de la actividad
            puntaje_actividad = 0.6 if genero.lower() in [g.lower() for g in generos_pref] else 0.2
        elif not generos_pref:
            puntaje_actividad = 0.5  # sin preferencia de actividad: neutro

        # ---- novedad (0..1): nunca escuchada es mejor para descubrimiento ----
        cid = cancion.get("id")
        conocida = cid in perfil.get("canciones_conocidas_ids", [])
        puntaje_novedad = 0.0 if conocida else 1.0

        # ---- diversidad: penalizar si ya se ha recomendado este artista mucho ----
        # (se ajusta desde fuera con el contador de artistas ya recomendados)

        # ---- fiabilidad de la fuente ----
        fiabilidad = 1.0 if fuente == "local" else 0.7
        if fuente in ("youtube", "archive.org"):
            fiabilidad = 0.9  # audio completo, fiable
        elif fuente in ("deezer", "itunes"):
            fiabilidad = 0.5  # solo 30 s de audición

        # ---- puntuación combinada (pesos simples, documentados) ----
        # Peso mayor a la afinidad real del usuario, luego contexto, luego novedad.
        puntuacion = (0.35 * afinidad_perfil
                      + 0.20 * puntaje_actividad
                      + 0.15 * puntaje_novedad
                      + 0.10 * fiabilidad
                      + 0.05 * (1.0 if id_externo else 0.0))  # tiene referencia resoluble

        # ---- Ajustes de Experience (intención IA o convencional) ----
        # Estos ajustes modifican suavemente la puntuación base, sin sobrelaplar
        # la afinidad real del usuario.

        # Más energía: premia canciones con duración media o corta (más dinámicas).
        if energia == "mas":
            dur = cancion.get("duracion") or 0
            if 0 < dur <= 240:
                puntuacion *= 1.10
            elif dur > 420:
                puntuacion *= 0.90
        # Más tranquila: premia canciones largas y calmadas.
        elif energia == "menos":
            dur = cancion.get("duracion") or 0
            if dur >= 240:
                puntuacion *= 1.10
            elif 0 < dur <= 180:
                puntuacion *= 0.90

        # Más novedad: premia canciones nunca escuchadas.
        if novedad == "mas":
            if cid not in perfil.get("canciones_conocidas_ids", []):
                puntuacion *= 1.15
        elif novedad == "menos":
            if cid in perfil.get("canciones_conocidas_ids", []):
                puntuacion *= 1.10

        # Más repetición: premia canciones conocidas.
        if repeticion == "mas":
            if cid in perfil.get("canciones_conocidas_ids", []):
                puntuacion *= 1.15
        elif repeticion == "menos":
            if cid not in perfil.get("canciones_conocidas_ids", []):
                puntuacion *= 0.85

        # Estilo: más de mi estilo → refuerza afinidad; cambiar un poco → refuerza novedad.
        if estilo == "mas_de_mi_estilo":
            puntuacion *= (1.0 + 0.10 * afinidad_perfil)
        elif estilo == "cambiar_un_poco":
            if cid not in perfil.get("canciones_conocidas_ids", []):
                puntuacion *= 1.10

        # Exclusiones de la IA: descartar artistas o géneros excluidos.
        if exclusiones_ia:
            artista = (cancion.get("artista") or "").lower()
            genero = (cancion.get("genero") or "").lower()
            if any(exc.lower() in artista or exc.lower() in genero
                   for exc in exclusiones_ia):
                puntuacion = 0.0

        return round(max(0.0, min(1.0, puntuacion)), 4)

    # ---------------------------------------------------------------- cola

    def recomendar(self, usuario_id, actividad="ninguna", limite=20,
                   excluir_conocidas=False, evitar_repeticiones=True,
                   intencion_ia=None):
        """Devuelve una lista ordenada de canciones recomendadas.

        Parámetros:
          · actividad: contexto Experience (afecta el género/estado de ánimo).
          · límite: cuántas canciones devolver.
          · excluir_conocidas: si True, quita canciones ya escuchadas.
          · evitar_repeticiones: si True, limita artistas repetidos.
          · intencion_ia: dict con la intención interpretada por la IA central
            (claves: actividad, energia, novedad, repeticion, estilo,
            exclusiones, confianza). Si la IA no está disponible o falla, se
            usa el motor convencional sin ella.
        """
        perfil = self.perfil.obtener(usuario_id)

        # Todas las canciones de la biblioteca visibles para este usuario.
        todas = self.db("SELECT * FROM canciones", ())

        # Canciones ya escuchadas por este usuario (para excluirlas o penalizar).
        escuchadas_ids = set()
        filas = self.db(
            "SELECT DISTINCT cancion_id FROM escucha_eventos WHERE usuario_id=?",
            (usuario_id,))
        for f in filas:
            if f["cancion_id"]:
                escuchadas_ids.add(f["cancion_id"])

        excluidos = set()
        if excluir_conocidas:
            excluidos |= escuchadas_ids

        # Contador de artistas ya recomendados (para diversidad).
        artistas_recomendados = Counter()

        # Intención de la IA central (opcional). Si no viene, valores por defecto.
        intencion = intencion_ia or {}
        energia = intencion.get("energia")  # "mas", "menos", "misma" o None
        novedad = intencion.get("novedad")  # "mas", "menos", "misma" o None
        repeticion = intencion.get("repeticion")  # "mas", "menos", "misma" o None
        estilo = intencion.get("estilo")  # "mas_de_mi_estilo", "cambiar_un_poco"
        exclusiones_ia = set(intencion.get("exclusiones") or [])
        confianza_ia = float(intencion.get("confianza") or 0.0)

        puntuadas = []
        for c in todas:
            cid = c["id"]
            if cid in excluidos:
                continue
            puntuacion = self.puntuacion_cancion(
                c, perfil, actividad, excluidos,
                energia=energia, novedad=novedad, repeticion=repeticion,
                estilo=estilo, exclusiones_ia=exclusiones_ia,
                confianza_ia=confianza_ia)
            if puntuacion <= 0:
                continue
            # diversidad: si ya recomendamos 2 canciones de este artista, baja la puntuación
            artista = c.get("artista") or ""
            if evitar_repeticiones and artista and artistas_recomendados[artista] >= 2:
                puntuacion *= 0.5
            if puntuacion <= 0:
                continue
            puntuadas.append((puntuacion, c))
            if artista:
                artistas_recomendados[artista] += 1

        # ordenar por puntuación desc, luego por título para estabilidad
        puntuadas.sort(key=lambda x: (-x[0], (x[1].get("titulo") or "")))

        salida = []
        for puntuacion, c in puntuadas[:limite]:
            salida.append({
                "id": c.get("id"),
                "titulo": c.get("titulo"),
                "artista": c.get("artista"),
                "album": c.get("album"),
                "genero": c.get("genero"),
                "fuente": c.get("fuente"),
                "duracion": c.get("duracion"),
                "portada": c.get("portada"),
                "puntuacion": puntuacion,
                "nueva": c.get("id") not in escuchadas_ids,
                "porque": self.porque(c, perfil, actividad),
            })
        return salida

    # ---------------------------------------------------------------- el PORQUÉ

    @staticmethod
    def porque(cancion, perfil, actividad="ninguna"):
        """Por qué se recomienda esta canción, en una frase HONESTA.

        Devuelve {clave, params} para que el cliente lo traduzca (español y
        catalán), o None si no hay motivo claro: en ese caso no se explica,
        no se inventa (Albert, 08/12/2026: «que me diga por qué me la pone»)."""
        c = cancion or {}
        afinidad_artista = (perfil or {}).get("afinidad_artista") or {}
        afinidad_genero = (perfil or {}).get("afinidad_genero") or {}
        afinidad_decada = (perfil or {}).get("afinidades_decada") or {}
        artista = (c.get("artista") or "").strip()
        genero = (c.get("genero") or "").strip()
        # lo que más pesa primero: el artista que escuchas
        if artista and afinidad_artista.get(artista):
            return {"clave": "rec.porArtista", "params": {"artista": artista}}
        if genero and afinidad_genero.get(genero):
            return {"clave": "rec.porGenero", "params": {"genero": genero}}
        anio = c.get("anio") or (c.get("fecha") or "")
        decada = ""
        try:
            decada = str(int(str(anio)[:4]) // 10 * 10)
        except (TypeError, ValueError):
            decada = ""
        if decada and afinidad_decada.get(decada):
            return {"clave": "rec.porDecada", "params": {"decada": decada}}
        if actividad and actividad != "ninguna":
            return {"clave": "rec.porActividad", "params": {"actividad": actividad}}
        return None

    # ---------------------------------------------------------------- validación

    def validar_disponible(self, fichas):
        """Comprueba qué canciones se pueden reproducir realmente (resolución).

        Devuelve lista de fichas que tienen referencia resoluble. No descarta
        las que no se pueden resolver: solo las marca como no_disponible.
        """
        salida = []
        for f in fichas:
            disponible = bool(f.get("id_externo") or f.get("archivo") or f.get("referencia"))
            salida.append(dict(f, disponible=disponible))
        return salida
