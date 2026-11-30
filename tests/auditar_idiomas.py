"""Auditoría de textos: TODAS las claves que se usan, en los dos idiomas.

No es una prueba, es una HERRAMIENTA de repaso: saca todas las claves que se
piden con `t('…')` en js/app.js y con `data-i18n` en index.html, y las
confronta con las definidas en español y en catalán. Señala:

  · claves que se usan y NO están definidas (se verían CRUDAS en pantalla);
  · claves cuya traducción es idéntica en los dos idiomas (revisar las que
    no sean nombres propios: pueden haberse quedado sin traducir).

Uso: python3 tests/auditar_idiomas.py
"""

import io
import os
import re
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTA = {
    'app': os.path.join(BASE, 'js', 'app.js'),
    'html': os.path.join(BASE, 'index.html'),
    'i18n': os.path.join(BASE, 'js', 'i18n.js'),
}


def idiomas_de_i18n():
    """{clave: {'es': texto, 'ca': texto}} leído del fichero de traducciones."""
    s = io.open(RUTA['i18n'], encoding='utf-8').read()
    fuera = {}
    for idioma in ('es', 'ca'):
        i = s.find('%s: {' % idioma)
        if i < 0:
            continue
        j = s.find('\n  },', i)
        if j < 0:
            j = s.find('\n}', i)
        cuerpo = s[i + len('%s: {' % idioma):j]
        # Las claves pueden ir con comillas simples o dobles, y el texto
        # igual: en este fichero se han usado las cuatro combinaciones.
        for m in re.finditer(r"['\"]([A-Za-z0-9_.]+)['\"]\s*:\s*'((?:[^'\\]|\\.)*)'",
                             cuerpo):
            clave, texto = m.group(1), m.group(2)
            fuera.setdefault(clave, {})[idioma] = texto.replace("\\'", "'")
        for m in re.finditer(r"['\"]([A-Za-z0-9_.]+)['\"]\s*:\s*\"((?:[^\"\\]|\\.)*)\"",
                             cuerpo):
            clave, texto = m.group(1), m.group(2)
            fuera.setdefault(clave, {})[idioma] = texto.replace('\\"', '"')
    return fuera


def claves_que_se_usan():
    app = io.open(RUTA['app'], encoding='utf-8').read()
    html = io.open(RUTA['html'], encoding='utf-8').read()
    usadas = set()
    # t('clave') y t("clave") tal cual
    usadas |= set(re.findall(r"\bt\(\s*'([A-Za-z0-9_.]+)'", app))
    usadas |= set(re.findall(r'\bt\(\s*"([A-Za-z0-9_.]+)"', app))
    # data-i18n="clave" (y sus variantes) en el HTML
    for attr in ('data-i18n', 'data-i18n-title', 'data-i18n-ph'):
        usadas |= set(re.findall(r'%s="([A-Za-z0-9_.]+)"' % attr, html))
    return usadas


def main():
    trad = idiomas_de_i18n()
    usadas = claves_que_se_usan()
    es = {k for k, v in trad.items() if 'es' in v}
    ca = {k for k, v in trad.items() if 'ca' in v}

    print("definidas: es %d · ca %d · usadas %d" % (len(es), len(ca), len(usadas)))
    mal = 0

    # Los prefijos (claves que acaban en punto) no son claves: son el trozo
    # con el que se arma la clave de verdad (t('hitos.' + tipo)).
    usadas = {k for k in usadas if not k.endswith('.')}

    falta_es = sorted(usadas - es)
    falta_ca = sorted(usadas - ca)
    if falta_es:
        mal += len(falta_es)
        print("\n!! SIN TEXTO EN ESPAÑOL:")
        for k in falta_es:
            print("   ·", k)
    if falta_ca:
        mal += len(falta_ca)
        print("\n!! SIN TEXTO EN CATALÁN:")
        for k in falta_ca:
            print("   ·", k)

    iguales = sorted(k for k, v in trad.items()
                    if k in usadas and v.get('es') and v['es'] == v.get('ca'))
    if iguales:
        print("\n== MISMO TEXTO EN LOS DOS IDIOMAS (revisar):")
        for k in iguales:
            print("   · %-30s %r" % (k, trad[k]['es']))

    if not mal:
        print("\nOK: todas las claves que se usan tienen texto en los dos"
              " idiomas.")
    return 1 if mal else 0


if __name__ == '__main__':
    sys.exit(main())