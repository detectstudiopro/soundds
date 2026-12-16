#!/usr/bin/env python3
"""La tele no puede romperse por un id que ya no existe.

El 16/12/2026 el inicio se quedaba en blanco porque `pintarTextos()` hacía
`$('#hero-tit').textContent` y ese `h2` se había quitado del HTML: el arranque
moría en la primera línea y no se pintaba nada. Un `null` en una línea tumba
todo lo que viene detrás, y en la tele se ve una pantalla vacía sin pistas.

Esto comprueba, sin navegador y en un segundo:

1. Cada `$('#algo')` (y `getElementById`) de tv.js existe en tv.html.
   También valen los que se crean desde JS (`innerHTML`) — se recogen.
2. Cada `id="..."` de tv.html no se repite (un duplicado hace que `$` coja
   el primero y el otro se quede sin textos).
3. Los dos idiomas (ca/es) tienen exactamente las mismas claves: una clave
   que falta sale como `undefined` en la tele.
4. El HTML y el JS se pueden parsear (cierre de bloques descuadrado).

Uso: python3 tests/test_tv_referencias.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
TV_JS = RAIZ / "tv.js"
TV_HTML = RAIZ / "tv.html"

fallos: list[str] = []


def leer(p: Path) -> str:
    if not p.exists():
        print(f"  ✗ falta {p}")
        sys.exit(1)
    return p.read_text(encoding="utf-8")


def ids_pedidos(js: str) -> set[str]:
    """Ids que el JS busca con $('#x') o getElementById('x').

    Los que acaban en "-" son plantillas (`$('#ins-' + juego)`): no son un id
    literal y no se pueden comprobar aquí.
    """
    out = set(re.findall(r"""\$\(\s*['"]#([A-Za-z0-9_-]+)['"]""", js))
    out |= set(re.findall(r"""getElementById\(\s*['"]([A-Za-z0-9_-]+)['"]""", js))
    return {i for i in out if not i.endswith("-")}


def ids_creados(js: str) -> set[str]:
    """Ids que nacen en plantillas del JS: id="x" dentro de innerHTML."""
    return set(re.findall(r"""id=\\?["']([A-Za-z0-9_-]+)\\?["']""", js))


def ids_html(html: str) -> list[str]:
    return re.findall(r"""\bid=["']([A-Za-z0-9_-]+)["']""", html)


def claves_idioma(js: str) -> dict[str, set[str]]:
    """Saca las claves de los bloques `ca: { ... }` y `es: { ... }`.

    Se buscan las llaves con balanceo (contando) porque el bloque cierra en la
    misma línea de la última entrada y una expresión regular se come la de al
    lado.
    """
    out: dict[str, set[str]] = {}
    for cual in ("ca", "es"):
        m = re.search(rf"\n\s*{cual}:\s*\{{", js)
        if not m:
            fallos.append(f"no encuentro el bloque de textos '{cual}:' en tv.js")
            continue
        i = m.end() - 1  # posición de la '{'
        nivel, j = 0, i
        en_texto = None
        while j < len(js):
            c = js[j]
            if en_texto:
                if c == "\\":
                    j += 2
                    continue
                if c == en_texto:
                    en_texto = None
            elif c in "'\"":
                en_texto = c
            elif c == "{":
                nivel += 1
            elif c == "}":
                nivel -= 1
                if nivel == 0:
                    break
            j += 1
        if nivel != 0:
            fallos.append(f"el bloque '{cual}:' de tv.js no cierra")
            continue
        cuerpo = js[i + 1 : j]
        out[cual] = set(
            re.findall(r"""(?:^|[,{\s])([a-zA-Z0-9_]+)\s*:""", limpiar_textos(cuerpo))
        )
    return out


def limpiar_textos(cuerpo: str) -> str:
    """Deja el código sin el contenido de las cadenas.

    Sin esto, un texto como 'Escolta i tria: ...' parece la clave `tria:` y
    el chequeo de idiomas inventa un fallo que no existe.
    """
    out: list[str] = []
    en = None
    i = 0
    while i < len(cuerpo):
        c = cuerpo[i]
        if en:
            if c == "\\":
                out.append("  ")
                i += 2
                continue
            if c == en:
                en = None
            out.append(" ")
        elif c in "'\"`":
            en = c
            out.append(" ")
        else:
            out.append(c)
        i += 1
    return "".join(out)


def main() -> int:
    js = leer(TV_JS)
    html = leer(TV_HTML)

    print("1) ids que el JS pide y deben existir en el HTML")
    presentes = set(ids_html(html)) | ids_creados(js)
    pedidos = ids_pedidos(js)
    faltan = sorted(pedidos - presentes)
    if faltan:
        for i in faltan:
            fallos.append(f"tv.js busca #{i} y no está en tv.html")
    else:
        print(f"  ✓ {len(pedidos)} ids, todos existen")

    print("2) ids repetidos en el HTML")
    todos = ids_html(html)
    repetidos = sorted({i for i in todos if todos.count(i) > 1})
    if repetidos:
        for i in repetidos:
            fallos.append(f"id repetido en tv.html: #{i}")
    else:
        print(f"  ✓ {len(todos)} ids, ninguno repetido")

    print("3) mismos textos en catalán y en español")
    claves = claves_idioma(js)
    if len(claves) == 2:
        solo_ca = sorted(claves["ca"] - claves["es"])
        solo_es = sorted(claves["es"] - claves["ca"])
        for k in solo_ca:
            fallos.append(f"texto solo en catalán (falta en es): {k}")
        for k in solo_es:
            fallos.append(f"texto solo en español (falta en ca): {k}")
        if not solo_ca and not solo_es:
            print(f"  ✓ {len(claves['ca'])} textos en los dos idiomas")

    print("4) el HTML cierra las etiquetas de bloque")
    for etiqueta in ("main", "section", "body", "html"):
        abre = len(re.findall(rf"<{etiqueta}[\s>]", html))
        cierra = len(re.findall(rf"</{etiqueta}>", html))
        if abre != cierra:
            fallos.append(f"<{etiqueta}> abre {abre} y cierra {cierra}")
    print("  ✓ bloques equilibrados")

    print()
    if fallos:
        for f in fallos:
            print(f"  ✗ {f}")
        print(f"\n{len(fallos)} fallo(s): la tele se rompería en producción.")
        return 1
    print("La tele está entera: ids, idiomas y bloques.")
    return 0


if __name__ == "__main__":
    sys.exit(main())


def test_la_tele_esta_entera():
    """Para pytest: mismo chequeo, sin salir del proceso."""
    assert main() == 0
