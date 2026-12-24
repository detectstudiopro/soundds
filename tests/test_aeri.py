# Ideas de Aeri: versión de álbum, explícitas, outro y Shazam (sin red).
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from motor import fuentes, sponsorblock
from motor.reconocer import _ficha_de_shazam, segundos_del_wav


def test_es_version_album():
    assert fuentes.es_version_album("Viva La Vida", "Coldplay - Topic")
    assert fuentes.es_version_album("Viva La Vida (Official Audio)", "Coldplay")
    assert not fuentes.es_version_album("Viva La Vida (Official Video)", "Coldplay")
    assert not fuentes.es_version_album("Viva La Vida", "Coldplay")


def test_explicita():
    assert fuentes.es_explicita_titulo("Tema (Explicit)")
    assert not fuentes.es_explicita_titulo("Tema (Official Audio)")
    c = fuentes.Candidato("deezer", "1", "Tema", explicita=True,
                          version_album=True)
    d = c.a_diccionario()
    assert d["explicita"] is True and d["version_album"] is True


def test_album_manda_en_busqueda(monkeypatch):
    video = fuentes.Candidato(
        "youtube", "vid12345678", "Viva La Vida (Official Video)",
        artista="Coldplay", duracion=242,
        referencia="https://www.youtube.com/watch?v=vid12345678")
    album = fuentes.Candidato(
        "youtube", "alb12345678", "Viva La Vida",
        artista="Coldplay - Topic", duracion=241, version_album=True,
        referencia="https://www.youtube.com/watch?v=alb12345678")
    monkeypatch.setattr(fuentes, "PROVEEDORES",
                        [("youtube", lambda q, n: [video, album])])
    r = fuentes.buscar("Coldplay Viva La Vida", limite=10,
                       incluir=("youtube",))
    assert r and r[0]["id_externo"] == "alb12345678"
    assert r[0]["version_album"] is True
    # La misma canción no sale dos veces (vídeo + álbum).
    assert len([x for x in r if "Viva" in x["titulo"]]) == 1


def test_version_album_de(monkeypatch):
    ficha = {"titulo": "Viva La Vida", "artista": "Coldplay",
             "duracion": 242, "referencia": "vid12345678",
             "id_externo": "vid12345678"}
    album = fuentes.Candidato(
        "youtube", "alb12345678", "Viva La Vida",
        artista="Coldplay - Topic", duracion=241, version_album=True,
        referencia="https://www.youtube.com/watch?v=alb12345678")
    remix = fuentes.Candidato(
        "youtube", "rem12345678", "Viva La Vida (Remix)",
        artista="Coldplay - Topic", duracion=241, version_album=True)
    monkeypatch.setattr(fuentes, "_youtube", lambda q, n: [remix, album])
    fuentes._ALBUM_CACHE.clear()
    assert fuentes._version_album_de(ficha).id_externo == "alb12345678"


def test_outro_sponsorblock():
    datos = [{"category": "outro", "actionType": "skip",
              "segment": [230.0, 242.0]},
             {"category": "intro", "actionType": "skip",
              "segment": [0.0, 4.0]}]
    limpios = sponsorblock._limpiar(datos)
    assert [s["categoria"] for s in limpios] == ["intro", "outro"]


def test_shazam_ficha_y_duracion():
    ficha = _ficha_de_shazam({"track": {
        "title": "Viva La Vida", "subtitle": "Coldplay", "key": "45925102",
        "images": {"coverarthq": "https://example.invalid/c.jpg"},
        "sections": [{"metadata": [{"title": "Album", "text": "Viva"}]}]}})
    assert ficha["titulo"] == "Viva La Vida"
    assert ficha["artista"] == "Coldplay" and ficha["album"] == "Viva"
    # WAV mínimo de 1 s a 16 kHz mono 16 bits.
    import struct
    datos = b"\x00\x00" * 16000
    wav = (b"RIFF" + struct.pack("<I", 36 + len(datos)) + b"WAVEfmt " +
           struct.pack("<IHHIIHH", 16, 1, 1, 16000, 32000, 2, 16) +
           b"data" + struct.pack("<I", len(datos)) + datos)
    assert abs(segundos_del_wav(wav) - 1.0) < 0.01
