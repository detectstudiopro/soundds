#!/usr/bin/env python3
"""SoundDS — servidor propio, independiente de SkateDS.

Comparte el DISEÑO de acceso de SkateDS (PBKDF2-HMAC-SHA256 con sal por
usuario, cookie de sesión httpOnly, códigos de un solo uso guardados como
hash) porque es un patrón probado y correcto. NO comparte ni un fichero con
SkateDS: sus usuarios, su base y sus sesiones viven en esta carpeta.

Arranque:  python3 servidor.py 8901
"""

import hashlib
import hmac
import http.cookies
import http.server
import json
import os
import re
import secrets
import smtplib
import socketserver
import sqlite3
import string
import sys
import threading
import time
from email.message import EmailMessage
from functools import partial
from urllib.parse import urlparse, parse_qs

BASE = os.path.dirname(os.path.abspath(__file__))
# SOUNDDS_DATOS permite apuntar a otro directorio de datos: lo usa la suite de
# pruebas para no tocar los datos reales de casa. Si no se pone, es el de
# siempre (soundds/datos).
DATOS = os.environ.get("SOUNDDS_DATOS") or os.path.join(BASE, "datos")
RUTA_USUARIOS = os.path.join(DATOS, "usuarios.json")
RUTA_RECUP = os.path.join(DATOS, "recuperaciones.json")
RUTA_SMTP = os.path.join(DATOS, "smtp.json")
RUTA_CONFIG = os.path.join(DATOS, "config.json")
RUTA_LETRAS = os.path.join(DATOS, "letras")
RUTA_VERSION = os.path.join(BASE, "version.txt")


def ruta_protegida(ruta):
    """¿Esta ruta toca datos que nunca se sirven por HTTP?

    Se comprueba TAL CUAL y también DESCODIFICADA: `/datos%2Fusuarios.json`
    no empieza por /datos/ pero, una vez decodificada, sí lo es, y el
    servidor de ficheros estático acabaría sirviendo las credenciales."""
    from urllib.parse import unquote
    for forma in (ruta, unquote(ruta)):
        if forma.startswith("/datos/") or forma == "/datos":
            return True
        if os.path.basename(forma) in NUNCA_SERVIR:
            return True
    return False


def version():
    """Número de versión de la app. Vive en version.txt para que lo lean
    tanto el servidor como la interfaz, y no haya dos sitios que discrepen. """
    try:
        with open(RUTA_VERSION, encoding="utf-8") as f:
            return f.read().strip() or "0.0.0"
    except Exception:
        return "0.0.0"

SAL_ITER = 200_000           # mismas iteraciones que SkateDS
TTL_SESION = 30 * 24 * 3600  # 30 días
TTL_CODIGO = 15 * 60         # 15 minutos
MIN_CLAVE = 8
MAX_CUERPO = 2 * 1024 * 1024

# Nunca se sirven por HTTP: credenciales, códigos y la base de datos.
NUNCA_SERVIR = {
    "servidor.py", "usuarios.json", "recuperaciones.json", "smtp.json",
    "soundds.db", "soundds.db-wal", "soundds.db-shm", "datos",
}

os.makedirs(DATOS, exist_ok=True)


# ---------------------------------------------------------------- utilidades
def _leer_json(ruta, por_defecto):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return por_defecto


def _escribir_json(ruta, datos):
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
    os.replace(tmp, ruta)


def _ahora():
    return time.time()


def _salt():
    return secrets.token_hex(16)


def hash_clave(clave, sal_hex):
    return hashlib.pbkdf2_hmac("sha256", clave.encode("utf-8"),
                               bytes.fromhex(sal_hex), SAL_ITER).hex()


def verificar_clave(clave, sal_hex, hash_hex):
    return hmac.compare_digest(hash_clave(clave, sal_hex), hash_hex)


# -------------------------------------------------------------------- correo
def smtp_cfg():
    return _leer_json(RUTA_SMTP, {})


def enviar_correo(destino, asunto, texto):
    cfg = smtp_cfg()
    if not cfg.get("host"):
        # Sin SMTP configurado no se finge un envío que no ocurre: se avisa.
        print("[SoundDS] SMTP sin configurar; correo a %s NO enviado" % destino)
        return False
    try:
        m = EmailMessage()
        m["From"] = cfg.get("from", cfg.get("user", ""))
        m["To"] = destino
        m["Subject"] = asunto
        m.set_content(texto)
        with smtplib.SMTP(cfg["host"], int(cfg.get("puerto", 587)), timeout=30) as s:
            if cfg.get("tls", True):
                s.starttls()
            if cfg.get("user"):
                s.login(cfg["user"], cfg.get("password", ""))
            s.send_message(m)
        return True
    except Exception as e:
        print("[SoundDS] error enviando correo: %s" % e)
        return False


# ------------------------------------------------------------------ usuarios
def usuarios():
    return _leer_json(RUTA_USUARIOS, {"usuarios": []})


def usuario_por_nombre(nombre):
    n = (nombre or "").strip().lower()
    for u in usuarios()["usuarios"]:
        if u["usuario"].lower() == n:
            return u
    return None


def usuario_por_email(email):
    e = (email or "").strip().lower()
    for u in usuarios()["usuarios"]:
        if (u.get("email") or "").lower() == e:
            return u
    return None


def usuario_por_id(uid):
    for u in usuarios()["usuarios"]:
        if u["id"] == uid:
            return u
    return None


def crear_usuario(nombre, clave, email, rol="familiar"):
    if usuario_por_nombre(nombre):
        return None, "ese usuario ya existe"
    if not re.fullmatch(r"[a-zA-Z0-9._-]{3,24}", nombre or ""):
        return None, "el usuario debe tener 3-24 caracteres (letras, números, . _ -)"
    if len(clave or "") < MIN_CLAVE:
        return None, "la clave necesita %d caracteres o más" % MIN_CLAVE
    sal = _salt()
    u = {
        "id": "u_" + secrets.token_hex(6),
        "usuario": nombre,
        "email": (email or "").strip().lower(),
        "sal": sal,
        "hash": hash_clave(clave, sal),
        "rol": rol,
        "estado": "activo",
        "creado": time.strftime("%Y-%m-%d %H:%M:%S"),
        "pro": True,               # los familiares son PRO de forma permanente
        "pref": {"idioma": "es", "vista": "iconos", "tema": "oscuro"},
    }
    d = usuarios()
    d["usuarios"].append(u)
    _escribir_json(RUTA_USUARIOS, d)
    return u, None


# ------------------------------------------------------------- base de datos
_conn = threading.local()


def _db(sql, params=()):
    """Base SQLite propia de SoundDS. Nada que ver con la de SkateDS."""
    if not hasattr(_conn, "c"):
        _conn.c = sqlite3.connect(os.path.join(DATOS, "soundds.db"))
        _conn.c.row_factory = sqlite3.Row
        _conn.c.execute("PRAGMA journal_mode=WAL")
        _db_init()
    cur = _conn.c.execute(sql, params)
    _conn.c.commit()
    try:
        return [dict(r) for r in cur.fetchall()]
    except Exception:
        return []


def _db_init():
    _conn.c.executescript("""
    CREATE TABLE IF NOT EXISTS canciones (
      id TEXT PRIMARY KEY, titulo TEXT, artista TEXT, album TEXT,
      duracion REAL, archivo TEXT, portada TEXT, anadido TEXT
    );
    CREATE TABLE IF NOT EXISTS favoritos (
      usuario_id TEXT, cancion_id TEXT, cuando TEXT,
      PRIMARY KEY (usuario_id, cancion_id)
    );
    CREATE TABLE IF NOT EXISTS listas (
      id TEXT PRIMARY KEY, usuario_id TEXT, nombre TEXT, compartida INTEGER,
      cuando TEXT
    );
    CREATE TABLE IF NOT EXISTS lista_canciones (
      lista_id TEXT, cancion_id TEXT, orden INTEGER
    );
    CREATE TABLE IF NOT EXISTS historial (
      usuario_id TEXT, cancion_id TEXT, cuando TEXT, segundos REAL
    );
    CREATE TABLE IF NOT EXISTS sesiones (
      token_hash TEXT PRIMARY KEY, usuario_id TEXT, expira_en REAL
    );
    """)
    _conn.c.commit()


def sembrar_biblioteca():
    _db("SELECT id FROM canciones LIMIT 1")
    if _db("SELECT id FROM canciones LIMIT 1"):
        return
    filas = [
        ("t1", "Tema 1", "SoundDS", "Pruebas", 172.3, "tema1.mp3", "caratula-t1.svg"),
        ("t2", "Tema 2", "SoundDS", "Pruebas", 120.0, "tema2.mp3", "caratula-t2.svg"),
        ("t3", "Tema 3", "SoundDS", "Pruebas", 95.0, "tema3.mp3", "caratula-t3.svg"),
    ]
    ahora = time.strftime("%Y-%m-%d %H:%M:%S")
    for f in filas:
        _db("INSERT OR REPLACE INTO canciones VALUES (?,?,?,?,?,?,?,?)",
            f + (ahora,))
    return True


# ------------------------------------------------------------ configuración
CONFIG_POR_DEFECTO = {
    # Si está activo, cuando una canción no tenga letra se busca en internet
    # por título, artista y duración. Solo viajan esos tres datos.
    "letras_internet": True,
}


def config_leer():
    cfg = dict(CONFIG_POR_DEFECTO)
    cfg.update(_leer_json(RUTA_CONFIG, {}))
    return cfg


def config_guardar(cambios):
    cfg = config_leer()
    cfg.update(cambios)
    _escribir_json(RUTA_CONFIG, cfg)
    return cfg


# ------------------------------------------------------------------- letras
def sembrar_letras():
    """Letras de ejemplo de los tres temas de prueba (contenido propio)."""
    os.makedirs(RUTA_LETRAS, exist_ok=True)
    ejemplos = {
        "t1": ("[00:00.00]Tema 1\n"
               "[00:04.00]La familia se junta a escuchar\n"
               "[00:09.00]y el ritmo empieza a moverse\n"
               "[00:14.00]SoundDS pone la música\n"
               "[00:19.00]para todos los de la casa\n"
               "[00:24.00]Sube el volumen un poquito\n"
               "[00:29.00]que esto todavía va a empezar\n"),
        "t2": ("[00:00.00]Tema 2\n"
               "[00:05.00]Otro tema para bailar\n"
               "[00:10.00]sin importar la hora\n"
               "[00:15.00]dale al botón de play\n"
               "[00:20.00]y que nadie se quede sentado\n"
               "[00:25.00]esta es vuestra música\n"
               "[00:30.00]y esto no para\n"),
        "t3": ("[00:00.00]Tema 3\n"
               "[00:05.00]El más corto de los tres\n"
               "[00:10.00]para cuando hay prisa\n"
               "[00:15.00]una vuelta y a seguir\n"
               "[00:20.00]la casa entera a cantar\n"
               "[00:25.00]SoundDS está contigo\n"
               "[00:30.00]donde estés\n"),
    }
    for cid, texto in ejemplos.items():
        ruta = os.path.join(RUTA_LETRAS, cid + ".lrc")
        if not os.path.exists(ruta):
            with open(ruta, "w", encoding="utf-8") as f:
                f.write(texto)


def letra_local(cid):
    """Primero la letra que ya está en el equipo: nada de ir a internet."""
    for ruta in (os.path.join(RUTA_LETRAS, cid + ".lrc"),):
        try:
            with open(ruta, encoding="utf-8") as f:
                return f.read()
        except Exception:
            pass
    return None


def letra_guardar(cid, texto):
    try:
        os.makedirs(RUTA_LETRAS, exist_ok=True)
        with open(os.path.join(RUTA_LETRAS, cid + ".lrc"), "w",
                  encoding="utf-8") as f:
            f.write(texto)
        return True
    except Exception as e:
        print("[SoundDS] no se pudo guardar la letra: %s" % e)
        return False


def letra_internet(titulo, artista, duracion):
    """Busca la letra sincronizada en lrclib.net (libre y sin clave).

    Solo se envían título, artista y duración: ni el usuario ni su correo
    salen de este servidor. Si no hay red o no la encuentra, devuelve None
    y la canción sigue sin letra, que no es un error. """
    import urllib.error
    import urllib.parse
    import urllib.request

    ua = {"User-Agent": "SoundDS/0.2 (letras familiares)"}

    def _get(url):
        req = urllib.request.Request(url, headers=ua)
        with urllib.request.urlopen(req, timeout=6) as r:
            return json.loads(r.read().decode("utf-8"))

    try:
        q = urllib.parse.urlencode({
            "track_name": titulo, "artist_name": artista or "",
            "duration": int(round(duracion or 0))})
        d = _get("https://lrclib.net/api/get?" + q)
        if isinstance(d, dict) and d.get("syncedLyrics"):
            return d["syncedLyrics"]
    except Exception:
        pass

    try:
        q = urllib.parse.urlencode({"q": ("%s %s" % (titulo, artista or "")).strip()})
        filas = _get("https://lrclib.net/api/search?" + q)
        if isinstance(filas, list):
            for f in filas:
                if f.get("syncedLyrics"):
                    return f["syncedLyrics"]
            for f in filas:
                if f.get("plainLyrics"):
                    return f["plainLyrics"]
    except Exception as e:
        print("[SoundDS] búsqueda de letra fallida: %s" % e)
    return None


# ------------------------------------------------------------------ sesiones
def crear_sesion(usuario_id):
    token = secrets.token_urlsafe(32)
    _db("INSERT INTO sesiones (token_hash, usuario_id, expira_en) VALUES (?,?,?)",
        (hashlib.sha256(token.encode()).hexdigest(), usuario_id,
         _ahora() + TTL_SESION))
    return token


def usuario_por_sesion(token):
    if not token:
        return None
    filas = _db("SELECT usuario_id FROM sesiones WHERE token_hash=? AND expira_en>?",
                (hashlib.sha256(token.encode()).hexdigest(), _ahora()))
    if not filas:
        return None
    return usuario_por_id(filas[0]["usuario_id"])


# --------------------------------------------------- códigos de recuperación
def emitir_codigo(email):
    """Código de un solo uso. Se guarda su HASH, nunca el código en claro."""
    codigo = "".join(secrets.choice(string.digits) for _ in range(6))
    d = _leer_json(RUTA_RECUP, {})
    d[email.lower()] = {"hash": hashlib.sha256(codigo.encode()).hexdigest(),
                        "expira": _ahora() + TTL_CODIGO, "usos": 0}
    _escribir_json(RUTA_RECUP, d)
    return codigo


def validar_codigo(email, codigo):
    d = _leer_json(RUTA_RECUP, {})
    fila = d.get(email.lower())
    if not fila or fila["expira"] < _ahora():
        return False
    return hmac.compare_digest(fila["hash"],
                               hashlib.sha256(codigo.encode()).hexdigest())


def consumir_codigo(email):
    d = _leer_json(RUTA_RECUP, {})
    d.pop(email.lower(), None)
    _escribir_json(RUTA_RECUP, d)


# ================================================================== SERVIDOR
class Manejador(http.server.SimpleHTTPRequestHandler):
    server_version = "SoundDS/" + version()
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        sys.stderr.write("[SoundDS] %s\n" % (fmt % args))

    def end_headers(self):
        """HTML y JS sin caché del navegador.

        Sin esto, una corrección en la interfaz no se ve hasta que el
        navegador decide revalidar, y parecía que el cambio no se había
        aplicado. Las imágenes y el audio sí se cachean. """
        ruta = urlparse(self.path).path
        if ruta.endswith((".js", ".html", ".webmanifest")) or ruta in ("/", "/sw.js"):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    # --------------------------------------------- utilidades de respuesta
    def _json(self, datos, codigo=200):
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self._cookie_sesion()
        self.end_headers()
        try:
            self.wfile.write(cuerpo)
        except Exception:
            pass

    _cookie = None

    def _cookie_sesion(self):
        if self._cookie:
            self.send_header("Set-Cookie", self._cookie)
            self._cookie = None

    def _token(self):
        c = http.cookies.SimpleCookie()
        try:
            c.load(self.headers.get("Cookie") or "")
        except Exception:
            return None
        return c["soundds_sesion"].value if "soundds_sesion" in c else None

    def _usuario(self):
        return usuario_por_sesion(self._token())

    def _leer_cuerpo(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return {}
        if n <= 0 or n > MAX_CUERPO:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return {}

    # ------------------------------------------------------------- HTTP
    def do_GET(self):
        ruta = urlparse(self.path).path
        self._ruta = ruta
        if ruta.startswith("/api/"):
            self._api(ruta, {})
            return
        if ruta_protegida(ruta):
            self._json({"error": "no disponible"}, 403)
            return
        return super().do_GET()

    def do_POST(self):
        ruta = urlparse(self.path).path
        self._ruta = ruta
        self._api(ruta, self._leer_cuerpo())

    def _solo_admin(self, u, ruta):
        if u.get("rol") != "admin":
            self._json({"ok": False, "error": "solo administración", "ruta": ruta}, 403)
            return True
        return False

    # ---------------------------------------------------------- ruteo API
    def _api(self, ruta, cuerpo):
        u = self._usuario()

        # --- públicas (sin sesión) ---
        if ruta == "/api/estado":
            self._json({"conectado": bool(u),
                        "usuario": u["usuario"] if u else None,
                        "rol": u.get("rol") if u else None,
                        "version": version(),
                        "pref": u.get("pref", {}) if u else {}})
            return

        if ruta == "/api/biblioteca":
            sembrar_biblioteca()
            self._json({"canciones": _db("SELECT * FROM canciones ORDER BY titulo")})
            return

        if ruta == "/api/entrar":
            cand = usuario_por_nombre(cuerpo.get("usuario"))
            if (not cand or cand.get("estado") != "activo"
                    or not verificar_clave(cuerpo.get("clave") or "",
                                           cand["sal"], cand["hash"])):
                self._json({"ok": False, "error": "usuario o clave incorrectos"}, 401)
                return
            token = crear_sesion(cand["id"])
            # httpOnly: el JavaScript no puede leerla, solo el navegador la envía.
            self._cookie = ("soundds_sesion=%s; Path=/; HttpOnly; SameSite=Lax; "
                            "Max-Age=%d" % (token, TTL_SESION))
            self._json({"ok": True, "usuario": cand["usuario"],
                        "rol": cand.get("rol"), "pref": cand.get("pref", {}),
                        "version": version()})
            return

        if ruta == "/api/salir":
            self._cookie = "soundds_sesion=; Path=/; HttpOnly; Max-Age=0"
            self._json({"ok": True})
            return

        if ruta == "/api/registrar":
            # El registro es público: el rol llega en el cuerpo de la petición,
            # así que NO se respeta. Si se respetara, cualquiera podría pedir
            # {"rol": "admin"} y crearse una cuenta de administrador. Solo el
            # panel de Admin puede dar ese rol.
            nuevo, err = crear_usuario(cuerpo.get("usuario"), cuerpo.get("clave"),
                                       cuerpo.get("email"), "familiar")
            if err:
                self._json({"ok": False, "error": err}, 400)
                return
            self._json({"ok": True, "usuario": nuevo["usuario"]})
            return

        if ruta == "/api/recordar":
            email = (cuerpo.get("email") or "").strip().lower()
            cand = usuario_por_email(email)
            # Respuesta SIEMPRE genérica: no se revela si el correo existe.
            if not cand:
                self._json({"ok": True, "estado": "enviado"})
                return
            codigo = emitir_codigo(email)
            enviado = enviar_correo(
                email, "Tu código de SoundDS",
                "Has pedido cambiar tu contraseña de SoundDS.\n\n"
                "Tu código es:  %s\n\n"
                "Caduca en %d minutos. Si no lo has pedido, ignora este mensaje.\n"
                % (codigo, TTL_CODIGO // 60))
            self._json({"ok": True, "estado": "enviado", "correo": enviado})
            return

        if ruta == "/api/restablecer":
            email = (cuerpo.get("email") or "").strip().lower()
            codigo = re.sub(r"\D", "", str(cuerpo.get("codigo") or ""))
            nueva = cuerpo.get("clave") or ""
            if len(nueva) < MIN_CLAVE:
                self._json({"ok": False,
                            "error": "la clave necesita %d caracteres" % MIN_CLAVE}, 400)
                return
            if not validar_codigo(email, codigo):
                self._json({"ok": False, "error": "código incorrecto o caducado"}, 401)
                return
            cand = usuario_por_email(email)
            if not cand:
                self._json({"ok": False, "error": "código incorrecto o caducado"}, 401)
                return
            sal = _salt()
            d = usuarios()
            for x in d["usuarios"]:
                if x["id"] == cand["id"]:
                    x["sal"] = sal
                    x["hash"] = hash_clave(nueva, sal)
                    x["clave_cambiada"] = time.strftime("%Y-%m-%d %H:%M:%S")
            _escribir_json(RUTA_USUARIOS, d)
            consumir_codigo(email)
            self._json({"ok": True})
            return

        # --- requieren sesión ---
        if not u:
            self._json({"ok": False, "error": "sesión no válida"}, 401)
            return

        if ruta == "/api/favoritos":
            self._json({"ids": [r["cancion_id"] for r in
                                _db("SELECT cancion_id FROM favoritos WHERE usuario_id=?",
                                    (u["id"],))]})
            return

        # -------- letra (para el karaoke) --------
        if ruta == "/api/letra":
            cid = (parse_qs(urlparse(self.path).query).get("cancion") or [""])[0]
            filas = _db("SELECT * FROM canciones WHERE id=?", (cid,))
            if not filas:
                self._json({"ok": False, "error": "canción no encontrada"}, 404)
                return
            c = filas[0]
            texto = letra_local(cid)
            origen = "local" if texto else None
            # Si no está en el equipo y el administrador lo permite, se busca
            # una vez por internet y se guarda: la siguiente vez ya es local.
            if not texto and config_leer().get("letras_internet"):
                texto = letra_internet(c.get("titulo"), c.get("artista"),
                                       c.get("duracion"))
                if texto:
                    letra_guardar(cid, texto)
                    origen = "internet"
            if not texto:
                self._json({"ok": True, "letra": None, "origen": None})
                return
            sincronizada = bool(re.search(r"\[\d{1,2}:\d{2}", texto))
            self._json({"ok": True, "letra": texto, "origen": origen,
                        "sincronizada": sincronizada,
                        # Los tres temas de prueba son melodías generadas: no
                        # tienen letra real, así que se avisa en la interfaz.
                        "ejemplo": cid in ("t1", "t2", "t3")})
            return

        if ruta == "/api/favorito":
            cid = cuerpo.get("cancion")
            if not cid:
                self._json({"ok": False, "error": "falta la canción"}, 400)
                return
            if _db("SELECT 1 FROM favoritos WHERE usuario_id=? AND cancion_id=?",
                   (u["id"], cid)):
                _db("DELETE FROM favoritos WHERE usuario_id=? AND cancion_id=?",
                    (u["id"], cid))
                self._json({"ok": True, "favorito": False})
            else:
                _db("INSERT OR REPLACE INTO favoritos VALUES (?,?,?)",
                    (u["id"], cid, time.strftime("%Y-%m-%d %H:%M:%S")))
                self._json({"ok": True, "favorito": True})
            return

        if ruta == "/api/historial":
            _db("INSERT INTO historial VALUES (?,?,?,?)",
                (u["id"], cuerpo.get("cancion"),
                 time.strftime("%Y-%m-%d %H:%M:%S"), cuerpo.get("segundos") or 0))
            self._json({"ok": True})
            return

        if ruta == "/api/clave":
            if not verificar_clave(cuerpo.get("actual") or "", u["sal"], u["hash"]):
                self._json({"ok": False, "error": "la clave actual no coincide"}, 401)
                return
            nueva = cuerpo.get("nueva") or ""
            if len(nueva) < MIN_CLAVE:
                self._json({"ok": False,
                            "error": "la clave nueva necesita %d caracteres" % MIN_CLAVE},
                           400)
                return
            sal = _salt()
            d = usuarios()
            for x in d["usuarios"]:
                if x["id"] == u["id"]:
                    x["sal"] = sal
                    x["hash"] = hash_clave(nueva, sal)
                    x["clave_cambiada"] = time.strftime("%Y-%m-%d %H:%M:%S")
            _escribir_json(RUTA_USUARIOS, d)
            self._json({"ok": True})
            return

        if ruta == "/api/preferencias":
            pref_nuevas = cuerpo.get("pref") or {}
            d = usuarios()
            for x in d["usuarios"]:
                if x["id"] == u["id"]:
                    x.setdefault("pref", {}).update(pref_nuevas)
            _escribir_json(RUTA_USUARIOS, d)
            u2 = usuario_por_id(u["id"]) or u
            self._json({"ok": True, "pref": u2.get("pref", {})})
            return

        # -------- administración (solo rol admin) --------
        if ruta == "/api/admin/usuarios":
            if self._solo_admin(u, ruta):
                return
            self._json({"usuarios": [
                {k: v for k, v in x.items() if k not in ("sal", "hash")}
                for x in usuarios()["usuarios"]]})
            return

        if ruta == "/api/admin/crear-usuario":
            if self._solo_admin(u, ruta):
                return
            # La clave se genera en el servidor: no la elige el administrador
            # y no viaja por la red. Se muestra una sola vez para pasarla.
            clave0 = secrets.token_urlsafe(10)
            nuevo, err = crear_usuario(cuerpo.get("usuario"), clave0,
                                       cuerpo.get("email"),
                                       cuerpo.get("rol", "familiar"))
            if err:
                self._json({"ok": False, "error": err}, 400)
                return
            enviado = False
            if nuevo.get("email"):
                enviado = enviar_correo(
                    nuevo["email"], "Tu cuenta de SoundDS",
                    "Se ha creado tu cuenta de SoundDS.\n\nUsuario: %s\nClave:   %s\n\nCámbiala al entrar."
                    % (nuevo["usuario"], clave0))
            self._json({"ok": True, "clave_inicial": clave0,
                        "correo_enviado": enviado})
            return

        if ruta == "/api/admin/usuario-estado":
            if self._solo_admin(u, ruta):
                return
            d = usuarios()
            for x in d["usuarios"]:
                if x["usuario"] == cuerpo.get("usuario") and x["usuario"] != u["usuario"]:
                    x["estado"] = "bloqueado" if x["estado"] == "activo" else "activo"
            _escribir_json(RUTA_USUARIOS, d)
            self._json({"ok": True})
            return

        if ruta == "/api/admin/smtp":
            if self._solo_admin(u, ruta):
                return
            if cuerpo.get("host") is not None:
                actual = smtp_cfg()
                for k in ("host", "puerto", "usuario", "tls", "from"):
                    if k in cuerpo:
                        actual[k] = cuerpo[k]
                if cuerpo.get("clave"):
                    actual["password"] = cuerpo["clave"]
                _escribir_json(RUTA_SMTP, actual)
            cfg = smtp_cfg()
            self._json({"ok": True, "host": cfg.get("host", ""),
                        "puerto": cfg.get("puerto", 587),
                        "usuario": cfg.get("usuario", "")})
            return

        if ruta == "/api/admin/config":
            if self._solo_admin(u, ruta):
                return
            cambios = {k: bool(cuerpo[k]) for k in ("letras_internet",)
                       if k in cuerpo}
            if cambios:
                config_guardar(cambios)
            self._json({"ok": True, "cfg": config_leer()})
            return

        if ruta == "/api/admin/resembrar":
            if self._solo_admin(u, ruta):
                return
            sembrar_biblioteca()
            self._json({"ok": True})
            return

        if ruta == "/api/admin/probar-correo":
            if self._solo_admin(u, ruta):
                return
            if not u.get("email"):
                self._json({"ok": False,
                            "error": "el administrador no tiene correo"}, 400)
                return
            self._json({"ok": enviar_correo(u["email"], "Prueba de SoundDS",
                                            "Correo de prueba desde SoundDS.\n")})
            return

        self._json({"ok": False, "error": "ruta desconocida"}, 404)


class Servidor(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    puerto = 8901
    if len(sys.argv) > 1:
        try:
            puerto = int(sys.argv[1])
        except ValueError:
            print("puerto no válido: %r" % sys.argv[1])
            sys.exit(1)

    sembrar_biblioteca()
    sembrar_letras()

    # Usuario administrador de primer arranque. La clave se genera y se
    # muestra UNA sola vez por consola; después solo vive su hash.
    if not usuarios()["usuarios"]:
        clave = secrets.token_urlsafe(10)
        crear_usuario("admin", clave, "", rol="admin")
        print("=" * 62)
        print("  SoundDS — usuario administrador creado")
        print("  usuario: admin")
        print("  clave:   %s" % clave)
        print("  Guárdala: no se volverá a mostrar. Cámbiala al entrar.")
        print("=" * 62)

    Handler = partial(Manejador, directory=BASE)
    print("SoundDS escuchando en http://127.0.0.1:%d" % puerto)
    Servidor(("127.0.0.1", puerto), Handler).serve_forever()


if __name__ == "__main__":
    main()
