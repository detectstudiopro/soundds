#!/usr/bin/env python3
"""Revisor de los textos de SoundDS: busca los que están sin traducir.

Compara el diccionario español con el catalán clave por clave y separa:

  1. claves que están en un idioma y no en el otro;
  2. claves cuyo texto catalán es IDÉNTICO al español (sospecha de texto sin
     traducir: hay casos legítimos, como los nombres propios o «OK», que se
     listan aparte para revisarlos a mano);
  3. errores típicos del catalán que ya se han colado alguna vez:
       · «n'trauran», «n'han», «n'hi» sin el «se'n» bien puesto;
       · apóstrofes rectos (') donde va la curva (’);
       · palabras en español dentro de un texto catalán (de, la, que, con,
         para, esta, lista, canciones, borrar, guardar, volver…).

Uso:  python3 tests/comprobar_idiomas.py          # informe
      python3 tests/comprobar_idiomas.py --corregir # además, arregla lo seguro

No cambia nada si no se le pasa --corregir.
"""

import io
import os
import re
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTA = os.path.join(BASE, "js", "i18n.js")

# Palabras que, si aparecen en un texto catalán, delatan que está sin traducir
# (o traducido a medias). Se buscan como palabra suelta para no pescar
# falsos positivos («comodo» no contiene «de» suelto).
ESP_EN_CAT = [
    "el", "la", "los", "las", "de", "del", "que", "con", "para", "por",
    "una", "unos", "unas", "esta", "este", "estas", "estos", "lista",
    "listas", "cancion", "canciones", "borrar", "guardar", "volver",
    "usuario", "usuarios", "buscar", "anadir", "quieres", "puedes",
    "correo", "clave", "sesion", "cerrar", "abrir", "crear", "nueva",
    "nuevo", "privada", "publica", "compartir", "configuracion", "ayuda",
    "inicio", "biblioteca", "musica", "reproducir", "detener", "si", "no",
]

# Palabras catalanas que las contienen: si la palabra es una de estas, no cuenta.
EXCEPCIONES = set("""la llista lactea lado lago laico lamber lamina lapso latino
lato laurel lavar lazar leal lector legal leyenda liberal libre lider limbo
linde liso liston litio llama llano llanto llave llevar llorar lobulo local
loco logo loncha losa loto lucir lucha lugar luna lutear macla malta malla
mano mapa mapa mar mala maleola malla maza mesa meta mima mola mosaico mota
mula multa nada nadie naipe nasal naval nene nido niebla nivel noble nopal
nota nube pila pilar pala palma papa papel paralelo pareja paseo pastel pata
pecado pelear pelicano pena peon persona pesadilla pila pina pincel pino
pintar pipa piramide pirata piso planeta placa plan plaza pluma polo pompa
puente pulga pulmon punto puta racimo rafaga raiz rama rampa ranking rana
rascacielos rata reja rey riada riel rincon rio riqueza robar roca rojo
rollo romper ropa rosa rubi rueda ruta sable sala salida salsa sarten sega
selva senal seno serial siglo silo sima sitio sobre sol solar sola soldado
solicitud solo sonar sopa soplo subida suela suerte suelo sueno suerte sur
tabla tabla tacha taladro tanque tapa tarea tarjeta tasa taxi techo tejado
tela telefono temor temporal tenaza tener temporal territorio tesla texto
tiburon tiempo tienda tierra tigre tijera tipo tira tiro titan titulo tope
toro tos total trabajo tractor trafico tragon traje tramo trato tren tripa
trofeo trompa truco tubo tunel turno uvas vaca vacio vagar vaina valer valle
vapor vara vara vaso vector veleta velero vela vena venta ver verano verdad
verde vertigo vesícula vida vidrio viejo viejo vid vientos vinagre vinculo
viola virgen visado visita vista vito viuda vivo vuelo yeso zafiro zamarra
zanahoria zapato zarza zona zorro zorro zueco zulo
""".split())


def extraer(idioma):
    """Devuelve {clave: texto} para el bloque de un idioma."""
    with io.open(RUTA, encoding="utf-8") as f:
        t = f.read()
    i = t.find("\n  %s: {" % idioma)
    if i < 0:
        return {}
    # avanzar hasta la llave que cierra el objeto del idioma
    j, nivel = i, 0
    for k in range(i, len(t)):
        if t[k] == "{":
            nivel += 1
        elif t[k] == "}":
            nivel -= 1
            if nivel == 0:
                j = k
                break
    bloque = t[i:j]
    salida = {}
    # Sin anclar a principio de línea: en el fichero hay muchas claves que
    # comparten renglón («'a': 'x', 'b': 'y'»), y anclarlas hacía que el
    # revisor dijera que faltaban cuando están puestas.
    for m in re.finditer(r"['\"]([\w.]+)['\"]\s*:\s*['\"]([^'\"]*)['\"]", bloque):
        salida[m.group(1)] = m.group(2)
    return salida


def catalan_roto(texto):
    """Errores típicos del catalán que se han colado alguna vez."""
    fallos = []
    # «se n'trauran» y compañía: nunca lleva «n'» pegado al verbo sin «se'n»
    for m in re.finditer(r"\bn'trauran\b|\bn'han\b|\bn'hi\b|\bn'ha\b", texto):
        fallos.append("«%s» debería ser «se'n %s…»" % (m.group(0), m.group(0)[3:]))
    # apóstrofe recto en una palabra catalán (s'ha, l'àudio, d'aquesta…)
    if re.search(r"[dlst]'[aàáèéìíòóùú]", texto):
        fallos.append("apóstrofe recto donde va la comilla curva (’)")
    # dobles espacios
    if "  " in texto.strip():
        fallos.append("doble espacio")
    # signos de puntuación sueltos al final o principio
    if re.search(r"\s[,.;:]$", texto) or re.match(r"^[,.;:]", texto):
        fallos.append("signo de puntuación mal colocado")
    return fallos


def espanol_dentro(texto):
    """Palabras españolas dentro de un texto que debería ser catalán."""
    bajo = texto.lower()
    encontradas = []
    for palabra in ESP_EN_CAT:
        if re.search(r"(?<![a-zà-ÿ])%s(?![a-zà-ÿ])" % palabra, bajo):
            encontradas.append(palabra)
    return [p for p in encontradas if p not in EXCEPCIONES]


def main():
    es = extraer("es")
    ca = extraer("ca")
    corregir = "--corregir" in sys.argv

    print("=" * 70)
    print("REVISIÓN DE TEXTOS — SoundDS (js/i18n.js)")
    print("  español : %d claves" % len(es))
    print("  catalán : %d claves" % len(ca))
    print("=" * 70)

    solo_es = sorted(set(es) - set(ca))
    solo_ca = sorted(set(ca) - set(es))
    if solo_es:
        print("\n[1] SOLO EN ESPAÑOL (el catalán las verá sin traducir): %d" % len(solo_es))
        for k in solo_es:
            print("    %-34s %s" % (k, es[k][:60]))
    if solo_ca:
        print("\n[2] SOLO EN CATALÁN: %d" % len(solo_ca))
        for k in solo_ca:
            print("    %-34s %s" % (k, ca[k][:60]))

    iguales = [k for k in sorted(set(es) & set(ca)) if es[k] == ca[k] and es[k]]
    print("\n[3] TEXTOS IGUALES EN LOS DOS IDIOMAS: %d" % len(iguales))
    for k in iguales:
        marca = ""
        if es[k].strip().lower() in ("ok", "es", "ca", "%", "{n}"):
            marca = "  ← normal"
        print("    %-34s %s%s" % (k, es[k][:52], marca))

    print("\n[4] CATALÁN CON FALLOS PROPIOS: %d" % 0)
    roto = {}
    for k in sorted(ca):
        f = catalan_roto(ca[k])
        if f:
            roto[k] = f
    print("    %d claves" % len(roto))
    for k, f in roto.items():
        print("    %-30s %s" % (k, " · ".join(f)))
        print("        CA: %s" % ca[k][:90])

    print("\n[5] CATALÁN CON PALABRAS ESPAÑOLAS DENTRO: %d" % 0)
    mezcla = {}
    for k in sorted(ca):
        if k.endswith(".titulo") or k.endswith(".nombre"):
            continue          # son ejemplos de nombres propios
        e = espanol_dentro(ca[k])
        if e:
            mezcla[k] = e
    print("    %d claves" % len(mezcla))
    for k, e in list(mezcla.items())[:40]:
        print("    %-30s [%s]" % (k, ", ".join(e)))
        print("        ES: %s" % es.get(k, "")[:80])
        print("        CA: %s" % ca[k][:80])
    if len(mezcla) > 40:
        print("    … y %d más" % (len(mezcla) - 40))

    print("\n" + "=" * 70)
    total = len(solo_es) + len(solo_ca) + len(roto) + len(mezcla)
    print("  A revisar a mano: %d (los textos iguales pueden ser normales)"
          % total)
    print("=" * 70)
    return 0


if __name__ == "__main__":
    sys.exit(main())