"""Puente con NewPipe Extractor (JVM): arranca el servicio Java si puede y le
pide la URL de audio.

Lo llama motor/fuentes.py como un proceso más:
    python3 motor/puente-newpipe.py <url> [ms-tope]

Salida: UNA línea de JSON por stdout, el mismo contrato que el resolvedor:
    {"ok": true, "url": "...", "mime": "...", "formato": "m4a"}
    {"ok": false, "error": "..."}      (y la cadena de respaldo sigue)

Estado real (comprobado el 03/12/2026, desde casa y pensado para el servidor):

  · SoundCloud: NewPipe resuelve, pero solo entrega HLS (m3u8), que NO oye el
    <audio> de Chrome ni el de Safari → no nos vale hoy.
  · YouTube: responde HTML donde debería ir JSON (está protegido) → falla.

Por eso el servicio va APARCADO: los .jar viajan en el paquete (ocupan poco),
pero el JRE no (pesa ~180 MB). Si algún día se quiere probar de verdad, basta
con poner una JRE 21 en motor/newpipe/jre/ (o instalar Java) y el puente la
encuentra sola. Hasta entonces, este script puede devolver «sin Java» y la
cadena ni se entera.
"""

import glob
import json
import os
import shutil
import socket
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
CARPETA = os.path.join(BASE, "newpipe")
CLASES = os.path.join(CARPETA, "clases")
LIB = os.path.join(CARPETA, "lib")


def _buscar_java():
    """Java: el del sistema o el que algún día se deje en motor/newpipe/jre/."""
    for candidato in (os.path.join(CARPETA, "jre", "bin", "java"),
                      os.path.join(CARPETA, "jre", "Contents", "Home", "bin", "java")):
        if os.path.isfile(candidato):
            return candidato
    return shutil.which("java")


def _puerto_libre():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    puerto = s.getsockname()[1]
    s.close()
    return puerto


def _salir(datos):
    print(json.dumps(datos))
    sys.exit(0)


def main():
    url = (sys.argv[1] if len(sys.argv) > 1 else "").strip()
    if not url:
        _salir({"ok": False, "error": "falta la dirección"})
    java = _buscar_java()
    clases = CLASES if os.path.isdir(CLASES) else None
    if not java or not clases or not os.path.isdir(LIB):
        _salir({"ok": False, "error": "NewPipe no disponible (falta Java o el jar)"})

    puerto = _puerto_libre()
    classpath = clases + os.pathsep + os.pathsep.join(
        sorted(glob.glob(os.path.join(LIB, "*.jar"))))
    try:
        servicio = subprocess.Popen(
            [java, "-cp", classpath, "PuenteNewpipe", str(puerto)],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    except Exception:
        _salir({"ok": False, "error": "no arrancó el servicio"})

    tope = time.time() + 25
    try:
        while time.time() < tope:
            if servicio.poll() is not None:
                _salir({"ok": False, "error": "el servicio se cerró solo"})
            try:
                import urllib.request
                with urllib.request.urlopen(
                        "http://127.0.0.1:%d/salud" % puerto, timeout=2) as f:
                    if b'"ok"' in f.read():
                        break
            except Exception:
                time.sleep(0.3)
        else:
            raise RuntimeError("el servicio tardó demasiado")

        import urllib.parse
        import urllib.request
        consulta = "http://127.0.0.1:%d/resolver?url=%s" % (
            puerto, urllib.parse.quote(url, safe=""))
        with urllib.request.urlopen(consulta, timeout=30) as f:
            datos = json.loads(f.read().decode("utf-8", "replace"))
    except Exception as e:
        servicio.kill()
        _salir({"ok": False, "error": str(e)[:120]})
    servicio.kill()
    if not datos.get("ok") or not datos.get("url"):
        _salir({"ok": False, "error": datos.get("error") or "sin pista de audio"})
    _salir({"ok": True, "url": datos["url"], "mime": datos.get("mime") or "audio/mp4",
            "formato": datos.get("formato") or "m4a"})


if __name__ == "__main__":
    main()