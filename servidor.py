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
from collections import Counter
from email import policy as _policy_email
from email.message import EmailMessage

# Política de los correos. `max_line_length=None` es la clave: sin él, una
# dirección larga (el enlace de baja, de unos 90 caracteres) se parte en dos
# líneas y el cliente la muestra partida; con None llega entera y sin codificar,
# que es lo que hace falta para que la baja en un clic funcione. El cuerpo se
# sigue enviando en quoted-printable (`cte_type="7bit"`), como siempre.
_POLITICA_CORREO = _policy_email.EmailPolicy(max_line_length=None,
                                             cte_type="7bit")
from functools import partial
from html import escape
from urllib.parse import unquote, urlparse, parse_qs, quote

# # # En pruebas automáticas se puede sustituir el motor por uno simulado, para
# que la suite no dependa de internet: SOUNDDS_MOTOR_SIMULADO apunta a una
# carpeta con un módulo `motor` de mentira (ver tests/simulado).
_SIM = os.environ.get("SOUNDDS_MOTOR_SIMULADO")
if _SIM:
    sys.path.insert(0, _SIM)
from motor import fuentes          # motor musical de SoundDS (independiente)
from motor.auth_externo import NucleoAuthExterno, ResultadoAuth
from motor.auth_google import AdaptadorGoogle
from motor.auth_microsoft import AdaptadorMicrosoft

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


# ================================================================
# AUTENTICACIÓN EXTERNA (Google y Microsoft)
# ================================================================
# Núcleo compartido y adaptadores de proveedor. Se inicializan en main()
# una vez que el servidor conoce la URL base de callbacks.
# Si no hay credenciales OAuth, el servidor arranca normalmente y el acceso
# tradicional (usuario/contraseña) sigue funcionando sin cambios.
NUCLEO_AUTH_EXTERNO = None   # type: NucleoAuthExterno | None
ADAPTADOR_GOOGLE = None      # type: AdaptadorGoogle | None
ADAPTADOR_MICROSOFT = None   # type: AdaptadorMicrosoft | None

RUTA_AUTH_DB = os.path.join(DATOS, "soundds.db")  # misma BD que el resto


def _auditoria_auth(accion, usuario_id, proveedor, detalle):
    """Registro de auditoría de autenticación externa."""
    print("[SoundDS auth externa] %s | usuario=%s | proveedor=%s | %s" % (
        time.strftime("%Y-%m-%d %H:%M:%S"), usuario_id, proveedor, detalle))


def inicializar_auth_externo(base_url):
    """Crea el núcleo de auth externa y los adaptadores de Google y Microsoft."""
    global NUCLEO_AUTH_EXTERNO, ADAPTADOR_GOOGLE, ADAPTADOR_MICROSOFT

    nucleo = NucleoAuthExterno(
        db_path=RUTA_AUTH_DB,
        usuarios_ruta=RUTA_USUARIOS,
        crear_sesion_fn=crear_sesion,
        usuarios_fn=usuarios,
        usuario_por_id_fn=usuario_por_id,
        usuario_por_email_fn=usuario_por_email,
        crear_usuario_fn=crear_usuario,
        auditoria_fn=_auditoria_auth,
    )
    NUCLEO_AUTH_EXTERNO = nucleo

    cb_google = base_url.rstrip("/") + "/api/auth/google/callback"
    cb_microsoft = base_url.rstrip("/") + "/api/auth/microsoft/callback"

    ADAPTADOR_GOOGLE = AdaptadorGoogle(nucleo, cb_google)
    ADAPTADOR_MICROSOFT = AdaptadorMicrosoft(nucleo, cb_microsoft)

    print("[SoundDS auth externa] inicializada")
    print("  Google:  %s" % ("configurada" if ADAPTADOR_GOOGLE.configurado else "sin credenciales"))
    print("  Microsoft: %s" % ("configurada" if ADAPTADOR_MICROSOFT.configurado else "sin credenciales"))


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


def enviar_correo_detallado(destino, asunto, texto):
    """Igual que `enviar_correo` pero devuelve (ok, motivo).

    El motivo es necesario para el botón «Enviar correo de prueba»: sin él,
    si el envío falla, la pantalla solo decía «no» y no había manera de
    saber si era la contraseña, la red o el servidor de correo."""
    cfg = smtp_cfg()
    if not cfg.get("host"):
        # Sin SMTP configurado no se finge un envío que no ocurre: se avisa.
        print("[SoundDS] SMTP sin configurar; correo a %s NO enviado" % destino)
        return False, "smtp sin configurar"
    try:
        m = EmailMessage(policy=_POLITICA_CORREO)
        cuenta = cfg.get("usuario") or cfg.get("user") or ""
        m["From"] = cfg.get("from") or cuenta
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
            if cuenta and cfg.get("password"):
                s.login(cuenta, cfg["password"])
            s.send_message(m)
        finally:
            s.quit()
        return True, ""
    except Exception as e:
        print("[SoundDS] error enviando correo: %s" % e)
        # El texto del fallo de smtplib es suficientemente claro para el
        # panel («Authentication failed», «Connection refused»…). Si acaso,
        # se queda con la primera línea para no llenar la ventana.
        motivo = str(e).strip().splitlines()[0] if str(e).strip() else \
            e.__class__.__name__
        return False, motivo[:300]


def enviar_correo(destino, asunto, texto):
    return enviar_correo_detallado(destino, asunto, texto)[0]


# ------------------------------------------------------------------ usuarios
def usuarios():
    return _leer_json(RUTA_USUARIOS, {"usuarios": []})


def enviar_correo_bcc(destinos, asunto, texto, nombre_remitente="SoundDS",
                      html=None, tema="sereno", etiqueta="", baja_url=""):
    """Envía UN correo a muchos destinatarios en CCO (copia oculta): ninguno ve
    los correos de los demás. El «Para» es la propia cuenta configurada, que
    es la que envía.

    «html» es el mensaje que se ve en los programas de correo, si ya viene
    hecho; si no, se pinta con `_html_aviso` a partir del texto (eso garantiza
    que el HTML diga lo mismo que el texto). «tema» elige el estilo (vivo para
    las buenas noticias, sereno para los avisos) y «etiqueta» es el texto del
    botón grande, si el correo lleva uno.

    El texto plano se envía SIEMPRE: es lo que se lee cuando el programa no
    muestra HTML.

    Devuelve (enviados, error)."""
    cfg = smtp_cfg()
    if not cfg.get("host"):
        return 0, "smtp sin configurar"
    destinos = [d for d in destinos if d]
    if not destinos:
        return 0, "sin destinatarios"
    try:
        import smtplib
        m = EmailMessage(policy=_POLITICA_CORREO)
        # Remitente con nombre: «SoundDS <correo>» en vez de la dirección sola.
        cuenta = cfg.get("usuario") or cfg.get("user") or ""
        de = cfg.get("from") or cuenta
        m["From"] = "%s <%s>" % (nombre_remitente, de) if de else nombre_remitente
        m["To"] = de                 # se sustituye por el destinatario abajo
        m["Subject"] = asunto
        # Responder va a la propia cuenta: si alguien contesta, contesta a
        # SoundDS, no a un remitente anónimo.
        m["Reply-To"] = de
        # Cabecera de baja EN UN CLIC. Los correos que no la llevan tienen más
        # papeletas de acabar en spam: Gmail y Outlook la usan como señal de
        # correo deseado. El enlace es el personal de cada cuenta.
        if baja_url:
            m["List-Unsubscribe"] = "<%s>" % baja_url
            m["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
        m.set_content(texto or "")
        # La marca en la cabecera de todos los mensajes.
        try:
            m.add_alternative(
                html or _html_aviso(texto, tema, nombre_remitente, "", etiqueta),
                subtype="html")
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
            if cuenta and cfg.get("password"):
                s.login(cuenta, cfg["password"])
            # en tandas de 30: algunos servidores cortan con muchos CCO
            enviados = 0
            for i in range(0, len(destinos), 30):
                tanda = destinos[i:i + 30]
                # La cabecera se PONE, no se sustituye: el mensaje sale sin
                # ella y replace_header revienta con KeyError. Ese era el
                # error: con la copia oculta puesta, NINGÚN correo salía.
                # El «Para» que se VE es el propio destinatario: cada correo
                # sale de uno en uno, así que no hay nada que ocultar y quien
                # lo recibe ve su dirección en lugar de la cuenta que envía.
                if "To" in m:
                    del m["To"]
                m["To"] = tanda[0]
                if len(tanda) > 1:
                    if "Bcc" in m:
                        del m["Bcc"]
                    m["Bcc"] = ", ".join(tanda[1:])
                # El SOBRE lleva SOLO a la gente de la copia oculta. La
                # cabecera «Para» sigue siendo la propia cuenta (para que el
                # mensaje se reconozca), pero si no se le pasa `to_addrs`,
                # el servidor de correo entrega también una copia a quien
                # envía: el administrador recibía un correo por cada
                # destinatario. SkateDS envía igual y así no pasa.
                s.send_message(m, to_addrs=tanda)
                enviados += len(tanda)
        finally:
            s.quit()
        return enviados, None
    except Exception as e:
        print("[SoundDS] error en el envío masivo: %s" % e)
        return 0, str(e)[:150]


# ------------------------------------------------------- correos con la marca
# Dos temas, porque no es lo mismo dar una buena noticia que avisar de un
# problema: «vivo» es fondo oscuro, botón grande de color y el GIF de la onda
# de sonido; «sereno» es fondo claro, colores tranquilos y ninguna animación.
# Los dos comparten la misma estructura (logo arriba, texto aireado, pie de
# baja) para que todos los correos se reconozcan como de SoundDS.
_TEMAS_CORREO = {
    "vivo": {
        "fondo": "#0b0b14", "tarjeta": "#17172a", "texto": "#ececf6",
        "suave": "#a6a6c0", "marca_color": "#ffffff", "air": "20px",
        "dato_fondo": "rgba(255,255,255,.06)", "dato_borde": "#ff2e88",
        "gif": True,
        "fuente": "'Poppins','Montserrat','Inter','Helvetica Neue',Arial,sans-serif",
        "boton_fondo": "linear-gradient(90deg,#ff2e88 0%,#ff8a3d 100%)",
        "boton_texto": "#14060f",
    },
    "sereno": {
        "fondo": "#f3f5f9", "tarjeta": "#ffffff", "texto": "#2b3040",
        "suave": "#6b7385", "marca_color": "#1d2333", "air": "18px",
        "dato_fondo": "#eef2f8", "dato_borde": "#3b6ea5",
        "gif": False,
        "fuente": "'Inter','Montserrat','Helvetica Neue',Arial,sans-serif",
        "boton_fondo": "linear-gradient(90deg,#3b6ea5 0%,#5f9ea0 100%)",
        "boton_texto": "#ffffff",
    },
}


def _es_enlace_solo(parrafo):
    """La dirección de un párrafo que es SOLO un enlace («👉 https://…»).

    Un enlace escrito en texto plano se pierde en el correo: se convierte en el
    botón grande."""
    m = re.match(r"^[>\s]*[^\w\s]*\s*(https?://[^\s<>]+)\s*$",
                 (parrafo or "").strip())
    return m.group(1) if m else None


def _es_subtitulo(linea):
    """Una línea con emoji delante y corta: «🆕 ¿Qué hay de nuevo?».

    Se pinta como título de apartado, no como párrafo suelto."""
    l = (linea or "").strip()
    if not l or len(l) > 90:
        return False
    if l[0].isalnum() or l[0] in "«\"'([{<-•#":
        return False
    if l.count(" ") > 11:
        return False
    return l.rstrip()[-1:] in "?:!" or "." not in l


def _html_aviso(texto, tema="sereno", marca="SoundDS", base="", etiqueta=""):
    """Convierte el texto del correo en el HTML que se ve en el correo.

    No es un traductor de texto a HTML: pinta el MISMO texto que se envía, con
    las reglas de siempre (una línea que es solo un enlace es el botón, las
    líneas con «•» son una lista, el párrafo del enlace de baja es el pie). Así
    el HTML y el texto nunca se contradicen, aunque el administrador haya
    editado el cuerpo antes de enviarlo."""
    t = _TEMAS_CORREO.get(tema) or _TEMAS_CORREO["sereno"]
    base = base or "https://soundds.duckdns.org"
    parrafos = [p.strip() for p in re.split(r"\n\s*\n", texto or "") if p.strip()]
    fuera = []
    for i, p in enumerate(parrafos):
        enlace = _es_enlace_solo(p)
        if enlace:
            if etiqueta:
                # botón grande: esquinas muy redondeadas, color llamativo y
                # texto en mayúsculas y negrita
                fuera.append(
                    '<a href="%s" style="display:block;margin:22px 0;padding:16px 18px;'
                    'border-radius:999px;background:%s;color:%s;font-size:15px;'
                    'font-weight:800;letter-spacing:.6px;text-transform:uppercase;'
                    'text-align:center;text-decoration:none">%s</a>'
                    % (escape(enlace), t["boton_fondo"], t["boton_texto"],
                       escape(etiqueta)))
            else:
                fuera.append('<p style="margin:18px 0"><a href="%s" '
                             'style="color:%s;font-weight:600">%s</a></p>'
                             % (escape(enlace), t["dato_borde"], escape(enlace)))
            continue
        if "correo-baja.html" in p:
            # el pie de baja: pequeño y discreto, nadie lo lee dos veces
            linea = escape(p.replace("\n", " · "))
            linea = re.sub(r"(https?://[^\s<>]+)",
                           r'<a href="\1" style="color:%s">\1</a>' % t["suave"],
                           linea)
            fuera.append('<p style="margin:26px 0 0;font-size:11px;color:%s;'
                         'line-height:1.5">%s</p>' % (t["suave"], linea))
            continue
        if all(l.strip().startswith("•") for l in p.split("\n") if l.strip()):
            items = "".join("<li style='margin:6px 0'>%s</li>"
                            % escape(l.strip().lstrip("•").strip())
                            for l in p.split("\n") if l.strip())
            fuera.append('<ul style="margin:14px 0;padding-left:20px">%s</ul>' % items)
            continue
        lineas = p.split("\n")
        if _es_subtitulo(lineas[0]) and len(lineas) > 1:
            # «🆕 ¿Qué hay de nuevo?» va como título; lo que viene detrás en el
            # mismo párrafo es texto normal, no título también
            fuera.append('<h3 style="margin:22px 0 8px;font-size:16px;color:%s">'
                         '%s</h3>' % (t["marca_color"], escape(lineas[0])))
            p = "\n".join(lineas[1:]).strip()
            if not p:
                continue
        if p.split("\n")[0].lstrip().startswith(
                ("Estado actual", "Tus datos", "Dades", "Horario previsto",
                 "Duración estimada", "Durada estimada", "Impacto", "Impacte")):
            fuera.append('<p style="margin:14px 0;padding:12px 14px;background:%s;'
                         'border-left:3px solid %s;border-radius:0 10px 10px 0">%s</p>'
                         % (t["dato_fondo"], t["dato_borde"],
                            escape(p.replace("\n", "<br>"))))
            continue
        grande = 'font-size:17px;' if i == 0 else ''
        fuera.append('<p style="margin:14px 0;%s">%s</p>'
                     % (grande, escape(p).replace("\n", "<br>")))
    # viñetas seguidas: una sola lista, no una por cada punto
    fusion = []
    for b in fuera:
        if fusion and fusion[-1].startswith("<ul") and b.startswith("<ul"):
            fusion[-1] = fusion[-1][:-len("</ul>")] + b[b.index(">") + 1:]
        else:
            fusion.append(b)
    fuera = fusion
    # El logo ANIMADO de la casa, por su URL pública y completa: los programas
    # de correo no resuelven rutas relativas ni dibujan imágenes incrustadas a
    # ciegas. Lleva ?v= para que se renueve con la versión.
    logo = ('<img src="%s/img/onda-logo.gif?v=%s" alt="SoundDS" '
            'width="44" height="44" style="display:block">'
            % (base, VERSION_ACTUAL))
    # El GIF pequeño de debajo del logo se quita: con la onda animada de la
    # cabecera, el logo se veía DOS veces en el mismo correo.
    gif = ""
    return """<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Poppins:wght@400;600;800\
&family=Inter:wght@400;600&display=swap" rel="stylesheet"></head>
<body style="margin:0;padding:26px 14px;background:%s;font-family:%s">
<div style="max-width:560px;margin:0 auto">
  <!-- La marca va en una TABLA, no en un flex: Gmail (y casi todos los
       clientes) no entienden flexbox en el correo y dejaba el logo apoyado en
       la línea base del texto, es decir, más bajo que el nombre. Con tabla y
       vertical-align:middle queda centrado en todos. -->
  <table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin-bottom:18px">
    <tr>
      <td style="vertical-align:middle;padding-right:10px">%s</td>
      <td style="vertical-align:middle">%s
        <strong style="color:%s;font-size:18px;letter-spacing:.2px">%s</strong></td>
    </tr>
  </table>
  <div style="background:%s;border-radius:20px;padding:%s;color:%s;font-size:15px;line-height:1.75">%s</div>
  <p style="margin:18px 0 0;font-size:11px;color:%s;text-align:center">%s</p>
</div></body></html>""" % (
        t["fondo"], t["fuente"], logo, gif, t["marca_color"], escape(marca),
        t["tarjeta"], t["air"], t["texto"], "".join(fuera), t["suave"],
        escape(marca + " · " + base))


def _html_con_marca(texto, marca="SoundDS"):
    """Envoltorio HTML con el logo y el nombre, para todos los correos."""
    return _html_aviso(texto, "sereno", marca)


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


def _cancion_visible(u, cid):
    """¿Esta canción la puede ver esta cuenta?

    La suya y la de la casa (la que sube el administrador o vino sembrada, que
    no tiene dueño). Lo que otro usuario guarda en su biblioteca es privado y
    no debe colarse en la de nadie más: ni al listar, ni al añadir a una
    lista, ni al pedir su letra o su audio."""
    if not cid:
        return False
    filas = _db("SELECT usuario_id FROM canciones WHERE id=?", (cid,))
    if not filas:
        return False
    dueno = filas[0]["usuario_id"]
    if not dueno:
        return True                     # es de la casa: la ve todo el mundo
    return bool(u) and (dueno == u["id"] or u.get("rol") == "admin")


# Palabras que delatan el idioma. No pretenden ser exhaustivas: bastan para
# ordenar resultados, que es para lo que se usan.
_PISTAS_CA = ("aixi", "aixo", "ahi", "be", "ben", "catala", "catalans",
              "dona", "fill", "gaudir", "escoltar", "som", "soc", "estic",
              "tinc", "vull", "volem", "nit", "petit", "gran", "mar", "cel",
              "veu", "bressol", "estimar", "sempre", "encara", "dire",
              "tho", "ja", "anirem", "farem", "direm", "nens", "nena", "avis",
              "amat", "estimada", "estimo", "luna", "platja", "blau")
_PISTAS_ES = ("amor", "anos", "ano", "cancion", "corazon", "cuando",
              "espanol", "espanola", "estoy", "gracias", "hermano", "mujer",
              "noche", "aunque", "porque", "siempre", "todavia", "verde",
              "viento", "quiero", "contigo", "solo", "beso", "labios", "ojos",
              "manos", "sueno", "volver", "olvidar", "recuerdo", "adios",
              "corazon", "princesa", "bonita", "fea", "carino")


def _idioma_resultado(c):
    """Idioma APARENTE de un resultado, para ordenar por el gusto de cada cuenta.

    Aproximación por escritura y palabras típicas (no es un detector de
    idioma): sirve para poner por delante lo que está en el idioma que la
    persona prefiere. Devuelve 'ca', 'es', 'en' u 'altres'.

    Se clasifica sobre el texto TAL CUAL para los caracteres (normalizar se
    lleva los acentos, que son la pista) y sobre el texto normalizado para las
    palabras."""
    crudo = "%s %s %s" % (c.get("titulo") or "", c.get("artista") or "",
                          c.get("album") or "")
    if not crudo.strip():
        return "altres"
    bajo = crudo.lower()
    plano = " %s " % _normalizar(crudo)
    # 1) escrituras no latinas → otras lenguas
    for inicio, fin_rango in ((0x0400, 0x04FF), (0x0600, 0x06FF),
                              (0x0590, 0x05FF), (0x0900, 0x097F),
                              (0x0E00, 0x0E7F)):
        if any(inicio <= ord(ch) <= fin_rango for ch in bajo):
            return "altres"
    if any(0x4E00 <= ord(ch) <= 0x9FFF for ch in bajo):
        return "altres"
    if any(0x3040 <= ord(ch) <= 0x30FF for ch in bajo):
        return "altres"
    if any(0xAC00 <= ord(ch) <= 0xD7AF for ch in bajo):
        return "altres"
    # 2) se cuentan las pistas de cada idioma
    if "l·l" in bajo:
        return "ca"
    ca = sum(1 for p in _PISTAS_CA if (" %s " % p) in plano)
    es = sum(1 for p in _PISTAS_ES if (" %s " % p) in plano)
    if any(ch in bajo for ch in "ñ¿¡"):
        es += 2
    if ca and ca >= es:
        return "ca"
    if es:
        return "es"
    # 3) sin pistas: inglés, el idioma por descarte de los catálogos
    return "en"


# --------------------------------------------------- bajas de avisos por correo
# El estado de la baja se guarda en la ficha del usuario (usuarios.json), que
# vive en el directorio de datos y NO se sobrescribe al desplegar: así la baja
# sobrevive a reinicios, actualizaciones y despliegues. El token va en la base
# de datos local, que tampoco se sirve por HTTP; nunca se escribe en los logs.
def _correo_pref(u):
    """Preferencias de correo de una cuenta (con valores por omisión)."""
    c = (u or {}).get("correo") or {}
    return {"baja": bool(c.get("baja")), "cuando": c.get("cuando") or "",
            "origen": c.get("origen") or "", "reactivado": c.get("reactivado") or ""}


def _token_correo(usuario_id):
    """El token personal de una cuenta: se crea la primera vez y se reutiliza
    siempre, para que el enlace de un correo antiguo siga funcionando."""
    existente = _db("SELECT token FROM correo_tokens WHERE usuario_id=?",
                    (usuario_id,))
    if existente:
        return existente[0]["token"]
    token = secrets.token_urlsafe(24)
    _db("INSERT OR REPLACE INTO correo_tokens VALUES (?,?,?)",
        (usuario_id, token, time.strftime("%Y-%m-%d %H:%M:%S")))
    return token


def _cuenta_por_token(token):
    """Cuenta a la que pertenece un token, o None si no vale.

    La comparación se hace con compare_digest, que tarda lo mismo acerte o no:
    así no se puede adivinar un token a base de medir cuánto tarda la
    respuesta."""
    if not token or len(token) > 200:
        return None
    filas = _db("SELECT usuario_id, token FROM correo_tokens")
    for f in filas:
        try:
            if hmac.compare_digest(f["token"], token):
                return usuario_por_id(f["usuario_id"])
        except Exception:
            continue
    return None


def _auditar_correo(usuario_id, accion, origen, admin=""):
    """Registro de auditoría de las bajas y reactivaciones."""
    _db("INSERT INTO correo_auditoria (cuando, usuario_id, accion, origen, "
        "admin) VALUES (?,?,?,?,?)",
        (time.strftime("%Y-%m-%d %H:%M:%S"), usuario_id, accion, origen,
         admin or ""))
    _db("DELETE FROM correo_auditoria WHERE id NOT IN "
        "(SELECT id FROM correo_auditoria ORDER BY id DESC LIMIT 500)")


def _poner_correo_baja(u, baja, origen, admin=""):
    """Cambia el estado de los avisos de una cuenta y lo deja registrado."""
    datos = _leer_json(RUTA_USUARIOS, {"usuarios": []})
    for x in datos["usuarios"]:
        if x["id"] == u["id"]:
            ahora = time.strftime("%Y-%m-%d %H:%M:%S")
            c = x.get("correo") or {}
            if baja:
                x["correo"] = {"baja": True, "cuando": ahora,
                               "origen": origen, "reactivado": ""}
                accion = "baja"
            else:
                x["correo"] = {"baja": False, "cuando": c.get("cuando") or ahora,
                               "origen": c.get("origen") or "",
                               "reactivado": ahora}
                accion = "reactivacion"
            _escribir_json(RUTA_USUARIOS, datos)
            _auditar_correo(u["id"], accion, origen, admin)
            u["correo"] = x["correo"]
            return True
    return False


_TEXTOS_BAJA = {
    "es": {
        "asunto": "Avisos de SoundDS",
        "linea": "Has recibido este correo porque eres parte de SoundDS.",
        "enlace": "Darme de baja de los avisos",
        "pie": "Si no quieres recibir más correos de SoundDS, usa este enlace:",
    },
    "ca": {
        "asunto": "Avisisos de SoundDS",
        "linea": "Has rebut aquest correu perquè formes part de SoundDS.",
        "enlace": "Donar-me de baixa dels avisos",
        "pie": "Si no vols rebre més correus de SoundDS, fes servir aquest enllaç:",
    },
}


# Texto del botón grande, por tipo de correo y por idioma.
# Actividades de Experience. El nombre y la descripción los pone la interfaz
# (js/i18n.js); aquí solo vive la lista para validar lo que manda el cliente.
ACTIVIDADES = ("estudio", "deporte", "viaje", "relax", "fiesta",
               "concentracion")

_BOTON_CORREO = {
    "novedades": {"es": "🚀 Probar ahora", "ca": "🚀 Provar ara"},
    "lista": {"es": "▶️ Escuchar la lista ahora", "ca": "▶️ Escolta la llista ara"},
}

# Mensajes que el servidor devuelve al enviar correos, en los dos idiomas: se
# escriben en el idioma del administrador que lo está mandando, no siempre en
# castellano (si no, con la app en catalán salía todo en español).
_TEXTOS_ENVIO = {
    "es": {
        "sinDestinos": "ninguno de los elegidos tiene correo o todos se han "
                       "dado de baja",
        "smtp": "smtp sin configurar",
        "sinDestinatarios": "sin destinatarios",
    },
    "ca": {
        "sinDestinos": "ningú dels escollits té correu o tots s'han donat de "
                       "baixa",
        "smtp": "smtp sense configurar",
        "sinDestinatarios": "sense destinataris",
    },
}


def _novedades_de(novedades, version, idioma="es"):
    """El contenido de novedades de una versión, EN UN IDIOMA.

    El administrador puede escribirlo por idioma ({"es": {...}, "ca": {...}})
    o todo junto, que es como estaba antes: en ese caso es el de castellero.
    Si el idioma pedido no está escrito, se devuelve el de castellero en lugar
    de nada: mejor un correo en español que un correo vacío."""
    bloque = (novedades or {}).get(version) or {}
    if isinstance(bloque, dict) and ("es" in bloque or "ca" in bloque):
        return bloque.get(idioma) or bloque.get("es") or {}
    return bloque if isinstance(bloque, dict) else {}


def _quitar_novedades_tecnicas(texto, idioma="es"):
    """Quita del cuerpo las viñetas de «correcciones» (arreglos, código
    interno, cambios de programación).

    TODOS los usuarios reciben TODOS los avisos (novedades, errores,
    reinicios o un mensaje a mano): si hay un problema o un reinicio, todos
    tienen que enterarse. Lo único que se aparta aquí es el CONTENIDO
    técnico de las novedades, que a los familiares no les aporta nada: se
    compara cada viñeta con la lista de correcciones de la versión actual en
    la configuración. Devuelve (texto, cuántas se han quitado)."""
    cfg = config_leer()
    nov = _novedades_de(cfg.get("novedades"), VERSION_ACTUAL, idioma)
    tecnicas = [t.strip() for t in (nov.get("correcciones") or []) if t.strip()]
    if not tecnicas:
        return texto, 0
    fuera, quitadas = [], 0
    for linea in (texto or "").split("\n"):
        l = linea.strip()
        base = l.lstrip("•").strip()
        es_vineta = l.startswith("•")
        if es_vineta and base and any(
                base == t or (len(t) > 20 and t in base) for t in tecnicas):
            quitadas += 1
            continue
        fuera.append(linea)
    return "\n".join(fuera), quitadas


def _anadir_pie_baja(texto, token, idioma, base):
    """Añade al final del correo el enlace PERSONAL de baja.

    El enlace es de quien recibe el correo, así que este pie no puede
    compartirse entre destinatarios: de ahí que cada correo se envíe de uno en
    uno. La dirección se escribe también en claro, para que se vea y se pueda
    copiar aunque el programa de correo no muestre el HTML."""
    if not token:
        return texto
    tx = _TEXTOS_BAJA.get(idioma) or _TEXTOS_BAJA["es"]
    enlace = "%s/correo-baja.html?token=%s&i=%s" % (
        base, quote(token), idioma)
    pie = ("\n\n%s\n\n%s:\n%s\n" % (tx["linea"], tx["enlace"], enlace))
    return (texto or "") + pie


def _experience_activa(u):
    """Preferencia de registro de Experience. Si alguien no quiere guardar su
    actividad musical, no se guarda: ni intervalos ni eventos."""
    return bool((u.get("pref") or {}).get("experience_registro", True))


def _intervalo_abierto(usuario_id):
    """El intervalo de actividad que sigue abierto (fin vacío), si hay uno."""
    filas = _db("SELECT * FROM actividad_intervalos WHERE usuario_id=? "
                "AND (fin IS NULL OR fin='') ORDER BY id DESC LIMIT 1",
                (usuario_id,))
    return filas[0] if filas else None


def _cerrar_intervalo(usuario_id, cuando):
    """Cierra el intervalo abierto. Devuelve la actividad que se cerró."""
    abierto = _intervalo_abierto(usuario_id)
    if not abierto:
        return None
    _db("UPDATE actividad_intervalos SET fin=? WHERE id=?",
        (cuando, abierto["id"]))
    return abierto["actividad"]


def _abrir_intervalo(usuario_id, actividad, cuando):
    filas = _db("INSERT INTO actividad_intervalos "
                "(usuario_id, actividad, inicio, fin) VALUES (?,?,?,?)",
                (usuario_id, actividad, cuando, ""))
    return filas


def _evento_escucha(usuario_id, cancion_id, actividad, tipo, segundos):
    """Un evento de escucha. `segundos` es la posición alcanzada: con los
    eventos de inicio y de cierre, la fase 2 calcula el tiempo real sin que
    nadie tenga que suponerlo."""
    if not cancion_id:
        return
    _db("INSERT INTO escucha_eventos "
        "(usuario_id, cancion_id, actividad, cuando, segundos, tipo) "
        "VALUES (?,?,?,?,?,?)",
        (usuario_id, cancion_id, actividad or "",
         time.strftime("%Y-%m-%d %H:%M:%S"), float(segundos or 0), tipo[:20]))


def _resumen_experience(usuario_id):
    """Resumen honesto: minutos escuchados por actividad y canciones, tal cual
    salen de los eventos. Sin estimaciones."""
    filas = _db("SELECT cancion_id, actividad, segundos, tipo "
                "FROM escucha_eventos WHERE usuario_id=? ORDER BY id",
                (usuario_id,))
    minutos, canciones = {}, {}
    anterior = None
    for f in filas:
        if f["tipo"] == "inicio":
            anterior = f
            continue
        if anterior and anterior["cancion_id"] == f["cancion_id"]:
            delta = max(0.0, f["segundos"] - anterior["segundos"])
            act = anterior.get("actividad") or ""
            if act:
                minutos[act] = minutos.get(act, 0) + delta
            canciones[f["cancion_id"]] = canciones.get(f["cancion_id"],
                                                       0) + delta
        anterior = None
    return {"minutos_por_actividad": {k: round(v / 60, 1)
                                      for k, v in minutos.items()},
            "minutos_por_cancion": {k: round(v / 60, 1)
                                     for k, v in canciones.items()},
            # El total es TODO lo escuchado, con actividad o sin ella: no se
            # esconde el tiempo porque alguien escuchara sin ambiente elegido.
            "total_minutos": round(sum(canciones.values()) / 60, 1)}


def _captura_activa(u):
    """Consentimiento general de captura de actividad musical.

    Es DISTINTO de experience_registro: un usuario puede querer guardar su
    actividad de Experience pero no toda su música, o viceversa. Se lee de
    pref.captura_musica; si no existe, se asume False (no se registra nada
    sin autorización explícita).
    """
    return bool((u.get("pref") or {}).get("captura_musica", False))


def _evento_escucha_general(usuario_id, cancion_id, origen, tipo, segundos):
    """Un evento de escucha de captura general. Siempre se guarda con su origen
    (búsqueda, lista, aleatoria, experiencia, recomendación, directo…), con o
    sin actividad Experience activa. Es la columna vertebral de la memoria
    musical individual."""
    if not cancion_id:
        return
    _db("INSERT INTO escucha_eventos "
        "(usuario_id, cancion_id, actividad, cuando, segundos, tipo, origen) "
        "VALUES (?,?,?,?,?,?,?)",
        (usuario_id, cancion_id, "",   # actividad vacía: captura general
         time.strftime("%Y-%m-%d %H:%M:%S"), float(segundos or 0), tipo[:20],
         origen[:20]))


def _estadisticas_globales():
    """Estadísticas agregadas de la plataforma (solo administración).

    Nunca expone información identificable de un usuario individual. Todo es
    agregación: conteos, rankings y tendencias de la comunidad de SoundDS.
    """
    ahora = time.strftime("%Y-%m-%d")
    mes_actual = ahora[:7]
    anio_actual = ahora[:4]

    # ---- actividad general
    usuarios_registrados = len(usuarios()["usuarios"])
    usuarios_activos_dia = _uno(
        "SELECT COUNT(DISTINCT usuario_id) FROM escucha_detalle "
        "WHERE cuando LIKE ?", (ahora + "%",))
    usuarios_activos_semana = _uno(
        "SELECT COUNT(DISTINCT usuario_id) FROM escucha_detalle "
        "WHERE date(cuando) >= date(?, '-6 days')", (ahora,))
    usuarios_activos_mes = _uno(
        "SELECT COUNT(DISTINCT usuario_id) FROM escucha_detalle "
        "WHERE cuando LIKE ?", (mes_actual + "%",))
    sesiones_hoy = _uno(
        "SELECT COUNT(DISTINCT session_id) FROM escucha_detalle "
        "WHERE cuando LIKE ?", (ahora + "%",))

    filas = _db(
        "SELECT segundos FROM escucha_detalle WHERE cuando LIKE ?",
        (mes_actual + "%",))
    horas_escucha_mes = round(sum(float(f["segundos"] or 0) for f in filas) / 3600, 2)

    filas = _db(
        "SELECT segundos FROM escucha_detalle WHERE cuando LIKE ?",
        (anio_actual + "%",))
    horas_escucha_anio = round(sum(float(f["segundos"] or 0) for f in filas) / 3600, 2)

    total_reproducciones = _uno("SELECT COUNT(*) FROM escucha_detalle")
    canciones_distintas = _uno(
        "SELECT COUNT(DISTINCT cancion_id) FROM escucha_detalle "
        "WHERE cancion_id IS NOT NULL AND cancion_id<>''")
    total_completas = _uno(
        "SELECT COUNT(*) FROM escucha_detalle "
        "WHERE tipo='fin' OR (porcentaje IS NOT NULL AND porcentaje >= 100)")
    total_parciales = _uno(
        "SELECT COUNT(*) FROM escucha_detalle WHERE tipo='inicio'")
    total_saltos = _uno(
        "SELECT COUNT(*) FROM escucha_detalle WHERE tipo='salto'")
    total_repeticiones = _uno(
        "SELECT COUNT(*) FROM escucha_detalle WHERE tipo='repeticion'")

    # ---- canciones más escuchadas (por reproducciones)
    filas = _db(
        "SELECT cancion_id, COUNT(*) as veces, SUM(segundos) as segundos "
        "FROM escucha_detalle WHERE cancion_id IS NOT NULL AND cancion_id<>'' "
        "GROUP BY cancion_id ORDER BY veces DESC LIMIT 30")
    canciones = {c["id"]: dict(c) for c in _db("SELECT * FROM canciones")}
    top_canciones = []
    for f in filas:
        c = canciones.get(f["cancion_id"], {})
        top_canciones.append({
            "id": f["cancion_id"],
            "titulo": c.get("titulo", ""),
            "artista": c.get("artista", ""),
            "album": c.get("album", ""),
            "veces": f["veces"],
            "segundos": round(float(f["segundos"] or 0), 1),
        })

    # ---- artistas más escuchados
    filas = _db(
        "SELECT cancion_id, COUNT(*) as veces FROM escucha_detalle "
        "WHERE cancion_id IS NOT NULL AND cancion_id<>'' "
        "GROUP BY cancion_id ORDER BY veces DESC LIMIT 200")
    por_artista = {}
    for f in filas:
        c = canciones.get(f["cancion_id"])
        if not c or not c.get("artista"):
            continue
        a = c["artista"]
        if a not in por_artista:
            por_artista[a] = {"veces": 0, "canciones": set()}
        por_artista[a]["veces"] += f["veces"]
        por_artista[a]["canciones"].add(f["cancion_id"])
    top_artistas = sorted(
        [{"artista": a, "veces": d["veces"],
          "canciones_distintas": len(d["canciones"])}
         for a, d in por_artista.items()],
        key=lambda x: x["veces"], reverse=True)[:20]

    # ---- géneros más escuchados
    filas = _db(
        "SELECT cancion_id, COUNT(*) as veces FROM escucha_detalle "
        "WHERE cancion_id IS NOT NULL AND cancion_id<>'' "
        "GROUP BY cancion_id ORDER BY veces DESC LIMIT 200")
    por_genero = Counter()
    for f in filas:
        c = canciones.get(f["cancion_id"])
        if c and c.get("genero"):
            por_genero[c["genero"]] += f["veces"]
    top_generos = [{"genero": g, "veces": v}
                   for g, v in por_genero.most_common(20)]

    # ---- búsquedas
    total_busquedas = _uno("SELECT COUNT(*) FROM musica_busquedas")
    busquedas_sin_resultados = _uno(
        "SELECT COUNT(*) FROM musica_busquedas "
        "WHERE (resultados_ids IS NULL OR resultados_ids='[]' OR "
        "resultados_ids='')")
    busquedas_con_seleccion = _uno(
        "SELECT COUNT(*) FROM musica_busquedas "
        "WHERE seleccionada_id IS NOT NULL AND seleccionada_id<>''")

    filas = _db(
        "SELECT consulta, COUNT(*) as veces FROM musica_busquedas "
        "GROUP BY consulta ORDER BY veces DESC LIMIT 20")
    top_busquedas = [{"consulta": f["consulta"], "veces": f["veces"]}
                     for f in filas]

    # ---- actividades de Experience
    filas = _db(
        "SELECT actividad, COUNT(*) as veces, SUM(segundos) as segundos "
        "FROM escucha_detalle WHERE actividad IS NOT NULL AND actividad<>'' "
        "GROUP BY actividad ORDER BY veces DESC LIMIT 20")
    top_actividades = [{"actividad": f["actividad"],
                        "veces": f["veces"],
                        "segundos": round(float(f["segundos"] or 0), 1)}
                       for f in filas]

    # ---- abandonos y completas por canción (muestras)
    filas = _db(
        "SELECT cancion_id, COUNT(*) as total, "
        "SUM(CASE WHEN tipo='fin' OR (porcentaje IS NOT NULL AND porcentaje>=100) "
        "THEN 1 ELSE 0 END) as completas, "
        "SUM(CASE WHEN tipo='salto' THEN 1 ELSE 0 END) as saltos "
        "FROM escucha_detalle WHERE cancion_id IS NOT NULL AND cancion_id<>'' "
        "GROUP BY cancion_id HAVING total >= 3 ORDER BY completas DESC LIMIT 20")
    canciones_completas = []
    for f in filas:
        c = canciones.get(f["cancion_id"], {})
        total = f["total"]
        canciones_completas.append({
            "id": f["cancion_id"],
            "titulo": c.get("titulo", ""),
            "artista": c.get("artista", ""),
            "veces": total,
            "completas": f["completas"],
            "saltos": f["saltos"],
            "pct_completas": round(f["completas"] / total * 100, 1) if total else 0,
        })

    return {
        "usuarios": {
            "registrados": usuarios_registrados,
            "activos_dia": usuarios_activos_dia,
            "activos_semana": usuarios_activos_semana,
            "activos_mes": usuarios_activos_mes,
        },
        "sesiones": {
            "hoy": sesiones_hoy,
        },
        "escucha": {
            "horas_mes": horas_escucha_mes,
            "horas_anio": horas_escucha_anio,
            "total_reproducciones": total_reproducciones,
            "canciones_distintas": canciones_distintas,
            "completas": total_completas,
            "parciales": total_parciales,
            "saltos": total_saltos,
            "repeticiones": total_repeticiones,
        },
        "top_canciones": top_canciones,
        "top_artistas": top_artistas,
        "top_generos": top_generos,
        "busquedas": {
            "total": total_busquedas,
            "sin_resultados": busquedas_sin_resultados,
            "con_seleccion": busquedas_con_seleccion,
            "top_terminos": top_busquedas,
        },
        "actividades": top_actividades,
        "canciones_completas": canciones_completas,
        "cuando": ahora,
    }


def _componer_correo(x, asunto_tpl, texto_tpl, texto_uso, plantilla,
                     idioma_correo, base, token=None):
    """El correo TAL CUAL le saldría a una persona concreta.

    Devuelve (asunto, texto) con su nombre puesto, el enlace de baja que es
    el suyo y, si es familiar y la plantilla es «novedades», el texto sin las
    viñetas técnicas.

    Lo usan el envío real Y la vista previa: si la vista previa compusiera el
    mensaje por su cuenta, podría enseñar una cosa y mandar otra."""
    nom = x.get("usuario") or ""
    if token is None:
        token = _token_correo(x["id"])
    asunto = _sustituir_plantilla(asunto_tpl, nom)
    base_txt = (texto_uso if plantilla == "novedades"
                and x.get("rol") == "familiar" else texto_tpl)
    texto = _sustituir_plantilla(base_txt, nom)
    texto = _anadir_pie_baja(texto, token, idioma_correo, base)
    return asunto, texto


# Textos del correo que avisa de que alguien te ha compartido una lista. Van
# en el servidor, no en la app, porque los escribe quien conoce los datos: el
# nombre de la lista y de quien la comparte salen de la base de datos.
_TEXTOS_COMPARTIR = {
    "es": {
        "asunto": "🎁 %s te ha dejado un regalo musical (ábrelo ya)",
        "texto": ("¡Hola, %(quien)s! 👋\n\n"
                  "¡Tienes música nueva esperándote! 🎧\n\n"
                  "%(comparte)s ha compartido contigo su lista «%(lista)s».\n\n"
                  "🔥 ¿Y ahora qué?\n"
                  "Aquí empieza lo bueno. Dale al play y descubre los temazos "
                  "que te ha preparado. Pero no te quedes solo escuchando... "
                  "¡hazla tuya!\n\n"
                  "Dale like ❤️ a tus canciones favoritas para que no se "
                  "pierdan.\n\n"
                  "Añade tus propios hits ➕ y conviértela en la playlist "
                  "definitiva.\n\n"
                  "Compártela con otro amigo 📲 y montad la fiesta.\n\n"
                  "¿A qué esperas para darle al play? 🚀\n\n"
                  "Un saludo,\nEl equipo de SoundDS\nTu música, tus reglas. 🎵\n"),
        "enlace": "👉 %(url)s",
    },
    "ca": {
        "asunto": "🎁 %s t'ha deixat un regal musical (obre'l ja)",
        "texto": ("Hola, %(quien)s! 👋\n\n"
                  "Tens música nova esperant-te! 🎧\n\n"
                  "%(comparte)s ha compartit amb tu la seva llista «%(lista)s».\n\n"
                  "🔥 I ara què?\n"
                  "Aquí comença el bo. Dóna-li al play i descobreix els temazos "
                  "que t'ha preparat. Però no et quedis només escoltant... "
                  "¡fes-te-la teva!\n\n"
                  "Dóna-li like ❤️ a les teves cançons preferides perquè no es "
                  "perdin.\n\n"
                  "Afegeix els teus propis hits ➕ i converteix-la en la "
                  "playlist definitiva.\n\n"
                  "Comparteix-la amb un altre amic 📲 i munteu la festa.\n\n"
                  "A què esperes per donar-li al play? 🚀\n\n"
                  "Una salutació,\nL'equip de SoundDS\nLa teva música, les "
                  "teves regles. 🎵\n"),
        "enlace": "👉 %(url)s",
    },
}


def _avisar_lista_compartida(lid, comparte, nuevos):
    """Avisa por correo de que les has compartido una lista.

    Solo a los NUEVOS: a quien ya la tenía no se le vuelve a mandar lo mismo.
    Cada correo es personal (lleva su propio enlace de baja) y se envía de uno
    en uno, así que nadie ve a quién más se la has compartido.

    Devuelve (avisados, sin_correo, de_baja, fallos). No inventa envíos: si el
    SMTP falla, esa persona queda en «fallos», no en «avisados»."""
    if not nuevos:
        return [], [], [], []
    d = usuarios()
    por_id = {x["id"]: x for x in d["usuarios"]}
    filas = _db("SELECT nombre FROM listas WHERE id=?", (lid,))
    if not filas:
        return [], [], [], []
    lista = filas[0]["nombre"]
    avisados, sin_correo, de_baja, fallos = [], [], [], []
    base = "https://soundds.duckdns.org"
    for uid in nuevos:
        x = por_id.get(uid)
        if not x:
            continue
        if not (x.get("email") or "").strip():
            sin_correo.append(x["usuario"])
            continue
        if _correo_pref(x)["baja"]:
            de_baja.append(x["usuario"])       # lo pidió: no se le avisa
            continue
        idioma = (x.get("pref") or {}).get("idioma") or "es"
        tx = _TEXTOS_COMPARTIR.get(idioma) or _TEXTOS_COMPARTIR["es"]
        asunto = tx["asunto"] % comparte["usuario"]
        texto = tx["texto"] % {"quien": x["usuario"],
                               "comparte": comparte["usuario"],
                               "lista": lista}
        texto += "\n" + (tx["enlace"] % {"url": base}) + "\n"
        texto = _anadir_pie_baja(texto, _token_correo(x["id"]), idioma, base)
        _auditar_correo(x["id"], "aviso_lista", "usuario", "")
        n, error = enviar_correo_bcc(
            [x["email"].strip()], asunto, texto, "SoundDS", tema="vivo",
            etiqueta=_BOTON_CORREO["lista"].get(idioma))
        if error is None:
            avisados.append(x["usuario"])
        else:
            fallos.append("%s: %s" % (x["usuario"], error))
    return avisados, sin_correo, de_baja, fallos


def _permiso_lista(u, lid):
    """¿Qué puede hacer este usuario con esta lista? Devuelve (ve, edita).

    El dueño ve y edita siempre. Los demás, si están en la tabla de
    compartidas: ven siempre y editan solo quien tenga pueda_editar. Las
    listas antiguas marcadas «familiares» (compartida=1, antes de existir la
    tabla de compartidas) las ve todo el mundo pero no las edita."""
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




# Cuántos resultados se devuelven como máximo en una búsqueda. El frontal
# pagina de 20 en 20 con «Ver más», así que este número decide cuántas páginas
# se pueden hojear. Antes era 40 y los demás se perdían.
MAX_BUSQUEDA = 120


def _normalizar(texto):
    """Minúsculas y sin signos, para comparar sin que «S'ACABI» y «s'acabi»
    parezcan cosas distintas. Vive aquí (no en el motor) porque comparar es
    cosa del servidor: el motor ni sabe ni tiene por qué saberlo."""
    import re as _re
    import unicodedata as _ud
    t = _ud.normalize("NFD", texto or "")
    t = "".join(c for c in t if _ud.category(c) != "Mn")
    return _re.sub(r"[^a-z0-9 ]+", " ", t.lower()).strip()


def _relevancia(c, palabras, frase):
    """Puntuación de un resultado para ordenar la búsqueda.

    Lo que importa es cuánto de lo que se ha pedido aparece de verdad y
    DÓNDE: una canción que se llama como la frase entera va por delante de
    otra que solo comparte alguna palabra suelta.

    Antes las canciones de casa se colocaban SIEMPRE las primeras y se
    ordenaban por número de palabras coincidentes, así que cualquier canción
    ya guardada que compartiera una palabra («la», «vida», «es»…) salía antes
    que el acierto bueno de internet. Ahora todo se ordena junto por lo bien
    que encaja, y «lo de casa» solo sirve para desempatar."""
    if not palabras:
        return 0.0
    titulo = _normalizar(c.get("titulo") or "")
    artista = _normalizar(c.get("artista") or "")
    album = _normalizar(c.get("album") or "")
    if not (titulo or artista or album):
        return 0.0
    todo = "%s %s %s" % (titulo, artista, album)
    aciertos = 0
    for p in palabras:
        if p and p in todo:
            aciertos += 1
    if not aciertos:
        return 0.0
    cobertura = aciertos / len(palabras)
    puntos = cobertura * 10.0
    if frase:
        if frase in titulo:
            puntos += 6.0          # la frase tal cual está en el título
        elif frase in todo:
            puntos += 3.0          # o en el artista o el álbum
    if cobertura == 1.0:
        puntos += 2.0              # están todas las palabras
    if c.get("fuente") == "local":
        puntos += 0.4              # empate: gana lo de casa, pero por poco
    if c.get("completa"):
        puntos += 1.0              # suena entera, no un fragmento de 30 s
    return puntos


def _sustituir_plantilla(texto, nombre):
    """Pone el nombre real de la persona en los huecos de la plantilla.

    Los huecos que rellena el administrador a mano (función nueva, horario del
    reinicio…) se quedan como están: para eso se editan antes de enviar. Estos
    dos se rellenan solos porque el servidor sí los sabe."""
    if not texto:
        return texto
    return (texto.replace("[Nombre del usuario]", nombre or "")
                .replace("[Nombre del usuario/a]", nombre or "")
                .replace("[Nombre del usuario/a de SoundDS]", nombre or "")
                .replace("[Nombre de la App]", "SoundDS"))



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
    # Clave vacía = usuario solo para autenticación externa (Google/Microsoft).
    # No puede entrar por el formulario tradicional de usuario/contraseña.
    if clave and len(clave) < MIN_CLAVE:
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


def _uno(sql, params=(), defecto=0):
    """Devuelve el primer valor de la primera fila (útil para COUNT/SUM)."""
    filas = _db(sql, params)
    if not filas:
        return defecto
    return list(filas[0].values())[0]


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
    /* --- Experience (fase 1): intervalos de actividad y eventos de escucha.
       Todo lleva el usuario: un usuario no puede ver lo de otro. El tiempo
       de escucha se guarda como EVENTOS (inicio / fin / salto / repetición),
       no como un total inventado: la fase 2 los suma y ya está. */
    CREATE TABLE IF NOT EXISTS actividad_intervalos (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      usuario_id TEXT, actividad TEXT, inicio TEXT, fin TEXT
    );
    CREATE TABLE IF NOT EXISTS escucha_eventos (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      usuario_id TEXT, cancion_id TEXT, actividad TEXT, cuando TEXT,
      segundos REAL, tipo TEXT
    );
    CREATE TABLE IF NOT EXISTS novedades_vistas (
      usuario_id TEXT, version TEXT, cuando TEXT,
      PRIMARY KEY (usuario_id, version)
    );
    /* Bajas de avisos por correo. El estado vive en la ficha del usuario
       (usuarios.json, que no se sobrescribe al actualizar); aquí solo quedan
       los tokens y la auditoría, que son datos del servidor. */
    CREATE TABLE IF NOT EXISTS correo_tokens (
      usuario_id TEXT PRIMARY KEY, token TEXT, creado TEXT
    );
    CREATE TABLE IF NOT EXISTS correo_auditoria (
      id INTEGER PRIMARY KEY AUTOINCREMENT, cuando TEXT, usuario_id TEXT,
      accion TEXT, origen TEXT, admin TEXT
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
    # Migración única: las canciones de casa (subidas o copiadas a mano en
    # datos/musica) se guardaron sin «fuente». Se les pone «local» para que el
    # resolvedor sepa de dónde sale su audio y el cliente pueda distinguirlas
    # de las que son solo referencia. Idempotente: solo toca las que faltan.
    try:
        _conn.c.execute("UPDATE canciones SET fuente='local' "
                        "WHERE (fuente IS NULL OR fuente='') "
                        "AND archivo IS NOT NULL AND archivo<>''")
    except Exception:
        pass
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
        # Los usuarios viven en su JSON, no en una tabla: se leen de ahí.
        todos = [x["id"] for x in usuarios()["usuarios"]]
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
    # ------------------------------------------------------------- migración
    # musical (fase 2): columnas y tablas aditivas. Todo es idempotente: se
    # ejecuta una y solo toca lo que falta.
    # Género de la canción, proporcionado por las fuentes cuando lo hay.
    try:
        _conn.c.execute("ALTER TABLE canciones ADD COLUMN genero TEXT")
    except Exception:
        pass
    # Origen de cada reproducción (búsqueda, lista, aleatoria, experiencia,
    # recomendación, directo). Sin este dato no se sabe de dónde viene la música.
    try:
        _conn.c.execute("ALTER TABLE escucha_eventos ADD COLUMN origen TEXT")
    except Exception:
        pass
    # Registro de búsquedas y de qué canción se seleccionó de los resultados.
    _conn.c.execute("""
    CREATE TABLE IF NOT EXISTS musica_busquedas (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      usuario_id TEXT, consulta TEXT, cuando TEXT,
      resultados_ids TEXT, seleccionada_id TEXT
    );
    """)
    # Perfil musical individual: afinidades calculadas a partir de los datos
    # reales. Se recalcula a demanda o tras cada escucha relevante.
    _conn.c.execute("""
    CREATE TABLE IF NOT EXISTS musica_perfil (
      usuario_id TEXT PRIMARY KEY,
      total_canciones_distintas INTEGER DEFAULT 0,
      total_segundos_escucha REAL DEFAULT 0,
      afinidades_artista TEXT DEFAULT '{}',
      afinidades_genero TEXT DEFAULT '{}',
      afinidades_album TEXT DEFAULT '{}',
      descubrimientos INTEGER DEFAULT 0,
      ultimo_calculo TEXT
    );
    """)

    # ----------------------------------------------------------------- memoria
    # musical (fase 3): evento detallado de reproducción. Cada registro guarda
    # lo que el reproductor reportó de verdad: inicio, fin, porcentaje, tipo,
    # segundos reales, origen. No se inventan tiempos: si no hay señal del
    # reproductor, no hay registro.
    _conn.c.execute("""
    CREATE TABLE IF NOT EXISTS escucha_detalle (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      usuario_id TEXT, cancion_id TEXT, actividad TEXT, cuando TEXT,
      tipo TEXT, segundos REAL, duracion REAL, porcentaje REAL,
      inicio_en TEXT, fin_en TEXT, origen TEXT, dispositivo TEXT,
      session_id TEXT
    );
    """)
    _conn.c.execute("CREATE INDEX IF NOT EXISTS idx_escucha_detalle_usuario "
                    "ON escucha_detalle(usuario_id, cuando)")
    _conn.c.execute("CREATE INDEX IF NOT EXISTS idx_escucha_detalle_cancion "
                    "ON escucha_detalle(cancion_id)")

    # Resumen agregado por usuario, mes y actividad. Se recalcula
    # incrementalmente y sirve para los resúmenes mensuales/anuales sin
    # volver a leer todo el historial.
    _conn.c.execute("""
    CREATE TABLE IF NOT EXISTS musica_resumen_mensual (
      usuario_id TEXT, mes TEXT, actividad TEXT,
      canciones_distintas INTEGER DEFAULT 0,
      segundos_escucha REAL DEFAULT 0,
      reproducciones INTEGER DEFAULT 0,
      completas INTEGER DEFAULT 0,
      parciales INTEGER DEFAULT 0,
      saltos INTEGER DEFAULT 0,
      abandono_25 INTEGER DEFAULT 0,
      abandono_50 INTEGER DEFAULT 0,
      abandono_75 INTEGER DEFAULT 0,
      repeticiones INTEGER DEFAULT 0,
      descubrimientos INTEGER DEFAULT 0,
      PRIMARY KEY (usuario_id, mes, actividad)
    );
    """)

    # Correcciones del usuario: afinidades expresas que el sistema respeta y
    # aprende. Permite al usuario decir «me gusta este artista» o «no quiero
    # escuchar este género».
    _conn.c.execute("""
    CREATE TABLE IF NOT EXISTS musica_preferencia_expresa (
      usuario_id TEXT, objeto TEXT, tipo TEXT, valor TEXT, cuando TEXT,
      PRIMARY KEY (usuario_id, objeto, tipo)
    );
    """)
    _conn.c.execute("CREATE INDEX IF NOT EXISTS idx_pref_expresa_usuario "
                    "ON musica_preferencia_expresa(usuario_id)")

    # Estadísticas globales agregadas por día (analítica de administración).
    # Separado de los datos personales: solo conteos y agregaciones.
    _conn.c.execute("""
    CREATE TABLE IF NOT EXISTS estadisticas_diarias (
      fecha TEXT PRIMARY KEY,
      usuarios_activos INTEGER DEFAULT 0,
      sesiones INTEGER DEFAULT 0,
      horas_escucha REAL DEFAULT 0,
      reproducciones INTEGER DEFAULT 0,
      canciones_distintas INTEGER DEFAULT 0,
      saltos INTEGER DEFAULT 0,
      abandonos INTEGER DEFAULT 0,
      repeticiones INTEGER DEFAULT 0
    );
    """)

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
            "es": {
                "mejoras": ["Escribir a los usuarios ya funciona: la ventana se ve y se puede elegir a una persona",
                           "Las búsquedas ordenan mejor: primero lo que de verdad buscas",
                           "La carátula y la letra son siempre de la canción que está sonando"],
                "funciones": ["Los correos se pueden escribir en castellano o en catalán",
                              "El nombre de cada persona se pone solo en el correo",
                              "Ahora casi todas las búsquedas devuelven la canción COMPLETA, no el fragmento de 30 segundos"],
                "correcciones": ["Más privacidad: cada uno ve solo su música, sus listas y lo que ha escuchado",
                                 "Las listas ahora se pueden desplegar para ver sus canciones",
                                 "«Mis listas» ya aparece con tus listas de verdad"]
            },
            "ca": {
                "mejoras": ["Escriure als usuaris ja funciona: la finestra es veu i es pot triar una persona",
                           "Les cerques ordenen millor: primer el que de veres busques",
                           "La caràtula i la lletra són sempre de la cançó que està sonant"],
                "funciones": ["Els correus es poden escriure en castellà o en català",
                              "El nom de cada persona es posa sol al correu",
                              "Ara gairebé totes les cerques tornen la cançó COMPLETA, no el fragment de 30 segons"],
                "correcciones": ["Més privacitat: cada un veu només la seva música, les seves llistes i el que ha escoltat",
                                 "Les llistes ara es poden desplegar per veure les seves cançons",
                                 "«Les meves llistes» ja apareix amb les teves llistes de veritat"]
            }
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
        # Las hojas de estilos entran aquí también: con .css cacheado «por
        # ahora sí, por ahora no», un cambio de color se ve a veces y a veces
        # no según la caché que tenga cada navegador.
        if (ruta.endswith((".js", ".html", ".css", ".webmanifest"))
                or ruta in ("/", "/sw.js")):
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
    def _servir_con_version(self, nombre, tipo):
        """Sirve un fichero estático sustituyendo __VERSION__ por la versión
        que está corriendo. Se usa para index.html y sw.js: que el contenido
        dependa de la versión es lo que obliga al navegador a bajarlos de
        nuevo cuando hay una versión nueva (si no, serviría su copia vieja)."""
        try:
            with open(os.path.join(BASE, nombre), "rb") as f:
                datos = f.read()
        except Exception:
            self.send_error(404, "no encontrado")
            return
        datos = datos.replace(b"__VERSION__", VERSION_ACTUAL.encode("utf-8"))
        # Sin caché: que el navegador compruebe siempre cuál es la última.
        # El `Cache-Control` lo pone `end_headers` (estos ficheros son .html,
        # .js o .webmanifest, todos en su lista): ponerlo aquí dos veces
        # salía la cabecera duplicada.
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self):
        ruta = urlparse(self.path).path
        self._ruta = ruta
        if ruta.startswith("/api/"):
            if ruta == "/api/audio-remoto":
                self._audio_remoto()
                return
            self._api(ruta, {})
            return

        # El índice y el service worker llevan el número de versión escrito
        # dentro. Gracias a eso cambian en cada versión y el navegador se
        # descarga el JavaScript nuevo en lugar de seguir sirviendo el que
        # tiene guardado en caché.
        if ruta in ("/", "/index.html"):
            self._servir_con_version("index.html", "text/html; charset=utf-8")
            return
        if ruta == "/sw.js":
            self._servir_con_version("sw.js", "text/javascript; charset=utf-8")
            return
        # app.js lleva dentro los imports de i18n.js y compañía escritos con
        # ?v=__VERSION__: sustituirlo aquí hace que en cada versión esos
        # imports pidan los módulos NUEVOS. Si app.js saliera de la caché con
        # los imports viejos, el navegador seguiría usando un i18n.js antiguo
        # aunque el servidor ya tenga las traducciones nuevas: los textos
        # «sin traducir» que veía la familia venían de ahí.
        if ruta == "/js/app.js":
            self._servir_con_version("js/app.js", "text/javascript; charset=utf-8")
            return
        # El manifiesto lleva dentro los iconos con ?v=__VERSION__: sin
        # sustituirlo, el sistema operativo vería siempre la misma URL de
        # icono y no lo renovaría al actualizar la app.
        if ruta == "/manifest.webmanifest":
            self._servir_con_version("manifest.webmanifest",
                                     "application/manifest+json; charset=utf-8")
            return
        # La página de baja lleva el logotipo animado con ?v=__VERSION__: se
        # sirve por aquí (y no como fichero suelto) para que la versión se
        # sustituya y el GIF se renueve al actualizar la app.
        if ruta == "/correo-baja.html":
            self._servir_con_version("correo-baja.html",
                                     "text/html; charset=utf-8")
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
            # Cada uno ve SU música y la de la casa (lo que sube el
            # administrador y las pistas sembradas, que no tienen dueño). Lo
            # que otro usuario guarda en su biblioteca es privado: antes se
            # mezclaba todo y la gente veía las canciones de los demás.
            if u:
                filas = _db("SELECT * FROM canciones WHERE usuario_id=? OR "
                            "usuario_id IS NULL ORDER BY titulo", (u["id"],))
            else:
                filas = _db("SELECT * FROM canciones WHERE usuario_id IS NULL "
                            "ORDER BY titulo")
            # De cada canción se dice si quien pregunta puede quitarla: la suya
            # sí; la de la casa solo si administra.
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

        if ruta == "/api/correo/baja" or ruta == "/api/correo/reactivar":
            """Baja y reactivación de los avisos por correo, desde el enlace
            que lleva cada correo. Son rutas PÚBLICAS: la persona llega desde
            su correo sin haber entrado en SoundDS, y el token es lo único que
            demuestra que la cuenta es suya.

            La baja NO se hace con un GET: los escáneres de los proveedores de
            correo abren los enlaces solos. Hay que confirmar expresamente."""
            token = (cuerpo.get("token") or
                     (parse_qs(urlparse(self.path).query).get("token") or [""])[0])
            idioma_pedido = (cuerpo.get("i") or
                             (parse_qs(urlparse(self.path).query).get("i") or [""])[0])
            if idioma_pedido not in ("es", "ca"):
                idioma_pedido = "es"
            cuenta = _cuenta_por_token(token)
            if self.command == "GET":
                if not cuenta:
                    self._json({"ok": False, "motivo": "token_invalido",
                                "i": idioma_pedido})
                    return
                self._json({"ok": True, "usuario": cuenta["usuario"],
                            "baja": _correo_pref(cuenta)["baja"],
                            "i": idioma_pedido})
                return
            if not cuenta:
                self._json({"ok": False, "motivo": "token_invalido",
                            "i": idioma_pedido})
                return
            if not cuerpo.get("confirmar"):
                self._json({"ok": False, "motivo": "falta_confirmar",
                            "i": idioma_pedido})
                return
            if ruta.endswith("/reactivar"):
                _poner_correo_baja(cuenta, False, "usuario")
                self._json({"ok": True, "reactivado": True,
                            "usuario": cuenta["usuario"], "i": idioma_pedido})
                return
            _poner_correo_baja(cuenta, True, "usuario")
            self._json({"ok": True, "baja": True,
                        "usuario": cuenta["usuario"], "i": idioma_pedido})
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
            self._json({"ok": True, "usuario": cand["usuario"], "id": cand["id"],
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

        # ====================================================================
        # AUTENTICACIÓN EXTERNA (Google y Microsoft) — públicas (sin sesión)
        # ====================================================================
        if ruta == "/api/auth/google/iniciar":
            # Devuelve la URL de autorización de Google para que el navegador
            # se redirija allí. No requiere sesión.
            if not ADAPTADOR_GOOGLE:
                self._json({"ok": False, "error": "google_no_configurado"}, 503)
                return
            url = ADAPTADOR_GOOGLE.url_autorizacion()
            if not url:
                self._json({"ok": False, "error": "google_no_configurado"}, 503)
                return
            self._json({"ok": True, "url": url})
            return

        if ruta == "/api/auth/google/callback":
            # Google redirige aquí tras el consentimiento del usuario.
            # Procesa el código y crea la sesión SoundDS.
            if not ADAPTADOR_GOOGLE:
                self._json({"ok": False, "error": "google_no_configurado"}, 503)
                return
            q = parse_qs(urlparse(self.path).query)
            query = {k: (v[0] if v else "") for k, v in q.items()}
            resultado, token = ADAPTADOR_GOOGLE.procesar_callback(query)
            if resultado.ok and token:
                # Redirige al frontend con la cookie de sesión ya establecida.
                self._cookie = ("soundds_sesion=%s; Path=/; HttpOnly; SameSite=Lax; "
                                "Max-Age=%d" % (token, TTL_SESION))
                self.send_response(302)
                self.send_header("Location", "/index.html#auth_ok=google")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            # Error: redirige al frontend con el motivo (sin revelar datos sensibles).
            self.send_response(302)
            self.send_header("Location", "/index.html#auth_err=" + (resultado.error or "error_desconocido"))
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        if ruta == "/api/auth/microsoft/iniciar":
            if not ADAPTADOR_MICROSOFT:
                self._json({"ok": False, "error": "microsoft_no_configurado"}, 503)
                return
            url = ADAPTADOR_MICROSOFT.url_autorizacion()
            if not url:
                self._json({"ok": False, "error": "microsoft_no_configurado"}, 503)
                return
            self._json({"ok": True, "url": url})
            return

        if ruta == "/api/auth/microsoft/callback":
            if not ADAPTADOR_MICROSOFT:
                self._json({"ok": False, "error": "microsoft_no_configurado"}, 503)
                return
            q = parse_qs(urlparse(self.path).query)
            query = {k: (v[0] if v else "") for k, v in q.items()}
            resultado, token = ADAPTADOR_MICROSOFT.procesar_callback(query)
            if resultado.ok and token:
                self._cookie = ("soundds_sesion=%s; Path=/; HttpOnly; SameSite=Lax; "
                                "Max-Age=%d" % (token, TTL_SESION))
                self.send_response(302)
                self.send_header("Location", "/index.html#auth_ok=microsoft")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.send_response(302)
            self.send_header("Location", "/index.html#auth_err=" + (resultado.error or "error_desconocido"))
            self.send_header("Content-Length", "0")
            self.end_headers()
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
                # OJO con los paréntesis: el grupo de palabras va ENCERRADO,
                # porque si no la consulta queda (dueño Y palabra1) OR palabra2
                # y el filtro de dueño deja de aplicarle a todo lo demás.
                grupo = ("(lower(titulo) LIKE ? OR lower(artista) LIKE ? "
                         "OR lower(album) LIKE ?)")
                condicion = "(" + " OR ".join([grupo] * len(palabras)) + ")"
                params = []
                for p in palabras:
                    params += ["%" + p + "%"] * 3
                # Solo lo tuyo y la música de la casa: lo que haya guardado
                # otro usuario no aparece en tu buscador.
                if u:
                    donde = "(usuario_id=? OR usuario_id IS NULL) AND "
                    params = [u["id"]] + params
                else:
                    donde = "usuario_id IS NULL AND "
                locales = _db("SELECT * FROM canciones WHERE " + donde + condicion
                              + " LIMIT %d" % MAX_BUSQUEDA, params)
                def aciertos(c):
                    plano = ((c.get("titulo") or "") + " " + (c.get("artista") or "")
                             + " " + (c.get("album") or "")).lower()
                    return sum(1 for p in palabras if p in plano)
                for c in sorted(locales, key=aciertos, reverse=True):
                    if aciertos(c) > 0:
                        fila = dict(c, fuente="local",
                                    confianza=round(aciertos(c) / len(palabras), 2),
                                    completa=True)
                        resultados.append(fila)
            # 2) un enlace de plataforma: se identifica y se busca por él
            enlace = fuentes.identificar_enlace(texto)
            if enlace:
                texto = enlace["texto"]
            # 3) el resto de fuentes
            try:
                # Se piden muchos a propósito: el frontal pagina de 20 en 20
                # con «Ver más», así que cuantos más vengan, más se puede
                # hojear. Antes se cortaba en 40 y los que quedaban detrás no
                # se perdían: desaparecían.
                resultados.extend(fuentes.buscar(texto, limite=MAX_BUSQUEDA))
            except Exception as e:
                print("[SoundDS] búsqueda en fuentes fallida: %s" % e)
            # TODO junto, ordenado por lo bien que encaja con lo que se ha
            # pedido: lo de casa ya no va automáticamente delante (esa era la
            # razón por la que salían antes canciones ya guardadas que la
            # canción que de verdad se estaba buscando).
            frase = _normalizar(texto)
            pals = [_normalizar(p) for p in palabras if p.strip()]
            resultados.sort(key=lambda c: -_relevancia(c, pals, frase))
            # Sin recortar: que pagine el frontal, no el servidor.
            resultados = resultados[:MAX_BUSQUEDA]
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
            # Una ficha que YA está en la base solo se resuelve si la puede ver
            # esta cuenta: la música y las referencias de otro usuario son
            # privadas. Las que no están en la base (resultados de una
            # búsqueda) se resuelven igual: todavía no son de nadie.
            ficha_id = str(ficha.get("id") or "").strip()
            if ficha_id and _db("SELECT id FROM canciones WHERE id=?", (ficha_id,)):
                if not _cancion_visible(u, ficha_id):
                    self._json({"ok": False,
                                "error": "esa canción no está en tu biblioteca"}, 403)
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
            # Una ficha que YA puedo ver (la mía o la de la casa) se reutiliza
            # tal cual. Si la que existe es de OTRO usuario, me guardo mi
            # propia copia: así cada uno ve lo suyo, y el día que la quite no
            # se la lleva de la biblioteca de los demás.
            previa = None
            if id_externo:
                for f in _db("SELECT * FROM canciones WHERE fuente=? AND id_externo=?",
                             (fuente, id_externo)):
                    if not f["usuario_id"] or f["usuario_id"] == u["id"]:
                        previa = f
                        break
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
            # La canción tiene que existir Y ser de esta cuenta o de la casa:
            # si no, se podría sacar la ficha privada de otro usuario poco a
            # poco añadiéndola a una lista propia y leyéndola después.
            if not _db("SELECT id FROM canciones WHERE id=?", (cid,)):
                self._json({"ok": False, "error": "canción desconocida"}, 404)
                return
            if not _cancion_visible(u, cid):
                self._json({"ok": False, "error": "esa canción no está en tu biblioteca"}, 403)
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
                # Con quién está compartida y qué puede hacer cada uno. Solo
                # lo ve el dueño: la lista ajena no dice con quién la comparte.
                ve, _edita = _permiso_lista(u, lid)
                if not ve:
                    self._json({"ok": False,
                                "error": "lista desconocida"}, 404)
                    return
                filas = _db("SELECT usuario_id, puede_editar FROM lista_compartida "
                            "WHERE lista_id=?", (lid,))
                demas = [x for x in usuarios()["usuarios"] if x["id"] != u["id"]]
                # «compartido» son SOLO los que están en la tabla de
                # compartidas, no todos los demás usuarios: si se listara a
                # todo el mundo, la configuración diría «1 compartida con» y
                # marcaría casillas de quien nunca la ha recibido.
                nombres = {x["id"]: x["usuario"] for x in demas}
                self._json({
                    "compartido": [
                        {"usuario": nombres.get(f["usuario_id"], ""),
                         "id": f["usuario_id"],
                         "edita": bool(f["puede_editar"])}
                        for f in filas if f["usuario_id"] in nombres],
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
            antes = {f["usuario_id"] for f in
                     _db("SELECT usuario_id FROM lista_compartida WHERE lista_id=?",
                         (lid,))}
            _db("DELETE FROM lista_compartida WHERE lista_id=?", (lid,))
            ahora = time.strftime("%Y-%m-%d %H:%M:%S")
            for uid in elegidos:
                _db("INSERT OR REPLACE INTO lista_compartida "
                    "(lista_id, usuario_id, puede_editar, cuando) VALUES (?,?,?,?)",
                    (lid, uid, 1 if edita else 0, ahora))
            # A los recién llegados se les avisa por correo, en su idioma y con
            # su enlace de baja. A los que ya la tenían no se les repite.
            nuevos = [x for x in elegidos if x not in antes]
            avisados, sin_correo, de_baja, fallos = _avisar_lista_compartida(
                lid, u, nuevos)
            self._json({"ok": True, "compartidos": len(elegidos),
                        "avisados": avisados, "sinCorreo": sin_correo,
                        "excluidos": de_baja, "fallos": fallos})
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
        if ruta == "/api/wrapped":
            """Resumen personal de ESTA cuenta (SoundDS Wrapped).

            Se calcula siempre en el servidor y filtrado por el usuario de la
            sesión: nunca se pide un resumen de otro.

            Sobre los datos: el historial guarda la POSICIÓN de la canción cada
            poco tiempo, no una marca de «canción terminada». Contar cuántas
            veces se ha escuchado es fiel (se cuentan las veces que la posición
            volvió a empezar). Sumar segundos NO lo es, así que aquí no se
            muestra ningún «tiempo de escucha»: se dice que no está disponible
            en vez de inventarlo."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            periodo = (cuerpo.get("periodo") or "todo").strip().lower()
            desde = None
            if periodo == "semana":
                desde = time.strftime("%Y-%m-%d", time.localtime(_ahora() - 7 * 86400))
            elif periodo == "mes":
                desde = time.strftime("%Y-%m-%d", time.localtime(_ahora() - 30 * 86400))
            elif periodo == "anio":
                desde = time.strftime("%Y-%m-%d", time.localtime(_ahora() - 365 * 86400))
            sql = ("SELECT h.cancion_id AS cid, h.segundos AS seg, h.cuando AS cuando "
                   "FROM historial h WHERE h.usuario_id=?")
            params = [u["id"]]
            if desde:
                sql += " AND h.cuando >= ?"
                params.append(desde)
            sql += " ORDER BY h.rowid"
            filas = _db(sql, params)
            # Una escucha empieza cuando la posición vuelve a empezar: dentro de
            # una misma escucha la posición solo sube.
            por_cancion = {}
            anterior = {}
            for f in filas:
                cid, seg, cuando = f["cid"], f["seg"] or 0, f["cuando"] or ""
                prev = anterior.get(cid)
                nueva = prev is None or seg < prev - 2
                if cid not in por_cancion:
                    por_cancion[cid] = {"escuchas": 0, "ultima": cuando,
                                        "primera": cuando}
                if nueva:
                    por_cancion[cid]["escuchas"] += 1
                if cuando > por_cancion[cid]["ultima"]:
                    por_cancion[cid]["ultima"] = cuando
                if cuando and (not por_cancion[cid]["primera"]
                               or cuando < por_cancion[cid]["primera"]):
                    por_cancion[cid]["primera"] = cuando
                anterior[cid] = seg
            # Los títulos, de la biblioteca (LEFT JOIN: si la canción ya no
            # está, la escucha sigue contando).
            fichas = {c["id"]: c for c in _db("SELECT * FROM canciones")}
            canciones = []
            for cid, d in por_cancion.items():
                c = fichas.get(cid)
                canciones.append({
                    "id": cid,
                    "titulo": (c or {}).get("titulo") or "—",
                    "artista": (c or {}).get("artista") or "—",
                    "album": (c or {}).get("album") or "",
                    "escuchas": d["escuchas"],
                    "ultima": d["ultima"], "primera": d["primera"]})
            canciones.sort(key=lambda x: -x["escuchas"])
            # Artistas y álbumes favoritos, agrupados
            def agrupar(clave):
                tot = {}
                for c in canciones:
                    if not c.get(clave):
                        continue
                    k = c[clave]
                    tot[k] = tot.get(k, 0) + c["escuchas"]
                return sorted(({"nombre": k, "escuchas": v} for k, v in tot.items()),
                              key=lambda x: -x["escuchas"])
            # Días con actividad
            dias = {}
            for f in filas:
                dia = (f["cuando"] or "")[:10]
                if dia:
                    dias[dia] = dias.get(dia, 0) + 1
            self._json({
                "ok": True,
                "usuario": u["usuario"],
                "periodo": periodo,
                "desde": desde,
                "canciones": canciones[:10],
                "artistas": agrupar("artista")[:5],
                "albumes": agrupar("album")[:5],
                "dias": sorted(({"fecha": k, "escuchas": v} for k, v in dias.items()),
                               key=lambda x: -x["escuchas"])[:5],
                "descubrimientos": [c for c in canciones if c["primera"]][-3:],
                "total_escuchas": sum(c["escuchas"] for c in canciones),
                "no_disponible": ["tiempo de escucha"],
            })
            return

        # ---- Experience (fase 1): actividad y eventos de escucha ----
        # Todo va con el usuario de la sesión: nadie puede tocar el de otro.
        if ruta == "/api/experience/actividad":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            actividad = str(cuerpo.get("actividad") or "")[:20]
            if actividad not in ACTIVIDADES:
                self._json({"ok": False, "error": "actividad desconocida"}, 400)
                return
            if not _experience_activa(u):
                # Quien no quiere guardar su actividad musical, no la guarda.
                self._json({"ok": False,
                            "error": "registro de Experience desactivado"}, 403)
                return
            ahora = time.strftime("%Y-%m-%d %H:%M:%S")
            cerrada = _cerrar_intervalo(u["id"], ahora)
            if actividad != "ninguna":
                _abrir_intervalo(u["id"], actividad, ahora)
            self._json({"ok": True, "actividad": actividad,
                        "cerrada": cerrada, "cuando": ahora})
            return

        if ruta == "/api/experience/fin":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            if not _experience_activa(u):
                self._json({"ok": True, "cerrada": None})
                return
            cerrada = _cerrar_intervalo(u["id"],
                                        time.strftime("%Y-%m-%d %H:%M:%S"))
            self._json({"ok": True, "cerrada": cerrada})
            return

        if ruta == "/api/experience/estado":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            abierto = _intervalo_abierto(u["id"]) if _experience_activa(u) else None
            resumen = _resumen_experience(u["id"])
            self._json({"ok": True, "registro": _experience_activa(u),
                        "actividad": abierto["actividad"] if abierto else None,
                        "desde": abierto["inicio"] if abierto else None,
                        **resumen})
            return

        if ruta == "/api/experience/evento":
            """Un evento del reproductor: inicio, fin, salto o repetición.

            Lleva la actividad que estuviera activa en ese momento: así la
            fase 2 puede saber qué música se escuchó con cada actividad sin
            tener que suponer nada."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            if not _experience_activa(u):
                self._json({"ok": True, "guardado": False})
                return
            tipo = str(cuerpo.get("tipo") or "")[:20]
            if tipo not in ("inicio", "fin", "salto", "repeticion"):
                self._json({"ok": False, "error": "tipo desconocido"}, 400)
                return
            abierto = _intervalo_abierto(u["id"])
            _evento_escucha(u["id"], str(cuerpo.get("cancion") or "")[:40],
                            abierto["actividad"] if abierto else "",
                            tipo, cuerpo.get("segundos") or 0)
            self._json({"ok": True, "guardado": True,
                        "actividad": abierto["actividad"] if abierto else None})
            return

        # ---- Captura musical general (fuera de Experience) ----
        # Registra reproducciones, búsquedas y selecciones con el consentimiento
        # del usuario. Independiente de si hay una actividad Experience activa.
        if ruta == "/api/musica/captura":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            if not _captura_activa(u):
                self._json({"ok": True, "guardado": False,
                            "razon": "captura desactivada"})
                return
            tipo = str(cuerpo.get("tipo") or "")[:20]
            if tipo not in ("inicio", "fin", "salto", "repeticion"):
                self._json({"ok": False, "error": "tipo desconocido"}, 400)
                return
            cancion = str(cuerpo.get("cancion") or "")[:40]
            segundos = float(cuerpo.get("segundos") or 0)
            origen = str(cuerpo.get("origen") or "desconocido")[:20]
            _evento_escucha_general(u["id"], cancion, origen, tipo, segundos)
            self._json({"ok": True, "guardado": True})
            return

        if ruta == "/api/musica/busqueda":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            if not _captura_activa(u):
                self._json({"ok": True, "guardado": False,
                            "razon": "captura desactivada"})
                return
            consulta = str(cuerpo.get("consulta") or "")[:200]
            resultados_ids = cuerpo.get("resultados_ids") or []
            seleccionada = str(cuerpo.get("seleccionada") or "")[:40]
            ahora = time.strftime("%Y-%m-%d %H:%M:%S")
            _db("INSERT INTO musica_busquedas "
                "(usuario_id, consulta, cuando, resultados_ids, seleccionada_id) "
                "VALUES (?,?,?,?,?)",
                (u["id"], consulta, ahora,
                 json.dumps(resultados_ids), seleccionada))
            self._json({"ok": True})
            return

        if ruta == "/api/musica/perfil":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            try:
                from motor.recomendador import PerfilMusical
                perfil = PerfilMusical(_db).calcular(u["id"])
                self._json({"ok": True, "perfil": perfil})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        if ruta == "/api/musica/recomendar":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            actividad = str(cuerpo.get("actividad") or "ninguna")[:20]
            limite = int(cuerpo.get("limite") or 20)
            excluir_conocidas = bool(cuerpo.get("excluir_conocidas", False))
            # Ajuste rápido enviado desde el frontend (más energía, más tranquila, etc.)
            intencion_ajuste = cuerpo.get("intencion") or None
            # --- IA central: interpretar la petición del usuario ---
            peticion = str(cuerpo.get("peticion") or "")
            intencion_ia = None
            ia_usada = False
            if peticion:
                try:
                    from motor.ia_central import interpretar_peticion
                    resp_ia = interpretar_peticion(peticion,
                                                   {"actividad": actividad,
                                                    "usuario": u["usuario"]})
                    if resp_ia.valida:
                        intencion_ia = resp_ia.intencion
                        ia_usada = True
                        # Si la IA sugirió una actividad diferente, usarla.
                        if intencion_ia.get("actividad") and \
                           intencion_ia["actividad"] != "ninguna":
                            actividad = intencion_ia["actividad"]
                except Exception:
                    # Si la IA falla en cualquier momento, motor convencional.
                    pass
            # Si vino un ajuste rápido (sin petición de texto), usarlo.
            if intencion_ajuste and not intencion_ia:
                intencion_ia = intencion_ajuste
            try:
                from motor.recomendador import Recomendador
                rec = Recomendador(_db)
                lista = rec.recomendar(u["id"], actividad=actividad,
                                       limite=limite,
                                       excluir_conocidas=excluir_conocidas,
                                       intencion_ia=intencion_ia)
                # Validar disponibilidad antes de devolver
                lista = rec.validar_disponible(lista)
                self._json({"ok": True, "recomendaciones": lista,
                            "actividad": actividad,
                            "ia_usada": ia_usada,
                            "intencion": intencion_ia or {}})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        # ---- Evento detallado de escucha (fase 3: memoria musical) ----
        # Registra lo que el reproductor reportó de verdad: tipo, segundos,
        # duración, porcentaje, origen, dispositivo, sesión.
        if ruta == "/api/musica/evento":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            if not _captura_activa(u):
                self._json({"ok": True, "guardado": False,
                            "razon": "captura desactivada"})
                return
            tipo = str(cuerpo.get("tipo") or "")[:20]
            if tipo not in ("inicio", "fin", "salto", "repeticion",
                            "pausa", "reanudacion", "abandono", "error"):
                self._json({"ok": False, "error": "tipo desconocido"}, 400)
                return
            cancion = str(cuerpo.get("cancion") or "")[:40]
            segundos = float(cuerpo.get("segundos") or 0)
            duracion = cuerpo.get("duracion")
            duracion = float(duracion) if duracion is not None else None
            porcentaje = cuerpo.get("porcentaje")
            porcentaje = float(porcentaje) if porcentaje is not None else None
            origen = str(cuerpo.get("origen") or "desconocido")[:20]
            actividad = str(cuerpo.get("actividad") or "")[:20]
            dispositivo = str(cuerpo.get("dispositivo") or "")[:20]
            session_id = str(cuerpo.get("session_id") or "")[:40]
            ahora = time.strftime("%Y-%m-%d %H:%M:%S")
            inicio_en = cuerpo.get("inicio_en") or ""
            fin_en = cuerpo.get("fin_en") or ""
            _db("INSERT INTO escucha_detalle "
                "(usuario_id, cancion_id, actividad, cuando, tipo, segundos, "
                "duracion, porcentaje, inicio_en, fin_en, origen, dispositivo, "
                "session_id) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (u["id"], cancion, actividad, ahora, tipo, segundos,
                 duracion, porcentaje, inicio_en, fin_en, origen,
                 dispositivo, session_id))
            self._json({"ok": True, "guardado": True})
            return

        # ---- Memoria musical individual (perfil extendido) ----
        if ruta == "/api/musica/memoria":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            try:
                from motor.memoria import MemoriaMusical
                memoria = MemoriaMusical(_db).calcular(u["id"])
                self._json({"ok": True, "memoria": memoria})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        # ---- Preferencia expresa del usuario (corrección de afinidades) ----
        if ruta == "/api/musica/preferencia":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            objeto = str(cuerpo.get("objeto") or "")[:40]
            tipo = str(cuerpo.get("tipo") or "")[:20]
            valor = str(cuerpo.get("valor") or "")[:100]
            if not objeto or not tipo or not valor:
                self._json({"ok": False, "error": "campos requeridos"}, 400)
                return
            ahora = time.strftime("%Y-%m-%d %H:%M:%S")
            _db("INSERT OR REPLACE INTO musica_preferencia_expresa "
                "(usuario_id, objeto, tipo, valor, cuando) "
                "VALUES (?,?,?,?,?)",
                (u["id"], objeto, tipo, valor, ahora))
            self._json({"ok": True})
            return

        # ---- Resumen mensual ----
        if ruta == "/api/musica/resumen-mensual":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            mes = str(cuerpo.get("mes") or "")[:7]  # YYYY-MM
            try:
                from motor.memoria import MemoriaMusical
                memoria = MemoriaMusical(_db).calcular(u["id"])
                resumen = {
                    "mes": mes or memoria["evolucion"][-1]["mes"] if memoria["evolucion"] else "",
                    "resumen": memoria["resumen"],
                    "afinidades": memoria["afinidades"],
                    "canciones": memoria["canciones"][:20],
                    "comportamiento": memoria["comportamiento"],
                    "actividad": memoria["actividad"],
                    "evolucion": memoria["evolucion"],
                    "descubrimientos": memoria["descubrimientos_recientes"],
                }
                self._json({"ok": True, "resumen": resumen})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        # ---- Resumen anual ----
        if ruta == "/api/musica/resumen-anual":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            anio = str(cuerpo.get("anio") or "")[:4]
            try:
                from motor.memoria import MemoriaMusical
                memoria = MemoriaMusical(_db).calcular(u["id"])
                # Filtrar evolución del año indicado o del último año disponible
                evolucion = memoria["evolucion"]
                if anio:
                    evolucion = [e for e in evolucion if e["mes"].startswith(anio)]
                resumen = {
                    "anio": anio or (evolucion[-1]["mes"][:4] if evolucion else ""),
                    "resumen": memoria["resumen"],
                    "afinidades": memoria["afinidades"],
                    "canciones": memoria["canciones"][:30],
                    "comportamiento": memoria["comportamiento"],
                    "actividad": memoria["actividad"],
                    "evolucion": evolucion,
                    "descubrimientos": memoria["descubrimientos_recientes"],
                }
                self._json({"ok": True, "resumen": resumen})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        # ---- Reiniciar memoria musical (borra eventos y preferencias de esta cuenta) ----
        if ruta == "/api/musica/memoria-reiniciar":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            if str(cuerpo.get("confirmar") or "") != "true" and \
               cuerpo.get("confirmar") is not True:
                self._json({"ok": False, "error": "confirmación requerida"}, 400)
                return
            try:
                _db("DELETE FROM escucha_detalle WHERE usuario_id=?", (u["id"],))
                _db("DELETE FROM escucha_eventos WHERE usuario_id=?", (u["id"],))
                _db("DELETE FROM musica_preferencia_expresa WHERE usuario_id=?", (u["id"],))
                _db("DELETE FROM musica_busquedas WHERE usuario_id=?", (u["id"],))
                self._json({"ok": True})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        # ---- Estadísticas globales (solo administrador) ----
        if ruta == "/api/estadisticas-globales":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            if str(u.get("rol") or "") != "admin":
                self._json({"ok": False, "error": "solo administrador"}, 403)
                return
            try:
                stats = _estadisticas_globales()
                self._json({"ok": True, "estadisticas": stats})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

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
            # El contenido se da EN EL IDIOMA QUE SE PIDE (el del correo que
            # se está escribiendo o el de la pantalla). Si ese idioma no está
            # escrito, se cae al castellano: mejor entenderlo que no ver nada.
            idioma = (cuerpo.get("idioma")
                      or parse_qs(urlparse(self.path).query).get("idioma",
                                                                 ["es"])[0]
                      or "es")[:2]
            if idioma not in ("es", "ca"):
                idioma = "es"
            self._json({"activas": bool(cfg.get("novedades_activas", True)),
                        "segundos": int(cfg.get("novedades_segundos", 10)),
                        "version": VERSION_ACTUAL,
                        "actual": _novedades_de(todas, VERSION_ACTUAL, idioma),
                        "historial": [{"version": v,
                                       **_novedades_de(todas, v, idioma)}
                                      for v, c in
                                      sorted(todas.items(), reverse=True)[:12]
                                      if _novedades_de(todas, v, idioma)],
                        "idioma": idioma,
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
                # misma canción encontrada dos veces = la misma ficha, pero
                # solo se reutiliza si es de la casa o es mía: la ficha
                # PRIVADA de otro usuario no se puede reciclar aquí, o acabaría
                # en la biblioteca de los demás sin que nadie la haya puesto.
                filas = _db("SELECT * FROM canciones WHERE fuente=? AND id_externo=?",
                            (mejor.get("fuente"), str(mejor.get("id_externo") or "")))
                ficha = None
                for f in filas:
                    if not f["usuario_id"] or f["usuario_id"] == u["id"]:
                        ficha = f
                        break
                if not ficha:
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
            # La biblioteca de cada uno: SU música y la de la casa. Los datos
            # personales (favoritos, historial, listas) NO viajan aquí, y lo
            # que otro usuario ha guardado tampoco: cada uno ve lo suyo.
            if u:
                filas = _db("SELECT * FROM canciones WHERE usuario_id=? OR "
                            "usuario_id IS NULL ORDER BY anadido DESC", (u["id"],))
            else:
                filas = _db("SELECT * FROM canciones WHERE usuario_id IS NULL "
                            "ORDER BY anadido DESC")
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
            # La letra de una canción privada de otro usuario no se sirve.
            if not _cancion_visible(u, cid):
                self._json({"ok": False, "error": "canción no encontrada"}, 404)
                return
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

        # ====================================================================
        # GESTIÓN DE IDENTIDADES EXTERNAS VINCULADAS — requiere sesión
        # ====================================================================
        if ruta == "/api/auth/metodos":
            # Devuelve los métodos de acceso externos vinculados a esta cuenta.
            if not NUCLEO_AUTH_EXTERNO:
                self._json({"ok": True, "metodos": []})
                return
            metodos = NUCLEO_AUTH_EXTERNO.obtener_metodos(u["id"])
            self._json({"ok": True, "metodos": metodos})
            return

        if ruta == "/api/auth/vincular":
            # Vincula una identidad externa (google o microsoft) a la cuenta
            # del usuario autenticado. Se usa cuando el correo del proveedor
            # coincide con una cuenta existente y el usuario quiere vincularla
            # explícitamente tras verificar su titularidad.
            proveedor = cuerpo.get("proveedor")
            id_externo = cuerpo.get("id_externo")
            email = cuerpo.get("email")
            if not proveedor or not id_externo:
                self._json({"ok": False, "error": "datos_faltantes"}, 400)
                return
            if proveedor not in ("google", "microsoft"):
                self._json({"ok": False, "error": "proveedor_no_valido"}, 400)
                return
            ok, err = NUCLEO_AUTH_EXTERNO.vincular_identidad(
                proveedor, id_externo, email, u["id"])
            if not ok:
                self._json({"ok": False, "error": err or "error_desconocido"}, 400)
                return
            self._json({"ok": True, "proveedor": proveedor})
            return

        if ruta == "/api/auth/desvincular":
            # Desvincula una identidad externa de la cuenta del usuario.
            proveedor = cuerpo.get("proveedor")
            id_externo = cuerpo.get("id_externo")
            if not proveedor or not id_externo:
                self._json({"ok": False, "error": "datos_faltantes"}, 400)
                return
            ok = NUCLEO_AUTH_EXTERNO.desvincular_identidad(proveedor, id_externo)
            if not ok:
                self._json({"ok": False, "error": "no_se_encontro_vinculacion"}, 404)
                return
            self._json({"ok": True})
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
            guardo_clave = False
            if cuerpo.get("host") is not None:
                actual = smtp_cfg()
                for k in ("host", "puerto", "usuario", "tls", "from"):
                    if k in cuerpo:
                        actual[k] = cuerpo[k]
                if cuerpo.get("clave"):
                    # Las contraseñas de aplicación de Google se muestran con
                    # espacios («abcd efgh ijkl mnop»). Si se pegan tal cual,
                    # Gmail responde «530 Authentication Required» y no hay
                    # manera de adivinar por qué. Se quitan los espacios al
                    # guardar: sirve la copies como la copies.
                    actual["password"] = cuerpo["clave"].replace(" ", "")
                    guardo_clave = True
                _escribir_json(RUTA_SMTP, actual)
            cfg = smtp_cfg()
            # «claveGuardada» dice si la contraseña de aplicación se ha
            # escrito de verdad en el disco: sin eso, la pantalla decía
            # «Guardado» aunque el envío fallara por contraseña vieja y no
            # había forma de saber si la nueva había entrado.
            self._json({"ok": True, "host": cfg.get("host", ""),
                        "puerto": cfg.get("puerto", 587),
                        "usuario": cfg.get("usuario", ""),
                        "claveGuardada": guardo_clave})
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
            genero = (q.get("genero") or [""])[0]
            _db("INSERT OR REPLACE INTO canciones (id, titulo, artista, album, "
                "genero, duracion, archivo, portada, anadido) VALUES (?,?,?,?,?,?,?,?,?)",
                (cid, titulo[:200], artista[:200], album[:200], genero[:100],
                 0, archivo, "", time.strftime("%Y-%m-%d %H:%M:%S")))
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

            Siempre de uno en uno: cada correo lleva al final el enlace
            PERSONAL de baja de quien lo recibe, así que no puede ir en una
            copia común sin repartir un enlace que no es el suyo.

            Antes de tocar el SMTP se descarta a quien se ha dado de baja, y se
            le aparte al administrador en el resumen: excluido por baja, sin
            correo, o envío fallido son cosas distintas."""
            if self._solo_admin(u, ruta):
                return
            d = usuarios()
            por_id = {x["id"]: x for x in d["usuarios"]}
            # El idioma del administrador que lo manda: los mensajes de error
            # de este mismo envío salen en ese idioma.
            idioma_admin = (u.get("pref") or {}).get("idioma") or "es"
            if idioma_admin not in ("es", "ca"):
                idioma_admin = "es"
            tx = _TEXTOS_ENVIO[idioma_admin]
            a_quien = cuerpo.get("a") or "todos"
            if a_quien == "uno":
                # La ventana manda el NOMBRE de la persona; por si acaso, el
                # identificador también vale. Antes solo se buscaba por id y
                # el envío se quedaba en «ninguno tiene correo» aunque la
                # persona tuviera correo (el fallo que vio la familia).
                objetivo = (cuerpo.get("usuario") or "").strip()
                x = por_id.get(objetivo)
                if not x:
                    x = next((p for p in d["usuarios"]
                              if p["usuario"] == objetivo), None)
                elegidos = [x["id"]] if x else []
            elif a_quien == "seleccionados":
                elegidos = cuerpo.get("usuarios") or []
            else:
                elegidos = list(por_id.keys())
            asunto_tpl = (cuerpo.get("asunto") or "").strip() or "SoundDS"
            texto_tpl = cuerpo.get("cuerpo") or ""
            remitente = cuerpo.get("remitente") or "SoundDS"
            # La plantilla solo decide el ESTILO del correo (color o tranquilo,
            # con botón o sin él): el texto es siempre el que ha escrito el
            # administrador, que puede haberlo cambiado.
            plantilla = str(cuerpo.get("plantilla") or "")[:20]
            idioma_correo = (cuerpo.get("idioma") or "es")
            if idioma_correo not in ("es", "ca"):
                idioma_correo = "es"
            # --- REGLA DE LA CASA: TODOS los avisos van a TODOS ---
            # Novedades, errores, reinicios o un mensaje a mano: si hay un
            # problema del servidor o un reinicio programado, todos tienen
            # que enterarse, sea cual sea su rol. Lo único que se aparta es
            # lo de siempre: quien no tiene correo y quien se ha dado de baja.
            #
            # Lo técnico sí se filtra POR CONTENIDO en «Novedades»: los
            # familiares reciben el cuerpo sin las viñetas de correcciones
            # (arreglos, código interno), que es lo que nunca les interesa.
            texto_uso = _quitar_novedades_tecnicas(texto_tpl,
                                                     idioma_correo)[0]
            # Quién se queda fuera y por qué
            bajas, sin_correo = [], []
            con_correo = []
            for uid in elegidos:
                x = por_id.get(uid)
                if not x:
                    continue
                if not (x.get("email") or "").strip():
                    sin_correo.append(x["usuario"])
                    continue
                if _correo_pref(x)["baja"]:
                    bajas.append(x["usuario"])
                    continue
                con_correo.append(x)
            if not con_correo:
                self._json({"ok": False,
                            "error": tx["sinDestinos"],
                            "enviados": 0, "excluidos": bajas,
                            "sinCorreo": sin_correo}, 400)
                return
            enviados, fallos, motivos = 0, [], []
            base = "https://soundds.duckdns.org"
            # El estilo del correo depende de la plantilla: las buenas
            # noticias (novedades) van coloradas y con botón; los avisos
            # (problemas, mantenimiento) van tranquilos y sin botón que no
            # lleve a ningún sitio.
            tema = "vivo" if plantilla == "novedades" else "sereno"
            etiqueta = (_BOTON_CORREO.get(plantilla) or {}).get(
                idioma_correo, "")
            for x in con_correo:
                nom = x.get("usuario") or ""
                # El mensaje se compone con el mismo ayudante que usa la
                # vista previa: lo que se ve es lo que se manda.
                asunto, texto = _componer_correo(
                    x, asunto_tpl, texto_tpl, texto_uso, plantilla,
                    idioma_correo, base)
                enlace_baja = "%s/correo-baja.html?token=%s&i=%s" % (
                    base, quote(_token_correo(x["id"])), idioma_correo)
                n, error = enviar_correo_bcc([x["email"].strip()], asunto,
                                             texto, remitente, tema=tema,
                                             etiqueta=etiqueta,
                                             baja_url=enlace_baja)
                if error is None:
                    enviados += 1
                else:
                    fallos.append(nom)
                    motivos.append("%s: %s" % (nom, tx.get(error, error)))
            self._json({"ok": not fallos, "enviados": enviados,
                        "excluidos": bajas, "sinCorreo": sin_correo,
                        "individual": True, "fallos": fallos,
                        "motivos": motivos,
                        "error": motivos and "; ".join(motivos[:4]) or None})
            return

        if ruta == "/api/admin/correo-previa":
            """Enseña el correo TAL CUAL quedaría, sin enviar nada a nadie.

            Compone el mensaje con el MISMO ayudante que el envío real (mismo
            nombre puesto, mismo pie con su enlace de baja, mismo estilo de
            plantilla) y devuelve el HTML que vería la persona en su programa
            de correo. Así se puede revisar antes de darle a «Enviar»."""
            if self._solo_admin(u, ruta):
                return
            a_quien = cuerpo.get("a") or "todos"
            # A quién se enseña: si se ha elegido a alguien concreto, a ese;
            # si es a todos, al propio administrador (su enlace de baja es el
            # que se ve, que es el que de verdad se usaría para él).
            destino = u
            if a_quien == "uno":
                objetivo = (cuerpo.get("usuario") or "").strip()
                d = usuarios()
                x = next((p for p in d["usuarios"]
                          if p["usuario"] == objetivo
                          or p["id"] == objetivo), None)
                if x:
                    destino = x
            elif a_quien == "seleccionados":
                ids = cuerpo.get("usuarios") or []
                if ids:
                    d = usuarios()
                    x = next((p for p in d["usuarios"] if p["id"] == ids[0]),
                             None)
                    if x:
                        destino = x
            asunto_tpl = (cuerpo.get("asunto") or "").strip() or "SoundDS"
            texto_tpl = cuerpo.get("cuerpo") or ""
            plantilla = str(cuerpo.get("plantilla") or "")[:20]
            idioma_correo = (cuerpo.get("idioma") or "es")
            if idioma_correo not in ("es", "ca"):
                idioma_correo = "es"
            texto_uso = _quitar_novedades_tecnicas(texto_tpl,
                                                     idioma_correo)[0]
            asunto, texto = _componer_correo(
                destino, asunto_tpl, texto_tpl, texto_uso, plantilla,
                idioma_correo, "https://soundds.duckdns.org")
            tema = "vivo" if plantilla == "novedades" else "sereno"
            etiqueta = (_BOTON_CORREO.get(plantilla) or {}).get(
                idioma_correo, "")
            html = _html_aviso(texto, tema, etiqueta=etiqueta)
            self._json({"ok": True, "asunto": asunto, "texto": texto,
                        "html": html, "para": destino.get("usuario")})
            return

        if ruta == "/api/admin/correo-bajas":
            """Quién no quiere recibir correos, para que el administrador sepa
            a quién se va a excluir y pueda reactivarlo."""
            if self._solo_admin(u, ruta):
                return
            d = usuarios()
            lista = []
            for x in d["usuarios"]:
                c = _correo_pref(x)
                if not c["baja"]:
                    continue
                lista.append({"usuario": x["usuario"],
                              "email": (x.get("email") or "").strip(),
                              "cuando": c["cuando"], "origen": c["origen"],
                              "reactivado": c["reactivado"]})
            self._json({"ok": True, "bajas": lista})
            return

        if ruta == "/api/admin/correo-reactivar":
            """Reactivar los avisos desde Administración."""
            if self._solo_admin(u, ruta):
                return
            objetivo = (cuerpo.get("usuario") or "").strip()
            d = usuarios()
            cand = next((x for x in d["usuarios"] if x["usuario"] == objetivo), None)
            if not cand:
                self._json({"ok": False, "error": "usuario no encontrado"}, 404)
                return
            _poner_correo_baja(cand, False, "admin", u.get("usuario") or "")
            self._json({"ok": True, "usuario": objetivo})
            return

        if ruta == "/api/admin/probar-correo":
            if self._solo_admin(u, ruta):
                return
            if not u.get("email"):
                self._json({"ok": False,
                            "error": "el administrador no tiene correo"}, 400)
                return
            ok, motivo = enviar_correo_detallado(
                u["email"], "Prueba de SoundDS",
                "Correo de prueba desde SoundDS.\n")
            self._json({"ok": ok, "error": motivo or None})
            return

        # ---- Estado general del sistema (administración amplia) ----
        if ruta == "/api/admin/estado":
            if self._solo_admin(u, ruta):
                return
            try:
                from motor.memoria import MemoriaMusical
                mem_ok = True
                mem_err = None
            except Exception as e:
                mem_ok = False
                mem_err = str(e)[:200]
            d = usuarios()
            usuarios_lista = d.get("usuarios", [])
            admin_count = sum(1 for x in usuarios_lista if x.get("rol") == "admin")
            familiar_count = sum(1 for x in usuarios_lista if x.get("rol") != "admin")
            activos = sum(1 for x in usuarios_lista if x.get("estado") == "activo")
            bloqueados = sum(1 for x in usuarios_lista if x.get("estado") != "activo")
            self._json({
                "ok": True,
                "sistema": {
                    "version": version(),
                    "usuarios_total": len(usuarios_lista),
                    "usuarios_admin": admin_count,
                    "usuarios_familiar": familiar_count,
                    "usuarios_activos": activos,
                    "usuarios_bloqueados": bloqueados,
                    "motor_memoria_ok": mem_ok,
                    "motor_memoria_error": mem_err,
                },
                "apis": {
                    "memoria": "/api/musica/memoria",
                    "resumen_mensual": "/api/musica/resumen-mensual",
                    "resumen_anual": "/api/musica/resumen-anual",
                    "memoria_reiniciar": "/api/musica/memoria-reiniciar",
                    "estadisticas_globales": "/api/estadisticas-globales",
                }
            })
            return

        # ---- Recopilación de datos y eventos (administración amplia) ----
        if ruta == "/api/admin/datos":
            if self._solo_admin(u, ruta):
                return
            try:
                cur = _db("SELECT COUNT(*) as n FROM escucha_detalle")
                total_detalle = cur[0]["n"] if cur else 0
                cur = _db("SELECT COUNT(*) as n FROM escucha_eventos")
                total_eventos = cur[0]["n"] if cur else 0
                cur = _db("SELECT COUNT(*) as n FROM canciones")
                total_canciones = cur[0]["n"] if cur else 0
                cur = _db("SELECT COUNT(DISTINCT usuario_id) as n FROM escucha_detalle")
                usuarios_con_escucha = cur[0]["n"] if cur else 0
                cur = _db("SELECT tipo, COUNT(*) as n FROM escucha_detalle GROUP BY tipo")
                por_tipo = {x["tipo"]: x["n"] for x in cur} if cur else {}
                cur = _db("SELECT COUNT(*) as n FROM escucha_detalle WHERE cuando > datetime('now','-7 days')")
                eventos_semana = cur[0]["n"] if cur else 0
                self._json({
                    "ok": True,
                    "datos": {
                        "eventos_detalle_total": total_detalle,
                        "eventos_legado_total": total_eventos,
                        "canciones_registradas": total_canciones,
                        "usuarios_con_escucha": usuarios_con_escucha,
                        "eventos_ultima_semana": eventos_semana,
                        "eventos_por_tipo": por_tipo,
                        "persistencia": "SQLite (datos/soundds.db)",
                    }
                })
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        # ---- Estado del motor de memoria musical (administración amplia) ----
        if ruta == "/api/admin/memoria-estado":
            if self._solo_admin(u, ruta):
                return
            try:
                from motor.memoria import MemoriaMusical
                d = usuarios()
                estado_usuarios = []
                for x in d.get("usuarios", []):
                    try:
                        mem = MemoriaMusical(_db).calcular(x["id"])
                        res = mem.get("resumen", {})
                        estado_usuarios.append({
                            "usuario": x.get("usuario"),
                            "rol": x.get("rol"),
                            "total_eventos": res.get("total_eventos", 0),
                            "total_minutos": res.get("total_minutos", 0),
                            "canciones_distintas": res.get("canciones_distintas", 0),
                            "descubrimientos": res.get("descubrimientos", 0),
                        })
                    except Exception as e:
                        estado_usuarios.append({
                            "usuario": x.get("usuario"),
                            "rol": x.get("rol"),
                            "error": str(e)[:100],
                        })
                self._json({
                    "ok": True,
                    "motor": "MemoriaMusical",
                    "usuarios": estado_usuarios,
                })
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        # ---- Estado de resúmenes y memoria (administración amplia) ----
        if ruta == "/api/admin/resumen-estado":
            if self._solo_admin(u, ruta):
                return
            try:
                from motor.memoria import MemoriaMusical
                d = usuarios()
                sin_datos = []
                con_datos = 0
                for x in d.get("usuarios", []):
                    try:
                        mem = MemoriaMusical(_db).calcular(x["id"])
                        res = mem.get("resumen", {})
                        if res.get("total_eventos", 0) > 0:
                            con_datos += 1
                        else:
                            sin_datos.append(x.get("usuario"))
                    except Exception:
                        sin_datos.append(x.get("usuario") + " (error de cálculo)")
                self._json({
                    "ok": True,
                    "resumen": {
                        "usuarios_con_datos": con_datos,
                        "usuarios_sin_datos": sin_datos,
                        "motor_memoria_disponible": True,
                    }
                })
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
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

    # URL base pública para construir las URIs de callback de OAuth.
    # SOUNDDS_URL_BASE permite forzarla (producción: https://soundds.duckdns.org).
    # Si no se pone, se construye desde host/puerto (desarrollo local).
    url_base = os.environ.get("SOUNDDS_URL_BASE")
    if not url_base:
        proto = "https" if host not in ("0.0.0.0", "127.0.0.1", "localhost") else "http"
        url_base = "%s://%s:%d" % (proto, host, puerto)

    # Inicializar autenticación externa (Google y Microsoft).
    # No falla si no hay credenciales: los adaptadores simplemente no están
    # configurados y el acceso tradicional sigue funcionando.
    inicializar_auth_externo(url_base)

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
