"""Enlace de TikTok compartido/pegado: se lee la canción sin inventarla."""
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
os.environ.setdefault("SOUNDDS_DATOS", os.path.join(BASE, "tests", "tmp-tiktok-datos"))

from motor import enlaces  # noqa: E402


def test_tiktok_oembed_con_marca(monkeypatch):
    monkeypatch.setattr(enlaces, "_yt_informe", lambda u: None)
    monkeypatch.setattr(enlaces, "_json", lambda u: {
        "title": "mi baile ♬ Skyfall - Adele", "author_name": "alguien"})
    r = enlaces.leer("https://www.tiktok.com/@x/video/123")
    assert r == {"artista": "Adele", "titulo": "Skyfall"}


def test_tiktok_sin_marca_no_inventa(monkeypatch):
    monkeypatch.setattr(enlaces, "_yt_informe", lambda u: None)
    monkeypatch.setattr(enlaces, "_json", lambda u: {
        "title": "un vídeo cualquiera", "author_name": "alguien"})
    assert enlaces.leer("https://vm.tiktok.com/abc/") is None
