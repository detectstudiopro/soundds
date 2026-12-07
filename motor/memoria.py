"""SoundDS — memoria musical individual (fase 3 de Experience).

Construye el perfil musical de un usuario a partir de sus eventos reales de
escucha (`escucha_detalle` y `escucha_eventos`). Aprende progresivamente y no
encasilla al usuario en gustos pasados: da más peso a lo reciente.

Cada señal tiene un peso diferente:
  - favorito / repetición voluntaria → fuerte indicación de preferencia
  - escucha completa → señal positiva media
  - salto temprano / abandono → señal negativa leve (nunca se interpreta
    automáticamente como rechazo: solo se registra el comportamiento)
  - búsqueda seleccionada → interés explícito
  - descubrimiento (primera vez que se escucha) → señal de apertura

No inventa canciones, artistas ni géneros. Solo procesa lo que existe.
"""

import json
import math
import time
from datetime import date, timedelta
from collections import Counter, defaultdict

from motor.radar import radar_desde_memoria, radar_descubrimientos

# Un descubrimiento = primera vez que se escucha una canción.
# Una canción es «conocida» si se ha escuchado al menos esta cantidad de veces.
MIN_ESCUCHAS_CONOCIDA = 2
# Umbral para considerar una escucha como «prolongada».
SEGUNDOS_PROLONGADOS = 60
# Un salto temprano es abandonarlo antes del 25 %.
UMBRAL_SALTO_TEMPRANO = 0.25
# Pesos por tipo de señal (0..1). Se suman para construir afinidades.
PESO_EVENTO = {
    "inicio": 0.2,
    "fin": 0.7,
    "salto": 0.1,
    "repeticion": 0.9,
    "pausa": 0.3,
    "reanudacion": 0.3,
    "abandono": 0.05,
    "error": 0.0,
}


class MemoriaMusical:
    """Perfil musical extendido de un usuario."""

    def __init__(self, db):
        self.db = db

    # ------------------------------------------------------------------ datos brutos

    def _eventos(self, usuario_id, limite=None):
        """Devuelve todos los eventos de escucha detallada de un usuario."""
        if limite:
            filas = self.db(
                "SELECT * FROM escucha_detalle WHERE usuario_id=? "
                "ORDER BY id DESC LIMIT ?",
                (usuario_id, limite),
            )
        else:
            filas = self.db(
                "SELECT * FROM escucha_detalle WHERE usuario_id=? ORDER BY id",
                (usuario_id,),
            )
        return filas

    def _eventos_antiguos(self, usuario_id):
        """Eventos en la tabla legado `escucha_eventos` (fase 2)."""
        return self.db(
            "SELECT * FROM escucha_eventos WHERE usuario_id=? ORDER BY id",
            (usuario_id,),
        )

    def _canciones(self):
        """Todas las canciones con sus metadatos."""
        return {c["id"]: dict(c) for c in self.db("SELECT * FROM canciones")}

    def _preferencias_expresas(self, usuario_id):
        """Afinidades que el usuario ha indicado explícitamente."""
        filas = self.db(
            "SELECT objeto, tipo, valor FROM musica_preferencia_expresa "
            "WHERE usuario_id=?",
            (usuario_id,),
        )
        expresas = {}
        for f in filas:
            expresas.setdefault(f["objeto"], {})[f["tipo"]] = f["valor"]
        return expresas

    # --------------------------------------------------------------- cálculos base

    def _decada(self, anio):
        if not anio:
            return None
        try:
            return (int(anio) // 10) * 10
        except (ValueError, TypeError):
            return None

    def calcular(self, usuario_id):
        """Calcula el perfil musical completo de un usuario.

        Devuelve un dict con:
          - resumen: totales y métricas globales
          - afinidades: artista, género, álbum, canción, década
          - comportamiento: completas, parciales, saltos, repeticiones
          - actividad: escucha por actividad de Experience
          - evolucion: comparación mes a mes
          - descubrimientos: canciones nuevas escuchadas
          - preferencias_expresas: lo que el usuario ha indicado
        """
        eventos = self._eventos(usuario_id)
        antiguos = self._eventos_antiguos(usuario_id)
        canciones = self._canciones()
        expresas = self._preferencias_expresas(usuario_id)

        # Mezclar eventos detallados (fase 3) y legacy (fase 2).
        # Los detallados tienen más información (porcentaje, duración).
        todos = []
        for e in eventos:
            d = dict(e)
            d["fuente"] = "detalle"
            todos.append(d)
        for e in antiguos:
            d = dict(e)
            d["tipo"] = d.get("tipo") or "inicio"
            d["segundos"] = float(d.get("segundos") or 0)
            d["duracion"] = None
            d["porcentaje"] = None
            d["origen"] = d.get("origen") or "desconocido"
            d["fuente"] = "legado"
            todos.append(d)

        # Ordenar cronológicamente para calcular evolución.
        todos.sort(key=lambda e: e.get("cuando") or "")

        # --- contadores
        por_cancion = Counter()
        segundos_por_cancion = Counter()
        por_artista = Counter()
        por_genero = Counter()
        por_album = Counter()
        por_decada = Counter()
        por_actividad = Counter()
        segundos_por_actividad = Counter()
        por_tipo = Counter()
        por_origen = Counter()
        por_mes = Counter()  # mes -> segundos
        segundos_por_mes = Counter()
        canciones_por_mes = defaultdict(set)  # mes -> {cancion_id}
        # --- gráficas 5.3 y 5.6: intensidad por día y hábitos (hora, día) ---
        por_dia = Counter()  # YYYY-MM-DD -> reproducciones
        segundos_por_dia = Counter()  # YYYY-MM-DD -> segundos
        por_hora = Counter()  # 0..23 -> reproducciones
        segundos_por_hora = Counter()  # 0..23 -> segundos
        por_dia_semana = Counter()  # 0=lunes … 6=domingo
        segundos_por_dia_semana = Counter()
        por_semana = Counter()  # lunes de la semana -> segundos
        primera_por_artista = {}  # artista -> cuándo sonó 1ª vez
        canciones_distintas = set()
        total_eventos = 0
        total_segundos = 0.0
        completas = 0
        parciales = 0
        saltos = 0
        abandono_25 = 0
        abandono_50 = 0
        abandono_75 = 0
        repeticiones = 0
        descubrimientos = 0
        veces_por_cancion = Counter()
        primera_escucha = {}  # cancion_id -> cuando (primera vez)

        for e in todos:
            cid = e.get("cancion_id")
            tipo = (e.get("tipo") or "inicio")[:20]
            seg = float(e.get("segundos") or 0)
            pct = e.get("porcentaje")
            origen = e.get("origen") or "desconocido"
            actividad = e.get("actividad") or "ninguna"
            cuando = e.get("cuando") or ""
            mes = cuando[:7] if cuando else ""

            if cid:
                por_cancion[cid] += 1
                veces_por_cancion[cid] += 1
                segundos_por_cancion[cid] += seg
                canciones_distintas.add(cid)
                total_eventos += 1
                total_segundos += seg
                por_tipo[tipo] += 1
                por_origen[origen] += 1
                por_actividad[actividad] += 1
                segundos_por_actividad[actividad] += seg
                if mes:
                    por_mes[mes] += 1
                    segundos_por_mes[mes] += seg
                    canciones_por_mes[mes].add(cid)

                # ---- gráficas: día, hora y día de la semana ----
                # `cuando` viene como «YYYY-MM-DD HH:MM:SS». Si la fecha no
                # se entiende, esa señal no se cuenta: no se inventa un día.
                if len(cuando) >= 10:
                    dia = cuando[:10]
                    por_dia[dia] += 1
                    segundos_por_dia[dia] += seg
                    try:
                        d = date(int(dia[0:4]), int(dia[5:7]), int(dia[8:10]))
                        dow = d.weekday()  # 0 = lunes
                        por_dia_semana[dow] += 1
                        segundos_por_dia_semana[dow] += seg
                        # lunes de esa semana: agrupa el calendario
                        por_semana[(d - timedelta(days=dow)).isoformat()] += seg
                    except (ValueError, TypeError):
                        pass  # fecha ilegible: se ignora
                    try:
                        hora = int(cuando[11:13])
                        por_hora[hora] += 1
                        segundos_por_hora[hora] += seg
                    except (ValueError, IndexError):
                        pass

                if cid not in primera_escucha:
                    primera_escucha[cid] = cuando

                c = canciones.get(cid)
                if c:
                    artista = c.get("artista") or ""
                    genero = c.get("genero") or ""
                    album = c.get("album") or ""
                    anio = c.get("anio") or ""
                    decada = self._decada(anio)
                    peso = PESO_EVENTO.get(tipo, 0.3)

                    if artista:
                        por_artista[artista] += peso
                        # 1ª vez que sonó este artista: la exploración se
                        # mide sobre esto (radar de descubrimientos, 5.4)
                        if artista not in primera_por_artista:
                            primera_por_artista[artista] = cuando
                    if genero:
                        por_genero[genero] += peso
                    if album:
                        por_album[album] += peso
                    if decada:
                        por_decada[decada] += peso

                    # tipo de comportamiento
                    if tipo == "fin" or (pct is not None and pct >= 100):
                        completas += 1
                    elif tipo == "salto":
                        saltos += 1
                        if pct is not None and pct < UMBRAL_SALTO_TEMPRANO:
                            abandono_25 += 1
                        elif pct is not None and pct < 0.5:
                            abandono_50 += 1
                        elif pct is not None and pct < 0.75:
                            abandono_75 += 1
                    elif tipo == "repeticion":
                        repeticiones += 1
                    elif tipo == "abandono":
                        if pct is not None:
                            if pct < 0.25:
                                abandono_25 += 1
                            elif pct < 0.5:
                                abandono_50 += 1
                            elif pct < 0.75:
                                abandono_75 += 1
                    elif tipo == "inicio" and seg < 15:
                        # inicio muy corto sin fin: posible abandono temprano
                        pass

                # descubrimientos: primera vez que se oye esta canción
                if veces_por_cancion[cid] == 1:
                    descubrimientos += 1

            # escucha prolongada = señal positiva
            if seg >= SEGUNDOS_PROLONGADOS:
                parciales += 1

        # --- afinidades normalizadas (0 a 1)
        def normalizar(counter):
            if not counter:
                return {}
            maximo = max(counter.values()) or 1
            return {
                k: round(v / maximo, 3)
                for k, v in sorted(counter.items(), key=lambda x: x[1], reverse=True)
            }

        afinidades_artista = normalizar(por_artista)
        afinidades_genero = normalizar(por_genero)
        afinidades_album = normalizar(por_album)
        afinidades_decada = normalizar(por_decada)

        # canciones favoritas = más escuchadas y mejor puntuadas
        canciones_ranking = []
        for cid, veces in por_cancion.most_common():
            c = canciones.get(cid, {})
            canciones_ranking.append(
                {
                    "id": cid,
                    "titulo": c.get("titulo", ""),
                    "artista": c.get("artista", ""),
                    "album": c.get("album", ""),
                    "genero": c.get("genero", ""),
                    # Sin la portada, el reproductor y las tarjetas enseñaban el
                    # icono de la app en vez de la carátula de la canción.
                    "portada": c.get("portada", ""),
                    "duracion": c.get("duracion", 0),
                    "veces": veces,
                    "segundos": round(segundos_por_cancion[cid], 1),
                }
            )

        # conocidas vs nuevas
        conocidas = set()
        nuevas = set()
        for cid, veces in veces_por_cancion.items():
            if (
                veces >= MIN_ESCUCHAS_CONOCIDA
                or segundos_por_cancion[cid] >= SEGUNDOS_PROLONGADOS
            ):
                conocidas.add(cid)
            else:
                nuevas.add(cid)

        # evolución mes a mes (últimos 12 meses)
        meses_ordenados = sorted(por_mes.keys())
        evolucion = []
        for m in meses_ordenados[-12:]:
            evolucion.append(
                {
                    "mes": m,
                    "reproducciones": por_mes[m],
                    "segundos": round(segundos_por_mes[m], 1),
                }
            )

        # actividad de Experience
        actividad_detalle = []
        for acto, veces in por_actividad.most_common():
            actividad_detalle.append(
                {
                    "actividad": acto,
                    "reproducciones": veces,
                    "segundos": round(segundos_por_actividad[acto], 1),
                }
            )

        # preferencia nueva vs conocida
        total_con_clasificacion = len(conocidas) + len(nuevas)
        if total_con_clasificacion:
            pct_conocidas = round(len(conocidas) / total_con_clasificacion * 100, 1)
            pct_nuevas = round(len(nuevas) / total_con_clasificacion * 100, 1)
        else:
            pct_conocidas = 0.0
            pct_nuevas = 0.0

        # afinidad de expresión del usuario (sobreescribe suavemente)
        expresas_resumen = {}
        for objeto, tipos in expresas.items():
            for tipo, valor in tipos.items():
                expresas_resumen[f"{objeto}:{tipo}"] = valor

        # ---- gráficas (tarea 5 del encargo) ----
        # Todo se calcula AQUÍ, en el servidor: el navegador solo pinta y no
        # se inventa ningún número. Cada bloque dice cuándo NO se puede dar
        # (fecha ilegible, denominador cero) en vez de rellenar con ceros.
        graficas = self._graficas(
            por_dia,
            segundos_por_dia,
            por_semana,
            por_hora,
            segundos_por_hora,
            por_dia_semana,
            segundos_por_dia_semana,
            por_mes,
            segundos_por_mes,
            canciones_por_mes,
            primera_por_artista,
            veces_por_cancion,
            completas,
            completas + saltos + repeticiones,
            descubrimientos,
        )
        records = self._records(
            por_dia,
            segundos_por_dia,
            por_hora,
            segundos_por_hora,
            por_dia_semana,
            segundos_por_dia_semana,
            veces_por_cancion,
            canciones,
        )

        # El radar se calcula AQUÍ, en el servidor: el navegador solo pinta el
        # SVG y no inventa ningún número (motor/radar.py). Por eso el perfil
        # se guarda en una variable antes de devolverlo.
        resultado = {
            "usuario_id": usuario_id,
            "resumen": {
                "total_eventos": total_eventos,
                "total_segundos_escucha": round(total_segundos, 1),
                "total_minutos": round(total_segundos / 60, 1),
                "canciones_distintas": len(canciones_distintas),
                "canciones_conocidas": len(conocidas),
                "canciones_nuevas": len(nuevas),
                "completas": completas,
                "parciales": parciales,
                "saltos": saltos,
                "abandono_25": abandono_25,
                "abandono_50": abandono_50,
                "abandono_75": abandono_75,
                "repeticiones": repeticiones,
                "descubrimientos": descubrimientos,
                "pct_conocidas": pct_conocidas,
                "pct_nuevas": pct_nuevas,
            },
            "afinidades": {
                "artista": afinidades_artista,
                "genero": afinidades_genero,
                "album": afinidades_album,
                "decada": afinidades_decada,
            },
            "canciones": canciones_ranking[:50],
            "comportamiento": {
                "completas": completas,
                "parciales": parciales,
                "saltos": saltos,
                "repeticiones": repeticiones,
                "abandono_25": abandono_25,
                "abandono_50": abandono_50,
                "abandono_75": abandono_75,
            },
            "actividad": actividad_detalle,
            "evolucion": evolucion,
            "graficas": graficas,
            "descubrimientos_recientes": canciones_ranking[:10],
            "preferencias_expresas": expresas_resumen,
            "origen_contador": dict(por_origen),
            "records": records,
            "cuando": time.strftime("%Y-%m-%d %H:%M:%S"),
        }

        resultado["radar"] = radar_desde_memoria(resultado)
        resultado["radar_descubrimientos"] = radar_descubrimientos(resultado)
        return resultado

    def obtener(self, usuario_id):
        """Devuelve el perfil calculado. Si no hay eventos, devuelve vacío."""
        return self.calcular(usuario_id)

    def top_artistas(self, usuario_id, limite=10):
        perfil = self.calcular(usuario_id)
        return list(perfil["afinidades"]["artista"].items())[:limite]

    def top_generos(self, usuario_id, limite=10):
        perfil = self.calcular(usuario_id)
        return list(perfil["afinidades"]["genero"].items())[:limite]

    def top_canciones(self, usuario_id, limite=10):
        perfil = self.calcular(usuario_id)
        return perfil["canciones"][:limite]

    # ------------------------------------------------------ gráficas (tarea 5)
    # Norma de todas estas funciones: SI NO SE SABE, NO SE INVENTA. Cada
    # bloque devuelve lo que tiene y deja vacío (o con motivo) lo que no,
    # para que la interfaz enseñe el hueco en lugar de rellenarlo con ceros.

    DIAS_CALENDARIO = 56  # 8 semanas: se lee de un vistazo
    HORAS_DIA = 24
    DIAS_SEMANA = 7

    # Nombres de los dias de la semana (lunes = 0, como date.weekday()).
    NOMBRES_DIA = [
        "lunes",
        "martes",
        "miercoles",
        "jueves",
        "viernes",
        "sabado",
        "domingo",
    ]

    def _records(
        self,
        por_dia,
        segundos_por_dia,
        por_hora,
        segundos_por_hora,
        por_dia_semana,
        segundos_por_dia_semana,
        veces_por_cancion,
        canciones,
    ):
        """Rachas y records: dias seguidos escuchando, el dia mas musical,
        la hora sagrada, el dia de la semana campeon y la cancion que mas
        has repetido. Lo que no sale en ningun resumen y a la gente le
        encanta encontrarse (02/12/2026, para el «ano musical»)."""
        rec = {}

        # --- la racha mas larga de dias SEGUIDOS con musica ---
        mejor = (0, "", "")
        racha = 0
        anterior = None
        inicio = ""
        for dia in sorted(por_dia.keys()):
            if por_dia.get(dia, 0) <= 0:
                racha, anterior, inicio = 0, None, ""
                continue
            try:
                d = date.fromisoformat(dia)
            except ValueError:
                continue
            if anterior is not None and (d - anterior).days == 1:
                racha += 1
            else:
                racha, inicio = 1, dia
            anterior = d
            if racha > mejor[0]:
                mejor = (racha, inicio, dia)
        rec["racha_dias"] = mejor[0]
        rec["racha_desde"] = mejor[1]
        rec["racha_hasta"] = mejor[2]

        # --- el dia con mas minutos de musica ---
        if segundos_por_dia:
            dia_top, seg = max(segundos_por_dia.items(), key=lambda kv: kv[1])
            rec["dia_top"] = dia_top
            rec["dia_top_minutos"] = round(seg / 60, 1)
        else:
            rec["dia_top"] = ""
            rec["dia_top_minutos"] = 0.0

        # --- la hora sagrada ---
        if segundos_por_hora and any(segundos_por_hora.values()):
            h, seg = max(segundos_por_hora.items(), key=lambda kv: kv[1])
            rec["hora_top"] = int(h)
            rec["hora_top_minutos"] = round(seg / 60, 1)
        else:
            rec["hora_top"] = -1
            rec["hora_top_minutos"] = 0.0

        # --- el dia de la semana campeon ---
        if segundos_por_dia_semana and any(segundos_por_dia_semana.values()):
            ds, seg = max(segundos_por_dia_semana.items(), key=lambda kv: kv[1])
            rec["dia_semana_top"] = self.NOMBRES_DIA[int(ds) % 7]
            rec["dia_semana_top_minutos"] = round(seg / 60, 1)
        else:
            rec["dia_semana_top"] = ""
            rec["dia_semana_top_minutos"] = 0.0

        # --- la cancion que mas has repetido ---
        if veces_por_cancion:
            cid, veces = max(veces_por_cancion.items(), key=lambda kv: kv[1])
            c = canciones.get(cid, {}) or {}
            rec["cancion_mas_repetida"] = c.get("titulo", "")
            rec["cancion_mas_repetida_artista"] = c.get("artista", "")
            rec["cancion_mas_repetida_portada"] = c.get("portada", "")
            rec["cancion_mas_repetida_veces"] = int(veces)
            rec["cancion_mas_repetida_id"] = cid
        else:
            rec["cancion_mas_repetida"] = ""
            rec["cancion_mas_repetida_artista"] = ""
            rec["cancion_mas_repetida_portada"] = ""
            rec["cancion_mas_repetida_veces"] = 0
            rec["cancion_mas_repetida_id"] = ""

        # --- cuantos dias distintos hubo musica ---
        rec["dias_con_musica"] = sum(1 for v in por_dia.values() if v > 0)
        return rec

    def _graficas(
        self,
        por_dia,
        segundos_por_dia,
        por_semana,
        por_hora,
        segundos_por_hora,
        por_dia_semana,
        segundos_por_dia_semana,
        por_mes,
        segundos_por_mes,
        canciones_por_mes,
        primera_por_artista,
        veces_por_cancion,
        completas,
        cierres,
        descubrimientos,
    ):
        """Todo lo que pintan las gráficas, ya calculado.

        Bloques:
          - `intensidad`: segundos y reproducciones por DÍA (últimas 8 semanas)
            y por SEMANA. El navegador solo coloca cuadraditos.
          - `habitos`: a qué hora y qué días de la semana se escucha.
          - `descubrimiento`: lo que come el radar de descubrimientos.
          - `comparativa`: este mes contra el anterior (para 5.5).
          - `adn`: afinidades ya normalizadas (0..1), máximo 8 por grupo.
        """
        # ---------- intensidad día a día ----------
        # La ventana son LAS ÚLTIMAS 8 SEMANAS CONTADAS DESDE HOY. Antes se
        # anclaba al último día con escucha (`claves[-1]`), así que si hacía
        # unas semanas que no se escuchaba nada el calendario se PARABA en
        # ese día: se veía octubre y noviembre, pero ni rastro del mes en
        # curso (Albert, 07/12/2026: «aquí solo hay el calendario de
        # octubre»). Con hoy como final, los días sin música salen vacíos,
        # que es justo lo que dice la leyenda.
        dias = []
        if por_dia:
            desde = date.today() - timedelta(days=self.DIAS_CALENDARIO - 1)
            for i in range(self.DIAS_CALENDARIO):
                d = (desde + timedelta(days=i)).isoformat()
                dias.append(
                    {
                        "fecha": d,
                        "reproducciones": por_dia.get(d, 0),
                        "segundos": round(segundos_por_dia.get(d, 0.0), 1),
                    }
                )

        # por semana (lunes → domingo), para la vista de mes más alto
        semanas = []
        if por_semana:
            # el mismo anclaje que el calendario: la última semana es la de
            # HOY, no la del último día que se escuchó algo
            desde = date.today() - timedelta(days=self.DIAS_CALENDARIO - 1)
            for i in range(0, self.DIAS_CALENDARIO, 7):
                lunes = (desde + timedelta(days=i)).isoformat()
                total = 0.0
                for j in range(7):
                    total += segundos_por_dia.get(
                        (desde + timedelta(days=i + j)).isoformat(), 0.0
                    )
                semanas.append(
                    {
                        "lunes": lunes,
                        "segundos": round(total, 1),
                        "reproducciones": sum(
                            por_dia.get((desde + timedelta(days=i + j)).isoformat(), 0)
                            for j in range(7)
                        ),
                    }
                )

        # ---------- hábitos: horas y días de la semana ----------
        horas = [por_hora.get(h, 0) for h in range(self.HORAS_DIA)]
        seg_horas = [
            round(segundos_por_hora.get(h, 0.0), 1) for h in range(self.HORAS_DIA)
        ]
        dias_semana = [por_dia_semana.get(d, 0) for d in range(self.DIAS_SEMANA)]
        seg_dias_semana = [
            round(segundos_por_dia_semana.get(d, 0.0), 1)
            for d in range(self.DIAS_SEMANA)
        ]
        # máximo: sirve para escalar la barra sin que dependa del navegador
        max_hora = max(horas) if horas else 0
        max_dia = max(dias_semana) if dias_semana else 0
        mejor_hora = int(horas.index(max_hora)) if max_hora else None
        mejor_dia = int(dias_semana.index(max_dia)) if max_dia else None

        # ---------- descubrimiento ----------
        artistas_nuevos = 0
        ventana_dias = 30
        if primera_por_artista:
            try:
                fechas = [f for f in primera_por_artista.values() if f]
                if fechas:
                    hoy = date.fromisoformat(max(fechas)[:10])
                    limite = (hoy - timedelta(days=ventana_dias)).isoformat()
                    artistas_nuevos = sum(
                        1
                        for f in primera_por_artista.values()
                        if f and f[:10] >= limite
                    )
            except (ValueError, TypeError):
                artistas_nuevos = 0

        canciones_repetidas = sum(
            1 for _, v in veces_por_cancion.items() if v >= MIN_ESCUCHAS_CONOCIDA
        )
        # Permanencia: de todo lo que se cerró de una forma u otra, cuánto
        # llegó al final. Si NADA cerró (o la fuente no informa del
        # porcentaje), no se puede calcular y se declara: un 0 aquí sería
        # afirmar «nunca llegas al final», que los datos no dicen.
        permanencia = None
        if cierres > 0:
            permanencia = round(float(completas) / float(cierres), 3)
        return {
            "intensidad": {
                "dias": dias,
                "semanas": semanas,
                "max_segundos": round(
                    max((d["segundos"] for d in dias), default=0.0), 1
                ),
                "dias_sin_escuchar": sum(1 for d in dias if d["reproducciones"] == 0),
            },
            "habitos": {
                "horas": horas,
                "segundos_horas": seg_horas,
                "max_hora": max_hora,
                "mejor_hora": mejor_hora,
                "dias_semana": dias_semana,
                "segundos_dias_semana": seg_dias_semana,
                "max_dia": max_dia,
                "mejor_dia": mejor_dia,
            },
            "descubrimiento": {
                "artistas_nuevos": artistas_nuevos,
                "ventana_dias": ventana_dias,
                "canciones_repetidas": canciones_repetidas,
                "permanencia": permanencia,
                "nuevas_totales": descubrimientos,
            },
            "comparativa": self._comparativa(
                por_mes, segundos_por_mes, canciones_por_mes
            ),
        }

    def _comparativa(self, por_mes, segundos_por_mes, canciones_por_mes):
        """Este mes contra el anterior, en números crudos (tarea 5.5).

        No hay «tendencia» ni floritura: cantidades y su diferencia, para que
        la interfaz pinte la flecha con lo que de verdad hay. Si solo hay un
        mes con datos, no se compara con nada: se dice.
        """
        if not por_mes:
            return {"mes": None, "anterior": None, "dif": None}
        claves = sorted(por_mes.keys())
        mes, anterior = claves[-1], (claves[-2] if len(claves) >= 2 else None)

        def bloque(m):
            if not m:
                return None
            return {
                "mes": m,
                "reproducciones": por_mes.get(m, 0),
                "segundos": round(segundos_por_mes.get(m, 0.0), 1),
                "canciones": len(canciones_por_mes.get(m, ())),
            }

        actual = bloque(mes)
        previo = bloque(anterior)
        dif = None
        if previo:
            dif = {
                "reproducciones": (actual["reproducciones"] - previo["reproducciones"]),
                "segundos": round(actual["segundos"] - previo["segundos"], 1),
                "canciones": actual["canciones"] - previo["canciones"],
            }
        return {"mes": actual, "anterior": previo, "dif": dif}
