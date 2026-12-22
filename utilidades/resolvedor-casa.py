#!/usr/bin/env python3
"""SoundDS — RESOLVEDOR DE CASA (el Mac de Albert).

Sirve para cuando el servidor de OuiHeberg está estrangulado por YouTube:
este programa resuelve la dirección del audio DESDE CASA (IP residencial),
que YouTube trata como tráfico normal, y se la da al servidor.

No descarga nada: solo resuelve la URL, igual que hace el servidor. Usa el
mismo yt-dlp que viaja en el paquete de SoundDS (motor/yt_dlp), así que no
hay que instalar nada más.

Arranque:
    python3 utilidades/resolvedor-casa.py --token PON-AQUI-UN-TEXTO-LARGO

Y para que el servidor pueda llamarlo hace falta un túnel gratuito
(cloudflared). Ver utilidades/arrancar-resolvedor-casa.sh, que hace las dos
cosas y le pasa la dirección al servidor solo.
"""

import argparse
import json
import os
import sys
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AQUI)

TOKEN = ""
UNO_A_LA_VEZ = threading.Semaphore(1)  # nunca dos resoluciones a la vez
ULTIMA = {"cuando": 0.0, "segundos": 0, "total": 0, "titulo": ""}


def _escribir_estado():
    """Deja el contador en disco para que Home Assistant lo enseñe.

    En la Pi, utilidades/ vive en /config/resolvedor/utilidades/ y HA lo lee
    con sensores command_line (total, última hace X min, canción). En el Mac
    queda en el repo, sin uso. Escritura atómica (tmp + replace)."""
    try:
        ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "estado.json")
        tmp = ruta + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "total": ULTIMA["total"],
                    "ultima": ULTIMA["cuando"],
                    "segundos": ULTIMA["segundos"],
                    "titulo": ULTIMA["titulo"],
                },
                f,
            )
        os.replace(tmp, ruta)
    except Exception:
        pass


def _log(texto):
    print("[casa] %s %s" % (time.strftime("%H:%M:%S"), texto), flush=True)


def resolver(ficha):
    """Resuelve la ficha con el yt-dlp del paquete y devuelve el contrato
    de siempre: {ok, tipo, url, mime, duracion, nota}."""
    from motor import fuentes

    return fuentes.resolver(ficha)


class Manejador(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _json(self, datos, codigo=200):
        cuerpo = json.dumps(datos).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_GET(self):
        # 22/12/2026: /audio — la Pi sirve el audio ella misma. La
        # dirección de googlevideo viene firmada para la IP de casa: si
        # el VPS la pide directamente recibe 403 siempre (medido el
        # 14/12/2026). El servidor pide aquí (tailnet, con token) y la
        # Pi pide a la fuente desde la IP residencial, con rangos.
        if self.path.split("?")[0] == "/audio":
            if not TOKEN or self.headers.get("X-Token") != TOKEN:
                self._json({"ok": False, "error": "token no válido"}, 403)
                return
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            url = (q.get("url") or [""])[0]
            host = (urllib.parse.urlparse(url).hostname or "").lower()
            if not url.startswith("https://") or host in (
                "localhost", "127.0.0.1", "::1"
            ) or host.startswith(("192.168.", "10.", "172.16.", "172.17.",
                                   "172.18.", "172.19.", "172.2", "172.30.",
                                   "172.31.", "100.")):
                self._json({"ok": False, "error": "dirección no permitida"}, 403)
                return
            cab = {"User-Agent": "Mozilla/5.0 (SoundDS; uso familiar privado)"}
            if self.headers.get("Range"):
                cab["Range"] = self.headers["Range"]
            try:
                f = urllib.request.urlopen(
                    urllib.request.Request(url, headers=cab), timeout=15
                )
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:120]}, 502)
                return
            try:
                with f:
                    self.send_response(f.status)
                    self.send_header(
                        "Content-Type",
                        f.headers.get("Content-Type") or "audio/mp4",
                    )
                    for h in ("Content-Length", "Content-Range",
                              "Accept-Ranges"):
                        if f.headers.get(h):
                            self.send_header(h, f.headers[h])
                    self.end_headers()
                    while True:
                        bloque = f.read(65536)
                        if not bloque:
                            break
                        self.wfile.write(bloque)
            except Exception:
                pass
            return
        if self.path.split("?")[0] in ("/salud", "/"):
            self._json(
                {
                    "ok": True,
                    "servicio": "resolvedor-casa",
                    "version": "1.2",
                    "resoluciones": ULTIMA.get("segundos", 0),
                    "total": ULTIMA.get("total", 0),
                    "ultima": ULTIMA.get("cuando", 0),
                    "titulo": ULTIMA.get("titulo", ""),
                }
            )
            return
        self._json({"ok": False, "error": "no sé qué es eso"}, 404)

    def do_POST(self):
        ruta = self.path.split("?")[0]
        if ruta != "/resolver":
            self._json({"ok": False, "error": "no sé qué es eso"}, 404)
            return
        if not TOKEN or self.headers.get("X-Token") != TOKEN:
            self._json({"ok": False, "error": "token no válido"}, 403)
            return
        try:
            largo = int(self.headers.get("Content-Length") or 0)
            cuerpo = json.loads(self.rfile.read(largo).decode("utf-8", "replace"))
        except Exception:
            self._json({"ok": False, "error": "cuerpo no válido"}, 400)
            return
        ficha = cuerpo.get("ficha") or {}
        if not ficha.get("id_externo") and not ficha.get("referencia"):
            self._json({"ok": False, "error": "falta la canción"}, 400)
            return
        t0 = time.time()
        try:
            with UNO_A_LA_VEZ:
                r = resolver(ficha)
        except Exception as e:
            self._json({"ok": False, "error": str(e)[:160]})
            return
        ULTIMA["cuando"] = time.time()
        ULTIMA["segundos"] = int(time.time() - t0)
        if isinstance(r, dict) and r.get("ok"):
            ULTIMA["total"] += 1
            ULTIMA["titulo"] = str(ficha.get("titulo") or "")[:80]
        _escribir_estado()
        _log(
            "resuelto en %ss: %s"
            % (ULTIMA["segundos"], (ficha.get("titulo") or "")[:50])
        )
        self._json(r)


def principal():
    global TOKEN
    ap = argparse.ArgumentParser(description="Resolvedor de casa de SoundDS")
    ap.add_argument(
        "--token",
        required=True,
        help="texto largo y secreto: lo mismo se pone en el servidor",
    )
    ap.add_argument("--puerto", type=int, default=8787)
    ap.add_argument(
        "--solo-ipv4",
        action="store_true",
        help="atar a 127.0.0.1 (por omisión ya es así)",
    )
    args = ap.parse_args()
    TOKEN = args.token.strip()
    if len(TOKEN) < 16:
        print("El token es demasiado corto: pon 32 caracteres o más.", file=sys.stderr)
        sys.exit(2)
    # El contador sobrevive a reinicios: se carga el estado anterior.
    try:
        with open(
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "estado.json"),
            encoding="utf-8",
        ) as f:
            _prev = json.load(f)
        ULTIMA["total"] = int(_prev.get("total") or 0)
        ULTIMA["cuando"] = float(_prev.get("ultima") or 0)
        ULTIMA["segundos"] = int(_prev.get("segundos") or 0)
        ULTIMA["titulo"] = str(_prev.get("titulo") or "")
    except Exception:
        pass
    _escribir_estado()  # el fichero existe desde el arranque (sensores HA)
    # 0.0.0.0: en la Pi, Home Assistant (red del host) lee /salud por la IP
    # del puente hassio para los sensores REST. El POST /resolver sigue
    # protegido por token; /salud no devuelve nada secreto.
    srv = ThreadingHTTPServer(("0.0.0.0", args.puerto), Manejador)
    _log("resolvedor de casa listo en http://127.0.0.1:%d/resolver" % args.puerto)
    _log("(usa el yt-dlp de %s)" % os.path.join(AQUI, "motor", "yt_dlp"))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.shutdown()


if __name__ == "__main__":
    principal()
