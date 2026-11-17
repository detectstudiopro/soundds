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
import shutil
import smtplib
import socketserver
import sqlite3
import string
import sys
import threading
import time
from email.message import EmailMessage
from functools import partial
from urllib.parse import unquote, urlparse, parse_qs

# # # En pruebas automáticas se puede sustituir el motor por uno simulado, para
# que la suite no dependa de internet: SOUNDDS_MOTOR_SIMULADO apunta a una
# carpeta con un módulo `motor` de mentira (ver tests/simulado).
_SIM = os.environ.get("SOUNDDS_MOTOR_SIMULADO")
if _SIM:
    sys.path.insert(0, _SIM)
from motor import fuentes          # motor musical de SoundDS (independiente)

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
RUTA_MUSICA = os.path.join(DATOS, "musica")
RUTA_CARATULAS = os.path.join(DATOS, "musica", "caratulas")
RUTA_VERSION = os.path.join(BASE, "version.txt")

# Extensiones de música que se aceptan al subir, con su tipo MIME.
TIPOS_AUDIO = {".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".ogg": "audio/ogg",
               ".wav": "audio/wav", ".flac": "audio/flac", ".webm": "audio/webm"}
MAX_AUDIO = 400 * 1024 * 1024      # 400 MB por canción, de sobra para un FLAC
MAX_IMAGEN = 12 * 1024 * 1024      # las carátulas no pasan de 12 MB


def ruta_protegida(ruta):
    """¿Esta ruta toca datos que nunca se sirven por HTTP?

    Se comprueba TAL CUAL y también DESCODIFICADA: `/datos%2Fusuarios.json`
    no empieza por /datos/ pero, una vez decodificada, sí lo es, y el
    servidor de ficheros estático acabaría sirviendo las credenciales."""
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


VERSION_ACTUAL = version()   # la versión que está corriendo ahora mismo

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
        puerto = int(cfg.get("puerto", 587))
        # 465 cifra desde el principio (TLS directo); 587 empieza en claro y
        # sube con STARTTLS. Antes solo se sabía lo segundo y el 465 fallaba.
        if puerto == 465:
            s = smtplib.SMTP_SSL(cfg["host"], puerto, timeout=30)
        else:
            s = smtplib.SMTP(cfg["host"], puerto, timeout=30)
            if cfg.get("tls", True):
                s.starttls()
        try:
            if cfg.get("user"):
                s.login(cfg["user"], cfg.get("password", ""))
            s.send_message(m)
        finally:
            s.quit()
        return True
    except Exception as e:
        print("[SoundDS] error enviando correo: %s" % e)
        return False


# ------------------------------------------------------------------ usuarios
def usuarios():
    return _leer_json(RUTA_USUARIOS, {"usuarios": []})


def enviar_correo_bcc(destinos, asunto, texto, nombre_remitente="SoundDS"):
    """Envía UN correo a muchos destinatarios en CCO (copia oculta): ninguno ve
    los correos de los demás. El «Para» es la propia cuenta configurada, que
    es la que envía.

    Devuelve (enviados, error)."""
    cfg = smtp_cfg()
    if not cfg.get("host"):
        return 0, "smtp sin configurar"
    destinos = [d for d in destinos if d]
    if not destinos:
        return 0, "sin destinatarios"
    try:
        import smtplib
        m = EmailMessage()
        # Remitente con nombre: «SoundDS <correo>» en vez de la dirección sola.
        de = cfg.get("from") or cfg.get("user") or ""
        m["From"] = "%s <%s>" % (nombre_remitente, de) if de else nombre_remitente
        m["To"] = de                 # a uno mismo; los demás van en CCO
        m["Subject"] = asunto
        m.set_content(texto or "")
        # La marca en la cabecera de todos los mensajes.
        try:
            m.add_alternative(_html_con_marca(texto, nombre_remitente), subtype="html")
        except Exception:
            pass                        # sin HTML: se envía el texto tal cual
        puerto = int(cfg.get("puerto", 587))
        if puerto == 465:
            s = smtplib.SMTP_SSL(cfg["host"], puerto, timeout=30)
        else:
            s = smtplib.SMTP(cfg["host"], puerto, timeout=30)
            if cfg.get("tls", True):
                s.starttls()
        try:
            if cfg.get("user"):
                s.login(cfg["user"], cfg.get("password", ""))
            # en tandas de 30: algunos servidores cortan con muchos CCO
            enviados = 0
            for i in range(0, len(destinos), 30):
                tanda = destinos[i:i + 30]
                m.replace_header("Bcc", ", ".join(tanda))
                s.send_message(m)
                enviados += len(tanda)
        finally:
            s.quit()
        return enviados, None
    except Exception as e:
        print("[SoundDS] error en el envío masivo: %s" % e)
        return 0, str(e)[:150]


def _html_con_marca(texto, marca="SoundDS"):
    """Envoltorio HTML con el logo y el nombre, para todos los correos."""
    lineas = "".join("<p>%s</p>" % l.replace("\n", "<br>")
                     for l in (texto or "").split("\r\n\r\n") or [texto or ""])
    return """<!doctype html><html><body style="margin:0;padding:24px;
      background:#0f0f17;font-family:system-ui,Segoe UI,Roboto,sans-serif">
      <div style="max-width:520px;margin:0 auto">
        <div style="display:flex;align-items:center;gap:10px;margin-bottom:16px">
          <img src="https://soundds.duckdns.org/img/icono-192.png"
               alt="" width="34" height="34" style="border-radius:8px">
          <strong style="color:#fff;font-size:18px">%s</strong>
        </div>
        <div style="color:#e7e7ee;font-size:14px;line-height:1.6">%s</div>
      </div></body></html>""" % (marca, lineas)


def _identificar_y_guardar(titulo, artista, usuario_id=None):
    """Busca la canción en nuestras fuentes y, si encaja de verdad, deja su
    ficha guardada (referencias, nunca audio). Devuelve la ficha o None.

    Es el mismo criterio que usa «Identificar» en la app: si no hay una
    coincidencia fiable, no se inventa ninguna.
    """
    try:
        candidatos = fuentes.buscar(("%s %s" % (titulo, artista)).strip(), limite=8)
    except Exception:
        return None
    if not candidatos:
        return None
    mejor = candidatos[0]
    if mejor.get("confianza", 0) < fuentes.UMBRAL_CONFIANZA:
        return None
    filas = _db("SELECT * FROM canciones WHERE fuente=? AND id_externo=?",
                (mejor.get("fuente"), str(mejor.get("id_externo") or "")))
    if filas:
        return filas[0]                      # misma canción, otra vez
    cid = "m_" + secrets.token_hex(6)
    ahora = time.strftime("%Y-%m-%d %H:%M:%S")
    _db("INSERT OR REPLACE INTO canciones (id, titulo, artista, album, "
        "duracion, archivo, portada, anadido, fuente, id_externo, "
        "referencia, portada_url, anio, previa, usuario_id) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (cid, (mejor.get("titulo") or "")[:200],
         (mejor.get("artista") or "")[:200],
         (mejor.get("album") or "")[:200],
         float(mejor.get("duracion") or 0), "",
         (mejor.get("portada") or "")[:400], ahora,
         mejor.get("fuente"), str(mejor.get("id_externo") or ""),
         (mejor.get("referencia") or "")[:400],
         (mejor.get("portada") or "")[:400],
         (mejor.get("anio") or "")[:8],
         (mejor.get("previa") or "")[:400], usuario_id))
    filas = _db("SELECT * FROM canciones WHERE id=?", (cid,))
    return filas[0] if filas else None


def _permiso_lista(u, lid):
    """¿Qué puede hacer este usuario con esta lista? Devuelve (ve, edita).

    El dueño ve y edita siempre. Los demás, si están en la tabla de
    compartidas: ven siempre y editan solo quien tenga puede_editar. Las
    listas antiguas marcadas «familiares» (compartida=1, antes de existir la
    tabla de compartidas) las ve todo el mundo pero no las edita.
    """
    filas = _db("SELECT * FROM listas WHERE id=?", (lid,))
    if not filas:
        return False, False
    l = filas[0]
    if l["usuario_id"] == u["id"]:
        return True, True
    filas = _db("SELECT puede_editar FROM lista_compartida "
                "WHERE lista_id=? AND usuario_id=?", (lid, u["id"]))
    if filas:
        return True, bool(filas[0]["puede_editar"])
    return False, False


def _lista_de(u, lid):
    """La fila de la lista si el usuario puede verla; si no, None."""
    ve, _ = _permiso_lista(u, lid)
    if not ve:
        return None
    filas = _db("SELECT * FROM listas WHERE id=?", (lid,))
    return filas[0] if filas else None
    n = (nombre or "").strip().lower()
    for u in usuarios()["usuarios"]:
        if u["usuario"].lower() == n:
            return u
    return None


def usuario_por_nombre(nombre):
    for u in usuarios()["usuarios"]:
        if u["usuario"] == nombre:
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
    CREATE TABLE IF NOT EXISTS lista_compartida (
      lista_id TEXT, usuario_id TEXT, puede_editar INTEGER DEFAULT 1,
      cuando TEXT,
      PRIMARY KEY (lista_id, usuario_id)
    );
    CREATE TABLE IF NOT EXISTS historial (
      usuario_id TEXT, cancion_id TEXT, cuando TEXT, segundos REAL
    );
    CREATE TABLE IF NOT EXISTS sesiones (
      token_hash TEXT PRIMARY KEY, usuario_id TEXT, expira_en REAL
    );
    CREATE TABLE IF NOT EXISTS novedades_vistas (
      usuario_id TEXT, version TEXT, cuando TEXT,
      PRIMARY KEY (usuario_id, version)
    );
    """)
    # Columnas de la biblioteca de REFERENCIAS: la canción se guarda con sus
    # metadatos y la referencia para volver a resolverla, nunca con el audio.
    # ALTER TABLE sobre una tabla que ya existe no falla si se comprueba antes.
    for col, tipo in (("fuente", "TEXT"), ("id_externo", "TEXT"),
                      ("referencia", "TEXT"), ("portada_url", "TEXT"),
                      ("anio", "TEXT"), ("previa", "TEXT"),
                      ("usuario_id", "TEXT")):
        try:
            _conn.c.execute("ALTER TABLE canciones ADD COLUMN %s %s" % (col, tipo))
        except Exception:
            pass            # la columna ya está: nada que hacer
    # Migración única: las listas que eran «familiares» (compartida=1, un sí/no
    # global) pasan a la tabla de compartidas con TODOS los usuarios, para que
    # nadie pierda el acceso que tenía. La condición (tabla vacía y todavía
    # queda alguna lista «familiar» antigua) hace que se ejecuta una sola vez:
    # en cuanto se comparte algo por el camino nuevo, la tabla deja de estar
    # vacía; y si se quita el último compartido, la lista deja de ser «familiar».
    if (_conn.c.execute("SELECT COUNT(*) FROM lista_compartida").fetchone()[0] == 0
            and _conn.c.execute("SELECT COUNT(*) FROM listas WHERE compartida=1").fetchone()[0]):
        antiguas = _conn.c.execute(
            "SELECT id, usuario_id FROM listas WHERE compartida=1").fetchall()
        todos = [r["id"] for r in _conn.c.execute("SELECT id FROM usuarios").fetchall()]
        for lid, dueno in antiguas:
            for uid in todos:
                if uid == dueno:
                    continue
                _conn.c.execute(
                    "INSERT OR IGNORE INTO lista_compartida "
                    "(lista_id, usuario_id, puede_editar, cuando) "
                    "VALUES (?,?,0,?)", (lid, uid, time.strftime("%Y-%m-%d %H:%M:%S")))
        # La marca vieya ya está copiada a la tabla: se limpia para que no
        # vuelva a significar «visible para todos» nunca más.
        _conn.c.execute("UPDATE listas SET compartida=0 WHERE compartida=1")
        _conn.c.commit()
    _conn.c.commit()


def sembrar_biblioteca():
    """Las tres pistas de prueba, UNA sola vez en la vida del instalación.

    Antes se sembraba siempre que la biblioteca estuviera vacía, así que si
    borrabas las tres te volvían a aparecer en el siguiente arranque. Ahora
    queda marcado en la configuración: quien quiera empezar en blanco puede
    hacerlo, y no hay forma de que las vuelvan a meter a escondidas."""
    if config_leer().get("sembrado"):
        return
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
        # Columnas explícitas: la tabla tiene más columnas desde que la
        # biblioteca guarda también las REFERENCIAS de las canciones de
        # internet, y un INSERT a pelo con las ocho de siempre fallaría.
        _db("INSERT OR REPLACE INTO canciones (id, titulo, artista, album, "
            "duracion, archivo, portada, anadido) VALUES (?,?,?,?,?,?,?,?)",
            f + (ahora,))
    # Queda marcado: nunca más se sembrará, ni aunque se borren las tres.
    config_guardar({"sembrado": True})
    return True


# ------------------------------------------------------------ configuración
CONFIG_POR_DEFECTO = {
    # Si está activo, cuando una canción no tenga letra se busca en internet
    # por título, artista y duración. Solo viajan esos tres datos.
    "letras_internet": True,
    # Sistema de novedades (panel flotante al entrar tras una actualización).
    "novedades_activas": True,
    "novedades_segundos": 10,
    # Contenido por versión, en lenguaje cotidiano. Lo escribe el administrador
    # desde el panel; aquí queda el de la versión actual como semilla.
    "novedades": {
        VERSION_ACTUAL: {
            "mejoras": ["El inicio se ve en carruseles que se desplazan con el dedo"],
            "funciones": ["Importar listas de Deezer, M3U o texto pegado",
                          "Las 10 canciones de hoy en Deezer",
                          "Ver y ordenar la cola de reproducción"],
            "correcciones": ["La música ya se para al cerrar sesión",
                             "El karaoke salta al tocar una línea y cambia de vista al tocar el fondo"]
        }
    },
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


# ------------------------------------------------------------------- música
def _nombre_seguro(nombre):
    """Nombre de fichero sin sorpresas: sin barras, sin espacios raros."""
    n = re.sub(r"[^A-Za-z0-9._-]+", "_", (nombre or "").strip())
    return n.strip("._-")[:120] or "archivo"


def _parece_audio(datos, ext):
    """Comprueba las primeras bytes: nadie sube un .mp3 que en realidad es

    un ejecutable renombrado."""
    firmas = {
        ".mp3": lambda d: d[:3] == b"ID3" or d[:2] in (b"\xff\xfb", b"\xff\xf3",
                                                      b"\xff\xf2", b"\xff\xfa"),
        ".m4a": lambda d: d[4:8] == b"ftyp",
        ".ogg": lambda d: d[:4] == b"OggS",
        ".wav": lambda d: d[:4] == b"RIFF" and d[8:12] == b"WAVE",
        ".flac": lambda d: d[:4] == b"fLaC",
        ".webm": lambda d: d[:4] == b"\x1aE\xdf\xa3",
    }
    return firmas.get(ext, lambda d: False)(datos)


def _parece_imagen(datos, ext):
    firmas = {
        ".jpg": lambda d: d[:3] == b"\xff\xd8\xff",
        ".jpeg": lambda d: d[:3] == b"\xff\xd8\xff",
        ".png": lambda d: d[:4] == b"\x89PNG",
        ".gif": lambda d: d[:3] == b"GIF8",
        ".webp": lambda d: d[:4] == b"RIFF" and d[8:12] == b"WEBP",
    }
    return firmas.get(ext, lambda d: False)(datos)


def guardar_audio(cid, nombre, datos):
    """Guarda el fichero de música y devuelve el nombre con el que se

    referencia desde la base (musica/<id>.<ext>)."""
    ext = os.path.splitext(nombre or "")[1].lower()
    if ext not in TIPOS_AUDIO:
        return None, "formato no admitido (%s)" % (ext or "sin extensión")
    if not _parece_audio(datos, ext):
        return None, "el contenido no parece un fichero de audio"
    os.makedirs(RUTA_MUSICA, exist_ok=True)
    archivo = "%s%s" % (cid, ext)
    with open(os.path.join(RUTA_MUSICA, archivo), "wb") as f:
        f.write(datos)
    return "musica/" + archivo, None


def guardar_caratura(cid, datos, nombre=""):
    ext = os.path.splitext(nombre or "")[1].lower() or ".jpg"
    if ext not in (".jpg", ".jpeg", ".png", ".gif", ".webp"):
        return None, "la carátula debe ser JPG, PNG, GIF o WebP"
    if not _parece_imagen(datos, ext):
        return None, "el contenido no parece una imagen"
    os.makedirs(RUTA_CARATULAS, exist_ok=True)
    archivo = "%s%s" % (cid, ext)
    with open(os.path.join(RUTA_CARATULAS, archivo), "wb") as f:
        f.write(datos)
    return "musica/caratulas/" + archivo, None


def borrar_archivo_musica(rutarelativa):
    """Borra un fichero de musica/ por su ruta relativa (musica/xxx.mp3)."""
    if not rutarelativa or not rutarelativa.startswith("musica/"):
        return
    try:
        os.remove(os.path.join(DATOS, *rutarelativa.split("/")))
    except Exception:
        pass


def registrar_cancion(titulo, artista, album, duracion, archivo, portada=""):
    cid = "m_" + secrets.token_hex(6)
    _db("INSERT OR REPLACE INTO canciones (id, titulo, artista, album, "
        "duracion, archivo, portada, anadido) VALUES (?,?,?,?,?,?,?,?)",
        (cid, titulo, artista or "", album or "", duracion or 0,
         archivo, portada or "", time.strftime("%Y-%m-%d %H:%M:%S")))
    return cid


def detectar_musica_nueva():
    """Registra la música que se haya copiado a datos/musica/ a mano.

    Sirve para cuando se traen los ficheros por FTP o por compartir ficheros
    en vez de subirlos desde el navegador. El nombre sigue el acuerdo

    "Artista - Título.mp3"; si no, se usa el nombre del fichero."""
    os.makedirs(RUTA_MUSICA, exist_ok=True)
    conocidos = {c["archivo"] for c in _db("SELECT archivo FROM canciones")}
    nuevas = []
    for nombre in sorted(os.listdir(RUTA_MUSICA)):
        ruta = os.path.join(RUTA_MUSICA, nombre)
        if not os.path.isfile(ruta):
            continue
        ext = os.path.splitext(nombre)[1].lower()
        if ext not in TIPOS_AUDIO:
            continue
        if "musica/" + nombre in conocidos:
            continue
        base = os.path.splitext(nombre)[0]
        artista, titulo = "", base
        if " - " in base:
            artista, titulo = base.split(" - ", 1)
        elif "—" in base:
            artista, titulo = base.split("—", 1)
        cid = registrar_cancion(titulo.strip() or base, artista.strip(),
                                "", 0, "musica/" + nombre)
        nuevas.append({"id": cid, "titulo": titulo.strip() or base})
    return nuevas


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
def _host_privado(url):
    """Anti-SSRF: nadie use este paso para alcanzar la red interna.

    Es la misma idea que usa el importador de SkateDS (`_host_permitido_importador`)."""
    import socket
    try:
        host = urlparse(url).hostname or ""
    except Exception:
        return True
    if not host or host in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):
        return True
    try:
        ip = socket.gethostbyname(host)
    except Exception:
        return True
    return (ip.startswith("10.") or ip.startswith("192.168.")
            or ip.startswith("169.254.") or ip.startswith("127.")
            or (ip.startswith("172.") and 16 <= int(ip.split(".")[1]) <= 31))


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

    def _audio_remoto(self):
        """Pasa el audio de la fuente al navegador TAL CUAL, con rangos.

        El navegador pide bytes concretos (Range) y aquí se le piden los
        mismos a la fuente: la reproducción es progresiva de verdad, se puede
        avanzar y retroceder, y no se descarga el fichero entero. Además la
        dirección real de la fuente no sale nunca al cliente."""
        u = self._usuario()
        if not u:
            self._json({"ok": False, "error": "sesión no válida"}, 401)
            return
        q = parse_qs(urlparse(self.path).query)
        url = (q.get("url") or [""])[0]
        if not url.startswith("https://") or _host_privado(url):
            self._json({"ok": False, "error": "dirección no permitida"}, 403)
            return
        import urllib.request
        cab = {"User-Agent": "Mozilla/5.0 (SoundDS; uso familiar privado)"}
        rango = self.headers.get("Range")
        if rango:
            cab["Range"] = rango
        for clave, param in (("Referer", "referer"), ("Origin", "origen")):
            if (q.get(param) or [""])[0]:
                cab[clave] = q[param][0]
        # El tipo que el cliente espera: si la fuente dice «video/…» (pasa con
        # los MP4 mezclados de YouTube) se usa el que indicó el resolvedor,
        # que es el de la pista de audio. Si no se pasa, el de la fuente.
        mime_querido = (q.get("mime") or [""])[0]
        try:
            req = urllib.request.Request(url, headers=cab)
            with urllib.request.urlopen(req, timeout=30) as f:
                self.send_response(f.status)
                tipo_fuente = f.headers.get("Content-Type") or ""
                if tipo_fuente.startswith("video/") and mime_querido:
                    tipo_fuente = mime_querido
                self.send_header("Content-Type", tipo_fuente or "audio/mp4")
                for h in ("Content-Length", "Content-Range", "Accept-Ranges"):
                    if f.headers.get(h):
                        self.send_header(h, f.headers[h])
                self.end_headers()
                while True:
                    bloque = f.read(65536)
                    if not bloque:
                        break
                    self.wfile.write(bloque)
        except Exception as e:
            try:
                self._json({"ok": False, "error": "la fuente no ha respondido: %s"
                            % str(e)[:120]}, 502)
            except Exception:
                pass

    def _leer_bytes(self, limite):
        """Cuerpo en crudo (subida de música y carátulas). Devuelve None si

        viene vacío o pasa del límite, para no llenar el disco sin querer.

        Si pasa del límite se cierra la conexión: el cuerpo sin leer dejaría

        la siguiente petición leída de más."""
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return None
        if n <= 0 or n > limite:
            self.close_connection = True
            return None
        try:
            return self.rfile.read(n)
        except Exception:
            return None

    # ------------------------------------------------------------- HTTP
    def do_GET(self):
        ruta = urlparse(self.path).path
        self._ruta = ruta
        if ruta.startswith("/api/"):
            if ruta == "/api/audio-remoto":
                self._audio_remoto()
                return
            self._api(ruta, {})
            return
        if ruta_protegida(ruta):
            self._json({"error": "no disponible"}, 403)
            return
        # La música y las carátulas subidas viven en datos/musica, que NUNCA
        # se sirve como /datos: tienen su propia dirección /musica/ con el
        # nombre del fichero (un identificador aleatorio), así no se puede
        # adivinar dónde están las credenciales.
        if ruta.startswith("/musica/"):
            rel = _nombre_seguro(unquote(urlparse(self.path).path)[len("/musica/"):])
            archivo = os.path.join(RUTA_MUSICA, rel)
            if not os.path.isfile(archivo):
                self._json({"error": "no encontrado"}, 404)
                return
            ext = os.path.splitext(archivo)[1].lower()
            tipo = TIPOS_AUDIO.get(ext) or ("image/png" if ext == ".png" else
                                            "image/jpeg" if ext in (".jpg", ".jpeg") else
                                            "application/octet-stream")
            try:
                tamaño = os.path.getsize(archivo)
                with open(archivo, "rb") as f:
                    self.send_response(200)
                    self.send_header("Content-Type", tipo)
                    self.send_header("Content-Length", str(tamaño))
                    # los ficheros no cambian: el nombre lleva el identificador
                    self.send_header("Cache-Control", "private, max-age=31536000, immutable")
                    self.end_headers()
                    shutil.copyfileobj(f, self.wfile)
            except Exception:
                pass
            return
        return super().do_GET()

    def do_POST(self):
        ruta = urlparse(self.path).path
        self._ruta = ruta
        # Las subidas llevan el fichero en crudo en el cuerpo: no se pueden
        # leer como JSON (y si se leyera antes, el fichero ya no estaría).
        if ruta in ("/api/admin/subir-audio", "/api/admin/subir-caratura"):
            # Sin sesión hay que responder 401, pero antes hay que LEER el
            # cuerpo: si no, la conexión queda desincronizada.
            if not self._usuario():
                self._leer_bytes(MAX_AUDIO)
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            self._api(ruta, {})
            return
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
                        "id": u["id"] if u else None,
                        "rol": u.get("rol") if u else None,
                        "version": version(),
                        "pref": u.get("pref", {}) if u else {}})
            return

        if ruta == "/api/salud":
            # Salud del servicio: pública, sin sesión, porque la consultan el
            # supervisor y las comprobaciones externas. No revela datos.
            try:
                _db("SELECT 1")
                bd = "ok"
            except Exception:
                bd = "error"
            self._json({"ok": bd == "ok", "version": VERSION_ACTUAL, "bd": bd})
            return

        if ruta == "/api/biblioteca":
            sembrar_biblioteca()
            filas = _db("SELECT * FROM canciones ORDER BY titulo")
            # De cada canción se dice si quien pregunta puede quitarla: la suya
            # sí; la de otro (o las sembradas) solo si administra. Sin sesión
            # (la biblioteca también se ve sin entrar) no se puede quitar nada.
            self._json({"canciones": [
                dict(f, puedoQuitar=bool(u) and (
                    f["usuario_id"] == u["id"] or u.get("rol") == "admin"))
                for f in filas]})
            return

        if ruta == "/api/cancion-quitar":
            # Quitar UNA canción de la biblioteca. Solo su dueño (o un
            # administrador, para las que no tienen dueño: las sembradas).
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            cid = cuerpo.get("id")
            filas = _db("SELECT * FROM canciones WHERE id=?", (cid,))
            if not filas:
                self._json({"ok": False, "error": "canción no encontrada"}, 404)
                return
            f = filas[0]
            if f["usuario_id"] != u["id"] and u.get("rol") != "admin":
                self._json({"ok": False,
                            "error": "esa canción la añadió otra persona"}, 403)
                return
            borrar_archivo_musica(f["archivo"])
            borrar_archivo_musica(f["portada"])
            _db("DELETE FROM canciones WHERE id=?", (cid,))
            _db("DELETE FROM favoritos WHERE cancion_id=? AND usuario_id=?",
                (cid, u["id"]))
            _db("DELETE FROM lista_canciones WHERE cancion_id=?", (cid,))
            self._json({"ok": True})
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
        if ruta == "/api/buscar":
            # BUSCAR y REPRODUCIR son cosas independientes: aquí solo se
            # buscan candidatos, no se guarda nada y no suena nada.
            texto = (cuerpo.get("texto") or "").strip()
            if len(texto) < 2:
                self._json({"resultados": [], "umbral": fuentes.UMBRAL_CONFIANZA})
                return
            resultados = []
            # 1) lo que ya hay en casa, siempre por delante. Se busca POR
            #    PALABRAS: "tema 1 viva la vida" encuentra "Tema 1", que una
            #    búsqueda de frase exacta no encontraría.
            palabras = [p for p in re.split(r"\s+", texto.lower()) if p]
            if palabras:
                # Cualquier palabra vale, pero las que aciertan más palabras
                # suben arriba: "tema 1 viva la vida" encuentra "Tema 1" y lo
                # pone el primero, que es lo que se espera de un buscador.
                condicion = " OR ".join(
                    ["(lower(titulo) LIKE ? OR lower(artista) LIKE ? "
                     "OR lower(album) LIKE ?)"] * len(palabras))
                params = []
                for p in palabras:
                    params += ["%" + p + "%"] * 3
                locales = _db("SELECT * FROM canciones WHERE " + condicion
                              + " LIMIT 40", params)
                def aciertos(c):
                    plano = ((c.get("titulo") or "") + " " + (c.get("artista") or "")
                             + " " + (c.get("album") or "")).lower()
                    return sum(1 for p in palabras if p in plano)
                for c in sorted(locales, key=aciertos, reverse=True):
                    if aciertos(c) > 0:
                        resultados.append(dict(c, fuente="local",
                                               confianza=round(aciertos(c) / len(palabras), 2)))
            # 2) un enlace de plataforma: se identifica y se busca por él
            enlace = fuentes.identificar_enlace(texto)
            if enlace:
                texto = enlace["texto"]
            # 3) el resto de fuentes
            try:
                resultados.extend(fuentes.buscar(texto))
            except Exception as e:
                print("[SoundDS] búsqueda en fuentes fallida: %s" % e)
            # Se devuelve todo (hasta 40): el frontal pagina de 20 en 20 con
            # «Ver más», para que se vean TODOS los resultados y no 25.
            resultados = resultados[:40]
            self._json({"resultados": resultados,
                        "total": len(resultados),
                        "umbral": fuentes.UMBRAL_CONFIANZA,
                        "enlace": enlace or None})
            return

        if ruta == "/api/resolver":
            # De dónde sale el audio de esta canción, en el momento de
            # reproducirla. Para las fuentes remotas la dirección caduca, así
            # que se resuelve cada vez y NUNCA se guarda en la biblioteca.
            ficha = cuerpo.get("ficha") or {}
            if not isinstance(ficha, dict):
                self._json({"ok": False, "error": "falta la canción"}, 400)
                return
            try:
                self._json(fuentes.resolver(ficha))
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        if ruta == "/api/guardar":
            # GUARDAR EN BIBLIOTECA = guardar la ficha y sus referencias.
            # Ni un byte de audio: el audio se resuelve cuando se reproduce.
            ficha = cuerpo.get("ficha") or {}
            fuente = (ficha.get("fuente") or "").strip()
            titulo = (ficha.get("titulo") or "").strip()
            if not fuente or not titulo:
                self._json({"ok": False, "error": "falta título o fuente"}, 400)
                return
            id_externo = str(ficha.get("id_externo") or "")
            # misma canción encontrada por dos miembros = la misma ficha
            previa = None
            if id_externo:
                filas = _db("SELECT * FROM canciones WHERE fuente=? AND id_externo=?",
                            (fuente, id_externo))
                previa = filas[0] if filas else None
            if previa:
                self._json({"ok": True, "cancion": previa, "reutilizada": True})
                return
            cid = "m_" + secrets.token_hex(6)
            _db("INSERT OR REPLACE INTO canciones VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (cid, titulo[:200], (ficha.get("artista") or "")[:200],
                 (ficha.get("album") or "")[:200], float(ficha.get("duracion") or 0),
                 # archivo vacío a propósito: en la biblieta va la REFERENCIA,
                 # no el audio. El audio se resuelve al reproducir.
                 "", (ficha.get("portada") or "")[:400],
                 time.strftime("%Y-%m-%d %H:%M:%S"),
                 fuente, id_externo, (ficha.get("referencia") or "")[:400],
                 (ficha.get("portada") or "")[:400],
                 (ficha.get("anio") or "")[:8], (ficha.get("previa") or "")[:400],
                 u["id"]))
            filas = _db("SELECT * FROM canciones WHERE id=?", (cid,))
            self._json({"ok": True, "cancion": filas[0]})
            return

        # ------------------------------------------------------- listas (Fase D)
        if ruta == "/api/usuarios" and self.command == "GET":
            # Solo nombre de usuario: nunca el correo ni nada interno. Sirve
            # para elegir con quién compartir una lista.
            self._json({"usuarios": [
                {"id": x["id"], "usuario": x["usuario"]}
                for x in usuarios()["usuarios"] if x["id"] != u["id"]]})
            return

        if ruta == "/api/listas":
            if self.command == "GET":
                # Las mías y las que han compartido conmigo. Las privadas de
                # otro, ni se ven.
                listas = _db(
                    "SELECT * FROM listas WHERE usuario_id=? OR id IN "
                    "(SELECT lista_id FROM lista_compartida WHERE usuario_id=?) "
                    "ORDER BY cuando DESC LIMIT 100", (u["id"], u["id"]))
                self._json({"listas": listas})
                return
            nombre = (cuerpo.get("nombre") or "").strip()
            if not nombre or len(nombre) > 60:
                self._json({"ok": False, "error": "ponle un nombre (hasta 60 letras)"}, 400)
                return
            lid = "l_" + secrets.token_hex(6)
            # Una lista nace PRIVADA. Compartirla es otro paso, que se hace
            # con /api/lista-compartir eligiendo usuario por usuario.
            _db("INSERT INTO listas VALUES (?,?,?,?,?)",
                (lid, u["id"], nombre[:60], 0,
                 time.strftime("%Y-%m-%d %H:%M:%S")))
            filas = _db("SELECT * FROM listas WHERE id=?", (lid,))
            self._json({"ok": True, "lista": filas[0]})
            return

        if ruta == "/api/lista":
            lid = (parse_qs(urlparse(self.path).query).get("id") or [""])[0]
            ve, edita = _permiso_lista(u, lid)
            if not ve:
                self._json({"ok": False, "error": "lista desconocida"}, 404)
                return
            filas = _db("SELECT * FROM listas WHERE id=?", (lid,))
            canciones = _db("SELECT c.* FROM canciones c JOIN lista_canciones lc "
                            "ON lc.cancion_id = c.id WHERE lc.lista_id=? "
                            "ORDER BY lc.orden, lc.rowid", (lid,))
            self._json({"ok": True, "lista": filas[0],
                        "canciones": canciones,
                        "puedoEditar": edita,
                        "esMia": filas[0]["usuario_id"] == u["id"]})
            return

        if ruta == "/api/lista-anadir":
            # Añadir a una lista guarda una REFERENCIA a la ficha: no copia la
            # canción en la biblioteca y no descarga nada.
            lid = cuerpo.get("lista")
            cid = cuerpo.get("cancion")
            ve, edita = _permiso_lista(u, lid)
            if not ve:
                self._json({"ok": False, "error": "lista desconocida"}, 404)
                return
            if not edita:
                self._json({"ok": False,
                            "error": "solo escuchas esta lista: no puedes cambiarla"}, 403)
                return
            if not _db("SELECT id FROM canciones WHERE id=?", (cid,)):
                self._json({"ok": False, "error": "canción desconocida"}, 404)
                return
            if _db("SELECT 1 FROM lista_canciones WHERE lista_id=? AND cancion_id=?",
                   (lid, cid)):
                self._json({"ok": True, "yaEstaba": True})
                return
            orden = _db("SELECT MAX(orden) AS m FROM lista_canciones WHERE lista_id=?",
                        (lid,))[0]["m"] or 0
            _db("INSERT INTO lista_canciones VALUES (?,?,?)", (lid, cid, orden + 1))
            self._json({"ok": True})
            return

        if ruta == "/api/lista-quitar":
            lid, cid = cuerpo.get("lista"), cuerpo.get("cancion")
            ve, edita = _permiso_lista(u, lid)
            if not ve:
                self._json({"ok": False, "error": "lista desconocida"}, 404)
                return
            if not edita:
                self._json({"ok": False,
                            "error": "solo escuchas esta lista: no puedes cambiarla"}, 403)
                return
            _db("DELETE FROM lista_canciones WHERE lista_id=? AND cancion_id=?",
                (lid, cid))
            self._json({"ok": True})
            return

        if ruta == "/api/lista-renombrar":
            lid = cuerpo.get("lista")
            nombre = (cuerpo.get("nombre") or "").strip()
            if not nombre or len(nombre) > 60:
                self._json({"ok": False, "error": "ponle un nombre"}, 400)
                return
            if not _db("SELECT 1 FROM listas WHERE id=? AND usuario_id=?", (lid, u["id"])):
                self._json({"ok": False, "error": "solo el dueño renombra su lista"}, 403)
                return
            _db("UPDATE listas SET nombre=? WHERE id=?", (nombre[:60], lid))
            self._json({"ok": True})
            return

        if ruta == "/api/lista-orden":
            lid, canciones = cuerpo.get("lista"), cuerpo.get("canciones") or []
            if not isinstance(canciones, list) or len(canciones) > 500:
                self._json({"ok": False, "error": "orden no válido"}, 400)
                return
            ve, edita = _permiso_lista(u, lid)
            if not ve:
                self._json({"ok": False, "error": "lista desconocida"}, 404)
                return
            if not edita:
                self._json({"ok": False,
                            "error": "solo escuchas esta lista: no puedes cambiarla"}, 403)
                return
            for i, cid in enumerate(canciones):
                _db("UPDATE lista_canciones SET orden=? WHERE lista_id=? AND cancion_id=?",
                    (i, lid, cid))
            self._json({"ok": True})
            return

        if ruta == "/api/lista-borrar":
            lid = cuerpo.get("lista")
            if not _db("SELECT 1 FROM listas WHERE id=? AND usuario_id=?", (lid, u["id"])):
                self._json({"ok": False, "error": "solo el dueño borra su lista"}, 403)
                return
            _db("DELETE FROM listas WHERE id=?", (lid,))
            _db("DELETE FROM lista_canciones WHERE lista_id=?", (lid,))
            _db("DELETE FROM lista_compartida WHERE lista_id=?", (lid,))
            self._json({"ok": True})
            return

        # ---- compartir una lista, usuario por usuario ----
        # Lo hace el DUEÑO desde su Configuración (no es cosa de administración):
        # cada usuario decide con quién comparte cada lista suya.
        if ruta == "/api/lista-compartir":
            lid = cuerpo.get("lista") if self.command == "POST" else \
                (parse_qs(urlparse(self.path).query).get("lista") or [""])[0]
            if self.command == "GET":
                # Con quién está compartida y qué puede hacer cada uno.
                filas = _db("SELECT usuario_id, puede_editar FROM lista_compartida "
                            "WHERE lista_id=?", (lid,))
                demas = [x for x in usuarios()["usuarios"] if x["id"] != u["id"]]
                self._json({
                    "compartido": [
                        {"usuario": x["usuario"], "id": x["id"],
                         "edita": bool(next((f["puede_editar"] for f in filas
                                             if f["usuario_id"] == x["id"]), 0))}
                        for x in demas],
                    "mias": bool(_db("SELECT 1 FROM listas WHERE id=? AND usuario_id=?",
                                     (lid, u["id"])))
                })
                return
            if not _db("SELECT 1 FROM listas WHERE id=? AND usuario_id=?", (lid, u["id"])):
                self._json({"ok": False,
                            "error": "solo el dueño comparte su lista"}, 403)
                return
            elegidos = cuerpo.get("usuarios") or []
            edita = bool(cuerpo.get("puedeEditar", True))
            if not isinstance(elegidos, list) or len(elegidos) > 100:
                self._json({"ok": False, "error": "lista de usuarios no válida"}, 400)
                return
            # Solo se permiten usuarios que existen de verdad.
            validos = {x["id"] for x in usuarios()["usuarios"]}
            elegidos = [x for x in elegidos if x in validos and x != u["id"]][:100]
            _db("DELETE FROM lista_compartida WHERE lista_id=?", (lid,))
            ahora = time.strftime("%Y-%m-%d %H:%M:%S")
            for uid in elegidos:
                _db("INSERT OR REPLACE INTO lista_compartida "
                    "(lista_id, usuario_id, puede_editar, cuando) VALUES (?,?,?,?)",
                    (lid, uid, 1 if edita else 0, ahora))
            self._json({"ok": True, "compartidos": len(elegidos)})
            return

        if ruta == "/api/letra-guardar":
            # Poner la letra a mano: la pega o la sube quien administra y se
            # guarda en el equipo. La siguiente vez ya es local y no se busca
            # en internet.
            if self._solo_admin(u, ruta):
                return
            cid = cuerpo.get("cancion")
            if not _db("SELECT id FROM canciones WHERE id=?", (cid,)):
                self._json({"ok": False, "error": "canción no encontrada"}, 404)
                return
            texto = cuerpo.get("letra")
            if texto is not None:
                if len(texto) > 100000:
                    self._json({"ok": False, "error": "la letra es demasiado larga"}, 400)
                    return
                if not letra_guardar(cid, texto):
                    self._json({"ok": False, "error": "no se pudo guardar"}, 500)
                    return
            self._json({"ok": True, "letra": letra_local(cid)})
            return

        # ---- historial y estadísticas por usuario (Fase 6) ----
        if ruta == "/api/estadisticas":
            # CRITERIO DE "reproducción contada": una canción cuenta como
            # escuchada cuando se han oído 60 segundos O el 60% de su duración
            # (lo que sea mayor). Así, un inicio de 3 segundos que se descarta
            # no infla las estadísticas. Documentado en docs/SOUNDDS-ESTADO.md.
            MINIMO_SEGUNDOS = 60
            filas = _db("SELECT h.cancion_id AS cid, h.segundos AS seg, h.cuando "
                        "FROM historial h WHERE h.usuario_id=? "
                        "ORDER BY h.rowid DESC LIMIT 400", (u["id"],))
            por_cancion = {}
            for f in filas:
                cid = f["cid"]
                d = por_cancion.setdefault(cid, {"veces": 0, "segundos": 0.0,
                                                 "ultima": f["cuando"]})
                d["veces"] += 1
                d["segundos"] += f["seg"] or 0
            # canciones para el detalle
            canciones = {c["id"]: c for c in _db("SELECT * FROM canciones")}
            recientes, mas_escuchadas = [], []
            vistos = set()
            for f in filas:
                if f["cid"] in vistos:
                    continue
                vistos.add(f["cid"])
                c = canciones.get(f["cid"])
                if not c:
                    continue
                recientes.append(dict(c, cuando=f["cuando"], seg=f["seg"]))
                if len(recientes) >= 30:
                    break
            for cid, d in sorted(por_cancion.items(),
                                 key=lambda kv: -kv[1]["segundos"]):
                c = canciones.get(cid)
                if not c:
                    continue
                mas_escuchadas.append(dict(c, veces=d["veces"],
                                           segundos=round(d["segundos"], 1),
                                           ultima=d["ultima"]))
                if len(mas_escuchadas) >= 20:
                    break
            self._json({"recientes": recientes, "mas_escuchadas": mas_escuchadas})
            return

        if ruta == "/api/azar":
            # Cola aleatoria con canciones que ESTA cuenta ya ha escuchado.
            filas = _db("SELECT cancion_id AS cid, COUNT(*) AS veces, "
                        "SUM(segundos) AS seg FROM historial WHERE usuario_id=? "
                        "GROUP BY cancion_id ORDER BY veces DESC LIMIT 60",
                        (u["id"],))
            ids = [f["cid"] for f in filas]
            if not ids:
                self._json({"ok": False, "error": "todavía no has escuchado nada"})
                return
            import random as _rnd
            _rnd.shuffle(ids)
            canciones = []
            for cid in ids[:30]:
                filas = _db("SELECT * FROM canciones WHERE id=?", (cid,))
                if filas:
                    canciones.append(filas[0])
            self._json({"ok": True, "canciones": canciones})
            return

        # ---- sistema de novedades ----
        if ruta == "/api/novedades":
            cfg = config_leer()
            vistas = [r["version"] for r in
                      _db("SELECT version FROM novedades_vistas WHERE usuario_id=?",
                          (u["id"],))]
            todas = cfg.get("novedades", {})
            self._json({"activas": bool(cfg.get("novedades_activas", True)),
                        "segundos": int(cfg.get("novedades_segundos", 10)),
                        "version": VERSION_ACTUAL,
                        "actual": todas.get(VERSION_ACTUAL, {}),
                        "historial": [{"version": v, **c} for v, c in
                                      sorted(todas.items(), reverse=True)[:12]],
                        "vistas": vistas})
            return

        if ruta == "/api/novedades-vista":
            # Se marca SOLO cuando el panel se ha mostrado de verdad, y se
            # guarda por usuario y versión: así no reaparece al salir y volver
            # a entrar, ni al recargar.
            ver = (cuerpo.get("version") or "")[:20]
            if not ver:
                self._json({"ok": False, "error": "falta la versión"}, 400)
                return
            _db("INSERT OR IGNORE INTO novedades_vistas VALUES (?,?,?)",
                (u["id"], ver, time.strftime("%Y-%m-%d %H:%M:%S")))
            self._json({"ok": True})
            return

        if ruta == "/api/admin/novedades":
            if self._solo_admin(u, ruta):
                return
            cambios = {}
            for k in ("novedades_activas", "novedades_segundos", "novedades"):
                if k in cuerpo:
                    cambios[k] = cuerpo[k]
            if "novedades_segundos" in cambios:
                cambios["novedades_segundos"] = max(0, min(300, int(cambios["novedades_segundos"])))
            if "novedades" in cambios and not isinstance(cambios["novedades"], dict):
                self._json({"ok": False, "error": "contenido no válido"}, 400)
                return
            if cambios:
                config_guardar(cambios)
            self._json({"ok": True, "cfg": config_leer()})
            return

        # ---- ranking externo (Fase 7): Deezer, verificado sin clave ----
        if ruta == "/api/top10":
            try:
                self._json({"ok": True,
                            "resultados": fuentes.top10(limite=10)})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:120]})
            return

        # ---- importar listas (Fase 3): metadatos, nunca audio ----
        if ruta == "/api/importar":
            # Un enlace de lista de Deezer (verificado), un texto pegado con
            # una canción por línea o un M3U. Devuelve las canciones TAL CUAL
            # vienen, con su origen: la identificación con nuestras fuentes es
            # un paso aparte que hace el cliente.
            origen = (cuerpo.get("origen") or "").strip()
            datos = (cuerpo.get("datos") or "").strip()
            if not origen or not datos:
                self._json({"ok": False, "error": "falta el origen o los datos"}, 400)
                return
            try:
                canciones = fuentes.importar_lista(origen, datos)
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:150]})
                return
            self._json({"ok": True, "canciones": canciones,
                        "total": len(canciones)})
            return

        if ruta == "/api/identificar":
            # Identificar una canción importada con NUESTRAS fuentes y, si
            # encaja, dejar guardada su ficha (referencias, nunca audio).
            # Devuelve siempre lo que ha pasado: si no hay coincidencia
            # fiable, lo dice en lugar de inventarla.
            titulo = (cuerpo.get("titulo") or "").strip()
            artista = (cuerpo.get("artista") or "").strip()
            if not titulo:
                self._json({"ok": False, "error": "falta el título"}, 400)
                return
            try:
                candidatos = fuentes.buscar(("%s %s" % (titulo, artista)).strip(),
                                            limite=8)
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:120]})
                return
            if not candidatos:
                self._json({"ok": False, "motivo": "sin_candidatos"})
                return
            mejor = candidatos[0]
            guardar = cuerpo.get("guardar", True)
            if guardar and mejor.get("confianza", 0) >= fuentes.UMBRAL_CONFIANZA:
                # misma canción encontrada dos veces = la misma ficha
                filas = _db("SELECT * FROM canciones WHERE fuente=? AND id_externo=?",
                            (mejor.get("fuente"), str(mejor.get("id_externo") or "")))
                if filas:
                    ficha = filas[0]
                else:
                    cid = "m_" + secrets.token_hex(6)
                    ahora = time.strftime("%Y-%m-%d %H:%M:%S")
                    _db("INSERT OR REPLACE INTO canciones (id, titulo, artista, album, "
                        "duracion, archivo, portada, anadido, fuente, id_externo, "
                        "referencia, portada_url, anio, previa) "
                        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (cid, (mejor.get("titulo") or "")[:200],
                         (mejor.get("artista") or "")[:200],
                         (mejor.get("album") or "")[:200],
                         float(mejor.get("duracion") or 0), "",
                         (mejor.get("portada") or "")[:400], ahora,
                         mejor.get("fuente"), str(mejor.get("id_externo") or ""),
                         (mejor.get("referencia") or "")[:400],
                         (mejor.get("portada") or "")[:400],
                         (mejor.get("anio") or "")[:8],
                         (mejor.get("previa") or "")[:400]))
                    ficha = _db("SELECT * FROM canciones WHERE id=?", (cid,))[0]
                self._json({"ok": True, "cancion": ficha,
                            "confianza": mejor.get("confianza", 0),
                            "fuente": mejor.get("fuente"),
                            "alternativas": candidatos[:5]})
                return
            self._json({"ok": False, "motivo": "sin_confianza",
                        "confianza": mejor.get("confianza", 0),
                        "mejor": mejor, "alternativas": candidatos[:5]})
            return

        if ruta == "/api/importar-a-lista":
            """Traer una lista ENTERA de otra plataforma a una lista nuestra.

            Dos pasos, para que nada se guarde sin que la persona lo confirme:
              1) sin «confirmar»: se lee el origen y se dice CUÁNTAS canciones
                 entrarían (y cuáles son). No se guarda nada.
              2) con «confirmar»: se identifican y se añaden por TANDAS, para
                 que una lista de 100 canciones no deje la petición colgada.
            """
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            lid = cuerpo.get("lista")
            ve, edita = _permiso_lista(u, lid)
            if not ve:
                self._json({"ok": False, "error": "lista desconocida"}, 404)
                return
            if not edita:
                self._json({"ok": False,
                            "error": "solo escuchas esta lista"}, 403)
                return
            origen = (cuerpo.get("origen") or "").strip()
            datos = (cuerpo.get("datos") or "").strip()
            if not origen or not datos:
                self._json({"ok": False, "error": "falta el origen o el enlace"},
                            400)
                return
            try:
                canciones = fuentes.importar_lista(origen, datos)
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:150]})
                return
            if not canciones:
                self._json({"ok": False,
                            "error": "no he podido leer ninguna canción de ahí"},
                            400)
                return
            total = len(canciones)
            if not cuerpo.get("confirmar"):
                self._json({"ok": True, "total": total,
                            "canciones": canciones[:200]})
                return
            # ---- tanda: identificar y añadir ----
            try:
                desde = max(0, int(cuerpo.get("desde") or 0))
                cuantas = max(1, min(int(cuerpo.get("cuantas") or 5), 10))
            except Exception:
                desde, cuantas = 0, 5
            tanda = canciones[desde:desde + cuantas]
            anadidas, noEncontradas = [], []
            for c in tanda:
                ficha = _identificar_y_guardar(c.get("titulo") or "",
                                               c.get("artista") or "", u["id"])
                if not ficha:
                    noEncontradas.append({"titulo": c.get("titulo") or "",
                                          "artista": c.get("artista") or ""})
                    continue
                if _db("SELECT 1 FROM lista_canciones WHERE lista_id=? AND cancion_id=?",
                       (lid, ficha["id"])):
                    anadidas.append(ficha)          # ya estaba: no se duplica
                    continue
                orden = _db("SELECT MAX(orden) AS m FROM lista_canciones "
                            "WHERE lista_id=?", (lid,))[0]["m"] or 0
                _db("INSERT INTO lista_canciones VALUES (?,?,?)",
                    (lid, ficha["id"], orden + 1))
                anadidas.append(ficha)
            self._json({"ok": True, "total": total,
                        "procesadas": desde + len(tanda),
                        "quedan": max(0, total - (desde + len(tanda))),
                        "anadidas": len(anadidas),
                        "noEncontradas": noEncontradas})
            return

        if ruta == "/api/biblioteca-ficha":
            # La biblioteca central: fichas compartidas. Los datos personales
            # (favoritos, historial, listas) NO viajan aquí.
            filas = _db("SELECT * FROM canciones ORDER BY anadido DESC")
            self._json({"canciones": filas})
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
            if self.command == "GET":
                # "Seguid escuchando": la última vez que se tocó cada canción
                # y por dónde iba. La fila más reciente de cada canción es la
                # que guarda la posición buena.
                ultimas = _db(
                    "SELECT cancion_id AS cid, segundos AS seg, cuando "
                    "FROM historial WHERE usuario_id=? AND rowid IN "
                    "(SELECT MAX(rowid) FROM historial WHERE usuario_id=? "
                    " GROUP BY cancion_id) "
                    "ORDER BY rowid DESC LIMIT 24", (u["id"], u["id"]))
                canciones = []
                for fila in ultimas:
                    filas = _db("SELECT * FROM canciones WHERE id=?",
                                (fila["cid"],))
                    if filas:
                        c = filas[0]
                        c["seguir"] = fila["seg"] or 0
                        c["cuando"] = fila["cuando"]
                        canciones.append(c)
                self._json({"canciones": canciones})
                return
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
            # La clave puede ponerla el administrador a mano (para darle una que
            # la persona recuerde). Si no la pone, se genera en el servidor: no
            # la elige nadie, no viaja por la red y se muestra UNA sola vez.
            clave_puesta = (cuerpo.get("clave") or "").strip()
            generada = not clave_puesta
            clave0 = secrets.token_urlsafe(10) if generada else clave_puesta
            nuevo, err = crear_usuario(cuerpo.get("usuario"), clave0,
                                       cuerpo.get("email"),
                                       cuerpo.get("rol", "familiar"))
            if err:
                self._json({"ok": False, "error": err}, 400)
                return
            enviado = False
            if nuevo.get("email"):
                # Si la clave la puso el administrador, NO se manda por correo:
                # ya la sabe él y no debe viajar por un canal que no controla.
                if generada:
                    cuerpo_correo = (
                        "Se ha creado tu cuenta de SoundDS.\n\n"
                        "Usuario: %s\nClave:   %s\n\nCámbiala al entrar."
                        % (nuevo["usuario"], clave0))
                else:
                    cuerpo_correo = (
                        "Se ha creado tu cuenta de SoundDS.\n\n"
                        "Usuario: %s\n\nLa contraseña te la dirá quien creó la "
                        "cuenta. Cámbiala al entrar." % nuevo["usuario"])
                enviado = enviar_correo(
                    nuevo["email"], "Tu cuenta de SoundDS", cuerpo_correo)
            if generada:
                self._json({"ok": True, "clave_inicial": clave0,
                            "correo_enviado": enviado})
            else:
                self._json({"ok": True, "clave_puesta": True,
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

        if ruta == "/api/admin/usuario-editar":
            if self._solo_admin(u, ruta):
                return
            objetivo = (cuerpo.get("usuario") or "").strip()
            d = usuarios()
            cand = next((x for x in d["usuarios"] if x["usuario"] == objetivo), None)
            if not cand:
                self._json({"ok": False, "error": "usuario no encontrado"}, 404)
                return
            # Nadie se queda sin administrador: si se edita a sí mismo y le
            # quita el rol, se rechaza (si no, se queda fuera de su panel).
            rol = cuerpo.get("rol")
            if rol in ("admin", "familiar"):
                if cand["usuario"] == u["usuario"] and rol != "admin":
                    self._json({"ok": False,
                                "error": "no puedes quitarte a ti mismo el rol de administrador"}, 400)
                    return
                cand["rol"] = rol
            if cuerpo.get("email") is not None:
                cand["email"] = (cuerpo.get("email") or "").strip().lower()[:200]
            _escribir_json(RUTA_USUARIOS, d)
            self._json({"ok": True})
            return

        if ruta == "/api/admin/usuario-clave":
            if self._solo_admin(u, ruta):
                return
            objetivo = (cuerpo.get("usuario") or "").strip()
            d = usuarios()
            cand = next((x for x in d["usuarios"] if x["usuario"] == objetivo), None)
            if not cand:
                self._json({"ok": False, "error": "usuario no encontrado"}, 404)
                return
            clave0 = secrets.token_urlsafe(10)
            sal = _salt()
            cand["sal"] = sal
            cand["hash"] = hash_clave(clave0, sal)
            cand["clave_cambiada"] = time.strftime("%Y-%m-%d %H:%M:%S")
            _escribir_json(RUTA_USUARIOS, d)
            enviado = False
            if cand.get("email"):
                enviado = enviar_correo(
                    cand["email"], "Tu nueva clave de SoundDS",
                    "Se ha restablecido tu clave de SoundDS.\n\nUsuario: %s\nClave:   %s\n\nCámbiala al entrar."
                    % (cand["usuario"], clave0))
            self._json({"ok": True, "clave_inicial": clave0, "correo_enviado": enviado})
            return

        if ruta == "/api/admin/usuario-borrar":
            if self._solo_admin(u, ruta):
                return
            objetivo = (cuerpo.get("usuario") or "").strip()
            if objetivo == u["usuario"]:
                self._json({"ok": False,
                            "error": "no puedes borrar tu propia cuenta desde aquí"}, 400)
                return
            d = usuarios()
            cand = next((x for x in d["usuarios"] if x["usuario"] == objetivo), None)
            if not cand:
                self._json({"ok": False, "error": "usuario no encontrado"}, 404)
                return
            d["usuarios"] = [x for x in d["usuarios"] if x["usuario"] != objetivo]
            _escribir_json(RUTA_USUARIOS, d)
            # Sus datos personales se van con él: favoritos, historial,
            # sesiones y listas. La biblioteca central NO se toca.
            _db("DELETE FROM favoritos WHERE usuario_id=?", (cand["id"],))
            _db("DELETE FROM historial WHERE usuario_id=?", (cand["id"],))
            _db("DELETE FROM listas WHERE usuario_id=?", (cand["id"],))
            self._json({"ok": True})
            return

        if ruta == "/api/admin/resembrar":
            if self._solo_admin(u, ruta):
                return
            sembrar_biblioteca()
            self._json({"ok": True})
            return

        # -------- subir música de verdad --------
        if ruta == "/api/admin/subir-audio":
            # El cuerpo se lee ANTES de cualquier rechazo: si se responde sin
            # haberlo leído, la conexión queda desincronizada y la petición
            # siguiente se lee como basura (comprobado con una subida real).
            datos = self._leer_bytes(MAX_AUDIO)
            if self._solo_admin(u, ruta):
                return
            q = parse_qs(urlparse(self.path).query)
            nombre = (q.get("nombre") or ["cancion.mp3"])[0]
            titulo = (q.get("titulo") or [os.path.splitext(nombre)[0]])[0]
            artista = (q.get("artista") or [""])[0]
            album = (q.get("album") or [""])[0]
            if not datos:
                self._json({"ok": False,
                            "error": "no llegó el fichero o es demasiado grande"}, 400)
                return
            cid = "m_" + secrets.token_hex(6)
            archivo, err = guardar_audio(cid, nombre, datos)
            if err:
                self._json({"ok": False, "error": err}, 400)
                return
            _db("INSERT OR REPLACE INTO canciones (id, titulo, artista, album, "
                "duracion, archivo, portada, anadido) VALUES (?,?,?,?,?,?,?,?)",
                (cid, titulo[:200], artista[:200], album[:200], 0,
                 archivo, "", time.strftime("%Y-%m-%d %H:%M:%S")))
            filas = _db("SELECT * FROM canciones WHERE id=?", (cid,))
            self._json({"ok": True, "cancion": filas[0]})
            return

        if ruta == "/api/admin/subir-caratura":
            datos = self._leer_bytes(MAX_IMAGEN)
            if self._solo_admin(u, ruta):
                return
            q = parse_qs(urlparse(self.path).query)
            cid = (q.get("cancion") or [""])[0]
            nombre = (q.get("nombre") or ["caratula.jpg"])[0]
            if not _db("SELECT id FROM canciones WHERE id=?", (cid,)):
                self._json({"ok": False, "error": "canción no encontrada"}, 404)
                return
            if not datos:
                self._json({"ok": False,
                            "error": "no llegó la imagen o es demasiado grande"}, 400)
                return
            ruta_rel, err = guardar_caratura(cid, datos, nombre)
            if err:
                self._json({"ok": False, "error": err}, 400)
                return
            _db("UPDATE canciones SET portada=? WHERE id=?", (ruta_rel, cid))
            self._json({"ok": True, "portada": ruta_rel})
            return

        if ruta == "/api/admin/cancion-metadatos":
            if self._solo_admin(u, ruta):
                return
            cid = cuerpo.get("id")
            if not _db("SELECT id FROM canciones WHERE id=?", (cid,)):
                self._json({"ok": False, "error": "canción no encontrada"}, 404)
                return
            cambios = []
            params = []
            for campo, clave in (("titulo", "titulo"), ("artista", "artista"),
                                 ("album", "album"), ("portada", "portada")):
                if cuerpo.get(clave) is not None:
                    cambios.append(campo + "=?")
                    params.append(str(cuerpo[clave])[:200])
            if cuerpo.get("duracion") is not None:
                cambios.append("duracion=?")
                params.append(float(cuerpo.get("duracion") or 0))
            if cambios:
                params.append(cid)
                _db("UPDATE canciones SET " + ", ".join(cambios) + " WHERE id=?",
                    params)
            filas = _db("SELECT * FROM canciones WHERE id=?", (cid,))
            self._json({"ok": True, "cancion": filas[0]})
            return

        if ruta == "/api/admin/cancion-borrar":
            if self._solo_admin(u, ruta):
                return
            cid = cuerpo.get("id")
            filas = _db("SELECT * FROM canciones WHERE id=?", (cid,))
            if not filas:
                self._json({"ok": False, "error": "canción no encontrada"}, 404)
                return
            borrar_archivo_musica(filas[0]["archivo"])
            borrar_archivo_musica(filas[0]["portada"])
            _db("DELETE FROM canciones WHERE id=?", (cid,))
            _db("DELETE FROM favoritos WHERE cancion_id=?", (cid,))
            _db("DELETE FROM lista_canciones WHERE cancion_id=?", (cid,))
            self._json({"ok": True})
            return

        if ruta == "/api/admin/detectar-musica":
            if self._solo_admin(u, ruta):
                return
            nuevas = detectar_musica_nueva()
            self._json({"ok": True, "nuevas": nuevas})
            return

        if ruta == "/api/admin/correo-masivo":
            """Envía un correo a un usuario, a varios concretos o a todos.

            Siempre en CCO: nadie ve los correos de los demás. Lo hace el
            administrador, y los usuarios que no tengan correo simplemente se
            descuentan (se dice cuántos se han quedado fuera)."""
            if self._solo_admin(u, ruta):
                return
            d = usuarios()
            por_id = {x["id"]: x for x in d["usuarios"]}
            a_quien = cuerpo.get("a") or "todos"
            if a_quien == "uno":
                elegidos = [cuerpo.get("usuario") or ""]
            elif a_quien == "seleccionados":
                elegidos = cuerpo.get("usuarios") or []
            else:
                elegidos = list(por_id.keys())
            # solo los que tienen correo: los demás se cuentan aparte
            destinos, sin_correo = [], []
            for uid in elegidos:
                x = por_id.get(uid)
                if not x:
                    continue
                if (x.get("email") or "").strip():
                    destinos.append(x["email"].strip())
                else:
                    sin_correo.append(x["usuario"])
            asunto = (cuerpo.get("asunto") or "").strip() or "SoundDS"
            texto = cuerpo.get("cuerpo") or ""
            if not destinos:
                self._json({"ok": False,
                            "error": "ninguno de los elegidos tiene correo"},
                            400)
                return
            n, error = enviar_correo_bcc(destinos, asunto, texto,
                                         cuerpo.get("remitente") or "SoundDS")
            self._json({"ok": error is None, "enviados": n,
                        "sinCorreo": sin_correo,
                        "error": error})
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

    # Usuario administrador de primer arranque.
    #
    # Dos formas de crearlo, ambas sin que la clave viaje por ningún sitio
    # que no sea tu propio panel:
    #
    #   1. SOUNDDS_ADMIN_CLAVE puesta en las variables de entorno del
    #      contenedor: la clave es la TUYA, escrita por ti en el panel. El
    #      servidor nunca la imprime ni la registra. Es la forma recomendada
    #      para producción (y la que permite desplegar sin que nadie más que
    #      tú conozca la clave de administrador).
    #   2. Si no se pone esa variable, se genera una aleatoria y se muestra
    #      UNA sola vez por consola; después solo vive el hash.
    #
    # SOUNDDS_ADMIN_USUARIO (por omisión "admin") permite usar otro nombre
    # de usuario. La clave se puede cambiar desde la app al entrar.
    if not usuarios()["usuarios"]:
        admin_usuario = os.environ.get("SOUNDDS_ADMIN_USUARIO") or "admin"
        clave_puesta = os.environ.get("SOUNDDS_ADMIN_CLAVE") or ""
        if clave_puesta:
            clave = clave_puesta
            crear_usuario(admin_usuario, clave, "", rol="admin")
            print("=" * 62)
            print("  SoundDS — administrador creado con la clave de")
            print("  SOUNDDS_ADMIN_CLAVE (la del panel, no se muestra aquí).")
            print("  usuario: %s" % admin_usuario)
            print("  Ya puedes entrar y cambiarla desde la app.")
            print("=" * 62)
        else:
            clave = secrets.token_urlsafe(10)
            crear_usuario(admin_usuario, clave, "", rol="admin")
            print("=" * 62)
            print("  SoundDS — usuario administrador creado")
            print("  usuario: %s" % admin_usuario)
            print("  clave:   %s" % clave)
            print("  Guárdala: no se volverá a mostrar. Cámbiala al entrar.")
            print("=" * 62)

    Handler = partial(Manejador, directory=BASE)
    # Dirección de escucha. Por omisión 0.0.0.0 (todas las redes) para que
    # SoundDS también se alcance desde el móvil y el resto de aparatos de la
    # casa por la IP local del Mac, por ejemplo http://192.168.0.17:8901/.
    # Para volver a escuchar solo en este equipo: SOUNDDS_HOST=127.0.0.1.
    # AVISO DE SEGURIDAD: 0.0.0.0 deja SoundDS abierto a toda la red local.
    # La app sigue pidiendo usuario y contraseña, pero cualquiera en el mismo
    # Wi-Fi puede intentar entrar. En producción debería ir detrás de HTTPS.
    host = os.environ.get("SOUNDDS_HOST") or "0.0.0.0"
    print("SoundDS escuchando en http://%s:%d" % (host, puerto))
    Servidor((host, puerto), Handler).serve_forever()


def _cerrar_ordenado(sig, _h):
    """Cierre ordenado.

    OuiHeberg (Pterodactyl) envía SIGTERM al parar el contenedor. Los datos ya
    se guardan en cada operación (SQLite con commit y JSON con os.replace), así
    que no hay nada que perder, pero conviene salir sin dejar medias peticiones
    colgadas."""
    print("[SoundDS] señal %s recibida: cerrando." % sig)
    sys.exit(0)


if __name__ == "__main__":
    import signal
    signal.signal(signal.SIGTERM, _cerrar_ordenado)
    main()
