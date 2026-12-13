"""Pruebas de TRADUCIR LA LETRA (4.2.0) y del género automático.

La traducción va por la IA de la casa (orquestador): _traducir_lineas pide
un array JSON con el MISMO número de líneas y si el modelo devuelve otra
cosa se devuelve None (la app lo dice, no se inventa).

Uso: python3 -m pytest tests/test_traducir_letra.py -q
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import servidor  # noqa: E402


def setup_function():
    servidor._TRADUCCIONES.clear()


def test_traduce_bien():
    def fake(sistema, usuario, max_tokens):
        return '["Hola món", "com estàs"]'

    r = servidor._traducir_lineas(["Hello world", "how are you"], "ca", fake)
    assert r == ["Hola món", "com estàs"]


def test_acepta_json_con_vallas_y_texto_alrededor():
    def fake(sistema, usuario, max_tokens):
        return 'Aquí tienes:\n```json\n["uno", "dos"]\n```\nlisto'

    assert servidor._traducir_lineas(["one", "two"], "es", fake) == ["uno", "dos"]


def test_basura_devuelve_none():
    def fake(sistema, usuario, max_tokens):
        return "no sé traducir"

    assert servidor._traducir_lineas(["one"], "es", fake) is None


def test_numero_distinto_devuelve_none():
    def fake(sistema, usuario, max_tokens):
        return '["solo una"]'

    assert servidor._traducir_lineas(["one", "two"], "es", fake) is None


def test_cachea_por_destino():
    llamadas = []

    def fake(sistema, usuario, max_tokens):
        llamadas.append(1)
        return '["uno"]'

    assert servidor._traducir_lineas(["one"], "es", fake) == ["uno"]
    assert servidor._traducir_lineas(["one"], "es", fake) == ["uno"]
    assert len(llamadas) == 1
    assert servidor._traducir_lineas(["one"], "ca", fake) == ["uno"]
    assert len(llamadas) == 2


def test_endpoint_y_cliente():
    src = open(
        os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "servidor.py"
        ),
        encoding="utf-8",
    ).read()
    assert '"/api/letra-traducir"' in src
    app = open(
        os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "js", "app.js"
        ),
        encoding="utf-8",
    ).read()
    assert "$('esc-traducir').onclick" in app or "_escTraducir.onclick" in app
    assert "/api/letra-traducir" in app
    html = open(
        os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "index.html"
        ),
        encoding="utf-8",
    ).read()
    assert 'id="esc-traducir"' in html
    i18n = open(
        os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "js", "i18n.js"
        ),
        encoding="utf-8",
    ).read()
    for k in (
        "esc.traducirLetra",
        "esc.verLetraOriginal",
        "esc.traduciendo",
        "esc.traducida",
        "esc.traducirError",
    ):
        assert i18n.count("'" + k + "'") == 2, k


def test_genero_none_cuenta_como_vacio():
    # En producción hay 115 canciones con el texto «None» como género.
    assert servidor._genero_vacio("None")
    assert servidor._genero_vacio(None)
    assert servidor._genero_vacio("")
    assert not servidor._genero_vacio("Pop")


def test_orquestador_tiene_completar():
    from motor.orquestador_ia import Orquestador

    assert hasattr(Orquestador, "completar")
    assert hasattr(Orquestador, "_llamar_libre")


def test_nadal_se_activa_solo_en_diciembre():
    app = open(
        os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "js", "app.js"
        ),
        encoding="utf-8",
    ).read()
    assert "getMonth() === 11" in app
    assert "return 'nadal'" in app
    # Quien eligió un tema de verdad lo conserva (manda sobre el mes);
    # «original»/«oscuro» son defectos de cuenta sin elección, no eligen.
    assert "if (!esDefecto) return elegido;" in app
    assert "elegido === 'original'" in app
    i_defecto = app.index("const esDefecto = !elegido")
    i_nadal = app.index("return 'nadal'")
    assert i_defecto < i_nadal


def test_genero_automatico_en_arranque():
    src = open(
        os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "servidor.py"
        ),
        encoding="utf-8",
    ).read()
    assert "def _bucle_genero_auto():" in src
    assert "target=_bucle_genero_auto" in src
    assert "6 * 3600" in src
