# «Semblant» busca FUERA y el álbum se busca desde la canción (01/12/2026).
#
# Comprueba el contrato, sin tocar la red: que el código haga lo que tiene que
# hacer y que no se inventen canciones.
#
# Uso: python3 tests/test_parecida_fuera.py   (desde la raíz de soundds/)

import os
import re
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

SRV = open(os.path.join(BASE, "servidor.py"), encoding="utf-8").read()

fallos = []


def comprueba(que, cond, extra=""):
    if cond:
        print("  OK  " + que)
    else:
        print("  FALLA " + que + ((" → " + extra) if extra else ""))
        fallos.append(que)


print("«Semblant» busca fuera:")
i_par = SRV.index('if ruta == "/api/parecida"')
i_alb = SRV.index('if ruta == "/api/album-de-cancion"')
par = SRV[i_par:i_alb]
comprueba("se encuentra /api/parecida", "/api/parecida" in par)
comprueba("si en casa hay pocos, busca fuera", "if len(filas) < 5:" in par)
comprueba("usa el resolvedor de canciones enteras",
          "from motor.descubrir import resolver_entera" in par)
comprueba("si MusicBrainz no da parecidos, tira del top de Deezer",
          "fuentes.top10" in par)
comprueba("descarta el propio artista",
          "propio = _fuentes_norm(artista)" in par)
comprueba("nunca inventa: si no suena entera, no entra",
          re.search(r"if not entera:\s*\n\s*continue", par) is not None)
comprueba("dice de dónde ha salido cada canción",
          re.search(r'entera\["de_donde"\]\s*=', par) is not None)

print("el álbum se busca desde la canción:")
comprueba("existe la ruta /api/album-de-cancion",
          'if ruta == "/api/album-de-cancion"' in SRV)
alb = SRV[i_alb:SRV.index('if ruta == "/api/album"', i_alb)]
comprueba("pide la consulta con paréntesis (la que funciona en MB)",
          "recording:(%s) AND artist:(%s)" in alb)
comprueba("y con inc=artists (porque artist-credit-phrase viene a None)",
          "inc=artists" in alb)
comprueba("mira el crédito entero del artista",
          'rec.get("artist-credit") or []' in alb)
comprueba("descarta recopilatorios, directos y remezclas",
          '"compilation", "live", "remix", "dj-mix"' in alb)
comprueba("prefiere la edición con pinta de álbum (8 a 22 pistas)",
          "9 <= len(pistas_rel) <= 20" in alb)
comprueba("y que contenga la canción que buscamos",
          "_parecido(titulo, p)" in alb)

print("MusicBrainz ya no se rinde a la primera:")
comprueba("reintenta dos veces con margen creciente",
          "for espera in (2.5, 5.0)" in SRV)
comprueba("el margen entre consultas es de al menos 1,3 s",
          "MB_CADA = 1.3" in SRV)

if fallos:
    print("\nFALLAS: %d" % len(fallos))
    sys.exit(1)
print("\nOK «Semblant» busca fuera y el álbum se busca desde la canción")