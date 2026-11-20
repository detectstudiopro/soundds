"""Motor simulado: recomendación musical para pruebas automáticas.

Implementa lo suficiente del motor real de recomendación para que las pruebas
de ruta /api/musica/* funcionen sin depender de la red ni de metadatos reales.

No se usa en producción.
"""

from collections import Counter


class PerfilMusical:
    """Perfil musical simulado construido a partir de eventos de escucha."""

    def __init__(self, db):
        self.db = db

    def calcular(self, usuario_id):
        filas = self.db(
            "SELECT cancion_id, tipo, segundos, origen FROM escucha_eventos "
            "WHERE usuario_id=? ORDER BY id",
            (usuario_id,))

        por_artista = Counter()
        por_genero = Counter()
        por_album = Counter()
        canciones_distintas = set()
        total_eventos = 0
        total_segundos = 0.0

        for f in filas:
            cid = f["cancion_id"]
            seg = float(f["segundos"] or 0)
            if cid:
                canciones_distintas.add(cid)
                total_eventos += 1
                total_segundos += seg
                c = self.db("SELECT artista, genero, album FROM canciones WHERE id=?",
                            (cid,))
                if c:
                    fila = c[0] if isinstance(c, list) else c
                    if fila.get("artista"):
                        por_artista[fila["artista"]] += 1
                    if fila.get("genero"):
                        por_genero[fila["genero"]] += 1
                    if fila.get("album"):
                        por_album[fila["album"]] += 1

        def normalizar(counter):
            total = sum(counter.values()) or 1
            return {k: round(v / total, 3) for k, v in counter.items()}

        return {
            "usuario_id": usuario_id,
            "total_canciones_distintas": len(canciones_distintas),
            "total_segundos_escucha": round(total_segundos, 1),
            "total_eventos": total_eventos,
            "canciones_conocidas": 0,
            "descubrimientos": 0,
            "afinidades_artista": normalizar(por_artista),
            "afinidades_genero": normalizar(por_genero),
            "afinidades_album": normalizar(por_album),
            "origen_contador": {},
            "canciones_conocidas_ids": [],
            "cuando": "simulado",
        }


class Recomendador:
    """Recomendador simulado: devuelve las canciones conocidas del usuario."""

    def __init__(self, db):
        self.db = db

    def recomendar(self, usuario_id, actividad="ninguna", limite=20,
                   excluir_conocidas=False, intencion_ia=None):
        filas = self.db(
            "SELECT cancion_id, COUNT(*) as veces FROM escucha_eventos "
            "WHERE usuario_id=? GROUP BY cancion_id ORDER BY veces DESC LIMIT ?",
            (usuario_id, limite))
        ids = [f["cancion_id"] for f in filas if f["cancion_id"]]
        if not ids:
            return []
        marcas = ",".join("?" for _ in ids)
        canciones = self.db(
            "SELECT id, titulo, artista, album, genero FROM canciones WHERE id IN (%s)" % marcas,
            tuple(ids))
        salida = []
        for c in canciones:
            salida.append({
                "id": c["id"],
                "titulo": c["titulo"],
                "artista": c["artista"],
                "album": c["album"],
                "genero": c["genero"],
                "puntuacion": 0.5,
                "motivo": "simulado",
            })
        return salida[:limite]

    def validar_disponible(self, lista):
        """Devuelve la lista tal cual (simulado: todo disponible)."""
        return list(lista or [])
