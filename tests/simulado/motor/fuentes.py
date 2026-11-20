"""Motor simulado: respuestas fijas para las pruebas automáticas.

Implementa lo mismo que el motor de verdad (buscar / resolver /
identificar_enlace) pero con datos de mentira y sin salir a la red.
"""

UMBRAL_CONFIANZA = 0.6

BUSCADOS = []


def buscar(busqueda, limite=20, incluir=None):
    BUSCADOS.append(busqueda)
    return [{
        "fuente": "deezer", "id_externo": "7",
        "titulo": "Viva La Vida", "artista": "Coldplay",
        "album": "Album", "duracion": 242.0,
        "portada": "https://ejemplo.com/c.jpg", "referencia": "7",
        "previa": "https://ejemplo.com/p.mp3", "anio": "2008",
        "confianza": 1.0,
    }, {
        "fuente": "youtube", "id_externo": "abc123",
        "titulo": "Coldplay - Viva La Vida (Official Video)",
        "artista": "Coldplay", "album": "", "duracion": 243.0,
        "portada": "", "referencia": "https://www.youtube.com/watch?v=abc123",
        "previa": "", "confianza": 1.0,
    }]


def resolver(ficha):
    fuente = (ficha or {}).get("fuente") or ""
    # Igual que el motor de verdad: una ficha con fichero y sin «fuente» es de
    # casa. Sin esto, el aleatorio y las listas daban «fuente desconocida».
    if not fuente and (ficha.get("archivo") or ""):
        fuente = "local"
    if fuente == "local":
        archivo = (ficha.get("archivo") or "")
        if not archivo:
            return {"ok": False, "error": "falta el fichero"}
        url = ("/musica/" + archivo[len("musica/"):]) if archivo.startswith("musica/") \
            else ("/audio/" + archivo)
        return {"ok": True, "tipo": "local", "url": url, "parcial": False}
    if fuente == "youtube":
        return {"ok": True, "tipo": "remoto",
                "url": "https://ejemplo.com/audio.m4a",
                "cabeceras": {}, "mime": "audio/mp4", "parcial": False}
    if fuente in ("deezer", "itunes"):
        if ficha.get("previa"):
            return {"ok": True, "tipo": "remoto", "url": ficha["previa"],
                    "mime": "audio/mpeg", "parcial": True,
                    "nota": "Fragmento de 30 segundos de audición"}
        return {"ok": False, "error": "esta canción no tiene audición legal"}
    if fuente == "archive.org":
        return {"ok": True, "tipo": "remoto",
                "url": "https://ejemplo.com/archivo.mp3",
                "mime": "audio/mpeg", "parcial": False}
    return {"ok": False, "error": "fuente desconocida"}


def identificar_enlace(enlace):
    import re
    texto = (enlace or "").strip()
    if re.search(r"youtu(\.be|be\.com)", texto):
        return {"fuente": "youtube", "texto": "Viva La Vida - Coldplay",
                "enlace": texto}
    return None

def top10(limite=10):
    """Top 10 de mentira para las pruebas (sin red)."""
    return [{"fuente": "deezer", "id_externo": "9", "titulo": "Canción del día",
             "artista": "Artista de prueba", "album": "Álbum", "duracion": 200.0,
             "portada": "", "referencia": "9", "previa": ""}]


def importar_lista(origen, datos):
    if origen == "m3u":
        salida = []
        for l in (datos or "").replace("\r", "").split("\n"):
            l = l.strip()
            if l.startswith("#EXTINF:"):
                nombre = l.split(",", 1)[1] if "," in l else ""
                artista, titulo = (nombre.split(" - ", 1) + [""])[:2] if " - " in nombre else ("", nombre)
                salida.append({"titulo": titulo.strip(), "artista": artista.strip(),
                               "album": "", "duracion": 0, "portada": "",
                               "origen": "m3u", "id_externo": ""})
        return salida
    if origen == "deezer":
        return [{"titulo": "Viva La Vida", "artista": "Coldplay",
                 "album": "Album", "duracion": 242.0, "portada": "",
                 "origen": "deezer", "id_externo": "7"}]
    import re as _re_num
    salida = []
    for l in (datos or "").replace("\r", "").split("\n"):
        l = l.strip()
        if not l or l.startswith("#"):
            continue
        l = _re_num.sub(r"^\s*\d+\s*[.)\-]\s*", "", l)
        if " - " in l:
            artista, titulo = l.split(" - ", 1)
        else:
            artista, titulo = "", l
        salida.append({"titulo": titulo.strip(), "artista": artista.strip(),
                       "album": "", "duracion": 0, "portada": "",
                       "origen": origen, "id_externo": ""})
    return salida
