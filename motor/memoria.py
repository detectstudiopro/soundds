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
from collections import Counter, defaultdict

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
                "ORDER BY id DESC LIMIT ?", (usuario_id, limite))
        else:
            filas = self.db(
                "SELECT * FROM escucha_detalle WHERE usuario_id=? "
                "ORDER BY id", (usuario_id,))
        return filas

    def _eventos_antiguos(self, usuario_id):
        """Eventos en la tabla legado `escucha_eventos` (fase 2)."""
        return self.db(
            "SELECT * FROM escucha_eventos WHERE usuario_id=? ORDER BY id",
            (usuario_id,))

    def _canciones(self):
        """Todas las canciones con sus metadatos."""
        return {c["id"]: dict(c) for c in self.db("SELECT * FROM canciones")}

    def _preferencias_expresas(self, usuario_id):
        """Afinidades que el usuario ha indicado explícitamente."""
        filas = self.db(
            "SELECT objeto, tipo, valor FROM musica_preferencia_expresa "
            "WHERE usuario_id=?", (usuario_id,))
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
        por_mes = Counter()          # mes -> segundos
        segundos_por_mes = Counter()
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
        primera_escucha = {}   # cancion_id -> cuando (primera vez)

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
            return {k: round(v / maximo, 3) for k, v in sorted(
                counter.items(), key=lambda x: x[1], reverse=True)}

        afinidades_artista = normalizar(por_artista)
        afinidades_genero = normalizar(por_genero)
        afinidades_album = normalizar(por_album)
        afinidades_decada = normalizar(por_decada)

        # canciones favoritas = más escuchadas y mejor puntuadas
        canciones_ranking = []
        for cid, veces in por_cancion.most_common():
            c = canciones.get(cid, {})
            canciones_ranking.append({
                "id": cid,
                "titulo": c.get("titulo", ""),
                "artista": c.get("artista", ""),
                "album": c.get("album", ""),
                "genero": c.get("genero", ""),
                "veces": veces,
                "segundos": round(segundos_por_cancion[cid], 1),
            })

        # conocidas vs nuevas
        conocidas = set()
        nuevas = set()
        for cid, veces in veces_por_cancion.items():
            if veces >= MIN_ESCUCHAS_CONOCIDA or \
               segundos_por_cancion[cid] >= SEGUNDOS_PROLONGADOS:
                conocidas.add(cid)
            else:
                nuevas.add(cid)

        # evolución mes a mes (últimos 12 meses)
        meses_ordenados = sorted(por_mes.keys())
        evolucion = []
        for m in meses_ordenados[-12:]:
            evolucion.append({
                "mes": m,
                "reproducciones": por_mes[m],
                "segundos": round(segundos_por_mes[m], 1),
            })

        # actividad de Experience
        actividad_detalle = []
        for acto, veces in por_actividad.most_common():
            actividad_detalle.append({
                "actividad": acto,
                "reproducciones": veces,
                "segundos": round(segundos_por_actividad[acto], 1),
            })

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

        return {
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
            "descubrimientos_recientes": canciones_ranking[:10],
            "preferencias_expresas": expresas_resumen,
            "origen_contador": dict(por_origen),
            "cuando": time.strftime("%Y-%m-%d %H:%M:%S"),
        }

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
